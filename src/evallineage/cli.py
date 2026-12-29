"""Local CLI: reconcile a manifest JSON file against records JSONL."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .core import Contract, ManifestUnit, ObservedRecord, reconcile


def main(argv=None):
    parser = argparse.ArgumentParser(prog="evallineage")
    sub = parser.add_subparsers(dest="command", required=True)
    rec = sub.add_parser("reconcile", help="reconcile manifest and records")
    rec.add_argument("--manifest", required=True, help="JSON list of intended units")
    rec.add_argument("--records", required=True, help="JSONL observed records")
    rec.add_argument("--scorer-id")
    rec.add_argument("--reported-score", type=float)
    rec.add_argument("--reported-convention",
                     choices=["resolved_only", "zero_policy", "naive_rows"])
    rec.add_argument("--allow-supersede-scored", action="store_true")
    rec.add_argument("--tolerance", type=float, default=1e-9)
    args = parser.parse_args(argv)

    def no_duplicate_keys(pairs):
        obj = {}
        for key, value in pairs:
            if key in obj:
                raise ValueError(f"duplicate JSON key: {key}")
            obj[key] = value
        return obj

    try:
        manifest = [ManifestUnit(**row) for row in
                    json.loads(Path(args.manifest).read_text(encoding="utf-8-sig"),
                               object_pairs_hook=no_duplicate_keys)]
        records = [ObservedRecord(**json.loads(
                       line, object_pairs_hook=no_duplicate_keys))
                   for line in
                   Path(args.records).read_text(encoding="utf-8-sig").split(chr(10)) if line.strip()]
        report = reconcile(manifest, records, Contract(
            scorer_id=args.scorer_id,
            reported_score=args.reported_score,
            reported_convention=args.reported_convention,
            allow_supersede_scored=args.allow_supersede_scored,
            tolerance=args.tolerance,
        ))
    except (OSError, ValueError, TypeError, OverflowError, RecursionError,
            json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report.to_dict(), indent=2))
    return 0 if report.verdict.value == "VERIFIED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
