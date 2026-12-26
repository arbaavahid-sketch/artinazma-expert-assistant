"""Build a download inventory from the existing Drive metadata snapshot."""

import argparse
import csv
import re
from collections import defaultdict
from pathlib import Path

from astm_link_service import normalize_astm_designation
from standard_download_import import _write_registry


def build_inventory(source: Path) -> tuple[dict, list[str], int]:
    versions = defaultdict(list)
    unmatched = 0
    with source.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            if row["folder_path"] != "ASTM Standards" or row["mime_type"] != "application/pdf":
                continue
            designation = f"{row['primary_astm_code']}-{row['edition_year']}{row['edition_suffix']}"
            if row["reapproval_year"]:
                designation += f"({row['reapproval_year']})"
            designation = normalize_astm_designation(designation + row["reapproval_suffix"])
            if not designation:
                unmatched += 1
                continue
            versions[designation].append((row["drive_id"], row["md5_checksum"].lower()))

    entries = {}
    held = []
    for designation, files in sorted(versions.items()):
        if len({checksum for _, checksum in files}) != 1 or any(
            not re.fullmatch(r"[A-Za-z0-9_-]+", file_id) or not re.fullmatch(r"[a-f0-9]{32}", checksum)
            for file_id, checksum in files
        ):
            held.append(designation)
            continue
        file_id, checksum = min(files)
        entries[designation] = {
            "distribution": "astm_inventory",
            "drive_file_id": file_id,
            "md5_checksum": checksum,
        }
    return entries, held, unmatched


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    entries, held, unmatched = build_inventory(args.source)
    _write_registry(args.output, entries)
    print(f"Matched editions: {len(entries)}; conflicting or incomplete: {len(held)}; unmatched PDFs: {unmatched}")
