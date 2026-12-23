"""Scenario store: scenarios/<scenario_id>/scenario.json (SCRUM-26).

HLD MK5, §3.4.1: no database. A scenario is always read by its known id;
there is one writer and one active scenario at a time, so no locks or
transactions are used.

Who writes (HLD §3.4.4): scenarios/ is written by AS2 (the API) and AS3 (the
network services). This store writes scenario.json; the working network copy
in the same folder (modified.net.xml) belongs to CopyManager, which also
deletes it (notes/backend/network.md).

Active scenario (HLD §3.6.2): kept in memory only, per data root. When the
backend starts there is no active scenario and the UI shows the base map;
the user opens a saved scenario with set_active(). Deleting the active
scenario clears it. The API runs as one uvicorn process; with several
processes each would have its own active scenario.

Ids are made here with uuid4; user input never becomes a path (HLD §3.5.3).
Every write goes through atomic_write_json.
"""

from __future__ import annotations

import json
import shutil
import threading
import uuid
from datetime import datetime
from pathlib import Path

from auris.core.errors import NotFoundError
from auris.domain import SCENARIO_FILE, Intervention, Scenario, ScenarioType, utc_now
from auris.network.copy_manager import CopyManager
from auris.storage.atomic import atomic_write_json
from auris.storage.layout import DataLayout, InvalidIdError

# Active scenario id per data root (resolved path). Memory only, see module docstring.
_ACTIVE_LOCK = threading.Lock()
_ACTIVE_IDS: dict[Path, str] = {}


class ScenarioStore:
    """Reads and writes scenario.json files under <root>/scenarios/."""

    def __init__(self, layout: DataLayout, copy_manager: CopyManager | None = None) -> None:
        self._layout = layout
        self._copy_manager = copy_manager if copy_manager is not None else CopyManager(layout)

    # ------------------------------------------------------------------ create, read, list

    def create(
        self,
        name: str,
        *,
        description: str = "",
        scenario_type: ScenarioType = ScenarioType.INTERVENTION,
        now: datetime | None = None,
    ) -> Scenario:
        """Create a scenario with a new id and no interventions; it does not become active.

        ``now`` (with a time zone) is for tests. Raises ValidationError for a bad name.
        """
        scenario = Scenario(
            scenario_id=str(uuid.uuid4()),
            name=name,
            description=description,
            scenario_type=scenario_type,
            created_at=now if now is not None else utc_now(),
        )
        self._write(scenario)
        return scenario

    def get(self, scenario_id: str) -> Scenario:
        """Return the scenario. NotFoundError if it does not exist, InvalidIdError for a bad id."""
        path = self._file(scenario_id)
        try:
            text = path.read_text(encoding="utf-8")
        except FileNotFoundError:
            raise NotFoundError("scenario", scenario_id) from None
        return Scenario.model_validate(json.loads(text))

    def list_all(self) -> list[Scenario]:
        """All scenarios, oldest first.

        Skips unfinished atomic writes (names starting with "." or ending with
        ".tmp"), names that are not scenario ids and folders without scenario.json.
        """
        area = self._layout.scenarios_dir()
        if not area.is_dir():
            return []
        scenarios: list[Scenario] = []
        for entry in area.iterdir():
            if entry.name.startswith(".") or entry.name.endswith(".tmp") or not entry.is_dir():
                continue
            try:
                scenarios.append(self.get(entry.name))
            except (InvalidIdError, NotFoundError):
                continue
        scenarios.sort(key=lambda item: (item.created_at, item.scenario_id))
        return scenarios

    # ------------------------------------------------------------------ delete

    def delete(self, scenario_id: str) -> None:
        """Delete the scenario folder, its working network copy included.

        The copy is removed first, by CopyManager; then the rest of the folder.
        If the scenario was active, there is no active scenario afterwards.
        Raises NotFoundError if the scenario does not exist.
        """
        self.get(scenario_id)
        self._copy_manager.delete_working_copy(scenario_id)
        shutil.rmtree(self._layout.scenario_dir(scenario_id), ignore_errors=False)
        with _ACTIVE_LOCK:
            if _ACTIVE_IDS.get(self._layout.root) == scenario_id:
                del _ACTIVE_IDS[self._layout.root]

    # ------------------------------------------------------------------ interventions

    def add_intervention(self, scenario_id: str, intervention: Intervention) -> Scenario:
        """Append an intervention and return the updated scenario.

        Raises ValidationError for a BASELINE scenario or a repeated intervention id.
        """
        scenario = self.get(scenario_id)
        updated = _with_interventions(scenario, [*scenario.interventions, intervention])
        self._write(updated)
        return updated

    def remove_intervention(self, scenario_id: str, intervention_id: str) -> Scenario:
        """Remove one intervention and return the updated scenario.

        Raises NotFoundError if the scenario or the intervention does not exist.
        """
        scenario = self.get(scenario_id)
        if scenario.find_intervention(intervention_id) is None:
            raise NotFoundError("intervention", intervention_id)
        remaining = [item for item in scenario.interventions if item.intervention_id != intervention_id]
        updated = _with_interventions(scenario, remaining)
        self._write(updated)
        return updated

    # ------------------------------------------------------------------ active scenario

    def get_active(self) -> Scenario | None:
        """The active scenario, or None: then the UI shows the base map.

        A scenario that was removed from disk by other means is no longer active.
        """
        with _ACTIVE_LOCK:
            active_id = _ACTIVE_IDS.get(self._layout.root)
        if active_id is None:
            return None
        try:
            return self.get(active_id)
        except NotFoundError:
            with _ACTIVE_LOCK:
                if _ACTIVE_IDS.get(self._layout.root) == active_id:
                    del _ACTIVE_IDS[self._layout.root]
            return None

    def set_active(self, scenario_id: str) -> Scenario:
        """Make an existing scenario the active one and return it. NotFoundError if it does not exist."""
        scenario = self.get(scenario_id)
        with _ACTIVE_LOCK:
            _ACTIVE_IDS[self._layout.root] = scenario_id
        return scenario

    def clear_active(self) -> None:
        """Return to the base map: no scenario is active."""
        with _ACTIVE_LOCK:
            _ACTIVE_IDS.pop(self._layout.root, None)

    # ------------------------------------------------------------------ helpers

    def _file(self, scenario_id: str) -> Path:
        return self._layout.scenario_dir(scenario_id) / SCENARIO_FILE

    def _write(self, scenario: Scenario) -> None:
        atomic_write_json(self._file(scenario.scenario_id), scenario.to_json_dict())


def _with_interventions(scenario: Scenario, interventions: list[Intervention]) -> Scenario:
    """A copy of ``scenario`` with a new intervention list, checked like a new Scenario."""
    data = scenario.model_dump()
    data["interventions"] = interventions
    return Scenario.model_validate(data)
