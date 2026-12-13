"""Unit tests for auris.analysis.parsers.edgedata_parser."""

from __future__ import annotations

from pathlib import Path

import pytest

from auris.analysis.parsers.edgedata_parser import (
    EDGEDATA_OUTPUT_FILE,
    EdgeDataOutput,
    Interval,
    OutputParseError,
    parse_edgedata,
)

FIXTURES = Path(__file__).resolve().parents[3] / "fixtures"
SAMPLE = FIXTURES / "edgedata-output.sample.xml"
TRUNCATED = FIXTURES / "edgedata-output.truncated.sample.xml"

FIRST = Interval(begin_s=25200.0, end_s=25500.0)
SECOND = Interval(begin_s=25500.0, end_s=25800.0)


def write(tmp_path: Path, text: str, name: str = EDGEDATA_OUTPUT_FILE) -> Path:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def meandata(*intervals: str) -> str:
    return '<?xml version="1.0" encoding="UTF-8"?>\n<meandata>\n' + "".join(intervals) + "</meandata>\n"


def interval(*edges: str, begin: str = "25200.00", end: str = "25500.00") -> str:
    return f'  <interval begin="{begin}" end="{end}" id="edgedata">\n' + "".join(edges) + "  </interval>\n"


def edge(edge_id: str, **attributes: str) -> str:
    extra = "".join(f' {key}="{value}"' for key, value in attributes.items())
    return f'    <edge id="{edge_id}"{extra}/>\n'


@pytest.fixture(scope="module")
def sample() -> EdgeDataOutput:
    return parse_edgedata(SAMPLE)


# --- the committed sample (2 intervals x 101 edges) ------------------------------


def test_sample_counts(sample: EdgeDataOutput) -> None:
    assert sample.intervals == (FIRST, SECOND)
    assert len(sample.edges) == 101
    assert sample.internal_edges == {}
    assert all(len(rows) == 2 for rows in sample.edges.values())
    assert all(
        [row.interval for row in rows] == [FIRST, SECOND] for rows in sample.edges.values()
    )


def test_sample_values(sample: EdgeDataOutput) -> None:
    row = sample.edges["-375165665"][0]
    assert row.interval == FIRST
    assert row.sampled_seconds == pytest.approx(64.34)
    assert row.density == pytest.approx(266.67)
    assert row.lane_density == pytest.approx(133.33)
    assert row.occupancy == pytest.approx(10.64)
    assert row.speed_kmh == pytest.approx(1.45 * 3.6)  # SUMO writes m/s
    assert row.speed_relative == pytest.approx(0.13)
    assert row.traveltime_s == pytest.approx(3.10)
    assert row.waiting_time_s == pytest.approx(49.0)
    assert row.time_loss_s == pytest.approx(55.77)
    assert row.flow == pytest.approx(61.99)
    assert (row.departed, row.arrived, row.entered, row.left) == (3, 1, 16, 17)


def test_edge_ids_stay_strings(sample: EdgeDataOutput) -> None:
    # "-" marks the opposite direction, "#n" a split piece: both ids exist.
    assert "-388696206#2" in sample.edges
    assert "388696206#2" in sample.edges
    assert all(isinstance(edge_id, str) for edge_id in sample.edges)


def test_empty_edge_values_are_none_not_zero(sample: EdgeDataOutput) -> None:
    row = sample.edges["743358444#1"][0]
    assert row.sampled_seconds == 0.0
    assert row.speed_kmh is None
    assert row.density is None
    assert row.traveltime_s is None
    assert row.time_loss_s is None
    assert row.entered == 0


def test_jammed_edge_without_traveltime(sample: EdgeDataOutput) -> None:
    # SUMO leaves traveltime out for a jammed edge even though it has vehicles.
    row = sample.edges["-710571390#0"][0]
    assert row.traveltime_s is None
    assert row.speed_kmh is not None
    assert row.density == pytest.approx(266.67)


def test_accepts_str_path() -> None:
    assert len(parse_edgedata(str(SAMPLE)).edges) == 101


# --- internal edges --------------------------------------------------------------


def test_internal_edges_kept_apart(tmp_path: Path) -> None:
    path = write(
        tmp_path,
        meandata(
            interval(edge("100#0", speed="10.00"), edge(":J1_0", speed="5.00")),
            interval(edge(":J1_0", speed="4.00"), begin="25500.00", end="25800.00"),
        ),
    )
    result = parse_edgedata(path)
    assert set(result.edges) == {"100#0"}
    assert set(result.internal_edges) == {":J1_0"}
    assert [row.speed_kmh for row in result.internal_edges[":J1_0"]] == pytest.approx([18.0, 14.4])
    assert [row.interval for row in result.internal_edges[":J1_0"]] == [FIRST, SECOND]


def test_edge_missing_in_an_interval(tmp_path: Path) -> None:
    path = write(
        tmp_path,
        meandata(
            interval(edge("a"), edge("b")),
            interval(edge("a"), begin="25500.00", end="25800.00"),
        ),
    )
    result = parse_edgedata(path)
    assert len(result.edges["a"]) == 2
    assert [row.interval for row in result.edges["b"]] == [FIRST]


def test_unknown_attributes_and_elements_are_ignored(tmp_path: Path) -> None:
    path = write(
        tmp_path,
        meandata(interval(edge("a", newMetric="1.0", speed="1.00")), "  <note/>\n"),
    )
    result = parse_edgedata(path)
    assert result.edges["a"][0].speed_kmh == pytest.approx(3.6)


# --- broken or missing output ----------------------------------------------------


def test_truncated_fixture_raises() -> None:
    with pytest.raises(OutputParseError, match="truncated"):
        parse_edgedata(TRUNCATED)


def _sample_text() -> str:
    return SAMPLE.read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "cut",
    [
        pytest.param(lambda text: text[: text.index("</interval>") + len("</interval>")], id="after-first-interval"),
        pytest.param(lambda text: text[: text.rindex("</meandata>")], id="before-closing-root"),
        pytest.param(lambda text: text[: text.rindex("</meandata>") + 5], id="inside-closing-tag"),
        pytest.param(lambda text: text[: text.index("<meandata")], id="before-root"),
        pytest.param(lambda text: text[: text.index("<edge") + 20], id="inside-first-edge"),
    ],
)
def test_truncated_copies_raise(tmp_path: Path, cut) -> None:
    path = write(tmp_path, cut(_sample_text()))
    with pytest.raises(OutputParseError):
        parse_edgedata(path)


def test_empty_file_raises(tmp_path: Path) -> None:
    with pytest.raises(OutputParseError):
        parse_edgedata(write(tmp_path, ""))


def test_missing_file_raises(tmp_path: Path) -> None:
    with pytest.raises(OutputParseError, match="cannot read"):
        parse_edgedata(tmp_path / EDGEDATA_OUTPUT_FILE)


def test_directory_instead_of_file_raises(tmp_path: Path) -> None:
    with pytest.raises(OutputParseError, match="cannot read"):
        parse_edgedata(tmp_path)


@pytest.mark.parametrize(
    ("text", "message"),
    [
        pytest.param('<?xml version="1.0"?><routes/>', "root element", id="wrong-root"),
        pytest.param(meandata(), "no <interval>", id="no-interval"),
        pytest.param(meandata(interval(edge("a", speed="fast"))), "not a valid number", id="bad-float"),
        pytest.param(meandata(interval(edge("a", speed="nan"))), "not a valid number", id="nan"),
        pytest.param(meandata(interval(edge("a", density="inf"))), "not a valid number", id="inf"),
        pytest.param(meandata(interval(edge("a", entered="1.5"))), "not a valid number", id="bad-int"),
        pytest.param(meandata(interval(edge("a"), edge("a"))), "appears twice", id="duplicate-edge"),
        pytest.param(meandata(interval('    <edge speed="1.0"/>\n')), "without 'id'", id="edge-without-id"),
        pytest.param(meandata(interval(edge(""))), "without 'id'", id="empty-id"),
        pytest.param(meandata(edge("a")), "outside <interval>", id="edge-outside-interval"),
        pytest.param(
            meandata(interval(edge("a"), begin="25500.00", end="25200.00")),
            "not after begin",
            id="end-before-begin",
        ),
        pytest.param(
            meandata('  <interval end="25500.00"></interval>\n'), "without 'begin'", id="no-begin"
        ),
        pytest.param(
            meandata(interval(begin="x")), "is not a number", id="bad-begin"
        ),
        pytest.param(
            meandata("  <group>\n" + interval(edge("a")) + "  </group>\n"),
            "outside <meandata>",
            id="nested-interval",
        ),
    ],
)
def test_bad_content_raises(tmp_path: Path, text: str, message: str) -> None:
    with pytest.raises(OutputParseError, match=message):
        parse_edgedata(write(tmp_path, text))


def test_error_message_names_file_and_position(tmp_path: Path) -> None:
    path = write(tmp_path, meandata(interval(edge("a")))[:-20])
    with pytest.raises(OutputParseError) as info:
        parse_edgedata(path)
    assert EDGEDATA_OUTPUT_FILE in str(info.value)
    assert "line" in str(info.value)
    assert str(tmp_path) not in str(info.value)  # only the file name, not the full path


# --- unsafe XML ------------------------------------------------------------------


def test_rejects_external_entity(tmp_path: Path) -> None:
    secret = tmp_path / "secret.txt"
    secret.write_text("TOP-SECRET", encoding="utf-8")
    text = (
        '<?xml version="1.0"?>\n'
        f'<!DOCTYPE meandata [<!ENTITY xxe SYSTEM "{secret.as_uri()}">]>\n'
        '<meandata><interval begin="0" end="300">'
        '<edge id="a" note="&xxe;"/></interval></meandata>\n'
    )
    with pytest.raises(OutputParseError, match="forbidden XML") as info:
        parse_edgedata(write(tmp_path, text))
    assert "TOP-SECRET" not in str(info.value)


def test_rejects_entity_expansion_bomb(tmp_path: Path) -> None:
    text = (
        '<?xml version="1.0"?>\n<!DOCTYPE meandata [\n'
        '  <!ENTITY a "aaaaaaaaaa">\n'
        '  <!ENTITY b "&a;&a;&a;&a;&a;&a;&a;&a;&a;&a;">\n'
        '  <!ENTITY c "&b;&b;&b;&b;&b;&b;&b;&b;&b;&b;">\n'
        ']>\n<meandata><interval begin="0" end="300"><edge id="&c;"/></interval></meandata>\n'
    )
    with pytest.raises(OutputParseError, match="forbidden XML"):
        parse_edgedata(write(tmp_path, text))


def test_rejects_external_dtd(tmp_path: Path) -> None:
    text = (
        '<?xml version="1.0"?>\n'
        '<!DOCTYPE meandata SYSTEM "http://example.invalid/meandata.dtd">\n'
        '<meandata><interval begin="0" end="300"><edge id="a"/></interval></meandata>\n'
    )
    with pytest.raises(OutputParseError, match="forbidden XML"):
        parse_edgedata(write(tmp_path, text))


# --- read-only -------------------------------------------------------------------


def _snapshot(folder: Path) -> dict[Path, tuple[int, int]]:
    return {
        path: (path.stat().st_size, path.stat().st_mtime_ns)
        for path in sorted(folder.rglob("*"))
    }


def test_does_not_write(tmp_path: Path) -> None:
    job_dir = tmp_path / "jobs" / "5e6f7a8b-9c0d-4e1f-8a2b-3c4d5e6f7a8b"
    job_dir.mkdir(parents=True)
    write(job_dir, _sample_text())
    before = _snapshot(tmp_path)
    parse_edgedata(job_dir / EDGEDATA_OUTPUT_FILE)
    assert _snapshot(tmp_path) == before


def test_result_is_immutable(sample: EdgeDataOutput) -> None:
    row = sample.edges["-375165665"][0]
    with pytest.raises(AttributeError):
        row.speed_kmh = 0.0  # type: ignore[misc]
    assert isinstance(sample.edges["-375165665"], tuple)
