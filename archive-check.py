"""Create or verify a local completeness receipt for a Nostr NDJSON export."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys


def summarize(path):
    digest = hashlib.sha256()
    byte_count = 0
    event_ids = set()
    event_count = 0
    with path.open("rb") as archive:
        for line_number, line in enumerate(archive, start=1):
            digest.update(line)
            byte_count += len(line)
            if not line.strip():
                continue
            try:
                event = json.loads(line)
            except (UnicodeDecodeError, json.JSONDecodeError) as error:
                raise ValueError(f"Line {line_number}: malformed JSON") from error
            event_id = event.get("id") if isinstance(event, dict) else None
            if not isinstance(event_id, str) or not re.fullmatch(r"[0-9a-f]{64}", event_id):
                raise ValueError(f"Line {line_number}: expected a Nostr event ID")
            event_ids.add(event_id)
            event_count += 1
    return {
        "version": 1,
        "sha256": digest.hexdigest(),
        "bytes": byte_count,
        "events": event_count,
        "unique_event_ids": len(event_ids),
    }


def read_receipt(path):
    receipt = json.loads(path.read_text(encoding="utf-8"))
    fields = {"version", "sha256", "bytes", "events", "unique_event_ids"}
    if not isinstance(receipt, dict) or receipt.keys() != fields:
        raise ValueError("Expected the fields of an archive receipt")
    if type(receipt["version"]) is not int or receipt["version"] != 1:
        raise ValueError("Expected archive receipt version 1")
    digest = receipt["sha256"]
    if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise ValueError("Expected a lowercase SHA-256 digest in the receipt")
    for field in ("bytes", "events", "unique_event_ids"):
        if type(receipt[field]) is not int or receipt[field] < 0:
            raise ValueError(f"Expected a nonnegative integer for receipt field {field!r}")
    if receipt["unique_event_ids"] > receipt["events"]:
        raise ValueError("Receipt has more unique IDs than events")
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("seal", "verify"))
    parser.add_argument("archive", type=Path)
    parser.add_argument("receipt", type=Path)
    args = parser.parse_args()
    try:
        if args.archive.resolve() == args.receipt.resolve():
            raise ValueError("The receipt must have a separate path")
        actual = summarize(args.archive)
        if args.action == "seal":
            with args.receipt.open("x", encoding="utf-8") as receipt:
                json.dump(actual, receipt, indent=2)
                receipt.write("\n")
        else:
            expected = read_receipt(args.receipt)
            if expected != actual:
                print("MISMATCH: archive differs from its original receipt", file=sys.stderr)
                return 1
        print(f"{args.action}: {actual['events']} rows, {actual['unique_event_ids']} unique IDs")
        return 0
    except (OSError, ValueError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
