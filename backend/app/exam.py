"""Goethe-Zertifikat A2 content bank schema, talk-share tracker, and async exam state machine."""

import json
import logging
import random
import re
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal

from pydantic import BaseModel, Field, model_validator

from app import prompts
from app.config import Settings
from app.providers.base import ChatMessage, LLMProvider
from app.voices import SpeakingVoiceAssignment

if TYPE_CHECKING:
    from app.profiles import ExamProfile

logger = logging.getLogger("rumzhi.exam")

_BACKEND_ROOT = Path(__file__).resolve().parents[1]
_SENTENCE_SPLIT_RE = re.compile(r"[.!?]+")
_LEADING_ROLE_TAG_RE = re.compile(
    r"^(?:\[(?:partner|examiner|assistant|user|teilnehmender[^\]]*)\]\s*:?\s*)+",
    re.IGNORECASE,
)


def strip_leading_role_tag(text: str) -> str:
    """Remove accidental echoed history prefixes like '[partner]:' from LLM output."""
    return _LEADING_ROLE_TAG_RE.sub("", text.strip()).strip()


CardStatus = Literal["draft", "machine_checked", "needs_fix", "approved", "rejected"]


class Teil1Set(BaseModel):
    """One Teil 1 topic set with 4 keyword cards per candidate."""

    id: str = Field(min_length=1)
    theme: str = Field(min_length=1)
    user_cards: list[str] = Field(min_length=4, max_length=4)
    partner_cards: list[str] = Field(min_length=4, max_length=4)
    status: CardStatus | None = None
    flags: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validate_non_empty_cards(self) -> "Teil1Set":
        if any(not card.strip() for card in self.user_cards + self.partner_cards):
            raise ValueError(f"Teil 1 set {self.id} contains an empty card")
        return self


class Teil2Topic(BaseModel):
    """One Teil 2 solo speaking prompt with 3 to 4 guiding keywords."""

    id: str = Field(min_length=1)
    prompt: str = Field(min_length=1)
    keywords: list[str] = Field(min_length=3, max_length=4)
    status: CardStatus | None = None
    flags: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validate_keywords(self) -> "Teil2Topic":
        if any(not kw.strip() for kw in self.keywords):
            raise ValueError(f"Teil 2 topic {self.id} contains an empty keyword")
        return self


class ScheduleSlot(BaseModel):
    """Single time slot on a Teil 3 candidate schedule card."""

    time: str = Field(min_length=1)
    activity: str = Field(min_length=1)
    free: bool


class Teil3Scenario(BaseModel):
    """One Teil 3 collaborative planning task with separate user and partner schedules."""

    id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    situation: str = Field(min_length=1)
    user_schedule: list[ScheduleSlot] = Field(min_length=3)
    partner_schedule: list[ScheduleSlot] = Field(min_length=3)
    status: CardStatus | None = None
    flags: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validate_schedule_overlap(self) -> "Teil3Scenario":
        user_free = {slot.time for slot in self.user_schedule if slot.free}
        partner_free = {slot.time for slot in self.partner_schedule if slot.free}
        if not (user_free & partner_free):
            raise ValueError(
                f"Teil 3 scenario {self.id} has no mutually free time slot"
            )
        return self


class CardBank(BaseModel):
    """Validated Goethe-Zertifikat A2 original card bank."""

    teil1_sets: list[Teil1Set] = Field(min_length=12)
    teil2_topics: list[Teil2Topic] = Field(min_length=10)
    teil3_scenarios: list[Teil3Scenario] = Field(min_length=6)

    @model_validator(mode="after")
    def _validate_unique_ids(self) -> "CardBank":
        for group_name, items in (
            ("teil1_sets", self.teil1_sets),
            ("teil2_topics", self.teil2_topics),
            ("teil3_scenarios", self.teil3_scenarios),
        ):
            ids = [item.id for item in items]
            if len(ids) != len(set(ids)):
                raise ValueError(f"Duplicate IDs found in {group_name}")
        return self


@dataclass(frozen=True, slots=True)
class SessionCards:
    """Cards randomly selected for a single exam session."""

    teil1: Teil1Set
    teil2: Teil2Topic
    teil3: Teil3Scenario


def resolve_card_bank_path(path_setting: str) -> Path:
    """Resolve a configured card bank path against the backend directory if relative."""
    candidate = Path(path_setting)
    if candidate.is_absolute():
        return candidate
    return _BACKEND_ROOT / candidate


def load_card_bank(path_setting: str | Path) -> CardBank:
    """Load and validate a speaking card bank JSON from disk."""
    path = (
        path_setting
        if isinstance(path_setting, Path)
        else resolve_card_bank_path(path_setting)
    )
    raw = json.loads(path.read_text(encoding="utf-8"))
    return CardBank.model_validate(raw)


def _pick_unseen_or_lru(
    candidates: list[Any],
    last_used: dict[str, datetime],
    chooser: random.Random,
) -> Any:
    """Prefer items never completed by the user, then least recently used (random ties)."""
    unseen = [item for item in candidates if item.id not in last_used]
    if unseen:
        return chooser.choice(unseen)
    oldest_ts = min(last_used[item.id] for item in candidates)
    lru_pool = [item for item in candidates if last_used[item.id] == oldest_ts]
    return chooser.choice(lru_pool)


def _is_card_servable(card: Any, *, allow_unapproved: bool) -> bool:
    """Legacy cards with status=None stay servable; newly generated cards require approval."""
    if allow_unapproved:
        return True
    status = getattr(card, "status", None)
    return status is None or status == "approved"


def pick_session_cards(
    bank: CardBank,
    rng: random.Random | None = None,
    *,
    last_used: dict[str, dict[str, datetime]] | None = None,
    allow_unapproved: bool = False,
) -> SessionCards:
    """Pick one Teil 1 set, Teil 2 topic, and Teil 3 scenario preferring unseen then LRU."""
    chooser = rng or random.Random()
    history = last_used or {}

    t1_pool = [c for c in bank.teil1_sets if _is_card_servable(c, allow_unapproved=allow_unapproved)] or list(bank.teil1_sets)
    t2_pool = [c for c in bank.teil2_topics if _is_card_servable(c, allow_unapproved=allow_unapproved)] or list(bank.teil2_topics)
    t3_pool = [c for c in bank.teil3_scenarios if _is_card_servable(c, allow_unapproved=allow_unapproved)] or list(bank.teil3_scenarios)

    return SessionCards(
        teil1=_pick_unseen_or_lru(t1_pool, history.get("teil1", {}), chooser),
        teil2=_pick_unseen_or_lru(t2_pool, history.get("teil2", {}), chooser),
        teil3=_pick_unseen_or_lru(t3_pool, history.get("teil3", {}), chooser),
    )


class ExamPart(str, Enum):
    """Exam state machine states."""

    LOBBY = "LOBBY"
    INTRO = "INTRO"
    TEIL1 = "TEIL1"
    TEIL2 = "TEIL2"
    TEIL3 = "TEIL3"
    FINISHED = "FINISHED"
    REPORT = "REPORT"


_SPOKEN_PARTS = (ExamPart.INTRO, ExamPart.TEIL1, ExamPart.TEIL2, ExamPart.TEIL3)


@dataclass(frozen=True, slots=True)
class BotTurn:
    """A single bot utterance emitted by the exam state machine."""

    role: Literal["examiner", "partner"]
    text: str
    speak: bool = True
    model: str = ""


@dataclass(frozen=True, slots=True)
class ExamStepResult:
    """Result of advancing the exam state machine."""

    part: ExamPart
    card: dict[str, Any] | None
    progress: dict[str, Any]
    bot_turns: list[BotTurn]
    low_talk_share_triggered: bool = False


@dataclass
class TalkShareTracker:
    """Tracks user vs. bot word counts per exam part."""

    user_words: dict[ExamPart, int] = field(
        default_factory=lambda: {part: 0 for part in _SPOKEN_PARTS}
    )
    bot_words: dict[ExamPart, int] = field(
        default_factory=lambda: {part: 0 for part in _SPOKEN_PARTS}
    )
    flagged_parts: set[ExamPart] = field(default_factory=set)

    def record_user(self, part: ExamPart, text: str) -> None:
        """Count spoken words from the user in the given part."""
        if part in self.user_words:
            self.user_words[part] += len(text.split())

    def record_bot(self, part: ExamPart, text: str) -> None:
        """Count spoken words from the AI bots in the given part."""
        if part in self.bot_words:
            self.bot_words[part] += len(text.split())

    def share_for(self, part: ExamPart) -> float | None:
        """Return user share of spoken words in [0, 1], or None if nothing spoken yet."""
        u = self.user_words.get(part, 0)
        b = self.bot_words.get(part, 0)
        total = u + b
        if total == 0:
            return None
        return round(u / total, 3)

    def is_low(self, part: ExamPart, threshold: float) -> bool:
        """Return True if bot has spoken in this part and user share is below threshold."""
        if self.bot_words.get(part, 0) == 0:
            return False
        share = self.share_for(part)
        if share is None:
            return False
        low = share < threshold
        if low:
            self.flagged_parts.add(part)
        return low

    def summary(self, threshold: float) -> dict[str, Any]:
        """Return per-part and overall talk-share metrics for the final report."""
        parts: dict[str, dict[str, Any]] = {}
        total_user = 0
        total_bot = 0
        for part in _SPOKEN_PARTS:
            u = self.user_words[part]
            b = self.bot_words[part]
            total_user += u
            total_bot += b
            share = self.share_for(part)
            parts[part.value] = {
                "user_words": u,
                "bot_words": b,
                "user_share": share,
                "low_talk_share": (
                    part in self.flagged_parts
                    or (share is not None and (u + b) > 0 and share < threshold)
                ),
            }
        overall_total = total_user + total_bot
        overall_share = round(total_user / overall_total, 3) if overall_total else None
        return {
            "parts": parts,
            "overall_user_words": total_user,
            "overall_bot_words": total_bot,
            "overall_user_share": overall_share,
            "threshold": threshold,
        }


def split_sentences(text: str) -> list[str]:
    """Split text into non-empty sentences for length checking."""
    return [segment.strip() for segment in _SENTENCE_SPLIT_RE.split(text) if segment.strip()]


def passes_language_check(
    text: str,
    *,
    max_words: int,
    max_sentence_words: int,
    max_sentences: int,
) -> bool:
    """Return True if reply obeys A2 brevity limits."""
    words = text.split()
    if not words or len(words) > max_words:
        return False
    sentences = split_sentences(text)
    if len(sentences) > max_sentences:
        return False
    return all(len(sentence.split()) <= max_sentence_words for sentence in sentences)


def trim_to_limits(text: str, *, max_words: int, max_sentences: int) -> str:
    """Trim an over-long bot reply cleanly to sentence and word caps."""
    matches = list(re.finditer(r"[^.!?]+[.!?]?", text))
    kept_parts: list[str] = []
    word_budget = max_words

    for match in matches:
        sentence = match.group(0).strip()
        if not sentence:
            continue
        if len(kept_parts) >= max_sentences:
            break
        words = sentence.split()
        if len(words) <= word_budget:
            kept_parts.append(sentence)
            word_budget -= len(words)
        elif not kept_parts and word_budget > 0:
            truncated = " ".join(words[:word_budget]).rstrip(",;:") + "."
            kept_parts.append(truncated)
            break
        else:
            break

    result = " ".join(kept_parts).strip()
    if not result:
        words = text.split()[:max_words]
        result = " ".join(words).rstrip(",;:") + "."
    return result


class ExamSession:
    """Async deterministic state machine driving a mock Goethe-Zertifikat A2 speaking exam."""

    def __init__(
        self,
        *,
        display_name: str,
        settings: Settings,
        llm: LLMProvider,
        cards: SessionCards,
        voice_assignment: SpeakingVoiceAssignment | None = None,
        profile: "ExamProfile | None" = None,
    ) -> None:
        self.display_name = display_name
        self.settings = settings
        self.llm = llm
        self.cards = cards
        self.voice_assignment = voice_assignment
        self.profile = profile
        self.part: ExamPart = ExamPart.LOBBY
        self.talk_share = TalkShareTracker()
        self.history: list[tuple[str, str]] = []
        self.last_bot_turns: list[BotTurn] = []

        self._teil1_index = 0
        self._teil1_subphase: Literal["user_ask", "user_answer"] = "user_ask"
        self._teil2_followup_count = 0
        self._teil3_user_turns = 0

    @property
    def _prompt_pack(self):
        return self.profile.prompts if self.profile is not None else None

    @property
    def _teil1_cards_per_side(self) -> int:
        if self.profile is not None and "sprechen" in self.profile.modules:
            val = self.profile.modules["sprechen"].teil1_cards_per_side
            if val is not None:
                return val
        return self.settings.teil1_cards_per_side

    @property
    def _teil2_followup_questions(self) -> int:
        if self.profile is not None and "sprechen" in self.profile.modules:
            val = self.profile.modules["sprechen"].teil2_followup_questions
            if val is not None:
                return val
        return self.settings.teil2_followup_questions

    @property
    def _teil3_max_user_turns(self) -> int:
        if self.profile is not None and "sprechen" in self.profile.modules:
            val = self.profile.modules["sprechen"].teil3_max_user_turns
            if val is not None:
                return val
        return self.settings.teil3_max_user_turns

    @property
    def teil1_total_cards(self) -> int:
        """Number of Teil 1 cards used per side in this session."""
        return min(
            self._teil1_cards_per_side,
            len(self.cards.teil1.user_cards),
            len(self.cards.teil1.partner_cards),
        )

    async def start(self) -> ExamStepResult:
        """Start the exam: transition LOBBY -> INTRO and emit Examiner opening."""
        if self.part != ExamPart.LOBBY:
            return self._build_result([], low_talk=False)

        self.part = ExamPart.INTRO
        pack = self._prompt_pack
        default_examiner_name = (
            self.profile.voices.examiner_name_female
            if self.profile is not None
            else self.settings.examiner_name_female
        )
        examiner_intro = (
            prompts.format_examiner_intro(
                gender=self.voice_assignment.examiner.gender,
                name=self.voice_assignment.examiner.persona_name,
                pack=pack,
            )
            if self.voice_assignment is not None
            else prompts.format_examiner_intro(
                gender="female",
                name=default_examiner_name,
                pack=pack,
            )
        )
        intro_tpl = (
            pack.intro_opening_prompt if pack else prompts.INTRO_OPENING_PROMPT
        )
        opening = await self._generate_bot_turn(
            role="examiner",
            instruction=intro_tpl.format(
                display_name=self.display_name,
                examiner_intro=examiner_intro,
            ),
            record_part=ExamPart.INTRO,
        )
        return self._build_result([opening], low_talk=False)

    async def handle_user_turn(self, user_text: str) -> ExamStepResult:
        """Process one finalized user utterance and advance the state machine."""
        clean_text = user_text.strip()
        if self.part in (ExamPart.LOBBY, ExamPart.FINISHED, ExamPart.REPORT):
            return self._build_result([], low_talk=False)

        pack = self._prompt_pack
        if not clean_text:
            silent_tpl = (
                pack.silent_turn_instruction
                if pack
                else "Der Teilnehmende war still. Bitte freundlich darum, noch einmal zu sprechen."
            )
            repeat_hint = await self._generate_bot_turn(
                role="partner" if self.part in (ExamPart.TEIL1, ExamPart.TEIL3) else "examiner",
                instruction=silent_tpl,
                record_part=self.part,
            )
            return self._build_result([repeat_hint], low_talk=False)

        current_part = self.part
        self.talk_share.record_user(current_part, clean_text)
        wrapper = pack.user_utterance_wrapper if pack else prompts.USER_UTTERANCE_WRAPPER
        self.history.append(("user", wrapper.format(text=clean_text)))
        low_talk = self.talk_share.is_low(
            current_part, self.settings.min_user_talk_share
        )

        if current_part == ExamPart.INTRO:
            return await self._step_intro(low_talk=low_talk)
        if current_part == ExamPart.TEIL1:
            return await self._step_teil1(low_talk=low_talk)
        if current_part == ExamPart.TEIL2:
            return await self._step_teil2(low_talk=low_talk)
        return await self._step_teil3(low_talk=low_talk)

    async def skip_card(self) -> ExamStepResult:
        """Skip the current card or advance to the next exam part."""
        if self.part == ExamPart.INTRO:
            return await self._transition_to_teil1(low_talk=False)

        if self.part == ExamPart.TEIL1:
            if self._teil1_index + 1 < self.teil1_total_cards:
                self._teil1_index += 1
                self._teil1_subphase = "user_ask"
                next_card = self.cards.teil1.user_cards[self._teil1_index]
                pack = self._prompt_pack
                tpl = (
                    pack.teil1_ack_and_invite_next_prompt
                    if pack
                    else prompts.TEIL1_ACK_AND_INVITE_NEXT_PROMPT
                )
                turn = await self._generate_bot_turn(
                    role="partner",
                    instruction=tpl.format(next_user_card=next_card),
                    record_part=ExamPart.TEIL1,
                )
                return self._build_result([turn], low_talk=False)
            return await self._transition_to_teil2(low_talk=False)

        if self.part == ExamPart.TEIL2:
            return await self._transition_to_teil3(low_talk=False)

        if self.part == ExamPart.TEIL3:
            return await self.end()

        return self._build_result([], low_talk=False)

    async def end(self) -> ExamStepResult:
        """End the exam immediately and transition to FINISHED."""
        if self.part in (ExamPart.FINISHED, ExamPart.REPORT):
            return self._build_result([], low_talk=False)
        if self.part == ExamPart.LOBBY:
            self.part = ExamPart.FINISHED
            return self._build_result([], low_talk=False)

        closing_part = self.part
        self.part = ExamPart.FINISHED
        pack = self._prompt_pack
        finish_tpl = pack.teil3_finish_prompt if pack else prompts.TEIL3_FINISH_PROMPT
        closing = await self._generate_bot_turn(
            role="examiner",
            instruction=finish_tpl,
            record_part=closing_part,
        )
        return self._build_result([closing], low_talk=False)

    def mark_report_ready(self) -> ExamStepResult:
        """Transition FINISHED -> REPORT once report generation completes."""
        if self.part == ExamPart.FINISHED:
            self.part = ExamPart.REPORT
        return self._build_result([], low_talk=False)

    def repeat_last(self) -> list[BotTurn]:
        """Return the last emitted bot turn(s) for the Repeat button."""
        return list(self.last_bot_turns)

    def current_card_payload(self) -> dict[str, Any] | None:
        """Return card data visible to the user for the active exam part."""
        if self.part == ExamPart.INTRO:
            if self._prompt_pack is not None:
                return {
                    "title": self._prompt_pack.intro_card.title,
                    "prompts": list(self._prompt_pack.intro_card.prompts),
                }
            return {
                "title": "Vorstellung",
                "prompts": ["Name", "Herkunft", "Wo lernen Sie Deutsch?"],
            }
        if self.part == ExamPart.TEIL1:
            return {
                "theme": self.cards.teil1.theme,
                "user_cards": self.cards.teil1.user_cards[: self.teil1_total_cards],
                "active_card_index": self._teil1_index,
                "subphase": self._teil1_subphase,
            }
        if self.part == ExamPart.TEIL2:
            return {
                "prompt": self.cards.teil2.prompt,
                "keywords": self.cards.teil2.keywords,
            }
        if self.part == ExamPart.TEIL3:
            return {
                "title": self.cards.teil3.title,
                "situation": self.cards.teil3.situation,
                "user_schedule": [
                    slot.model_dump() for slot in self.cards.teil3.user_schedule
                ],
            }
        return None

    def current_progress(self) -> dict[str, Any]:
        """Return deterministic progress indicators for the UI."""
        if self.part == ExamPart.TEIL1:
            return {
                "card_index": self._teil1_index + 1,
                "total_cards": self.teil1_total_cards,
                "subphase": self._teil1_subphase,
            }
        if self.part == ExamPart.TEIL2:
            return {
                "followups_asked": self._teil2_followup_count,
                "total_followups": self._teil2_followup_questions,
            }
        if self.part == ExamPart.TEIL3:
            return {
                "turns_completed": self._teil3_user_turns,
                "max_turns": self._teil3_max_user_turns,
            }
        return {}

    async def _step_intro(self, *, low_talk: bool) -> ExamStepResult:
        return await self._transition_to_teil1(low_talk=low_talk)

    async def _transition_to_teil1(self, *, low_talk: bool) -> ExamStepResult:
        self.part = ExamPart.TEIL1
        self._teil1_index = 0
        self._teil1_subphase = "user_ask"
        pack = self._prompt_pack
        tpl = (
            pack.intro_transition_to_teil1_prompt
            if pack
            else prompts.INTRO_TRANSITION_TO_TEIL1_PROMPT
        )
        turn = await self._generate_bot_turn(
            role="examiner",
            instruction=tpl.format(display_name=self.display_name),
            record_part=ExamPart.TEIL1,
            low_talk=low_talk,
        )
        return self._build_result([turn], low_talk=low_talk)

    async def _step_teil1(self, *, low_talk: bool) -> ExamStepResult:
        idx = self._teil1_index
        pack = self._prompt_pack
        if self._teil1_subphase == "user_ask":
            user_card = self.cards.teil1.user_cards[idx]
            partner_card = self.cards.teil1.partner_cards[idx]
            self._teil1_subphase = "user_answer"
            tpl = (
                pack.teil1_answer_and_ask_prompt
                if pack
                else prompts.TEIL1_ANSWER_AND_ASK_PROMPT
            )
            turn = await self._generate_bot_turn(
                role="partner",
                instruction=tpl.format(
                    round_num=idx + 1,
                    user_card=user_card,
                    partner_card=partner_card,
                ),
                record_part=ExamPart.TEIL1,
                low_talk=low_talk,
            )
            return self._build_result([turn], low_talk=low_talk)

        # subphase == "user_answer"
        if idx + 1 < self.teil1_total_cards:
            self._teil1_index += 1
            self._teil1_subphase = "user_ask"
            next_user_card = self.cards.teil1.user_cards[self._teil1_index]
            tpl = (
                pack.teil1_ack_and_invite_next_prompt
                if pack
                else prompts.TEIL1_ACK_AND_INVITE_NEXT_PROMPT
            )
            turn = await self._generate_bot_turn(
                role="partner",
                instruction=tpl.format(next_user_card=next_user_card),
                record_part=ExamPart.TEIL1,
                low_talk=low_talk,
            )
            return self._build_result([turn], low_talk=low_talk)

        return await self._transition_to_teil2(low_talk=low_talk)

    async def _transition_to_teil2(self, *, low_talk: bool) -> ExamStepResult:
        self.part = ExamPart.TEIL2
        self._teil2_followup_count = 0
        pack = self._prompt_pack
        tpl = (
            pack.teil1_finish_to_teil2_prompt
            if pack
            else prompts.TEIL1_FINISH_TO_TEIL2_PROMPT
        )
        turn = await self._generate_bot_turn(
            role="examiner",
            instruction=tpl.format(
                display_name=self.display_name,
                topic=self.cards.teil2.prompt,
            ),
            record_part=ExamPart.TEIL2,
            low_talk=low_talk,
        )
        return self._build_result([turn], low_talk=low_talk)

    async def _step_teil2(self, *, low_talk: bool) -> ExamStepResult:
        pack = self._prompt_pack
        if self._teil2_followup_count < self._teil2_followup_questions:
            self._teil2_followup_count += 1
            tpl = pack.teil2_followup_prompt if pack else prompts.TEIL2_FOLLOWUP_PROMPT
            turn = await self._generate_bot_turn(
                role="examiner",
                instruction=tpl.format(
                    topic=self.cards.teil2.prompt,
                    keywords=", ".join(self.cards.teil2.keywords),
                ),
                record_part=ExamPart.TEIL2,
                low_talk=low_talk,
            )
            return self._build_result([turn], low_talk=low_talk)

        return await self._transition_to_teil3(low_talk=low_talk)

    async def _transition_to_teil3(self, *, low_talk: bool) -> ExamStepResult:
        self.part = ExamPart.TEIL3
        self._teil3_user_turns = 0
        pack = self._prompt_pack
        free_label = pack.schedule_free_label if pack else "frei"
        ex_tpl = (
            pack.teil2_finish_to_teil3_prompt
            if pack
            else prompts.TEIL2_FINISH_TO_TEIL3_PROMPT
        )
        pt_tpl = (
            pack.teil3_opening_proposal_prompt
            if pack
            else prompts.TEIL3_OPENING_PROPOSAL_PROMPT
        )
        examiner_turn = await self._generate_bot_turn(
            role="examiner",
            instruction=ex_tpl.format(title=self.cards.teil3.title),
            record_part=ExamPart.TEIL3,
            low_talk=low_talk,
        )
        partner_turn = await self._generate_bot_turn(
            role="partner",
            instruction=pt_tpl.format(
                situation=self.cards.teil3.situation,
                partner_schedule=_format_schedule(
                    self.cards.teil3.partner_schedule, free_label=free_label
                ),
            ),
            record_part=ExamPart.TEIL3,
            low_talk=False,
        )
        return self._build_result([examiner_turn, partner_turn], low_talk=low_talk)

    async def _step_teil3(self, *, low_talk: bool) -> ExamStepResult:
        self._teil3_user_turns += 1
        pack = self._prompt_pack
        free_label = pack.schedule_free_label if pack else "frei"
        if self._teil3_user_turns < self._teil3_max_user_turns:
            tpl = pack.teil3_respond_prompt if pack else prompts.TEIL3_RESPOND_PROMPT
            turn = await self._generate_bot_turn(
                role="partner",
                instruction=tpl.format(
                    situation=self.cards.teil3.situation,
                    partner_schedule=_format_schedule(
                        self.cards.teil3.partner_schedule, free_label=free_label
                    ),
                ),
                record_part=ExamPart.TEIL3,
                low_talk=low_talk,
            )
            return self._build_result([turn], low_talk=low_talk)

        self.part = ExamPart.FINISHED
        finish_tpl = pack.teil3_finish_prompt if pack else prompts.TEIL3_FINISH_PROMPT
        closing = await self._generate_bot_turn(
            role="examiner",
            instruction=finish_tpl,
            record_part=ExamPart.TEIL3,
            low_talk=False,
        )
        return self._build_result([closing], low_talk=low_talk)

    async def _generate_bot_turn(
        self,
        *,
        role: Literal["examiner", "partner"],
        instruction: str,
        record_part: ExamPart,
        low_talk: bool = False,
    ) -> BotTurn:
        pack = self._prompt_pack
        max_words = (
            self.profile.language_limits.max_words_per_bot_turn
            if self.profile is not None
            else self.settings.max_words_per_bot_turn
        )
        max_sentence_words = (
            self.profile.language_limits.max_words_per_bot_sentence
            if self.profile is not None
            else self.settings.max_words_per_bot_sentence
        )
        max_sentences = 1 if role == "examiner" else 2

        if self.voice_assignment is not None:
            if role == "examiner":
                system_prompt = prompts.build_examiner_system_prompt(
                    gender=self.voice_assignment.examiner.gender,
                    name=self.voice_assignment.examiner.persona_name,
                    max_words=max_words,
                    pack=pack,
                )
            else:
                system_prompt = prompts.build_partner_system_prompt(
                    gender=self.voice_assignment.partner.gender,
                    name=self.voice_assignment.partner.persona_name,
                    max_words=max_words,
                    pack=pack,
                )
        else:
            if pack is not None:
                system_template = (
                    pack.examiner_system_prompt
                    if role == "examiner"
                    else pack.partner_system_prompt
                )
                system_prompt = system_template.format(
                    max_words=max_words,
                    common_rules=pack.common_safety_and_level_rules,
                )
            else:
                system_template = (
                    prompts.EXAMINER_SYSTEM_PROMPT
                    if role == "examiner"
                    else prompts.PARTNER_SYSTEM_PROMPT
                )
                system_prompt = system_template.format(max_words=max_words)
        if low_talk:
            nudge = pack.low_talk_share_nudge if pack else prompts.LOW_TALK_SHARE_NUDGE
            instruction = f"{instruction} {nudge}"

        messages = self._build_messages(system_prompt, instruction)
        response = await self.llm.generate(messages)
        reply_text = strip_leading_role_tag(response.text)

        if not response.is_fallback and not passes_language_check(
            reply_text,
            max_words=max_words,
            max_sentence_words=max_sentence_words,
            max_sentences=max_sentences,
        ):
            logger.info(
                "Bot turn exceeded A2 length cap; retrying once (role=%s, words=%d)",
                role,
                len(reply_text.split()),
            )
            retry_messages = [
                *messages,
                ChatMessage(role="assistant", content=reply_text),
                ChatMessage(
                    role="user",
                    content=(
                        pack.brevity_retry_instruction
                        if pack
                        else prompts.BREVITY_RETRY_INSTRUCTION
                    ).format(
                        max_sentences=max_sentences,
                        max_words=max_words,
                    ),
                ),
            ]
            retry_response = await self.llm.generate(retry_messages)
            if not retry_response.is_fallback:
                reply_text = strip_leading_role_tag(retry_response.text)
                response = retry_response
            if not passes_language_check(
                reply_text,
                max_words=max_words,
                max_sentence_words=max_sentence_words,
                max_sentences=max_sentences,
            ):
                reply_text = trim_to_limits(
                    reply_text, max_words=max_words, max_sentences=max_sentences
                )

        self.talk_share.record_bot(record_part, reply_text)
        self.history.append(("assistant", f"[{role}]: {reply_text}"))
        return BotTurn(
            role=role,
            text=reply_text,
            speak=True,
            model=response.model,
        )

    def _build_messages(
        self, system_prompt: str, instruction: str
    ) -> list[ChatMessage]:
        max_history = max(0, self.settings.llm_max_history_turns)
        trimmed = self.history[-max_history:] if max_history > 0 else []
        messages = [ChatMessage(role="system", content=system_prompt)]
        for msg_role, content in trimmed:
            chat_role: Literal["user", "assistant"] = (
                "user" if msg_role == "user" else "assistant"
            )
            messages.append(ChatMessage(role=chat_role, content=content))
        messages.append(ChatMessage(role="user", content=instruction))
        return messages

    def _build_result(
        self, bot_turns: list[BotTurn], *, low_talk: bool
    ) -> ExamStepResult:
        if bot_turns:
            self.last_bot_turns = list(bot_turns)
        return ExamStepResult(
            part=self.part,
            card=self.current_card_payload(),
            progress=self.current_progress(),
            bot_turns=bot_turns,
            low_talk_share_triggered=low_talk,
        )


def _format_schedule(
    slots: list[ScheduleSlot], *, free_label: str = "frei"
) -> str:
    return "; ".join(
        f"{slot.time}: {free_label if slot.free else slot.activity}" for slot in slots
    )
