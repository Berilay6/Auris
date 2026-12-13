"""Integration test: the SCRUM-7 SUMO chain through the safe adaptor (SCRUM-24).

trips-10min.sample.xml -> duarouter -> routes.rou.xml -> sumo -> edgedata-output.xml

Uses the real SUMO in the test image, the committed base network and seed 42.
"""

from __future__ import annotations

import re
import string
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from auris.analysis.parsers.edgedata_parser import EDGEDATA_OUTPUT_FILE, parse_edgedata
from auris.storage.atomic import atomic_write_bytes, atomic_write_text
from auris.storage.layout import DataLayout
from auris.sumo import tools

pytestmark = pytest.mark.integration

REPO_ROOT = Path(__file__).resolve().parents[3]
BASE_NET = REPO_ROOT / "auris-data" / "base_network" / "base.net.xml"
SUMO_CONFIG = REPO_ROOT / "config" / "sumo"
TRIPS = Path(__file__).resolve().parents[1] / "fixtures" / "trips-10min.sample.xml"
BEGIN, END, SEED = 25200, 25800, 42  # 07:00-07:10


def _copy(source: Path, target: Path) -> None:
    atomic_write_bytes(target, source.read_bytes())


def _prepare_job(layout: DataLayout) -> Path:
    """Make a job folder like scripts/manual_sumo_run.sh does (steps 1 and 2)."""
    net = layout.base_network_dir() / "base.net.xml"
    if not net.exists():
        _copy(BASE_NET, net)
    job_dir = layout.job_dir(str(uuid.uuid4()))
    _copy(TRIPS, job_dir / "trips.trips.xml")
    _copy(SUMO_CONFIG / "edgedata.add.xml", job_dir / "edgedata.add.xml")
    template = string.Template((SUMO_CONFIG / "sumo.sumocfg.template").read_text(encoding="utf-8"))
    atomic_write_text(
        job_dir / "sumo.sumocfg",
        template.substitute(
            net_file=str(net), route_file="routes.rou.xml", begin=BEGIN, end=END, seed=SEED
        ),
    )
    return job_dir


def _run_chain(layout: DataLayout, job_dir: Path) -> None:
    """duarouter, then sumo, both through the adaptor."""
    net = layout.base_network_dir() / "base.net.xml"
    tools.duarouter(
        job_dir,
        [
            "--net-file", str(net),
            "--route-files", "trips.trips.xml",
            "--output-file", "routes.rou.xml",
            "--seed", str(SEED),
            "--no-step-log",
        ],
        config=None,  # duarouter.duarcfg is still empty (filled by the demand task)
        job_id=job_dir.name,
    )
    tools.sumo(job_dir, "sumo.sumocfg", job_id=job_dir.name)


def _without_header(path: Path) -> str:
    """File text without the first comment; SUMO writes the run time there."""
    return re.sub(r"<!--.*?-->", "", path.read_text(encoding="utf-8"), count=1, flags=re.DOTALL)


# The SCRUM-7 chain runs through the adaptor and writes the expected files.
def test_scrum7_chain_runs_through_adaptor(auris_data_dir: Path) -> None:
    layout = DataLayout(auris_data_dir)
    job_dir = _prepare_job(layout)
    _run_chain(layout, job_dir)

    intervals = ET.parse(job_dir / "edgedata-output.xml").getroot().findall("interval")
    assert intervals, "edgedata-output.xml has no <interval>"
    assert (job_dir / "routes.rou.xml").is_file()
    assert (job_dir / "logs" / "duarouter.log").is_file()
    sumo_log = (job_dir / "logs" / "sumo.log").read_text(encoding="utf-8")
    assert "Inserted" in sumo_log  # vehicle statistics from duration-log.statistics
    assert not (job_dir / "sumo.log").exists()  # the template has no <log> entry any more


# The edgedata parser reads the real SUMO output of the chain.
def test_chain_output_is_parsed(auris_data_dir: Path) -> None:
    layout = DataLayout(auris_data_dir)
    job_dir = _prepare_job(layout)
    _run_chain(layout, job_dir)

    result = parse_edgedata(job_dir / EDGEDATA_OUTPUT_FILE)

    assert [(i.begin_s, i.end_s) for i in result.intervals] == [(25200.0, 25500.0), (25500.0, 25800.0)]
    # excludeEmpty="false": every normal edge of the network is written in every interval.
    net_edges = {
        e.get("id")
        for e in ET.parse(BASE_NET).getroot().iter("edge")
        if e.get("function") != "internal"
    }
    assert set(result.edges) == net_edges
    assert all(len(rows) == 2 for rows in result.edges.values())
    assert result.internal_edges == {}  # withInternal="false"
    assert any(row.entered for rows in result.edges.values() for row in rows)


# Two runs with the same inputs and seed give the same routes and edge data.
def test_scrum7_chain_is_reproducible(auris_data_dir: Path) -> None:
    layout = DataLayout(auris_data_dir)
    first, second = _prepare_job(layout), _prepare_job(layout)
    _run_chain(layout, first)
    _run_chain(layout, second)
    for name in ("routes.rou.xml", "edgedata-output.xml"):
        assert _without_header(first / name) == _without_header(second / name), name
