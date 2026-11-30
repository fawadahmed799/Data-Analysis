#!/usr/bin/env python3
"""Reconcile tiny, explicitly synthetic source/target CSV snapshots."""

import csv
import json
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
OUTPUT = ROOT / "output"
FIELDS = ("status", "amount", "city")


def load_csv(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def normalized(field, value):
    value = (value or "").strip()
    if not value:
        return None
    if field == "amount":
        try:
            return Decimal(value).normalize()
        except InvalidOperation:
            return value
    return value


def reconcile(source, target, events):
    exceptions = []

    def issue(key, code, field="", source_value="", target_value=""):
        exceptions.append({
            "business_key": key,
            "reason_code": code,
            "field": field,
            "source_value": source_value or "",
            "target_value": target_value or "",
        })

    source_by_key = defaultdict(list)
    target_by_key = defaultdict(list)
    for row in source:
        source_by_key[row["business_key"]].append(row)
    for row in target:
        target_by_key[row["business_key"]].append(row)

    for key, rows in source_by_key.items():
        if len(rows) > 1:
            issue(key, "DUPLICATE_SOURCE_KEY")
    for key, rows in target_by_key.items():
        if len(rows) > 1:
            issue(key, "DUPLICATE_TARGET_KEY")

    source_keys = set(source_by_key)
    target_keys = set(target_by_key)
    for key in sorted(source_keys - target_keys):
        issue(key, "MISSING_TARGET_RECORD")
    for key in sorted(target_keys - source_keys):
        issue(key, "TARGET_ONLY_RECORD")

    comparable_keys = source_keys & target_keys
    for key in sorted(comparable_keys):
        # Compare one deterministic row for duplicate keys, while reporting the duplicate separately.
        left, right = source_by_key[key][0], target_by_key[key][0]
        for field in FIELDS:
            source_value = normalized(field, left.get(field))
            target_value = normalized(field, right.get(field))
            if source_value is None or target_value is None:
                if source_value is None:
                    issue(key, "SOURCE_NULL", field, left.get(field), right.get(field))
                if target_value is None:
                    issue(key, "TARGET_NULL", field, left.get(field), right.get(field))
            elif source_value != target_value:
                issue(key, "FIELD_MISMATCH", field, left.get(field), right.get(field))

    event_counts = dict(sorted(Counter(e["operation"].strip().upper() for e in events).items()))
    summary = {
        "source_record_count": len(source),
        "target_record_count": len(target),
        "source_distinct_key_count": len(source_keys),
        "target_distinct_key_count": len(target_keys),
        "common_key_count": len(comparable_keys),
        "missing_target_key_count": len(source_keys - target_keys),
        "target_only_key_count": len(target_keys - source_keys),
        "duplicate_source_key_count": sum(len(v) > 1 for v in source_by_key.values()),
        "duplicate_target_key_count": sum(len(v) > 1 for v in target_by_key.values()),
        "cdc_event_counts": event_counts,
        "exception_count": len(exceptions),
        "reason_counts": dict(sorted(Counter(e["reason_code"] for e in exceptions).items())),
        "synthetic_data": True,
    }
    return summary, exceptions


def main():
    summary, exceptions = reconcile(
        load_csv(DATA / "source_snapshot.csv"),
        load_csv(DATA / "target_snapshot.csv"),
        load_csv(DATA / "change_events.csv"),
    )
    OUTPUT.mkdir(exist_ok=True)
    (OUTPUT / "validation_summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    with (OUTPUT / "exceptions.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=(
            "business_key", "reason_code", "field", "source_value", "target_value"
        ))
        writer.writeheader()
        writer.writerows(exceptions)
    print(json.dumps(summary, indent=2))
    print(f"\nWrote {len(exceptions)} exceptions to {OUTPUT / 'exceptions.csv'}")


if __name__ == "__main__":
    main()
