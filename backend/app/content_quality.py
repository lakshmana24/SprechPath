"""Topic registry, near-duplicate checks, balance checks, and daily LLM quota budget tracking."""

from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import re
from typing import Any

from pydantic import BaseModel, Field

from app.content_bank import (
    HoerenSet,
    HoerenTeil1,
    HoerenTeil3,
    HoerenTeil4,
    LesenSet,
    LesenTeil4,
    LesenTeilPassage,
    ModuleSet,
    SchreibenSet,
)

_TOKEN_RE = re.compile(r"[a-zäöüß0-9]{3,}", re.IGNORECASE)
_STOPWORDS = frozenset(
    {
        "der",
        "die",
        "das",
        "den",
        "dem",
        "des",
        "ein",
        "eine",
        "einen",
        "einem",
        "einer",
        "und",
        "oder",
        "aber",
        "weil",
        "dass",
        "denn",
        "für",
        "mit",
        "von",
        "aus",
        "bei",
        "nach",
        "vor",
        "über",
        "unter",
        "auf",
        "zum",
        "zur",
        "ist",
        "sind",
        "war",
        "hat",
        "haben",
        "kann",
        "können",
        "möchte",
        "will",
        "wird",
        "nicht",
        "auch",
        "noch",
        "sehr",
        "hier",
        "dort",
        "jetzt",
        "heute",
        "morgen",
        "gestern",
        "ihre",
        "ihr",
        "dein",
        "deine",
        "mein",
        "meine",
        "wir",
        "sie",
        "ihm",
        "ihn",
        "uns",
        "euch",
        "sich",
        "man",
        "wie",
        "was",
        "wer",
        "wann",
        "woher",
        "wohin",
        "schreibe",
        "schreiben",
        "frage",
        "fragen",
        "bitte",
        "the",
        "and",
        "for",
        "with",
        "from",
        "that",
        "this",
        "you",
        "your",
    }
)
_CAPITALIZED_WORD_RE = re.compile(r"\b[A-ZÄÖÜ][a-zäöüß]{2,}\b")
_NON_NAME_WORDS = frozenset(
    {
        "Der",
        "Die",
        "Das",
        "Den",
        "Dem",
        "Ein",
        "Eine",
        "Einen",
        "Und",
        "Aber",
        "Weil",
        "Oder",
        "Heute",
        "Morgen",
        "Gestern",
        "Montag",
        "Dienstag",
        "Mittwoch",
        "Donnerstag",
        "Freitag",
        "Samstag",
        "Sonntag",
        "Januar",
        "Februar",
        "März",
        "April",
        "Mai",
        "Juni",
        "Juli",
        "August",
        "September",
        "Oktober",
        "November",
        "Dezember",
        "Uhr",
        "Hallo",
        "Liebe",
        "Lieber",
        "Sehr",
        "Guten",
        "Danke",
        "Bitte",
        "Viele",
        "Grüße",
        "Stadt",
        "Kurs",
        "Sport",
        "Haus",
        "Zeit",
        "Woche",
        "Freizeit",
        "Arbeit",
        "Wohnung",
        "Reise",
        "Freund",
        "Freunde",
        "Familie",
        "Schule",
        "Deutsch",
        "Teil",
        "Ansage",
        "Sprecher",
        "Sprecherin",
        "Moderator",
        "Moderatorin",
        "Mann",
        "Frau",
        "Herr",
        "Gast",
        "Kunde",
        "Kundin",
        "Text",
        "Thema",
        "Termin",
        "Preis",
        "Datum",
    }
)


def normalize_text(text: str) -> str:
    """Lowercase and collapse whitespace/punctuation for exact topic comparisons."""
    return " ".join(_TOKEN_RE.findall(text.lower()))


def content_tokens(text: str) -> set[str]:
    """Extract informative lowercase tokens excluding short/common stopwords."""
    return {
        tok.lower()
        for tok in _TOKEN_RE.findall(text)
        if tok.lower() not in _STOPWORDS
    }


def jaccard_similarity(left: set[str], right: set[str]) -> float:
    """Compute Jaccard similarity in [0, 1] between two token sets."""
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)


class TopicRegistryEntry(BaseModel):
    """Fingerprint of one generated or seeded exam item/set/card."""

    kind: str  # "lesen" | "hoeren" | "schreiben" | "card_t1" | "card_t2" | "card_t3"
    ref_id: str  # e.g. "lesen/set1/t1" or "card_t2/t2_01"
    title: str = Field(default="")
    situation: str = Field(default="")
    names: list[str] = Field(default_factory=list)


class TopicRegistry(BaseModel):
    """Persistent registry of topics, situations, and names per exam profile."""

    profile_id: str
    entries: list[TopicRegistryEntry] = Field(default_factory=list)

    def load_titles_summary(self, *, kind: str | None = None, limit: int = 40) -> list[str]:
        """Return compact list of existing titles/topics to steer generation away from repeats."""
        seen: list[str] = []
        for entry in self.entries:
            if kind is not None and entry.kind != kind:
                continue
            label = (entry.title or entry.situation).strip()
            if label and label not in seen:
                seen.append(label[:90])
        return seen[-limit:]

    def upsert(self, entry: TopicRegistryEntry) -> None:
        """Insert or replace an entry matching (kind, ref_id)."""
        for idx, existing in enumerate(self.entries):
            if existing.kind == entry.kind and existing.ref_id == entry.ref_id:
                self.entries[idx] = entry
                return
        self.entries.append(entry)

    def check_duplicate(
        self,
        candidate: TopicRegistryEntry,
        *,
        situation_threshold: float = 0.55,
        title_threshold: float = 0.75,
        max_name_reuse: int = 4,
    ) -> list[str]:
        """Return duplicate/near-duplicate warning flags for candidate against registry."""
        flags: list[str] = []
        cand_title_norm = normalize_text(candidate.title)
        cand_title_tok = content_tokens(candidate.title)
        cand_sit_tok = content_tokens(candidate.situation)

        name_counts: Counter[str] = Counter()
        for existing in self.entries:
            if existing.ref_id == candidate.ref_id and existing.kind == candidate.kind:
                continue
            for nm in existing.names:
                name_counts[nm.lower()] += 1

            # Check title match/near-match within same content kind.
            if existing.kind == candidate.kind and cand_title_norm and existing.title:
                ex_title_norm = normalize_text(existing.title)
                if cand_title_norm == ex_title_norm:
                    flags.append(
                        f"Duplicate topic title '{candidate.title}' matches {existing.ref_id}"
                    )
                else:
                    sim = jaccard_similarity(cand_title_tok, content_tokens(existing.title))
                    if sim >= title_threshold:
                        flags.append(
                            f"Near-duplicate topic title '{candidate.title}' (~{sim:.2f}) matches {existing.ref_id}"
                        )

            # Check situation/body overlap within same content kind.
            if existing.kind == candidate.kind and len(cand_sit_tok) >= 4 and existing.situation:
                ex_sit_tok = content_tokens(existing.situation)
                sim = jaccard_similarity(cand_sit_tok, ex_sit_tok)
                if sim >= situation_threshold:
                    flags.append(
                        f"Near-duplicate situation (~{sim:.2f}) matches {existing.ref_id}"
                    )

        overused = sorted(
            {
                nm
                for nm in candidate.names
                if name_counts[nm.lower()] >= max_name_reuse
            }
        )
        if overused:
            flags.append(
                f"Overused character/topic name(s) across registry (>={max_name_reuse} uses): {', '.join(overused)}"
            )
        return flags


def load_topic_registry(path: Path, *, profile_id: str) -> TopicRegistry:
    """Load topic registry JSON or return an empty registry."""
    if not path.is_file():
        return TopicRegistry(profile_id=profile_id)
    raw = json.loads(path.read_text(encoding="utf-8"))
    return TopicRegistry.model_validate(raw)


def save_topic_registry(path: Path, registry: TopicRegistry) -> None:
    """Persist topic registry cleanly formatted to disk."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(registry.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def _extract_names_from_text(text: str) -> list[str]:
    found = {
        tok
        for tok in _CAPITALIZED_WORD_RE.findall(text)
        if tok not in _NON_NAME_WORDS
    }
    return sorted(found)[:10]


def extract_registry_entries_for_set(module_set: ModuleSet) -> list[TopicRegistryEntry]:
    """Build TopicRegistryEntry fingerprints for every Teil/task in a ModuleSet."""
    entries: list[TopicRegistryEntry] = []
    if isinstance(module_set, SchreibenSet):
        for task in module_set.tasks:
            entries.append(
                TopicRegistryEntry(
                    kind="schreiben",
                    ref_id=f"schreiben/{module_set.set_id}/t{task.teil}",
                    title=f"{task.task_type.upper()} Teil {task.teil}: {task.situation[:60]}",
                    situation=task.situation,
                    names=_extract_names_from_text(task.situation + " " + task.sample_solution),
                )
            )
        return entries

    if isinstance(module_set, LesenSet):
        for teil in module_set.teile:
            if isinstance(teil, LesenTeilPassage):
                entries.append(
                    TopicRegistryEntry(
                        kind="lesen",
                        ref_id=f"lesen/{module_set.set_id}/t{teil.teil}",
                        title=teil.title,
                        situation=teil.body[:400],
                        names=_extract_names_from_text(teil.body),
                    )
                )
            elif isinstance(teil, LesenTeil4):
                names = sorted({it.person_name.strip() for it in teil.items if it.person_name.strip()})
                sit = " ".join(it.situation for it in teil.items)[:400]
                entries.append(
                    TopicRegistryEntry(
                        kind="lesen",
                        ref_id=f"lesen/{module_set.set_id}/t4",
                        title=teil.title,
                        situation=sit,
                        names=names,
                    )
                )
        return entries

    # HoerenSet
    for teil in module_set.teile:
        if isinstance(teil, (HoerenTeil1, HoerenTeil3)):
            combined = " ".join(
                t.text for it in teil.items for t in it.script
            )[:400]
            speakers = sorted(
                {
                    t.speaker.strip()
                    for it in teil.items
                    for t in it.script
                    if t.speaker.strip() and t.speaker.strip() not in _NON_NAME_WORDS
                }
            )
            title = teil.items[0].prompt[:60] if teil.items else f"Hören Teil {teil.teil}"
            entries.append(
                TopicRegistryEntry(
                    kind="hoeren",
                    ref_id=f"hoeren/{module_set.set_id}/t{teil.teil}",
                    title=title,
                    situation=combined,
                    names=speakers,
                )
            )
        else:
            combined = " ".join(t.text for t in teil.script)[:400]
            speakers = sorted(
                {
                    t.speaker.strip()
                    for t in teil.script
                    if t.speaker.strip() and t.speaker.strip() not in _NON_NAME_WORDS
                }
            )
            entries.append(
                TopicRegistryEntry(
                    kind="hoeren",
                    ref_id=f"hoeren/{module_set.set_id}/t{teil.teil}",
                    title=teil.title,
                    situation=combined,
                    names=speakers,
                )
            )
    return entries


def extract_registry_entries_for_cards(card_bank_dict: dict[str, Any]) -> list[TopicRegistryEntry]:
    """Build TopicRegistryEntry fingerprints for all Sprechen card sections."""
    entries: list[TopicRegistryEntry] = []
    for item in card_bank_dict.get("teil1_sets", []):
        entries.append(
            TopicRegistryEntry(
                kind="card_t1",
                ref_id=f"card_t1/{item['id']}",
                title=str(item.get("theme", "")),
                situation=" ".join(
                    [*item.get("user_cards", []), *item.get("partner_cards", [])]
                ),
                names=[],
            )
        )
    for item in card_bank_dict.get("teil2_topics", []):
        entries.append(
            TopicRegistryEntry(
                kind="card_t2",
                ref_id=f"card_t2/{item['id']}",
                title=str(item.get("prompt", "")),
                situation=" ".join(item.get("keywords", [])),
                names=[],
            )
        )
    for item in card_bank_dict.get("teil3_scenarios", []):
        entries.append(
            TopicRegistryEntry(
                kind="card_t3",
                ref_id=f"card_t3/{item['id']}",
                title=str(item.get("title", "")),
                situation=str(item.get("situation", "")),
                names=_extract_names_from_text(str(item.get("situation", ""))),
            )
        )
    return entries


def check_set_balance(module_set: ModuleSet) -> dict[str, Any]:
    """Check answer-key spread and topic variety within a Lesen, Hören, or Schreiben set."""
    flags: list[str] = []
    metrics: dict[str, Any] = {}

    if isinstance(module_set, SchreibenSet):
        metrics["task_count"] = len(module_set.tasks)
        if len(module_set.tasks) >= 2:
            t1_tok = content_tokens(module_set.tasks[0].situation)
            t2_tok = content_tokens(module_set.tasks[1].situation)
            sim = jaccard_similarity(t1_tok, t2_tok)
            metrics["intra_set_topic_similarity"] = round(sim, 2)
            if sim >= 0.45:
                flags.append(
                    f"Schreiben tasks share high topic overlap (similarity={sim:.2f})"
                )
        return {"ok": len(flags) == 0, "metrics": metrics, "flags": flags}

    if isinstance(module_set, LesenSet):
        abc_counts: Counter[str] = Counter()
        seen_titles: list[tuple[int, set[str]]] = []
        for teil in module_set.teile:
            title_tok = content_tokens(teil.title)
            for prev_teil, prev_tok in seen_titles:
                sim = jaccard_similarity(title_tok, prev_tok)
                if sim >= 0.5:
                    flags.append(
                        f"Lesen Teil {teil.teil} topic overlaps with Teil {prev_teil} (similarity={sim:.2f})"
                    )
            seen_titles.append((int(teil.teil), title_tok))

            if isinstance(teil, LesenTeilPassage):
                for it in teil.items:
                    abc_counts[it.answer_key.lower()] += 1
            elif isinstance(teil, LesenTeil4):
                x_count = sum(1 for it in teil.items if it.answer_key == "X")
                metrics["teil4_x_count"] = x_count
                if x_count == 0:
                    flags.append("Lesen Teil 4 has no 'X' (no-match) item")

        metrics["abc_distribution"] = {k: abc_counts[k] for k in ("a", "b", "c")}
        total_abc = sum(abc_counts[k] for k in ("a", "b", "c"))
        if total_abc >= 9:
            for letter in ("a", "b", "c"):
                share = abc_counts[letter] / total_abc
                if share > 0.55:
                    flags.append(
                        f"Answer key '{letter}' is overrepresented ({abc_counts[letter]}/{total_abc}, {share:.0%})"
                    )
                elif share < 0.10:
                    flags.append(
                        f"Answer key '{letter}' is underrepresented ({abc_counts[letter]}/{total_abc}, {share:.0%})"
                    )
        return {"ok": len(flags) == 0, "metrics": metrics, "flags": flags}

    # HoerenSet
    abc_counts = Counter()
    rf_counts: Counter[str] = Counter()
    for teil in module_set.teile:
        if isinstance(teil, (HoerenTeil1, HoerenTeil3)):
            for it in teil.items:
                abc_counts[it.answer_key.lower()] += 1
        elif isinstance(teil, HoerenTeil4):
            for it in teil.items:
                rf_counts[it.answer_key.lower()] += 1

    metrics["abc_distribution"] = {k: abc_counts[k] for k in ("a", "b", "c")}
    total_abc = sum(abc_counts[k] for k in ("a", "b", "c"))
    if total_abc >= 6:
        for letter in ("a", "b", "c"):
            share = abc_counts[letter] / total_abc
            if share > 0.60:
                flags.append(
                    f"Hören key '{letter}' is overrepresented ({abc_counts[letter]}/{total_abc}, {share:.0%})"
                )
            elif abc_counts[letter] == 0:
                flags.append(f"Hören key '{letter}' never appears across {total_abc} a/b/c items")

    metrics["richtig_falsch_distribution"] = {
        "richtig": rf_counts["richtig"],
        "falsch": rf_counts["falsch"],
    }
    total_rf = sum(rf_counts.values())
    if total_rf >= 4 and (rf_counts["richtig"] == 0 or rf_counts["falsch"] == 0):
        flags.append(
            f"Hören Teil 4 lacks balance (richtig={rf_counts['richtig']}, falsch={rf_counts['falsch']})"
        )
    return {"ok": len(flags) == 0, "metrics": metrics, "flags": flags}


class DailyQuotaExceededError(RuntimeError):
    """Raised when content generation would exceed CONTENT_DAILY_REQUEST_BUDGET."""


class DailyQuotaTracker:
    """Persists per-UTC-day LLM request counts so free Groq limits are never exceeded."""

    def __init__(self, path: Path, *, budget: int, today: str | None = None) -> None:
        self.path = path
        self.budget = max(0, int(budget))
        self.today = today or datetime.now(timezone.utc).date().isoformat()
        self._data: dict[str, int] = self._load()

    def _load(self) -> dict[str, int]:
        if not self.path.is_file():
            return {}
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                return {str(k): int(v) for k, v in raw.items()}
        except (OSError, ValueError, TypeError):
            pass
        return {}

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(self._data, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )

    @property
    def used_today(self) -> int:
        return int(self._data.get(self.today, 0))

    @property
    def remaining_today(self) -> int:
        return max(0, self.budget - self.used_today)

    def consume(self, count: int = 1) -> int:
        """Reserve count requests against today's budget; raise if insufficient."""
        if self.used_today + count > self.budget:
            raise DailyQuotaExceededError(
                f"Daily content request budget reached ({self.used_today}/{self.budget} used on {self.today})."
            )
        self._data[self.today] = self.used_today + count
        self._save()
        return self._data[self.today]
