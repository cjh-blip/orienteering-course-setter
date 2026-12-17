"""CLI dictionary lookup for IOF 2024 control-description symbols."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from iof_cd_2024 import DEFAULT_DICTIONARY, load_dictionary, lookup


def main() -> None:
    parser = argparse.ArgumentParser(description="Query IOF 2024 control-description symbols like a dictionary")
    parser.add_argument("--q", help="code, old 2018 alias, English/Chinese name, or map symbol number")
    parser.add_argument("--code", help="exact code or legacy alias")
    parser.add_argument("--standard", choices=["2018", "legacy", "2024"], default="2024")
    parser.add_argument("--json", type=Path, default=DEFAULT_DICTIONARY, help="override dictionary JSON path")
    parser.add_argument("--list-columns", action="store_true")
    args = parser.parse_args()

    data = load_dictionary(args.json)
    if args.list_columns:
        print(json.dumps(data.get("columns", {}), ensure_ascii=False, indent=2))
        return

    query = args.code or args.q
    if not query:
        parser.error("provide --q, --code, or --list-columns")
    print(json.dumps(lookup(query, args.standard, data), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
