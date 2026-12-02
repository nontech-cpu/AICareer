import json
from datetime import timedelta
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any, Dict, List, Optional

import jwt
import pycountry
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import EngineContainer, get_current_user, get_engines
from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    generate_numeric_otp,
    hash_password,
    hash_secret,
    normalize_phone_number,
    utc_now,
    verify_hashed_secret,
    verify_password,
)
from app.db.models import (
    AuditLog,
    CareerPlan,
    Cohort,
    CompanyWorkspace,
    ConceptRating,
    DiscoverySession,
    Institution,
    OTPChallenge,
    RefreshSession,
    StudentProfile,
    SystemPreferenceCatalog,
    User,
    UserDynamicSkill,
)
from app.db.session import get_db

router = APIRouter(prefix="/auth", tags=["auth"])


async def _compute_journey_state(db: AsyncSession, user: User) -> Dict[str, Any]:
    if user.role == "INSTITUTION_ADMIN" and user.institution_id:
        inst = (await db.execute(select(Institution).where(Institution.id == user.institution_id))).scalar_one_or_none()
        inst_type = inst.institution_type if inst else "COLLEGE"
        portal_route = "/school/dashboard" if inst_type == "SCHOOL" else "/campus/dashboard"
        return {
            "onboarding_path": "INSTITUTION",
            "is_profile_confirmed": True,
            "discovery_status": "NOT_APPLICABLE",
            "dynamic_skills_count": 0,
            "has_coding_skills": False,
            "ratings_count": 0,
            "plan_configured": False,
            "journey_stage": "DASHBOARD",
            "resume_route": portal_route,
            "portal_route": portal_route,
            "institution_id": user.institution_id,
            "institution_type": inst_type,
            "institution_name": inst.name if inst else "",
            "company_id": None,
            "company_name": "",
            "learner_segment": user.learner_segment,
        }

    if user.role == "RECRUITER" and user.company_id:
        comp = (await db.execute(select(CompanyWorkspace).where(CompanyWorkspace.id == user.company_id))).scalar_one_or_none()
        return {
            "onboarding_path": "COMPANY",
            "is_profile_confirmed": True,
            "discovery_status": "NOT_APPLICABLE",
            "dynamic_skills_count": 0,
            "has_coding_skills": False,
            "ratings_count": 0,
            "plan_configured": False,
            "journey_stage": "DASHBOARD",
            "resume_route": "/company/dashboard",
            "portal_route": "/company/dashboard",
            "institution_id": None,
            "institution_type": None,
            "institution_name": "",
            "company_id": user.company_id,
            "company_name": comp.name if comp else "",
            "learner_segment": user.learner_segment,
        }

    user_id = user.id
    profile = (await db.execute(select(StudentProfile).where(StudentProfile.user_id == user_id))).scalar_one_or_none()
    session = (
        await db.execute(
            select(DiscoverySession)
            .where(DiscoverySession.user_id == user_id)
            .order_by(DiscoverySession.created_at.desc())
        )
    ).scalars().first()
    dyn_skills = (
        await db.execute(select(UserDynamicSkill).where(UserDynamicSkill.user_id == user_id))
    ).scalars().all()
    dyn_count = len(dyn_skills)
    has_coding_skills = any(ds.assessment_mode == "CODING_CLI" for ds in dyn_skills)
    ratings_count = (
        await db.execute(select(func.count(ConceptRating.id)).where(ConceptRating.user_id == user_id))
    ).scalar_one()
    active_plan = (
        await db.execute(
            select(CareerPlan).where(CareerPlan.user_id == user_id, CareerPlan.is_active == True)  # noqa: E712
        )
    ).scalars().first()

    onboarding_path = profile.onboarding_path if profile else "UNSET"
    discovery_status = session.status if session else "NOT_STARTED"
    if onboarding_path == "UNSET":
        journey_stage = "ONBOARDING"
        resume_route = "/onboarding"
    elif discovery_status != "COMPLETED":
        journey_stage = "DISCOVERY"
        resume_route = "/discovery"
    elif ratings_count == 0:
        journey_stage = "REFINE"
        resume_route = "/refine"
    else:
        journey_stage = "DASHBOARD"
        resume_route = "/dashboard"

    inst_name = ""
    inst_type = None
    if user.institution_id:
        inst = (await db.execute(select(Institution).where(Institution.id == user.institution_id))).scalar_one_or_none()
        if inst:
            inst_name = inst.name
            inst_type = inst.institution_type

    return {
        "onboarding_path": onboarding_path,
        "is_profile_confirmed": profile.is_profile_confirmed if profile else False,
        "discovery_status": discovery_status,
        "dynamic_skills_count": int(dyn_count),
        "has_coding_skills": has_coding_skills,
        "ratings_count": int(ratings_count),
        "plan_configured": bool(active_plan and active_plan.is_timeline_configured),
        "journey_stage": journey_stage,
        "resume_route": resume_route,
        "portal_route": resume_route,
        "institution_id": user.institution_id,
        "institution_type": inst_type,
        "institution_name": inst_name,
        "company_id": None,
        "company_name": "",
        "learner_segment": user.learner_segment,
    }


async def _issue_auth_response(
    db: AsyncSession,
    user: User,
    *,
    is_new_user: bool = False,
    audit_action: str = "USER_LOGIN",
) -> Dict[str, Any]:
    settings = get_settings()
    now = utc_now()
    user.last_login_at = now
    await db.flush()

    refresh_session = RefreshSession(
        user_id=user.id,
        token_hash="",
        expires_at=now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    )
    db.add(refresh_session)
    await db.flush()

    refresh_tok = create_refresh_token(user.id, refresh_session.id)
    refresh_session.token_hash = hash_secret(refresh_tok)
    access_tok = create_access_token(user.id, user.role)

    db.add(AuditLog(user_id=user.id, action=audit_action, details_json={"is_new_user": is_new_user, "role": user.role}))
    await db.commit()

    journey = await _compute_journey_state(db, user)
    return {
        "access_token": access_tok,
        "refresh_token": refresh_tok,
        "token_type": "bearer",
        "is_new_user": is_new_user,
        "user": {
            "id": user.id,
            "email": user.email,
            "phone": user.phone_e164,
            "full_name": user.full_name,
            "preferred_language": user.preferred_language,
            "role": user.role,
            **journey,
        },
    }


class OTPRequestPayload(BaseModel):
    email: EmailStr


class OTPVerifyPayload(BaseModel):
    email: EmailStr
    otp_code: str = Field(min_length=4, max_length=12)
    full_name: Optional[str] = Field(default=None, max_length=200)
    phone: Optional[str] = Field(default=None, max_length=32)
    preferred_language: Optional[str] = Field(default=None, max_length=32)


class PasswordLoginPayload(BaseModel):
    email: EmailStr
    password: str = Field(min_length=4, max_length=128)


class InstitutionRegisterPayload(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    full_name: str = Field(min_length=2, max_length=200)
    institution_name: str = Field(min_length=2, max_length=200)
    institution_type: str = Field(default="COLLEGE", pattern="^(COLLEGE|SCHOOL)$")
    city: str = Field(default="", max_length=120)
    campus_hiring_mode: str = Field(
        default="TPO_ROUTED_HIRING",
        pattern="^(TPO_ROUTED_HIRING|PRIVATE_ONLY|OPEN_DIRECT_AFTER_GRADUATION)$",
    )


class CompanyRegisterPayload(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    full_name: str = Field(min_length=2, max_length=200)
    company_name: str = Field(min_length=2, max_length=200)
    city: str = Field(default="", max_length=120)
    industry: str = Field(default="", max_length=120)


class SessionPingPayload(BaseModel):
    seconds: int = Field(default=30, ge=1, le=300)


class RefreshPayload(BaseModel):
    refresh_token: str


class ProfilePrefUpdatePayload(BaseModel):
    full_name: Optional[str] = Field(default=None, max_length=200)
    phone: Optional[str] = Field(default=None, max_length=32)
    preferred_language: Optional[str] = Field(default=None, max_length=32)


@lru_cache
def _iso_world_languages() -> List[Dict[str, str]]:
    items: List[Dict[str, str]] = []
    for lang in pycountry.languages:
        code = getattr(lang, "alpha_2", None)
        if code and getattr(lang, "name", None):
            items.append({"code": code, "label": lang.name, "native_label": lang.name})
    items.sort(key=lambda x: x["label"])
    return items


def _build_all_preferred_languages(catalog_items: List[Dict[str, str]]) -> List[Dict[str, str]]:
    merged: List[Dict[str, str]] = []
    seen = set()
    for item in catalog_items:
        code = str(item.get("code", "")).strip()
        if code and code not in seen:
            seen.add(code)
            merged.append(
                {
                    "code": code,
                    "label": str(item.get("label", code)),
                    "native_label": str(item.get("native_label", item.get("label", code))),
                }
            )
    for item in _iso_world_languages():
        if item["code"] not in seen:
            seen.add(item["code"])
            merged.append(item)
    return merged


def _mask_email(email: str) -> str:
    local, _, domain = email.partition("@")
    if len(local) <= 2:
        return f"{local[0]}***@{domain}"
    return f"{local[:2]}***@{domain}"


@router.get("/preferences")
async def get_auth_preferences(db: Annotated[AsyncSession, Depends(get_db)]):
    settings = get_settings()
    row = (
        await db.execute(
            select(SystemPreferenceCatalog).where(SystemPreferenceCatalog.catalog_key == "preferred_languages")
        )
    ).scalar_one_or_none()
    all_langs = _build_all_preferred_languages(row.items_json if row else [])
    return {
        "preferred_languages": all_langs,
        "default_preferred_language": settings.DEFAULT_PREFERRED_LANGUAGE,
        "otp_provider": settings.OTP_PROVIDER,
    }


@router.get("/ui-locale")
async def get_ui_locale(
    db: Annotated[AsyncSession, Depends(get_db)],
    engines: Annotated[EngineContainer, Depends(get_engines)],
    lang: str = "en",
):
    settings = get_settings()
    base_path = Path(settings.KNOWLEDGE_DIR) / "ui_strings.json"
    base_strings: Dict[str, str] = json.loads(base_path.read_text(encoding="utf-8"))
    lang_code = (lang or "en").strip().lower()
    if lang_code == "en":
        return {"lang": "en", "strings": base_strings}

    cache_key = f"ui_locale_{lang_code}"
    cached = (
        await db.execute(
            select(SystemPreferenceCatalog).where(SystemPreferenceCatalog.catalog_key == cache_key)
        )
    ).scalar_one_or_none()
    if cached and cached.items_json:
        return {"lang": lang_code, "strings": cached.items_json[0]}

    # Dynamically translate via LLMGateway once and cache in DB for any world language
    try:
        sys_prompt = await engines.llm.get_system_prompt(db, "ui_locale_translator")
        translated = await engines.llm.generate_json(
            db,
            user_id=None,
            feature="ui_locale_translator",
            system_prompt=sys_prompt,
            user_payload={"target_language": lang_code, "strings": base_strings},
            use_reasoning=False,
        )
        if translated and isinstance(translated, dict):
            merged = {k: str(translated.get(k, v)) for k, v in base_strings.items()}
            db.add(SystemPreferenceCatalog(catalog_key=cache_key, items_json=[merged]))
            await db.commit()
            return {"lang": lang_code, "strings": merged}
    except Exception:
        pass

    return {"lang": lang_code, "strings": base_strings}


@router.post("/otp/request")
async def request_otp(
    body: OTPRequestPayload,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    engines: Annotated[EngineContainer, Depends(get_engines)],
):
    settings = get_settings()
    email_norm = body.email.strip().lower()
    client_ip = request.client.host if request.client else ""
    one_hour_ago = utc_now() - timedelta(hours=1)

    recent_count = (
        await db.execute(
            select(func.count(OTPChallenge.id)).where(
                OTPChallenge.destination == email_norm,
                OTPChallenge.created_at >= one_hour_ago,
            )
        )
    ).scalar_one()

    if recent_count >= settings.OTP_RATE_LIMIT_PER_HOUR:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="OTP rate limit exceeded for this address. Please try again later.",
        )

    code = generate_numeric_otp(settings.OTP_LENGTH)
    challenge = OTPChallenge(
        channel="EMAIL",
        destination=email_norm,
        otp_hash=hash_secret(f"{email_norm}:{code}"),
        request_ip=client_ip,
        expires_at=utc_now() + timedelta(seconds=settings.OTP_TTL_SECONDS),
    )
    db.add(challenge)
    await db.flush()

    dispatch_res = await engines.otp.send_otp("EMAIL", email_norm, code)
    db.add(AuditLog(action="OTP_REQUESTED", details_json={"channel": "EMAIL", "destination": email_norm}))
    await db.commit()

    resp = {
        "message": f"Verification code sent via {dispatch_res.channel} ({dispatch_res.provider}).",
        "expires_in_seconds": settings.OTP_TTL_SECONDS,
    }
    if dispatch_res.dev_preview_code and settings.APP_ENV in {"development", "test"}:
        resp["dev_preview_otp"] = dispatch_res.dev_preview_code
    return resp


@router.post("/otp/verify")
async def verify_otp(
    body: OTPVerifyPayload,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    settings = get_settings()
    email_norm = body.email.strip().lower()
    now = utc_now()

    challenge = (
        await db.execute(
            select(OTPChallenge)
            .where(OTPChallenge.destination == email_norm, OTPChallenge.consumed_at.is_(None))
            .order_by(OTPChallenge.created_at.desc())
        )
    ).scalars().first()

    if not challenge:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No active OTP found. Request a new code.")

    exp = challenge.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=now.tzinfo)
    if exp < now:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="OTP has expired. Request a new code.")

    if challenge.attempts >= settings.OTP_MAX_ATTEMPTS:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Maximum OTP attempts exceeded.")

    challenge.attempts += 1
    if not verify_hashed_secret(f"{email_norm}:{body.otp_code.strip()}", challenge.otp_hash):
        await db.commit()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid verification code.")

    phone_e164: Optional[str] = None
    if body.phone:
        try:
            phone_e164 = normalize_phone_number(body.phone)
        except ValueError:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid phone number format.")

    # Validate preferred language against DB catalog + ISO world languages
    pref_lang = (body.preferred_language or settings.DEFAULT_PREFERRED_LANGUAGE).strip()
    lang_catalog = (
        await db.execute(
            select(SystemPreferenceCatalog).where(SystemPreferenceCatalog.catalog_key == "preferred_languages")
        )
    ).scalar_one_or_none()
    all_langs = _build_all_preferred_languages(lang_catalog.items_json if lang_catalog else [])
    allowed_codes = {item["code"] for item in all_langs}
    if pref_lang not in allowed_codes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported preferred_language")

    phone_owner = (
        await db.execute(select(User).where(User.phone_e164 == phone_e164))
    ).scalar_one_or_none() if phone_e164 else None

    if phone_owner and phone_owner.email != email_norm:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"This phone number is already linked to account {_mask_email(phone_owner.email)}. Sign in with that email or use a different phone number.",
        )

    challenge.consumed_at = now
    is_new_user = False
    clean_name = (body.full_name or "").strip()

    if phone_owner:
        # Returning student identified cleanly by unique phone + email -> resume exact saved progress
        user = phone_owner
        if not user.full_name and clean_name:
            user.full_name = clean_name
        if body.preferred_language:
            user.preferred_language = pref_lang
    else:
        email_users = (
            await db.execute(select(User).where(User.email == email_norm).order_by(User.created_at.desc()))
        ).scalars().all()

        if phone_e164:
            # New phone number never seen before! Reuse only a phone-less legacy row on this email;
            # if existing row(s) already belong to a DIFFERENT phone number, create an isolated new profile!
            legacy_no_phone = next((u for u in email_users if not u.phone_e164), None)
            if legacy_no_phone and (not clean_name or not legacy_no_phone.full_name or legacy_no_phone.full_name.lower() == clean_name.lower()):
                user = legacy_no_phone
                user.phone_e164 = phone_e164
                if not user.full_name and clean_name:
                    user.full_name = clean_name
                if body.preferred_language:
                    user.preferred_language = pref_lang
            else:
                is_new_user = True
                user = User(
                    email=email_norm,
                    phone_e164=phone_e164,
                    full_name=clean_name,
                    preferred_language=pref_lang,
                    role="STUDENT",
                )
                db.add(user)
                await db.flush()
                db.add(StudentProfile(user_id=user.id))
        else:
            # Email-only login (no phone entered): resume matching name or latest profile on this email
            matched_email_user = (
                next((u for u in email_users if clean_name and u.full_name.lower() == clean_name.lower()), None)
                or (email_users[0] if email_users else None)
            )
            if matched_email_user:
                user = matched_email_user
                if not user.full_name and clean_name:
                    user.full_name = clean_name
                if body.preferred_language:
                    user.preferred_language = pref_lang
            else:
                is_new_user = True
                user = User(
                    email=email_norm,
                    phone_e164=None,
                    full_name=clean_name,
                    preferred_language=pref_lang,
                    role="STUDENT",
                )
                db.add(user)
                await db.flush()
                db.add(StudentProfile(user_id=user.id))

    return await _issue_auth_response(db, user, is_new_user=is_new_user, audit_action="USER_LOGIN")


def _slugify_code(raw: str, prefix: str) -> str:
    cleaned = "".join(ch if ch.isalnum() else "-" for ch in (raw or "").strip().lower()).strip("-")
    while "--" in cleaned:
        cleaned = cleaned.replace("--", "-")
    base = (cleaned or prefix)[:40]
    return f"{base}-{generate_numeric_otp(4)}"


@router.post("/password/login")
async def login_with_password(body: PasswordLoginPayload, db: Annotated[AsyncSession, Depends(get_db)]):
    email_norm = body.email.strip().lower()
    raw_pw = body.password
    trimmed_pw = raw_pw.strip()
    users = (
        await db.execute(select(User).where(User.email == email_norm, User.is_active == True))  # noqa: E712
    ).scalars().all()
    matched = next(
        (
            u
            for u in users
            if verify_password(raw_pw, u.password_hash)
            or (trimmed_pw != raw_pw and verify_password(trimmed_pw, u.password_hash))
        ),
        None,
    )
    if not matched:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    return await _issue_auth_response(db, matched, is_new_user=False, audit_action="PASSWORD_LOGIN")


@router.post("/institution/register")
async def register_institution(body: InstitutionRegisterPayload, db: Annotated[AsyncSession, Depends(get_db)]):
    email_norm = body.email.strip().lower()
    existing = (
        await db.execute(
            select(User).where(User.email == email_norm, User.role == "INSTITUTION_ADMIN")
        )
    ).scalar_one_or_none()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An institution admin account already exists for this email. Please sign in.",
        )

    inst = Institution(
        name=body.institution_name.strip(),
        institution_type=body.institution_type.upper(),
        code=_slugify_code(body.institution_name, body.institution_type.lower()),
        city=body.city.strip(),
        official_domain=email_norm.split("@")[-1],
        campus_hiring_mode="PRIVATE_ONLY" if body.institution_type.upper() == "SCHOOL" else body.campus_hiring_mode,
        seat_limit=10000,
    )
    db.add(inst)
    await db.flush()

    admin_user = User(
        email=email_norm,
        full_name=body.full_name.strip(),
        preferred_language="en",
        role="INSTITUTION_ADMIN",
        password_hash=hash_password(body.password),
        learner_segment="NONE",
        institution_id=inst.id,
    )
    db.add(admin_user)
    await db.flush()
    return await _issue_auth_response(db, admin_user, is_new_user=True, audit_action="INSTITUTION_REGISTERED")


@router.post("/company/register")
async def register_company(body: CompanyRegisterPayload, db: Annotated[AsyncSession, Depends(get_db)]):
    email_norm = body.email.strip().lower()
    existing = (
        await db.execute(select(User).where(User.email == email_norm, User.role == "RECRUITER"))
    ).scalar_one_or_none()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A company recruiter account already exists for this email. Please sign in.",
        )

    comp = CompanyWorkspace(
        name=body.company_name.strip(),
        code=_slugify_code(body.company_name, "comp"),
        city=body.city.strip(),
        industry=body.industry.strip(),
    )
    db.add(comp)
    await db.flush()

    recruiter = User(
        email=email_norm,
        full_name=body.full_name.strip(),
        preferred_language="en",
        role="RECRUITER",
        password_hash=hash_password(body.password),
        learner_segment="NONE",
        company_id=comp.id,
    )
    db.add(recruiter)
    await db.flush()
    return await _issue_auth_response(db, recruiter, is_new_user=True, audit_action="COMPANY_REGISTERED")


@router.post("/session-ping")
async def session_ping(
    body: SessionPingPayload,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    user.total_session_seconds = int(user.total_session_seconds or 0) + int(body.seconds)
    await db.commit()
    return {"total_session_seconds": user.total_session_seconds}


@router.post("/refresh")
async def refresh_tokens(body: RefreshPayload, db: Annotated[AsyncSession, Depends(get_db)]):
    try:
        payload = decode_token(body.refresh_token, expected_type="refresh")
    except jwt.PyJWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")

    session_row = (
        await db.execute(
            select(RefreshSession).where(
                RefreshSession.id == payload.get("sid"),
                RefreshSession.revoked_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if not session_row or not verify_hashed_secret(body.refresh_token, session_row.token_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh session expired or revoked")

    user = (await db.execute(select(User).where(User.id == session_row.user_id))).scalar_one_or_none()
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User inactive")

    return {"access_token": create_access_token(user.id, user.role), "token_type": "bearer"}


@router.get("/me")
async def get_me(user: Annotated[User, Depends(get_current_user)], db: Annotated[AsyncSession, Depends(get_db)]):
    journey = await _compute_journey_state(db, user)
    return {
        "id": user.id,
        "email": user.email,
        "phone": user.phone_e164,
        "full_name": user.full_name,
        "preferred_language": user.preferred_language,
        "role": user.role,
        **journey,
    }


@router.patch("/me")
async def update_me(
    body: ProfilePrefUpdatePayload,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    if body.full_name is not None:
        user.full_name = body.full_name.strip()
    if body.phone is not None:
        try:
            user.phone_e164 = normalize_phone_number(body.phone)
        except ValueError:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid phone number format.")
    if body.preferred_language is not None:
        user.preferred_language = body.preferred_language
    await db.commit()
    return {
        "id": user.id,
        "email": user.email,
        "phone": user.phone_e164,
        "full_name": user.full_name,
        "preferred_language": user.preferred_language,
        "role": user.role,
    }
