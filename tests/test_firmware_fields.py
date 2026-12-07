"""Firmware compatibility: the fields the dashboard reads must be in the printer's replies.

tests/fixtures/firmware-<version>.json holds a real /detail and /product reply per firmware
(identifying values replaced: IP, MAC, register codes). When the firmware changes, add a new
snapshot; this test then says which fields the dashboard depends on went missing, and a diff of
two snapshots shows what the firmware added.
"""
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SNAPSHOTS = sorted((ROOT / "tests" / "fixtures").glob("firmware-*.json"))

# Fields of /detail's "detail" object that server.py reads directly (d.get("...")).
READ = sorted(set(re.findall(r"""\bd\.get\(["']([A-Za-z]+)["']""", (ROOT / "server.py").read_text())))


def test_server_reads_detail_fields():
    assert "status" in READ and "nozzleTemps" in READ  # the regex still finds the reads


@pytest.mark.parametrize("snap", SNAPSHOTS, ids=lambda p: p.stem)
def test_snapshot_has_every_field_the_dashboard_reads(snap):
    detail = json.loads(snap.read_text())["/detail"]["detail"]
    missing = [k for k in READ if k not in detail]
    assert not missing, f"{snap.name} lacks {missing}"


@pytest.mark.parametrize("snap", SNAPSHOTS, ids=lambda p: p.stem)
def test_snapshot_is_scrubbed(snap):
    text = snap.read_text()
    assert not re.search(r"\b(?:10|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d+\.\d+", text)
    macs = re.findall(r"(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}", text)
    assert set(macs) <= {"00:00:5E:00:53:01"}
