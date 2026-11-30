# SQL Server warehouse migration and data quality validation

> **Portfolio case study and synthetic demonstration.** This project describes my contribution to team migration work and provides a separate, public, reproducible example using invented data. The demo is not production code, was not used by an employer, and does not contain client data or represent employer-system results.

## Professional context

As a BI/Data Analyst supporting Government of Alberta Education & Childcare data and reporting at CGI, I contributed to SQL Server 2016-to-2022 migration work involving CDC-based incremental data flows for approximately 32 tables, SSIS packages, SQL Agent processing, reporting sources, and migration validation. Work was collaborative; this case study does not present me as sole architect, owner, or migration lead.

My contribution included supporting data movement and validation, investigating data issues, considering reporting dependencies, and coordinating with stakeholders and technical teams. The professional context is intentionally high-level and excludes internal system names, schemas, URLs, and production data.

## Challenge and approach

A platform migration has to preserve trustworthy data while existing scheduled processing and reports continue to depend on it. Differences in schemas, change-processing state, data types, and downstream assumptions can make a load appear complete while records or values are not aligned.

A practical migration-validation approach is to:

1. Inventory source tables, CDC/incremental boundaries, SSIS and SQL Agent dependencies, and reporting consumers with the relevant teams.
2. Agree on stable business keys and comparable columns; document intentional transformations and null semantics.
3. Establish consistent source/target snapshots or watermarks, then validate each load boundary before advancing incremental state.
4. Reconcile counts and key coverage, detect duplicate keys, check nulls, and compare fields using explicitly agreed type/precision rules.
5. Capture actionable exceptions with keys and reason codes; investigate, coordinate remediation, rerun checks, and confirm downstream report compatibility.

```mermaid
flowchart LR
    A[Source tables and CDC changes] --> B[Incremental load boundary]
    B --> C[SSIS / scheduled processing]
    C --> D[Target warehouse]
    D --> E[Reporting sources and reports]
    A --> F[Snapshot and key reconciliation]
    D --> F
    F --> G[Counts, coverage, duplicates, nulls, field checks]
    G --> H[Exception review and cross-team follow-up]
    H -->|resolve and revalidate| F
```

## Risks and lessons

- **Schema changes:** confirm column meaning, nullability, precision, and mappings rather than relying on matching names.
- **Incremental state:** record the CDC/watermark boundary and recovery behavior; an incorrectly advanced or replayed boundary can omit or repeat changes.
- **Duplicates and deletes:** validate key uniqueness and explicitly agree how deletes/tombstones are represented.
- **Nulls and data types:** define null semantics and compare values after safe, documented type normalization; do not silently coerce invalid values.
- **Downstream compatibility:** verify reporting sources, refresh schedules, and report assumptions with their owners, not only warehouse row counts.
- **Coordination:** keep validation findings traceable and collaborate across data, platform, and reporting teams.

These are general migration risks, not claims that each issue occurred in the professional work described above.

## What the public demo represents

The standalone example uses six invented source rows, a small target snapshot with deliberately seeded validation exceptions, and a tiny CDC-style event ledger. It demonstrates inserts, updates, and deletes as event types, then validates source/target snapshots by counts, key coverage, duplicate keys, nulls, and field values. It produces a concise JSON summary and row-level exception CSV with reason codes. Decimal values are normalized for comparison.

The deliberately seeded target discrepancies exist only to exercise the checks. They are not historical production defects or migration results. The example does **not** implement CDC capture, SQL Server connectivity, SSIS, SQL Agent, a real warehouse migration, production reconciliation, or employer outcomes. `sqlserver_validation.sql` provides a SQL Server-compatible pattern to adapt and review; the runnable default is dependency-free Python, so it works without a local SQL Server installation.

## Requirements and exact run steps

- Python 3.9 or later; no third-party packages required.
- From the repository root:

```bash
cd "SQL Server Warehouse Migration Validation"
python3 validate.py
python3 -m unittest -v
```

On Windows, use `py validate.py` and `py -m unittest -v` if `python3` is not available. The first command writes `validation_summary.json` and `exceptions.csv` into `output/`. These generated files can be deleted and recreated by rerunning the command.

To inspect the SQL Server pattern, open `sqlserver_validation.sql` in SQL Server Management Studio or Azure Data Studio and execute it in a test session. It uses temporary tables and synthetic inline rows; it does not connect to or alter a database.

## Example result

The deterministic fixtures report 6 source rows, 7 target rows, 1 duplicate target key, 1 source key missing from target, and 1 target-only key. Exceptions identify a field mismatch, duplicate, missing/extra records, and a null. This is only the output of the synthetic fixture—not a statement about production migration results.
