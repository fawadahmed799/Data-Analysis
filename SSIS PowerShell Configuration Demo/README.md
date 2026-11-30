# SSIS PowerShell configuration demo

> **Sanitized portfolio case study and local-only demonstration.** All names, environments, configuration values, and XML in this folder are fictional. No production configuration, credentials, internal URLs, or client identifiers are included. The demonstration does not connect to SQL Server or SSISDB and does not deploy an SSIS project.

## Case study

Managing SSIS project and package settings across DEV, SYST, UAT, and PROD requires consistent environment-specific values while keeping package-specific settings and connection types distinct. Configuration drift, missing mappings, and sensitive values in logs are practical risks during such work.

I developed PowerShell automation to process SSIS configuration across project parameters, package parameters, project connection managers, and package connection managers. It handled ADO.NET and OLE DB connections, environment-specific server/database/connection settings, SSIS parameter XML, and deployment settings. This public sample demonstrates those configuration-processing concepts; it does not assert that every deployment stage was automated or that this demo is the original workplace code.

### Demonstration scope and flow

The sample config has the four named environments and the four configuration groups `Parameters`, `Connections`, `PackageParameters`, and `PackageConnections`. A module validates the selected environment against a fictional SSIS-inspired XML project model, resolves each entry, and produces a change plan. In default dry-run mode, it reports intended changes but leaves the XML file untouched. With explicit `-Apply`, it changes only the local sample XML file and writes a masked JSON report. Both modes validate all entries before applying any update; missing target entries or type mismatches stop processing with clear errors.

```mermaid
flowchart TD
  A[Environment XML configuration] --> B[Select DEV / SYST / UAT / PROD]
  C[Local SSIS-inspired project XML] --> D[Validate required config and resolve mappings]
  B --> D
  D -->|missing / unmatched / type mismatch| E[Clear validation error; no updates]
  D -->|all mappings valid| F[Plan project and package changes]
  F --> G{Dry run default or explicit Apply?}
  G -->|Dry run| H[Show intended changes; source XML unchanged]
  G -->|Apply| I[Update only local demonstration XML]
  H --> J[Masked environment summary JSON]
  I --> J
  J -. separate real-project handoff is not implemented .-> K[Requires real SSIS project and deployment process]
```

### What it demonstrates

- Project parameters and project-level ADO.NET / OLE DB connection managers.
- Package parameters and package-level ADO.NET / OLE DB connection managers.
- Environment selection and mapping checks for DEV, SYST, UAT, and PROD.
- Strict pre-validation, dry-run planning, explicit local apply, and per-environment reporting.
- Redaction of values marked sensitive in human-readable change plans and generated reports.

The fictional `DemoPassword` is just a deliberately sensitive placeholder to test masking; it is not a usable credential. Sensitive values are still written into the local demonstration project XML only when `-Apply` is explicitly used. Keep real secrets out of configuration and source control.

### Lessons and limitations

Validate the complete mapping before changing anything; fail visibly on unmatched names instead of silently skipping them. Keep project and package scope explicit. Treat connection types and sensitive values deliberately, verify each environment’s settings, and review the resulting configuration before any real deployment. Real SSIS project parameter XML, deployment manifests, `.ispac` packaging, SSISDB operations, approvals, and deployment execution are outside this demo. The XML model is intentionally small and SSIS-inspired; it is not claimed to be a complete SSIS project format or production-ready deployment tool. No fake `.ispac` file is provided.

## Requirements

- Windows PowerShell 5.1 or PowerShell 7+
- Pester 5+ only to run tests; no module installation is required to run the demo

## Exact local run steps

From the repository root in PowerShell:

```powershell
Set-Location 'SSIS PowerShell Configuration Demo'

# Preview changes (default; project XML is not changed)
./Invoke-ConfigurationDemo.ps1 -Environment DEV

# Preview another environment
./Invoke-ConfigurationDemo.ps1 -Environment UAT

# Apply to the fictional local project XML and write a masked report
./Invoke-ConfigurationDemo.ps1 -Environment DEV -Apply

# Run mock/local XML tests only; no SQL Server or SSISDB connections
Invoke-Pester ./tests/ConfigurationDemo.Tests.ps1
```

Each run writes a report under `output/` named for the selected environment. The demonstration's apply operation modifies only `sample/project.xml`; reset it from version control before repeating the apply example. To restore after an apply, use `git checkout -- 'sample/project.xml'` from the repository root (or restore the original file manually).

The module can also be called directly:

```powershell
Import-Module ./ConfigurationDemo.psm1 -Force
$result = Invoke-SsisConfigurationDemo `
  -ConfigurationPath ./sample/environments.xml `
  -ProjectPath ./sample/project.xml `
  -Environment DEV
$result | ConvertTo-Json -Depth 8
```

`-DryRun` is the module default. Use `-Apply` only for the local fictional XML. This utility performs configuration processing only; it has no deployment command or deployment target.
