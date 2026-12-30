# vmware-migration-readiness

[![tests](https://github.com/shankarajan/vmware-migration-readiness/actions/workflows/tests.yml/badge.svg)](https://github.com/shankarajan/vmware-migration-readiness/actions/workflows/tests.yml)

Find the virtual machines that will stall a VMware migration before you schedule it. This tool reads a vSphere inventory, lists blockers in plain words, and groups what is ready into migration waves. It works the same whether you are moving to Nutanix AHV, Hyper-V, Azure or AWS.

**Jump to:** [Start](#start) · [Architecture](#architecture) · [Checks](#what-it-checks) · [Waves](#how-waves-are-built) · [Your own inventory](#use-your-own-inventory) · [Reference](#command-reference) · [Cutover checklist](#cutover-checklist) · [Limits](#limits) · [Vendor documentation](#vendor-documentation)

## Start

Requires Python 3.11 or later and has no dependencies.

```bash
git clone https://github.com/shankarajan/vmware-migration-readiness.git
cd vmware-migration-readiness
python -m readiness examples/inventory.csv
```

```text
6 virtual machines, 7 issues
  WARNING  web-02: 2 snapshot(s): consolidate first
  WARNING  wiki-01: no owner to approve cutover
  BLOCKER  sql-01: raw device mapping: plan a separate data move
  BLOCKER  sql-01: shared disk: move the guest cluster as a unit
  BLOCKER  sql-02: raw device mapping: plan a separate data move
  BLOCKER  sql-02: shared disk: move the guest cluster as a unit
  BLOCKER  gpu-01: passthrough device: confirm matching hardware on the target
Wave 1: wiki, storefront
Held: billing, imaging
```

## Architecture

![Workflow from a vCenter inventory, through assessment and migration tools, to the target platform](docs/architecture.svg)

Open and edit in draw.io: [architecture](https://app.diagrams.net/#Uhttps%3A%2F%2Fraw.githubusercontent.com%2Fshankarajan%2Fvmware-migration-readiness%2Fmain%2Fdocs%2Farchitecture.drawio) · [workflow](https://app.diagrams.net/#Uhttps%3A%2F%2Fraw.githubusercontent.com%2Fshankarajan%2Fvmware-migration-readiness%2Fmain%2Fdocs%2Fworkflow.drawio)

![From inventory to migration waves, as a flowchart](docs/workflow.svg)

## What it checks

| Check | Level | Why it matters | What to do |
|---|---|---|---|
| Raw device mapping | Blocker | The disk points at a storage array, so it is not a normal virtual disk | Convert it, or copy the data separately |
| Shared disk | Blocker | Clustered guests must move together | Rebuild the cluster on the target, or replicate at the application level |
| Passthrough device | Blocker | The VM is tied to physical hardware such as a GPU | Confirm the target has a supported device |
| Virtual TPM | Blocker | Encryption keys may not follow the VM | Save recovery keys, and test one VM first |
| No application | Blocker | It cannot be grouped safely | Find out what it belongs to |
| Snapshots | Warning | Many migration tools create their own snapshots | Consolidate first |
| No owner | Warning | Nobody can approve cutover | Assign one |
| Unknown guest system | Warning | Support on the target is unclear | Check the vendor's compatibility list |

"Blocker" means stop and decide. Some tools can handle some of these cases, so check yours.

## How waves are built

1. VMs are grouped by application, and an application is never split.
2. If one VM is blocked, its whole application is held.
3. The rest go smallest first by total disk size, so early waves are quick to undo.
4. A new wave starts when the next application would pass the size limit.

This is a starting order. Adjust it for business calendars, dependencies between applications and team capacity.

## Use your own inventory

[`scripts/Export-Inventory.ps1`](scripts/Export-Inventory.ps1) creates the file with VMware PowerCLI. It only reads from vCenter.

```powershell
Connect-VIServer vcenter.example.com
./scripts/Export-Inventory.ps1 -Path inventory.csv
```

Use an account with only the Read-only role. The script reads the application and owner from vSphere tags in categories named `Application` and `Owner`, and you can choose other names.

> The script has not yet been run by the author against a live vCenter for this repository. Try it on a small test inventory and compare the result with the vSphere Client.

You can also build the file by hand or from another export. It needs these columns:

| Column | Value |
|---|---|
| `name` | Unique VM name |
| `application`, `owner` | Text, may be empty |
| `guest_os`, `firmware` | Text, may be empty |
| `disk_gb`, `snapshots` | Numbers |
| `raw_device_mapping`, `shared_disk`, `passthrough_device`, `virtual_tpm` | `true` or `false` |

## Command reference

| Option | Meaning |
|---|---|
| `--wave-size 25` | Most VMs in one wave. A larger application still gets its own wave |
| `--json` | Print JSON for other tools |

| Exit code | Meaning |
|---|---|
| 0 | Every application is ready |
| 1 | At least one application is held |
| 2 | The inventory could not be read |

## Cutover checklist

- [ ] Restore from backup tested for this application
- [ ] IP addresses, DNS records and firewall rules recorded
- [ ] Target drivers installed where the platform needs them
- [ ] Backup, monitoring and security agents ready on the target
- [ ] Owner available to test and sign off
- [ ] Source VM powered off and kept unchanged until an agreed date
- [ ] Decision made on what happens to new data if you roll back

## Full guides for each target

- [VMware to Nutanix AHV](https://github.com/shankarajan/vmware-to-nutanix-ahv): hardware, vendors, build, cutover and faults
- [VMware to Azure](https://github.com/shankarajan/vmware-to-azure) and [VMware to AWS](https://github.com/shankarajan/vmware-to-aws): landing zone, replication, cutover and faults

## Staying on VMware for now?

The [VMware, VCF and NSX use cases](https://github.com/shankarajan/enterprise-ops-skills/blob/main/examples/vmware-use-cases.md) cover upgrades, patching and firewall review.

## Limits

- It does not check performance, network dependencies, licensing or guest support on the target.
- It does not migrate anything. Use the vendor's migration tool.
- Results are only as good as the inventory, so export again close to the migration date.

Treat a real inventory as confidential. It describes your environment, so do not commit it to a public repository.

## File tree

```text
vmware-migration-readiness/
├── .github/workflows/tests.yml    runs the tests on every change
├── docs/               diagrams, as images and editable draw.io files
├── examples/inventory.csv         fictional data to try
├── readiness/
│   ├── assess.py                  checks and wave planning
│   └── __main__.py                the command line
├── scripts/Export-Inventory.ps1   read-only PowerCLI export
├── tests/test_readiness.py
└── LICENSE
```

Run the tests with `python -m pip install pytest` and `python -m pytest`.

## Vendor documentation

- [Azure Migrate: support matrix for VMware](https://learn.microsoft.com/en-us/azure/migrate/migrate-support-matrix-vmware-migration?view=migrate)
- [Azure Migrate: agentless and agent-based methods](https://learn.microsoft.com/en-us/azure/migrate/vmware/server-migrate-overview)
- [Azure Migrate: how agentless replication uses snapshots](https://learn.microsoft.com/en-us/azure/migrate/concepts-vmware-agentless-migration)
- [VMware security and compliance guidelines](https://github.com/vmware/vcf-security-and-compliance-guidelines)
- [Nutanix automation with Ansible](https://github.com/nutanix/nutanix.ansible)

## Questions and contributions

Issues and pull requests are welcome. Please use made-up names, never a real inventory. If this helped you, a star helps others find it.

## License and trademarks

[MIT](LICENSE). This is an independent project, not affiliated with or endorsed by Broadcom, Nutanix, Microsoft or Amazon. Diagrams were made with draw.io. Product names and icons belong to their owners.
