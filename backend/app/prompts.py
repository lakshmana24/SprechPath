"""Thin loader over profile prompt packs (no exam prompts hardcoded in Python)."""

import json
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.profiles import ProfilePromptPack

_DEFAULT_PROMPTS_PATH = (
    Path(__file__).resolve().parents[1]
    / "content"
    / "profiles"
    / "de-goethe-a2"
    / "prompts.json"
)


def _load_default_prompts_dict() -> dict:
    return json.loads(_DEFAULT_PROMPTS_PATH.read_text(encoding="utf-8"))


def _get_default_pack() -> "ProfilePromptPack":
    from app.profiles import ProfilePromptPack

    return ProfilePromptPack.model_validate(_load_default_prompts_dict())


_DEFAULT_PACK = _load_default_prompts_dict()

COMMON_SAFETY_AND_A2_RULES: str = _DEFAULT_PACK["common_safety_and_level_rules"]
EXAMINER_SYSTEM_PROMPT: str = _DEFAULT_PACK["examiner_system_prompt"].format(
    max_words="{max_words}", common_rules=COMMON_SAFETY_AND_A2_RULES
)
PARTNER_SYSTEM_PROMPT: str = _DEFAULT_PACK["partner_system_prompt"].format(
    max_words="{max_words}", common_rules=COMMON_SAFETY_AND_A2_RULES
)


def build_examiner_system_prompt(
    *,
    gender: str,
    name: str,
    max_words: int,
    pack: "ProfilePromptPack | None" = None,
) -> str:
    """Build the examiner system prompt matching assigned voice gender and name."""
    active_pack = pack or _get_default_pack()
    return active_pack.format_examiner_system_prompt(
        gender=gender, name=name, max_words=max_words
    )


def build_partner_system_prompt(
    *,
    gender: str,
    name: str,
    max_words: int,
    pack: "ProfilePromptPack | None" = None,
) -> str:
    """Build the partner system prompt matching assigned voice gender and persona name."""
    active_pack = pack or _get_default_pack()
    return active_pack.format_partner_system_prompt(
        gender=gender, name=name, max_words=max_words
    )


def format_examiner_intro(
    *,
    gender: str,
    name: str,
    pack: "ProfilePromptPack | None" = None,
) -> str:
    """Format the examiner intro label consistent with the assigned voice gender."""
    active_pack = pack or _get_default_pack()
    return active_pack.format_examiner_intro(gender=gender, name=name)


INTRO_OPENING_PROMPT: str = _DEFAULT_PACK["intro_opening_prompt"]
INTRO_TRANSITION_TO_TEIL1_PROMPT: str = _DEFAULT_PACK[
    "intro_transition_to_teil1_prompt"
]
TEIL1_ANSWER_AND_ASK_PROMPT: str = _DEFAULT_PACK["teil1_answer_and_ask_prompt"]
TEIL1_ACK_AND_INVITE_NEXT_PROMPT: str = _DEFAULT_PACK[
    "teil1_ack_and_invite_next_prompt"
]
TEIL1_FINISH_TO_TEIL2_PROMPT: str = _DEFAULT_PACK["teil1_finish_to_teil2_prompt"]
TEIL2_FOLLOWUP_PROMPT: str = _DEFAULT_PACK["teil2_followup_prompt"]
TEIL2_FINISH_TO_TEIL3_PROMPT: str = _DEFAULT_PACK["teil2_finish_to_teil3_prompt"]
TEIL3_OPENING_PROPOSAL_PROMPT: str = _DEFAULT_PACK["teil3_opening_proposal_prompt"]
TEIL3_RESPOND_PROMPT: str = _DEFAULT_PACK["teil3_respond_prompt"]
TEIL3_FINISH_PROMPT: str = _DEFAULT_PACK["teil3_finish_prompt"]
LOW_TALK_SHARE_NUDGE: str = _DEFAULT_PACK["low_talk_share_nudge"]
BREVITY_RETRY_INSTRUCTION: str = _DEFAULT_PACK["brevity_retry_instruction"]
USER_UTTERANCE_WRAPPER: str = _DEFAULT_PACK["user_utterance_wrapper"]

REPORT_SYSTEM_PROMPT: str = _DEFAULT_PACK["report_system_prompt"]
REPORT_USER_PROMPT: str = _DEFAULT_PACK["report_user_prompt"]
REPORT_RETRY_PROMPT: str = _DEFAULT_PACK["report_retry_prompt"]

CONTENT_A2_RULES: str = _DEFAULT_PACK["content_level_rules"]
CONTENT_GENERATOR_SYSTEM_PROMPT: str = _DEFAULT_PACK[
    "content_generator_system_prompt"
].format(level_rules=CONTENT_A2_RULES)

LESEN_TEIL_PROMPTS: dict[int, str] = {
    int(k): v for k, v in _DEFAULT_PACK["lesen_teil_prompts"].items()
}
HOEREN_TEIL_PROMPTS: dict[int, str] = {
    int(k): v for k, v in _DEFAULT_PACK["hoeren_teil_prompts"].items()
}
SCHREIBEN_TEIL_PROMPTS: dict[int, str] = {
    int(k): v for k, v in _DEFAULT_PACK["schreiben_teil_prompts"].items()
}

CONTENT_SOLVER_SYSTEM_PROMPT: str = _DEFAULT_PACK["content_solver_system_prompt"]
CONTENT_SOLVER_USER_PROMPT: str = _DEFAULT_PACK["content_solver_user_prompt"]

SCHREIBEN_EVAL_SYSTEM_PROMPT: str = _DEFAULT_PACK["schreiben_eval_system_prompt"]
SCHREIBEN_EVAL_USER_PROMPT: str = _DEFAULT_PACK["schreiben_eval_user_prompt"]
SCHREIBEN_EVAL_RETRY_PROMPT: str = _DEFAULT_PACK["schreiben_eval_retry_prompt"]
