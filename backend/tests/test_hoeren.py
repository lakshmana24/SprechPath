"""Tests for M12 Hören module: voice assignment, WAV stitching, scoring, and play limits."""

import json
from pathlib import Path
import struct
import sys
import wave

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect

from app.attempts import score_hoeren
from app.config import Settings
from app.content_bank import validate_content_file
from app.db import MistakeRow
from app.hoeren_audio import stitch_pcm_turns
from app.main import create_app
from app.providers.tts_piper import PiperTTSProvider
from app.voices import VoiceSpec, assign_hoeren_voices

_BACKEND_ROOT = Path(__file__).resolve().parents[1]


def _make_wav(path: Path, *, sample_rate: int, duration_sec: float = 0.2) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    nframes = int(sample_rate * duration_sec)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(struct.pack(f"<{nframes}h", *([1000] * nframes)))


def _write_fake_piper_worker(script_path: Path) -> None:
    script_path.write_text(
        """import json, struct, sys, wave
from pathlib import Path

while True:
    raw = sys.stdin.readline()
    if not raw:
        break
    line = raw.strip()
    if not line:
        continue
    req = json.loads(line)
    op = req.get("op", "synth")
    req_id = req.get("id", "")
    if op == "info":
        out = {"id": req_id, "ok": True, "piper_version": "fake-1.9.2", "python_version": "3.12.0"}
    elif op == "preload":
        out = {"id": req_id, "ok": True, "sample_rate": 22050}
    elif op == "synth":
        out_path = Path(req["output_path"])
        out_path.parent.mkdir(parents=True, exist_ok=True)
        rate = 16000 if "low" in str(req.get("voice", "")) else 22050
        nframes = int(rate * 0.15)
        with wave.open(str(out_path), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(rate)
            wf.writeframes(struct.pack(f"<{nframes}h", *([200] * nframes)))
        out = {"id": req_id, "path": str(out_path), "duration_ms": 150}
    else:
        out = {"id": req_id, "error": f"bad op {op}"}
    sys.stdout.write(json.dumps(out) + "\\n")
    sys.stdout.flush()
""",
        encoding="utf-8",
    )


def _sample_hoeren_dict(set_id: str = "set1") -> dict:
    t1_items = [
        {
            "id": f"hoeren_{set_id}_t1_{i}",
            "set_id": set_id,
            "teil": 1,
            "plays": 2,
            "script": [{"speaker": "Ansage", "gender": "female", "text": f"Ansage {i}."}],
            "prompt": f"Frage {i}",
            "options": {"a": "A", "b": "B", "c": "C"},
            "answer_key": "a",
            "rationale": "Grund A.",
            "status": "approved",
        }
        for i in range(1, 6)
    ]
    t2_options = {
        letter: {"icon": "🎵", "label": f"Option {letter}"}
        for letter in ("a", "b", "c", "d", "e", "f", "g", "h", "i")
    }
    t2_items = [
        {
            "id": f"hoeren_{set_id}_t2_{i}",
            "set_id": set_id,
            "teil": 2,
            "prompt": f"Person {i}",
            "answer_key": letter,
            "rationale": f"Passt zu {letter}.",
            "status": "approved",
        }
        for i, letter in enumerate(("a", "b", "c", "d", "e"), start=1)
    ]
    t3_items = [
        {
            "id": f"hoeren_{set_id}_t3_{i}",
            "set_id": set_id,
            "teil": 3,
            "plays": 1,
            "script": [
                {"speaker": "Lena", "gender": "female", "text": "Hallo Tom!"},
                {"speaker": "Tom", "gender": "male", "text": "Hallo Lena!"},
            ],
            "prompt": f"Gespräch {i}",
            "options": {
                "a": {"icon": "☕", "label": "Kaffee"},
                "b": {"icon": "🚆", "label": "Zug"},
                "c": {"icon": "🛒", "label": "Markt"},
            },
            "answer_key": "b",
            "rationale": "Tom fährt Zug.",
            "status": "approved",
        }
        for i in range(1, 6)
    ]
    t4_items = [
        {
            "id": f"hoeren_{set_id}_t4_{i}",
            "set_id": set_id,
            "teil": 4,
            "statement": f"Aussage {i}",
            "answer_key": "richtig" if i % 2 == 1 else "falsch",
            "rationale": "Steht im Interview.",
            "status": "approved",
        }
        for i in range(1, 6)
    ]
    return {
        "module": "hoeren",
        "set_id": set_id,
        "teile": [
            {"teil": 1, "items": t1_items},
            {
                "teil": 2,
                "plays": 1,
                "title": "Freizeitplan",
                "script": [
                    {"speaker": "Anna", "gender": "female", "text": "Hallo Lukas."},
                    {"speaker": "Lukas", "gender": "male", "text": "Hallo Anna."},
                ],
                "options": t2_options,
                "items": t2_items,
            },
            {"teil": 3, "items": t3_items},
            {
                "teil": 4,
                "plays": 2,
                "title": "Radiointerview",
                "script": [
                    {"speaker": "Moderator", "gender": "male", "text": "Willkommen!"},
                    {"speaker": "Gast", "gender": "female", "text": "Danke!"},
                ],
                "items": t4_items,
            },
        ],
    }


def test_alembic_0004_adds_play_counts_without_audio_columns(tmp_path: Path) -> None:
    """Migration 0004 adds play_counts_json on attempts and zero audio columns."""
    db_file = tmp_path / "m12_schema.db"
    alembic_cfg = Config(str(_BACKEND_ROOT / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(_BACKEND_ROOT / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_file.as_posix()}")

    command.upgrade(alembic_cfg, "head")
    engine = create_engine(f"sqlite:///{db_file.as_posix()}")
    inspector = inspect(engine)
    cols = {c["name"] for c in inspector.get_columns("attempts")}
    assert "play_counts_json" in cols
    assert all("audio" not in name and "wav" not in name for name in cols)
    engine.dispose()


def test_assign_hoeren_voices_distinct_and_respects_gender(tmp_path: Path) -> None:
    """Multi-speaker dialogues get distinct gender-matched voices; neighbor items vary."""
    hoeren_path = tmp_path / "hoeren_set1.json"
    hoeren_path.write_text(json.dumps(_sample_hoeren_dict()), encoding="utf-8")
    hoeren_set = validate_content_file(hoeren_path, "hoeren")

    cfg = Settings(app_env="test")
    pool = [
        VoiceSpec(
            id="de_DE-kerstin-medium",
            display_name="Kerstin",
            gender="female",
            enabled=True,
            model_path=tmp_path / "k.onnx",
            config_path=tmp_path / "k.onnx.json",
            base_length_scale=1.0,
            config_length_scale=None,
        ),
        VoiceSpec(
            id="de_DE-ramona-low",
            display_name="Ramona",
            gender="female",
            enabled=True,
            model_path=tmp_path / "r.onnx",
            config_path=tmp_path / "r.onnx.json",
            base_length_scale=1.0,
            config_length_scale=None,
        ),
        VoiceSpec(
            id="de_DE-thorsten-medium",
            display_name="Thorsten",
            gender="male",
            enabled=True,
            model_path=tmp_path / "t.onnx",
            config_path=tmp_path / "t.onnx.json",
            base_length_scale=1.0,
            config_length_scale=None,
        ),
    ]

    assigned = assign_hoeren_voices(hoeren_set, pool, cfg, seed=42)
    clips = assigned["clips"]

    # Two speakers per dialogue always get different voices matched to male/female.
    t2_speakers = clips["hoeren_set1_t2"]["speakers"]
    assert t2_speakers["Anna"] != t2_speakers["Lukas"]
    assert t2_speakers["Lukas"] == "de_DE-thorsten-medium"
    assert t2_speakers["Anna"] in {"de_DE-kerstin-medium", "de_DE-ramona-low"}

    t4_speakers = clips["hoeren_set1_t4"]["speakers"]
    assert t4_speakers["Moderator"] == "de_DE-thorsten-medium"
    assert t4_speakers["Gast"] in {"de_DE-kerstin-medium", "de_DE-ramona-low"}

    # Neighboring Teil 1 announcements alternate between the two female voices.
    t1_voices = [clips[f"hoeren_set1_t1_{i}"]["speakers"]["Ansage"] for i in range(1, 6)]
    for prev, curr in zip(t1_voices, t1_voices[1:]):
        assert prev != curr

    # Single-voice pool degrades gracefully without crashing.
    degraded = assign_hoeren_voices(hoeren_set, [pool[2]], cfg, seed=1)
    assert degraded["clips"]["hoeren_set1_t2"]["speakers"]["Anna"] == "de_DE-thorsten-medium"


def test_stitch_pcm_turns_resamples_mixed_rates_and_adds_silence(tmp_path: Path) -> None:
    """Mixed 16kHz + 22.05kHz turns stitch cleanly into 22.05kHz WAV with inter-turn pause."""
    w1 = tmp_path / "turn1_16k.wav"
    w2 = tmp_path / "turn2_22k.wav"
    out = tmp_path / "stitched.wav"
    _make_wav(w1, sample_rate=16000, duration_sec=0.2)
    _make_wav(w2, sample_rate=22050, duration_sec=0.2)

    dur_ms = stitch_pcm_turns([w1, w2], pause_ms=500, out_path=out, target_rate=22050)
    assert 850 <= dur_ms <= 950
    with wave.open(str(out), "rb") as wf:
        assert wf.getnchannels() == 1
        assert wf.getsampwidth() == 2
        assert wf.getframerate() == 22050
        assert wf.getnframes() > int(22050 * 0.85)


def test_score_hoeren_edge_cases(tmp_path: Path) -> None:
    """score_hoeren handles full score, Teil 2 duplicate options, Teil 4 case, and unanswered."""
    hoeren_path = tmp_path / "hoeren_set1.json"
    hoeren_path.write_text(json.dumps(_sample_hoeren_dict()), encoding="utf-8")
    hoeren_set = validate_content_file(hoeren_path, "hoeren")

    perfect: dict[str, str] = {}
    for i in range(1, 6):
        perfect[f"hoeren_set1_t1_{i}"] = "a"
        perfect[f"hoeren_set1_t2_{i}"] = ("a", "b", "c", "d", "e")[i - 1]
        perfect[f"hoeren_set1_t3_{i}"] = "b"
        perfect[f"hoeren_set1_t4_{i}"] = "Richtig" if i % 2 == 1 else "FALSCH"

    full_res = score_hoeren(hoeren_set, perfect, scale_factor=1.25)
    assert full_res["raw_score"] == 20.0
    assert full_res["scaled_score"] == 25.0

    # Duplicate Teil 2 selection ('a' used twice) zeroes both items with double_used_option.
    dup = dict(perfect)
    dup["hoeren_set1_t2_2"] = "a"
    dup.pop("hoeren_set1_t1_1")
    edge_res = score_hoeren(hoeren_set, dup, scale_factor=1.25)
    flags = {it["item_id"]: it for it in edge_res["items"]}
    assert flags["hoeren_set1_t2_1"]["flag"] == "double_used_option"
    assert flags["hoeren_set1_t2_1"]["correct"] is False
    assert flags["hoeren_set1_t2_2"]["flag"] == "double_used_option"
    assert flags["hoeren_set1_t1_1"]["flag"] == "unanswered"
    assert edge_res["raw_score"] == 17.0
    assert edge_res["scaled_score"] == 21.25


def test_hoeren_play_counts_enforced_across_exam_and_unlimited_in_practice(
    tmp_path: Path,
) -> None:
    """Server refuses 2nd play on Teil 2/3 & 3rd on Teil 1/4 in exam mode; practice is unlimited."""
    content_dir = tmp_path / "content"
    hoeren_dir = content_dir / "hoeren"
    hoeren_dir.mkdir(parents=True)
    (hoeren_dir / "set1.json").write_text(
        json.dumps(_sample_hoeren_dict()), encoding="utf-8"
    )

    voices_dir = tmp_path / "voices"
    voices_dir.mkdir()
    for vid in ("de_DE-ramona-low", "de_DE-thorsten-medium"):
        (voices_dir / f"{vid}.onnx").write_bytes(b"fake")
        (voices_dir / f"{vid}.onnx.json").write_text(
            json.dumps({"inference": {"length_scale": 1.0}}),
            encoding="utf-8",
        )
    voices_cfg = content_dir / "voices.json"
    voices_cfg.write_text(
        json.dumps(
            {
                "voices": [
                    {"id": "de_DE-ramona-low", "display_name": "Ramona", "gender": "female", "enabled": True},
                    {"id": "de_DE-thorsten-medium", "display_name": "Thorsten", "gender": "male", "enabled": True},
                ]
            }
        ),
        encoding="utf-8",
    )

    worker_script = tmp_path / "fake_piper_worker.py"
    _write_fake_piper_worker(worker_script)
    cache_dir = tmp_path / "audio_cache"

    cfg = Settings(
        app_env="test",
        secret_key="hoeren-secret",
        invite_codes=["code1"],
        database_url=f"sqlite:///{(tmp_path / 'hoeren.db').as_posix()}",
        content_dir=str(content_dir),
        voices_dir=str(voices_dir),
        voices_config=str(voices_cfg),
        audio_cache_dir=str(cache_dir),
        piper_python=sys.executable,
        tts_provider="piper",
        hoeren_pause_between_turns_ms=100,
    )
    piper = PiperTTSProvider(
        cfg,
        worker_script=worker_script,
        python_executable=sys.executable,
    )
    app = create_app(cfg, tts_provider=piper)
    with TestClient(app) as client:
        assert (
            client.post(
                "/api/login", json={"invite_code": "code1", "display_name": "Tom"}
            ).status_code
            == 200
        )

        start_exam = client.post(
            "/api/attempts", json={"module": "hoeren", "set_id": "set1", "mode": "exam"}
        )
        assert start_exam.status_code == 200
        exam_data = start_exam.json()
        attempt_id = exam_data["attempt_id"]
        payload_str = json.dumps(exam_data["payload"])
        assert "answer_key" not in payload_str
        assert "script" not in payload_str
        assert exam_data["hoeren_meta"]["max_plays_by_clip"]["hoeren_set1_t3_1"] == 1
        assert exam_data["hoeren_meta"]["max_plays_by_clip"]["hoeren_set1_t1_1"] == 2

        # Teil 3 (1-play item): 1st succeeds, 2nd is refused with 403.
        p3_1 = client.get(f"/api/attempts/{attempt_id}/audio/hoeren_set1_t3_1")
        assert p3_1.status_code == 200
        assert p3_1.content[:4] == b"RIFF"
        p3_2 = client.get(f"/api/attempts/{attempt_id}/audio/hoeren_set1_t3_1")
        assert p3_2.status_code == 403

        # Teil 2 (shared 1-play dialogue): requesting t2_1 uses the single play, t2_2 is refused.
        assert client.get(f"/api/attempts/{attempt_id}/audio/hoeren_set1_t2_1").status_code == 200
        assert client.get(f"/api/attempts/{attempt_id}/audio/hoeren_set1_t2_2").status_code == 403

        # Teil 4 (shared 2-play interview): 2 plays allowed across t4 items, 3rd refused.
        assert client.get(f"/api/attempts/{attempt_id}/audio/hoeren_set1_t4_1").status_code == 200
        assert client.get(f"/api/attempts/{attempt_id}/audio/hoeren_set1_t4_5").status_code == 200
        assert client.get(f"/api/attempts/{attempt_id}/audio/hoeren_set1_t4_2").status_code == 403

        # Play counts persist on reload (GET /api/attempts/{id}).
        reloaded = client.get(f"/api/attempts/{attempt_id}").json()
        assert reloaded["hoeren_meta"]["play_counts"]["hoeren_set1_t3_1"] == 1
        assert reloaded["hoeren_meta"]["play_counts"]["hoeren_set1_t2"] == 1
        assert reloaded["hoeren_meta"]["play_counts"]["hoeren_set1_t4"] == 2

        # Exam submit hides rationales and logs mistakes.
        sub = client.post(
            f"/api/attempts/{attempt_id}/submit",
            json={"answers": {"hoeren_set1_t1_1": "a"}},
        ).json()
        assert sub["feedback_hidden"] is True
        assert sub["raw_score"] == 1.0
        with app.state.db_session_factory() as db:
            assert db.query(MistakeRow).filter_by(module="hoeren").count() == 19

        # Practice mode permits >2 replays without limit and exposes rationales on submit.
        start_prac = client.post(
            "/api/attempts", json={"module": "hoeren", "set_id": "set1", "mode": "practice"}
        ).json()
        pid = start_prac["attempt_id"]
        for _ in range(3):
            assert client.get(f"/api/attempts/{pid}/audio/hoeren_set1_t3_1").status_code == 200
        prac_sub = client.post(f"/api/attempts/{pid}/submit", json={"answers": {}}).json()
        assert prac_sub["feedback_hidden"] is False
        assert len(prac_sub["items"]) == 20
