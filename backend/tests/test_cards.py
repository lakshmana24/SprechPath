"""Tests for the original A2 card bank JSON and Pydantic schema."""

import random

import pytest
from pydantic import ValidationError

from app.config import Settings
from app.exam import (
    CardBank,
    ScheduleSlot,
    Teil3Scenario,
    load_card_bank,
    pick_session_cards,
)


def test_a2_cards_json_loads_and_meets_minimum_counts() -> None:
    """Configured content/a2_cards.json validates and meets minimum bank sizes."""
    settings = Settings(app_env="test")
    bank = load_card_bank(settings.card_bank_path)

    assert len(bank.teil1_sets) >= 12
    assert len(bank.teil2_topics) >= 10
    assert len(bank.teil3_scenarios) >= 6

    for scenario in bank.teil3_scenarios:
        user_free = {s.time for s in scenario.user_schedule if s.free}
        partner_free = {s.time for s in scenario.partner_schedule if s.free}
        assert user_free & partner_free


def test_pick_session_cards_selects_complete_session() -> None:
    """pick_session_cards selects one valid set/topic/scenario deterministically with seeded RNG."""
    bank = load_card_bank(Settings(app_env="test").card_bank_path)
    s1 = pick_session_cards(bank, rng=random.Random(42))
    s2 = pick_session_cards(bank, rng=random.Random(42))

    assert s1 == s2
    assert len(s1.teil1.user_cards) == 4
    assert len(s1.teil1.partner_cards) == 4
    assert 3 <= len(s1.teil2.keywords) <= 4


def test_teil3_rejects_schedules_with_no_overlap() -> None:
    """Teil 3 schema fails when user and partner share no free slot."""
    with pytest.raises(ValidationError, match="no mutually free time slot"):
        Teil3Scenario(
            id="bad_overlap",
            title="Keine gemeinsame Zeit",
            situation="Test",
            user_schedule=[
                ScheduleSlot(time="Montag 10:00", activity="Frei", free=True),
                ScheduleSlot(time="Dienstag 10:00", activity="Kurs", free=False),
                ScheduleSlot(time="Mittwoch 10:00", activity="Arbeit", free=False),
            ],
            partner_schedule=[
                ScheduleSlot(time="Montag 10:00", activity="Sport", free=False),
                ScheduleSlot(time="Dienstag 10:00", activity="Frei", free=True),
                ScheduleSlot(time="Mittwoch 10:00", activity="Frei", free=True),
            ],
        )


def test_card_bank_rejects_insufficient_sets() -> None:
    """CardBank fails if fewer than 12 Teil 1 sets are provided."""
    with pytest.raises(ValidationError):
        CardBank(teil1_sets=[], teil2_topics=[], teil3_scenarios=[])
