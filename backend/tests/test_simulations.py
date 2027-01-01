"""Tests for M26 ungraded real-life speaking simulations."""

import asyncio
import json
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import inspect

from app.config import Settings
from app.main import create_app
from app.profiles import load_profile
from app.providers.base import ChatMessage, LLMResponse, ProviderError
from app.providers.fakes import FakeLLMProvider
from app.simulations import (
    SimulationScenario,
    SimulationSession,
    assign_persona_voice,
    generate_simulation_report,
    load_simulation_scenarios,
)
from app.voices import VoiceSpec


class _ScriptedLLM:
    """Test double returning queued responses or raising ProviderError."""

    def __init__(self, responses: list[str | Exception]) -> None:
        self._responses = list(responses)
        self.calls = 0

    async def generate(
        self,
        messages: list[ChatMessage],
        *,
        max_tokens: int | None = None,
        temperature: float | None = None,
        json_mode: bool = False,
        raise_on_failure: bool = False,
    ) -> LLMResponse:
        _ = (messages, max_tokens, temperature, json_mode, raise_on_failure)
        self.calls += 1
        item = self._responses.pop(0) if self._responses else "Alles klar!"
        if isinstance(item, Exception):
            raise item
        return LLMResponse(text=item, model="test/scripted", total_tokens=20)


def _make_settings(tmp_path: Path, **overrides) -> Settings:
    params = {
        "app_env": "test",
        "fake_providers": True,
        "allow_unapproved_content": True,
        "cookie_secure": False,
        "database_url": f"sqlite:///{(tmp_path / 'sim.db').as_posix()}",
        "voices_dir": str(tmp_path / "no_voices"),
        "audio_cache_dir": str(tmp_path / "cache"),
        "invite_codes": "c1",
        "secret_key": "test-secret",
    }
    params.update(overrides)
    return Settings(**params)


def test_all_12_simulation_scenarios_valid_and_approved(tmp_path: Path) -> None:
    """All 12 A2 scenario files validate against schema, cover categories, and are approved."""
    cfg = _make_settings(tmp_path, allow_unapproved_content=False)
    profile = load_profile("de-goethe-a2", cfg)
    scenarios = load_simulation_scenarios(profile, cfg)

    assert len(scenarios) >= 12
    categories = {sc.category for sc in scenarios}
    assert categories == {"Housing", "University", "Daily life", "Health", "Travel", "Work"}
    for sc in scenarios:
        assert sc.status == "approved", f"{sc.id} must be approved"
        assert 3 <= len(sc.goals) <= 4
        assert 5 <= len(sc.hint_phrases) <= 8
        pub = sc.to_public_dict()
        assert "opening_line" not in pub
        assert "system_prompt" not in pub
        assert "hint_keywords" not in json.dumps(pub)


def test_approval_gate_blocks_unapproved_scenarios(tmp_path: Path) -> None:
    """When ALLOW_UNAPPROVED_CONTENT=false, unapproved scenarios are hidden and return 403."""
    repo_profile_dir = Path(__file__).resolve().parents[1] / "content" / "profiles" / "de-goethe-a2"
    tmp_profiles = tmp_path / "profiles"
    tmp_p = tmp_profiles / "de-goethe-a2"
    (tmp_p / "simulations").mkdir(parents=True)
    (tmp_p / "profile.json").write_text(
        (repo_profile_dir / "profile.json").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    (tmp_p / "prompts.json").write_text(
        (repo_profile_dir / "prompts.json").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    draft_raw = json.loads((repo_profile_dir / "simulations" / "restaurant_order.json").read_text(encoding="utf-8"))
    draft_raw["status"] = "machine_checked"
    (tmp_p / "simulations" / "restaurant_order.json").write_text(
        json.dumps(draft_raw, ensure_ascii=False),
        encoding="utf-8",
    )

    cfg = _make_settings(
        tmp_path,
        allow_unapproved_content=False,
        profiles_dir=str(tmp_profiles),
    )
    app = create_app(cfg)
    with TestClient(app) as client:
        assert client.post(
            "/api/login", json={"invite_code": "c1", "display_name": "Dana"}
        ).status_code == 200

        res = client.get("/api/simulations?profile=de-goethe-a2")
        assert res.status_code == 200
        assert res.json()["scenarios"] == []

        detail = client.get("/api/simulations/restaurant_order?profile=de-goethe-a2")
        assert detail.status_code == 403

        bad_id = client.get("/api/simulations/../secrets?profile=de-goethe-a2")
        assert bad_id.status_code in (400, 404)


def test_simulation_goals_tracking_and_report_retry_fallback(tmp_path: Path) -> None:
    """Goals update on learner utterances; report retries invalid JSON and strips punctuation-only tips."""
    cfg = _make_settings(tmp_path, allow_unapproved_content=True)
    profile = load_profile("de-goethe-a2", cfg)
    scenarios = load_simulation_scenarios(profile, cfg)
    scenario = next(sc for sc in scenarios if sc.id == "restaurant_order")
    pool = [
        VoiceSpec(
            id="de_DE-fake-female",
            display_name="Eva",
            gender="female",
            enabled=True,
            model_path=tmp_path / "f.onnx",
            config_path=tmp_path / "f.onnx.json",
            base_length_scale=1.0,
            config_length_scale=1.0,
        )
    ]
    voices = assign_persona_voice(scenario, pool, seed=7, piper_available=True)

    valid_json = json.dumps(
        {
            "goals": [
                {"id": g.id, "label": g.label, "achieved": i == 0, "evidence": "Guten Tag!"}
                for i, g in enumerate(scenario.goals)
            ],
            "mistakes": [
                {
                    "mistake": "hallo wie gehts",
                    "correction": "Hallo, wie geht's?",
                    "note": "Punctuation and capitalization.",
                },
                {
                    "mistake": "ich nehme ein suppe",
                    "correction": "ich nehme eine Suppe",
                    "note": "Feminine accusative: eine Suppe.",
                },
            ],
            "useful_phrases": [
                "Guten Tag!",
                "Ich hätte gern ...",
                "Was kostet das?",
                "Noch etwas?",
                "Vielen Dank!",
            ],
            "summary": "Clear and polite A2 dialogue. Keep practising everyday phrases.",
        },
        ensure_ascii=False,
    )

    async def _run() -> None:
        llm_ok = _ScriptedLLM(["Gern, was möchten Sie trinken?", "not-json", valid_json])
        sim = SimulationSession(
            display_name="Dana",
            scenario=scenario,
            settings=cfg,
            llm=llm_ok,
            voice_assignment=voices,
            profile=profile,
        )
        start_step = sim.start()
        assert start_step.phase == "ACTIVE"
        assert start_step.bot_text

        # Trigger keyword matching on restaurant/first scenario utterance
        step = await sim.handle_user_turn("Guten Tag! Ich möchte bitte die Speisekarte.")
        assert step.learner_turns == 1
        assert any(g["achieved"] for g in step.goals)

        turns = [
            ("SIM", "partner", start_step.bot_text or ""),
            ("SIM", "user", "Guten Tag! Ich möchte bitte die Speisekarte."),
            ("SIM", "partner", step.bot_text or ""),
        ]
        report = await generate_simulation_report(
            session=sim, turns=turns, llm=llm_ok, settings=cfg
        )
        assert report.kind == "simulation"
        assert report.pronunciation.score is None
        assert "Not assessed" in report.pronunciation.text
        # Retry fired once after invalid JSON
        assert llm_ok.calls == 3
        # Punctuation-only mistake dropped by filter_spoken_mistakes
        assert len(report.mistakes) == 1
        assert report.mistakes[0].mistake == "ich nehme ein suppe"
        assert "score" not in report.model_dump()
        assert "passed" not in report.model_dump()

        # Fallback when LLM errors
        llm_fail = _ScriptedLLM([ProviderError("boom")])
        fallback = await generate_simulation_report(
            session=sim, turns=turns, llm=llm_fail, settings=cfg
        )
        assert fallback.generated_by_model == "fallback"
        assert len(fallback.useful_phrases) == 5

    asyncio.run(_run())


def test_ws_simulation_flow_history_and_shared_seat_cap(tmp_path: Path) -> None:
    """WS /ws/simulation completes, saves to History as simulation, and shares seat cap with /ws/exam."""
    cfg = _make_settings(
        tmp_path,
        allow_unapproved_content=True,
        max_concurrent_sessions=1,
    )
    app = create_app(cfg, llm_provider=FakeLLMProvider())
    with TestClient(app) as client:
        assert client.post(
            "/api/login", json={"invite_code": "c1", "display_name": "Eli"}
        ).status_code == 200

        # Complete one simulation
        with client.websocket_connect(
            "/ws/simulation/restaurant_order?profile=de-goethe-a2"
        ) as ws:
            ready = ws.receive_json()
            assert ready["type"] == "state"
            assert ready["phase"] == "READY"

            # While simulation holds the only seat, /ws/exam must be refused (1013).
            with client.websocket_connect("/ws/exam?profile=de-goethe-a2") as exam_ws:
                err_frame = exam_ws.receive_json()
                assert err_frame["type"] == "error"
                assert err_frame["code"] == "session_cap_reached"

            ws.send_json({"type": "start"})
            state_active = ws.receive_json()
            assert state_active["phase"] == "ACTIVE"
            opening = ws.receive_json()
            assert opening["type"] == "bot"

            ws.send_json({"type": "user_text", "text": "Guten Tag, ich nehme eine Suppe."})
            uf = ws.receive_json()
            assert uf["type"] == "user_final"
            state_after = ws.receive_json()
            assert state_after["learner_turns"] == 1
            assert any(g["achieved"] for g in state_after["goals"])
            bot_reply = ws.receive_json()
            assert bot_reply["type"] == "bot"

            ws.send_json({"type": "end"})
            end_state = ws.receive_json()
            assert end_state["phase"] == "FINISHED"
            report_msg = ws.receive_json()
            assert report_msg["type"] == "sim_report"
            assert report_msg["data"]["kind"] == "simulation"
            session_id = report_msg["session_id"]
            assert session_id

        # Unified history surfaces it with kind=simulation
        hist = client.get("/api/history?profile=de-goethe-a2&kind=simulation")
        assert hist.status_code == 200
        items = hist.json()["items"]
        assert len(items) == 1
        assert items[0]["id"] == session_id
        assert items[0]["kind"] == "simulation"
        assert items[0]["score"] is None

        # Report endpoint exposes kind & scenario_id
        rep = client.get(f"/api/sessions/{session_id}/report")
        assert rep.status_code == 200
        rep_json = rep.json()
        assert rep_json["session"]["kind"] == "simulation"
        assert rep_json["session"]["scenario_id"] == "restaurant_order"
        assert rep_json["report"]["kind"] == "simulation"

        # Progress dashboard counts simulation separately from Sprechen exam scores
        prog = client.get("/api/progress?profile=de-goethe-a2")
        assert prog.status_code == 200
        pdata = prog.json()
        assert pdata["skills"]["sprechen"] == []
        assert pdata["simulations"]["completed_count"] == 1


def test_alembic_0009_upgrade_and_downgrade(tmp_path: Path) -> None:
    """Migration 0009 adds and cleanly drops kind & scenario_id on sessions."""
    db_file = tmp_path / "mig0009.db"
    backend_dir = Path(__file__).resolve().parents[1]
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_file.as_posix()}")

    command.upgrade(alembic_cfg, "0008_session_cards")
    from sqlalchemy import create_engine

    engine = create_engine(f"sqlite:///{db_file.as_posix()}")
    cols_before = {c["name"] for c in inspect(engine).get_columns("sessions")}
    assert "kind" not in cols_before

    command.upgrade(alembic_cfg, "0009_session_kind")
    cols_after = {c["name"] for c in inspect(engine).get_columns("sessions")}
    assert {"kind", "scenario_id"}.issubset(cols_after)

    command.downgrade(alembic_cfg, "0008_session_cards")
    cols_down = {c["name"] for c in inspect(engine).get_columns("sessions")}
    assert "kind" not in cols_down
    assert "scenario_id" not in cols_down
    engine.dispose()


def test_love_simulation_visible_only_to_ramya_and_lakshmana(tmp_path: Path) -> None:
    """The love scenario is hidden (omitted & 404) for other users, visible for Ramya/Lakshmana."""
    cfg = _make_settings(tmp_path, allow_unapproved_content=False)
    app = create_app(cfg)

    with TestClient(app) as other_client:
        assert other_client.post(
            "/api/login", json={"invite_code": "c1", "display_name": "Dana"}
        ).status_code == 200
        ids = {sc["id"] for sc in other_client.get("/api/simulations?profile=de-goethe-a2").json()["scenarios"]}
        assert "love" not in ids
        assert other_client.get("/api/simulations/love?profile=de-goethe-a2").status_code == 404

    for allowed_name in ("Ramya", "Lakshmana"):
        with TestClient(app) as allowed_client:
            assert allowed_client.post(
                "/api/login", json={"invite_code": "c1", "display_name": allowed_name}
            ).status_code == 200
            ids = {sc["id"] for sc in allowed_client.get("/api/simulations?profile=de-goethe-a2").json()["scenarios"]}
            assert "love" in ids
            assert allowed_client.get("/api/simulations/love?profile=de-goethe-a2").status_code == 200
