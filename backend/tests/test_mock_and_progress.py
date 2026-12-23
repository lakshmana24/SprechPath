"""Tests for M15 Full Mock Exam, Sprechen /25 scaling, Progress Dashboard, and Mistake Bank retry."""

import json
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect

from app.config import Settings
from app.main import create_app
from app.mock_exam import map_sprechen_report_to_25
from app.providers.base import ChatMessage, LLMResponse

_BACKEND_ROOT = Path(__file__).resolve().parents[1]


def _write_approved_sets(content_dir: Path) -> None:
    """Create minimal valid, approved Lesen/Hören/Schreiben sets in tmp_path."""
    # --- Lesen (20 items: 5 per Teil 1..4) ---
    lesen_dir = content_dir / "lesen"
    lesen_dir.mkdir(parents=True, exist_ok=True)
    lesen_data = {
        "module": "lesen",
        "set_id": "set1",
        "teile": [
            {
                "teil": t,
                "title": f"Lesen Teil {t}",
                "text_type": "text",
                "body": "Anna fährt heute mit dem Zug nach München und kauft Fahrkarten.",
                "items": [
                    {
                        "id": f"lesen_set1_t{t}_{i}",
                        "set_id": "set1",
                        "teil": t,
                        "prompt": f"Frage {t}.{i}",
                        "options": {"a": "Option A", "b": "Option B", "c": "Option C"},
                        "answer_key": "a",
                        "rationale": "Steht im Text.",
                        "status": "approved",
                    }
                    for i in range(1, 6)
                ],
            }
            for t in (1, 2, 3)
        ]
        + [
            {
                "teil": 4,
                "title": "Anzeigen",
                "ads": [
                    {"label": lbl, "title": f"Kurs {lbl}", "body": "Deutsch lernen."}
                    for lbl in ("a", "b", "c", "d", "e", "f")
                ],
                "items": [
                    {
                        "id": f"lesen_set1_t4_{idx}",
                        "set_id": "set1",
                        "teil": 4,
                        "person_name": f"Person {idx}",
                        "situation": "Sucht einen Kurs.",
                        "answer_key": key,
                        "rationale": "Passt zur Anzeige.",
                        "status": "approved",
                    }
                    for idx, key in enumerate(("a", "b", "c", "d", "X"), start=1)
                ],
            }
        ],
    }
    (lesen_dir / "set1.json").write_text(json.dumps(lesen_data), encoding="utf-8")

    # --- Hören (20 items: 5 per Teil 1..4) ---
    hoeren_dir = content_dir / "hoeren"
    hoeren_dir.mkdir(parents=True, exist_ok=True)
    icon_opts_9 = {
        k: {"icon": "☕", "label": f"Ort {k}"}
        for k in ("a", "b", "c", "d", "e", "f", "g", "h", "i")
    }
    icon_opts_3 = {
        k: {"icon": "🚆", "label": f"Wahl {k}"} for k in ("a", "b", "c")
    }
    hoeren_data = {
        "module": "hoeren",
        "set_id": "set1",
        "teile": [
            {
                "teil": 1,
                "items": [
                    {
                        "id": f"hoeren_set1_t1_{i}",
                        "set_id": "set1",
                        "teil": 1,
                        "plays": 2,
                        "script": [
                            {"speaker": "Ansage", "gender": "female", "text": "Der Zug kommt gleich."}
                        ],
                        "prompt": f"Ansage {i}?",
                        "options": {"a": "Zug", "b": "Bus", "c": "Taxi"},
                        "answer_key": "a",
                        "rationale": "Zug genannt.",
                        "status": "approved",
                    }
                    for i in range(1, 6)
                ],
            },
            {
                "teil": 2,
                "plays": 1,
                "title": "Gespräch im Büro",
                "script": [
                    {"speaker": "Tim", "gender": "male", "text": "Wo treffen wir uns?"},
                    {"speaker": "Mia", "gender": "female", "text": "Im Café."},
                ],
                "options": icon_opts_9,
                "items": [
                    {
                        "id": f"hoeren_set1_t2_{idx}",
                        "set_id": "set1",
                        "teil": 2,
                        "prompt": f"Tag {idx}",
                        "answer_key": key,
                        "rationale": "Im Dialog gesagt.",
                        "status": "approved",
                    }
                    for idx, key in enumerate(("a", "b", "c", "d", "e"), start=1)
                ],
            },
            {
                "teil": 3,
                "items": [
                    {
                        "id": f"hoeren_set1_t3_{i}",
                        "set_id": "set1",
                        "teil": 3,
                        "plays": 1,
                        "script": [
                            {"speaker": "Paul", "gender": "male", "text": "Fahren wir Bahn?"},
                            {"speaker": "Eva", "gender": "female", "text": "Ja, gern."},
                        ],
                        "prompt": f"Gespräch {i}",
                        "options": icon_opts_3,
                        "answer_key": "a",
                        "rationale": "Ja zur Bahn.",
                        "status": "approved",
                    }
                    for i in range(1, 6)
                ],
            },
            {
                "teil": 4,
                "plays": 2,
                "title": "Radiointerview",
                "script": [
                    {"speaker": "Mod", "gender": "female", "text": "Was machen Sie?"},
                    {"speaker": "Gast", "gender": "male", "text": "Ich koche gern."},
                ],
                "items": [
                    {
                        "id": f"hoeren_set1_t4_{i}",
                        "set_id": "set1",
                        "teil": 4,
                        "statement": f"Aussage {i}",
                        "answer_key": "richtig",
                        "rationale": "Stimmt.",
                        "status": "approved",
                    }
                    for i in range(1, 6)
                ],
            },
        ],
    }
    (hoeren_dir / "set1.json").write_text(json.dumps(hoeren_data), encoding="utf-8")

    # --- Schreiben (2 tasks) ---
    schreiben_dir = content_dir / "schreiben"
    schreiben_dir.mkdir(parents=True, exist_ok=True)
    schreiben_data = {
        "module": "schreiben",
        "set_id": "set1",
        "tasks": [
            {
                "id": "schreiben_set1_t1",
                "set_id": "set1",
                "teil": 1,
                "task_type": "sms",
                "register": "du",
                "word_min": 20,
                "word_max": 30,
                "situation": "Du kommst heute später.",
                "content_points": ["Entschuldige dich.", "Grund nennen.", "Neue Zeit."],
                "sample_solution": (
                    "Hallo Ben, es tut mir leid, mein Zug hat leider Verspätung. "
                    "Ich komme erst um neunzehn Uhr ins Café. Bis gleich! Anna"
                ),
                "rationale": "Alle drei Punkte da.",
                "status": "approved",
            },
            {
                "id": "schreiben_set1_t2",
                "set_id": "set1",
                "teil": 2,
                "task_type": "email",
                "register": "Sie",
                "word_min": 30,
                "word_max": 40,
                "situation": "Sie können am Mittwoch nicht zum Kurs kommen.",
                "content_points": ["Warum schreiben Sie?", "Wann nächster Termin?", "Antwort."],
                "sample_solution": (
                    "Sehr geehrte Frau Klein, leider muss ich am Mittwoch arbeiten "
                    "und kann nicht zum Kurs kommen. Kann ich bitte am Freitag kommen? "
                    "Bitte schreiben Sie mir kurz zurück. Mit freundlichen Grüßen, Anna"
                ),
                "rationale": "Formelle E-Mail mit Sie.",
                "status": "approved",
            },
        ],
    }
    (schreiben_dir / "set1.json").write_text(json.dumps(schreiben_data), encoding="utf-8")


class _MockFlowLLM:
    """Fake LLM serving both Schreiben rubric JSON and Sprechen dialogue + report JSON."""

    def __init__(self, *, tf_score: int = 4, lang_score: int = 4) -> None:
        self.tf_score = tf_score
        self.lang_score = lang_score

    async def generate(
        self,
        messages: list[ChatMessage],
        *,
        max_tokens: int | None = None,
        temperature: float | None = None,
        json_mode: bool = False,
        raise_on_failure: bool = False,
    ) -> LLMResponse:
        combined = "\n".join(m.content for m in messages)
        if json_mode and "task_fulfilment" in combined and "phrases_to_practise" in combined:
            return LLMResponse(
                text=json.dumps(
                    {
                        "task_fulfilment": {
                            "score": self.tf_score,
                            "reason": "Clear A2 interaction.",
                            "examples": ["Ich heiße Anna."],
                        },
                        "language": {
                            "score": self.lang_score,
                            "reason": "Solid A2 grammar and vocabulary.",
                            "examples": ["Ich lerne Deutsch."],
                        },
                        "mistakes": [
                            {
                                "mistake": "ich komme aus berlin",
                                "correction": "Ich komme aus Berlin.",
                                "note": "Capitalize nouns.",
                            }
                        ],
                        "phrases_to_practise": [
                            "Ich heiße Anna.",
                            "Wie geht es Ihnen?",
                            "Wann hast du Zeit?",
                            "Das passt gut.",
                            "Bis Freitag!",
                        ],
                    }
                ),
                model="fake-llm",
                total_tokens=120,
                is_fallback=False,
            )
        if json_mode:
            return LLMResponse(
                text=json.dumps(
                    {
                        "content_points": [
                            {"point": "Punkt 1", "covered": True, "quote": "es tut mir leid"},
                            {"point": "Punkt 2", "covered": True, "quote": "Verspätung"},
                            {"point": "Punkt 3", "covered": True, "quote": "neunzehn Uhr"},
                        ],
                        "criteria": {
                            "task_fulfilment": {"grade": "A", "score": 2.5, "reason": "Complete."},
                            "coherence": {"grade": "A", "score": 2.5, "reason": "Clear."},
                            "vocabulary": {"grade": "B", "score": 2.0, "reason": "Good A2 words."},
                            "structures": {"grade": "A", "score": 2.5, "reason": "Correct verb placement."},
                        },
                        "corrections": [],
                    }
                ),
                model="fake-llm",
                total_tokens=100,
                is_fallback=False,
            )
        return LLMResponse(
            text="Guten Tag! Bitte stellen Sie sich kurz vor.",
            model="fake-llm",
            total_tokens=15,
            is_fallback=False,
        )


def test_alembic_0006_creates_mock_exams_without_audio(tmp_path: Path) -> None:
    db_path = tmp_path / "mig0006.db"
    alembic_cfg = Config(str(_BACKEND_ROOT / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(_BACKEND_ROOT / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_path.as_posix()}")

    command.upgrade(alembic_cfg, "head")

    engine = create_engine(f"sqlite:///{db_path.as_posix()}")
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    assert {"sessions", "turns", "reports", "attempts", "mistakes", "mock_exams"}.issubset(
        tables
    )
    cols = {c["name"] for c in inspector.get_columns("mock_exams")}
    assert {
        "id",
        "user_display_name",
        "started_at",
        "finished_at",
        "lesen_attempt_id",
        "hoeren_attempt_id",
        "schreiben_attempt_id",
        "sprechen_session_id",
        "total_score",
        "passed",
        "breakdown_json",
    }.issubset(cols)
    assert all("audio" not in c for c in cols)


def test_sprechen_score_formulas() -> None:
    rep_pass = {
        "task_fulfilment": {"score": 3},
        "language": {"score": 3},
        "pronunciation": {"score": None},
    }
    rep_max = {
        "task_fulfilment": {"score": 5},
        "language": {"score": 5},
    }
    default_cfg = Settings(app_env="test", sprechen_score_formula="default")
    conservative_cfg = Settings(app_env="test", sprechen_score_formula="conservative")

    assert map_sprechen_report_to_25(rep_pass, default_cfg)["scaled_score"] == 15.0
    assert map_sprechen_report_to_25(rep_max, default_cfg)["scaled_score"] == 25.0
    assert map_sprechen_report_to_25(rep_pass, conservative_cfg)["scaled_score"] == 12.0
    assert map_sprechen_report_to_25(rep_max, conservative_cfg)["scaled_score"] == 20.0
    assert (
        "not assessed"
        in map_sprechen_report_to_25(rep_pass, default_cfg)["note"].lower()
    )


def test_full_mock_exam_flow_refresh_progress_and_mistake_retry(tmp_path: Path) -> None:
    content_dir = tmp_path / "content"
    _write_approved_sets(content_dir)

    settings = Settings(
        app_env="test",
        database_url=f"sqlite:///{(tmp_path / 'mock.db').as_posix()}",
        content_dir=str(content_dir),
        voices_dir=str(tmp_path / "voices"),
        audio_cache_dir=str(tmp_path / "audio_cache"),
        invite_codes="testcode",
        secret_key="test-secret-key",
        tts_provider="browser",
        allow_unapproved_content=False,
        sprechen_score_formula="default",
    )
    app = create_app(settings=settings, llm_provider=_MockFlowLLM(tf_score=4, lang_score=4))

    with TestClient(app) as client:
        login = client.post(
            "/api/login", json={"invite_code": "testcode", "display_name": "Anna"}
        )
        assert login.status_code == 200

        # 1. Start full mock -> begins at Lesen, zero answer keys leaked.
        start_resp = client.post("/api/mock")
        assert start_resp.status_code == 200
        mock_data = start_resp.json()
        mock_id = mock_data["mock_id"]
        assert mock_data["stage"] == "lesen"
        lesen_att = mock_data["active_attempt"]
        assert "answer_key" not in json.dumps(lesen_att)

        # Autosave partial Lesen answers and simulate F5 refresh via GET /api/mock/{id}.
        client.post(
            f"/api/attempts/{lesen_att['attempt_id']}/answers",
            json={"answers": {"lesen_set1_t1_1": "a", "lesen_set1_t1_2": "b"}},
        )
        refreshed = client.get(f"/api/mock/{mock_id}")
        assert refreshed.status_code == 200
        assert refreshed.json()["stage"] == "lesen"
        assert refreshed.json()["active_attempt"]["answers"]["lesen_set1_t1_2"] == "b"

        # Submit Lesen with 19/20 right and 1 intentional mistake (lesen_set1_t1_2 = "b").
        lesen_answers = {}
        for t in (1, 2, 3):
            for i in range(1, 6):
                lesen_answers[f"lesen_set1_t{t}_{i}"] = "a"
        lesen_answers["lesen_set1_t1_2"] = "b"
        for idx, k in enumerate(("a", "b", "c", "d", "X"), start=1):
            lesen_answers[f"lesen_set1_t4_{idx}"] = k

        sub_lesen = client.post(
            f"/api/attempts/{lesen_att['attempt_id']}/submit",
            json={"answers": lesen_answers},
        )
        assert sub_lesen.status_code == 200
        assert sub_lesen.json()["feedback_hidden"] is True

        # After Lesen -> break_hoeren (no scores leaked yet).
        state_break1 = client.get(f"/api/mock/{mock_id}").json()
        assert state_break1["stage"] == "break_hoeren"
        assert state_break1["result"] is None

        # Advance to Hören -> submit all 20 right -> break_schreiben.
        hoeren_start = client.post(f"/api/mock/{mock_id}/next").json()
        assert hoeren_start["stage"] == "hoeren"
        hoeren_att_id = hoeren_start["active_attempt"]["attempt_id"]
        hoeren_answers = {}
        for i in range(1, 6):
            hoeren_answers[f"hoeren_set1_t1_{i}"] = "a"
            hoeren_answers[f"hoeren_set1_t3_{i}"] = "a"
            hoeren_answers[f"hoeren_set1_t4_{i}"] = "richtig"
        for idx, k in enumerate(("a", "b", "c", "d", "e"), start=1):
            hoeren_answers[f"hoeren_set1_t2_{idx}"] = k

        sub_hoeren = client.post(
            f"/api/attempts/{hoeren_att_id}/submit", json={"answers": hoeren_answers}
        )
        assert sub_hoeren.status_code == 200
        assert client.get(f"/api/mock/{mock_id}").json()["stage"] == "break_schreiben"

        # Advance to Schreiben -> submit -> break_sprechen.
        schreiben_start = client.post(f"/api/mock/{mock_id}/next").json()
        assert schreiben_start["stage"] == "schreiben"
        schreiben_att_id = schreiben_start["active_attempt"]["attempt_id"]
        sub_schreiben = client.post(
            f"/api/attempts/{schreiben_att_id}/submit",
            json={
                "answers": {
                    "schreiben_set1_t1": (
                        "Hallo Ben, es tut mir leid, mein Zug hat leider Verspätung. "
                        "Ich komme heute erst um neunzehn Uhr ins Café. Bis gleich! Anna"
                    ),
                    "schreiben_set1_t2": (
                        "Sehr geehrte Frau Klein, leider muss ich am Mittwoch arbeiten und "
                        "kann nicht zum Kurs kommen. Kann ich am Freitag kommen? "
                        "Bitte schreiben Sie mir kurz zurück. Mit freundlichen Grüßen, Anna"
                    ),
                }
            },
        )
        assert sub_schreiben.status_code == 200
        assert client.get(f"/api/mock/{mock_id}").json()["stage"] == "break_sprechen"

        # Run Sprechen over WebSocket linked with ?mock_id=<id>.
        with client.websocket_connect(f"/ws/exam?mock_id={mock_id}") as ws:
            _init_state = ws.receive_json()
            ws.send_json({"type": "start"})
            while True:
                msg = ws.receive_json()
                if msg["type"] == "bot":
                    break
            ws.send_json({"type": "user_text", "text": "Hallo, ich heiße Anna und komme aus Berlin."})
            while True:
                msg = ws.receive_json()
                if msg["type"] == "bot":
                    break
            ws.send_json({"type": "end"})
            saw_report = False
            while True:
                msg = ws.receive_json()
                if msg["type"] == "report":
                    saw_report = True
                    break
            assert saw_report

        # Finalize automatically -> completed 100-pt practice report!
        final_mock = client.get(f"/api/mock/{mock_id}").json()
        assert final_mock["stage"] == "completed"
        res = final_mock["result"]
        assert res["written_total"] > 45.0
        assert res["oral_total"] == 20.0
        assert res["total_score"] == round(res["written_total"] + res["oral_total"], 2)
        assert res["passed"] is True
        assert "pronunciation" in res["modules"]["sprechen"]["note"].lower()
        assert "practice estimate" in res["disclaimer"].lower()

        # Check Dashboard & Mistake Bank retry flow.
        dash = client.get("/api/progress").json()
        assert len(dash["skills"]["lesen"]) == 1
        assert len(dash["skills"]["hoeren"]) == 1
        assert len(dash["skills"]["schreiben"]) == 1
        assert len(dash["skills"]["sprechen"]) == 1
        assert len(dash["recent_mocks"]) == 1
        assert dash["streak"]["current_streak_days"] >= 1
        assert dash["mistakes"]["total_unreviewed"] >= 1

        retry_set = client.get("/api/mistakes/retry")
        assert retry_set.status_code == 200
        retry_payload = retry_set.json()
        assert "answer_key" not in json.dumps(retry_payload)
        lesen_mistake = next(
            it for it in retry_payload["items"] if it["item_id"] == "lesen_set1_t1_2"
        )

        # Solve mistake correctly -> reviewed_at set -> unreviewed count drops!
        submit_retry = client.post(
            "/api/mistakes/retry",
            json={
                "answers": {str(lesen_mistake["mistake_id"]): "a"},
                "reviewed_ids": [],
            },
        )
        assert submit_retry.status_code == 200
        assert submit_retry.json()["correct_count"] == 1

        dash_after = client.get("/api/progress").json()
        assert (
            dash_after["mistakes"]["total_unreviewed"]
            < dash["mistakes"]["total_unreviewed"]
        )


def test_mock_pass_fail_written_and_oral_minimums(tmp_path: Path) -> None:
    content_dir = tmp_path / "content"
    _write_approved_sets(content_dir)

    settings = Settings(
        app_env="test",
        database_url=f"sqlite:///{(tmp_path / 'fail_bounds.db').as_posix()}",
        content_dir=str(content_dir),
        voices_dir=str(tmp_path / "voices"),
        audio_cache_dir=str(tmp_path / "audio_cache"),
        invite_codes="testcode",
        secret_key="test-secret-key",
        tts_provider="browser",
        allow_unapproved_content=False,
    )
    # Oral tf=2 + lang=2 -> 10/25 (< 15 oral minimum) even though written=75 -> total=85 -> MUST FAIL.
    app = create_app(settings=settings, llm_provider=_MockFlowLLM(tf_score=2, lang_score=2))

    with TestClient(app) as client:
        client.post("/api/login", json={"invite_code": "testcode", "display_name": "Max"})
        mock_id = client.post("/api/mock").json()["mock_id"]
        lesen_id = client.get(f"/api/mock/{mock_id}").json()["active_attempt"]["attempt_id"]
        lesen_all = {
            **{f"lesen_set1_t{t}_{i}": "a" for t in (1, 2, 3) for i in range(1, 6)},
            **{f"lesen_set1_t4_{idx}": k for idx, k in enumerate(("a", "b", "c", "d", "X"), 1)},
        }
        client.post(f"/api/attempts/{lesen_id}/submit", json={"answers": lesen_all})

        hoeren_id = client.post(f"/api/mock/{mock_id}/next").json()["active_attempt"]["attempt_id"]
        hoeren_all = {
            **{f"hoeren_set1_t1_{i}": "a" for i in range(1, 6)},
            **{f"hoeren_set1_t2_{idx}": k for idx, k in enumerate(("a", "b", "c", "d", "e"), 1)},
            **{f"hoeren_set1_t3_{i}": "a" for i in range(1, 6)},
            **{f"hoeren_set1_t4_{i}": "richtig" for i in range(1, 6)},
        }
        client.post(f"/api/attempts/{hoeren_id}/submit", json={"answers": hoeren_all})

        schreiben_id = client.post(f"/api/mock/{mock_id}/next").json()["active_attempt"]["attempt_id"]
        client.post(
            f"/api/attempts/{schreiben_id}/submit",
            json={
                "answers": {
                    "schreiben_set1_t1": (
                        "Hallo Ben, es tut mir leid, mein Zug hat leider Verspätung. "
                        "Ich komme erst um neunzehn Uhr ins Café. Bis gleich! Max"
                    ),
                    "schreiben_set1_t2": (
                        "Sehr geehrte Frau Klein, leider muss ich am Mittwoch arbeiten und "
                        "kann nicht zum Kurs kommen. Kann ich am Freitag kommen? "
                        "Bitte schreiben Sie mir kurz zurück. Mit freundlichen Grüßen, Max"
                    ),
                }
            },
        )

        with client.websocket_connect(f"/ws/exam?mock_id={mock_id}") as ws:
            ws.receive_json()
            ws.send_json({"type": "start"})
            while ws.receive_json()["type"] != "bot":
                pass
            ws.send_json({"type": "user_text", "text": "Hallo, ich bin Max."})
            while ws.receive_json()["type"] != "bot":
                pass
            ws.send_json({"type": "end"})
            while ws.receive_json()["type"] != "report":
                pass

        done = client.get(f"/api/mock/{mock_id}").json()
        assert done["stage"] == "completed"
        assert done["result"]["oral_total"] == 10.0
        assert done["result"]["total_score"] >= 60.0
        assert done["result"]["passed"] is False

        # Another user cannot read Max's mock exam.
        client.post("/api/login", json={"invite_code": "testcode", "display_name": "Bob"})
        assert client.get(f"/api/mock/{mock_id}").status_code == 404
