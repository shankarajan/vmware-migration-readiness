"""Usage: python -m readiness inventory.csv [--wave-size 25] [--json]"""

import argparse
import json
import sys
from dataclasses import asdict

from .assess import InventoryError, assess, load


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="readiness", description="Check migration readiness.")
    parser.add_argument("inventory")
    parser.add_argument("--wave-size", type=int, default=25, help="most VMs in one wave")
    parser.add_argument("--json", action="store_true", help="print JSON")
    args = parser.parse_args(argv)
    try:
        vms = load(args.inventory)
        result = assess(vms, args.wave_size)
    except (OSError, InventoryError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(asdict(result), indent=2))
    else:
        print(f"{len(vms)} virtual machines, {len(result.issues)} issues")
        for issue in result.issues:
            print(f"  {issue.level:<8} {issue.vm}: {issue.message}")
        for number, apps in enumerate(result.waves, start=1):
            print(f"Wave {number}: {', '.join(apps)}")
        if result.held:
            print(f"Held: {', '.join(result.held)}")
    return 1 if result.held else 0


if __name__ == "__main__":
    raise SystemExit(main())
