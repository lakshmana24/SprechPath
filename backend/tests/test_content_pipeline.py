"""Tests for Phase 2 content schemas, A2 checks, generator/solver pipeline, review CLI, and approval gate."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import Settings
from app.content_bank import (
    HoerenIconOption,
    HoerenSet,
    HoerenTeil2,
    HoerenTeil2Item,
    LesenAd,
    LesenChoiceItem,
    LesenMatchItem,
    LesenSet,
    LesenTeil4,
    LesenTeilPassage,
    SchreibenTask,
    ScriptTurn,
    check_a2_texts,
    load_module_set,
    save_content_file,
    to_public_payload,
)
from app.main import create_app
from app.providers.base import ChatMessage, LLMResponse
from app.tools.content import (
    _find_and_update_items,
    collect_status_rows,
    export_review_markdown,
    generate_module_set,
)


class _MockContentAndSolverLLM:
    """Fake LLM returning generated Teil JSON first, then blind solver answers."""

    def __init__(self, gen_json: str, solver_json: str) -> None:
        self._responses = [gen_json, solver_json]
        self.calls: list[list[ChatMessage]] = []

    async def generate(
        self,
        messages: list[ChatMessage],
        *,
        max_tokens: int | None = None,
        temperature: float | None = None,
        json_mode: bool = False,
        raise_on_failure: bool = False,
    ) -> LLMResponse:
        self.calls.append(list(messages))
        text = self._responses.pop(0)
        return LLMResponse(
            text=text, model="mock-model", total_tokens=120, is_fallback=False
        )


def _sample_lesen_t1_dict(set_id: str = "set1") -> dict[str, object]:
    return {
        "teil": 1,
        "title": "Neuer Park im Zentrum",
        "text_type": "newspaper",
        "body": "Am Samstag eröffnet ein neuer Park in der Stadtmitte. Viele Familien kommen am Vormittag. Kinder können dort Ball spielen. Es gibt auch ein kleines Café.",
        "items": [
            {
                "id": f"lesen_{set_id}_t1_{i}",
                "set_id": set_id,
                "teil": 1,
                "prompt": f"Frage {i}: Wann öffnet der Park?",
                "options": {
                    "a": "Am Samstag",
                    "b": "Am Montag",
                    "c": "Im Winter",
                },
                "answer_key": "a",
                "rationale": "Im Text steht: Am Samstag eröffnet ein neuer Park.",
            }
            for i in range(1, 6)
        ],
    }


def test_schemas_enforce_teil4_hoeren2_and_schreiben_rules() -> None:
    """Schemas reject duplicate Teil 4 ads, duplicate Hören Teil 2 keys, and invalid Schreiben ranges."""
    with pytest.raises(ValidationError, match="cannot reuse the same ad"):
        LesenTeil4(
            title="Anzeigen",
            ads=[
                LesenAd(label=lbl, title=f"Ad {lbl}", body="Kurztext.")
                for lbl in ("a", "b", "c", "d", "e", "f")
            ],
            items=[
                LesenMatchItem(
                    id="l4_1",
                    set_id="s1",
                    person_name="Mia",
                    situation="Sucht Kurs.",
                    answer_key="a",
                    rationale="Passt.",
                ),
                LesenMatchItem(
                    id="l4_2",
                    set_id="s1",
                    person_name="Tom",
                    situation="Sucht Sport.",
                    answer_key="a",
                    rationale="Doppelt.",
                ),
            ],
        )

    with pytest.raises(ValidationError, match="unique"):
        HoerenTeil2(
            title="Gespräch",
            script=[
                ScriptTurn(speaker="Eva", gender="female", text="Hallo!"),
                ScriptTurn(speaker="Jan", gender="male", text="Guten Tag!"),
            ],
            options={
                lbl: HoerenIconOption(icon="☕", label=f"Opt {lbl}")
                for lbl in ("a", "b", "c", "d", "e", "f", "g", "h", "i")
            },
            items=[
                HoerenTeil2Item(
                    id="h2_1", set_id="s1", prompt="Montag", answer_key="b", rationale="r"
                ),
                HoerenTeil2Item(
                    id="h2_2", set_id="s1", prompt="Dienstag", answer_key="b", rationale="r"
                ),
            ],
        )

    with pytest.raises(ValidationError, match="20-30"):
        SchreibenTask(
            id="sch_1",
            set_id="s1",
            teil=1,
            task_type="sms",
            register="du",
            word_min=10,
            word_max=50,
            situation="Schreib eine SMS.",
            content_points=["Warum?", "Wann?", "Wo?"],
            sample_solution="Hallo Max, ich komme um acht Uhr zum Bahnhof. Bis dann!",
            rationale="Standard SMS.",
        )


def test_a2_limit_checks_flag_long_sentences_and_banned_grammar() -> None:
    """A2 validator allows möchte/würde gern but flags Konjunktiv II, passive, and long sentences."""
    cfg = Settings(
        app_env="test",
        a2_max_avg_sentence_words=10.0,
        a2_max_sentence_words=15,
    )

    ok_flags = check_a2_texts(
        ["Ich möchte heute ins Kino gehen. Ich würde gern einen Film sehen."],
        cfg,
    )
    assert ok_flags == []

    bad_flags = check_a2_texts(
        [
            "Wenn ich viel Geld hätte, würde ich sofort eine lange Reise nach Japan machen und viele Museen dort besuchen."
        ],
        cfg,
    )
    assert any("Average sentence length" in f for f in bad_flags)
    assert any("hard max" in f for f in bad_flags)
    assert any("Banned A2 structure" in f for f in bad_flags)


async def test_generate_and_blind_solver_mismatch_detection(tmp_path: Path) -> None:
    """Blind solver receives no keys; matching items pass as machine_checked and mismatches become needs_fix."""
    cfg = Settings(
        app_env="test",
        content_dir=str(tmp_path / "content"),
        exports_dir=str(tmp_path / "exports"),
        groq_api_key="gsk_fake",
    )
    gen_json = json.dumps(_sample_lesen_t1_dict("set1"))
    # Item 3 deliberately mismatches ("b" instead of "a")
    solver_json = json.dumps(
        {
            "answers": {
                "lesen_set1_t1_1": "a",
                "lesen_set1_t1_2": "a",
                "lesen_set1_t1_3": "b",
                "lesen_set1_t1_4": "a",
                "lesen_set1_t1_5": "a",
            }
        }
    )
    llm = _MockContentAndSolverLLM(gen_json, solver_json)

    saved_path = await generate_module_set(
        module="lesen", set_id="set1", llm=llm, settings=cfg, teil=1
    )
    assert saved_path.exists()

    # Blind solver prompt must never contain answer_key or rationale
    solver_prompt = llm.calls[1][-1].content
    assert "answer_key" not in solver_prompt
    assert "rationale" not in solver_prompt

    loaded = load_module_set(
        "lesen", "set1", Settings(app_env="test", content_dir=cfg.content_dir, allow_unapproved_content=True)
    )
    assert isinstance(loaded, LesenSet)
    items = loaded.teile[0].items
    assert [it.status for it in items] == [
        "machine_checked",
        "machine_checked",
        "needs_fix",
        "machine_checked",
        "machine_checked",
    ]
    assert "Solver mismatch" in items[2].flags[0]

    # Export review Markdown, reject item 3, approve items 1 & 2, and check status
    md_path = export_review_markdown("lesen", "set1", cfg)
    md_text = md_path.read_text(encoding="utf-8")
    assert "Neuer Park im Zentrum" in md_text
    assert "Solver mismatch" in md_text

    _find_and_update_items(cfg, ["lesen_set1_t1_1", "lesen_set1_t1_2"], new_status="approved")
    _find_and_update_items(cfg, ["lesen_set1_t1_3"], new_status="rejected", reason="Ambiguous")

    rows = collect_status_rows(cfg)
    assert rows == [
        {
            "module": "lesen",
            "set_id": "set1",
            "total": 5,
            "draft": 0,
            "machine_checked": 2,
            "needs_fix": 0,
            "approved": 2,
            "rejected": 1,
        }
    ]


def test_approval_gate_api_modules_and_no_key_leak(tmp_path: Path) -> None:
    """Only approved items are served unless ALLOW_UNAPPROVED_CONTENT=true, and /api/modules leaks no keys."""
    content_root = tmp_path / "content"
    db_url = f"sqlite:///{(tmp_path / 'mod.db').as_posix()}"

    draft_set = LesenSet(
        set_id="set1",
        teile=[
            LesenTeilPassage(
                teil=1,
                title="Kurze Nachricht",
                text_type="newspaper",
                body="Heute scheint die Sonne. Wir gehen spazieren.",
                items=[
                    LesenChoiceItem(
                        id="lesen_set1_t1_1",
                        set_id="set1",
                        teil=1,
                        prompt="Wie ist das Wetter?",
                        options={"a": "Sonnig", "b": "Kalt", "c": "Nass"},
                        answer_key="a",
                        rationale="Im Text steht: Heute scheint die Sonne.",
                        status="draft",
                    )
                ],
            )
        ],
    )
    save_content_file(content_root / "lesen" / "set1.json", draft_set)

    strict_cfg = Settings(
        app_env="test",
        secret_key="test-secret",
        invite_codes=["code1"],
        database_url=db_url,
        content_dir=str(content_root),
        allow_unapproved_content=False,
    )

    with pytest.raises(PermissionError, match="approve content"):
        load_module_set("lesen", "set1", strict_cfg)

    app = create_app(strict_cfg)
    client = TestClient(app)
    assert client.get("/api/modules").status_code == 401
    client.post("/api/login", json={"invite_code": "code1", "display_name": "Anna"})

    # Before approval, set1 is hidden
    res_before = client.get("/api/modules")
    assert res_before.status_code == 200
    assert res_before.json()["modules"]["lesen"] == []

    # Approve item -> appears in /api/modules without keys
    _find_and_update_items(strict_cfg, ["lesen_set1_t1_1"], new_status="approved")
    res_after = client.get("/api/modules")
    assert res_after.status_code == 200
    lesen_sets = res_after.json()["modules"]["lesen"]
    assert len(lesen_sets) == 1
    assert lesen_sets[0]["set_id"] == "set1"
    assert lesen_sets[0]["approved_items"] == 1
    assert lesen_sets[0]["available_teile"] == [1]

    served = load_module_set("lesen", "set1", strict_cfg)
    public_json = json.dumps(to_public_payload(served))
    assert "answer_key" not in public_json
    assert "rationale" not in public_json
    assert "solver_answer" not in public_json


def test_hoeren_public_payload_strips_scripts_and_keys() -> None:
    """Hören public payload strips audio scripts, answer keys, and rationales."""
    hoeren_set = HoerenSet(
        set_id="set1",
        teile=[
            HoerenTeil2(
                title="Wochenende",
                script=[
                    ScriptTurn(speaker="Lisa", gender="female", text="Geheimtext"),
                    ScriptTurn(speaker="Tim", gender="male", text="Antwort"),
                ],
                options={
                    lbl: HoerenIconOption(icon="🎵", label=f"Aktivitaet {lbl}")
                    for lbl in ("a", "b", "c", "d", "e", "f", "g", "h", "i")
                },
                items=[
                    HoerenTeil2Item(
                        id="hoeren_set1_t2_1",
                        set_id="set1",
                        prompt="Montag",
                        answer_key="a",
                        rationale="Lisa sagt...",
                        status="approved",
                    )
                ],
            )
        ],
    )
    payload_text = json.dumps(to_public_payload(hoeren_set))
    assert "Geheimtext" not in payload_text
    assert "answer_key" not in payload_text
    assert "rationale" not in payload_text
