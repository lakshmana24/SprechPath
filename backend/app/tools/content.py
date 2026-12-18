"""Offline content generation, blind solver verification, and Markdown review CLI.

Usage (from backend/):
    python -m app.tools.content generate <module> <set> [--teil N]
    python -m app.tools.content export-review <module> <set>
    python -m app.tools.content approve <item_id...>
    python -m app.tools.content reject <item_id> --reason "..."
    python -m app.tools.content render-audio <set_id>
    python -m app.tools.content status
"""

import argparse
import asyncio
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from app import prompts
from app.config import Settings, get_settings, resolve_repo_path
from app.hoeren_audio import synthesize_hoeren_clip
from app.providers.tts_piper import PiperTTSProvider
from app.voices import assign_hoeren_voices, hoeren_clip_id_for_teil, scan_voice_pool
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
from app.providers.base import ChatMessage, LLMProvider, ProviderError
from app.providers.groq_llm import GroqLLMRouter
from app.report import strip_json_fences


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


def _set_file_path(settings: Settings, module: ModuleName, set_id: str) -> Path:
    return resolve_repo_path(settings.content_dir) / module / f"{set_id}.json"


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
                    "options": {k: v.model_dump() for k, v in it.options.items()},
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
    # SchreibenTask: verify sample solution covers all 3 points
    return {
        "teil": teil_obj.teil,
        "id": teil_obj.id,
        "situation": teil_obj.situation,
        "content_points": teil_obj.content_points,
        "sample_solution": teil_obj.sample_solution,
    }


async def generate_module_teil(
    *,
    module: ModuleName,
    set_id: str,
    teil: int,
    llm: LLMProvider,
    settings: Settings,
) -> Any:
    """Generate one Teil with CONTENT_MODEL, run blind SOLVER_MODEL pass, and apply A2 checks."""
    prompt_map = {
        "lesen": prompts.LESEN_TEIL_PROMPTS,
        "hoeren": prompts.HOEREN_TEIL_PROMPTS,
        "schreiben": prompts.SCHREIBEN_TEIL_PROMPTS,
    }[module]
    if teil not in prompt_map:
        raise ValueError(f"Invalid teil {teil} for module {module}")

    gen_system = prompts.CONTENT_GENERATOR_SYSTEM_PROMPT.format(
        avg_words=settings.a2_max_avg_sentence_words,
        max_words=settings.a2_max_sentence_words,
    )
    gen_user = prompt_map[teil].format(set_id=set_id)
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

    a2_flags = check_a2_texts(extract_teil_texts(teil_obj), settings)

    if isinstance(teil_obj, SchreibenTask):
        word_count = len(teil_obj.sample_solution.split())
        task_flags = list(a2_flags)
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
            ChatMessage(role="system", content=prompts.CONTENT_SOLVER_SYSTEM_PROMPT),
            ChatMessage(
                role="user",
                content=prompts.CONTENT_SOLVER_USER_PROMPT.format(
                    module=module,
                    teil=teil,
                    public_payload_json=json.dumps(blind_payload, ensure_ascii=False),
                ),
            ),
        ],
        max_tokens=512,
        temperature=settings.solver_temperature,
    )
    solver_json = json.loads(strip_json_fences(solver_resp.text))
    solver_answers = solver_json.get("answers") or {}

    for item in teil_obj.items:
        item_flags = list(a2_flags)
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


async def _call_model(
    llm: LLMProvider,
    *,
    model: str,
    messages: list[ChatMessage],
    max_tokens: int,
    temperature: float,
) -> Any:
    if not isinstance(llm, GroqLLMRouter):
        return await llm.generate(
            messages,
            max_tokens=max_tokens,
            temperature=temperature,
            json_mode=True,
            raise_on_failure=True,
        )

    for attempt in range(2):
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
            if exc.status_code == 429 and attempt == 0:
                wait_s = min(max(exc.retry_after or 15.0, 5.0), 65.0)
                await asyncio.sleep(wait_s)
                continue
            return await llm.generate(
                messages,
                max_tokens=max_tokens,
                temperature=temperature,
                json_mode=True,
                raise_on_failure=True,
            )


async def generate_module_set(
    *,
    module: ModuleName,
    set_id: str,
    llm: LLMProvider,
    settings: Settings,
    teil: int | None = None,
    skip_approved: bool = True,
) -> Path:
    """Generate one Teil or full module set, run checks, and save JSON to CONTENT_DIR."""
    target_path = _set_file_path(settings, module, set_id)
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
        if skip_approved and prev is not None:
            prev_items = [prev] if isinstance(prev, SchreibenTask) else prev.items
            if prev_items and all(it.status == "approved" for it in prev_items):
                continue
        existing_parts[num] = await generate_module_teil(
            module=module, set_id=set_id, teil=num, llm=llm, settings=settings
        )

    ordered = [existing_parts[k] for k in sorted(existing_parts.keys())]
    if module == "lesen":
        merged: ModuleSet = LesenSet(set_id=set_id, teile=ordered)
    elif module == "hoeren":
        merged = HoerenSet(set_id=set_id, teile=ordered)
    else:
        merged = SchreibenSet(set_id=set_id, tasks=ordered)

    save_content_file(target_path, merged)
    return target_path


def export_review_markdown(
    module: ModuleName, set_id: str, settings: Settings
) -> Path:
    """Write a readable Markdown review sheet for a module set into EXPORTS_DIR."""
    src_path = _set_file_path(settings, module, set_id)
    if not src_path.exists():
        raise FileNotFoundError(f"Content set not found: {src_path}")

    module_set = validate_content_file(src_path, module)
    lines: list[str] = [
        f"# Review: {module.upper()} — {set_id}",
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
) -> list[str]:
    root = resolve_repo_path(settings.content_dir)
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


def collect_status_rows(settings: Settings) -> list[dict[str, Any]]:
    """Return status counts per module and set."""
    root = resolve_repo_path(settings.content_dir)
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
) -> int:
    """Pre-render and cache all multi-turn WAV clips for a Hören set."""
    mod_dir = resolve_repo_path(settings.content_dir) / "hoeren"
    target = mod_dir / f"{set_id}.json"
    if not target.is_file():
        sys.stderr.write(f"ERROR: Hören set not found at {target}\n")
        return 1

    hoeren_set = validate_content_file(target, "hoeren")
    assert isinstance(hoeren_set, HoerenSet)
    pool = scan_voice_pool(settings)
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
    """CLI entrypoint for offline content generation and review."""
    parser = argparse.ArgumentParser(prog="python -m app.tools.content")
    sub = parser.add_subparsers(dest="command", required=True)

    p_gen = sub.add_parser("generate", help="Generate draft content + blind solver check")
    p_gen.add_argument("module", choices=["lesen", "hoeren", "schreiben"])
    p_gen.add_argument("set_id")
    p_gen.add_argument("--teil", type=int, default=None)
    p_gen.add_argument(
        "--overwrite",
        action="store_true",
        help="Regenerate parts even if already approved",
    )

    p_exp = sub.add_parser("export-review", help="Export set to Markdown for review")
    p_exp.add_argument("module", choices=["lesen", "hoeren", "schreiben"])
    p_exp.add_argument("set_id")

    p_app = sub.add_parser("approve", help="Approve one or more item IDs")
    p_app.add_argument("item_ids", nargs="+")

    p_rej = sub.add_parser("reject", help="Reject an item ID with a reason")
    p_rej.add_argument("item_id")
    p_rej.add_argument("--reason", required=True)

    p_ren = sub.add_parser(
        "render-audio", help="Pre-synthesize and cache Piper WAVs for a Hören set"
    )
    p_ren.add_argument("set_id")
    p_ren.add_argument("--seed", type=int, default=0)

    sub.add_parser("status", help="Show item counts per module, set, and status")

    args = parser.parse_args(argv)
    settings = get_settings()

    if args.command == "generate":
        if not settings.groq_api_key.strip():
            sys.stderr.write("ERROR: GROQ_API_KEY is empty in .env.\n")
            return 1
        out_path = asyncio.run(
            generate_module_set(
                module=args.module,
                set_id=args.set_id,
                llm=GroqLLMRouter(settings),
                settings=settings,
                teil=args.teil,
                skip_approved=not args.overwrite,
            )
        )
        sys.stdout.write(f"Generated {out_path}\n")
        return 0

    if args.command == "export-review":
        out_path = export_review_markdown(args.module, args.set_id, settings)
        sys.stdout.write(f"Exported review Markdown to {out_path}\n")
        return 0

    if args.command == "approve":
        approved = _find_and_update_items(
            settings, args.item_ids, new_status="approved"
        )
        sys.stdout.write(f"Approved: {', '.join(approved)}\n")
        return 0

    if args.command == "reject":
        rejected = _find_and_update_items(
            settings, [args.item_id], new_status="rejected", reason=args.reason
        )
        sys.stdout.write(f"Rejected: {', '.join(rejected)}\n")
        return 0

    if args.command == "render-audio":
        return asyncio.run(_render_hoeren_set_audio(args.set_id, settings, seed=args.seed))

    rows = collect_status_rows(settings)
    if not rows:
        sys.stdout.write("No generated content sets found.\n")
        return 0
    for row in rows:
        sys.stdout.write(
            f"{row['module']}/{row['set_id']}: total={row['total']} "
            f"approved={row['approved']} machine_checked={row['machine_checked']} "
            f"needs_fix={row['needs_fix']} draft={row['draft']} rejected={row['rejected']}\n"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
