"""Unit tests for auris.storage.scenario_store (SCRUM-26).

Every test uses DataLayout(tmp_path), never the real auris-data folder.
Intervention limits come from the committed config/interventions.yaml
(AURIS_CONFIG_DIR=/config in auris-tests).
"""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from pydantic import ValidationError

from auris.core.errors import NotFoundError
from auris.domain import SCENARIO_FILE, Intervention, Scenario, ScenarioType
from auris.network.copy_manager import MODIFIED_NETWORK_FILE, MODIFIED_NETWORK_META_FILE
from auris.storage import atomic
from auris.storage.layout import DataLayout, InvalidIdError
from auris.storage.scenario_store import ScenarioStore

T0 = datetime(2026, 12, 23, 9, 0, tzinfo=UTC)
UNKNOWN_ID = "3f2a9c1e-7b4d-4e2a-9f1c-0d8e6a5b4c3d"


@pytest.fixture
def layout(tmp_path: Path) -> DataLayout:
    return DataLayout(tmp_path)


@pytest.fixture
def store(layout: DataLayout) -> ScenarioStore:
    return ScenarioStore(layout)


def lane_change(lane_count: int = 2) -> Intervention:
    return Intervention.model_validate(
        {
            "interventionId": str(uuid.uuid4()),
            "interventionType": "LANE_CLOSURE_OR_ADDITION",
            "targetElementId": "-388696206#2",
            "params": {"laneCount": lane_count},
        }
    )


def read_file(layout: DataLayout, scenario_id: str) -> dict:
    path = layout.scenario_dir(scenario_id) / SCENARIO_FILE
    return json.loads(path.read_text(encoding="utf-8"))


# --------------------------------------------------------------------------- full life cycle


# The acceptance path: create -> read -> add/remove interventions -> delete.
def test_create_read_add_remove_delete(store: ScenarioStore, layout: DataLayout) -> None:
    created = store.create("Lexington lane closure", description="AM peak", now=T0)
    assert uuid.UUID(created.scenario_id).version == 4
    assert created.scenario_type is ScenarioType.INTERVENTION
    assert created.interventions == []
    assert store.get(created.scenario_id) == created

    first, second = lane_change(2), lane_change(0)
    store.add_intervention(created.scenario_id, first)
    updated = store.add_intervention(created.scenario_id, second)
    assert [i.intervention_id for i in updated.interventions] == [
        first.intervention_id,
        second.intervention_id,
    ]
    assert store.get(created.scenario_id) == updated

    after_remove = store.remove_intervention(created.scenario_id, first.intervention_id)
    assert [i.intervention_id for i in after_remove.interventions] == [second.intervention_id]

    store.delete(created.scenario_id)
    assert not layout.scenario_dir(created.scenario_id).exists()
    with pytest.raises(NotFoundError):
        store.get(created.scenario_id)


# The file holds the domain model as camelCase JSON, written by to_json_dict().
def test_file_format(store: ScenarioStore, layout: DataLayout) -> None:
    created = store.create("Test", now=T0)
    data = read_file(layout, created.scenario_id)
    assert data == created.to_json_dict()
    assert data["createdAt"] == "2026-12-23T09:00:00Z"
    assert data["scenarioType"] == "INTERVENTION"


# Every created scenario gets its own new id.
def test_ids_are_unique(store: ScenarioStore) -> None:
    ids = {store.create(f"S{n}").scenario_id for n in range(5)}
    assert len(ids) == 5


# A bad name is refused before anything is written.
def test_create_rejects_bad_name(store: ScenarioStore, layout: DataLayout) -> None:
    with pytest.raises(ValidationError):
        store.create("")
    assert not layout.scenarios_dir().exists()


# --------------------------------------------------------------------------- unknown and bad ids


# Unknown ids raise NotFoundError (HTTP 404 at the API) in every operation.
@pytest.mark.parametrize(
    "call",
    [
        lambda s: s.get(UNKNOWN_ID),
        lambda s: s.delete(UNKNOWN_ID),
        lambda s: s.add_intervention(UNKNOWN_ID, lane_change()),
        lambda s: s.remove_intervention(UNKNOWN_ID, UNKNOWN_ID),
        lambda s: s.set_active(UNKNOWN_ID),
    ],
    ids=["get", "delete", "add", "remove", "set_active"],
)
def test_unknown_scenario(store: ScenarioStore, call) -> None:
    with pytest.raises(NotFoundError) as info:
        call(store)
    assert info.value.kind == "scenario"
    assert info.value.item_id == UNKNOWN_ID


# Removing an intervention the scenario does not have names the intervention, not the scenario.
def test_unknown_intervention(store: ScenarioStore) -> None:
    created = store.create("Test")
    with pytest.raises(NotFoundError) as info:
        store.remove_intervention(created.scenario_id, UNKNOWN_ID)
    assert info.value.kind == "intervention"


# A folder without scenario.json (for example a working copy alone) is not a scenario.
def test_folder_without_file_is_not_found(store: ScenarioStore, layout: DataLayout) -> None:
    layout.scenario_dir(UNKNOWN_ID).mkdir(parents=True)
    with pytest.raises(NotFoundError):
        store.get(UNKNOWN_ID)


# Bad ids stay a bad request (InvalidIdError, HTTP 400), never a path outside the data root.
@pytest.mark.parametrize("bad_id", ["../x", "abc", UNKNOWN_ID.upper()])
def test_bad_id(store: ScenarioStore, bad_id: str) -> None:
    with pytest.raises(InvalidIdError):
        store.get(bad_id)


# --------------------------------------------------------------------------- model rules


# A BASELINE scenario never gets interventions; its file is unchanged.
def test_baseline_refuses_interventions(store: ScenarioStore, layout: DataLayout) -> None:
    baseline = store.create("Baseline", scenario_type=ScenarioType.BASELINE)
    before = read_file(layout, baseline.scenario_id)
    with pytest.raises(ValidationError):
        store.add_intervention(baseline.scenario_id, lane_change())
    assert read_file(layout, baseline.scenario_id) == before


# The same intervention id cannot be added twice.
def test_repeated_intervention_id(store: ScenarioStore) -> None:
    created = store.create("Test")
    item = lane_change()
    store.add_intervention(created.scenario_id, item)
    with pytest.raises(ValidationError):
        store.add_intervention(created.scenario_id, item)
    assert len(store.get(created.scenario_id).interventions) == 1


# --------------------------------------------------------------------------- interrupted writes


# If the write is cut off, the old scenario.json is still complete and no temp file is left.
def test_interrupted_write_keeps_old_file(
    store: ScenarioStore, layout: DataLayout, monkeypatch: pytest.MonkeyPatch
) -> None:
    created = store.create("Test")
    before = read_file(layout, created.scenario_id)

    def broken_replace(src, dst) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(atomic.os, "replace", broken_replace)
    with pytest.raises(OSError):
        store.add_intervention(created.scenario_id, lane_change())
    monkeypatch.undo()

    assert read_file(layout, created.scenario_id) == before
    assert [p.name for p in layout.scenario_dir(created.scenario_id).iterdir()] == [SCENARIO_FILE]
    assert store.get(created.scenario_id).interventions == []


# --------------------------------------------------------------------------- listing


# Scenarios are listed oldest first.
def test_list_oldest_first(store: ScenarioStore) -> None:
    later = store.create("Later", now=T0 + timedelta(minutes=5))
    earlier = store.create("Earlier", now=T0)
    assert [s.scenario_id for s in store.list_all()] == [earlier.scenario_id, later.scenario_id]


# Without a scenarios folder the list is empty.
def test_list_empty(store: ScenarioStore) -> None:
    assert store.list_all() == []


# Temp files, hidden names, non-id names and folders without scenario.json are skipped.
def test_list_skips_other_entries(store: ScenarioStore, layout: DataLayout) -> None:
    created = store.create("Real")
    area = layout.scenarios_dir()
    (area / ".gitkeep").write_text("")
    (area / f".{SCENARIO_FILE}.abc.tmp").write_text("{")
    (area / "notes").mkdir()
    layout.scenario_dir(UNKNOWN_ID).mkdir()
    assert [s.scenario_id for s in store.list_all()] == [created.scenario_id]


# --------------------------------------------------------------------------- delete


# Deleting also removes the working network copy, through CopyManager.
def test_delete_removes_working_copy(store: ScenarioStore, layout: DataLayout) -> None:
    created = store.create("Test")
    folder = layout.scenario_dir(created.scenario_id)
    (folder / MODIFIED_NETWORK_FILE).write_text("<net/>")
    (folder / MODIFIED_NETWORK_META_FILE).write_text("{}")
    store.delete(created.scenario_id)
    assert not folder.exists()


# The working copy is deleted by CopyManager (notes/backend/network.md), before the folder.
def test_delete_calls_copy_manager(layout: DataLayout) -> None:
    calls: list[tuple[str, bool]] = []

    class RecordingCopyManager:
        def delete_working_copy(self, scenario_id: str) -> bool:
            calls.append((scenario_id, layout.scenario_dir(scenario_id).exists()))
            return False

    store = ScenarioStore(layout, copy_manager=RecordingCopyManager())
    created = store.create("Test")
    store.delete(created.scenario_id)
    assert calls == [(created.scenario_id, True)]


# Deleting one scenario leaves the others alone.
def test_delete_leaves_other_scenarios(store: ScenarioStore) -> None:
    kept = store.create("Kept")
    gone = store.create("Gone")
    store.delete(gone.scenario_id)
    assert [s.scenario_id for s in store.list_all()] == [kept.scenario_id]


# --------------------------------------------------------------------------- active scenario


# At start there is no active scenario: the UI shows the base map.
def test_no_active_at_start(store: ScenarioStore) -> None:
    store.create("Test")
    assert store.get_active() is None


# Creating a scenario does not make it active; set_active() does.
def test_set_and_get_active(store: ScenarioStore) -> None:
    first = store.create("First")
    second = store.create("Second")
    assert store.get_active() is None
    assert store.set_active(first.scenario_id) == first
    assert store.get_active() == first
    store.set_active(second.scenario_id)
    assert store.get_active() == second


# The active scenario is shown with its latest interventions.
def test_active_reads_current_file(store: ScenarioStore) -> None:
    created = store.create("Test")
    store.set_active(created.scenario_id)
    updated = store.add_intervention(created.scenario_id, lane_change())
    assert store.get_active() == updated


# Another store object on the same data root sees the same active scenario (one per API process).
def test_active_shared_by_stores_on_same_root(layout: DataLayout) -> None:
    created = ScenarioStore(layout).create("Test")
    ScenarioStore(layout).set_active(created.scenario_id)
    assert ScenarioStore(layout).get_active() == created


# Different data roots have separate active scenarios.
def test_active_is_per_data_root(tmp_path: Path) -> None:
    one = ScenarioStore(DataLayout(tmp_path / "one"))
    two = ScenarioStore(DataLayout(tmp_path / "two"))
    one.set_active(one.create("One").scenario_id)
    assert two.get_active() is None


# Deleting the active scenario goes back to the base map.
def test_delete_active_clears_it(store: ScenarioStore) -> None:
    created = store.create("Test")
    store.set_active(created.scenario_id)
    store.delete(created.scenario_id)
    assert store.get_active() is None


# Deleting another scenario keeps the active one.
def test_delete_other_keeps_active(store: ScenarioStore) -> None:
    active = store.create("Active")
    other = store.create("Other")
    store.set_active(active.scenario_id)
    store.delete(other.scenario_id)
    assert store.get_active() == active


# clear_active() returns to the base map.
def test_clear_active(store: ScenarioStore) -> None:
    created = store.create("Test")
    store.set_active(created.scenario_id)
    store.clear_active()
    assert store.get_active() is None


# A scenario folder removed by other means is no longer active.
def test_active_removed_from_disk(store: ScenarioStore, layout: DataLayout) -> None:
    created = store.create("Test")
    store.set_active(created.scenario_id)
    (layout.scenario_dir(created.scenario_id) / SCENARIO_FILE).unlink()
    assert store.get_active() is None


# get() returns a real Scenario model with Intervention objects.
def test_get_returns_models(store: ScenarioStore) -> None:
    created = store.create("Test")
    store.add_intervention(created.scenario_id, lane_change())
    loaded = store.get(created.scenario_id)
    assert isinstance(loaded, Scenario)
    assert isinstance(loaded.interventions[0], Intervention)
