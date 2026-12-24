"""Tests for exam profiles, catalog API, second dummy profile proof, and migration 0007."""

import json
from pathlib import Path
import random
from typing import Any

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, inspect

from app.config import Settings
from app.content_bank import list_modules_summary, load_module_set
from app.exam import ExamSession, load_card_bank, pick_session_cards
from app.main import create_app
from app.profiles import (
    clear_profile_cache,
    load_catalog,
    load_profile,
)
from app.providers.base import ChatMessage, LLMResponse
from app.voices import VoiceSpec, assign_speaking_voices

_BACKEND_ROOT = Path(__file__).resolve().parents[1]
_REPO_ROOT = _BACKEND_ROOT.parent


class _EchoLLM:
    """Minimal fake LLM capturing system and user prompts for profile assertions."""

    def __init__(self) -> None:
        self.calls: list[list[ChatMessage]] = []

    async def generate(
        self,
        messages: list[ChatMessage],
        *,
        max_tokens: int | None = None,
        temperature: float | None = None,
        json_mode: bool = False,
        model_override: str | None = None,
        raise_on_failure: bool = False,
    ) -> LLMResponse:
        self.calls.append(messages)
        if json_mode:
            return LLMResponse(
                text=json.dumps(
                    {
                        "task_fulfilment": {
                            "score": 4,
                            "reason": "Good effort.",
                            "examples": ["sample"],
                        },
                        "language": {
                            "score": 4,
                            "reason": "Clear sentences.",
                            "examples": ["sample"],
                        },
                        "mistakes": [],
                        "phrases_to_practise": ["p1", "p2", "p3", "p4", "p5"],
                    }
                ),
                model="dummy-model",
                total_tokens=10,
            )
        return LLMResponse(text="Ok, merci.", model="dummy-model", total_tokens=5)


def _create_dummy_profile(tmp_path: Path) -> tuple[Path, Path]:
    """Create a synthetic non-German profile ('xx-dummy-b1') and catalog on disk."""
    profiles_dir = tmp_path / "profiles"
    dummy_dir = profiles_dir / "xx-dummy-b1"
    (dummy_dir / "lesen").mkdir(parents=True)
    (dummy_dir / "sprechen").mkdir(parents=True)

    # Copy base prompt pack from de-goethe-a2 and swap distinguishing markers.
    base_prompts_path = (
        _BACKEND_ROOT / "content" / "profiles" / "de-goethe-a2" / "prompts.json"
    )
    prompts_data = json.loads(base_prompts_path.read_text(encoding="utf-8"))
    prompts_data["examiner_intro_labels"] = {
        "female": "Judge {name}",
        "male": "Judge {name}",
        "unknown": "Judge {name}",
    }
    prompts_data["intro_card"] = {
        "title": "Dummy Intro",
        "prompts": ["Alias", "Planet"],
    }
    prompts_data["intro_opening_prompt"] = (
        "DUMMY_INTRO_MARKER greet '{display_name}' as {examiner_intro}."
    )
    prompts_data["schedule_free_label"] = "open"
    (dummy_dir / "prompts.json").write_text(
        json.dumps(prompts_data, ensure_ascii=False), encoding="utf-8"
    )

    # Minimal voices metadata file for the dummy profile.
    voices_cfg = tmp_path / "dummy_voices.json"
    voices_cfg.write_text(json.dumps({"voices": []}), encoding="utf-8")

    profile_json = {
        "id": "xx-dummy-b1",
        "available": True,
        "language_code": "xx",
        "language_name": "Dummish",
        "exam_code": "mockcert",
        "exam_name": "MockCert",
        "level_code": "B1",
        "level_name": "B1",
        "display_name": "MockCert B1",
        "suite_title": "MockCert B1 Practice Suite",
        "short_label": "Dummish · MockCert · B1",
        "non_affiliation_notice": "Dummy practice estimate only.",
        "content_dir": ".",
        "card_bank_path": "sprechen/cards.json",
        "simulations_dir": "simulations",
        "prompt_pack": "prompts.json",
        "locale": {
            "stt_language": "fr",
            "stt_prompt": "MockCert B1",
            "speech_recognition_lang": "fr-FR",
            "tts_voice_lang": "fr-FR",
        },
        "voices": {
            "config_path": str(voices_cfg),
            "partner_names_female": ["Zoe"],
            "partner_names_male": ["Marc"],
            "partner_names_neutral": ["Sam"],
            "examiner_name_female": "Ms. Nova",
            "examiner_name_male": "Mr. Nova",
            "examiner_name_neutral": "Nova",
        },
        "language_limits": {
            "max_avg_sentence_words": 18.0,
            "max_sentence_words": 28,
            "max_words_per_bot_turn": 30,
            "max_words_per_bot_sentence": 18,
            "banned_patterns": [],
        },
        "scoring": {
            "scale_factor": 2.0,
            "pass_total": 50,
            "pass_written_min": 30,
            "pass_oral_min": 10,
            "written_max": 60.0,
            "oral_max": 20.0,
            "total_max": 80.0,
            "module_max_scaled": 20.0,
            "sprechen_score_formula": "conservative",
            "schreiben_task_max_raw": 10.0,
            "schreiben_criterion_max": 2.5,
        },
        "modules": {
            "lesen": {
                "enabled": True,
                "label": "Reading",
                "parts": 1,
                "expected_items": 1,
                "timer_minutes": 42,
                "max_raw": 1.0,
                "max_scaled": 2.0,
            },
            "hoeren": {
                "enabled": False,
                "label": "Listening",
                "parts": 1,
                "expected_items": 1,
                "timer_minutes": 25,
                "max_raw": 1.0,
                "max_scaled": 2.0,
            },
            "schreiben": {
                "enabled": False,
                "label": "Writing",
                "parts": 1,
                "expected_items": 1,
                "timer_minutes": 20,
                "max_raw": 10.0,
                "max_scaled": 20.0,
            },
            "sprechen": {
                "enabled": True,
                "label": "Speaking",
                "parts": 3,
                "expected_items": 3,
                "timer_minutes": 12,
                "max_raw": 10.0,
                "max_scaled": 20.0,
                "teil1_cards_per_side": 2,
                "teil2_followup_questions": 1,
                "teil3_max_user_turns": 2,
            },
        },
    }
    (dummy_dir / "profile.json").write_text(
        json.dumps(profile_json, ensure_ascii=False), encoding="utf-8"
    )

    # Minimal 1-item approved Lesen set.
    lesen_set = {
        "module": "lesen",
        "set_id": "dset1",
        "teile": [
            {
                "teil": 1,
                "title": "Dummy Passage",
                "text_type": "note",
                "body": "Bonjour monde.",
                "items": [
                    {
                        "id": "lesen_dset1_t1_1",
                        "set_id": "dset1",
                        "teil": 1,
                        "prompt": "Pick a:",
                        "options": {"a": "Alpha", "b": "Beta", "c": "Gamma"},
                        "answer_key": "a",
                        "rationale": "Alpha matches.",
                        "status": "approved",
                    }
                ],
            }
        ],
    }
    (dummy_dir / "lesen" / "dset1.json").write_text(
        json.dumps(lesen_set, ensure_ascii=False), encoding="utf-8"
    )

    # Minimal card bank satisfying CardBank min_length constraints.
    cards = {
        "teil1_sets": [
            {
                "id": f"dt1_{i}",
                "theme": "Sample",
                "user_cards": ["A", "B", "C", "D"],
                "partner_cards": ["W", "X", "Y", "Z"],
            }
            for i in range(12)
        ],
        "teil2_topics": [
            {"id": f"dt2_{i}", "prompt": "Topic", "keywords": ["k1", "k2", "k3"]}
            for i in range(10)
        ],
        "teil3_scenarios": [
            {
                "id": f"dt3_{i}",
                "title": "Plan",
                "situation": "Meet up",
                "user_schedule": [
                    {"time": "10:00", "activity": "Free", "free": True},
                    {"time": "11:00", "activity": "Busy", "free": False},
                    {"time": "12:00", "activity": "Busy", "free": False},
                ],
                "partner_schedule": [
                    {"time": "10:00", "activity": "Free", "free": True},
                    {"time": "11:00", "activity": "Busy", "free": False},
                    {"time": "12:00", "activity": "Busy", "free": False},
                ],
            }
            for i in range(6)
        ],
    }
    (dummy_dir / "sprechen" / "cards.json").write_text(
        json.dumps(cards, ensure_ascii=False), encoding="utf-8"
    )

    catalog_path = tmp_path / "catalog.json"
    catalog = {
        "default_profile_id": "xx-dummy-b1",
        "languages": [
            {
                "code": "xx",
                "name": "Dummish",
                "exams": [
                    {
                        "code": "mockcert",
                        "name": "MockCert",
                        "levels": [
                            {
                                "code": "B1",
                                "name": "B1",
                                "profile_id": "xx-dummy-b1",
                                "available": True,
                            },
                            {
                                "code": "C1",
                                "name": "C1",
                                "profile_id": "xx-dummy-c1",
                                "available": False,
                            },
                        ],
                    }
                ],
            }
        ],
    }
    catalog_path.write_text(json.dumps(catalog), encoding="utf-8")
    return profiles_dir, catalog_path


def test_real_catalog_and_de_goethe_a2_profile() -> None:
    """Real catalog exposes de-goethe-a2 available and requested placeholders disabled."""
    clear_profile_cache()
    cfg = Settings(
        app_env="test",
        profiles_dir=str(_BACKEND_ROOT / "content" / "profiles"),
        catalog_path=str(_BACKEND_ROOT / "content" / "catalog.json"),
        default_profile_id="de-goethe-a2",
    )
    catalog = load_catalog(cfg)
    assert catalog.available_profile_ids() == ["de-goethe-a2"]
    for unavailable_id in ("de-goethe-b1", "de-telc-a2", "en-ielts", "fr-delf-a2"):
        level = catalog.find_level_by_profile_id(unavailable_id)
        assert level is not None, f"Missing placeholder {unavailable_id}"
        assert level.available is False

    profile = load_profile("de-goethe-a2", cfg, require_available=True)
    assert profile.locale.speech_recognition_lang == "de-DE"
    assert profile.scoring.scale_factor == 1.25
    assert profile.resolve_card_bank_path().is_file()
    assert profile.resolve_voices_config_path().is_file()


async def test_second_dummy_profile_proves_engine_is_data_driven(tmp_path: Path) -> None:
    """Engine runs cleanly with a synthetic non-German profile without hardcoded A2 constants."""
    clear_profile_cache()
    profiles_dir, catalog_path = _create_dummy_profile(tmp_path)
    cfg = Settings(
        app_env="test",
        fake_providers=True,
        default_profile_id="xx-dummy-b1",
        profiles_dir=str(profiles_dir),
        catalog_path=str(catalog_path),
        content_dir=str(profiles_dir / "xx-dummy-b1"),
        voices_dir=str(tmp_path / "no_voices"),
        audio_cache_dir=str(tmp_path / "cache"),
        database_url=f"sqlite:///{(tmp_path / 'dummy.db').as_posix()}",
        invite_codes="code1",
        secret_key="test-secret",
    )
    profile = load_profile("xx-dummy-b1", cfg, require_available=True)

    # Module summary uses profile's expected_items=1 and skips disabled hoeren/schreiben.
    summary = list_modules_summary(cfg, profile=profile)
    assert len(summary["lesen"]) == 1
    assert summary["lesen"][0]["complete"] is True
    assert summary["lesen"][0]["expected_items"] == 1
    assert summary["hoeren"] == []
    assert summary["schreiben"] == []
    assert load_module_set("lesen", "dset1", cfg, profile=profile).set_id == "dset1"

    # ExamSession uses dummy persona names, prompt pack, intro card, and limits.
    llm = _EchoLLM()
    pool = [
        VoiceSpec(
            id="v1",
            display_name="V1",
            gender="female",
            enabled=True,
            model_path=tmp_path / "v1.onnx",
            config_path=tmp_path / "v1.onnx.json",
            base_length_scale=1.0,
            config_length_scale=None,
        ),
        VoiceSpec(
            id="v2",
            display_name="V2",
            gender="male",
            enabled=True,
            model_path=tmp_path / "v2.onnx",
            config_path=tmp_path / "v2.onnx.json",
            base_length_scale=1.0,
            config_length_scale=None,
        ),
    ]
    assigned = assign_speaking_voices(pool, cfg, seed=1, piper_available=True, profile=profile)
    assert assigned.examiner.persona_name in ("Ms. Nova", "Mr. Nova")
    assert assigned.partner.persona_name in ("Zoe", "Marc")

    bank = load_card_bank(profile.resolve_card_bank_path())
    session = ExamSession(
        display_name="Tester",
        settings=cfg,
        llm=llm,
        cards=pick_session_cards(bank, rng=random.Random(1)),
        voice_assignment=assigned,
        profile=profile,
    )
    step = await session.start()
    assert step.card == {"title": "Dummy Intro", "prompts": ["Alias", "Planet"]}
    assert session.teil1_total_cards == 2
    assert any("DUMMY_INTRO_MARKER" in m.content for m in llm.calls[0])

    # API routes respect profile timers, scale factor, and unavailable profile rejection.
    app = create_app(cfg)
    with TestClient(app) as client:
        assert client.post(
            "/api/login", json={"invite_code": "code1", "display_name": "DummyUser"}
        ).status_code == 200

        cat_res = client.get("/api/catalog")
        assert cat_res.status_code == 200
        cat_body = cat_res.json()
        assert cat_body["default_profile_id"] == "xx-dummy-b1"
        assert cat_body["profiles"]["xx-dummy-b1"]["locale"]["tts_voice_lang"] == "fr-FR"

        att_res = client.post(
            "/api/attempts",
            json={
                "module": "lesen",
                "set_id": "dset1",
                "mode": "exam",
                "profile": "xx-dummy-b1",
            },
        )
        assert att_res.status_code == 200
        att = att_res.json()
        assert att["profile_id"] == "xx-dummy-b1"
        assert att["timer_minutes"] == 42

        sub_res = client.post(
            f"/api/attempts/{att['attempt_id']}/submit",
            json={"answers": {"lesen_dset1_t1_1": "a"}},
        )
        assert sub_res.status_code == 200
        sub = sub_res.json()
        assert sub["scaled_score"] == 2.0  # 1 * profile scale_factor=2.0
        assert sub["disclaimer"] == "Dummy practice estimate only."

        bad_res = client.get("/api/modules?profile=nonexistent-profile")
        assert bad_res.status_code == 404


def test_alembic_0007_profile_id_upgrade_and_downgrade(tmp_path: Path) -> None:
    """Migration 0007 adds and drops profile_id cleanly on sessions, attempts, and mock_exams."""
    db_path = tmp_path / "mig.db"
    alembic_cfg = Config(str(_BACKEND_ROOT / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(_BACKEND_ROOT / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_path.as_posix()}")

    command.upgrade(alembic_cfg, "0006_mock_exams")
    engine = create_engine(f"sqlite:///{db_path.as_posix()}")
    insp = inspect(engine)
    for table in ("sessions", "attempts", "mock_exams"):
        assert "profile_id" not in {c["name"] for c in insp.get_columns(table)}

    command.upgrade(alembic_cfg, "head")
    insp = inspect(engine)
    for table in ("sessions", "attempts", "mock_exams"):
        assert "profile_id" in {c["name"] for c in insp.get_columns(table)}

    command.downgrade(alembic_cfg, "0006_mock_exams")
    insp = inspect(engine)
    for table in ("sessions", "attempts", "mock_exams"):
        assert "profile_id" not in {c["name"] for c in insp.get_columns(table)}
    engine.dispose()
