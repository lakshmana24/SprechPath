"""Offline content generation, batching, duplicate/balance checks, and review CLI.

Usage (from backend/):
    python -m app.tools.content seed-registry [--profile de-goethe-a2]
    python -m app.tools.content generate <module> <set> [--teil N] [--profile ID]
    python -m app.tools.content generate-batch --module <lesen|hoeren|schreiben|all> [--max-sets 3]
    python -m app.tools.content generate-cards --teil <1|2|3|all> [--max-items 6]
    python -m app.tools.content review-queue [--profile de-goethe-a2]
    python -m app.tools.content export-review <module> <set> [--profile ID]
    python -m app.tools.content approve <item_id...>
    python -m app.tools.content approve-set <module> <set>   # FOR USER ONLY
    python -m app.tools.content reject <item_id> --reason "..."
    python -m app.tools.content render-audio [<set_id...> | --pending]
    python -m app.tools.content status [--profile de-goethe-a2]
"""

import argparse
import asyncio
from collections import Counter
import json
from pathlib import Path
import sys
from typing import Any

from pydantic import ValidationError

from app import prompts
from app.config import Settings, get_settings, resolve_repo_path
from app.content_bank import (
    HoerenSet,
    HoerenTeil1,
    HoerenTeil2,
    HoerenTeil3,
    HoerenTeil4,
    LesenSet,
    LesenTeil4,
    LesenTeilPassage,
    ModuleName,
    ModuleSet,
    SchreibenSet,
    SchreibenTask,
    check_a2_texts,
    extract_teil_texts,
    iter_set_items,
    save_content_file,
    validate_content_file,
)
from app.content_quality import (
    DailyQuotaExceededError,
    DailyQuotaTracker,
    TopicRegistry,
    check_set_balance,
    extract_registry_entries_for_cards,
    extract_registry_entries_for_set,
    load_topic_registry,
    save_topic_registry,
)
from app.exam import CardBank, Teil1Set, Teil2Topic, Teil3Scenario
from app.hoeren_audio import synthesize_hoeren_clip
from app.profiles import ExamProfile, load_profile
from app.providers.base import ChatMessage, LLMProvider, ProviderError
from app.providers.groq_llm import GroqLLMRouter
from app.providers.tts_piper import PiperTTSProvider
from app.report import strip_json_fences
from app.voices import assign_hoeren_voices, hoeren_clip_id_for_teil, scan_voice_pool

APPROVE_REMINDER = (
    "REMINDER: Human review only — AI agents must NEVER run 'approve' or 'approve-set' "
    "or change any item status to 'approved'."
)
MAX_BATCH_SETS_CAP = 3


def _teil_schema_for(module: ModuleName, teil_num: int) -> Any:
    if module == "lesen":
        return LesenTeil4 if teil_num == 4 else LesenTeilPassage
    if module == "hoeren":
        return {1: HoerenTeil1, 2: HoerenTeil2, 3: HoerenTeil3, 4: HoerenTeil4}[
            teil_num
        ]
    return SchreibenTask


def _default_teile_for(module: ModuleName) -> list[int]:
    return [1, 2] if module == "schreiben" else [1, 2, 3, 4]


def _target_sets_for(module: ModuleName, settings: Settings) -> int:
    if module == "lesen":
        return settings.content_target_sets_lesen
    if module == "hoeren":
        return settings.content_target_sets_hoeren
    return settings.content_target_sets_schreiben


def _content_root(settings: Settings, profile: ExamProfile | None = None) -> Path:
    if profile is not None:
        return profile.resolve_content_dir()
    return resolve_repo_path(settings.content_dir)


def _registry_path(settings: Settings, profile: ExamProfile | None = None) -> Path:
    return _content_root(settings, profile) / "topic_registry.json"


def _quota_path(settings: Settings) -> Path:
    return resolve_repo_path(settings.exports_dir) / ".content_quota.json"


def _card_bank_path(settings: Settings, profile: ExamProfile | None = None) -> Path:
    if profile is not None:
        return profile.resolve_card_bank_path()
    return _content_root(settings, None) / "sprechen" / "a2_cards.json"


def _set_file_path(
    settings: Settings,
    module: ModuleName,
    set_id: str,
    *,
    profile: ExamProfile | None = None,
) -> Path:
    return _content_root(settings, profile) / module / f"{set_id}.json"


def _try_load_profile(settings: Settings, profile_id: str | None) -> ExamProfile | None:
    pid = (profile_id or settings.default_profile_id).strip()
    try:
        return load_profile(pid, settings)
    except (FileNotFoundError, ValueError, PermissionError):
        return None


def _build_blind_solver_payload(module: ModuleName, teil_obj: Any) -> dict[str, Any]:
    """Strip keys and rationales before sending a generated Teil to the blind solver."""
    if isinstance(teil_obj, LesenTeilPassage):
        return {
            "teil": teil_obj.teil,
            "title": teil_obj.title,
            "body": teil_obj.body,
            "items": [
                {"id": it.id, "prompt": it.prompt, "options": it.options}
                for it in teil_obj.items
            ],
        }
    if isinstance(teil_obj, LesenTeil4):
        return {
            "teil": 4,
            "title": teil_obj.title,
            "ads": [ad.model_dump() for ad in teil_obj.ads],
            "items": [
                {
                    "id": it.id,
                    "person_name": it.person_name,
                    "situation": it.situation,
                }
                for it in teil_obj.items
            ],
        }
    if isinstance(teil_obj, HoerenTeil1):
        return {
            "teil": 1,
            "items": [
                {
                    "id": it.id,
                    "script": [t.model_dump() for t in it.script],
                    "prompt": it.prompt,
                    "options": it.options,
                }
                for it in teil_obj.items
            ],
        }
    if isinstance(teil_obj, HoerenTeil2):
        return {
            "teil": 2,
            "title": teil_obj.title,
            "script": [t.model_dump() for t in teil_obj.script],
            "options": {k: v.model_dump() for k, v in teil_obj.options.items()},
            "items": [{"id": it.id, "prompt": it.prompt} for it in teil_obj.items],
        }
    if isinstance(teil_obj, HoerenTeil3):
        return {
            "teil": 3,
            "items": [
                {
                    "id": it.id,
                    "script": [t.model_dump() for t in it.script],
                    "prompt": it.prompt,
                    "options": {k: v.model_dump() for k, v in teil_obj.options.items()},
                }
                for it in teil_obj.items
            ],
        }
    if isinstance(teil_obj, HoerenTeil4):
        return {
            "teil": 4,
            "title": teil_obj.title,
            "script": [t.model_dump() for t in teil_obj.script],
            "items": [
                {"id": it.id, "statement": it.statement} for it in teil_obj.items
            ],
        }
    return {
        "teil": teil_obj.teil,
        "id": teil_obj.id,
        "situation": teil_obj.situation,
        "content_points": teil_obj.content_points,
        "sample_solution": teil_obj.sample_solution,
    }


async def _call_model(
    llm: LLMProvider,
    *,
    model: str,
    messages: list[ChatMessage],
    max_tokens: int,
    temperature: float,
    quota: DailyQuotaTracker | None = None,
    max_backoff_attempts: int = 3,
) -> Any:
    if quota is not None:
        quota.consume(1)

    if not isinstance(llm, GroqLLMRouter):
        return await llm.generate(
            messages,
            max_tokens=max_tokens,
            temperature=temperature,
            json_mode=True,
            raise_on_failure=True,
        )

    delay = 10.0
    for attempt in range(max_backoff_attempts):
        try:
            return await llm.generate(
                messages,
                max_tokens=max_tokens,
                temperature=temperature,
                json_mode=True,
                raise_on_failure=True,
                model_override=model,
            )
        except ProviderError as exc:
            if exc.status_code == 429 and attempt < max_backoff_attempts - 1:
                wait_s = min(max(exc.retry_after or delay, 5.0), 65.0)
                await asyncio.sleep(wait_s)
                delay *= 2.0
                if quota is not None:
                    quota.consume(1)
                continue
            if quota is not None:
                quota.consume(1)
            return await llm.generate(
                messages,
                max_tokens=max_tokens,
                temperature=temperature,
                json_mode=True,
                raise_on_failure=True,
            )


async def generate_module_teil(
    *,
    module: ModuleName,
    set_id: str,
    teil: int,
    llm: LLMProvider,
    settings: Settings,
    profile: ExamProfile | None = None,
    registry: TopicRegistry | None = None,
    quota: DailyQuotaTracker | None = None,
) -> Any:
    """Generate one Teil with CONTENT_MODEL, run blind SOLVER_MODEL pass, and apply checks."""
    pack = profile.prompts if profile is not None else None
    if pack is not None:
        prompt_map: dict[int, str] = {
            "lesen": {int(k): v for k, v in pack.lesen_teil_prompts.items()},
            "hoeren": {int(k): v for k, v in pack.hoeren_teil_prompts.items()},
            "schreiben": {int(k): v for k, v in pack.schreiben_teil_prompts.items()},
        }[module]
        avg_words = profile.language_limits.max_avg_sentence_words
        max_words = profile.language_limits.max_sentence_words
        gen_system = pack.content_generator_system_prompt.format(
            level_rules=pack.content_level_rules.format(
                avg_words=avg_words,
                max_words=max_words,
            )
        )
        solver_system = pack.content_solver_system_prompt
        solver_user_tpl = pack.content_solver_user_prompt
    else:
        prompt_map = {
            "lesen": prompts.LESEN_TEIL_PROMPTS,
            "hoeren": prompts.HOEREN_TEIL_PROMPTS,
            "schreiben": prompts.SCHREIBEN_TEIL_PROMPTS,
        }[module]
        gen_system = prompts.CONTENT_GENERATOR_SYSTEM_PROMPT.format(
            avg_words=settings.a2_max_avg_sentence_words,
            max_words=settings.a2_max_sentence_words,
        )
        solver_system = prompts.CONTENT_SOLVER_SYSTEM_PROMPT
        solver_user_tpl = prompts.CONTENT_SOLVER_USER_PROMPT

    if teil not in prompt_map:
        raise ValueError(f"Invalid teil {teil} for module {module}")

    gen_user = prompt_map[teil].format(set_id=set_id)
    if registry is not None:
        existing_titles = registry.load_titles_summary(kind=module, limit=30)
        if existing_titles:
            avoid_list = "; ".join(existing_titles)
            gen_user += (
                f"\n\nAVOID repeating or closely imitating these existing topics/titles: "
                f"{avoid_list}. Use fresh situations and new ordinary person names."
            )

    schema_cls = _teil_schema_for(module, teil)
    gen_messages = [
        ChatMessage(role="system", content=gen_system),
        ChatMessage(role="user", content=gen_user),
    ]
    teil_obj = None
    for attempt in range(2):
        gen_resp = await _call_model(
            llm,
            model=settings.content_model,
            messages=gen_messages,
            max_tokens=settings.content_max_tokens,
            temperature=settings.content_temperature,
            quota=quota,
        )
        raw_gen = strip_json_fences(gen_resp.text)
        try:
            teil_obj = schema_cls.model_validate_json(raw_gen)
            break
        except ValidationError as exc:
            if attempt == 1:
                raise
            gen_messages = [
                *gen_messages,
                ChatMessage(role="assistant", content=raw_gen),
                ChatMessage(
                    role="user",
                    content=(
                        f"Your JSON failed validation ({exc.errors()[0].get('msg')}). "
                        "Fix all missing/invalid fields and return ONLY valid JSON."
                    ),
                ),
            ]
    assert teil_obj is not None

    a2_flags = check_a2_texts(
        extract_teil_texts(teil_obj), settings, profile=profile
    )

    # Duplicate check against registry (never approves — flags as needs_fix if overlapping).
    dup_flags: list[str] = []
    if registry is not None:
        temp_set: ModuleSet
        if module == "lesen":
            temp_set = LesenSet(set_id=set_id, teile=[teil_obj])
        elif module == "hoeren":
            temp_set = HoerenSet(set_id=set_id, teile=[teil_obj])
        else:
            temp_set = SchreibenSet(set_id=set_id, tasks=[teil_obj])
        for entry in extract_registry_entries_for_set(temp_set):
            dup_flags.extend(registry.check_duplicate(entry))

    if isinstance(teil_obj, SchreibenTask):
        word_count = len(teil_obj.sample_solution.split())
        task_flags = [*a2_flags, *dup_flags]
        if not (teil_obj.word_min <= word_count <= teil_obj.word_max):
            task_flags.append(
                f"Sample solution has {word_count} words (expected {teil_obj.word_min}-{teil_obj.word_max})"
            )
        solver_resp = await _call_model(
            llm,
            model=settings.solver_model,
            messages=[
                ChatMessage(
                    role="system",
                    content=(
                        "Check if the sample_solution covers all 3 content_points in the right register. "
                        'Respond ONLY with JSON: {"answers": {"<task_id>": "ok" | "missing:<reason>"}}.'
                    ),
                ),
                ChatMessage(
                    role="user",
                    content=json.dumps(
                        _build_blind_solver_payload(module, teil_obj),
                        ensure_ascii=False,
                    ),
                ),
            ],
            max_tokens=512,
            temperature=settings.solver_temperature,
            quota=quota,
        )
        solver_data = json.loads(strip_json_fences(solver_resp.text))
        verdict = str((solver_data.get("answers") or {}).get(teil_obj.id, "")).strip()
        if verdict.lower() != "ok":
            task_flags.append(f"Solver check flagged: {verdict or 'no verdict'}")
        teil_obj.solver_answer = verdict or None
        teil_obj.flags = task_flags
        teil_obj.status = "needs_fix" if task_flags else "machine_checked"
        return teil_obj

    # Lesen / Hören blind solver verification
    blind_payload = _build_blind_solver_payload(module, teil_obj)
    solver_resp = await _call_model(
        llm,
        model=settings.solver_model,
        messages=[
            ChatMessage(role="system", content=solver_system),
            ChatMessage(
                role="user",
                content=solver_user_tpl.format(
                    module=module,
                    teil=teil,
                    public_payload_json=json.dumps(blind_payload, ensure_ascii=False),
                ),
            ),
        ],
        max_tokens=512,
        temperature=settings.solver_temperature,
        quota=quota,
    )
    solver_json = json.loads(strip_json_fences(solver_resp.text))
    solver_answers = solver_json.get("answers") or {}

    for item in teil_obj.items:
        item_flags = [*a2_flags, *dup_flags]
        solved = solver_answers.get(item.id)
        item.solver_answer = str(solved) if solved is not None else None
        if item.solver_answer is None:
            item_flags.append("Solver returned no answer for item")
        elif item.solver_answer.strip().lower() != item.answer_key.strip().lower():
            item_flags.append(
                f"Solver mismatch: key='{item.answer_key}', solver='{item.solver_answer}'"
            )
        item.flags = item_flags
        item.status = "needs_fix" if item_flags else "machine_checked"

    return teil_obj


async def generate_module_set(
    *,
    module: ModuleName,
    set_id: str,
    llm: LLMProvider,
    settings: Settings,
    teil: int | None = None,
    skip_approved: bool = True,
    skip_existing: bool = False,
    profile: ExamProfile | None = None,
    registry: TopicRegistry | None = None,
    quota: DailyQuotaTracker | None = None,
) -> Path:
    """Generate one Teil or full module set, run checks, and save JSON."""
    target_path = _set_file_path(settings, module, set_id, profile=profile)
    teile_nums = [teil] if teil is not None else _default_teile_for(module)

    existing_parts: dict[int, Any] = {}
    if target_path.exists():
        existing_set = validate_content_file(target_path, module)
        if isinstance(existing_set, SchreibenSet):
            existing_parts = {t.teil: t for t in existing_set.tasks}
        else:
            existing_parts = {t.teil: t for t in existing_set.teile}

    for num in teile_nums:
        prev = existing_parts.get(num)
        if prev is not None:
            prev_items = [prev] if isinstance(prev, SchreibenTask) else prev.items
            if skip_existing and prev_items:
                continue
            if skip_approved and prev_items and all(it.status == "approved" for it in prev_items):
                continue
        existing_parts[num] = await generate_module_teil(
            module=module,
            set_id=set_id,
            teil=num,
            llm=llm,
            settings=settings,
            profile=profile,
            registry=registry,
            quota=quota,
        )

    ordered = [existing_parts[k] for k in sorted(existing_parts.keys())]
    if module == "lesen":
        merged: ModuleSet = LesenSet(set_id=set_id, teile=ordered)
    elif module == "hoeren":
        merged = HoerenSet(set_id=set_id, teile=ordered)
    else:
        merged = SchreibenSet(set_id=set_id, tasks=ordered)

    # Set-level balance check: flag imbalances without modifying approved items.
    balance = check_set_balance(merged)
    if balance["flags"]:
        flag_note = "; ".join(balance["flags"])
        for it in iter_set_items(merged):
            if it.status != "approved" and f"Balance: {flag_note}" not in it.flags:
                it.flags = [*it.flags, f"Balance: {flag_note}"]
                if it.status == "machine_checked":
                    it.status = "needs_fix"

    save_content_file(target_path, merged)
    if registry is not None:
        for entry in extract_registry_entries_for_set(merged):
            registry.upsert(entry)
    return target_path


def seed_topic_registry(
    settings: Settings, *, profile: ExamProfile | None = None
) -> tuple[Path, int]:
    """Seed topic_registry.json from all existing sets and Sprechen cards (read-only)."""
    profile_id = profile.id if profile is not None else settings.default_profile_id
    root = _content_root(settings, profile)
    reg_path = _registry_path(settings, profile)
    registry = load_topic_registry(reg_path, profile_id=profile_id)

    for module in ("lesen", "hoeren", "schreiben"):
        mod_dir = root / module
        if not mod_dir.is_dir():
            continue
        for json_file in sorted(mod_dir.glob("*.json")):
            parsed = validate_content_file(json_file, module)
            for entry in extract_registry_entries_for_set(parsed):
                registry.upsert(entry)

    cards_path = _card_bank_path(settings, profile)
    if cards_path.is_file():
        cards_dict = json.loads(cards_path.read_text(encoding="utf-8"))
        for entry in extract_registry_entries_for_cards(cards_dict):
            registry.upsert(entry)

    save_topic_registry(reg_path, registry)
    return reg_path, len(registry.entries)


def _next_missing_set_ids(
    module: ModuleName,
    settings: Settings,
    *,
    profile: ExamProfile | None = None,
    limit: int,
) -> list[str]:
    target = _target_sets_for(module, settings)
    needed_teile = set(_default_teile_for(module))
    candidates: list[str] = []
    for num in range(1, target + 1):
        sid = f"set{num}"
        path = _set_file_path(settings, module, sid, profile=profile)
        if not path.exists():
            candidates.append(sid)
        else:
            parsed = validate_content_file(path, module)
            present_teile = (
                {t.teil for t in parsed.tasks}
                if isinstance(parsed, SchreibenSet)
                else {t.teil for t in parsed.teile}
            )
            if not needed_teile.issubset(present_teile):
                candidates.append(sid)
        if len(candidates) >= limit:
            break
    return candidates


async def generate_batch(
    *,
    module_arg: str,
    max_sets: int,
    llm: LLMProvider,
    settings: Settings,
    profile: ExamProfile | None = None,
    quota_path: Path | None = None,
) -> dict[str, Any]:
    """Generate up to max_sets (clamped <= 3) missing/incomplete sets with quota safety."""
    clamped = max(1, min(int(max_sets), MAX_BATCH_SETS_CAP))
    modules: list[ModuleName] = (
        ["lesen", "hoeren", "schreiben"]
        if module_arg == "all"
        else [module_arg]  # type: ignore[list-item]
    )
    reg_path = _registry_path(settings, profile)
    profile_id = profile.id if profile is not None else settings.default_profile_id
    registry = load_topic_registry(reg_path, profile_id=profile_id)
    quota = DailyQuotaTracker(
        quota_path or _quota_path(settings),
        budget=settings.content_daily_request_budget,
    )

    produced: list[str] = []
    stopped_reason: str | None = None

    for mod in modules:
        remaining_slots = clamped - len(produced)
        if remaining_slots <= 0:
            break
        set_ids = _next_missing_set_ids(
            mod, settings, profile=profile, limit=remaining_slots
        )
        for sid in set_ids:
            try:
                await generate_module_set(
                    module=mod,
                    set_id=sid,
                    llm=llm,
                    settings=settings,
                    skip_approved=True,
                    skip_existing=True,
                    profile=profile,
                    registry=registry,
                    quota=quota,
                )
                save_topic_registry(reg_path, registry)
                produced.append(f"{mod}/{sid}")
            except DailyQuotaExceededError as exc:
                save_topic_registry(reg_path, registry)
                stopped_reason = str(exc)
                break
        if stopped_reason:
            break

    return {
        "produced": produced,
        "quota_used_today": quota.used_today,
        "quota_budget": quota.budget,
        "quota_remaining": quota.remaining_today,
        "stopped_reason": stopped_reason,
    }


async def generate_speaking_cards(
    *,
    teil_arg: str,
    max_items: int,
    llm: LLMProvider,
    settings: Settings,
    profile: ExamProfile | None = None,
    quota_path: Path | None = None,
) -> dict[str, Any]:
    """Generate unapproved Sprechen card additions up to configured targets."""
    cards_path = _card_bank_path(settings, profile)
    raw = json.loads(cards_path.read_text(encoding="utf-8"))
    bank = CardBank.model_validate(raw)

    reg_path = _registry_path(settings, profile)
    profile_id = profile.id if profile is not None else settings.default_profile_id
    registry = load_topic_registry(reg_path, profile_id=profile_id)
    quota = DailyQuotaTracker(
        quota_path or _quota_path(settings),
        budget=settings.content_daily_request_budget,
    )

    targets = {
        "1": ("teil1_sets", settings.content_target_teil1_sets, "card_t1", Teil1Set),
        "2": ("teil2_topics", settings.content_target_teil2_topics, "card_t2", Teil2Topic),
        "3": ("teil3_scenarios", settings.content_target_teil3_scenarios, "card_t3", Teil3Scenario),
    }
    selected_keys = ["1", "2", "3"] if teil_arg == "all" else [teil_arg]
    added: list[str] = []
    remaining_cap = max(1, int(max_items))
    stopped_reason: str | None = None

    for tkey in selected_keys:
        if remaining_cap <= 0:
            break
        list_key, target_count, reg_kind, model_cls = targets[tkey]
        existing_list: list[Any] = raw.setdefault(list_key, [])
        gap = max(0, target_count - len(existing_list))
        to_make = min(gap, remaining_cap)
        if to_make == 0:
            continue

        avoid = "; ".join(registry.load_titles_summary(kind=reg_kind, limit=30))
        next_num = len(existing_list) + 1
        prompt_desc = {
            "1": (
                f"Create {to_make} original CEFR A2 Sprechen Teil 1 card set(s). "
                "Each has id (e.g. 't1_XX'), theme, user_cards (4 short German keywords), "
                "partner_cards (4 short German keywords). "
                'Return JSON: {"items": [...]}'
            ),
            "2": (
                f"Create {to_make} original CEFR A2 Sprechen Teil 2 solo topic(s). "
                "Each has id (e.g. 't2_XX'), prompt (short German topic question), "
                "keywords (3-4 short German keywords). "
                'Return JSON: {"items": [...]}'
            ),
            "3": (
                f"Create {to_make} original CEFR A2 Sprechen Teil 3 planning scenario(s). "
                "Each has id (e.g. 't3_XX'), title, situation, user_schedule (3+ slots with "
                "time, activity, free bool), partner_schedule (3+ slots sharing >=1 free time). "
                'Return JSON: {"items": [...]}'
            ),
        }[tkey]
        if avoid:
            prompt_desc += f"\nAVOID duplicating these existing topics: {avoid}."

        try:
            resp = await _call_model(
                llm,
                model=settings.content_model,
                messages=[
                    ChatMessage(
                        role="system",
                        content="Author original CEFR A2 German speaking exam cards. Respond ONLY with valid JSON.",
                    ),
                    ChatMessage(role="user", content=prompt_desc),
                ],
                max_tokens=settings.content_max_tokens,
                temperature=settings.content_temperature,
                quota=quota,
            )
            payload = json.loads(strip_json_fences(resp.text))
            for idx, item_raw in enumerate(payload.get("items", [])[:to_make]):
                item_raw["id"] = f"t{tkey}_{next_num + idx:02d}"
                parsed = model_cls.model_validate(item_raw)
                texts = (
                    [parsed.theme, *parsed.user_cards, *parsed.partner_cards]
                    if isinstance(parsed, Teil1Set)
                    else (
                        [parsed.prompt, *parsed.keywords]
                        if isinstance(parsed, Teil2Topic)
                        else [parsed.title, parsed.situation]
                    )
                )
                flags = check_a2_texts(texts, settings, profile=profile)
                temp_entries = extract_registry_entries_for_cards(
                    {list_key: [parsed.model_dump()]}
                )
                for ent in temp_entries:
                    flags.extend(registry.check_duplicate(ent))
                parsed.flags = flags
                parsed.status = "needs_fix" if flags else "machine_checked"
                existing_list.append(parsed.model_dump(mode="json", exclude_none=True))
                for ent in temp_entries:
                    registry.upsert(ent)
                added.append(parsed.id)
                remaining_cap -= 1
        except DailyQuotaExceededError as exc:
            stopped_reason = str(exc)
            break

    # Validate full bank before writing back.
    CardBank.model_validate(raw)
    cards_path.write_text(
        json.dumps(raw, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    save_topic_registry(reg_path, registry)
    _ = bank
    return {
        "added": added,
        "quota_used_today": quota.used_today,
        "quota_budget": quota.budget,
        "stopped_reason": stopped_reason,
    }


def collect_review_queue(
    settings: Settings, *, profile: ExamProfile | None = None
) -> list[dict[str, Any]]:
    """List sets and Sprechen cards awaiting human review (unapproved items)."""
    root = _content_root(settings, profile)
    queue: list[dict[str, Any]] = []

    for module in ("lesen", "hoeren", "schreiben"):
        mod_dir = root / module
        if not mod_dir.is_dir():
            continue
        for json_file in sorted(mod_dir.glob("*.json")):
            parsed = validate_content_file(json_file, module)
            items = iter_set_items(parsed)
            pending = [
                it for it in items if it.status in ("draft", "machine_checked", "needs_fix")
            ]
            if not pending:
                continue
            counts = Counter(it.status for it in pending)
            flagged = sum(1 for it in pending if it.flags)
            queue.append(
                {
                    "kind": module,
                    "set_id": parsed.set_id,
                    "pending": len(pending),
                    "machine_checked": counts["machine_checked"],
                    "needs_fix": counts["needs_fix"],
                    "draft": counts["draft"],
                    "flagged_items": flagged,
                }
            )

    cards_path = _card_bank_path(settings, profile)
    if cards_path.is_file():
        cards_dict = json.loads(cards_path.read_text(encoding="utf-8"))
        for key, label in (
            ("teil1_sets", "cards_t1"),
            ("teil2_topics", "cards_t2"),
            ("teil3_scenarios", "cards_t3"),
        ):
            pending_cards = [
                c
                for c in cards_dict.get(key, [])
                if c.get("status") in ("draft", "machine_checked", "needs_fix")
            ]
            if pending_cards:
                counts = Counter(c.get("status") for c in pending_cards)
                queue.append(
                    {
                        "kind": label,
                        "set_id": "a2_cards",
                        "pending": len(pending_cards),
                        "machine_checked": counts["machine_checked"],
                        "needs_fix": counts["needs_fix"],
                        "draft": counts["draft"],
                        "flagged_items": sum(1 for c in pending_cards if c.get("flags")),
                    }
                )
    return queue


def export_review_markdown(
    module: ModuleName,
    set_id: str,
    settings: Settings,
    *,
    profile: ExamProfile | None = None,
) -> Path:
    """Write a readable Markdown review sheet including balance, solver result, and flags."""
    src_path = _set_file_path(settings, module, set_id, profile=profile)
    if not src_path.exists():
        raise FileNotFoundError(f"Content set not found: {src_path}")

    module_set = validate_content_file(src_path, module)
    balance = check_set_balance(module_set)
    reg_path = _registry_path(settings, profile)
    profile_id = profile.id if profile is not None else settings.default_profile_id
    dup_flags: list[str] = []
    if reg_path.is_file():
        registry = load_topic_registry(reg_path, profile_id=profile_id)
        for entry in extract_registry_entries_for_set(module_set):
            dup_flags.extend(registry.check_duplicate(entry))

    lines: list[str] = [
        f"# Review: {module.upper()} — {set_id}",
        "",
        f"> {APPROVE_REMINDER}",
        "",
        "## Quality Summary",
        f"- **Balance check OK:** `{balance['ok']}`",
        f"- **Balance metrics:** `{json.dumps(balance['metrics'], ensure_ascii=False)}`",
        f"- **Balance flags:** {balance['flags'] or 'None'}",
        f"- **Duplicate flags:** {dup_flags or 'None'}",
        "",
    ]

    if isinstance(module_set, SchreibenSet):
        for task in module_set.tasks:
            lines.extend(
                [
                    f"## Teil {task.teil} — {task.task_type.upper()} ({task.address_register}, {task.word_min}–{task.word_max} words)",
                    f"- **ID:** `{task.id}` | **Status:** `{task.status}`",
                    f"- **Situation:** {task.situation}",
                    "- **Required points:**",
                    *[f"  - {pt}" for pt in task.content_points],
                    f"- **Sample solution:** {task.sample_solution}",
                    f"- **Rationale:** {task.rationale}",
                    f"- **Solver result:** `{task.solver_answer}`",
                    f"- **Flags:** {task.flags or 'None'}",
                    "",
                ]
            )
    else:
        for teil in module_set.teile:
            lines.append(f"## Teil {teil.teil}")
            lines.append("")
            if isinstance(teil, LesenTeilPassage):
                lines.append(f"**{teil.title}** ({teil.text_type})")
                lines.append("")
                lines.append(teil.body)
                lines.append("")
            elif isinstance(teil, LesenTeil4):
                lines.append(f"**{teil.title}**")
                lines.append("")
                for ad in teil.ads:
                    lines.append(f"- **Ad {ad.label} — {ad.title}:** {ad.body}")
                lines.append("")
            elif isinstance(teil, (HoerenTeil2, HoerenTeil4)):
                lines.append(f"**{teil.title}** (plays={teil.plays})")
                lines.append("")
                for turn in teil.script:
                    lines.append(f"- **{turn.speaker} ({turn.gender}):** {turn.text}")
                lines.append("")
                if isinstance(teil, HoerenTeil2):
                    for key, opt in teil.options.items():
                        lines.append(f"- Option `{key}`: {opt.icon} {opt.label}")
                    lines.append("")

            for item in teil.items:
                lines.append(f"### `{item.id}` (`{item.status}`)")
                if hasattr(item, "script"):
                    for turn in item.script:
                        lines.append(f"- **{turn.speaker} ({turn.gender}):** {turn.text}")
                if hasattr(item, "prompt"):
                    lines.append(f"- **Prompt:** {item.prompt}")
                if hasattr(item, "situation"):
                    lines.append(
                        f"- **Person:** {item.person_name} — {item.situation}"
                    )
                if hasattr(item, "statement"):
                    lines.append(f"- **Statement:** {item.statement}")
                if hasattr(item, "options"):
                    for opt_k, opt_v in item.options.items():
                        val = (
                            f"{opt_v.icon} {opt_v.label}"
                            if hasattr(opt_v, "icon")
                            else opt_v
                        )
                        lines.append(f"  - `{opt_k}`: {val}")
                lines.append(f"- **Answer key:** `{item.answer_key}`")
                lines.append(f"- **Solver answer:** `{item.solver_answer}`")
                lines.append(f"- **Rationale:** {item.rationale}")
                lines.append(f"- **Flags:** {item.flags or 'None'}")
                lines.append("")

    export_dir = resolve_repo_path(settings.exports_dir)
    export_dir.mkdir(parents=True, exist_ok=True)
    out_path = export_dir / f"{module}_{set_id}_review.md"
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path


def _find_and_update_items(
    settings: Settings,
    item_ids: list[str],
    *,
    new_status: str,
    reason: str | None = None,
    profile: ExamProfile | None = None,
) -> list[str]:
    root = _content_root(settings, profile)
    targets = set(item_ids)
    updated: list[str] = []

    for module in ("lesen", "hoeren", "schreiben"):
        mod_dir = root / module
        if not mod_dir.exists():
            continue
        for json_file in sorted(mod_dir.glob("*.json")):
            module_set = validate_content_file(json_file, module)
            changed = False
            for item in iter_set_items(module_set):
                if item.id in targets:
                    item.status = new_status
                    if reason is not None:
                        item.flags = [*item.flags, f"Rejected: {reason}"]
                    updated.append(item.id)
                    changed = True
            if changed:
                save_content_file(json_file, module_set)

    missing = targets - set(updated)
    if missing:
        raise KeyError(f"Item ID(s) not found: {', '.join(sorted(missing))}")
    return updated


def approve_set(
    settings: Settings,
    module: ModuleName,
    set_id: str,
    *,
    profile: ExamProfile | None = None,
) -> list[str]:
    """Mark all items in a single set approved (FOR HUMAN USER USE ONLY)."""
    path = _set_file_path(settings, module, set_id, profile=profile)
    if not path.is_file():
        raise FileNotFoundError(f"Content set not found: {path}")
    module_set = validate_content_file(path, module)
    ids = [it.id for it in iter_set_items(module_set)]
    for item in iter_set_items(module_set):
        item.status = "approved"
    save_content_file(path, module_set)
    return ids


def collect_status_rows(
    settings: Settings, *, profile: ExamProfile | None = None
) -> list[dict[str, Any]]:
    """Return status counts per module and set."""
    root = _content_root(settings, profile)
    rows: list[dict[str, Any]] = []
    for module in ("lesen", "hoeren", "schreiben"):
        mod_dir = root / module
        if not mod_dir.exists():
            continue
        for json_file in sorted(mod_dir.glob("*.json")):
            module_set = validate_content_file(json_file, module)
            counts = Counter(item.status for item in iter_set_items(module_set))
            rows.append(
                {
                    "module": module,
                    "set_id": module_set.set_id,
                    "total": sum(counts.values()),
                    "draft": counts["draft"],
                    "machine_checked": counts["machine_checked"],
                    "needs_fix": counts["needs_fix"],
                    "approved": counts["approved"],
                    "rejected": counts["rejected"],
                }
            )
    return rows


async def _render_hoeren_set_audio(
    set_id: str,
    settings: Settings,
    *,
    seed: int = 0,
    profile: ExamProfile | None = None,
) -> int:
    """Pre-render and cache all multi-turn WAV clips for a Hören set."""
    mod_dir = _content_root(settings, profile) / "hoeren"
    target = mod_dir / f"{set_id}.json"
    if not target.is_file():
        sys.stderr.write(f"ERROR: Hören set not found at {target}\n")
        return 1

    hoeren_set = validate_content_file(target, "hoeren")
    assert isinstance(hoeren_set, HoerenSet)
    pool = scan_voice_pool(
        settings,
        voices_config_path=profile.resolve_voices_config_path() if profile else None,
    )
    assignment = assign_hoeren_voices(hoeren_set, pool, settings, seed=seed)
    piper = PiperTTSProvider(settings, voice_pool=pool)
    if not await piper.start():
        sys.stderr.write(f"ERROR: {piper.unavailable_reason}\n")
        return 1

    try:
        clips_meta: dict[str, Any] = assignment["clips"]
        for teil in hoeren_set.teile:
            if isinstance(teil, (HoerenTeil2, HoerenTeil4)):
                cid = hoeren_clip_id_for_teil(hoeren_set.set_id, int(teil.teil), "")
                voices = clips_meta.get(cid, {}).get("speakers", {})
                wav_path, _ = await synthesize_hoeren_clip(
                    clip_id=cid,
                    turns=list(teil.script),
                    speaker_voices=voices,
                    piper=piper,
                    settings=settings,
                )
                sys.stdout.write(f"[OK] {cid} ({voices}) -> {wav_path}\n")
            else:
                for item in teil.items:
                    cid = hoeren_clip_id_for_teil(
                        hoeren_set.set_id, int(teil.teil), item.id
                    )
                    voices = clips_meta.get(cid, {}).get("speakers", {})
                    wav_path, _ = await synthesize_hoeren_clip(
                        clip_id=cid,
                        turns=list(item.script),
                        speaker_voices=voices,
                        piper=piper,
                        settings=settings,
                    )
                    sys.stdout.write(f"[OK] {cid} ({voices}) -> {wav_path}\n")
    finally:
        await piper.close()
    return 0


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for offline content generation, quality checks, and review."""
    parser = argparse.ArgumentParser(prog="python -m app.tools.content")
    sub = parser.add_subparsers(dest="command", required=True)

    def _add_profile_arg(p: argparse.ArgumentParser) -> None:
        p.add_argument("--profile", default=None, help="Exam profile ID (default: DEFAULT_PROFILE_ID)")

    p_seed = sub.add_parser("seed-registry", help="Seed topic_registry.json from existing content")
    _add_profile_arg(p_seed)

    p_gen = sub.add_parser("generate", help="Generate draft content + blind solver check")
    p_gen.add_argument("module", choices=["lesen", "hoeren", "schreiben"])
    p_gen.add_argument("set_id")
    p_gen.add_argument("--teil", type=int, default=None)
    p_gen.add_argument("--overwrite", action="store_true", help="Regenerate parts even if approved")
    _add_profile_arg(p_gen)

    p_batch = sub.add_parser(
        "generate-batch",
        help="Resumable, quota-aware batch generation (max 3 sets per run)",
    )
    p_batch.add_argument("--module", choices=["lesen", "hoeren", "schreiben", "all"], default="all")
    p_batch.add_argument("--max-sets", type=int, default=3)
    _add_profile_arg(p_batch)

    p_cards = sub.add_parser(
        "generate-cards",
        help="Generate unapproved Sprechen card additions toward targets",
    )
    p_cards.add_argument("--teil", choices=["1", "2", "3", "all"], default="all")
    p_cards.add_argument("--max-items", type=int, default=6)
    _add_profile_arg(p_cards)

    p_rq = sub.add_parser("review-queue", help="List sets and cards waiting for human review")
    _add_profile_arg(p_rq)

    p_exp = sub.add_parser("export-review", help="Export set to Markdown for review")
    p_exp.add_argument("module", choices=["lesen", "hoeren", "schreiben"])
    p_exp.add_argument("set_id")
    _add_profile_arg(p_exp)

    p_app = sub.add_parser("approve", help="Approve one or more item IDs (USER ONLY)")
    p_app.add_argument("item_ids", nargs="+")
    _add_profile_arg(p_app)

    p_appset = sub.add_parser("approve-set", help="Approve all items in one set (USER ONLY)")
    p_appset.add_argument("module", choices=["lesen", "hoeren", "schreiben"])
    p_appset.add_argument("set_id")
    _add_profile_arg(p_appset)

    p_rej = sub.add_parser("reject", help="Reject an item ID with a reason")
    p_rej.add_argument("item_id")
    p_rej.add_argument("--reason", required=True)
    _add_profile_arg(p_rej)

    p_ren = sub.add_parser(
        "render-audio", help="Pre-synthesize and cache Piper WAVs for Hören set(s)"
    )
    p_ren.add_argument("set_ids", nargs="*")
    p_ren.add_argument("--pending", action="store_true", help="Render all unapproved Hören sets")
    p_ren.add_argument("--seed", type=int, default=0)
    _add_profile_arg(p_ren)

    p_stat = sub.add_parser("status", help="Show item counts per module, set, and targets")
    _add_profile_arg(p_stat)

    args = parser.parse_args(argv)
    settings = get_settings()
    profile = _try_load_profile(settings, args.profile)

    if args.command == "seed-registry":
        reg_path, count = seed_topic_registry(settings, profile=profile)
        sys.stdout.write(f"Seeded {count} entries into {reg_path}\n")
        return 0

    if args.command == "generate":
        if not settings.groq_api_key.strip():
            sys.stderr.write("ERROR: GROQ_API_KEY is empty in .env.\n")
            return 1
        reg_path = _registry_path(settings, profile)
        registry = load_topic_registry(
            reg_path,
            profile_id=profile.id if profile else settings.default_profile_id,
        )
        quota = DailyQuotaTracker(
            _quota_path(settings), budget=settings.content_daily_request_budget
        )
        out_path = asyncio.run(
            generate_module_set(
                module=args.module,
                set_id=args.set_id,
                llm=GroqLLMRouter(settings),
                settings=settings,
                teil=args.teil,
                skip_approved=not args.overwrite,
                profile=profile,
                registry=registry,
                quota=quota,
            )
        )
        save_topic_registry(reg_path, registry)
        sys.stdout.write(
            f"Generated {out_path} (quota today: {quota.used_today}/{quota.budget})\n"
        )
        return 0

    if args.command == "generate-batch":
        if not settings.groq_api_key.strip():
            sys.stderr.write("ERROR: GROQ_API_KEY is empty in .env.\n")
            return 1
        res = asyncio.run(
            generate_batch(
                module_arg=args.module,
                max_sets=args.max_sets,
                llm=GroqLLMRouter(settings),
                settings=settings,
                profile=profile,
            )
        )
        sys.stdout.write(
            f"Batch produced: {', '.join(res['produced']) or 'none'}\n"
            f"Quota today: {res['quota_used_today']}/{res['quota_budget']} "
            f"(remaining: {res['quota_remaining']})\n"
        )
        if res["stopped_reason"]:
            sys.stdout.write(f"Stopped early: {res['stopped_reason']}\n")
        return 0

    if args.command == "generate-cards":
        if not settings.groq_api_key.strip():
            sys.stderr.write("ERROR: GROQ_API_KEY is empty in .env.\n")
            return 1
        res = asyncio.run(
            generate_speaking_cards(
                teil_arg=args.teil,
                max_items=args.max_items,
                llm=GroqLLMRouter(settings),
                settings=settings,
                profile=profile,
            )
        )
        sys.stdout.write(
            f"Added Sprechen cards (unapproved): {', '.join(res['added']) or 'none'}\n"
            f"Quota today: {res['quota_used_today']}/{res['quota_budget']}\n"
        )
        if res["stopped_reason"]:
            sys.stdout.write(f"Stopped early: {res['stopped_reason']}\n")
        return 0

    if args.command == "review-queue":
        queue = collect_review_queue(settings, profile=profile)
        if not queue:
            sys.stdout.write("Review queue is empty — no unapproved items waiting.\n")
            return 0
        for row in queue:
            sys.stdout.write(
                f"{row['kind']}/{row['set_id']}: pending={row['pending']} "
                f"(machine_checked={row['machine_checked']}, needs_fix={row['needs_fix']}, "
                f"draft={row['draft']}, flagged={row['flagged_items']})\n"
            )
        return 0

    if args.command == "export-review":
        out_path = export_review_markdown(
            args.module, args.set_id, settings, profile=profile
        )
        sys.stdout.write(f"Exported review Markdown to {out_path}\n")
        return 0

    if args.command == "approve":
        sys.stdout.write(f"{APPROVE_REMINDER}\n")
        approved = _find_and_update_items(
            settings, args.item_ids, new_status="approved", profile=profile
        )
        sys.stdout.write(f"Approved: {', '.join(approved)}\n")
        return 0

    if args.command == "approve-set":
        sys.stdout.write(f"{APPROVE_REMINDER}\n")
        approved = approve_set(
            settings, args.module, args.set_id, profile=profile
        )
        sys.stdout.write(
            f"Approved set {args.module}/{args.set_id} ({len(approved)} items)\n"
        )
        return 0

    if args.command == "reject":
        rejected = _find_and_update_items(
            settings,
            [args.item_id],
            new_status="rejected",
            reason=args.reason,
            profile=profile,
        )
        sys.stdout.write(f"Rejected: {', '.join(rejected)}\n")
        return 0

    if args.command == "render-audio":
        target_sets = list(args.set_ids)
        if args.pending:
            for row in collect_review_queue(settings, profile=profile):
                if row["kind"] == "hoeren" and row["set_id"] not in target_sets:
                    target_sets.append(row["set_id"])
        if not target_sets:
            sys.stdout.write("No Hören sets specified or pending.\n")
            return 0
        for sid in target_sets:
            rc = asyncio.run(
                _render_hoeren_set_audio(sid, settings, seed=args.seed, profile=profile)
            )
            if rc != 0:
                return rc
        return 0

    rows = collect_status_rows(settings, profile=profile)
    for row in rows:
        sys.stdout.write(
            f"{row['module']}/{row['set_id']}: total={row['total']} "
            f"approved={row['approved']} machine_checked={row['machine_checked']} "
            f"needs_fix={row['needs_fix']} draft={row['draft']} rejected={row['rejected']}\n"
        )
    by_mod = Counter(row["module"] for row in rows)
    sys.stdout.write(
        f"Targets: lesen={by_mod['lesen']}/{settings.content_target_sets_lesen}, "
        f"hoeren={by_mod['hoeren']}/{settings.content_target_sets_hoeren}, "
        f"schreiben={by_mod['schreiben']}/{settings.content_target_sets_schreiben}\n"
    )
    cards_path = _card_bank_path(settings, profile)
    if cards_path.is_file():
        cards_dict = json.loads(cards_path.read_text(encoding="utf-8"))
        sys.stdout.write(
            f"Sprechen cards: teil1={len(cards_dict.get('teil1_sets', []))}/{settings.content_target_teil1_sets}, "
            f"teil2={len(cards_dict.get('teil2_topics', []))}/{settings.content_target_teil2_topics}, "
            f"teil3={len(cards_dict.get('teil3_scenarios', []))}/{settings.content_target_teil3_scenarios}\n"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
