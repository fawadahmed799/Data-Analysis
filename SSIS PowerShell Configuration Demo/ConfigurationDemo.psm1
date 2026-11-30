Set-StrictMode -Version Latest

function Get-ChildElement {
    param([System.Xml.XmlNode] $Parent, [string] $Name)
    if ($null -eq $Parent) { return $null }
    foreach ($child in $Parent.ChildNodes) {
        if ($child.NodeType -eq [System.Xml.XmlNodeType]::Element -and $child.Name -eq $Name) {
            return $child
        }
    }
    return $null
}

function Get-ChildrenNamed {
    param([System.Xml.XmlNode] $Parent, [string] $Name)
    if ($null -eq $Parent) { return @() }
    return @($Parent.ChildNodes | Where-Object {
        $_.NodeType -eq [System.Xml.XmlNodeType]::Element -and $_.Name -eq $Name
    })
}

function Get-AttributeValue {
    param([System.Xml.XmlNode] $Node, [string] $Name)
    if ($null -eq $Node -or $null -eq $Node.Attributes[$Name]) { return $null }
    return $Node.Attributes[$Name].Value
}

function Read-EnvironmentMappings {
    param([System.Xml.XmlDocument] $Configuration, [string] $Environment)
    $environmentNodes = @(Get-ChildrenNamed (Get-ChildElement $Configuration.DocumentElement 'Environments') 'Environment')
    $environmentNode = $environmentNodes | Where-Object { (Get-AttributeValue $_ 'name') -ceq $Environment } | Select-Object -First 1
    if ($null -eq $environmentNode) {
        $available = @($environmentNodes | ForEach-Object { Get-AttributeValue $_ 'name' }) -join ', '
        throw "Environment '$Environment' not found. Available environments: $available"
    }

    $mappings = [System.Collections.Generic.List[object]]::new()
    $groupDefinitions = @(
        @{ Element = 'Parameters'; Scope = 'Project'; Kind = 'Parameter' },
        @{ Element = 'Connections'; Scope = 'Project'; Kind = 'Connection' },
        @{ Element = 'PackageParameters'; Scope = 'Package'; Kind = 'Parameter' },
        @{ Element = 'PackageConnections'; Scope = 'Package'; Kind = 'Connection' }
    )
    foreach ($definition in $groupDefinitions) {
        $group = Get-ChildElement $environmentNode $definition.Element
        if ($null -eq $group) { throw "Environment '$Environment' is missing required <$($definition.Element)> settings." }
        foreach ($node in (Get-ChildrenNamed $group $definition.Kind)) {
            $name = Get-AttributeValue $node 'name'
            $value = Get-AttributeValue $node 'value'
            $owner = Get-AttributeValue $node 'package'
            $sensitiveText = Get-AttributeValue $node 'sensitive'
            $sensitive = $sensitiveText -eq 'true'
            if ([string]::IsNullOrWhiteSpace($name)) { throw "<$($definition.Kind)> in '$($definition.Element)' requires a name." }
            if ($null -eq $value) { throw "Setting '$name' in '$($definition.Element)' requires a value attribute." }
            if ($definition.Scope -eq 'Package' -and [string]::IsNullOrWhiteSpace($owner)) {
                throw "Package-level setting '$name' in '$($definition.Element)' requires a package attribute."
            }
            $connectionType = Get-AttributeValue $node 'type'
            if ($definition.Kind -eq 'Connection' -and $connectionType -notin @('ADO.NET', 'OLE DB')) {
                throw "Connection '$name' has unsupported type '$connectionType'; expected ADO.NET or OLE DB."
            }
            $mappings.Add([pscustomobject]@{
                Scope = $definition.Scope; Kind = $definition.Kind; Owner = $owner
                Name = $name; Value = $value; Sensitive = $sensitive; Type = $connectionType
            })
        }
    }
    return @($mappings)
}

function Find-ProjectTarget {
    param([System.Xml.XmlDocument] $Project, [psobject] $Mapping)
    $projectNode = Get-ChildElement $Project.DocumentElement 'Project'
    if ($null -eq $projectNode) { throw 'Project XML is missing the <Project> element.' }
    if ($Mapping.Scope -eq 'Project') {
        $containerName = if ($Mapping.Kind -eq 'Parameter') { 'Parameters' } else { 'Connections' }
        $itemName = $Mapping.Kind
        $container = Get-ChildElement $projectNode $containerName
    } else {
        $packages = Get-ChildElement $projectNode 'Packages'
        $package = @(Get-ChildrenNamed $packages 'Package') | Where-Object {
            (Get-AttributeValue $_ 'name') -ceq $Mapping.Owner
        } | Select-Object -First 1
        if ($null -eq $package) { return $null }
        $containerName = if ($Mapping.Kind -eq 'Parameter') { 'Parameters' } else { 'Connections' }
        $itemName = $Mapping.Kind
        $container = Get-ChildElement $package $containerName
    }
    $matches = @(Get-ChildrenNamed $container $itemName) | Where-Object {
        (Get-AttributeValue $_ 'name') -ceq $Mapping.Name
    }
    if ($Mapping.Kind -eq 'Connection') {
        $matches = @($matches | Where-Object { (Get-AttributeValue $_ 'type') -ceq $Mapping.Type })
    }
    if ($matches.Count -gt 1) { throw "Ambiguous target mapping for '$($Mapping.Name)' (scope $($Mapping.Scope), owner '$($Mapping.Owner)')." }
    if ($matches.Count -eq 0) { return $null }
    return $matches[0]
}

function Protect-Value {
    param([string] $Value, [bool] $Sensitive)
    if ($Sensitive) { return '********' }
    return $Value
}

function Invoke-SsisConfigurationDemo {
    [CmdletBinding(DefaultParameterSetName = 'DryRun')]
    param(
        [Parameter(Mandatory)][string] $ConfigurationPath,
        [Parameter(Mandatory)][string] $ProjectPath,
        [Parameter(Mandatory)][ValidateSet('DEV', 'SYST', 'UAT', 'PROD')][string] $Environment,
        [Parameter(ParameterSetName = 'DryRun')][switch] $DryRun,
        [Parameter(ParameterSetName = 'Apply')][switch] $Apply,
        [Parameter()][ValidateRange(1, 100000)][int] $MaxChanges = 1000
    )

    if (-not (Test-Path -LiteralPath $ConfigurationPath -PathType Leaf)) { throw "Configuration file not found: $ConfigurationPath" }
    if (-not (Test-Path -LiteralPath $ProjectPath -PathType Leaf)) { throw "Project XML file not found: $ProjectPath" }
    [xml] $configuration = Get-Content -LiteralPath $ConfigurationPath -Raw
    [xml] $project = Get-Content -LiteralPath $ProjectPath -Raw
    if ($configuration.DocumentElement.Name -ne 'Configuration') { throw 'Configuration root must be <Configuration>.' }
    if ($project.DocumentElement.Name -ne 'DeploymentModel') { throw 'Project XML root must be <DeploymentModel>.' }

    # Build and validate the entire mapping plan before mutating any XML node.
    $mappings = @(Read-EnvironmentMappings $configuration $Environment)
    if ($mappings.Count -eq 0) { throw "Environment '$Environment' contains no configuration mappings." }
    if ($mappings.Count -gt $MaxChanges) { throw "Mapping count $($mappings.Count) exceeds MaxChanges ($MaxChanges)." }
    $seen = @{}
    $plan = [System.Collections.Generic.List[object]]::new()
    $issues = [System.Collections.Generic.List[string]]::new()
    foreach ($mapping in $mappings) {
        $key = '{0}|{1}|{2}|{3}|{4}' -f $mapping.Scope, $mapping.Owner, $mapping.Kind, $mapping.Name, $mapping.Type
        if ($seen.ContainsKey($key)) { throw "Duplicate configuration mapping: $key" }
        $seen[$key] = $true
        $target = Find-ProjectTarget $project $mapping
        if ($null -eq $target) {
            $message = "Unmatched configuration: $($mapping.Scope) '$($mapping.Owner)' $($mapping.Kind) '$($mapping.Name)' (type '$($mapping.Type)')."
            $issues.Add($message)
            continue
        }
        if ($mapping.Kind -eq 'Connection') {
            $targetType = Get-AttributeValue $target 'type'
            if ($targetType -cne $mapping.Type) {
                $issues.Add("Connection type mismatch for '$($mapping.Name)': config '$($mapping.Type)', project '$targetType'.")
                continue
            }
        }
        $oldValue = Get-AttributeValue $target 'value'
        $plan.Add([pscustomobject]@{
            Mapping = $mapping; Target = $target; OldValue = $oldValue
            Change = ($oldValue -cne $mapping.Value)
        })
    }
    if ($issues.Count -gt 0) { throw ($issues -join [Environment]::NewLine) }

    $isDryRun = -not $Apply
    if (-not $isDryRun) {
        foreach ($entry in $plan) {
            if ($entry.Change) { $entry.Target.SetAttribute('value', $entry.Mapping.Value) }
        }
    }
    $changes = @($plan | ForEach-Object {
        [pscustomobject]@{
            Scope = $_.Mapping.Scope
            Owner = if ($_.Mapping.Owner) { $_.Mapping.Owner } else { 'Project' }
            Name = $_.Mapping.Name
            Type = if ($_.Mapping.Type) { $_.Mapping.Type } else { 'Parameter' }
            Changed = [bool]$_.Change
            OldValue = Protect-Value $_.OldValue $_.Mapping.Sensitive
            NewValue = Protect-Value $_.Mapping.Value $_.Mapping.Sensitive
            Sensitive = [bool]$_.Mapping.Sensitive
        }
    })
    $report = [pscustomobject]@{
        Environment = $Environment
        Mode = if ($isDryRun) { 'DryRun' } else { 'Apply' }
        PlannedCount = $plan.Count
        AppliedCount = if ($isDryRun) { 0 } else { @($plan | Where-Object { $_.Change }).Count }
        UnchangedCount = @($plan | Where-Object { -not $_.Change }).Count
        IssueCount = 0
        Changes = $changes
        Note = 'Local SSIS-inspired XML configuration processing only; no deployment target was contacted.'
    }
    return [pscustomobject]@{ Report = $report; Project = $project }
}

Export-ModuleMember -Function Invoke-SsisConfigurationDemo
