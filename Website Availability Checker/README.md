# Website availability checker

## Portfolio case study

Operational teams often need a quick, consistent way to see whether a set of web endpoints responds, and to understand the result by application category. I built a Python utility for this kind of availability check. This public project is a sanitized demonstration of the general problem and skills; it contains no employer or client endpoints, internal application names, infrastructure details, credentials, or copied internal configuration.

The demonstration reads a configurable list of fictional/public endpoints from JSON. A user can run checks for all categories, one category, or selected check IDs. Each endpoint is requested once per invocation, with a bounded timeout. Results show category, status, HTTP code (when available), elapsed time, and concise error information. An optional JSON report makes the run easy to retain or inspect.

The demo does not continuously poll, authenticate, access private services, or claim any particular business outcome. The sample endpoints and results are solely for demonstration; successful network checks depend on connectivity and the endpoint's current availability.

## Requirements

- Python 3.9 or later
- No third-party packages

## Run locally

From the repository root:

```bash
cd "Website Availability Checker"
python3 checker.py --config config.sample.json
```

Run only one category:

```bash
python3 checker.py --config config.sample.json --category Demo
```

Select specific checks (repeat `--check` as needed):

```bash
python3 checker.py --config config.sample.json --check example-home --check example-status
```

Write a machine-readable report as well as the console summary:

```bash
python3 checker.py --config config.sample.json --json-out results.json
```

Run mocked tests; these do not make network requests:

```bash
python3 -m unittest discover -s tests -v
```

On Windows, use `py` in place of `python3` if needed.

## Configuration

Copy `config.sample.json` to a local JSON file and edit the `checks` list. Every item requires a unique `id`, a `category`, and an `url` using `http` or `https`. Optional `timeout_seconds` is a positive per-request timeout (maximum 30 seconds; default 5). Keep this configuration limited to public endpoints you are authorized to check. Do not put credentials, tokens, private URLs, or internal hostnames in source control. The supplied sample contains only public demonstration endpoints and no secrets.

Use a single `--category` or one or more `--check` options to limit a run. If both are supplied, both filters apply. The program performs no background scheduling or repeat polling. `UP` means an HTTP status below 400 was received; `DOWN` means an HTTP error status was received; `ERROR` means the request failed before a usable HTTP response (for example timeout or DNS/connection error). This is a basic availability signal, not a complete service health assessment.

## General skills demonstrated

Configuration-driven Python scripting, category-based selection, bounded HTTP requests, defensive error handling, concise operational reporting, and isolated tests using mocked network behavior. This public example is distinct from any original workplace utility and intentionally avoids reproducing private configuration or infrastructure.
