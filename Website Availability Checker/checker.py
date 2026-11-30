#!/usr/bin/env python3
"""One-shot, configurable website availability checks; no background polling."""

import argparse
import json
import socket
import time
import urllib.error
import urllib.request
from pathlib import Path

MAX_TIMEOUT_SECONDS = 30
DEFAULT_TIMEOUT_SECONDS = 5


def load_config(path):
    """Load and validate checks from a JSON configuration file."""
    with Path(path).open(encoding="utf-8") as handle:
        config = json.load(handle)
    checks = config.get("checks")
    if not isinstance(checks, list):
        raise ValueError("Config must contain a 'checks' list")

    seen_ids = set()
    for check in checks:
        if not isinstance(check, dict):
            raise ValueError("Each check must be a JSON object")
        for field in ("id", "category", "url"):
            if not isinstance(check.get(field), str) or not check[field].strip():
                raise ValueError(f"Each check requires a non-empty '{field}'")
        if check["id"] in seen_ids:
            raise ValueError(f"Check IDs must be unique: {check['id']}")
        seen_ids.add(check["id"])
        url = check["url"].strip()
        if not (url.startswith("https://") or url.startswith("http://")):
            raise ValueError(f"Check {check['id']} URL must use http or https")
        timeout = check.get("timeout_seconds", DEFAULT_TIMEOUT_SECONDS)
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)):
            raise ValueError(f"Check {check['id']} timeout_seconds must be a number")
        if timeout <= 0 or timeout > MAX_TIMEOUT_SECONDS:
            raise ValueError(
                f"Check {check['id']} timeout_seconds must be between 0 and {MAX_TIMEOUT_SECONDS}"
            )
    return checks


def check_endpoint(check):
    """Request a URL once and return a small, safe-to-print result record."""
    timeout = check.get("timeout_seconds", DEFAULT_TIMEOUT_SECONDS)
    request = urllib.request.Request(
        check["url"], headers={"User-Agent": "PortfolioAvailabilityDemo/1.0"}, method="GET"
    )
    started = time.monotonic()
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            status_code = response.getcode()
        status = "UP" if status_code < 400 else "DOWN"
        error = ""
    except urllib.error.HTTPError as exc:
        status_code = exc.code
        status = "DOWN"
        error = f"HTTP {exc.code}"
        exc.close()
    except (urllib.error.URLError, TimeoutError, socket.timeout, OSError) as exc:
        status_code = None
        status = "ERROR"
        reason = getattr(exc, "reason", exc)
        error = f"{type(reason).__name__}: {reason}"
    elapsed_ms = round((time.monotonic() - started) * 1000, 1)
    return {
        "id": check["id"],
        "category": check["category"],
        "url": check["url"],
        "status": status,
        "http_status": status_code,
        "elapsed_ms": elapsed_ms,
        "error": error,
    }


def select_checks(checks, category=None, check_ids=None):
    """Filter configured checks; both filters, when present, are applied."""
    check_ids = set(check_ids or [])
    known_ids = {check["id"] for check in checks}
    unknown_ids = check_ids - known_ids
    if unknown_ids:
        raise ValueError("Unknown check ID(s): " + ", ".join(sorted(unknown_ids)))
    selected = [
        check for check in checks
        if (category is None or check["category"].casefold() == category.casefold())
        and (not check_ids or check["id"] in check_ids)
    ]
    if category and not any(c["category"].casefold() == category.casefold() for c in checks):
        raise ValueError(f"Unknown category: {category}")
    if not selected:
        raise ValueError("No checks match the requested filters")
    return selected


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="config.sample.json", help="Path to JSON checks config")
    parser.add_argument("--category", help="Run only checks in this category")
    parser.add_argument("--check", action="append", dest="check_ids", help="Check ID to run; repeatable")
    parser.add_argument("--json-out", help="Optional path for a JSON results report")
    args = parser.parse_args(argv)

    try:
        selected = select_checks(load_config(args.config), args.category, args.check_ids)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        parser.error(str(exc))

    results = [check_endpoint(check) for check in selected]
    for result in results:
        detail = f"HTTP {result['http_status']}" if result["http_status"] is not None else result["error"]
        print(
            f"[{result['status']:<5}] {result['category']} / {result['id']} "
            f"({result['elapsed_ms']} ms) — {detail}"
        )
    counts = {status: sum(r["status"] == status for r in results) for status in ("UP", "DOWN", "ERROR")}
    print(f"\nSummary: {len(results)} checked | {counts['UP']} up | {counts['DOWN']} down | {counts['ERROR']} errors")

    if args.json_out:
        report = {"checked": len(results), "counts": counts, "results": results}
        Path(args.json_out).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(f"JSON report: {args.json_out}")
    return 0 if counts["DOWN"] == 0 and counts["ERROR"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
