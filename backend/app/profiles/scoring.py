"""Common scoring, scaling, and pass-evaluation interface for exam profiles."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol

if TYPE_CHECKING:
    from app.config import Settings
    from app.profiles.schema import ExamProfile


class ProfileScorer(Protocol):
    """Interface implemented per exam profile family for scaling and pass checks."""

    def scale_raw_score(
        self,
        raw_score: float,
        *,
        max_raw: float | None = None,
        max_scaled: float | None = None,
    ) -> float:
        """Convert a raw module score to its scaled exam points."""
        ...

    def map_oral_report(
        self,
        report_data: dict[str, Any] | None,
        *,
        formula_override: str | None = None,
    ) -> dict[str, Any]:
        """Map qualitative speaking rubric scores to the profile's oral estimate scale."""
        ...

    def evaluate_pass(
        self,
        *,
        written_total: float,
        oral_total: float,
    ) -> dict[str, Any]:
        """Return combined total, pass rules, and boolean pass estimate."""
        ...


class DefaultProfileScorer:
    """Profile-driven scorer reading all scales, formulas, and thresholds from ExamProfile."""

    def __init__(
        self,
        profile: "ExamProfile | None" = None,
        settings: "Settings | None" = None,
    ) -> None:
        self.profile = profile
        self.settings = settings

    @property
    def oral_max(self) -> float:
        if self.profile is not None:
            return float(self.profile.scoring.oral_max)
        return 25.0

    @property
    def written_max(self) -> float:
        if self.profile is not None:
            return float(self.profile.scoring.written_max)
        return 75.0

    @property
    def total_max(self) -> float:
        if self.profile is not None:
            return float(self.profile.scoring.total_max)
        return 100.0

    @property
    def scale_factor(self) -> float:
        if self.profile is not None:
            return float(self.profile.scoring.scale_factor)
        if self.settings is not None:
            return float(self.settings.score_scale_factor)
        return 1.25

    def _pass_rules(self) -> dict[str, float]:
        if self.profile is not None:
            return {
                "pass_total": float(self.profile.scoring.pass_total),
                "pass_written_min": float(self.profile.scoring.pass_written_min),
                "pass_oral_min": float(self.profile.scoring.pass_oral_min),
            }
        return {
            "pass_total": float(self.settings.pass_total if self.settings else 60),
            "pass_written_min": float(
                self.settings.pass_written_min if self.settings else 45
            ),
            "pass_oral_min": float(
                self.settings.pass_oral_min if self.settings else 15
            ),
        }

    def scale_raw_score(
        self,
        raw_score: float,
        *,
        max_raw: float | None = None,
        max_scaled: float | None = None,
    ) -> float:
        scaled = round(float(raw_score) * self.scale_factor, 2)
        cap = max_scaled
        if cap is None and max_raw is not None:
            cap = round(float(max_raw) * self.scale_factor, 2)
        if cap is not None:
            return max(0.0, min(float(cap), scaled))
        return max(0.0, scaled)

    def map_oral_report(
        self,
        report_data: dict[str, Any] | None,
        *,
        formula_override: str | None = None,
    ) -> dict[str, Any]:
        formula = (
            formula_override
            if formula_override is not None
            else (
                self.profile.scoring.sprechen_score_formula
                if self.profile is not None
                else (
                    self.settings.sprechen_score_formula
                    if self.settings is not None
                    else "default"
                )
            )
        ).strip().lower()
        oral_max = self.oral_max

        if not report_data:
            return {
                "scaled_score": 0.0,
                "max_scaled": oral_max,
                "formula": formula,
                "task_fulfilment_score": None,
                "language_score": None,
                "note": "No speaking report available; pronunciation is not assessed.",
            }

        tf = (report_data.get("task_fulfilment") or {}).get("score")
        lang = (report_data.get("language") or {}).get("score")
        if tf is None or lang is None:
            return {
                "scaled_score": 0.0,
                "max_scaled": oral_max,
                "formula": formula,
                "task_fulfilment_score": tf,
                "language_score": lang,
                "note": "Incomplete speaking rubric scores; pronunciation is not assessed.",
            }

        total_rubric = float(tf) + float(lang)
        if formula == "conservative":
            scaled = round((total_rubric / 10.0) * (oral_max * 0.8), 2)
        else:
            scaled = round((total_rubric / 10.0) * oral_max, 2)

        return {
            "scaled_score": max(0.0, min(oral_max, scaled)),
            "max_scaled": oral_max,
            "formula": formula,
            "task_fulfilment_score": int(tf),
            "language_score": int(lang),
            "note": (
                f"Rough estimate using '{formula}' formula from task fulfilment + language "
                "(pronunciation is not assessed in this version)."
            ),
        }

    def evaluate_pass(
        self,
        *,
        written_total: float,
        oral_total: float,
    ) -> dict[str, Any]:
        rules = self._pass_rules()
        w_total = round(float(written_total), 2)
        o_total = round(float(oral_total), 2)
        total = round(w_total + o_total, 2)
        passed = (
            total >= rules["pass_total"]
            and w_total >= rules["pass_written_min"]
            and o_total >= rules["pass_oral_min"]
        )
        return {
            "written_total": w_total,
            "written_max": self.written_max,
            "oral_total": o_total,
            "oral_max": self.oral_max,
            "total_score": total,
            "total_max": self.total_max,
            "pass_rules": rules,
            "passed": passed,
        }


_SCORER_REGISTRY: dict[str, type[DefaultProfileScorer]] = {}


def register_profile_scorer(
    profile_id_or_exam: str, scorer_cls: type[DefaultProfileScorer]
) -> None:
    """Register a custom scorer class for a specific profile ID or exam code."""
    _SCORER_REGISTRY[profile_id_or_exam] = scorer_cls


def get_profile_scorer(
    profile: "ExamProfile | None" = None,
    settings: "Settings | None" = None,
) -> ProfileScorer:
    """Return the scorer implementation bound to the active exam profile."""
    if profile is not None:
        cls = _SCORER_REGISTRY.get(profile.id) or _SCORER_REGISTRY.get(
            profile.exam_code
        )
        if cls is not None:
            return cls(profile=profile, settings=settings)
    return DefaultProfileScorer(profile=profile, settings=settings)
