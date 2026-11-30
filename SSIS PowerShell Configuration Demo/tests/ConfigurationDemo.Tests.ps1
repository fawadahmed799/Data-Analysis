BeforeAll {
    $projectRoot = Split-Path $PSScriptRoot -Parent
    Import-Module (Join-Path $projectRoot 'ConfigurationDemo.psm1') -Force
    $configPath = Join-Path $projectRoot 'sample/environments.xml'
    $projectPath = Join-Path $projectRoot 'sample/project.xml'
}

Describe 'SSIS-inspired configuration processor (local mock XML only)' {
    It 'maps project parameters and both connection types in dry-run mode' {
        $result = Invoke-SsisConfigurationDemo -ConfigurationPath $configPath -ProjectPath $projectPath -Environment DEV
        $result.Report.Mode | Should -Be 'DryRun'
        $result.Report.PlannedCount | Should -Be 7
        $result.Report.AppliedCount | Should -Be 0
        $result.Report.Changes.Name | Should -Contain 'WarehouseServer'
        $result.Report.Changes.Type | Should -Contain 'ADO.NET'
        $result.Report.Changes.Type | Should -Contain 'OLE DB'
        ([xml](Get-Content $projectPath -Raw)).DeploymentModel.Project.Parameters.Parameter[0].value | Should -Be 'design-sql.example.invalid'
    }

    It 'maps package parameters and package-level connections' {
        $result = Invoke-SsisConfigurationDemo -ConfigurationPath $configPath -ProjectPath $projectPath -Environment SYST
        $packageChanges = @($result.Report.Changes | Where-Object { $_.Owner -eq 'LoadPackage.dtsx' })
        $packageChanges.Count | Should -Be 3
        ($packageChanges | Where-Object Name -eq 'BatchLabel').NewValue | Should -Be 'SYST-SAMPLE'
        ($packageChanges | Where-Object Name -eq 'PackageAdoConnection').Type | Should -Be 'ADO.NET'
        ($packageChanges | Where-Object Name -eq 'PackageOleDbConnection').Type | Should -Be 'OLE DB'
    }

    It 'supports multiple environments with environment-specific values' {
        $dev = Invoke-SsisConfigurationDemo -ConfigurationPath $configPath -ProjectPath $projectPath -Environment DEV
        $uat = Invoke-SsisConfigurationDemo -ConfigurationPath $configPath -ProjectPath $projectPath -Environment UAT
        ($dev.Report.Changes | Where-Object Name -eq 'WarehouseDatabase').NewValue | Should -Be 'DemoWarehouseDev'
        ($uat.Report.Changes | Where-Object Name -eq 'WarehouseDatabase').NewValue | Should -Be 'DemoWarehouseUat'
    }

    It 'rejects a configuration entry with no matching project target' {
        $tempConfig = Join-Path $TestDrive 'missing.xml'
        $xml = [xml](Get-Content $configPath -Raw)
        $node = $xml.SelectSingleNode("/Configuration/Environments/Environment[@name='DEV']/Parameters/Parameter[@name='WarehouseServer']")
        $node.SetAttribute('name', 'MissingParameter')
        $xml.Save($tempConfig)
        { Invoke-SsisConfigurationDemo -ConfigurationPath $tempConfig -ProjectPath $projectPath -Environment DEV } |
            Should -Throw '*Unmatched configuration*MissingParameter*'
    }

    It 'does not apply values in dry-run and applies values only to returned local XML on request' {
        $tempProject = Join-Path $TestDrive 'project.xml'
        Copy-Item $projectPath $tempProject
        $preview = Invoke-SsisConfigurationDemo -ConfigurationPath $configPath -ProjectPath $tempProject -Environment DEV
        $preview.Project.DeploymentModel.Project.Parameters.Parameter[0].value | Should -Be 'design-sql.example.invalid'
        $preview.Report.AppliedCount | Should -Be 0
        $applied = Invoke-SsisConfigurationDemo -ConfigurationPath $configPath -ProjectPath $tempProject -Environment DEV -Apply
        $applied.Project.DeploymentModel.Project.Parameters.Parameter[0].value | Should -Be 'dev-sql.example.invalid'
        $applied.Report.AppliedCount | Should -BeGreaterThan 0
        # Module returns modified XML; it never saves or contacts a deployment target itself.
        ([xml](Get-Content $tempProject -Raw)).DeploymentModel.Project.Parameters.Parameter[0].value | Should -Be 'design-sql.example.invalid'
    }

    It 'masks sensitive values in every reported change' {
        $result = Invoke-SsisConfigurationDemo -ConfigurationPath $configPath -ProjectPath $projectPath -Environment PROD
        $sensitive = @($result.Report.Changes | Where-Object Sensitive)
        $sensitive.Count | Should -Be 4
        foreach ($change in $sensitive) {
            $change.NewValue | Should -Be '********'
            $change.OldValue | Should -Be '********'
        }
        ($result.Report | ConvertTo-Json -Depth 8) | Should -Not -Match 'prod-sql\.example\.invalid'
    }

    It 'rejects a connection type other than ADO.NET or OLE DB' {
        $tempConfig = Join-Path $TestDrive 'bad-type.xml'
        $xml = [xml](Get-Content $configPath -Raw)
        $xml.SelectSingleNode("/Configuration/Environments/Environment[@name='DEV']/Connections/Connection[1]").SetAttribute('type', 'Unknown')
        $xml.Save($tempConfig)
        { Invoke-SsisConfigurationDemo -ConfigurationPath $tempConfig -ProjectPath $projectPath -Environment DEV } |
            Should -Throw '*unsupported type*'
    }
}
