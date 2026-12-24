"""Pydantic schemas, A2 readability/grammar checks, and approval-gated loader for Lesen, Hören, and Schreiben."""

import json
import re
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Any, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.config import Settings, resolve_repo_path

if TYPE_CHECKING:
    from app.profiles import ExamProfile

ModuleName = Literal["lesen", "hoeren", "schreiben"]
ItemStatus = Literal["draft", "machine_checked", "needs_fix", "approved", "rejected"]

_SENTENCE_SPLIT_RE = re.compile(r"[.!?]+")
_DEFAULT_EXPECTED_COUNTS: dict[ModuleName, int] = {
    "lesen": 20,
    "hoeren": 20,
    "schreiben": 2,
}


class LesenChoiceItem(BaseModel):
    """Single multiple-choice (a/b/c) Lesen item for Teile 1–3."""

    id: str = Field(min_length=1)
    set_id: str = Field(min_length=1)
    teil: Literal[1, 2, 3]
    prompt: str = Field(min_length=1)
    options: dict[Literal["a", "b", "c"], str]
    answer_key: Literal["a", "b", "c"]
    rationale: str = Field(min_length=1)
    status: ItemStatus = "draft"
    solver_answer: str | None = None
    flags: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validate_options(self) -> "LesenChoiceItem":
        if set(self.options.keys()) != {"a", "b", "c"} or any(
            not v.strip() for v in self.options.values()
        ):
            raise ValueError(f"{self.id}: options must have non-empty a, b, c")
        return self


class LesenTeilPassage(BaseModel):
    """Lesen Teil 1 (newspaper), Teil 2 (notice), or Teil 3 (private email) with 5 items."""

    teil: Literal[1, 2, 3]
    title: str = Field(min_length=1)
    text_type: str = Field(min_length=1)
    body: str = Field(min_length=1)
    items: list[LesenChoiceItem] = Field(min_length=1, max_length=5)

    @model_validator(mode="after")
    def _validate_item_teil(self) -> "LesenTeilPassage":
        for item in self.items:
            if item.teil != self.teil:
                raise ValueError(f"{item.id}: item teil {item.teil} != {self.teil}")
        return self


class LesenAd(BaseModel):
    """Single short advertisement in Lesen Teil 4."""

    label: Literal["a", "b", "c", "d", "e", "f"]
    title: str = Field(min_length=1)
    body: str = Field(min_length=1)


class LesenMatchItem(BaseModel):
    """Single person-need matching item in Lesen Teil 4 (a–f or X)."""

    id: str = Field(min_length=1)
    set_id: str = Field(min_length=1)
    teil: Literal[4] = 4
    person_name: str = Field(min_length=1)
    situation: str = Field(min_length=1)
    answer_key: Literal["a", "b", "c", "d", "e", "f", "X"]
    rationale: str = Field(min_length=1)
    status: ItemStatus = "draft"
    solver_answer: str | None = None
    flags: list[str] = Field(default_factory=list)


class LesenTeil4(BaseModel):
    """Lesen Teil 4: 6 ads (a–f) matched to 5 people (+ X = no match, each ad <= once)."""

    teil: Literal[4] = 4
    title: str = Field(min_length=1)
    ads: list[LesenAd] = Field(min_length=6, max_length=6)
    items: list[LesenMatchItem] = Field(min_length=1, max_length=5)

    @model_validator(mode="after")
    def _validate_ads_and_keys(self) -> "LesenTeil4":
        labels = [ad.label for ad in self.ads]
        if set(labels) != {"a", "b", "c", "d", "e", "f"}:
            raise ValueError("Lesen Teil 4 must contain unique ad labels a..f")
        used_ads = [item.answer_key for item in self.items if item.answer_key != "X"]
        if len(used_ads) != len(set(used_ads)):
            raise ValueError("Lesen Teil 4 answer_key cannot reuse the same ad letter")
        return self


LesenTeil = Annotated[
    Union[LesenTeilPassage, LesenTeil4], Field(discriminator="teil")
]


class LesenSet(BaseModel):
    """Complete or partial Lesen module set."""

    module: Literal["lesen"] = "lesen"
    set_id: str = Field(min_length=1)
    teile: list[LesenTeil] = Field(min_length=1, max_length=4)

    @model_validator(mode="after")
    def _validate_unique_teile_and_ids(self) -> "LesenSet":
        teil_nums = [t.teil for t in self.teile]
        if len(teil_nums) != len(set(teil_nums)):
            raise ValueError(f"{self.set_id}: duplicate teil numbers in LesenSet")
        ids = [item.id for teil in self.teile for item in teil.items]
        if len(ids) != len(set(ids)):
            raise ValueError(f"{self.set_id}: duplicate item IDs in LesenSet")
        return self


class ScriptTurn(BaseModel):
    """Single spoken line in a Hören audio script."""

    speaker: str = Field(min_length=1)
    gender: Literal["male", "female", "unknown"]
    text: str = Field(min_length=1)


class HoerenIconOption(BaseModel):
    """Icon/emoji + short text label option for Hören Teile 2 and 3."""

    icon: str = Field(min_length=1)
    label: str = Field(min_length=1)


class HoerenTeil1Item(BaseModel):
    """One short announcement/message played twice with a/b/c choice."""

    id: str = Field(min_length=1)
    set_id: str = Field(min_length=1)
    teil: Literal[1] = 1
    plays: Literal[2] = 2
    script: list[ScriptTurn] = Field(min_length=1)
    prompt: str = Field(min_length=1)
    options: dict[Literal["a", "b", "c"], str]
    answer_key: Literal["a", "b", "c"]
    rationale: str = Field(min_length=1)
    status: ItemStatus = "draft"
    solver_answer: str | None = None
    flags: list[str] = Field(default_factory=list)


class HoerenTeil1(BaseModel):
    """Hören Teil 1: 5 short announcements/messages."""

    teil: Literal[1] = 1
    items: list[HoerenTeil1Item] = Field(min_length=1, max_length=5)


class HoerenTeil2Item(BaseModel):
    """One item in Hören Teil 2 matched to 9 icon+label options a–i."""

    id: str = Field(min_length=1)
    set_id: str = Field(min_length=1)
    teil: Literal[2] = 2
    prompt: str = Field(min_length=1)
    answer_key: Literal["a", "b", "c", "d", "e", "f", "g", "h", "i"]
    rationale: str = Field(min_length=1)
    status: ItemStatus = "draft"
    solver_answer: str | None = None
    flags: list[str] = Field(default_factory=list)


class HoerenTeil2(BaseModel):
    """Hören Teil 2: one longer dialogue played once with 5 items matched to a–i."""

    teil: Literal[2] = 2
    plays: Literal[1] = 1
    title: str = Field(min_length=1)
    script: list[ScriptTurn] = Field(min_length=2)
    options: dict[
        Literal["a", "b", "c", "d", "e", "f", "g", "h", "i"], HoerenIconOption
    ]
    items: list[HoerenTeil2Item] = Field(min_length=1, max_length=5)

    @model_validator(mode="after")
    def _validate_options_and_keys(self) -> "HoerenTeil2":
        if set(self.options.keys()) != {"a", "b", "c", "d", "e", "f", "g", "h", "i"}:
            raise ValueError("Hören Teil 2 must define options a..i")
        keys = [item.answer_key for item in self.items]
        if len(keys) != len(set(keys)):
            raise ValueError("Hören Teil 2 answer_key values must be unique")
        return self


class HoerenTeil3Item(BaseModel):
    """One short conversation played once with 3 icon+label options."""

    id: str = Field(min_length=1)
    set_id: str = Field(min_length=1)
    teil: Literal[3] = 3
    plays: Literal[1] = 1
    script: list[ScriptTurn] = Field(min_length=2)
    prompt: str = Field(min_length=1)
    options: dict[Literal["a", "b", "c"], HoerenIconOption]
    answer_key: Literal["a", "b", "c"]
    rationale: str = Field(min_length=1)
    status: ItemStatus = "draft"
    solver_answer: str | None = None
    flags: list[str] = Field(default_factory=list)


class HoerenTeil3(BaseModel):
    """Hören Teil 3: 5 short conversations played once."""

    teil: Literal[3] = 3
    items: list[HoerenTeil3Item] = Field(min_length=1, max_length=5)


class HoerenTeil4Item(BaseModel):
    """One statement in Hören Teil 4 rated richtig or falsch."""

    id: str = Field(min_length=1)
    set_id: str = Field(min_length=1)
    teil: Literal[4] = 4
    statement: str = Field(min_length=1)
    answer_key: Literal["richtig", "falsch"]
    rationale: str = Field(min_length=1)
    status: ItemStatus = "draft"
    solver_answer: str | None = None
    flags: list[str] = Field(default_factory=list)


class HoerenTeil4(BaseModel):
    """Hören Teil 4: one radio interview played twice with 5 richtig/falsch statements."""

    teil: Literal[4] = 4
    plays: Literal[2] = 2
    title: str = Field(min_length=1)
    script: list[ScriptTurn] = Field(min_length=2)
    items: list[HoerenTeil4Item] = Field(min_length=1, max_length=5)


HoerenTeil = Annotated[
    Union[HoerenTeil1, HoerenTeil2, HoerenTeil3, HoerenTeil4],
    Field(discriminator="teil"),
]


class HoerenSet(BaseModel):
    """Complete or partial Hören module set."""

    module: Literal["hoeren"] = "hoeren"
    set_id: str = Field(min_length=1)
    teile: list[HoerenTeil] = Field(min_length=1, max_length=4)

    @model_validator(mode="after")
    def _validate_unique_teile_and_ids(self) -> "HoerenSet":
        teil_nums = [t.teil for t in self.teile]
        if len(teil_nums) != len(set(teil_nums)):
            raise ValueError(f"{self.set_id}: duplicate teil numbers in HoerenSet")
        ids = [item.id for teil in self.teile for item in teil.items]
        if len(ids) != len(set(ids)):
            raise ValueError(f"{self.set_id}: duplicate item IDs in HoerenSet")
        return self


class SchreibenTask(BaseModel):
    """One Schreiben task (Teil 1 informal SMS 20–30w, or Teil 2 semi-formal email 30–40w)."""

    model_config = ConfigDict(populate_by_name=True)

    id: str = Field(min_length=1)
    set_id: str = Field(min_length=1)
    teil: Literal[1, 2]
    task_type: Literal["sms", "email"]
    address_register: Literal["du", "Sie"] = Field(alias="register")
    word_min: int
    word_max: int
    situation: str = Field(min_length=1)
    content_points: list[str] = Field(min_length=3, max_length=3)
    sample_solution: str = Field(min_length=1)
    rationale: str = Field(min_length=1)
    status: ItemStatus = "draft"
    solver_answer: str | None = None
    flags: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validate_task_constraints(self) -> "SchreibenTask":
        if self.teil == 1:
            if (
                self.task_type,
                self.address_register,
                self.word_min,
                self.word_max,
            ) != (
                "sms",
                "du",
                20,
                30,
            ):
                raise ValueError(
                    f"{self.id}: Schreiben Teil 1 must be sms / du / 20-30 words"
                )
        else:
            if (
                self.task_type,
                self.address_register,
                self.word_min,
                self.word_max,
            ) != (
                "email",
                "Sie",
                30,
                40,
            ):
                raise ValueError(
                    f"{self.id}: Schreiben Teil 2 must be email / Sie / 30-40 words"
                )
        if any(not pt.strip() for pt in self.content_points):
            raise ValueError(f"{self.id}: content_points cannot be blank")
        return self


class SchreibenSet(BaseModel):
    """Complete or partial Schreiben module set."""

    module: Literal["schreiben"] = "schreiben"
    set_id: str = Field(min_length=1)
    tasks: list[SchreibenTask] = Field(min_length=1, max_length=2)

    @model_validator(mode="after")
    def _validate_unique_teile(self) -> "SchreibenSet":
        teile = [t.teil for t in self.tasks]
        if len(teile) != len(set(teile)):
            raise ValueError(f"{self.set_id}: duplicate teil numbers in SchreibenSet")
        return self


ModuleSet = LesenSet | HoerenSet | SchreibenSet


def iter_set_items(module_set: ModuleSet) -> list[Any]:
    """Return every item/task object inside a ModuleSet."""
    if isinstance(module_set, SchreibenSet):
        return list(module_set.tasks)
    return [item for teil in module_set.teile for item in teil.items]


def _resolve_content_root(
    settings: Settings, profile: "ExamProfile | None" = None
) -> Path:
    if profile is not None:
        return profile.resolve_content_dir()
    return resolve_repo_path(settings.content_dir)


def _expected_count_for(
    module: ModuleName, profile: "ExamProfile | None" = None
) -> int:
    if profile is not None and module in profile.modules:
        return profile.expected_items_for(module)
    return _DEFAULT_EXPECTED_COUNTS[module]


def check_a2_texts(
    texts: list[str],
    settings: Settings,
    *,
    profile: "ExamProfile | None" = None,
) -> list[str]:
    """Validate texts against configured level sentence limits and banned structures."""
    max_avg = (
        profile.language_limits.max_avg_sentence_words
        if profile is not None
        else settings.a2_max_avg_sentence_words
    )
    max_sent = (
        profile.language_limits.max_sentence_words
        if profile is not None
        else settings.a2_max_sentence_words
    )
    banned_patterns = (
        profile.language_limits.banned_patterns
        if profile is not None
        else settings.a2_banned_patterns
    )
    flags: list[str] = []
    sentences: list[str] = []
    for block in texts:
        for seg in _SENTENCE_SPLIT_RE.split(block):
            cleaned = seg.strip()
            if cleaned:
                sentences.append(cleaned)

    if sentences:
        lengths = [len(s.split()) for s in sentences]
        avg_words = sum(lengths) / len(lengths)
        max_words = max(lengths)
        if avg_words > max_avg:
            flags.append(
                f"Average sentence length {avg_words:.1f} exceeds {max_avg}"
            )
        if max_words > max_sent:
            flags.append(
                f"Sentence with {max_words} words exceeds hard max {max_sent}"
            )

    joined = "\n".join(texts)
    for pattern in banned_patterns:
        match = re.search(pattern, joined, flags=re.IGNORECASE)
        if match:
            flags.append(
                f"Banned A2 structure matched '{match.group(0)}' (rule: {pattern})"
            )
    return flags


def extract_teil_texts(teil_or_task: Any) -> list[str]:
    """Collect German prose/question strings from a Lesen Teil, Hören Teil, or Schreiben task."""
    if isinstance(teil_or_task, LesenTeilPassage):
        texts = [teil_or_task.title, teil_or_task.body]
        for item in teil_or_task.items:
            texts.append(item.prompt)
            texts.extend(item.options.values())
        return texts
    if isinstance(teil_or_task, LesenTeil4):
        texts = [teil_or_task.title]
        for ad in teil_or_task.ads:
            texts.extend([ad.title, ad.body])
        for item in teil_or_task.items:
            texts.append(item.situation)
        return texts
    if isinstance(teil_or_task, HoerenTeil1):
        texts: list[str] = []
        for item in teil_or_task.items:
            texts.extend(turn.text for turn in item.script)
            texts.append(item.prompt)
            texts.extend(item.options.values())
        return texts
    if isinstance(teil_or_task, HoerenTeil2):
        texts = [teil_or_task.title]
        texts.extend(turn.text for turn in teil_or_task.script)
        texts.extend(opt.label for opt in teil_or_task.options.values())
        texts.extend(item.prompt for item in teil_or_task.items)
        return texts
    if isinstance(teil_or_task, HoerenTeil3):
        texts = []
        for item in teil_or_task.items:
            texts.extend(turn.text for turn in item.script)
            texts.append(item.prompt)
            texts.extend(opt.label for opt in item.options.values())
        return texts
    if isinstance(teil_or_task, HoerenTeil4):
        texts = [teil_or_task.title]
        texts.extend(turn.text for turn in teil_or_task.script)
        texts.extend(item.statement for item in teil_or_task.items)
        return texts
    if isinstance(teil_or_task, SchreibenTask):
        return [
            teil_or_task.situation,
            *teil_or_task.content_points,
            teil_or_task.sample_solution,
        ]
    return []


def validate_content_file(path: Path, module: ModuleName) -> ModuleSet:
    """Parse and validate a single module set JSON file."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    if module == "lesen":
        return LesenSet.model_validate(raw)
    if module == "hoeren":
        return HoerenSet.model_validate(raw)
    return SchreibenSet.model_validate(raw)


def save_content_file(path: Path, module_set: ModuleSet) -> None:
    """Persist a ModuleSet cleanly formatted to JSON."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            module_set.model_dump(mode="json", by_alias=True),
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )


def load_module_set(
    module: ModuleName,
    set_id: str,
    settings: Settings,
    *,
    profile: "ExamProfile | None" = None,
) -> ModuleSet:
    """Load a module set, enforcing the approval gate unless ALLOW_UNAPPROVED_CONTENT=true."""
    base_dir = _resolve_content_root(settings, profile) / module
    file_path = base_dir / f"{set_id}.json"
    if not file_path.exists():
        raise FileNotFoundError(f"Content set not found: {module}/{set_id}")

    parsed = validate_content_file(file_path, module)
    if settings.allow_unapproved_content:
        return parsed

    if isinstance(parsed, SchreibenSet):
        approved_tasks = [t for t in parsed.tasks if t.status == "approved"]
        if not approved_tasks:
            raise PermissionError(
                f"No approved tasks in {module}/{set_id}; approve content before serving."
            )
        return SchreibenSet(set_id=parsed.set_id, tasks=approved_tasks)

    approved_teile: list[Any] = []
    for teil in parsed.teile:
        approved_items = [it for it in teil.items if it.status == "approved"]
        if approved_items:
            approved_teile.append(teil.model_copy(update={"items": approved_items}))

    if not approved_teile:
        raise PermissionError(
            f"No approved items in {module}/{set_id}; approve content before serving."
        )
    if isinstance(parsed, LesenSet):
        return LesenSet(set_id=parsed.set_id, teile=approved_teile)
    return HoerenSet(set_id=parsed.set_id, teile=approved_teile)


def to_public_payload(module_set: ModuleSet) -> dict[str, Any]:
    """Serialize a ModuleSet for clients with all answer keys, rationales, and scripts stripped."""
    if isinstance(module_set, SchreibenSet):
        return {
            "module": "schreiben",
            "set_id": module_set.set_id,
            "tasks": [
                {
                    "id": t.id,
                    "set_id": t.set_id,
                    "teil": t.teil,
                    "task_type": t.task_type,
                    "register": t.address_register,
                    "word_min": t.word_min,
                    "word_max": t.word_max,
                    "situation": t.situation,
                    "content_points": t.content_points,
                }
                for t in module_set.tasks
            ],
        }

    if isinstance(module_set, LesenSet):
        public_teile: list[dict[str, Any]] = []
        for teil in module_set.teile:
            if isinstance(teil, LesenTeilPassage):
                public_teile.append(
                    {
                        "teil": teil.teil,
                        "title": teil.title,
                        "text_type": teil.text_type,
                        "body": teil.body,
                        "items": [
                            {
                                "id": it.id,
                                "teil": it.teil,
                                "prompt": it.prompt,
                                "options": it.options,
                            }
                            for it in teil.items
                        ],
                    }
                )
            else:
                public_teile.append(
                    {
                        "teil": teil.teil,
                        "title": teil.title,
                        "ads": [ad.model_dump() for ad in teil.ads],
                        "items": [
                            {
                                "id": it.id,
                                "teil": it.teil,
                                "person_name": it.person_name,
                                "situation": it.situation,
                            }
                            for it in teil.items
                        ],
                    }
                )
        return {"module": "lesen", "set_id": module_set.set_id, "teile": public_teile}

    # HoerenSet: strip answer_key, rationale, solver_answer, flags, and audio script
    public_hoeren_teile: list[dict[str, Any]] = []
    for teil in module_set.teile:
        if isinstance(teil, HoerenTeil1):
            public_hoeren_teile.append(
                {
                    "teil": 1,
                    "items": [
                        {
                            "id": it.id,
                            "teil": 1,
                            "plays": it.plays,
                            "prompt": it.prompt,
                            "options": it.options,
                        }
                        for it in teil.items
                    ],
                }
            )
        elif isinstance(teil, HoerenTeil2):
            public_hoeren_teile.append(
                {
                    "teil": 2,
                    "plays": teil.plays,
                    "title": teil.title,
                    "options": {
                        k: v.model_dump() for k, v in teil.options.items()
                    },
                    "items": [
                        {"id": it.id, "teil": 2, "prompt": it.prompt}
                        for it in teil.items
                    ],
                }
            )
        elif isinstance(teil, HoerenTeil3):
            public_hoeren_teile.append(
                {
                    "teil": 3,
                    "items": [
                        {
                            "id": it.id,
                            "teil": 3,
                            "plays": it.plays,
                            "prompt": it.prompt,
                            "options": {
                                k: v.model_dump() for k, v in it.options.items()
                            },
                        }
                        for it in teil.items
                    ],
                }
            )
        else:
            public_hoeren_teile.append(
                {
                    "teil": 4,
                    "plays": teil.plays,
                    "title": teil.title,
                    "items": [
                        {"id": it.id, "teil": 4, "statement": it.statement}
                        for it in teil.items
                    ],
                }
            )
    return {
        "module": "hoeren",
        "set_id": module_set.set_id,
        "teile": public_hoeren_teile,
    }


def list_modules_summary(
    settings: Settings,
    *,
    profile: "ExamProfile | None" = None,
) -> dict[str, list[dict[str, Any]]]:
    """Return available sets per module, enforcing ALLOW_UNAPPROVED_CONTENT."""
    root = _resolve_content_root(settings, profile)
    summary: dict[str, list[dict[str, Any]]] = {
        "lesen": [],
        "hoeren": [],
        "schreiben": [],
    }
    for module in ("lesen", "hoeren", "schreiben"):
        if profile is not None and (
            module not in profile.modules or not profile.modules[module].enabled
        ):
            continue
        mod_dir = root / module
        if not mod_dir.exists():
            continue
        expected_count = _expected_count_for(module, profile)
        for json_file in sorted(mod_dir.glob("*.json")):
            parsed = validate_content_file(json_file, module)
            items = iter_set_items(parsed)
            total_count = len(items)
            approved_items = [it for it in items if it.status == "approved"]
            approved_count = len(approved_items)
            if not settings.allow_unapproved_content and approved_count == 0:
                continue

            servable_items = items if settings.allow_unapproved_content else approved_items
            available_teile = sorted({int(it.teil) for it in servable_items})
            summary[module].append(
                {
                    "set_id": parsed.set_id,
                    "approved_items": approved_count,
                    "total_items": total_count,
                    "expected_items": expected_count,
                    "complete": approved_count == expected_count
                    if not settings.allow_unapproved_content
                    else total_count == expected_count,
                    "available_teile": available_teile,
                }
            )
    return summary
