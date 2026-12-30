"""Voice pool discovery, speed calibration, and seeded random role assignment."""

import json
import logging
import random
import secrets
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal

from pydantic import BaseModel, Field

from app.config import Settings, resolve_repo_path

if TYPE_CHECKING:
    from app.profiles import ExamProfile

logger = logging.getLogger("rumzhi.voices")

VoiceGender = Literal["female", "male", "unknown"]


class VoiceConfigEntry(BaseModel):
    """Metadata entry in backend/content/voices.json."""

    id: str = Field(min_length=1)
    display_name: str = Field(min_length=1)
    gender: VoiceGender = "unknown"
    enabled: bool = True
    length_scale: float | None = Field(default=None, gt=0.2, le=3.0)


class VoicesConfigFile(BaseModel):
    """Top-level voices.json configuration schema."""

    voices: list[VoiceConfigEntry] = Field(default_factory=list)


@dataclass(frozen=True, slots=True)
class VoiceSpec:
    """Validated local Piper voice paired with .onnx and .onnx.json files."""

    id: str
    display_name: str
    gender: VoiceGender
    enabled: bool
    model_path: Path
    config_path: Path
    base_length_scale: float
    config_length_scale: float | None

    def effective_length_scale(self, context_scale: float | None = None) -> float:
        """Compute calibrated length_scale (higher is slower) from voice JSON + context."""
        base = (
            self.config_length_scale
            if self.config_length_scale is not None
            else self.base_length_scale
        )
        multiplier = context_scale if context_scale is not None else 1.0
        return round(base * multiplier, 4)


@dataclass(frozen=True, slots=True)
class AssignedRoleVoice:
    """Voice and persona details assigned to one speaking role."""

    role: Literal["examiner", "partner"]
    voice_id: str | None
    display_name: str | None
    gender: VoiceGender
    persona_name: str
    tts_mode: Literal["piper", "browser"]


@dataclass(frozen=True, slots=True)
class SpeakingVoiceAssignment:
    """Deterministic voice + persona assignment for one speaking session."""

    seed: int
    examiner: AssignedRoleVoice
    partner: AssignedRoleVoice

    def to_dict(self) -> dict[str, Any]:
        """Serialize assignment into plain JSON-compatible dict (no file paths)."""
        return asdict(self)

    def to_json(self) -> str:
        """Serialize assignment as compact JSON string."""
        return json.dumps(self.to_dict(), ensure_ascii=False)

    def voice_for_role(self, role: str) -> str | None:
        """Return Piper voice ID assigned to role, or None when using browser TTS."""
        if role == "examiner":
            return self.examiner.voice_id
        if role == "partner":
            return self.partner.voice_id
        return None


def _read_base_length_scale(config_path: Path) -> float:
    """Read inference.length_scale from a Piper *.onnx.json file (default 1.0)."""
    try:
        raw = json.loads(config_path.read_text(encoding="utf-8"))
        inference = raw.get("inference", {})
        scale = float(inference.get("length_scale", 1.0))
        return scale if scale > 0 else 1.0
    except (OSError, ValueError, TypeError) as exc:
        logger.warning("Could not read base length_scale from %s: %s", config_path.name, exc)
        return 1.0


def load_voices_config(config_path: Path) -> dict[str, VoiceConfigEntry]:
    """Load voices.json entries indexed by voice ID."""
    if not config_path.is_file():
        logger.warning("Voices config file not found: %s", config_path)
        return {}
    raw = json.loads(config_path.read_text(encoding="utf-8"))
    parsed = VoicesConfigFile.model_validate(raw)
    return {entry.id: entry for entry in parsed.voices}


def scan_voice_pool(
    settings: Settings,
    *,
    voices_config_path: Path | None = None,
) -> list[VoiceSpec]:
    """Scan VOICES_DIR for valid .onnx + .onnx.json pairs and merge voice metadata."""
    voices_dir = resolve_repo_path(settings.voices_dir)
    voices_cfg_path = voices_config_path or resolve_repo_path(settings.voices_config)
    configured = load_voices_config(voices_cfg_path)

    if not voices_dir.is_dir():
        logger.warning("Voices directory does not exist: %s", voices_dir)
        return []

    found_ids: set[str] = set()
    pool: list[VoiceSpec] = []

    for model_path in sorted(voices_dir.glob("*.onnx")):
        voice_id = model_path.stem
        json_path = model_path.with_name(f"{model_path.name}.json")
        if not json_path.is_file():
            logger.warning(
                "Skipping voice '%s': missing companion config %s",
                voice_id,
                json_path.name,
            )
            continue

        found_ids.add(voice_id)
        base_scale = _read_base_length_scale(json_path)
        meta = configured.get(voice_id)
        if meta is None:
            logger.warning(
                "Voice '%s' found in VOICES_DIR but missing from %s; treating gender as 'unknown'.",
                voice_id,
                voices_cfg_path.name,
            )
            pool.append(
                VoiceSpec(
                    id=voice_id,
                    display_name=voice_id,
                    gender="unknown",
                    enabled=True,
                    model_path=model_path.resolve(),
                    config_path=json_path.resolve(),
                    base_length_scale=base_scale,
                    config_length_scale=None,
                )
            )
            continue

        pool.append(
            VoiceSpec(
                id=meta.id,
                display_name=meta.display_name,
                gender=meta.gender,
                enabled=meta.enabled,
                model_path=model_path.resolve(),
                config_path=json_path.resolve(),
                base_length_scale=base_scale,
                config_length_scale=meta.length_scale,
            )
        )

    for configured_id in configured:
        if configured_id not in found_ids:
            logger.warning(
                "Configured voice '%s' in %s was not found on disk in VOICES_DIR.",
                configured_id,
                voices_cfg_path.name,
            )

    return pool


def _pick_persona_name(
    rng: random.Random,
    *,
    role: Literal["examiner", "partner"],
    gender: VoiceGender,
    settings: Settings,
    profile: "ExamProfile | None" = None,
) -> str:
    if profile is not None:
        v = profile.voices
        if role == "examiner":
            if gender == "female":
                return v.examiner_name_female
            if gender == "male":
                return v.examiner_name_male
            return v.examiner_name_neutral
        if gender == "female":
            return rng.choice(v.partner_names_female)
        if gender == "male":
            return rng.choice(v.partner_names_male)
        return rng.choice(v.partner_names_neutral)

    if role == "examiner":
        if gender == "female":
            return settings.examiner_name_female
        if gender == "male":
            return settings.examiner_name_male
        return settings.examiner_name_neutral

    if gender == "female":
        choices = settings.partner_names_female
    elif gender == "male":
        choices = settings.partner_names_male
    else:
        choices = settings.partner_names_neutral
    return rng.choice(choices)


def assign_speaking_voices(
    pool: list[VoiceSpec],
    settings: Settings,
    *,
    seed: int | None = None,
    piper_available: bool = True,
    profile: "ExamProfile | None" = None,
) -> SpeakingVoiceAssignment:
    """Assign distinct random Piper voices and gender-matched personas for a session."""
    actual_seed = seed if seed is not None else secrets.randbits(32)
    rng = random.Random(actual_seed)

    enabled_voices = sorted((v for v in pool if v.enabled), key=lambda v: v.id)
    examiner_voice: VoiceSpec | None = None
    partner_voice: VoiceSpec | None = None

    if not piper_available:
        logger.info("Piper unavailable; assigning browser TTS to examiner and partner.")
    elif len(enabled_voices) >= 2:
        chosen = rng.sample(enabled_voices, 2)
        examiner_voice, partner_voice = chosen[0], chosen[1]
    elif len(enabled_voices) == 1:
        examiner_voice = enabled_voices[0]
        partner_voice = None
        logger.warning(
            "Only 1 enabled Piper voice ('%s'); assigning Partner to browser TTS so roles never share a voice.",
            examiner_voice.id,
        )
    else:
        logger.warning(
            "No enabled Piper voices found in pool; assigning browser TTS to both roles."
        )

    examiner_gender: VoiceGender = examiner_voice.gender if examiner_voice else "unknown"
    partner_gender: VoiceGender = partner_voice.gender if partner_voice else "unknown"

    examiner_assigned = AssignedRoleVoice(
        role="examiner",
        voice_id=examiner_voice.id if examiner_voice else None,
        display_name=examiner_voice.display_name if examiner_voice else None,
        gender=examiner_gender,
        persona_name=_pick_persona_name(
            rng,
            role="examiner",
            gender=examiner_gender,
            settings=settings,
            profile=profile,
        ),
        tts_mode="piper" if examiner_voice else "browser",
    )
    partner_assigned = AssignedRoleVoice(
        role="partner",
        voice_id=partner_voice.id if partner_voice else None,
        display_name=partner_voice.display_name if partner_voice else None,
        gender=partner_gender,
        persona_name=_pick_persona_name(
            rng,
            role="partner",
            gender=partner_gender,
            settings=settings,
            profile=profile,
        ),
        tts_mode="piper" if partner_voice else "browser",
    )
    return SpeakingVoiceAssignment(
        seed=actual_seed,
        examiner=examiner_assigned,
        partner=partner_assigned,
    )


def hoeren_clip_id_for_teil(set_id: str, teil: int, item_id: str) -> str:
    """Return canonical listening audio clip ID (shared per dialogue in Part 2 and Part 4)."""
    if teil == 2:
        return f"hoeren_{set_id}_t2"
    if teil == 4:
        return f"hoeren_{set_id}_t4"
    return item_id


def assign_hoeren_voices(
    hoeren_set: Any,
    pool: list[VoiceSpec],
    settings: Settings,
    *,
    seed: int | None = None,
) -> dict[str, Any]:
    """Assign random Piper voices per listening clip obeying distinct-dialogue & gender rules."""
    actual_seed = seed if seed is not None else secrets.randbits(32)
    rng = random.Random(actual_seed)
    enabled_voices = sorted((v for v in pool if v.enabled), key=lambda v: v.id)
    clips: dict[str, dict[str, Any]] = {}

    if not enabled_voices:
        logger.warning("No enabled Piper voices for listening clips; using browser fallback.")

    def _pick_for_speaker(
        target_gender: str,
        *,
        exclude_ids: set[str],
        avoid_neighbor_ids: set[str],
    ) -> VoiceSpec | None:
        if not enabled_voices:
            return None

        unused = [v for v in enabled_voices if v.id not in exclude_ids]
        candidates = unused or list(enabled_voices)
        if target_gender in ("female", "male"):
            gendered = [v for v in candidates if v.gender == target_gender]
            if gendered:
                candidates = gendered
            else:
                logger.warning(
                    "No unused enabled voice with gender='%s' for Hören; degrading gracefully.",
                    target_gender,
                )

        non_neighbor = [v for v in candidates if v.id not in avoid_neighbor_ids]
        if non_neighbor:
            candidates = non_neighbor
        return rng.choice(candidates)

    prev_clip_voices: set[str] = set()

    for teil in hoeren_set.teile:
        teil_num = int(teil.teil)
        if teil_num in (2, 4):
            clip_id = hoeren_clip_id_for_teil(hoeren_set.set_id, teil_num, "")
            speakers: dict[str, str | None] = {}
            genders: dict[str, str] = {}
            used_in_clip: set[str] = set()
            for turn in teil.script:
                spk = turn.speaker.strip() or "Sprecher"
                genders.setdefault(spk, turn.gender)
                if spk not in speakers:
                    chosen = _pick_for_speaker(
                        turn.gender,
                        exclude_ids=used_in_clip,
                        avoid_neighbor_ids=prev_clip_voices if len(used_in_clip) == 0 else set(),
                    )
                    if chosen is not None:
                        used_in_clip.add(chosen.id)
                    speakers[spk] = chosen.id if chosen else None
            clips[clip_id] = {"speakers": speakers, "genders": genders}
            prev_clip_voices = set(used_in_clip)
        else:
            for item in teil.items:
                clip_id = hoeren_clip_id_for_teil(hoeren_set.set_id, teil_num, item.id)
                speakers = {}
                genders = {}
                used_in_clip = set()
                for turn in item.script:
                    spk = turn.speaker.strip() or "Sprecher"
                    genders.setdefault(spk, turn.gender)
                    if spk not in speakers:
                        chosen = _pick_for_speaker(
                            turn.gender,
                            exclude_ids=used_in_clip,
                            avoid_neighbor_ids=prev_clip_voices if len(used_in_clip) == 0 else set(),
                        )
                        if chosen is not None:
                            used_in_clip.add(chosen.id)
                        speakers[spk] = chosen.id if chosen else None
                clips[clip_id] = {"speakers": speakers, "genders": genders}
                prev_clip_voices = set(used_in_clip)

    return {"seed": actual_seed, "clips": clips}
