"""Tests for the async ExamSession state machine, talk-share tracker, and language post-check."""

import random

from app.config import Settings
from app.exam import (
    ExamPart,
    ExamSession,
    load_card_bank,
    passes_language_check,
    pick_session_cards,
)
from app.prompts import LOW_TALK_SHARE_NUDGE
from app.providers.base import ChatMessage, LLMResponse


class _ScriptedFakeLLM:
    """Fake LLM returning queued replies and recording incoming message lists."""

    def __init__(self, replies: list[str] | None = None) -> None:
        self._replies = list(replies or [])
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
        text = self._replies.pop(0) if self._replies else "Alles klar, bitte weiter."
        return LLMResponse(text=text, model="fake-llm", total_tokens=20, is_fallback=False)


class _FakeSTT:
    """Fake STT returning scripted transcripts in order."""

    def __init__(self, utterances: list[str]) -> None:
        self._utterances = list(utterances)

    async def transcribe(
        self,
        audio_bytes: bytes,
        *,
        language: str | None = None,
        filename: str = "utterance.wav",
    ) -> str:
        return self._utterances.pop(0)


def _make_session(
    *,
    llm: _ScriptedFakeLLM | None = None,
    **setting_overrides: object,
) -> ExamSession:
    defaults: dict[str, object] = {
        "app_env": "test",
        "min_user_talk_share": 0.4,
        "max_words_per_bot_turn": 25,
        "max_words_per_bot_sentence": 15,
        "teil1_cards_per_side": 4,
        "teil2_followup_questions": 2,
        "teil3_max_user_turns": 4,
    }
    defaults.update(setting_overrides)
    settings = Settings(**defaults)
    bank = load_card_bank(settings.card_bank_path)
    cards = pick_session_cards(bank, rng=random.Random(7))
    return ExamSession(
        display_name="Anna",
        settings=settings,
        llm=llm or _ScriptedFakeLLM(),
        cards=cards,
    )


async def test_full_scripted_exam_transitions_through_all_parts() -> None:
    """A full scripted exam with fake STT + LLM visits every state from LOBBY to REPORT."""
    session = _make_session()
    assert session.part == ExamPart.LOBBY

    # LOBBY -> INTRO
    res = await session.start()
    assert res.part == ExamPart.INTRO
    assert res.bot_turns[0].role == "examiner"

    # Scripted STT user turns for INTRO + TEIL1(8) + TEIL2(3) + TEIL3(4) = 16 turns
    fake_stt = _FakeSTT(
        [
            "Hallo, ich heiße Anna und ich komme aus Polen und lerne hier Deutsch.",
            # Teil 1: 4 user questions + 4 user answers
            "Wann hast du Geburtstag und wie feierst du gern?",
            "Meine Wohnung ist klein, aber sie hat einen Balkon.",
            "Aus welcher Stadt kommst du und gefällt es dir dort?",
            "Ja, ich habe einen Bruder und eine Schwester in Warschau.",
            "Was machst du beruflich und macht dir deine Arbeit Spaß?",
            "Zum Frühstück esse ich meistens Brot mit Käse und trinke Tee.",
            "Welche Hobbys hast du in deiner Freizeit am liebsten?",
            "Am Wochenende gehe ich oft spazieren oder treffe meine Freunde.",
            # Teil 2: solo + 2 follow-ups
            "Am Wochenende schlafe ich lange, kaufe ein, koche mit Freunden und fahre manchmal Fahrrad.",
            "Meistens treffe ich meine Freunde am Samstagabend im Park.",
            "Ja, bei gutem Wetter gehen wir sehr gern zusammen spazieren.",
            # Teil 3: 4 planning turns
            "Hallo Lukas, hast du am Mittwoch oder am Freitag Zeit?",
            "Am Mittwoch habe ich Zeit, aber passt es dir am Freitag um 14 Uhr?",
            "Super, Freitag um 14 Uhr bin ich frei. Wo treffen wir uns?",
            "Perfekt, dann treffen wir uns am Freitag um 14 Uhr vor dem Kaufhaus.",
        ]
    )

    # INTRO -> TEIL1
    r_intro = await session.handle_user_turn(await fake_stt.transcribe(b"wav"))
    assert r_intro.part == ExamPart.TEIL1
    assert r_intro.card is not None
    assert "user_cards" in r_intro.card
    assert "partner_cards" not in r_intro.card

    # TEIL1: 4 alternating ask/answer rounds (8 turns total)
    for card_idx in range(4):
        r_ask = await session.handle_user_turn(await fake_stt.transcribe(b"wav"))
        assert r_ask.part == ExamPart.TEIL1
        assert r_ask.bot_turns[0].role == "partner"
        assert r_ask.progress["subphase"] == "user_answer"

        r_ans = await session.handle_user_turn(await fake_stt.transcribe(b"wav"))
        if card_idx < 3:
            assert r_ans.part == ExamPart.TEIL1
            assert r_ans.progress["card_index"] == card_idx + 2
            assert r_ans.progress["subphase"] == "user_ask"
        else:
            assert r_ans.part == ExamPart.TEIL2
            assert r_ans.bot_turns[0].role == "examiner"

    # TEIL2: solo + 2 follow-ups
    r_t2_solo = await session.handle_user_turn(await fake_stt.transcribe(b"wav"))
    assert r_t2_solo.part == ExamPart.TEIL2
    assert r_t2_solo.progress["followups_asked"] == 1

    r_t2_f1 = await session.handle_user_turn(await fake_stt.transcribe(b"wav"))
    assert r_t2_f1.part == ExamPart.TEIL2
    assert r_t2_f1.progress["followups_asked"] == 2

    r_t2_f2 = await session.handle_user_turn(await fake_stt.transcribe(b"wav"))
    assert r_t2_f2.part == ExamPart.TEIL3
    assert [t.role for t in r_t2_f2.bot_turns] == ["examiner", "partner"]
    assert "user_schedule" in (r_t2_f2.card or {})
    assert "partner_schedule" not in (r_t2_f2.card or {})

    # TEIL3: 4 planning turns -> FINISHED
    for turn_num in range(3):
        r_t3 = await session.handle_user_turn(await fake_stt.transcribe(b"wav"))
        assert r_t3.part == ExamPart.TEIL3
        assert r_t3.progress["turns_completed"] == turn_num + 1

    r_done = await session.handle_user_turn(await fake_stt.transcribe(b"wav"))
    assert r_done.part == ExamPart.FINISHED
    assert r_done.bot_turns[0].role == "examiner"

    # FINISHED -> REPORT
    r_report = session.mark_report_ready()
    assert r_report.part == ExamPart.REPORT


async def test_low_talk_share_triggers_prompt_nudge_and_summary_flag() -> None:
    """When user speaks below MIN_USER_TALK_SHARE, bot prompt receives nudge and summary flags it."""
    llm = _ScriptedFakeLLM(
        [
            "Guten Tag, ich bin Frau Weber aus Köln, bitte stellen Sie sich vor.",
            "Danke, stellen Sie in Teil 1 bitte Ihre erste Frage.",
        ]
    )
    session = _make_session(llm=llm, min_user_talk_share=0.4)
    await session.start()

    # User says only 1 word vs 11 examiner words in INTRO -> share < 0.4
    res_intro = await session.handle_user_turn("Ja.")
    assert res_intro.low_talk_share_triggered is True
    assert LOW_TALK_SHARE_NUDGE in llm.calls[-1][-1].content

    summary = session.talk_share.summary(0.4)
    assert summary["parts"]["INTRO"]["low_talk_share"] is True
    assert summary["parts"]["INTRO"]["user_share"] < 0.4


async def test_language_post_check_retries_once_and_trims_if_still_long() -> None:
    """Over-long bot output triggers 1 retry and trims cleanly if still over the word cap."""
    too_long = (
        "Das ist ein sehr langer Antwortsatz mit viel zu vielen Wörtern für A2. "
        "Und hier kommt noch ein zweiter langer Satz dazu. "
        "Und noch ein dritter Satz am Ende."
    )
    short_retry = "Ich wohne in Köln. Wo wohnst du?"
    llm = _ScriptedFakeLLM(
        [
            "Hallo, bitte stellen Sie sich vor.",
            "Danke, beginnen wir Teil 1.",
            too_long,
            short_retry,
        ]
    )
    session = _make_session(llm=llm, max_words_per_bot_turn=20, max_words_per_bot_sentence=12)
    await session.start()
    await session.handle_user_turn("Ich bin Anna.")
    res = await session.handle_user_turn("Wo wohnst du?")

    assert res.bot_turns[0].text == short_retry
    assert len(llm.calls) == 4

    # Even if retry is still over limit, output is trimmed within max_words
    llm_still_long = _ScriptedFakeLLM(["Hallo.", "Start.", too_long, too_long])
    session2 = _make_session(llm=llm_still_long, max_words_per_bot_turn=12, max_words_per_bot_sentence=12)
    await session2.start()
    await session2.handle_user_turn("Ich bin Anna.")
    res2 = await session2.handle_user_turn("Wo wohnst du?")
    assert passes_language_check(
        res2.bot_turns[0].text,
        max_words=12,
        max_sentence_words=12,
        max_sentences=2,
    )


async def test_skip_card_end_and_repeat_last() -> None:
    """skip_card advances parts/cards, repeat_last replays without LLM calls, and end finishes."""
    llm = _ScriptedFakeLLM()
    session = _make_session(llm=llm)
    await session.start()
    calls_before_repeat = len(llm.calls)

    repeated = session.repeat_last()
    assert len(repeated) == 1
    assert len(llm.calls) == calls_before_repeat

    # Skip INTRO -> TEIL1
    r1 = await session.skip_card()
    assert r1.part == ExamPart.TEIL1
    assert r1.progress["card_index"] == 1

    # Skip card 1 -> card 2
    r2 = await session.skip_card()
    assert r2.part == ExamPart.TEIL1
    assert r2.progress["card_index"] == 2

    # End immediately -> FINISHED
    r_end = await session.end()
    assert r_end.part == ExamPart.FINISHED


async def test_strips_echoed_role_prefix_from_llm_replies() -> None:
    """Accidental '[partner]:' or '[examiner]:' prefixes from LLM replies are stripped cleanly."""

    class _PrefixedLLM:
        async def generate(self, messages, **_kwargs):
            return LLMResponse(
                text="[partner]: Guten Tag, wie heißen Sie?",
                model="fake",
                total_tokens=15,
            )

    session = _make_session(llm=_PrefixedLLM())
    step = await session.start()
    assert step.bot_turns[0].text == "Guten Tag, wie heißen Sie?"
    assert session.history[-1] == ("assistant", "[examiner]: Guten Tag, wie heißen Sie?")
