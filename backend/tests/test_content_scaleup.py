"""Tests for M22 content scale-up: topic registry, duplicates, balance, quota, batching, and selection."""

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import random

from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import create_engine, inspect

from app.attempts import choose_next_set_id
from app.config import Settings
from app.content_bank import (
    HoerenIconOption,
    HoerenSet,
    HoerenTeil1,
    HoerenTeil1Item,
    HoerenTeil4,
    HoerenTeil4Item,
    LesenAd,
    LesenChoiceItem,
    LesenMatchItem,
    LesenSet,
    LesenTeil4,
    LesenTeilPassage,
    SchreibenSet,
    SchreibenTask,
    ScriptTurn,
    save_content_file,
)
from app.content_quality import (
    DailyQuotaExceededError,
    DailyQuotaTracker,
    TopicRegistry,
    TopicRegistryEntry,
    check_set_balance,
    load_topic_registry,
)
from app.exam import CardBank, ScheduleSlot, Teil1Set, Teil2Topic, Teil3Scenario, pick_session_cards
from app.providers.base import ChatMessage, LLMResponse
from app.tools.content import (
    APPROVE_REMINDER,
    approve_set,
    collect_review_queue,
    export_review_markdown,
    generate_batch,
    seed_topic_registry,
)

_BACKEND_ROOT = Path(__file__).resolve().parents[1]


class _BatchFakeLLM:
    """Fake LLM returning valid Schreiben Teil 1/2 payloads for batch & quota tests."""

    def __init__(self) -> None:
        self.calls = 0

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
        self.calls += 1
        user_msg = messages[-1].content
        if "Check if the sample_solution" in messages[0].content:
            data = json.loads(user_msg)
            return LLMResponse(
                text=json.dumps({"answers": {data["id"]: "ok"}}),
                model="fake-solver",
                total_tokens=20,
            )
        # Extract set_id from prompt text.
        import re

        m = re.search(r"for set '([^']+)'", user_msg)
        sid = m.group(1) if m else f"set_{self.calls}"
        if "Teil 1" in user_msg:
            payload = {
                "id": f"schreiben_{sid}_t1",
                "set_id": sid,
                "teil": 1,
                "task_type": "sms",
                "register": "du",
                "word_min": 20,
                "word_max": 30,
                "situation": f"Unique SMS topic {sid} about visiting a museum gallery on Sunday.",
                "content_points": ["Why late", "New time", "Ask question"],
                "sample_solution": (
                    "Hallo Mia, der Bus hat heute leider Verspätung. "
                    "Ich komme erst um vierzehn Uhr zum Museum. "
                    "Wartest du bitte kurz vor dem Eingang? Bis gleich!"
                ),
                "rationale": "All 3 points covered in du register.",
            }
        else:
            payload = {
                "id": f"schreiben_{sid}_t2",
                "set_id": sid,
                "teil": 2,
                "task_type": "email",
                "register": "Sie",
                "word_min": 30,
                "word_max": 40,
                "situation": f"Unique formal email {sid} asking a library about weekend borrowing.",
                "content_points": ["Ask hours", "Book fee", "Thank them"],
                "sample_solution": (
                    "Sehr geehrte Damen und Herren, ich habe eine Frage zur Bibliothek. "
                    "Wann öffnen Sie am Samstag? Wie viel kostet der Ausweis für Erwachsene? "
                    "Vielen Dank für Ihre schnelle Antwort. Mit freundlichen Grüßen, Alex"
                ),
                "rationale": "Formal Sie register and 3 points covered.",
            }
        return LLMResponse(
            text=json.dumps(payload), model="fake-gen", total_tokens=100
        )


def test_topic_registry_detects_duplicates_and_overused_names() -> None:
    """TopicRegistry flags exact titles, near-duplicate situations, and overused names."""
    reg = TopicRegistry(profile_id="de-goethe-a2")
    reg.upsert(
        TopicRegistryEntry(
            kind="lesen",
            ref_id="lesen/set1/t1",
            title="Neuer Park im Zentrum",
            situation="Am Samstag eröffnet ein großer neuer Park in der Stadtmitte für Familien.",
            names=["Lukas", "Lukas"],
        )
    )
    for idx in range(2, 5):
        reg.upsert(
            TopicRegistryEntry(
                kind="lesen",
                ref_id=f"lesen/set{idx}/t1",
                title=f"Anderes Thema {idx}",
                situation=f"Ganz andere Situation Nummer {idx} über Zugfahren.",
                names=["Lukas"],
            )
        )

    dup_title = TopicRegistryEntry(
        kind="lesen",
        ref_id="lesen/set5/t1",
        title="Neuer Park im Zentrum",
        situation="Komplett neuer Inhalt über Fahrradkurse.",
        names=["Zoe"],
    )
    flags_title = reg.check_duplicate(dup_title)
    assert any("Duplicate topic title" in f for f in flags_title)

    near_sit = TopicRegistryEntry(
        kind="lesen",
        ref_id="lesen/set6/t1",
        title="Stadtfest am Wochenende",
        situation="Am Samstag eröffnet ein neuer Park in der Stadtmitte für alle Familien.",
        names=["Lukas"],
    )
    flags_sit = reg.check_duplicate(near_sit)
    assert any("Near-duplicate situation" in f for f in flags_sit)
    assert any("Overused character/topic name" in f and "Lukas" in f for f in flags_sit)

    # Distinct topic with fresh name passes cleanly.
    clean = TopicRegistryEntry(
        kind="lesen",
        ref_id="lesen/set7/t1",
        title="Schwimmbad öffnet früher",
        situation="Im Sommer können Besucher schon ab sieben Uhr morgens schwimmen.",
        names=["Nora"],
    )
    assert reg.check_duplicate(clean) == []


def test_balance_checker_flags_skewed_keys_and_missing_x() -> None:
    """check_set_balance detects skewed a/b/c, missing Lesen T4 X, and imbalanced Hören T4."""
    skewed_lesen = LesenSet(
        set_id="skew",
        teile=[
            LesenTeilPassage(
                teil=t,
                title=f"Unique Title {t} Topic {'Alpha Beta Gamma'[t*2:t*2+5]}",
                text_type="newspaper",
                body="Kurzer Text.",
                items=[
                    LesenChoiceItem(
                        id=f"l_{t}_{i}",
                        set_id="skew",
                        teil=t,
                        prompt=f"Q{i}",
                        options={"a": "1", "b": "2", "c": "3"},
                        answer_key="a",
                        rationale="r",
                    )
                    for i in range(1, 6)
                ],
            )
            for t in (1, 2, 3)
        ]
        + [
            LesenTeil4(
                title="Kleinanzeigen Markt",
                ads=[
                    LesenAd(label=lbl, title=f"Ad {lbl}", body="Kurz")
                    for lbl in ("a", "b", "c", "d", "e", "f")
                ],
                items=[
                    LesenMatchItem(
                        id=f"l4_{i}",
                        set_id="skew",
                        person_name=f"P{i}",
                        situation="Suche etwas.",
                        answer_key=lbl,
                        rationale="r",
                    )
                    for i, lbl in enumerate(("a", "b", "c", "d", "e"), start=1)
                ],
            )
        ],
    )
    bal = check_set_balance(skewed_lesen)
    assert bal["ok"] is False
    assert any("overrepresented" in f for f in bal["flags"])
    assert any("no 'X'" in f for f in bal["flags"])

    # Skewed Hören Teil 4 (all richtig) is flagged.
    skewed_hoeren = HoerenSet(
        set_id="hskew",
        teile=[
            HoerenTeil1(
                teil=1,
                items=[
                    HoerenTeil1Item(
                        id=f"h1_{i}",
                        set_id="hskew",
                        script=[ScriptTurn(speaker="A", gender="female", text="Hi.")],
                        prompt="Q",
                        options={"a": "1", "b": "2", "c": "3"},
                        answer_key=("a", "b", "c")[i % 3],
                        rationale="r",
                    )
                    for i in range(1, 4)
                ],
            ),
            HoerenTeil4(
                teil=4,
                title="Interview",
                script=[
                    ScriptTurn(speaker="A", gender="female", text="Hallo."),
                    ScriptTurn(speaker="B", gender="male", text="Guten Tag."),
                ],
                items=[
                    HoerenTeil4Item(
                        id=f"h4_{i}",
                        set_id="hskew",
                        statement=f"S{i}",
                        answer_key="richtig",
                        rationale="r",
                    )
                    for i in range(1, 6)
                ],
            ),
        ],
    )
    hbal = check_set_balance(skewed_hoeren)
    assert hbal["ok"] is False
    assert any("lacks balance" in f for f in hbal["flags"])


async def test_daily_quota_and_resumable_batch_generation(tmp_path: Path) -> None:
    """generate_batch enforces <=3 cap, respects daily quota budget, and stays unapproved."""
    content_dir = tmp_path / "content"
    exports_dir = tmp_path / "exports"
    quota_path = exports_dir / ".content_quota.json"

    cfg = Settings(
        app_env="test",
        content_dir=str(content_dir),
        exports_dir=str(exports_dir),
        content_target_sets_schreiben=5,
        content_daily_request_budget=5,  # Each Schreiben set needs 4 calls (2 gen + 2 solver)
    )
    llm = _BatchFakeLLM()

    res = await generate_batch(
        module_arg="schreiben",
        max_sets=10,  # Should be clamped to <= 3
        llm=llm,
        settings=cfg,
        profile=None,
        quota_path=quota_path,
    )
    assert res["produced"] == ["schreiben/set1"]
    assert res["stopped_reason"] is not None
    assert "budget reached" in res["stopped_reason"]

    # Confirm generated set stayed unapproved and appears in review queue + export.
    queue = collect_review_queue(cfg)
    assert len(queue) == 1
    assert queue[0]["kind"] == "schreiben"
    assert queue[0]["set_id"] == "set1"

    review_md = export_review_markdown("schreiben", "set1", cfg)
    md_text = review_md.read_text(encoding="utf-8")
    assert APPROVE_REMINDER in md_text
    assert "Quality Summary" in md_text

    # DailyQuotaTracker persists usage across instances.
    tracker2 = DailyQuotaTracker(quota_path, budget=5)
    assert tracker2.used_today == 5
    with pytest.raises(DailyQuotaExceededError):
        tracker2.consume(1)

    # Human approve-set marks all items approved (tested in tmp_path only).
    approved_ids = approve_set(cfg, "schreiben", "set1")
    assert len(approved_ids) == 2
    assert collect_review_queue(cfg) == []


def test_selection_prefers_unseen_then_lru_for_sets_and_cards() -> None:
    """Selection logic prefers unseen items first, then least recently used."""
    t0 = datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc)
    t1 = t0 + timedelta(days=1)
    t2 = t0 + timedelta(days=2)

    sets = [
        {"set_id": "set1", "complete": True},
        {"set_id": "set2", "complete": True},
        {"set_id": "set3", "complete": True},
    ]
    # Unseen set3 must always be picked before seen set1/set2.
    assert choose_next_set_id(sets, {"set1": t2, "set2": t1}, rng=random.Random(0)) == "set3"
    # Once all are seen, oldest (set2 at t0) must be picked.
    assert (
        choose_next_set_id(
            sets, {"set1": t2, "set2": t0, "set3": t1}, rng=random.Random(0)
        )
        == "set2"
    )

    # Sprechen card selection respects approval gate and unseen/LRU order.
    t1_cards = [
        Teil1Set(
            id=f"t1_{i}",
            theme="Th",
            user_cards=["a", "b", "c", "d"],
            partner_cards=["e", "f", "g", "h"],
            status="machine_checked" if i == 11 else None,  # card 11 is unapproved
        )
        for i in range(12)
    ]
    t2_cards = [
        Teil2Topic(id=f"t2_{i}", prompt="P", keywords=["k1", "k2", "k3"])
        for i in range(10)
    ]
    t3_cards = [
        Teil3Scenario(
            id=f"t3_{i}",
            title="T",
            situation="S",
            user_schedule=[
                ScheduleSlot(time="10", activity="free", free=True),
                ScheduleSlot(time="11", activity="busy", free=False),
                ScheduleSlot(time="12", activity="busy", free=False),
            ],
            partner_schedule=[
                ScheduleSlot(time="10", activity="free", free=True),
                ScheduleSlot(time="11", activity="busy", free=False),
                ScheduleSlot(time="12", activity="busy", free=False),
            ],
        )
        for i in range(6)
    ]
    bank = CardBank(teil1_sets=t1_cards, teil2_topics=t2_cards, teil3_scenarios=t3_cards)

    # Mark all servable teil1 cards (0..10) as seen; t1_11 is unapproved so must NOT be picked!
    seen_t1 = {f"t1_{i}": (t0 if i == 3 else t2) for i in range(11)}
    picked = pick_session_cards(
        bank,
        rng=random.Random(0),
        last_used={"teil1": seen_t1, "teil2": {}, "teil3": {}},
        allow_unapproved=False,
    )
    assert picked.teil1.id == "t1_3"  # LRU among servable cards, skips unapproved t1_11

    # When allow_unapproved=True, unseen unapproved t1_11 IS picked.
    picked_dev = pick_session_cards(
        bank,
        rng=random.Random(0),
        last_used={"teil1": seen_t1, "teil2": {}, "teil3": {}},
        allow_unapproved=True,
    )
    assert picked_dev.teil1.id == "t1_11"


def test_alembic_0008_session_cards_and_seed_registry(tmp_path: Path) -> None:
    """Migration 0008 adds/drops card_assignment_json; seed_topic_registry indexes content."""
    db_path = tmp_path / "mig8.db"
    alembic_cfg = Config(str(_BACKEND_ROOT / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(_BACKEND_ROOT / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_path.as_posix()}")

    command.upgrade(alembic_cfg, "0007_profile_id")
    engine = create_engine(f"sqlite:///{db_path.as_posix()}")
    assert "card_assignment_json" not in {c["name"] for c in inspect(engine).get_columns("sessions")}

    command.upgrade(alembic_cfg, "head")
    assert "card_assignment_json" in {c["name"] for c in inspect(engine).get_columns("sessions")}

    command.downgrade(alembic_cfg, "0007_profile_id")
    assert "card_assignment_json" not in {c["name"] for c in inspect(engine).get_columns("sessions")}
    engine.dispose()

    # Seed registry in tmp_path from a saved Schreiben set.
    cdir = tmp_path / "reg_content"
    save_content_file(
        cdir / "schreiben" / "set1.json",
        SchreibenSet(
            set_id="set1",
            tasks=[
                SchreibenTask(
                    id="schreiben_set1_t1",
                    set_id="set1",
                    teil=1,
                    task_type="sms",
                    register="du",
                    word_min=20,
                    word_max=30,
                    situation="Einladung zum Kaffee am Nachmittag.",
                    content_points=["Zeit", "Ort", "Frage"],
                    sample_solution="Hallo Lea, wir treffen uns um drei Uhr im Café. Kommst du mit? Bis bald!",
                    rationale="OK",
                )
            ],
        ),
    )
    reg_path, count = seed_topic_registry(Settings(app_env="test", content_dir=str(cdir)))
    assert count == 1
    loaded = load_topic_registry(reg_path, profile_id="de-goethe-a2")
    assert loaded.entries[0].ref_id == "schreiben/set1/t1"
