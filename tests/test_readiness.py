import pytest

from readiness import InventoryError, assess, load
from readiness.__main__ import main

EXAMPLE = "examples/inventory.csv"


def vm(name, application="app", **changes):
    return {
        "name": name, "application": application, "owner": "team", "guest_os": "Linux",
        "firmware": "efi", "disk_gb": 100.0, "snapshots": 0, "raw_device_mapping": False,
        "shared_disk": False, "passthrough_device": False, "virtual_tpm": False, **changes,
    }


def test_clean_inventory_has_no_issues():
    result = assess([vm("a"), vm("b")])
    assert (result.issues, result.waves, result.held) == ([], [["app"]], [])


@pytest.mark.parametrize(
    "field", ["raw_device_mapping", "shared_disk", "passthrough_device", "virtual_tpm"]
)
def test_one_blocked_vm_holds_its_whole_application(field):
    result = assess([vm("a", **{field: True}), vm("b"), vm("c", "other")])
    assert result.held == ["app"]
    assert result.waves == [["other"]]


def test_vm_without_application_is_held():
    assert assess([vm("a", "")]).held == ["(none) a"]


@pytest.mark.parametrize("change", [{"owner": ""}, {"snapshots": 1}, {"guest_os": ""}])
def test_warnings_do_not_hold(change):
    result = assess([vm("a", **change)])
    assert [issue.level for issue in result.issues] == ["WARNING"]
    assert result.waves == [["app"]]


def test_waves_keep_applications_whole_and_start_small():
    vms = [vm("a", "big", disk_gb=900.0), vm("b", "big"), vm("c", "small"), vm("d", "mid"), vm("e", "mid")]
    assert assess(vms, wave_size=3).waves == [["small", "mid"], ["big"]]


def test_application_larger_than_a_wave_gets_its_own():
    assert assess([vm(str(n)) for n in range(5)], wave_size=2).waves == [["app"]]


def test_example(capsys):
    assert len(load(EXAMPLE)) == 6
    assert main([EXAMPLE]) == 1
    assert "Held: billing, imaging" in capsys.readouterr().out


@pytest.mark.parametrize("old,new", [("false", "maybe"), ("80", "big"), ("web-02", "web-01"), ("owner", "x")])
def test_bad_inventory_is_rejected(tmp_path, old, new):
    text = open(EXAMPLE, encoding="utf-8").read()
    path = tmp_path / "bad.csv"
    path.write_text(text.replace(old, new, 1))
    assert main([str(path)]) == 2
