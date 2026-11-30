param(
    [Parameter(Mandatory = $false)]
    [ValidateSet('DEV', 'SYST', 'UAT', 'PROD')]
    [string] $Environment = 'DEV',

    [Parameter(Mandatory = $false)]
    [switch] $Apply,

    [Parameter(Mandatory = $false)]
    [string] $ConfigurationPath = (Join-Path $PSScriptRoot 'sample/environments.xml'),

    [Parameter(Mandatory = $false)]
    [string] $ProjectPath = (Join-Path $PSScriptRoot 'sample/project.xml'),

    [Parameter(Mandatory = $false)]
    [string] $OutputDirectory = (Join-Path $PSScriptRoot 'output')
)

$ErrorActionPreference = 'Stop'
Import-Module (Join-Path $PSScriptRoot 'ConfigurationDemo.psm1') -Force

$mode = if ($Apply) { 'Apply' } else { 'DryRun' }
$result = Invoke-SsisConfigurationDemo `
    -ConfigurationPath $ConfigurationPath `
    -ProjectPath $ProjectPath `
    -Environment $Environment `
    -Mode $mode

if ($Apply) {
    # Validation completes before the function changes the in-memory XML.
    $result.Project.Save([System.IO.Path]::GetFullPath($ProjectPath))
}

if (-not (Test-Path -LiteralPath $OutputDirectory)) {
    New-Item -ItemType Directory -Path $OutputDirectory -Force | Out-Null
}
$reportPath = Join-Path $OutputDirectory ("{0}-summary.json" -f $Environment)
$result.Report | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $reportPath -Encoding UTF8

Write-Host ("Environment: {0} | Mode: {1} | Planned: {2} | Applied: {3} | Issues: {4}" -f `
    $Environment, $mode, $result.Report.PlannedCount, $result.Report.AppliedCount, $result.Report.IssueCount)
Write-Host ("Masked report: {0}" -f $reportPath)
foreach ($change in $result.Report.Changes) {
    Write-Host ("{0} {1}/{2} [{3}] {4} -> {5}" -f `
        $change.Scope, $change.Owner, $change.Name, $change.Type, $change.OldValue, $change.NewValue)
}
