from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

COLUMNS = (
    "name", "application", "owner", "guest_os", "firmware", "disk_gb", "snapshots",
    "raw_device_mapping", "shared_disk", "passthrough_device", "virtual_tpm",
)
BLOCKERS = {
    "raw_device_mapping": "raw device mapping: plan a separate data move",
    "shared_disk": "shared disk: move the guest cluster as a unit",
    "passthrough_device": "passthrough device: confirm matching hardware on the target",
    "virtual_tpm": "virtual TPM: keys may not move, so secure recovery keys first",
}


class InventoryError(ValueError):
    """The inventory cannot be read."""


@dataclass(frozen=True)
class Issue:
    vm: str
    level: str
    message: str


@dataclass(frozen=True)
class Assessment:
    issues: list[Issue]
    waves: list[list[str]]
    held: list[str]


def _flag(row: dict, column: str) -> bool:
    value = row[column].strip().lower()
    if value not in {"true", "false"}:
        raise InventoryError(f"{row['name']}: {column} must be true or false")
    return value == "true"


def load(path: str | Path) -> list[dict]:
    """Read the inventory and convert each column to its type."""
    with open(path, newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        missing = [name for name in COLUMNS if name not in (reader.fieldnames or [])]
        if missing:
            raise InventoryError("missing columns: " + ", ".join(missing))
        vms = []
        for row in reader:
            try:
                numbers = {"disk_gb": float(row["disk_gb"]), "snapshots": int(row["snapshots"])}
            except (TypeError, ValueError) as error:
                raise InventoryError(f"{row['name']}: {error}") from error
            vms.append({**row, **numbers, **{name: _flag(row, name) for name in BLOCKERS}})
    names = [vm["name"] for vm in vms]
    if len(names) != len(set(names)):
        raise InventoryError("virtual machine names must be unique")
    return vms


def assess(vms: list[dict], wave_size: int = 25) -> Assessment:
    """List issues, then fill waves with whole applications, smallest first."""
    if wave_size < 1:
        raise InventoryError("wave size must be at least 1")
    issues: list[Issue] = []
    apps: dict[str, list[dict]] = {}
    for vm in vms:
        name, app = vm["name"], vm["application"].strip()
        for column, message in BLOCKERS.items():
            if vm[column]:
                issues.append(Issue(name, "BLOCKER", message))
        if not app:
            issues.append(Issue(name, "BLOCKER", "no application: it cannot be placed in a wave"))
        if not vm["owner"].strip():
            issues.append(Issue(name, "WARNING", "no owner to approve cutover"))
        if vm["snapshots"]:
            issues.append(Issue(name, "WARNING", f"{vm['snapshots']} snapshot(s): consolidate first"))
        if not vm["guest_os"].strip():
            issues.append(Issue(name, "WARNING", "unknown guest system: check target support"))
        apps.setdefault(app or f"(none) {name}", []).append(vm)

    blocked = {issue.vm for issue in issues if issue.level == "BLOCKER"}
    held = sorted(app for app, group in apps.items() if any(vm["name"] in blocked for vm in group))
    ready = sorted(
        (app for app in apps if app not in held),
        key=lambda app: (sum(vm["disk_gb"] for vm in apps[app]), app),
    )
    waves: list[list[str]] = []
    count = 0
    for app in ready:
        size = len(apps[app])
        if not waves or count + size > wave_size:
            waves.append([])
            count = 0
        waves[-1].append(app)
        count += size
    return Assessment(issues, waves, held)
