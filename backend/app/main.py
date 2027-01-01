"""FastAPI application entrypoint and core HTTP/WebSocket endpoints."""

import asyncio
from contextlib import asynccontextmanager
import json
import logging
import time
from datetime import datetime, timezone
from typing import Any

from fastapi import (
    Depends,
    FastAPI,
    HTTPException,
    Request,
    Response,
    WebSocket,
    WebSocketDisconnect,
    status,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from app.attempts import (
    AttemptMode,
    evaluate_schreiben_for_attempt,
    get_attempt,
    get_attempt_module_for_user,
    prepare_hoeren_audio_request,
    record_hoeren_play,
    save_attempt_answers,
    start_attempt,
    submit_attempt,
    submit_schreiben_attempt,
)
from app.audio_cache import is_valid_cache_filename, resolve_cached_audio_path
from app.hoeren_audio import synthesize_hoeren_clip
from app.auth import (
    LoginRateLimiter,
    SessionUser,
    cookie_secure_for_request,
    create_server_session,
    create_session_token,
    get_client_ip,
    get_current_user,
    get_websocket_user,
    hash_password,
    require_owner,
    revoke_server_session,
    validate_password,
    validate_prod_secrets,
    validate_username,
    verify_invite_code,
    verify_password,
    verify_registration_code,
)
from app.config import Settings, get_settings, resolve_repo_path
from app.content_bank import ModuleName, list_modules_summary
from app.db import (
    AttemptRow,
    MockExamRow,
    UserRow,
    create_db_engine,
    create_exam_session,
    create_session_factory,
    enroll_user_exam,
    get_session_report_for_user,
    get_user_card_last_used,
    get_user_overview,
    init_db,
    list_user_exams,
    list_user_sessions,
    mark_session_ended,
    record_turn,
    remove_user_exam,
    save_report_and_finish_session,
    set_active_user_exam,
    utc_now,
)
from app.profiles import (
    ExamProfile,
    build_legacy_profile_from_settings,
    load_available_profiles,
    load_catalog,
    load_profile,
)
from app.exam import (
    ExamPart,
    ExamSession,
    ExamStepResult,
    load_card_bank,
    pick_session_cards,
)
from app.limits import SessionLimitError, SessionLimiter
from app.mock_exam import (
    advance_mock_exam,
    finalize_mock_exam,
    get_mock_exam_state,
    link_sprechen_session_to_mock,
    start_mock_exam,
)
from app.progress import (
    get_all_exams_activity,
    get_mistake_retry_set,
    get_progress_dashboard,
    get_unified_history,
    submit_mistake_retry,
)
from app.providers import (
    create_llm_provider,
    create_safety_provider,
    create_stt_provider,
    create_tts_provider,
)
from app.providers.base import (
    LLMProvider,
    ProviderError,
    SafetyProvider,
    STTProvider,
    TTSProvider,
)
from app.providers.tts_piper import PiperTTSProvider
from app.report import generate_report
from app.simulations import (
    SimulationSession,
    approve_simulation_scenario,
    assign_persona_voice,
    generate_simulation_report,
    load_simulation_scenario,
    load_simulation_scenarios,
)
from app.voices import (
    SpeakingVoiceAssignment,
    assign_speaking_voices,
    scan_voice_pool,
)


class LoginRequest(BaseModel):
    """Legacy request payload for invite-code login (non-prod only)."""

    invite_code: str = Field(min_length=1, max_length=128)
    display_name: str = Field(min_length=1, max_length=40)


class AccountLoginRequest(BaseModel):
    """Username and password login request payload."""

    username: str = Field(min_length=1, max_length=40)
    password: str = Field(min_length=1, max_length=128)


class AccountRegisterRequest(BaseModel):
    """Registration + first-time onboarding request payload."""

    registration_code: str = Field(min_length=1, max_length=128)
    username: str = Field(min_length=3, max_length=40)
    password: str = Field(min_length=10, max_length=128)
    password_confirm: str = Field(min_length=10, max_length=128)
    display_name: str = Field(min_length=1, max_length=40)
    avatar_id: str = Field(default="avatar-01", min_length=1, max_length=32)
    enrolled_profiles: list[str] = Field(min_length=1)
    active_profile_id: str = Field(min_length=1, max_length=64)
    accepted_terms_and_age: bool = False
    timezone: str = Field(default="UTC", max_length=64)


class AcceptTermsRequest(BaseModel):
    """Payload confirming renewed terms acceptance."""

    accepted_terms_and_age: bool = False


class StartAttemptRequest(BaseModel):
    """Request payload to start a reading, listening, or writing attempt."""

    module: ModuleName
    set_id: str | None = None
    mode: AttemptMode = "practice"
    profile: str | None = None


class StartMockRequest(BaseModel):
    """Optional request payload to start a full mock exam for a profile."""

    profile: str | None = None


class UserExamRequest(BaseModel):
    """Request payload to enrol in or switch active exam profile."""

    profile_id: str = Field(min_length=1, max_length=64)
    set_active: bool = True


class AnswersPayload(BaseModel):
    """Request payload for autosaving or submitting item answers."""

    answers: dict[str, str] | None = None


class SchreibenEvaluateRequest(BaseModel):
    """Request payload to evaluate one writing task response."""

    task_id: str = Field(min_length=1, max_length=64)
    text: str = Field(default="", max_length=4000)


class MistakeRetrySubmitRequest(BaseModel):
    """Request payload to check and resolve retried mistake-bank items."""

    answers: dict[str, str] = Field(default_factory=dict)
    reviewed_ids: list[int] = Field(default_factory=list)


class _StructuredFormatter(logging.Formatter):
    """Format log records as single-line structured JSON."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


def configure_logging(settings: Settings) -> None:
    """Configure root structured logging once for the backend process."""
    level = logging.DEBUG if settings.app_env == "dev" else logging.INFO
    handler = logging.StreamHandler()
    handler.setFormatter(_StructuredFormatter())
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level)


async def _send_ws_error(websocket: WebSocket, code: str, message: str) -> None:
    await websocket.send_json({"type": "error", "code": code, "message": message})


async def _synthesize_bot_reply(
    tts: TTSProvider,
    text: str,
    role: str,
    speak: bool,
    voice_assignment: SpeakingVoiceAssignment | None,
    logger: logging.Logger,
) -> tuple[bool, str | None]:
    if not speak:
        return False, None
    voice_id = voice_assignment.voice_for_role(role) if voice_assignment else None
    try:
        if isinstance(tts, PiperTTSProvider):
            if voice_id is None:
                return True, None
            tts_res = await tts.synthesize(text, role=role, voice_id=voice_id)
        else:
            tts_res = await tts.synthesize(text, role=role)
        if tts_res.audio_filename:
            return True, f"/api/audio/{tts_res.audio_filename}"
        return bool(tts_res.speak_in_browser), None
    except NotImplementedError as exc:
        logger.warning("TTS stub unavailable (role=%s): %s", role, exc)
        return False, None
    except ProviderError as exc:
        logger.warning("Piper TTS failed (role=%s); falling back to browser TTS: %s", role, exc)
        return True, None


def _build_voice_info(
    assignment: SpeakingVoiceAssignment,
    tts: TTSProvider,
) -> dict[str, Any]:
    fallback_reason: str | None = None
    if isinstance(tts, PiperTTSProvider):
        if not tts.available:
            fallback_reason = (
                tts.unavailable_reason
                or "Piper TTS unavailable; falling back to browser speechSynthesis."
            )
        elif assignment.partner.tts_mode == "browser":
            fallback_reason = (
                "Only 1 enabled Piper voice found; partner uses browser speechSynthesis."
            )
    return {
        "seed": assignment.seed,
        "examiner": {
            "tts_mode": assignment.examiner.tts_mode,
            "voice": assignment.examiner.display_name,
            "name": assignment.examiner.persona_name,
            "gender": assignment.examiner.gender,
        },
        "partner": {
            "tts_mode": assignment.partner.tts_mode,
            "voice": assignment.partner.display_name,
            "name": assignment.partner.persona_name,
            "gender": assignment.partner.gender,
        },
        "fallback_reason": fallback_reason,
    }


async def _send_step_result(
    websocket: WebSocket,
    session: ExamSession,
    result: ExamStepResult,
    settings: Settings,
    tts: TTSProvider,
    logger: logging.Logger,
) -> None:
    await websocket.send_json(
        {
            "type": "state",
            "part": result.part.value,
            "card": result.card,
            "progress": result.progress,
            "talk_share": session.talk_share.summary(settings.min_user_talk_share),
        }
    )
    for turn in result.bot_turns:
        speak_flag, audio_url = await _synthesize_bot_reply(
            tts,
            turn.text,
            turn.role,
            turn.speak,
            session.voice_assignment,
            logger,
        )
        await websocket.send_json(
            {
                "type": "bot",
                "role": turn.role,
                "text": turn.text,
                "speak": speak_flag,
                "audio_url": audio_url,
            }
        )


async def _persist_and_send_step_result(
    websocket: WebSocket,
    session: ExamSession,
    result: ExamStepResult,
    settings: Settings,
    tts: TTSProvider,
    llm: LLMProvider,
    db_factory: Any,
    db_session_id: str | None,
    transcript_turns: list[tuple[str, str, str]],
    logger: logging.Logger,
    *,
    part_for_bot: str,
    mock_id: str | None = None,
) -> None:
    await _send_step_result(websocket, session, result, settings, tts, logger)
    for turn in result.bot_turns:
        transcript_turns.append((part_for_bot, turn.role, turn.text))
        if db_session_id is not None:
            await asyncio.to_thread(
                record_turn,
                db_factory,
                session_id=db_session_id,
                part=part_for_bot,
                speaker=turn.role,
                text=turn.text,
                source="bot",
            )

    if result.part == ExamPart.FINISHED:
        report = await generate_report(
            session=session,
            turns=transcript_turns,
            llm=llm,
            settings=settings,
        )
        if db_session_id is not None:
            await asyncio.to_thread(
                save_report_and_finish_session,
                db_factory,
                session_id=db_session_id,
                report_json=report.model_dump_json(),
                status="completed",
            )
            if mock_id:
                await asyncio.to_thread(
                    finalize_mock_exam,
                    db_factory,
                    settings,
                    mock_id=mock_id,
                    display_name=session.display_name,
                )
        report_step = session.mark_report_ready()
        await websocket.send_json(
            {
                "type": "state",
                "part": report_step.part.value,
                "card": report_step.card,
                "progress": report_step.progress,
                "talk_share": session.talk_share.summary(
                    settings.min_user_talk_share
                ),
            }
        )
        await websocket.send_json(
            {
                "type": "report",
                "session_id": db_session_id,
                "data": report.model_dump(),
            }
        )


async def _process_user_text(
    websocket: WebSocket,
    session: ExamSession,
    safety: SafetyProvider,
    tts: TTSProvider,
    llm: LLMProvider,
    db_factory: Any,
    db_session_id: str | None,
    transcript_turns: list[tuple[str, str, str]],
    pending_interim: list[str],
    cfg: Settings,
    text: str,
    logger: logging.Logger,
    *,
    stt_ms: float = 0.0,
    turn_started_at: float | None = None,
    mock_id: str | None = None,
) -> None:
    clean_text = text.strip()
    if len(clean_text) > cfg.ws_max_text_chars:
        await _send_ws_error(
            websocket,
            "payload_too_large",
            f"Message exceeds {cfg.ws_max_text_chars} characters.",
        )
        return

    if cfg.safety_check_enabled:
        try:
            check = await safety.check(clean_text)
        except ProviderError as exc:
            logger.warning("Safety check error: %s", exc)
            check = None
        if check is not None and not check.safe:
            await _send_ws_error(
                websocket,
                "unsafe_input",
                "Bitte bleiben Sie freundlich beim Prüfungsthema.",
            )
            return

    part_before = session.part.value
    if cfg.log_transcripts_at_info and cfg.app_env != "prod":
        logger.info(
            "User turn (part=%s, chars=%d, text=%s)",
            part_before,
            len(clean_text),
            clean_text,
        )
    else:
        logger.info(
            "User turn (part=%s, chars=%d)",
            part_before,
            len(clean_text),
        )

    if db_session_id is not None and pending_interim and pending_interim[0]:
        await asyncio.to_thread(
            record_turn,
            db_factory,
            session_id=db_session_id,
            part=part_before,
            speaker="user",
            text=pending_interim[0],
            source="interim",
        )
        pending_interim[0] = ""

    transcript_turns.append((part_before, "user", clean_text))
    if db_session_id is not None:
        await asyncio.to_thread(
            record_turn,
            db_factory,
            session_id=db_session_id,
            part=part_before,
            speaker="user",
            text=clean_text,
            source="stt",
        )

    await websocket.send_json({"type": "user_final", "text": clean_text})
    llm_started = time.perf_counter()
    result = await session.handle_user_turn(clean_text)
    llm_ms = (time.perf_counter() - llm_started) * 1000.0
    await _persist_and_send_step_result(
        websocket,
        session,
        result,
        cfg,
        tts,
        llm,
        db_factory,
        db_session_id,
        transcript_turns,
        logger,
        part_for_bot=result.part.value if result.part != ExamPart.FINISHED else part_before,
        mock_id=mock_id,
    )
    total_ms = (
        (time.perf_counter() - turn_started_at) * 1000.0
        if turn_started_at is not None
        else llm_ms
    )
    logger.info(
        "Turn latency (part=%s, stt_ms=%.0f, llm_ms=%.0f, total_ms=%.0f)",
        part_before,
        stt_ms,
        llm_ms,
        total_ms,
    )


def _can_access_simulation(scenario_id: str, user: SessionUser) -> bool:
    if scenario_id.strip() != "love":
        return True
    if user.role == "owner":
        return True
    uname = (user.username or "").strip().lower()
    dname = user.display_name.strip().lower()
    return uname in {"ramya", "lakshmana"} or dname in {"ramya", "lakshmana"}


def create_app(
    settings: Settings | None = None,
    *,
    llm_provider: LLMProvider | None = None,
    stt_provider: STTProvider | None = None,
    tts_provider: TTSProvider | None = None,
    safety_provider: SafetyProvider | None = None,
) -> FastAPI:
    """Create and configure the FastAPI application."""
    cfg = settings or get_settings()
    configure_logging(cfg)
    logger = logging.getLogger("rumzhi.app")

    if cfg.fake_providers and cfg.app_env.strip().lower() in ("prod", "production"):
        raise RuntimeError("FAKE_PROVIDERS=true is forbidden when APP_ENV=prod.")
    if cfg.exam_time_scale > 1.0 and cfg.app_env.strip().lower() in (
        "prod",
        "production",
    ):
        raise RuntimeError(
            "EXAM_TIME_SCALE > 1 is forbidden when APP_ENV=prod/production."
        )

    validate_prod_secrets(cfg)

    if cfg.app_env not in ("dev", "test") and cfg.secret_key == "change-me":
        logger.warning(
            "Default SECRET_KEY is active outside dev/test; set a strong key in .env"
        )

    @asynccontextmanager
    async def lifespan(app_instance: FastAPI):
        active_tts = app_instance.state.tts_provider
        if isinstance(active_tts, PiperTTSProvider):
            await active_tts.start()
        try:
            yield
        finally:
            if isinstance(active_tts, PiperTTSProvider):
                await active_tts.close()

    application = FastAPI(title="Rumzhi API", version="0.1.0", lifespan=lifespan)
    application.state.settings = cfg
    application.state.limiter = SessionLimiter(cfg.max_concurrent_sessions)
    application.state.login_rate_limiter = LoginRateLimiter(
        max_attempts=cfg.login_rate_limit_max_attempts,
        window_seconds=cfg.login_rate_limit_window_seconds,
    )
    application.state.catalog = load_catalog(cfg)
    raw_profiles = load_available_profiles(cfg)
    # Respect explicit Settings.content_dir overrides (e.g. isolated pytest tmp_path).
    default_content_dir_sentinel = resolve_repo_path(
        "./backend/content/profiles/de-goethe-a2"
    )
    resolved_cfg_content = resolve_repo_path(cfg.content_dir)
    if (
        cfg.default_profile_id in raw_profiles
        and resolved_cfg_content != raw_profiles[cfg.default_profile_id].resolve_content_dir()
        and resolved_cfg_content != default_content_dir_sentinel
        and resolved_cfg_content != resolve_repo_path("./backend/content")
    ):
        raw_profiles[cfg.default_profile_id] = build_legacy_profile_from_settings(
            cfg, content_dir_override=cfg.content_dir
        )
    application.state.profiles = raw_profiles
    default_profile = raw_profiles.get(cfg.default_profile_id)
    if default_profile is None:
        default_profile = next(iter(raw_profiles.values()))
    application.state.default_profile = default_profile
    application.state.card_banks = {}
    for pid, prof in raw_profiles.items():
        card_path = prof.resolve_card_bank_path()
        if card_path.is_file():
            application.state.card_banks[pid] = load_card_bank(card_path)
    default_card_bank_path = default_profile.resolve_card_bank_path()
    application.state.card_bank = (
        application.state.card_banks.get(default_profile.id)
        or (
            load_card_bank(default_card_bank_path)
            if default_card_bank_path.is_file()
            else load_card_bank(cfg.card_bank_path)
        )
    )

    def _resolve_profile(req_profile_id: str | None) -> ExamProfile:
        pid = (req_profile_id or "").strip() or cfg.default_profile_id
        loaded_map: dict[str, ExamProfile] = application.state.profiles
        if pid in loaded_map:
            return loaded_map[pid]
        try:
            prof = load_profile(pid, cfg, require_available=True)
        except FileNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Unknown exam profile '{pid}'.",
            ) from exc
        except PermissionError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc
        loaded_map[pid] = prof
        return prof

    def _resolve_profile_for_attempt(attempt_id: str, display_name: str) -> ExamProfile:
        with application.state.db_session_factory() as db:
            row = db.get(AttemptRow, attempt_id)
            if row is not None and row.user_display_name == display_name:
                return _resolve_profile(row.profile_id)
        return application.state.default_profile

    def _resolve_profile_for_mock(mock_id: str, display_name: str) -> ExamProfile:
        with application.state.db_session_factory() as db:
            row = db.get(MockExamRow, mock_id)
            if row is not None and row.user_display_name == display_name:
                return _resolve_profile(row.profile_id)
        return application.state.default_profile

    def _card_bank_for(profile: ExamProfile) -> Any:
        banks: dict[str, Any] = application.state.card_banks
        if profile.id in banks:
            return banks[profile.id]
        card_path = profile.resolve_card_bank_path()
        if card_path.is_file():
            loaded = load_card_bank(card_path)
            banks[profile.id] = loaded
            return loaded
        return application.state.card_bank
    application.state.db_engine = create_db_engine(cfg.database_url)
    init_db(application.state.db_engine)
    application.state.db_session_factory = create_session_factory(
        application.state.db_engine
    )
    application.state.llm_provider = llm_provider or create_llm_provider(cfg)
    application.state.stt_provider = stt_provider or create_stt_provider(cfg)
    application.state.tts_provider = tts_provider or create_tts_provider(cfg)
    application.state.safety_provider = safety_provider or create_safety_provider(cfg)
    application.state.voice_pool = (
        application.state.tts_provider.voice_pool
        if isinstance(application.state.tts_provider, PiperTTSProvider)
        and application.state.tts_provider.voice_pool
        else scan_voice_pool(cfg)
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.get("/api/health")
    async def health() -> dict[str, str]:
        """Return service health status for readiness checks."""
        return {"status": "ok", "message": "backend OK", "env": cfg.app_env}

    def _user_payload(u: SessionUser) -> dict[str, object]:
        return {
            "id": u.user_id,
            "username": u.username,
            "display_name": u.display_name,
            "avatar_id": u.avatar_id,
            "timezone": u.timezone,
            "role": u.role,
            "terms_version_accepted": u.terms_version_accepted,
            "terms_version_current": cfg.terms_version,
            "needs_terms_acceptance": (
                u.user_id is not None
                and u.terms_version_accepted != cfg.terms_version
            ),
        }

    @application.post("/api/auth/register")
    async def register_account(
        payload: AccountRegisterRequest,
        request: Request,
        response: Response,
    ) -> dict[str, object]:
        """Register a new user account with registration code and onboarding details."""
        from uuid import uuid4 as _uuid4
        from sqlalchemy import select as _select

        rate_limiter: LoginRateLimiter = request.app.state.login_rate_limiter
        client_ip = get_client_ip(request)
        allowed_ip, retry_after = rate_limiter.check_and_record(f"reg:ip:{client_ip}")
        if not allowed_ip:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many registration attempts. Please wait and try again.",
                headers={"Retry-After": str(retry_after)},
            )

        if not verify_registration_code(
            payload.registration_code, cfg.registration_codes
        ):
            logger.info("Rejected invalid registration code attempt from ip=%s", client_ip)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Registration failed. Please check your registration code.",
            )

        if not payload.accepted_terms_and_age:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="You must confirm that you are 18 or older and agree to the Terms.",
            )

        clean_username = payload.username.strip()
        ok_user, user_msg = validate_username(clean_username)
        if not ok_user:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=user_msg,
            )

        if payload.password != payload.password_confirm:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Passwords do not match.",
            )

        ok_pw, pw_msg = validate_password(payload.password, clean_username)
        if not ok_pw:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=pw_msg,
            )

        clean_display = payload.display_name.strip()
        if not clean_display:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Display name cannot be blank.",
            )

        # Ensure enrolled profiles are available and active profile is inside them.
        valid_enrolled: list[str] = []
        for pid in payload.enrolled_profiles:
            prof = _resolve_profile(pid)
            if prof.id not in valid_enrolled:
                valid_enrolled.append(prof.id)
        active_pid = payload.active_profile_id.strip()
        if active_pid not in valid_enrolled:
            active_prof = _resolve_profile(active_pid)
            valid_enrolled.append(active_prof.id)
            active_pid = active_prof.id

        username_lower = clean_username.lower()
        db_factory = request.app.state.db_session_factory
        pw_hash = hash_password(payload.password)
        now = utc_now()
        user_id = str(_uuid4())
        tz_name = (payload.timezone or "UTC").strip()[:64] or "UTC"
        avatar_id = (payload.avatar_id or "avatar-01").strip()[:32] or "avatar-01"

        def _create_user_sync() -> None:
            with db_factory() as db:
                existing = db.execute(
                    _select(UserRow).where(UserRow.username_lower == username_lower)
                ).scalar_one_or_none()
                if existing is not None:
                    raise FileExistsError("Username is already taken.")
                db.add(
                    UserRow(
                        id=user_id,
                        username=clean_username,
                        username_lower=username_lower,
                        password_hash=pw_hash,
                        needs_password=False,
                        display_name=clean_display,
                        avatar_id=avatar_id,
                        timezone=tz_name,
                        role="user",
                        terms_version_accepted=cfg.terms_version,
                        terms_accepted_at=now,
                        age_confirmed=True,
                        created_at=now,
                        last_login_at=now,
                    )
                )
                db.commit()

        try:
            await asyncio.to_thread(_create_user_sync)
        except FileExistsError as exc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="That username is already taken.",
            ) from exc

        for pid in valid_enrolled:
            await asyncio.to_thread(
                enroll_user_exam,
                db_factory,
                user_id=clean_display,
                profile_id=pid,
                set_active=(pid == active_pid),
                default_profile_id=application.state.default_profile.id,
            )

        raw_token = await asyncio.to_thread(
            create_server_session, db_factory, user_id=user_id, settings=cfg
        )
        response.set_cookie(
            key=cfg.session_cookie_name,
            value=raw_token,
            max_age=cfg.session_max_age_seconds,
            httponly=True,
            samesite="lax",
            secure=cookie_secure_for_request(request, cfg),
            path="/",
        )
        session_user = SessionUser(
            user_id=user_id,
            username=clean_username,
            display_name=clean_display,
            avatar_id=avatar_id,
            timezone=tz_name,
            role="user",
            terms_version_accepted=cfg.terms_version,
        )
        logger.info("User registered (username=%s)", clean_username)
        return _user_payload(session_user)

    @application.post("/api/auth/login")
    async def account_login(
        payload: AccountLoginRequest,
        request: Request,
        response: Response,
    ) -> dict[str, object]:
        """Authenticate with username and Argon2id password with per-IP & per-username limits."""
        from sqlalchemy import select as _select

        rate_limiter: LoginRateLimiter = request.app.state.login_rate_limiter
        client_ip = get_client_ip(request)
        uname_lower = payload.username.strip().lower()

        allowed_ip, retry_ip = rate_limiter.check_and_record(f"login:ip:{client_ip}")
        allowed_user, retry_user = rate_limiter.check_and_record(
            f"login:user:{uname_lower}"
        )
        if not allowed_ip or not allowed_user:
            retry_after = max(retry_ip, retry_user)
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many login attempts. Please wait and try again.",
                headers={"Retry-After": str(retry_after)},
            )

        db_factory = request.app.state.db_session_factory

        def _fetch_user() -> UserRow | None:
            with db_factory() as db:
                return db.execute(
                    _select(UserRow).where(UserRow.username_lower == uname_lower)
                ).scalar_one_or_none()

        user_row = await asyncio.to_thread(_fetch_user)
        if (
            user_row is None
            or user_row.needs_password
            or not verify_password(payload.password, user_row.password_hash)
        ):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid username or password.",
            )

        def _touch_login() -> None:
            with db_factory() as db:
                row = db.get(UserRow, user_row.id)
                if row is not None:
                    row.last_login_at = utc_now()
                    db.commit()

        await asyncio.to_thread(_touch_login)
        raw_token = await asyncio.to_thread(
            create_server_session, db_factory, user_id=user_row.id, settings=cfg
        )
        response.set_cookie(
            key=cfg.session_cookie_name,
            value=raw_token,
            max_age=cfg.session_max_age_seconds,
            httponly=True,
            samesite="lax",
            secure=cookie_secure_for_request(request, cfg),
            path="/",
        )
        session_user = SessionUser(
            user_id=user_row.id,
            username=user_row.username,
            display_name=user_row.display_name,
            avatar_id=user_row.avatar_id,
            timezone=user_row.timezone,
            role=user_row.role,
            terms_version_accepted=user_row.terms_version_accepted,
        )
        logger.info("User signed in (username=%s)", user_row.username)
        return _user_payload(session_user)

    @application.post("/api/auth/logout")
    async def account_logout(request: Request, response: Response) -> dict[str, str]:
        """Invalidate server-side session and clear auth cookie."""
        token = request.cookies.get(cfg.session_cookie_name, "")
        if token:
            await asyncio.to_thread(
                revoke_server_session,
                request.app.state.db_session_factory,
                raw_token=token,
            )
        response.delete_cookie(key=cfg.session_cookie_name, path="/")
        return {"status": "ok"}

    @application.post("/api/auth/accept-terms")
    async def accept_terms_route(
        payload: AcceptTermsRequest,
        request: Request,
        user: SessionUser = Depends(get_current_user),
    ) -> dict[str, object]:
        """Record acceptance of the current TERMS_VERSION for a signed-in user."""
        if not payload.accepted_terms_and_age:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Please confirm that you are 18 or older and agree to the Terms.",
            )
        if user.user_id is None:
            return _user_payload(user)

        db_factory = request.app.state.db_session_factory

        def _update_terms() -> None:
            with db_factory() as db:
                row = db.get(UserRow, user.user_id)
                if row is not None:
                    row.terms_version_accepted = cfg.terms_version
                    row.terms_accepted_at = utc_now()
                    row.age_confirmed = True
                    db.commit()

        await asyncio.to_thread(_update_terms)
        updated = SessionUser(
            user_id=user.user_id,
            username=user.username,
            display_name=user.display_name,
            avatar_id=user.avatar_id,
            timezone=user.timezone,
            role=user.role,
            terms_version_accepted=cfg.terms_version,
        )
        return _user_payload(updated)

    @application.get("/api/auth/me")
    async def auth_me(user: SessionUser = Depends(get_current_user)) -> dict[str, object]:
        """Return full authenticated user identity and terms status."""
        return _user_payload(user)

    @application.get("/api/owner/users")
    async def owner_list_users(
        request: Request,
        user: SessionUser = Depends(get_current_user),
    ) -> dict[str, object]:
        """Owner-only user listing (never exposes password hashes or codes)."""
        require_owner(user)
        from sqlalchemy import select as _select

        db_factory = request.app.state.db_session_factory

        def _list() -> list[dict[str, object]]:
            with db_factory() as db:
                rows = db.execute(_select(UserRow).order_by(UserRow.created_at)).scalars().all()
                return [
                    {
                        "id": r.id,
                        "username": r.username,
                        "display_name": r.display_name,
                        "role": r.role,
                        "needs_password": bool(r.needs_password),
                        "last_login_at": (
                            r.last_login_at.isoformat() if r.last_login_at else None
                        ),
                    }
                    for r in rows
                ]

        return {"users": await asyncio.to_thread(_list)}

    @application.post("/api/login")
    async def login(
        payload: LoginRequest,
        request: Request,
        response: Response,
    ) -> dict[str, str]:
        """Legacy invite-code sign-in (disabled in prod; kept for non-prod test compatibility)."""
        if cfg.app_env.strip().lower() == "prod":
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Use /api/auth/login in production.",
            )
        rate_limiter: LoginRateLimiter = request.app.state.login_rate_limiter
        client_ip = get_client_ip(request)
        allowed, retry_after = rate_limiter.check_and_record(client_ip)
        if not allowed:
            logger.warning("Login rate limit exceeded for ip=%s", client_ip)
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many login attempts. Please wait and try again.",
                headers={"Retry-After": str(retry_after)},
            )

        clean_name = payload.display_name.strip()
        if not clean_name:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Display name cannot be blank.",
            )

        if not verify_invite_code(payload.invite_code, cfg.invite_codes):
            logger.info("Rejected invalid invite code attempt from ip=%s", client_ip)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid invite code.",
            )

        token = create_session_token(clean_name, cfg)
        response.set_cookie(
            key=cfg.session_cookie_name,
            value=token,
            max_age=cfg.session_max_age_seconds,
            httponly=True,
            samesite="lax",
            secure=cookie_secure_for_request(request, cfg),
            path="/",
        )
        logger.info("User signed in (display_name=%s)", clean_name)
        return {"display_name": clean_name}

    @application.post("/api/logout")
    async def logout(request: Request, response: Response) -> dict[str, str]:
        """Invalidate server-side session (if present) and clear session cookie."""
        token = request.cookies.get(cfg.session_cookie_name, "")
        if token:
            await asyncio.to_thread(
                revoke_server_session,
                request.app.state.db_session_factory,
                raw_token=token,
            )
        response.delete_cookie(key=cfg.session_cookie_name, path="/")
        return {"status": "ok"}

    @application.get("/api/me")
    async def me(user: SessionUser = Depends(get_current_user)) -> dict[str, object]:
        """Return the currently authenticated user's profile summary."""
        return _user_payload(user)

    @application.get("/api/catalog")
    async def catalog_route() -> dict[str, object]:
        """Return public language/exam/level catalog and metadata for onboarding & selectors."""
        profiles_map: dict[str, ExamProfile] = application.state.profiles
        return {
            "default_profile_id": application.state.default_profile.id,
            "catalog": application.state.catalog.model_dump(),
            "profiles": {
                pid: prof.to_public_dict() for pid, prof in profiles_map.items()
            },
        }

    class UserProfileUpdateRequest(BaseModel):
        display_name: str | None = Field(default=None, min_length=1, max_length=64)
        avatar_id: str | None = Field(default=None, min_length=1, max_length=32)
        timezone: str | None = Field(default=None, min_length=1, max_length=64)

    @application.patch("/api/user/profile")
    async def update_user_profile_route(
        payload: UserProfileUpdateRequest,
        request: Request,
        response: Response,
        user: SessionUser = Depends(get_current_user),
    ) -> dict[str, object]:
        """Update the signed-in user's display name, avatar preset, or saved timezone."""
        clean_name = (
            payload.display_name.strip() if payload.display_name is not None else None
        )
        if clean_name is not None and not clean_name:
            raise HTTPException(
                status_code=status.HTTP_422_DETAIL if hasattr(status, "HTTP_422_DETAIL") else 422,
                detail="Display name cannot be blank.",
            )
        clean_avatar = (
            payload.avatar_id.strip()[:32] if payload.avatar_id is not None else None
        )
        clean_tz = (
            (payload.timezone.strip() or "UTC")
            if payload.timezone is not None
            else None
        )

        if not user.user_id:
            if cfg.app_env.strip().lower() == "prod":
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Account profile editing requires a registered account.",
                )
            next_name = clean_name if clean_name is not None else user.display_name
            next_avatar = clean_avatar if clean_avatar is not None else user.avatar_id
            next_tz = clean_tz if clean_tz is not None else user.timezone
            new_token = create_session_token(
                next_name,
                cfg,
                avatar_id=next_avatar,
                timezone=next_tz,
            )
            response.set_cookie(
                key=cfg.session_cookie_name,
                value=new_token,
                max_age=cfg.session_max_age_seconds,
                httponly=True,
                samesite="lax",
                secure=cookie_secure_for_request(request, cfg),
                path="/",
            )
            return _user_payload(
                SessionUser(
                    display_name=next_name,
                    avatar_id=next_avatar,
                    timezone=next_tz,
                )
            )

        from app.db import (
            AttemptRow as _AttemptRow,
            ExamSessionRow as _ExamSessionRow,
            MistakeRow as _MistakeRow,
            MockExamRow as _MockExamRow,
            UserExamRow as _UserExamRow,
            UserRow as _UserRow,
        )

        db_factory = request.app.state.db_session_factory
        with db_factory() as db:
            row = db.get(_UserRow, user.user_id)
            if row is None:
                raise HTTPException(status_code=404, detail="User not found.")
            old_name = row.display_name
            if clean_name is not None:
                row.display_name = clean_name
            if clean_avatar is not None:
                row.avatar_id = clean_avatar
            if clean_tz is not None:
                row.timezone = clean_tz
            if clean_name is not None and clean_name != old_name:
                from sqlalchemy import or_ as _or

                db.query(_ExamSessionRow).filter(
                    _or(
                        _ExamSessionRow.user_id == row.id,
                        _ExamSessionRow.display_name == old_name,
                    )
                ).update({"display_name": clean_name, "user_id": row.id})
                db.query(_AttemptRow).filter(
                    _or(
                        _AttemptRow.user_id == row.id,
                        _AttemptRow.user_display_name == old_name,
                    )
                ).update({"user_display_name": clean_name, "user_id": row.id})
                db.query(_MistakeRow).filter(
                    _or(
                        _MistakeRow.user_id == row.id,
                        _MistakeRow.user_display_name == old_name,
                    )
                ).update({"user_display_name": clean_name, "user_id": row.id})
                db.query(_MockExamRow).filter(
                    _or(
                        _MockExamRow.user_id == row.id,
                        _MockExamRow.user_display_name == old_name,
                    )
                ).update({"user_display_name": clean_name, "user_id": row.id})
                # Migrate enrolled-exam keys unless target name already exists.
                existing_target = {
                    r.profile_id
                    for r in db.query(_UserExamRow)
                    .filter(_UserExamRow.user_id == clean_name)
                    .all()
                }
                for ue in (
                    db.query(_UserExamRow)
                    .filter(_UserExamRow.user_id == old_name)
                    .all()
                ):
                    if ue.profile_id in existing_target:
                        db.delete(ue)
                    else:
                        ue.user_id = clean_name
            db.commit()
            db.refresh(row)
            return _user_payload(
                SessionUser(
                    user_id=row.id,
                    username=row.username,
                    display_name=row.display_name,
                    avatar_id=row.avatar_id,
                    timezone=row.timezone,
                    role=row.role,
                    terms_version_accepted=row.terms_version_accepted,
                )
            )

    @application.get("/api/user/exams")
    async def list_user_exams_route(
        request: Request,
        user: SessionUser = Depends(get_current_user),
    ) -> dict[str, object]:
        """Return enrolled exam profiles for the signed-in user (one active)."""
        db_factory = request.app.state.db_session_factory
        default_pid = application.state.default_profile.id
        enrolled = await asyncio.to_thread(
            list_user_exams,
            db_factory,
            user_id=user.display_name,
            default_profile_id=default_pid,
        )
        active = next(
            (e["profile_id"] for e in enrolled if e["is_active"]),
            default_pid,
        )
        return {"active_profile_id": active, "exams": enrolled}

    @application.post("/api/user/exams")
    async def enroll_user_exam_route(
        payload: UserExamRequest,
        request: Request,
        user: SessionUser = Depends(get_current_user),
    ) -> dict[str, object]:
        """Enrol the user in an available exam profile."""
        prof = _resolve_profile(payload.profile_id)
        db_factory = request.app.state.db_session_factory
        default_pid = application.state.default_profile.id
        enrolled = await asyncio.to_thread(
            enroll_user_exam,
            db_factory,
            user_id=user.display_name,
            profile_id=prof.id,
            set_active=payload.set_active,
            default_profile_id=default_pid,
        )
        active = next(
            (e["profile_id"] for e in enrolled if e["is_active"]),
            default_pid,
        )
        return {"active_profile_id": active, "exams": enrolled}

    @application.post("/api/user/exams/active")
    async def set_active_user_exam_route(
        payload: UserExamRequest,
        request: Request,
        user: SessionUser = Depends(get_current_user),
    ) -> dict[str, object]:
        """Switch the user's active exam profile."""
        prof = _resolve_profile(payload.profile_id)
        db_factory = request.app.state.db_session_factory
        default_pid = application.state.default_profile.id
        enrolled = await asyncio.to_thread(
            set_active_user_exam,
            db_factory,
            user_id=user.display_name,
            profile_id=prof.id,
            default_profile_id=default_pid,
        )
        return {"active_profile_id": prof.id, "exams": enrolled}

    @application.delete("/api/user/exams/{profile_id}")
    async def remove_user_exam_route(
        profile_id: str,
        request: Request,
        user: SessionUser = Depends(get_current_user),
    ) -> dict[str, object]:
        """Remove an enrolled exam profile (must keep at least one)."""
        db_factory = request.app.state.db_session_factory
        default_pid = application.state.default_profile.id
        try:
            enrolled = await asyncio.to_thread(
                remove_user_exam,
                db_factory,
                user_id=user.display_name,
                profile_id=profile_id,
                default_profile_id=default_pid,
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
            ) from exc
        except FileNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
            ) from exc
        active = next(
            (e["profile_id"] for e in enrolled if e["is_active"]),
            default_pid,
        )
        return {"active_profile_id": active, "exams": enrolled}

    @application.get("/api/modules")
    async def modules(
        request: Request,
        profile: str | None = None,
        user: SessionUser = Depends(get_current_user),
    ) -> dict[str, object]:
        """Return available approved sets per written/listening module without answer keys."""
        _ = user
        current_cfg: Settings = request.app.state.settings
        active_profile = _resolve_profile(profile)
        summary = await asyncio.to_thread(
            list_modules_summary, current_cfg, profile=active_profile
        )
        return {
            "profile_id": active_profile.id,
            "modules": summary,
            "allow_unapproved": current_cfg.allow_unapproved_content,
        }

    @application.post("/api/attempts")
    async def create_attempt_route(
        payload: StartAttemptRequest,
        request: Request,
        user: SessionUser = Depends(get_current_user),
    ) -> dict[str, Any]:
        """Start a module attempt and return key-free questions."""
        current_cfg: Settings = request.app.state.settings
        db_factory = request.app.state.db_session_factory
        active_profile = _resolve_profile(payload.profile)
        try:
            return await asyncio.to_thread(
                start_attempt,
                db_factory,
                current_cfg,
                display_name=user.display_name,
                module=payload.module,
                set_id=payload.set_id,
                mode=payload.mode,
                voice_pool=request.app.state.voice_pool,
                profile=active_profile,
            )
        except FileNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
            ) from exc
        except PermissionError as exc:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)
            ) from exc

    @application.get("/api/attempts/{attempt_id}")
    async def get_attempt_route(
        attempt_id: str,
        request: Request,
        user: SessionUser = Depends(get_current_user),
    ) -> dict[str, Any]:
        """Fetch an attempt for resume or result view."""
        current_cfg: Settings = request.app.state.settings
        db_factory = request.app.state.db_session_factory
        active_profile = _resolve_profile_for_attempt(attempt_id, user.display_name)
        try:
            record = await asyncio.to_thread(
                get_attempt,
                db_factory,
                current_cfg,
                attempt_id=attempt_id,
                display_name=user.display_name,
                profile=active_profile,
            )
        except (FileNotFoundError, PermissionError) as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
            ) from exc
        if record is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Attempt not found.",
            )
        return record

    @application.post("/api/attempts/{attempt_id}/answers")
    async def save_answers_route(
        attempt_id: str,
        payload: AnswersPayload,
        request: Request,
        user: SessionUser = Depends(get_current_user),
    ) -> dict[str, Any]:
        """Autosave in-progress attempt answers."""
        db_factory = request.app.state.db_session_factory
        try:
            result = await asyncio.to_thread(
                save_attempt_answers,
                db_factory,
                attempt_id=attempt_id,
                display_name=user.display_name,
                answers=payload.answers or {},
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT, detail=str(exc)
            ) from exc
        if result is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Attempt not found.",
            )
        return result

    @application.post("/api/schreiben/{attempt_id}/evaluate")
    async def evaluate_schreiben_route(
        attempt_id: str,
        payload: SchreibenEvaluateRequest,
        request: Request,
        user: SessionUser = Depends(get_current_user),
    ) -> dict[str, Any]:
        """Run deterministic + LLM evaluation on one Schreiben task inside an attempt."""
        current_cfg: Settings = request.app.state.settings
        db_factory = request.app.state.db_session_factory
        llm: LLMProvider = request.app.state.llm_provider
        active_profile = _resolve_profile_for_attempt(attempt_id, user.display_name)
        try:
            result = await evaluate_schreiben_for_attempt(
                db_factory,
                current_cfg,
                attempt_id=attempt_id,
                task_id=payload.task_id,
                text=payload.text,
                display_name=user.display_name,
                llm=llm,
                profile=active_profile,
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT, detail=str(exc)
            ) from exc
        except FileNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
            ) from exc
        if result is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Attempt not found.",
            )
        return result

    @application.post("/api/attempts/{attempt_id}/submit")
    async def submit_attempt_route(
        attempt_id: str,
        request: Request,
        payload: AnswersPayload | None = None,
        user: SessionUser = Depends(get_current_user),
    ) -> dict[str, Any]:
        """Score and submit an attempt, returning practice feedback or exam score only."""
        current_cfg: Settings = request.app.state.settings
        db_factory = request.app.state.db_session_factory
        module = await asyncio.to_thread(
            get_attempt_module_for_user,
            db_factory,
            attempt_id=attempt_id,
            display_name=user.display_name,
        )
        if module is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Attempt not found.",
            )

        answers_val = payload.answers if payload is not None else None
        active_profile = _resolve_profile_for_attempt(attempt_id, user.display_name)
        if module == "schreiben":
            llm: LLMProvider = request.app.state.llm_provider
            result = await submit_schreiben_attempt(
                db_factory,
                current_cfg,
                attempt_id=attempt_id,
                display_name=user.display_name,
                answers=answers_val,
                llm=llm,
                profile=active_profile,
            )
        else:
            try:
                result = await asyncio.to_thread(
                    submit_attempt,
                    db_factory,
                    current_cfg,
                    attempt_id=attempt_id,
                    display_name=user.display_name,
                    answers=answers_val,
                    profile=active_profile,
                )
            except NotImplementedError as exc:
                raise HTTPException(
                    status_code=status.HTTP_501_NOT_IMPLEMENTED, detail=str(exc)
                ) from exc
        if result is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Attempt not found.",
            )
        return result

    @application.get("/api/attempts/{attempt_id}/audio/{item_id}")
    async def get_attempt_audio_route(
        attempt_id: str,
        item_id: str,
        request: Request,
        user: SessionUser = Depends(get_current_user),
    ) -> Response:
        """Serve Hören audio for an attempt and enforce server-side play limits."""
        current_cfg: Settings = request.app.state.settings
        db_factory = request.app.state.db_session_factory
        active_tts: TTSProvider = request.app.state.tts_provider

        active_profile = _resolve_profile_for_attempt(attempt_id, user.display_name)
        try:
            prep = await asyncio.to_thread(
                prepare_hoeren_audio_request,
                db_factory,
                current_cfg,
                attempt_id=attempt_id,
                item_id=item_id,
                display_name=user.display_name,
                voice_pool=(
                    active_tts.voice_pool
                    if isinstance(active_tts, PiperTTSProvider)
                    else None
                ),
                profile=active_profile,
            )
        except PermissionError as exc:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)
            ) from exc
        except (FileNotFoundError, ValueError) as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
            ) from exc

        if prep is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Attempt not found."
            )

        clip_id: str = prep["clip_id"]
        max_plays: int | None = prep["max_plays"]
        speaker_voices: dict[str, str | None] = prep["speaker_voices"]
        turns = prep["turns"]

        piper_ready = False
        fallback_reason: str | None = None
        if isinstance(active_tts, PiperTTSProvider):
            if not active_tts.available and active_tts.unavailable_reason is None:
                await active_tts.start()
            piper_ready = active_tts.available and all(
                bool(speaker_voices.get(t.speaker.strip() or "Sprecher"))
                for t in turns
            )
            if not active_tts.available:
                fallback_reason = active_tts.unavailable_reason
            elif not piper_ready:
                fallback_reason = "No Piper voices assigned; using browser speech output."
        else:
            fallback_reason = "TTS_PROVIDER=browser; using browser speech output."

        if piper_ready and isinstance(active_tts, PiperTTSProvider):
            try:
                wav_path, _ = await synthesize_hoeren_clip(
                    clip_id=clip_id,
                    turns=turns,
                    speaker_voices=speaker_voices,
                    piper=active_tts,
                    settings=current_cfg,
                )
                try:
                    new_count = await asyncio.to_thread(
                        record_hoeren_play,
                        db_factory,
                        attempt_id=attempt_id,
                        clip_id=clip_id,
                        max_plays=max_plays,
                    )
                except PermissionError as exc:
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)
                    ) from exc

                return FileResponse(
                    wav_path,
                    media_type="audio/wav",
                    headers={
                        "Cache-Control": "no-store",
                        "X-Clip-Id": clip_id,
                        "X-Plays-Used": str(new_count),
                    },
                )
            except (ProviderError, RuntimeError, OSError) as exc:
                logger.warning(
                    "Piper Hören synthesis failed for %s; falling back to browser TTS: %s",
                    clip_id,
                    exc,
                )
                fallback_reason = f"Piper synthesis failed ({exc}); using browser speech output."

        try:
            new_count = await asyncio.to_thread(
                record_hoeren_play,
                db_factory,
                attempt_id=attempt_id,
                clip_id=clip_id,
                max_plays=max_plays,
            )
        except PermissionError as exc:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)
            ) from exc

        return JSONResponse(
            {
                "mode": "browser_tts",
                "clip_id": clip_id,
                "plays_used": new_count,
                "max_plays": max_plays,
                "fallback_reason": fallback_reason,
                "turns": [t.model_dump() for t in turns],
            },
            headers={"Cache-Control": "no-store"},
        )

    @application.get("/api/audio/{filename:path}")
    async def get_cached_audio(
        filename: str,
        request: Request,
        _user: SessionUser = Depends(get_current_user),
    ) -> FileResponse:
        """Serve content-addressed cached WAV files with strict path validation."""
        if not is_valid_cache_filename(filename):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid audio filename.",
            )
        current_cfg: Settings = request.app.state.settings
        cache_dir = resolve_repo_path(current_cfg.audio_cache_dir)
        audio_path = resolve_cached_audio_path(cache_dir, filename)
        if audio_path is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Audio clip not found.",
            )
        return FileResponse(
            audio_path,
            media_type="audio/wav",
            headers={"Cache-Control": "private, max-age=3600"},
        )

    @application.get("/api/overview")
    async def get_overview_route(
        request: Request,
        profile: str | None = None,
        user: SessionUser = Depends(get_current_user),
    ) -> dict[str, object]:
        """Return lightweight skill progress & mistake count summary for the home hub."""
        db_factory = request.app.state.db_session_factory
        active_profile = _resolve_profile(profile)
        return await asyncio.to_thread(
            get_user_overview,
            db_factory,
            display_name=user.display_name,
            profile_id=active_profile.id,
        )

    @application.post("/api/mock")
    async def create_mock_exam_route(
        request: Request,
        payload: StartMockRequest | None = None,
        user: SessionUser = Depends(get_current_user),
    ) -> dict[str, object]:
        """Start a new full 4-module mock exam (Lesen -> Hören -> Schreiben -> Sprechen)."""
        current_cfg: Settings = request.app.state.settings
        db_factory = request.app.state.db_session_factory
        active_profile = _resolve_profile(payload.profile if payload else None)
        try:
            return await asyncio.to_thread(
                start_mock_exam,
                db_factory,
                current_cfg,
                display_name=user.display_name,
                voice_pool=request.app.state.voice_pool,
                profile=active_profile,
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
            ) from exc

    @application.get("/api/mock/{mock_id}")
    async def get_mock_exam_route(
        mock_id: str,
        request: Request,
        user: SessionUser = Depends(get_current_user),
    ) -> dict[str, object]:
        """Return the current state, active module payload, or final breakdown for a mock."""
        current_cfg: Settings = request.app.state.settings
        db_factory = request.app.state.db_session_factory
        active_profile = _resolve_profile_for_mock(mock_id, user.display_name)
        payload = await asyncio.to_thread(
            get_mock_exam_state,
            db_factory,
            current_cfg,
            mock_id=mock_id,
            display_name=user.display_name,
            profile=active_profile,
        )
        if payload is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Mock exam not found.",
            )
        return payload

    @application.post("/api/mock/{mock_id}/next")
    async def advance_mock_exam_route(
        mock_id: str,
        request: Request,
        user: SessionUser = Depends(get_current_user),
    ) -> dict[str, object]:
        """Advance past a mock exam break screen and start the next module attempt."""
        current_cfg: Settings = request.app.state.settings
        db_factory = request.app.state.db_session_factory
        active_profile = _resolve_profile_for_mock(mock_id, user.display_name)
        try:
            payload = await asyncio.to_thread(
                advance_mock_exam,
                db_factory,
                current_cfg,
                mock_id=mock_id,
                display_name=user.display_name,
                voice_pool=request.app.state.voice_pool,
                profile=active_profile,
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
            ) from exc
        if payload is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Mock exam not found.",
            )
        return payload

    @application.get("/api/progress/all")
    async def get_progress_all_route(
        request: Request,
        user: SessionUser = Depends(get_current_user),
    ) -> dict[str, object]:
        """Return activity-only summary across all enrolled exams (never combining scores)."""
        db_factory = request.app.state.db_session_factory
        default_pid = application.state.default_profile.id
        profiles_map: dict[str, ExamProfile] = application.state.profiles
        return await asyncio.to_thread(
            get_all_exams_activity,
            db_factory,
            display_name=user.display_name,
            user_id=user.user_id,
            default_profile_id=default_pid,
            profiles_map=profiles_map,
            tz_name=user.timezone,
        )

    @application.get("/api/progress")
    async def get_progress_route(
        request: Request,
        profile: str | None = None,
        user: SessionUser = Depends(get_current_user),
    ) -> dict[str, object]:
        """Return per-skill history, recent mocks, gentle streak, and mistake-bank stats."""
        current_cfg: Settings = request.app.state.settings
        db_factory = request.app.state.db_session_factory
        active_profile = _resolve_profile(profile)
        return await asyncio.to_thread(
            get_progress_dashboard,
            db_factory,
            current_cfg,
            display_name=user.display_name,
            profile=active_profile,
            tz_name=user.timezone,
        )

    @application.get("/api/mistakes/retry")
    async def get_mistake_retry_route(
        request: Request,
        limit: int = 12,
        profile: str | None = None,
        user: SessionUser = Depends(get_current_user),
    ) -> dict[str, object]:
        """Return unreviewed mistakes with their prompt contexts (answer keys omitted)."""
        current_cfg: Settings = request.app.state.settings
        db_factory = request.app.state.db_session_factory
        active_profile = _resolve_profile(profile)
        safe_limit = max(1, min(limit, 25))
        return await asyncio.to_thread(
            get_mistake_retry_set,
            db_factory,
            current_cfg,
            display_name=user.display_name,
            limit=safe_limit,
            profile=active_profile,
        )

    @application.post("/api/mistakes/retry")
    async def submit_mistake_retry_route(
        body: MistakeRetrySubmitRequest,
        request: Request,
        user: SessionUser = Depends(get_current_user),
    ) -> dict[str, object]:
        """Grade retried objective mistakes and mark resolved/reviewed items."""
        current_cfg: Settings = request.app.state.settings
        db_factory = request.app.state.db_session_factory
        return await asyncio.to_thread(
            submit_mistake_retry,
            db_factory,
            current_cfg,
            display_name=user.display_name,
            answers=body.answers,
            reviewed_ids=body.reviewed_ids,
        )

    @application.get("/api/history")
    async def get_unified_history_route(
        request: Request,
        profile: str | None = None,
        kind: str | None = None,
        days: int | None = None,
        user: SessionUser = Depends(get_current_user),
    ) -> dict[str, object]:
        """Return unified history across attempts, speaking sessions, mocks, and simulations."""
        current_cfg: Settings = request.app.state.settings
        db_factory = request.app.state.db_session_factory
        active_profile = (
            None
            if profile and profile.strip().lower() == "all"
            else _resolve_profile(profile)
        )
        safe_days = max(1, min(days, 3650)) if days is not None else None
        return await asyncio.to_thread(
            get_unified_history,
            db_factory,
            current_cfg,
            display_name=user.display_name,
            profile=active_profile,
            kind=kind,
            days=safe_days,
        )

    @application.get("/api/sessions")
    async def list_sessions(
        request: Request,
        profile: str | None = None,
        user: SessionUser = Depends(get_current_user),
    ) -> dict[str, list[dict[str, object]]]:
        """Return past exam sessions for the signed-in user."""
        db_factory = request.app.state.db_session_factory
        active_profile = _resolve_profile(profile)
        sessions = await asyncio.to_thread(
            list_user_sessions,
            db_factory,
            display_name=user.display_name,
            profile_id=active_profile.id,
        )
        return {"sessions": sessions}

    @application.get("/api/sessions/{session_id}/report")
    async def get_session_report(
        session_id: str,
        request: Request,
        user: SessionUser = Depends(get_current_user),
    ) -> dict[str, object]:
        """Return the persisted feedback report and transcript for a past session."""
        db_factory = request.app.state.db_session_factory
        record = await asyncio.to_thread(
            get_session_report_for_user,
            db_factory,
            session_id=session_id,
            display_name=user.display_name,
        )
        if record is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Session report not found.",
            )
        raw_report = record.pop("report_json", None)
        record["report"] = (
            json.loads(raw_report) if isinstance(raw_report, str) else None
        )
        return record

    @application.get("/api/simulations")
    async def list_simulations_route(
        request: Request,
        profile: str | None = None,
        user: SessionUser = Depends(get_current_user),
    ) -> dict[str, object]:
        """List available real-life speaking simulation scenarios (prompt-free)."""
        current_cfg: Settings = request.app.state.settings
        active_profile = _resolve_profile(profile)
        is_owner = user.role == "owner"
        scenarios = await asyncio.to_thread(
            load_simulation_scenarios,
            active_profile,
            current_cfg,
            include_drafts=is_owner,
        )
        return {
            "profile_id": active_profile.id,
            "allow_unapproved": current_cfg.allow_unapproved_content,
            "is_owner": is_owner,
            "hints_enabled": current_cfg.sim_hints_enabled,
            "scenarios": [
                sc.to_public_dict(hints_enabled=current_cfg.sim_hints_enabled)
                for sc in scenarios
                if _can_access_simulation(sc.id, user)
            ],
        }

    @application.post("/api/owner/simulations/{scenario_id}/approve")
    async def approve_simulation_route(
        scenario_id: str,
        request: Request,
        profile: str | None = None,
        user: SessionUser = Depends(get_current_user),
    ) -> dict[str, object]:
        """Owner-only action: approve a simulation scenario with timestamp and username."""
        require_owner(user)
        current_cfg: Settings = request.app.state.settings
        active_profile = _resolve_profile(profile)
        approver = user.username or user.display_name
        try:
            scenario = await asyncio.to_thread(
                approve_simulation_scenario,
                scenario_id,
                active_profile,
                approved_by=approver,
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
            ) from exc
        except FileNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
            ) from exc
        return scenario.to_public_dict(hints_enabled=current_cfg.sim_hints_enabled)

    @application.get("/api/simulations/{scenario_id}")
    async def get_simulation_route(
        scenario_id: str,
        request: Request,
        profile: str | None = None,
        user: SessionUser = Depends(get_current_user),
    ) -> dict[str, object]:
        """Return safe briefing metadata for one speaking simulation scenario."""
        current_cfg: Settings = request.app.state.settings
        active_profile = _resolve_profile(profile)
        if not _can_access_simulation(scenario_id, user):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Simulation scenario not found: '{scenario_id}'",
            )
        try:
            scenario = await asyncio.to_thread(
                load_simulation_scenario,
                scenario_id,
                active_profile,
                current_cfg,
                include_drafts=(user.role == "owner"),
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
            ) from exc
        except FileNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
            ) from exc
        except PermissionError as exc:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)
            ) from exc
        return scenario.to_public_dict(hints_enabled=current_cfg.sim_hints_enabled)

    @application.websocket("/ws/simulation/{scenario_id}")
    async def simulation_websocket(websocket: WebSocket, scenario_id: str) -> None:
        """Run an authenticated, seat-capped real-life speaking simulation over WS."""
        await websocket.accept()
        user = get_websocket_user(websocket)
        if user is None:
            await _send_ws_error(websocket, "unauthorized", "Authentication required.")
            await websocket.close(code=1008)
            return

        current_cfg: Settings = websocket.app.state.settings
        limiter: SessionLimiter = websocket.app.state.limiter
        llm: LLMProvider = websocket.app.state.llm_provider
        stt: STTProvider = websocket.app.state.stt_provider
        tts: TTSProvider = websocket.app.state.tts_provider
        safety: SafetyProvider = websocket.app.state.safety_provider
        voice_pool = websocket.app.state.voice_pool
        db_factory = websocket.app.state.db_session_factory
        req_profile_id = (websocket.query_params.get("profile") or "").strip() or None
        try:
            active_profile = _resolve_profile(req_profile_id)
        except HTTPException as exc:
            await _send_ws_error(websocket, "invalid_profile", str(exc.detail))
            await websocket.close(code=1008)
            return

        if not _can_access_simulation(scenario_id, user):
            await _send_ws_error(
                websocket,
                "not_found",
                f"Simulation scenario not found: '{scenario_id}'",
            )
            await websocket.close(code=1008)
            return

        try:
            scenario = await asyncio.to_thread(
                load_simulation_scenario, scenario_id, active_profile, current_cfg
            )
        except ValueError as exc:
            await _send_ws_error(websocket, "invalid_scenario", str(exc))
            await websocket.close(code=1008)
            return
        except FileNotFoundError as exc:
            await _send_ws_error(websocket, "not_found", str(exc))
            await websocket.close(code=1008)
            return
        except PermissionError as exc:
            await _send_ws_error(websocket, "forbidden", str(exc))
            await websocket.close(code=1008)
            return

        db_session_id: str | None = None
        transcript_turns: list[tuple[str, str, str]] = []
        pending_interim = [""]
        sim_session: SimulationSession | None = None
        report_sent = False

        async def _send_sim_state(step: Any, *, include_voice: bool = False) -> None:
            payload_out: dict[str, Any] = {
                "type": "state",
                "phase": step.phase,
                "learner_turns": step.learner_turns,
                "max_turns": step.max_turns,
                "goals": step.goals,
                "talk_share": step.talk_share,
            }
            if include_voice and sim_session is not None:
                payload_out["voice_info"] = _build_voice_info(
                    sim_session.voice_assignment, tts
                )
            await websocket.send_json(payload_out)

        async def _finish_and_send_report() -> None:
            nonlocal report_sent
            if report_sent or sim_session is None:
                return
            report_sent = True
            report = await generate_simulation_report(
                session=sim_session,
                turns=transcript_turns,
                llm=llm,
                settings=current_cfg,
            )
            if db_session_id is not None:
                await asyncio.to_thread(
                    save_report_and_finish_session,
                    db_factory,
                    session_id=db_session_id,
                    report_json=report.model_dump_json(),
                    status="completed",
                )
            await websocket.send_json(
                {
                    "type": "sim_report",
                    "session_id": db_session_id,
                    "data": report.model_dump(),
                }
            )

        async def _handle_sim_user_text(raw_user_text: str) -> None:
            assert sim_session is not None
            clean_text = raw_user_text.strip()
            if not clean_text:
                return
            if len(clean_text) > current_cfg.ws_max_text_chars:
                await _send_ws_error(
                    websocket,
                    "payload_too_large",
                    f"Message exceeds {current_cfg.ws_max_text_chars} characters.",
                )
                return
            if current_cfg.safety_check_enabled:
                try:
                    check = await safety.check(clean_text)
                except ProviderError:
                    check = None
                if check is not None and not check.safe:
                    await _send_ws_error(
                        websocket,
                        "unsafe_input",
                        "Bitte bleiben Sie freundlich im Gespräch.",
                    )
                    return
            if db_session_id is not None and pending_interim[0]:
                await asyncio.to_thread(
                    record_turn,
                    db_factory,
                    session_id=db_session_id,
                    part="SIM",
                    speaker="user",
                    text=pending_interim[0],
                    source="interim",
                )
                pending_interim[0] = ""
            transcript_turns.append(("SIM", "user", clean_text))
            if db_session_id is not None:
                await asyncio.to_thread(
                    record_turn,
                    db_factory,
                    session_id=db_session_id,
                    part="SIM",
                    speaker="user",
                    text=clean_text,
                    source="stt",
                )
            await websocket.send_json({"type": "user_final", "text": clean_text})
            step = await sim_session.handle_user_turn(clean_text)
            await _send_sim_state(step)
            if step.bot_text:
                speak_flag, audio_url = await _synthesize_bot_reply(
                    tts,
                    step.bot_text,
                    "partner",
                    True,
                    sim_session.voice_assignment,
                    logger,
                )
                transcript_turns.append(("SIM", "partner", step.bot_text))
                if db_session_id is not None:
                    await asyncio.to_thread(
                        record_turn,
                        db_factory,
                        session_id=db_session_id,
                        part="SIM",
                        speaker="partner",
                        text=step.bot_text,
                        source="bot",
                    )
                await websocket.send_json(
                    {
                        "type": "bot",
                        "role": "partner",
                        "text": step.bot_text,
                        "speak": speak_flag,
                        "audio_url": audio_url,
                    }
                )
            if step.phase == "FINISHED":
                await _finish_and_send_report()

        try:
            async with limiter.hold():
                if (
                    isinstance(tts, PiperTTSProvider)
                    and not tts.available
                    and tts.unavailable_reason is None
                ):
                    await tts.start()
                piper_active = isinstance(tts, PiperTTSProvider) and tts.available
                active_pool = (
                    tts.voice_pool if isinstance(tts, PiperTTSProvider) else voice_pool
                )
                voice_assignment = assign_persona_voice(
                    scenario, active_pool, piper_available=piper_active
                )
                if (
                    isinstance(tts, PiperTTSProvider)
                    and tts.available
                    and voice_assignment.partner.voice_id
                ):
                    await tts.preload_voices([voice_assignment.partner.voice_id])

                sim_session = SimulationSession(
                    display_name=user.display_name,
                    scenario=scenario,
                    settings=current_cfg,
                    llm=llm,
                    voice_assignment=voice_assignment,
                    profile=active_profile,
                )
                await websocket.send_json(
                    {
                        "type": "state",
                        "phase": "READY",
                        "learner_turns": 0,
                        "max_turns": sim_session.max_turns,
                        "goals": sim_session._goals_snapshot(),
                        "talk_share": sim_session._talk_summary(),
                        "voice_info": _build_voice_info(voice_assignment, tts),
                    }
                )

                while True:
                    message = await websocket.receive()
                    if message["type"] == "websocket.disconnect":
                        break

                    if message.get("bytes") is not None:
                        raw_bytes = message["bytes"]
                        if len(raw_bytes) > current_cfg.ws_max_audio_bytes:
                            await _send_ws_error(
                                websocket,
                                "payload_too_large",
                                "Audio utterance exceeds maximum allowed size.",
                            )
                            continue
                        if len(raw_bytes) < current_cfg.ws_min_audio_bytes:
                            await _send_ws_error(
                                websocket,
                                "audio_too_short",
                                "Audio clip was too short; please speak a little longer.",
                            )
                            continue
                        if not (
                            len(raw_bytes) >= 12
                            and raw_bytes[:4] == b"RIFF"
                            and raw_bytes[8:12] == b"WAVE"
                        ):
                            await _send_ws_error(
                                websocket,
                                "invalid_audio",
                                "Audio must be encoded as WAV.",
                            )
                            continue
                        try:
                            transcript = (
                                await stt.transcribe(
                                    raw_bytes,
                                    language=(
                                        None
                                        if cfg.stt_auto_detect_language
                                        else active_profile.locale.stt_language
                                    ),
                                )
                            ).strip()
                        except (ProviderError, NotImplementedError):
                            await _send_ws_error(
                                websocket,
                                "stt_error",
                                "Could not transcribe your speech right now; please try again.",
                            )
                            continue
                        if not transcript:
                            await _send_ws_error(
                                websocket,
                                "empty_transcript",
                                "No speech detected; please try speaking again.",
                            )
                            continue
                        await _handle_sim_user_text(transcript)
                        continue

                    raw_text = message.get("text")
                    if raw_text is None:
                        continue
                    try:
                        payload = json.loads(raw_text)
                    except json.JSONDecodeError:
                        await _send_ws_error(
                            websocket, "invalid_frame", "Malformed JSON message."
                        )
                        continue
                    if not isinstance(payload, dict) or not isinstance(
                        payload.get("type"), str
                    ):
                        await _send_ws_error(
                            websocket,
                            "invalid_frame",
                            "WebSocket message must be a JSON object with string 'type'.",
                        )
                        continue

                    msg_type = payload["type"]
                    if msg_type == "start":
                        if db_session_id is None:
                            db_session_id = await asyncio.to_thread(
                                create_exam_session,
                                db_factory,
                                display_name=user.display_name,
                                profile_id=active_profile.id,
                                kind="simulation",
                                scenario_id=scenario.id,
                                voice_seed=voice_assignment.seed,
                                voice_assignment_json=voice_assignment.to_json(),
                            )
                        step = sim_session.start()
                        await _send_sim_state(step, include_voice=True)
                        if step.bot_text:
                            speak_flag, audio_url = await _synthesize_bot_reply(
                                tts,
                                step.bot_text,
                                "partner",
                                True,
                                sim_session.voice_assignment,
                                logger,
                            )
                            transcript_turns.append(("SIM", "partner", step.bot_text))
                            if db_session_id is not None:
                                await asyncio.to_thread(
                                    record_turn,
                                    db_factory,
                                    session_id=db_session_id,
                                    part="SIM",
                                    speaker="partner",
                                    text=step.bot_text,
                                    source="bot",
                                )
                            await websocket.send_json(
                                {
                                    "type": "bot",
                                    "role": "partner",
                                    "text": step.bot_text,
                                    "speak": speak_flag,
                                    "audio_url": audio_url,
                                }
                            )
                    elif msg_type == "interim":
                        interim_text = payload.get("text", "")
                        if isinstance(interim_text, str) and interim_text.strip():
                            pending_interim[0] = interim_text.strip()[
                                : current_cfg.ws_max_text_chars
                            ]
                    elif msg_type == "user_text":
                        text_val = payload.get("text", "")
                        if not isinstance(text_val, str) or not text_val.strip():
                            await _send_ws_error(
                                websocket,
                                "invalid_frame",
                                "Message text cannot be empty.",
                            )
                            continue
                        await _handle_sim_user_text(text_val)
                    elif msg_type == "repeat":
                        if not sim_session.last_bot_text:
                            await _send_ws_error(
                                websocket,
                                "nothing_to_repeat",
                                "There is no previous line to repeat yet.",
                            )
                        else:
                            speak_flag, audio_url = await _synthesize_bot_reply(
                                tts,
                                sim_session.last_bot_text,
                                "partner",
                                True,
                                sim_session.voice_assignment,
                                logger,
                            )
                            await websocket.send_json(
                                {
                                    "type": "bot",
                                    "role": "partner",
                                    "text": sim_session.last_bot_text,
                                    "speak": speak_flag,
                                    "audio_url": audio_url,
                                }
                            )
                    elif msg_type == "end":
                        step = sim_session.end()
                        await _send_sim_state(step)
                        await _finish_and_send_report()
                    else:
                        await _send_ws_error(
                            websocket,
                            "unknown_type",
                            f"Unsupported message type: {msg_type}",
                        )
        except SessionLimitError as exc:
            await _send_ws_error(websocket, "session_cap_reached", str(exc))
            await websocket.close(code=1013)
        except WebSocketDisconnect:
            pass
        finally:
            if db_session_id is not None and not report_sent:
                await asyncio.to_thread(
                    mark_session_ended,
                    db_factory,
                    session_id=db_session_id,
                    status="abandoned",
                )

    @application.websocket("/ws/exam")
    async def exam_websocket(websocket: WebSocket) -> None:
        """Run an authenticated, seat-capped exam session over WebSocket."""
        await websocket.accept()
        user = get_websocket_user(websocket)
        if user is None:
            await _send_ws_error(websocket, "unauthorized", "Authentication required.")
            await websocket.close(code=1008)
            return

        limiter: SessionLimiter = websocket.app.state.limiter
        llm: LLMProvider = websocket.app.state.llm_provider
        stt: STTProvider = websocket.app.state.stt_provider
        tts: TTSProvider = websocket.app.state.tts_provider
        safety: SafetyProvider = websocket.app.state.safety_provider
        voice_pool = websocket.app.state.voice_pool
        db_factory = websocket.app.state.db_session_factory
        mock_id = (websocket.query_params.get("mock_id") or "").strip() or None
        req_profile_id = (websocket.query_params.get("profile") or "").strip() or None
        try:
            active_profile = _resolve_profile(req_profile_id)
        except HTTPException as exc:
            await _send_ws_error(websocket, "invalid_profile", str(exc.detail))
            await websocket.close(code=1008)
            return
        card_bank = _card_bank_for(active_profile)
        db_session_id: str | None = None
        transcript_turns: list[tuple[str, str, str]] = []
        pending_interim = [""]
        session: ExamSession | None = None
        voice_assignment: SpeakingVoiceAssignment | None = None

        try:
            async with limiter.hold():
                logger.info(
                    "Exam seat acquired (display_name=%s, active=%d/%d)",
                    user.display_name,
                    limiter.active_count,
                    limiter.capacity,
                )
                if (
                    isinstance(tts, PiperTTSProvider)
                    and not tts.available
                    and tts.unavailable_reason is None
                ):
                    await tts.start()

                piper_active = isinstance(tts, PiperTTSProvider) and tts.available
                active_pool = (
                    tts.voice_pool if isinstance(tts, PiperTTSProvider) else voice_pool
                )
                voice_assignment = assign_speaking_voices(
                    active_pool,
                    cfg,
                    piper_available=piper_active,
                    profile=active_profile,
                )
                if isinstance(tts, PiperTTSProvider) and tts.available:
                    preload_ids = [
                        vid
                        for vid in (
                            voice_assignment.examiner.voice_id,
                            voice_assignment.partner.voice_id,
                        )
                        if vid is not None
                    ]
                    await tts.preload_voices(preload_ids)

                card_history = await asyncio.to_thread(
                    get_user_card_last_used,
                    db_factory,
                    display_name=user.display_name,
                    profile_id=active_profile.id,
                )
                chosen_cards = pick_session_cards(
                    card_bank,
                    last_used=card_history,
                    allow_unapproved=cfg.allow_unapproved_content,
                )
                session = ExamSession(
                    display_name=user.display_name,
                    settings=cfg,
                    llm=llm,
                    cards=chosen_cards,
                    voice_assignment=voice_assignment,
                    profile=active_profile,
                )
                await websocket.send_json(
                    {
                        "type": "state",
                        "part": session.part.value,
                        "card": None,
                        "progress": {},
                        "talk_share": session.talk_share.summary(
                            cfg.min_user_talk_share
                        ),
                        "voice_info": _build_voice_info(voice_assignment, tts),
                    }
                )

                while True:
                    message = await websocket.receive()
                    if message["type"] == "websocket.disconnect":
                        break

                    if message.get("bytes") is not None:
                        raw_bytes = message["bytes"]
                        if len(raw_bytes) > cfg.ws_max_audio_bytes:
                            await _send_ws_error(
                                websocket,
                                "payload_too_large",
                                "Audio utterance exceeds maximum allowed size.",
                            )
                            continue
                        if len(raw_bytes) < cfg.ws_min_audio_bytes:
                            await _send_ws_error(
                                websocket,
                                "audio_too_short",
                                "Audio clip was too short; please speak a little longer.",
                            )
                            continue
                        if not (
                            len(raw_bytes) >= 12
                            and raw_bytes[:4] == b"RIFF"
                            and raw_bytes[8:12] == b"WAVE"
                        ):
                            await _send_ws_error(
                                websocket,
                                "invalid_audio",
                                "Audio must be encoded as WAV.",
                            )
                            continue
                        turn_started = time.perf_counter()
                        try:
                            stt_started = time.perf_counter()
                            transcript = (
                                await stt.transcribe(
                                    raw_bytes,
                                    language=(
                                        None
                                        if cfg.stt_auto_detect_language
                                        else active_profile.locale.stt_language
                                    ),
                                )
                            ).strip()
                            stt_ms = (time.perf_counter() - stt_started) * 1000.0
                        except ProviderError as exc:
                            logger.warning("STT transcription failed: %s", exc)
                            await _send_ws_error(
                                websocket,
                                "stt_error",
                                "Could not transcribe your speech right now; please try again.",
                            )
                            continue
                        except NotImplementedError as exc:
                            await _send_ws_error(
                                websocket,
                                "stt_unavailable",
                                str(exc),
                            )
                            continue

                        if not transcript:
                            await _send_ws_error(
                                websocket,
                                "empty_transcript",
                                "No speech detected; please try speaking again.",
                            )
                            continue

                        await _process_user_text(
                            websocket,
                            session,
                            safety,
                            tts,
                            llm,
                            db_factory,
                            db_session_id,
                            transcript_turns,
                            pending_interim,
                            cfg,
                            transcript,
                            logger,
                            stt_ms=stt_ms,
                            turn_started_at=turn_started,
                            mock_id=mock_id,
                        )
                        continue

                    raw_text = message.get("text")
                    if raw_text is None:
                        continue

                    if len(raw_text) > cfg.ws_max_text_chars * 2:
                        await _send_ws_error(
                            websocket,
                            "payload_too_large",
                            "Message exceeds maximum allowed length.",
                        )
                        continue

                    try:
                        payload = json.loads(raw_text)
                    except json.JSONDecodeError:
                        await _send_ws_error(
                            websocket,
                            "invalid_frame",
                            "Malformed JSON message.",
                        )
                        continue

                    if not isinstance(payload, dict) or not isinstance(
                        payload.get("type"), str
                    ):
                        await _send_ws_error(
                            websocket,
                            "invalid_frame",
                            "WebSocket message must be a JSON object with a string 'type'.",
                        )
                        continue

                    msg_type = payload["type"]

                    if msg_type == "start":
                        if db_session_id is None and session.part == ExamPart.LOBBY:
                            db_session_id = await asyncio.to_thread(
                                create_exam_session,
                                db_factory,
                                display_name=user.display_name,
                                profile_id=active_profile.id,
                                voice_seed=(
                                    voice_assignment.seed if voice_assignment else None
                                ),
                                voice_assignment_json=(
                                    voice_assignment.to_json()
                                    if voice_assignment
                                    else None
                                ),
                                card_assignment_json=json.dumps(
                                    {
                                        "teil1": session.cards.teil1.id,
                                        "teil2": session.cards.teil2.id,
                                        "teil3": session.cards.teil3.id,
                                    }
                                ),
                            )
                            if mock_id:
                                await asyncio.to_thread(
                                    link_sprechen_session_to_mock,
                                    db_factory,
                                    mock_id=mock_id,
                                    display_name=user.display_name,
                                    session_id=db_session_id,
                                )
                        result = await session.start()
                        await _persist_and_send_step_result(
                            websocket,
                            session,
                            result,
                            cfg,
                            tts,
                            llm,
                            db_factory,
                            db_session_id,
                            transcript_turns,
                            logger,
                            part_for_bot=result.part.value,
                            mock_id=mock_id,
                        )
                    elif msg_type == "interim":
                        interim_text = payload.get("text", "")
                        if (
                            not isinstance(interim_text, str)
                            or len(interim_text) > cfg.ws_max_text_chars
                        ):
                            await _send_ws_error(
                                websocket,
                                "payload_too_large",
                                "Interim transcript exceeds maximum length.",
                            )
                        elif interim_text.strip():
                            pending_interim[0] = interim_text.strip()
                    elif msg_type == "metrics":
                        event_name = payload.get("event", "")
                        latency_val = payload.get("latency_ms")
                        if (
                            isinstance(event_name, str)
                            and isinstance(latency_val, (int, float))
                            and latency_val >= 0
                        ):
                            logger.info(
                                "Client turn latency (part=%s, event=%s, latency_ms=%.0f)",
                                session.part.value,
                                event_name[:64],
                                float(latency_val),
                            )
                    elif msg_type == "user_text":
                        text_val = payload.get("text", "")
                        if not isinstance(text_val, str) or not text_val.strip():
                            await _send_ws_error(
                                websocket,
                                "invalid_frame",
                                "Message text cannot be empty.",
                            )
                            continue
                        await _process_user_text(
                            websocket,
                            session,
                            safety,
                            tts,
                            llm,
                            db_factory,
                            db_session_id,
                            transcript_turns,
                            pending_interim,
                            cfg,
                            text_val,
                            logger,
                            turn_started_at=time.perf_counter(),
                            mock_id=mock_id,
                        )
                    elif msg_type == "repeat":
                        turns = session.repeat_last()
                        if not turns:
                            await _send_ws_error(
                                websocket,
                                "nothing_to_repeat",
                                "There is no previous prompt to repeat yet.",
                            )
                        else:
                            for turn in turns:
                                speak_flag, audio_url = await _synthesize_bot_reply(
                                    tts,
                                    turn.text,
                                    turn.role,
                                    turn.speak,
                                    session.voice_assignment,
                                    logger,
                                )
                                await websocket.send_json(
                                    {
                                        "type": "bot",
                                        "role": turn.role,
                                        "text": turn.text,
                                        "speak": speak_flag,
                                        "audio_url": audio_url,
                                    }
                                )
                    elif msg_type == "skip_card":
                        prev_part = session.part.value
                        result = await session.skip_card()
                        await _persist_and_send_step_result(
                            websocket,
                            session,
                            result,
                            cfg,
                            tts,
                            llm,
                            db_factory,
                            db_session_id,
                            transcript_turns,
                            logger,
                            part_for_bot=(
                                result.part.value
                                if result.part != ExamPart.FINISHED
                                else prev_part
                            ),
                            mock_id=mock_id,
                        )
                    elif msg_type == "end":
                        prev_part = session.part.value
                        result = await session.end()
                        await _persist_and_send_step_result(
                            websocket,
                            session,
                            result,
                            cfg,
                            tts,
                            llm,
                            db_factory,
                            db_session_id,
                            transcript_turns,
                            logger,
                            part_for_bot=prev_part,
                            mock_id=mock_id,
                        )
                    else:
                        await _send_ws_error(
                            websocket,
                            "unknown_type",
                            f"Unsupported message type: {msg_type}",
                        )
        except SessionLimitError as exc:
            logger.info(
                "Exam seat refused for display_name=%s: capacity reached",
                user.display_name,
            )
            await _send_ws_error(websocket, "session_cap_reached", str(exc))
            await websocket.close(code=1013)
        except WebSocketDisconnect:
            pass
        finally:
            if (
                db_session_id is not None
                and session is not None
                and session.part not in (ExamPart.FINISHED, ExamPart.REPORT)
            ):
                await asyncio.to_thread(
                    mark_session_ended,
                    db_factory,
                    session_id=db_session_id,
                    status="abandoned",
                )
            logger.info(
                "Exam WS closed (display_name=%s, active=%d/%d)",
                user.display_name,
                limiter.active_count,
                limiter.capacity,
            )

    logger.info("FastAPI app initialized (env=%s)", cfg.app_env)
    return application


app = create_app()
