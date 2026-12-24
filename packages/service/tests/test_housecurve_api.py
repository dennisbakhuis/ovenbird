"""The house-curve service and routes: roles, compare-and-set, rate limit, approval, forecast."""

from __future__ import annotations

import asyncio
import base64
import json
import math
import random
import sqlite3
import threading
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from ovenbird.api.app import create_app
from ovenbird.config import Settings
from ovenbird.configstore import Actor, ConfigManager, ConfigRefusedError
from ovenbird.configstore.store import ConfigStore
from ovenbird.history import open_history
from ovenbird.history.forecast import ForecastRow, write_forecast
from ovenbird.housecurve.days import Exclusion, HouseDay
from ovenbird.housecurve.forecast import ForecastInputs, forecast_payload
from ovenbird.housecurve.learner import CurveContext, Learned, learn
from ovenbird.housecurve.service import HouseCurve, HouseCurveRefusedError
from ovenbird.insight.daily import DayFigures, HeatingHour, LocalDay
from ovenbird.runtime import Runtime
from ovenbird.service import build_control
from ovenbird.testing import FakeClock
from ovenbird_core.control.config import ForecastLeadConfig
from ovenbird_core.control.housecurve import HouseCurveParams, effective_emitter

PASSWORD = "pw-123"
READ = "r" * 40
WRITE = {"Content-Type": "application/json", "X-Ovenbird-Request": "1"}
BASE = "/api/v1"
H, G0, SUN, K = 350.0, 500.0, 8.0, 700.0
FLOW_LPM = 24.0
K_S = effective_emitter(K, FLOW_LPM)
COMFORT = 21.0
CONTEXT = CurveContext(lambda outside: 34.0 - 0.6 * outside, lambda _outside: (20.0, 55.0))
PARAMS = HouseCurveParams(
    h_w_per_k=H,
    g_w=G0,
    k_w_per_k=K,
    flow_lpm=FLOW_LPM,
    c_full_k=0.7,
    c_cycle_k=2.0,
    q_full_w=4000.0,
    sun_w_per_wm2=SUN,
)


def learned_at(now: float, *, credible: bool = True, seed: int = 3) -> Learned:
    """Return a learner run on 61 synthetic days ending at ``now``."""
    rng = random.Random(seed)
    first = now - 60 * 86400 - 43200
    days: list[HouseDay] = []
    hours: list[HeatingHour] = []
    for i in range(61):
        start = first + i * 86400
        outside = 6 + (7 if credible else 1) * math.sin(i / 6) + rng.gauss(0, 1)
        ghi = max(0.0, 60 + 50 * math.sin(i / 3.3) + rng.gauss(0, 10))
        room = COMFORT + rng.gauss(0, 0.1)
        need = max(0.0, H * (room - outside) - G0 - SUN * ghi)
        setpoint = room + need / K_S + 0.7 + 2.0 * max(0.0, 1 - need / 4000) + rng.gauss(0, 0.2)
        local = LocalDay(datetime.fromtimestamp(start, UTC).date(), start, start + 86400)
        figures = DayFigures(local, 1.0, 1.0, need + rng.gauss(0, 80), 1000.0, outside, room)
        excluded: Exclusion | None = None if i < 60 else "today"
        days.append(HouseDay(figures, setpoint, ghi, 0.0, room, room, "shadow", excluded))
        for h in range(6):
            water = room + 3 + h * 1.5 + rng.gauss(0, 0.2)
            heat = K * (water - room) + rng.gauss(0, 50)
            hours.append(HeatingHour(start + h * 3600, heat, water, room, FLOW_LPM, outside))
    return learn(days, hours, timezone="UTC", comfort_c=COMFORT, context=CONTEXT, now=now)


class Learner:
    """A fake learner: returns the queued runs, then the last one again."""

    def __init__(self, *runs: Learned) -> None:
        """Queue the runs."""
        self.runs = list(runs)
        self.calls = 0

    def __call__(self, path: Path, **_: Any) -> Learned:
        """Return the next run."""
        self.calls += 1
        return self.runs.pop(0) if len(self.runs) > 1 else self.runs[0]


async def no_sleep(_: float) -> None:
    """Never wait."""
    return


def basic() -> dict[str, str]:
    """Return the admin's Basic authorization header."""
    token = base64.b64encode(f"admin:{PASSWORD}".encode()).decode()
    return {"Authorization": f"Basic {token}"}


@dataclass
class Rig:
    """An app over a real configuration store with a fake learner."""

    app: Any
    manager: ConfigManager
    clock: FakeClock
    house_curve: HouseCurve
    learner: Learner


@pytest.fixture
def rig(make_settings: Callable[..., Settings]) -> Iterator[Rig]:
    """Provide the app with login on, a read token and a credible learner run."""
    settings = make_settings(
        http_host="0.0.0.0", admin_password=PASSWORD, read_token=READ, control_mode="shadow"
    )
    clock = FakeClock()
    manager = ConfigManager.open(settings, clock, locked={})
    runtime = Runtime(clock=clock)
    loop, _ = build_control(
        manager.settings, runtime, None, sleep=no_sleep, hold=manager.hold, config_version=None
    )
    manager.attach(loop, loop.alarms)
    now = clock().wall.timestamp()
    learner = Learner(learned_at(now), learned_at(now + 1, seed=4))
    house_curve = HouseCurve(manager, clock, learn=learner)
    app = create_app(
        runtime, manager.settings, control=loop, config=manager, house_curve=house_curve
    )
    yield Rig(app, manager, clock, house_curve, learner)
    manager.close()


@pytest.fixture
def client(rig: Rig) -> Iterator[TestClient]:
    """Provide a test client."""
    with TestClient(rig.app) as test_client:
        yield test_client


def read() -> dict[str, str]:
    """Return the read token's header."""
    return {"Authorization": f"Bearer {READ}"}


def test_the_get_shows_a_credible_candidate(rig: Rig, client: TestClient) -> None:
    """After a run the read role sees the pending candidate, its curve and the floor."""
    rig.house_curve.run_once(propose=True)
    response = client.get(f"{BASE}/insight/house-curve", headers=read())
    assert response.status_code == 200
    body = response.json()
    assert body["mode"] == "off"
    assert body["status"] == "candidate"
    candidate = body["candidate"]
    assert candidate["status"] == "pending"
    assert candidate["credible"] is True
    assert candidate["h_w_per_k"] == pytest.approx(H, rel=0.06)
    assert candidate["flow_lpm"] == pytest.approx(FLOW_LPM, rel=0.02)
    assert set(candidate["sources"]) == {"h", "g", "sun", "k", "c_full", "c_cycle", "q_full"}
    assert len(body["curves"]["candidate"]) == len(body["curves"]["outside_c"]) == 31
    assert body["curves"]["measured_range"][0] < 0.0
    assert body["floor"]["k_w_per_k"] == pytest.approx(K, rel=0.06)
    assert body["floor"]["k_s_w_per_k"] < body["floor"]["k_w_per_k"]
    assert len(body["backtest"]) == 7
    assert len(body["loss"]["points"]) == 60


def test_the_get_never_runs_the_learner(rig: Rig, client: TestClient) -> None:
    """Before the first run the GET answers collecting, learner_not_run, without a run."""
    body = client.get(f"{BASE}/insight/house-curve", headers=read()).json()
    assert body["status"] == "collecting"
    assert body["candidate"] is None
    assert body["computed_at"] is None
    assert body["attempted_at"] is None
    assert body["learner_error"] is None
    assert "learner_not_run" in body["why_not"]
    client.get(f"{BASE}/insight/house-curve", headers=read())
    assert rig.learner.calls == 0
    assert rig.house_curve.store.latest() is None


def test_the_get_reports_a_failed_learner(rig: Rig, client: TestClient) -> None:
    """After a failed attempt the GET says learner_failed, the error code and when it ran."""

    def broken(path: Path, **_: Any) -> Learned:
        """Fail."""
        raise ValueError("boom")

    rig.house_curve.learn = broken
    rig.house_curve.run_once(propose=True)
    body = client.get(f"{BASE}/insight/house-curve", headers=read()).json()
    assert body["status"] == "collecting"
    assert "learner_failed" in body["why_not"]
    assert body["learner_error"] == "ValueError"
    assert body["attempted_at"] is not None
    assert body["computed_at"] is None


def test_the_get_shows_when_the_learner_last_ran(rig: Rig, client: TestClient) -> None:
    """A run sets computed_at and attempted_at; the GET adds no run of its own."""
    rig.house_curve.run_once(propose=False)
    body = client.get(f"{BASE}/insight/house-curve", headers=read()).json()
    assert body["computed_at"] is not None
    assert body["attempted_at"] == body["computed_at"]
    assert not any(reason.startswith("learner_") for reason in body["why_not"])
    assert rig.learner.calls == 1


@pytest.mark.parametrize("path", ["approve", "rollback", "refit"])
def test_the_read_role_cannot_post(rig: Rig, client: TestClient, path: str) -> None:
    """Approve, rollback and refit need admin."""
    rig.house_curve.run_once(propose=True)
    response = client.post(
        f"{BASE}/control/house-curve/{path}",
        json={"candidate_id": "x"},
        headers={**WRITE, **read()},
    )
    assert response.status_code == 403
    assert rig.learner.calls == 1


def test_a_post_needs_the_request_header(rig: Rig, client: TestClient) -> None:
    """A state-changing request without ``X-Ovenbird-Request`` is refused."""
    response = client.post(
        f"{BASE}/control/house-curve/refit",
        json={},
        headers={"Content-Type": "application/json", **basic()},
    )
    assert response.status_code in {400, 403}
    assert rig.learner.calls == 0


def test_approving_a_superseded_candidate_is_a_conflict(rig: Rig, client: TestClient) -> None:
    """A newer run supersedes the candidate: approving the old id answers 409 with the new id."""
    first = rig.house_curve.propose(rig.learner.runs[0])
    second = rig.house_curve.propose(rig.learner.runs[1])
    assert first is not None
    assert second is not None
    response = client.post(
        f"{BASE}/control/house-curve/approve",
        json={"candidate_id": first.id},
        headers={**WRITE, **basic()},
    )
    assert response.status_code == 409
    assert response.json()["candidate_id"] == second.id
    stored = rig.house_curve.store.get(first.id)
    assert stored is not None
    assert stored.status == "superseded"


@pytest.mark.parametrize("body", [{}, {"candidate_id": 5}, {"candidate_id": ""}])
def test_a_bad_candidate_id_is_unprocessable(client: TestClient, body: dict[str, Any]) -> None:
    """The candidate id must be a short string."""
    response = client.post(
        f"{BASE}/control/house-curve/approve", json=body, headers={**WRITE, **basic()}
    )
    assert response.status_code == 422


def test_a_candidate_that_is_not_credible_cannot_be_approved(rig: Rig) -> None:
    """Approval needs a credible candidate."""
    now = rig.clock().wall.timestamp()
    stored = rig.house_curve.propose(learned_at(now, credible=False))
    assert stored is not None
    assert not stored.credible
    with pytest.raises(HouseCurveRefusedError) as refused:
        rig.house_curve.approve(stored.id, Actor("admin"))
    assert refused.value.status == 409
    assert "narrow_span" in refused.value.body["reasons"]


def test_refit_is_limited_to_one_per_ten_minutes(rig: Rig, client: TestClient) -> None:
    """A refit starts a run (202, audited); a second within 10 min answers 429."""
    url = f"{BASE}/control/house-curve/refit"
    first = client.post(url, json={}, headers={**WRITE, **basic()})
    assert first.status_code == 202
    assert first.json()["accepted"] is True
    again = client.post(url, json={}, headers={**WRITE, **basic()})
    assert again.status_code == 429
    assert int(again.headers["Retry-After"]) > 0
    rig.clock.advance(601)
    assert client.post(url, json={}, headers={**WRITE, **basic()}).status_code == 202
    actions = [
        row[0]
        for row in rig.manager.store._conn.execute(
            "SELECT action FROM audit WHERE action = 'house_curve_refit'"
        )
    ]
    assert actions == ["house_curve_refit", "house_curve_refit"]


def test_a_refit_stores_a_candidate(rig: Rig) -> None:
    """The run a refit starts stores a pending candidate."""

    async def scenario() -> None:
        """Ask for a refit and wait for its run."""
        rig.house_curve.request_refit(Actor("admin"))
        await asyncio.gather(*rig.house_curve._tasks)

    asyncio.run(scenario())
    assert rig.house_curve.store.pending() is not None


def test_the_learner_never_raises(rig: Rig) -> None:
    """A failing learner is logged and kept as the last error."""

    def broken(path: Path, **_: Any) -> Learned:
        """Fail."""
        raise ValueError("boom")

    rig.house_curve.learn = broken
    assert rig.house_curve.run_once(propose=True) is None
    assert rig.house_curve.last_error == "ValueError"


def test_approve_writes_a_configuration_version(rig: Rig) -> None:
    """Approve writes the parameters as settings: a new version, audited, used by the controller."""
    stored = rig.house_curve.propose(rig.learner.runs[0])
    assert stored is not None
    before = rig.manager.store.latest()
    body = rig.house_curve.approve(stored.id, Actor("admin"))
    after = rig.manager.store.latest()
    assert after is not None
    assert before is None or after.version > before.version
    assert body["active"]["candidate_id"] == stored.id
    settings = rig.manager.settings
    assert settings.control_house_curve_h_w_per_k == stored.params["h_w_per_k"]
    assert settings.control_house_curve_g_w == stored.params["g_mean_sun_w"]
    assert settings.control_house_curve_flow_lpm == stored.params["flow_lpm"]
    assert settings.control_house_curve_candidate_id == stored.id
    assert not settings.control_house_curve_use_sun
    config = settings.house_curve_config()
    assert config.params() is not None
    assert config.candidate_id == stored.id
    (event,) = rig.manager.store.latest_audit("house_curve_approve")
    assert event.actor == "admin"


def test_rollback_writes_a_configuration_version(rig: Rig) -> None:
    """A rollback goes through the same apply: a new version with the earlier parameters."""
    first = rig.house_curve.propose(rig.learner.runs[0])
    assert first is not None
    rig.house_curve.approve(first.id, Actor("admin"))
    rig.clock.advance(120.0)
    second = rig.house_curve.propose(learned_at(rig.clock().wall.timestamp(), seed=7))
    assert second is not None
    rig.house_curve.approve(second.id, Actor("admin"))
    approved = rig.manager.store.latest()
    assert approved is not None
    rig.clock.advance(120.0)
    body = rig.house_curve.roll_back(Actor("admin"))
    after = rig.manager.store.latest()
    assert after is not None
    assert after.version > approved.version
    assert body["active"]["candidate_id"] == first.id
    assert rig.manager.settings.control_house_curve_h_w_per_k == first.params["h_w_per_k"]
    assert rig.manager.store.latest_audit("house_curve_rollback")


def test_the_parameters_stay_editable_as_advanced_settings(rig: Rig) -> None:
    """An admin may set the approved parameters by hand: advanced tier, not locked."""
    latest = rig.manager.store.latest()
    rig.manager.apply(
        0 if latest is None else latest.version,
        {"control_house_curve_h_w_per_k": 300.0},
        Actor("admin"),
    )
    assert rig.manager.settings.control_house_curve_h_w_per_k == 300.0


def test_the_sun_stays_locked_through_the_apply(rig: Rig) -> None:
    """``control_house_curve_use_sun`` is refused while the sun is locked."""
    latest = rig.manager.store.latest()
    with pytest.raises(ConfigRefusedError) as refused:
        rig.manager.apply(
            0 if latest is None else latest.version,
            {"control_house_curve_use_sun": True},
            Actor("admin"),
        )
    assert "house_curve_sun_locked" in str(refused.value.body)
    assert not rig.manager.settings.control_house_curve_use_sun


def test_put_and_validate_refuse_mode_on(rig: Rig, client: TestClient) -> None:
    """``PUT config`` and ``POST config/validate`` answer mode on with house_curve_on_locked."""
    changes = {"control_house_curve_mode": "on"}
    put = client.put(
        f"{BASE}/config",
        json={"base_version": 0, "changes": changes},
        headers={**WRITE, **basic()},
    )
    assert put.status_code == 422
    assert [e["code"] for e in put.json()["errors"]] == ["house_curve_on_locked"]
    checked = client.post(
        f"{BASE}/config/validate", json={"changes": changes}, headers={**WRITE, **basic()}
    )
    assert checked.status_code == 200
    assert [e["code"] for e in checked.json()["errors"]] == ["house_curve_on_locked"]
    assert rig.manager.store.latest() is None


@dataclass
class FakeSettings:
    """Settings with the house-curve fields, changed by :class:`FakeManager`."""

    values: dict[str, Any] = field(default_factory=dict)

    def __getattr__(self, name: str) -> Any:
        """Return a house-curve value, ``None`` when unset."""
        if name.startswith("control_house_curve_"):
            return self.values.get(name)
        raise AttributeError(name)


@dataclass
class Validation:
    """A validation without warnings."""

    warnings: list[Any] = field(default_factory=list)


@dataclass
class FakeManager:
    """Records applies over a real store (the contract the approval writes through)."""

    store: ConfigStore
    settings: FakeSettings = field(default_factory=FakeSettings)
    applies: list[dict[str, Any]] = field(default_factory=list)

    def validate(self, changes: dict[str, Any]) -> Validation:
        """Accept everything."""
        return Validation()

    def apply(self, base_version: int, changes: dict[str, Any], actor: Actor, **kw: Any) -> None:
        """Record the apply and change the settings."""
        self.applies.append({"base": base_version, "changes": changes, "actor": actor, **kw})
        self.settings.values.update(changes)

    def audit(self, actor: Actor, action: str, detail: Any = None) -> None:
        """Ignore audits."""
        return


@pytest.fixture
def fake(make_settings: Callable[..., Settings]) -> Iterator[tuple[HouseCurve, FakeManager]]:
    """Provide the house curve over a recording configuration manager."""
    store, _ = ConfigStore.open(make_settings().data_dir)
    manager = FakeManager(store)
    clock = FakeClock()
    yield HouseCurve(manager, clock), manager  # type: ignore[arg-type]
    store.close()


def test_approve_writes_the_parameters_with_flow_and_id(
    fake: tuple[HouseCurve, FakeManager],
) -> None:
    """The approval writes all parameters, the flow and the candidate id in one apply."""
    house_curve, manager = fake
    now = house_curve.clock().wall.timestamp()
    stored = house_curve.propose(learned_at(now))
    assert stored is not None
    body = house_curve.approve(stored.id, Actor("admin"))
    (applied,) = manager.applies
    assert applied["action"] == "house_curve_approve"
    assert applied["detail"] == {"candidate_id": stored.id}
    assert applied["base"] == 0
    changes = applied["changes"]
    assert changes["control_house_curve_candidate_id"] == stored.id
    assert changes["control_house_curve_flow_lpm"] == pytest.approx(FLOW_LPM, rel=0.02)
    assert changes["control_house_curve_k_w_per_k"] == stored.params["k_w_per_k"]
    assert set(changes) == {
        f"control_house_curve_{name}"
        for name in (
            "h_w_per_k",
            "g_w",
            "sun_w_per_wm2",
            "k_w_per_k",
            "c_full_k",
            "c_cycle_k",
            "q_full_w",
            "flow_lpm",
            "candidate_id",
        )
    }
    assert body["active"]["candidate_id"] == stored.id
    assert body["active"]["approved_by"] == "admin"
    approved = house_curve.store.approved()
    assert approved is not None
    assert approved.id == stored.id


@pytest.mark.parametrize(("use_sun", "field_name"), [(False, "g_mean_sun_w"), (True, "g0_w")])
def test_the_free_heat_written_matches_the_sun_switch(
    fake: tuple[HouseCurve, FakeManager],
    monkeypatch: pytest.MonkeyPatch,
    use_sun: bool,
    field_name: str,
) -> None:
    """``G0`` is written while the sun feeds forward, ``G0`` plus the mean sun otherwise."""
    monkeypatch.setattr("ovenbird.housecurve.service.SUN_LOCKED", False)
    house_curve, manager = fake
    manager.settings.values["control_house_curve_use_sun"] = use_sun
    stored = house_curve.propose(learned_at(house_curve.clock().wall.timestamp()))
    assert stored is not None
    assert stored.params["g0_w"] < stored.params["g_mean_sun_w"]
    house_curve.approve(stored.id, Actor("admin"))
    (applied,) = manager.applies
    assert applied["changes"]["control_house_curve_g_w"] == stored.params[field_name]
    active, _ = house_curve.active()
    assert active is not None
    assert active.use_sun is use_sun
    assert active.g_w == stored.params[field_name]


def test_rollback_writes_the_previous_parameters(fake: tuple[HouseCurve, FakeManager]) -> None:
    """A rollback writes the parameters approved before and rejects the current ones."""
    house_curve, manager = fake
    now = house_curve.clock().wall.timestamp()
    with pytest.raises(HouseCurveRefusedError) as nothing:
        house_curve.roll_back(Actor("admin"))
    assert nothing.value.status == 409
    first = house_curve.propose(learned_at(now))
    assert first is not None
    house_curve.approve(first.id, Actor("admin"))
    second = house_curve.propose(learned_at(now + 10, seed=5))
    assert second is not None
    house_curve.approve(second.id, Actor("admin"))
    body = house_curve.roll_back(Actor("admin"))
    last = manager.applies[-1]
    assert last["action"] == "house_curve_rollback"
    assert last["changes"]["control_house_curve_candidate_id"] == first.id
    assert last["changes"]["control_house_curve_h_w_per_k"] == first.params["h_w_per_k"]
    assert body["active"]["candidate_id"] == first.id
    rejected = house_curve.store.get(second.id)
    assert rejected is not None
    assert rejected.status == "rejected"


def test_a_proposal_is_announced_once(fake: tuple[HouseCurve, FakeManager]) -> None:
    """The listeners hear of a candidate when the pending one turns credible, not again."""
    house_curve, _ = fake
    heard: list[str] = []
    house_curve.proposal_listeners.append(lambda row: heard.append(row.id))
    now = house_curve.clock().wall.timestamp()
    first = house_curve.propose(learned_at(now))
    house_curve.propose(learned_at(now + 10, seed=5))
    assert first is not None
    assert heard == [first.id]


def write_issue(path: Path, issued: float, start: float, hours: int) -> None:
    """Write one forecast issue of ``hours`` hours from ``start``, 0.2 K colder each hour."""
    conn = open_history(path)
    try:
        rows = [
            ForecastRow(issued, start + 3600 * h, 5.0 - 0.2 * h, 50.0, 40.0, 3.0)
            for h in range(hours)
        ]
        write_forecast(conn, rows)
    finally:
        conn.close()


def inputs(params: HouseCurveParams | None = PARAMS) -> ForecastInputs:
    """Return forecast inputs with the lead on."""
    return ForecastInputs(
        params=params,
        params_source=None if params is None else "candidate",
        context=CONTEXT,
        lead=ForecastLeadConfig(enabled=True),
        outside_signal="main/Outside_Temp",
        target_c=COMFORT,
        room_pi_k=0.0,
        outside_now_c=5.0,
        flow_lpm=FLOW_LPM,
    )


NOW = datetime(2026, 12, 20, 12, 30, tzinfo=UTC)


def test_the_forecast_follows_a_fresh_forecast(tmp_path: Path) -> None:
    """With a fresh forecast the coming hours use it and the house curve answers colder hours."""
    path = tmp_path / "history.db"
    open_history(path).close()
    start = NOW.replace(minute=0).timestamp() - 24 * 3600
    write_issue(path, NOW.timestamp() - 1800, start, 24 + 49)
    body = forecast_payload(path, NOW, 48, inputs())
    assert body["source"] == "forecast"
    assert body["parameters"] == "candidate"
    assert len(body["hours"]) == 24 + 48
    coming = [hour for hour in body["hours"] if hour["at"] > NOW.isoformat()]
    assert all(hour["outside_forecast_c"] is not None for hour in coming)
    assert coming[-1]["house_curve_c"] > coming[0]["house_curve_c"]
    assert all(hour["expected_setpoint_c"] is not None for hour in coming)


def test_a_stale_forecast_keeps_the_outside_now(tmp_path: Path) -> None:
    """With a stale forecast the coming hours keep the outside temperature now."""
    path = tmp_path / "history.db"
    open_history(path).close()
    start = NOW.replace(minute=0).timestamp() - 5 * 86400
    write_issue(path, start, start, 24 * 8)
    body = forecast_payload(path, NOW, 6, inputs())
    assert body["source"] == "stale"
    coming = [hour for hour in body["hours"] if hour["at"] > NOW.isoformat()]
    assert {hour["outside_effective_c"] for hour in coming} == {5.0}


def test_a_missing_forecast_still_answers(tmp_path: Path) -> None:
    """Without any forecast and parameters the body is the configured curve at the outside now."""
    path = tmp_path / "history.db"
    open_history(path).close()
    body = forecast_payload(path, NOW, 3, inputs(None))
    assert body["source"] == "missing"
    assert body["parameters"] is None
    coming = [hour for hour in body["hours"] if hour["at"] > NOW.isoformat()]
    assert len(coming) == 3
    assert all(hour["house_curve_c"] is None for hour in coming)
    assert all(hour["configured_curve_c"] == pytest.approx(31.0) for hour in coming)


@pytest.mark.parametrize("hours", [0, 73])
def test_the_forecast_hours_are_bounded(client: TestClient, hours: int) -> None:
    """``hours`` is 1 to 72."""
    response = client.get(
        f"{BASE}/insight/house-curve/forecast", params={"hours": hours}, headers=read()
    )
    assert response.status_code == 422


def test_the_forecast_route_answers_the_read_role(client: TestClient) -> None:
    """The forecast is open to the read role."""
    response = client.get(
        f"{BASE}/insight/house-curve/forecast", params={"hours": 2}, headers=read()
    )
    assert response.status_code == 200
    assert response.json()["source"] == "missing"


OPERATE = "o" * 40
POSTS = ["approve", "rollback", "refit"]
LAN = "192.168.1.20"


def post(client: TestClient, path: str, headers: dict[str, str], **kw: Any) -> Any:
    """POST to one of the house-curve control routes."""
    kw.setdefault("json", {"candidate_id": "x"})
    return client.post(f"{BASE}/control/house-curve/{path}", headers=headers, **kw)


@pytest.fixture
def guarded(make_settings: Callable[..., Settings]) -> Iterator[tuple[Rig, TestClient]]:
    """Provide the app with login on, a read and an operate token."""
    settings = make_settings(
        http_host="0.0.0.0",
        admin_password=PASSWORD,
        read_token=READ,
        operate_token=OPERATE,
        control_mode="shadow",
    )
    clock = FakeClock()
    manager = ConfigManager.open(settings, clock, locked={})
    runtime = Runtime(clock=clock)
    now = clock().wall.timestamp()
    learner = Learner(learned_at(now))
    house_curve = HouseCurve(manager, clock, learn=learner)
    app = create_app(runtime, manager.settings, config=manager, house_curve=house_curve)
    with TestClient(app) as client:
        yield Rig(app, manager, clock, house_curve, learner), client
    manager.close()


@pytest.mark.parametrize("path", POSTS)
def test_an_operate_token_cannot_post(guarded: tuple[Rig, TestClient], path: str) -> None:
    """The operate token is not admin: 403, nothing runs."""
    rig, client = guarded
    response = post(client, path, {**WRITE, "Authorization": f"Bearer {OPERATE}"})
    assert response.status_code == 403
    assert rig.learner.calls == 0


@pytest.mark.parametrize("path", POSTS)
def test_an_operate_api_key_cannot_post(guarded: tuple[Rig, TestClient], path: str) -> None:
    """An API key of the operate role is not admin: 403."""
    rig, client = guarded
    created = client.post(
        f"{BASE}/auth/keys",
        json={"name": "laptop", "role": "operate"},
        headers={**WRITE, **basic()},
    )
    assert created.status_code == 201, created.text
    secret = created.json()["secret"]
    response = post(client, path, {**WRITE, "Authorization": f"Bearer {secret}"})
    assert response.status_code == 403
    assert rig.learner.calls == 0


@pytest.mark.parametrize("path", POSTS)
def test_a_read_token_cannot_post(guarded: tuple[Rig, TestClient], path: str) -> None:
    """The read token: 403."""
    _, client = guarded
    assert post(client, path, {**WRITE, **read()}).status_code == 403


@pytest.mark.parametrize("path", POSTS)
def test_a_foreign_origin_cannot_post(guarded: tuple[Rig, TestClient], path: str) -> None:
    """An admin request from another origin: 403."""
    rig, client = guarded
    headers = {**WRITE, **basic(), "Origin": "https://evil.example"}
    assert post(client, path, headers).status_code == 403
    assert rig.learner.calls == 0


@pytest.mark.parametrize("path", POSTS)
def test_a_text_body_is_unsupported(guarded: tuple[Rig, TestClient], path: str) -> None:
    """An admin request with a text/plain body: 415."""
    _, client = guarded
    headers = {**basic(), "X-Ovenbird-Request": "1", "Content-Type": "text/plain"}
    response = post(client, path, headers, json=None, content="candidate_id=x")
    assert response.status_code == 415


@pytest.mark.parametrize("path", POSTS)
def test_an_unmarked_post_is_refused(guarded: tuple[Rig, TestClient], path: str) -> None:
    """An admin request without ``X-Ovenbird-Request``: refused."""
    rig, client = guarded
    response = post(client, path, {"Content-Type": "application/json", **basic()})
    assert response.status_code == 403
    assert rig.learner.calls == 0


@pytest.mark.parametrize(("path", "status"), [("approve", 409), ("rollback", 409), ("refit", 202)])
def test_login_off_the_lan_is_admin(
    make_settings: Callable[..., Settings], path: str, status: int
) -> None:
    """With login off a LAN caller is admin: the request reaches the house curve."""
    settings = make_settings(http_host="0.0.0.0", auth="off", control_mode="shadow")
    clock = FakeClock()
    manager = ConfigManager.open(settings, clock, locked={})
    learner = Learner(learned_at(clock().wall.timestamp()))
    house_curve = HouseCurve(manager, clock, learn=learner)
    app = create_app(
        Runtime(clock=clock), manager.settings, config=manager, house_curve=house_curve
    )
    try:
        with TestClient(app, base_url="http://192.168.1.10:8099", client=(LAN, 50000)) as lan:
            response = post(lan, path, WRITE)
            assert response.status_code == status, response.text
    finally:
        manager.close()


def broken_store(rig: Rig, monkeypatch: pytest.MonkeyPatch) -> HouseCurve:
    """Return a house curve whose candidate table cannot be opened (config.db locked)."""

    def locked(self: Any, store: Any) -> None:
        """Fail as a locked database does."""
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr("ovenbird.housecurve.service.CandidateStore.__init__", locked)
    return HouseCurve(rig.manager, rig.clock, learn=rig.learner)


def test_a_locked_store_marks_the_house_curve_unavailable(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A locked config.db does not raise: the house curve is unavailable, the routes say 503."""
    house_curve = broken_store(rig, monkeypatch)
    assert house_curve.unavailable == "store_OperationalError"
    assert house_curve.run_once(propose=True) is not None
    assert house_curve.last_error == "HouseCurveUnavailableError"
    app = create_app(
        Runtime(clock=rig.clock), rig.manager.settings, config=rig.manager, house_curve=house_curve
    )
    with TestClient(app) as client:
        for url in ("insight/house-curve", "insight/house-curve/forecast"):
            response = client.get(f"{BASE}/{url}", headers=read())
            assert response.status_code == 503
            assert response.json()["reason"] == "store_OperationalError"
        for path in POSTS:
            response = post(client, path, {**WRITE, **basic()})
            assert response.status_code == 503
            assert response.json()["code"] == "house_curve_unavailable"


def test_the_component_reopens_the_store(rig: Rig, monkeypatch: pytest.MonkeyPatch) -> None:
    """The component retries opening the table and runs once it opens."""
    house_curve = broken_store(rig, monkeypatch)
    monkeypatch.undo()
    slept: list[float] = []

    async def sleep(seconds: float) -> None:
        """Record the sleeps; stop at the first nightly wait."""
        slept.append(seconds)
        if house_curve.latest is not None:
            raise asyncio.CancelledError

    house_curve.sleep = sleep
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(house_curve.run())
    assert house_curve.unavailable is None
    assert house_curve.latest is not None
    assert house_curve.store.pending() is not None


def test_a_failing_missed_run_check_is_logged_and_the_component_carries_on(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """A store error while checking for a missed run is logged; the learner still runs."""

    def broken(self: Any) -> bool:
        """Fail as a broken candidate table does."""
        raise sqlite3.OperationalError("disk I/O error")

    monkeypatch.setattr(HouseCurve, "missed_nightly", broken)
    house_curve = rig.house_curve

    async def sleep(seconds: float) -> None:
        """Stop at the first nightly wait."""
        if house_curve.latest is not None:
            raise asyncio.CancelledError

    house_curve.sleep = sleep
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(house_curve.run())
    assert house_curve.latest is not None
    assert "cannot tell whether a nightly run was missed" in caplog.text
    assert house_curve.store.pending() is None


def test_a_run_is_skipped_while_a_timed_out_worker_is_alive(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """After the timeout the old worker keeps running; a new run is skipped until it ends."""
    monkeypatch.setattr("ovenbird.housecurve.service.LEARN_TIMEOUT_S", 0.05)
    release = threading.Event()
    started: list[float] = []
    learned = rig.learner.runs[0]

    def slow(path: Path, **_: Any) -> Learned:
        """Block until released."""
        started.append(1.0)
        release.wait(5.0)
        return learned

    house_curve = HouseCurve(rig.manager, rig.clock, learn=slow)

    async def scenario() -> tuple[Learned | None, Learned | None, bool, Learned | None]:
        """Time out, try again while the worker lives, release it, try once more."""
        first = await house_curve.refresh(propose=False)
        second = await house_curve.refresh(propose=False)
        alive = house_curve.running
        release.set()
        assert house_curve._worker is not None
        await house_curve._worker
        third = await house_curve.refresh(propose=False)
        return first, second, alive, third

    first, second, alive, third = asyncio.run(scenario())
    assert first is None
    assert second is None
    assert alive
    assert third is learned
    assert len(started) == 2


RECORD = {"controller_state": {"outside_filtered_c": 5.0, "room_target_c": 21.0}, "terms": []}


@pytest.mark.parametrize("flow", [1.0, 75.0])
def test_a_learner_flow_outside_the_range_never_fails(
    rig: Rig, client: TestClient, monkeypatch: pytest.MonkeyPatch, flow: float
) -> None:
    """A learner mean flow outside 3 to 60 l/min is clamped: the GET and the forecast answer."""
    monkeypatch.setattr("ovenbird.api.housecurve_api._record", lambda _deps: RECORD)
    learned = rig.learner.runs[0]
    rig.house_curve.run_once(propose=True)
    rig.house_curve.latest = replace(learned, flow_lpm=flow)
    response = client.get(f"{BASE}/insight/house-curve", headers=read())
    assert response.status_code == 200
    body = response.json()
    assert body["curves"]["candidate"] is not None
    assert body["now"]["house_curve_c"] is not None
    assert body["floor"]["k_s_w_per_k"] is not None
    forecast = client.get(
        f"{BASE}/insight/house-curve/forecast", params={"hours": 2}, headers=read()
    )
    assert forecast.status_code == 200


def test_invalid_candidate_parameters_give_null_curves_and_a_reason(
    rig: Rig, client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A stored candidate the controller would refuse: null curves, a why_not, no 500."""
    monkeypatch.setattr("ovenbird.api.housecurve_api._record", lambda _deps: RECORD)
    stored = rig.house_curve.propose(rig.learner.runs[0])
    assert stored is not None
    with rig.manager.store.locked() as conn:
        conn.execute("DROP TRIGGER IF EXISTS house_curve_candidate_fixed")
        params = {**stored.params, "h_w_per_k": 5000.0}
        conn.execute(
            "UPDATE house_curve_candidate SET params = ? WHERE id = ?",
            (json.dumps(params), stored.id),
        )
    response = client.get(f"{BASE}/insight/house-curve", headers=read())
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["curves"]["candidate"] is None
    assert "candidate_params_invalid" in body["why_not"]
    assert body["now"]["house_curve_c"] is None


def test_a_config_race_has_its_own_code(rig: Rig, monkeypatch: pytest.MonkeyPatch) -> None:
    """A base_version race during the approval answers 409 with code config_changed."""
    stored = rig.house_curve.propose(rig.learner.runs[0])
    assert stored is not None

    def raced(*_: Any, **__: Any) -> None:
        """Refuse as a stale base_version does."""
        raise ConfigRefusedError(
            409, {"detail": "the configuration changed meanwhile", "version": 7}
        )

    monkeypatch.setattr(rig.manager, "apply", raced)
    with pytest.raises(HouseCurveRefusedError) as refused:
        rig.house_curve.approve(stored.id, Actor("admin"))
    assert refused.value.status == 409
    assert refused.value.body["code"] == "config_changed"
    assert refused.value.body["version"] == 7
    pending = rig.house_curve.store.pending()
    assert pending is not None
    assert pending.id == stored.id


def test_a_superseded_candidate_has_its_own_code(rig: Rig) -> None:
    """Approving a candidate that is not the pending one says candidate_not_pending."""
    first = rig.house_curve.propose(rig.learner.runs[0])
    rig.house_curve.propose(rig.learner.runs[1])
    assert first is not None
    with pytest.raises(HouseCurveRefusedError) as refused:
        rig.house_curve.approve(first.id, Actor("admin"))
    assert refused.value.body["code"] == "candidate_not_pending"


def test_a_hand_edit_under_the_candidate_id_is_reported(rig: Rig, client: TestClient) -> None:
    """Parameters edited after the approval: edited true, without the candidate's bands."""
    stored = rig.house_curve.propose(rig.learner.runs[0])
    assert stored is not None
    rig.house_curve.approve(stored.id, Actor("admin"))
    _, body = rig.house_curve.active()
    assert body is not None
    assert body["edited"] is False
    assert body["bands"]["h"] is not None
    latest = rig.manager.store.latest()
    assert latest is not None
    rig.clock.advance(120.0)
    rig.manager.apply(latest.version, {"control_house_curve_h_w_per_k": 300.0}, Actor("admin"))
    active = client.get(f"{BASE}/insight/house-curve", headers=read()).json()["active"]
    assert active["edited"] is True
    assert active["h_w_per_k"] == 300.0
    assert active["candidate_id"] == stored.id
    assert active["bands"] == {"h": None, "g": None, "sun": None, "c_cycle": None}
    assert active["approved_by"] == "admin"
