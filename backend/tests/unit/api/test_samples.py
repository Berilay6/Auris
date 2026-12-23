"""Unit tests for auris.api.samples, the data of the stub endpoints (SCRUM-29)."""

from __future__ import annotations

from pathlib import Path

import pytest
import sumolib

from auris.api import samples
from auris.api.error_handlers import ApiError
from auris.api.schemas.errors import ERROR_CATALOG
from auris.api.schemas.intervention import InterventionCreateRequest
from auris.domain import (
    Intervention,
    InterventionType,
    JobStatus,
    MetricResult,
    Scenario,
    TargetKind,
    ensure_result_allowed,
)

REPO_ROOT = Path(__file__).resolve().parents[4]
BASE_NET = REPO_ROOT / "auris-data" / "base_network" / "base.net.xml"

ALL_ERROR_IDS = (
    samples.SCENARIO_ERROR_IDS | samples.INTERVENTION_ERROR_IDS | samples.JOB_ERROR_IDS
)


def test_there_is_one_request_per_intervention_type() -> None:
    assert set(samples.INTERVENTION_REQUESTS) == {item.value for item in InterventionType}


# The map highlights the ids of the samples, so they must exist in the pilot network.
def test_sample_ids_exist_in_the_pilot_network() -> None:
    net = sumolib.net.readNet(str(BASE_NET))
    edges = {edge.getID() for edge in net.getEdges(withInternal=False)}
    nodes = {node.getID() for node in net.getNodes()}
    for name, data in samples.INTERVENTION_REQUESTS.items():
        item: Intervention = InterventionCreateRequest.model_validate(data).to_intervention(
            samples.NEW_INTERVENTION_ID
        )
        known = edges if item.target_kind is TargetKind.EDGE else nodes
        assert item.target_element_id in known, name
    slip = samples.INTERVENTION_REQUESTS["SLIP_LANE_ADDITION"]["params"]
    assert {slip["fromEdgeId"], slip["toEdgeId"]} <= edges
    assert samples.INTERVENTION_REQUESTS["BYPASS_ADDITION"]["params"]["toNodeId"] in nodes
    assert set(samples.ISOLATED_NODE_IDS) <= nodes
    for result in (samples.sample_result(), samples.sample_baseline()):
        assert set(result.density_map) <= edges
        assert set(result.node_delay_map) <= nodes
    assert {alert.target_node_id for alert in samples.sample_result().alerts} <= nodes


def test_sample_scenarios_are_valid_domain_models() -> None:
    for scenario in (samples.sample_scenario(), samples.sample_empty_scenario()):
        assert Scenario.model_validate(scenario.to_json_dict()) == scenario
    assert len(samples.sample_scenario().interventions) == 2
    assert samples.sample_empty_scenario().interventions == []


# ...404001 stands for an HTTP 404 error, and so on.
@pytest.mark.parametrize("item_id", sorted(ALL_ERROR_IDS))
def test_error_id_names_its_http_status(item_id: str) -> None:
    code = ALL_ERROR_IDS[item_id]
    assert int(item_id[-6:-3]) == ERROR_CATALOG[code].status
    with pytest.raises(ApiError) as caught:
        samples.raise_sample_error(ALL_ERROR_IDS, item_id, (code,))
    assert caught.value.body.code == code


def test_no_error_for_other_ids_or_other_routes() -> None:
    codes = tuple(ERROR_CATALOG)
    samples.raise_sample_error(ALL_ERROR_IDS, samples.SCENARIO_ID, codes)
    for item_id in ALL_ERROR_IDS:
        samples.raise_sample_error(ALL_ERROR_IDS, item_id, ())


# Acceptance criterion of SCRUM-29: the UI can try every error of the catalogue.
def test_every_catalogue_error_can_be_tried() -> None:
    by_bad_request = {"INVALID_REQUEST"}
    by_sample_query = {"NO_ACTIVE_SCENARIO", "BASELINE_NOT_READY"}
    assert set(ALL_ERROR_IDS.values()) | by_bad_request | by_sample_query == set(ERROR_CATALOG)


def test_sample_jobs_cover_every_state() -> None:
    states = {
        samples.PENDING_JOB_ID: JobStatus.PENDING,
        samples.RUNNING_JOB_ID: JobStatus.RUNNING,
        samples.FAILED_JOB_ID: JobStatus.FAILED,
        samples.COMPLETED_JOB_ID: JobStatus.COMPLETED,
    }
    assert set(states.values()) == set(JobStatus)
    for job_id, status in states.items():
        assert samples.sample_job(job_id).status is status


def test_sample_results_are_valid_domain_models() -> None:
    for result in (samples.sample_result(), samples.sample_baseline()):
        assert MetricResult.model_validate(result.to_json_dict()) == result
        ensure_result_allowed(samples.sample_job(result.job_id), result)
    assert samples.sample_result(samples.BASELINE_JOB_ID) == samples.sample_baseline()


# The UI shows these numbers side by side, so they must agree with each other.
def test_sample_result_numbers_agree() -> None:
    result, baseline = samples.sample_result(), samples.sample_baseline()

    def change(new: float, old: float) -> float:
        return (new - old) / old * 100

    comparison = result.comparison
    assert comparison is not None and comparison.baseline_job_id == baseline.job_id
    assert comparison.total_travel_time_change_pct == pytest.approx(
        change(result.total_travel_time, baseline.total_travel_time)
    )
    assert comparison.average_delay_change_pct == pytest.approx(
        change(result.average_delay, baseline.average_delay)
    )
    for alert in result.alerts:
        node = alert.target_node_id
        expected = result.node_delay_map[node] / baseline.node_delay_map[node]
        assert alert.delay_ratio == pytest.approx(expected)
    hours = 2  # 07:00-09:00
    for item in (result, baseline):
        assert set(item.density_map) == set(item.speed_map) == set(item.volume_map)
        for edge, density in item.density_map.items():
            if density is None:
                assert (item.speed_map[edge], item.volume_map[edge]) == (None, 0)
            else:
                flow = density * item.speed_map[edge] * hours
                assert item.volume_map[edge] == pytest.approx(flow), edge
