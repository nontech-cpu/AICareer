import csv
import io
from collections import Counter, defaultdict
from typing import Any, Dict, List, Optional, Tuple

from openpyxl import load_workbook
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.otp import OTPDispatcher
from app.core.security import generate_temp_password, hash_password, normalize_phone_number
from app.db.models import (
    AssessmentAttempt,
    CampusDriveInvite,
    Cohort,
    CompanyWorkspace,
    ConceptMastery,
    ConceptRating,
    Institution,
    RosterImportBatch,
    ScoreSnapshot,
    StudentProfile,
    User,
    UserDynamicSkill,
    VideoWatchProgress,
)


HEADER_SYNONYMS: Dict[str, Tuple[str, ...]] = {
    "email": ("email", "mail", "email_id", "student_email", "official_email", "e-mail"),
    "full_name": ("name", "full_name", "student_name", "candidate_name"),
    "roll_number": ("roll_no", "roll_number", "roll", "enrollment_no", "id_no", "admission_no", "scholar_no"),
    "department_or_stream": ("department", "dept", "branch", "stream", "course", "program", "discipline"),
    "year_or_class": ("year", "year_or_class", "class", "grade", "semester", "batch_year", "std"),
    "section": ("section", "sec", "division", "batch"),
    "phone": ("phone", "mobile", "contact", "phone_number"),
    "preferred_language": ("language", "preferred_language", "lang"),
    "city": ("city", "location"),
}


def _normalize_header(raw: str) -> str:
    return "".join(ch if ch.isalnum() or ch == "_" else "_" for ch in str(raw or "").strip().lower()).strip("_")


def _resolve_field_value(row: Dict[str, str], field: str, default: str = "") -> str:
    synonyms = HEADER_SYNONYMS.get(field, (field,))
    for syn in synonyms:
        if syn in row and str(row[syn]).strip():
            return str(row[syn]).strip()
    for key, val in row.items():
        if any(syn in key for syn in synonyms) and str(val).strip():
            return str(val).strip()
    return default


def parse_roster_tabular_file(filename: str, content: bytes) -> List[Dict[str, str]]:
    lower = filename.lower()
    rows_out: List[Dict[str, str]] = []

    if lower.endswith(".xlsx") or lower.endswith(".xlsm"):
        wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        ws = wb.active
        all_rows = list(ws.iter_rows(values_only=True))
        if not all_rows:
            return []
        headers = [_normalize_header(h) for h in all_rows[0]]
        for raw_row in all_rows[1:]:
            if not any(cell is not None and str(cell).strip() for cell in raw_row):
                continue
            row_dict = {
                headers[idx]: str(raw_row[idx]).strip() if idx < len(raw_row) and raw_row[idx] is not None else ""
                for idx in range(len(headers))
                if headers[idx]
            }
            rows_out.append(row_dict)
        return rows_out

    if lower.endswith(".csv"):
        decoded = content.decode("utf-8-sig", errors="replace")
        reader = csv.DictReader(io.StringIO(decoded))
        for raw_dict in reader:
            cleaned = {_normalize_header(k): str(v or "").strip() for k, v in raw_dict.items() if k}
            if any(cleaned.values()):
                rows_out.append(cleaned)
        return rows_out

    raise ValueError("Unsupported file format. Please upload an Excel (.xlsx) or CSV (.csv) student roster.")


class CampusEngine:
    def __init__(self, otp_dispatcher: OTPDispatcher) -> None:
        self.otp = otp_dispatcher

    async def import_roster(
        self,
        db: AsyncSession,
        *,
        institution: Institution,
        uploaded_by_user_id: str,
        filename: str,
        content: bytes,
    ) -> Dict[str, Any]:
        raw_rows = parse_roster_tabular_file(filename, content)
        if not raw_rows:
            raise ValueError("The uploaded file contains no student rows.")

        existing_count = len(
            (
                await db.execute(
                    select(User.id).where(User.institution_id == institution.id, User.role == "STUDENT")
                )
            )
            .scalars()
            .all()
        )
        if existing_count + len(raw_rows) > institution.seat_limit:
            raise ValueError(
                f"Upload exceeds seat limit ({institution.seat_limit}). Currently {existing_count} seats used; archive graduating batches or upgrade seats."
            )

        cohort_cache: Dict[Tuple[str, str, str], Cohort] = {}
        existing_cohorts = (
            await db.execute(select(Cohort).where(Cohort.institution_id == institution.id))
        ).scalars().all()
        for c in existing_cohorts:
            cohort_cache[(c.department_or_stream, c.year_or_class, c.section)] = c

        created_count = 0
        linked_count = 0
        failed_rows: List[Dict[str, Any]] = []
        dispatched_previews: List[Dict[str, str]] = []
        default_segment = "SCHOOL_STUDENT" if institution.institution_type == "SCHOOL" else "COLLEGE_STUDENT"

        for idx, row in enumerate(raw_rows, start=2):
            email = _resolve_field_value(row, "email").lower()
            full_name = _resolve_field_value(row, "full_name")
            if not email or "@" not in email:
                failed_rows.append({"row": idx, "reason": "Missing or invalid email"})
                continue

            dept = _resolve_field_value(row, "department_or_stream", "General")
            yr_cls = _resolve_field_value(row, "year_or_class", "Class 10" if default_segment == "SCHOOL_STUDENT" else "3rd Year")
            sec = _resolve_field_value(row, "section", "A")
            roll_no = _resolve_field_value(row, "roll_number")
            pref_lang = (_resolve_field_value(row, "preferred_language", "en") or "en").lower()
            city = _resolve_field_value(row, "city", institution.city)
            phone_raw = _resolve_field_value(row, "phone")
            phone_e164: Optional[str] = None
            if phone_raw:
                try:
                    phone_e164 = normalize_phone_number(phone_raw)
                except ValueError:
                    phone_e164 = None

            cohort_key = (dept, yr_cls, sec)
            cohort = cohort_cache.get(cohort_key)
            if not cohort:
                cohort = Cohort(
                    institution_id=institution.id,
                    department_or_stream=dept,
                    year_or_class=yr_cls,
                    section=sec,
                )
                db.add(cohort)
                await db.flush()
                cohort_cache[cohort_key] = cohort

            existing_user = (
                await db.execute(
                    select(User).where(User.email == email, User.role == "STUDENT")
                )
            ).scalars().first()

            temp_password = generate_temp_password(10)
            cohort_label = f"{dept} • {yr_cls} • Sec {sec}"

            if existing_user:
                existing_user.institution_id = institution.id
                existing_user.cohort_id = cohort.id
                existing_user.learner_segment = default_segment
                if roll_no:
                    existing_user.roll_number = roll_no
                if full_name and not existing_user.full_name:
                    existing_user.full_name = full_name
                if not existing_user.password_hash:
                    existing_user.password_hash = hash_password(temp_password)
                    await self.otp.send_account_credentials(
                        to_email=email,
                        full_name=existing_user.full_name or full_name,
                        temp_password=temp_password,
                        institution_name=institution.name,
                        cohort_label=cohort_label,
                    )
                    dispatched_previews.append(
                        {"email": email, "full_name": existing_user.full_name or full_name, "cohort": cohort_label, "temp_password": temp_password}
                    )
                prof = (
                    await db.execute(select(StudentProfile).where(StudentProfile.user_id == existing_user.id))
                ).scalar_one_or_none()
                if prof:
                    prof.college = institution.name
                    if city and not prof.city:
                        prof.city = city
                    if default_segment == "SCHOOL_STUDENT":
                        prof.open_to_hire = False
                linked_count += 1
            else:
                # Ensure unique phone if already used by another email
                if phone_e164:
                    phone_taken = (
                        await db.execute(select(User.id).where(User.phone_e164 == phone_e164))
                    ).scalar_one_or_none()
                    if phone_taken:
                        phone_e164 = None

                user = User(
                    email=email,
                    phone_e164=phone_e164,
                    full_name=full_name or email.split("@")[0],
                    preferred_language=pref_lang,
                    role="STUDENT",
                    password_hash=hash_password(temp_password),
                    learner_segment=default_segment,
                    institution_id=institution.id,
                    cohort_id=cohort.id,
                    roll_number=roll_no,
                )
                db.add(user)
                await db.flush()
                db.add(
                    StudentProfile(
                        user_id=user.id,
                        college=institution.name,
                        degree=f"{dept} ({yr_cls})",
                        city=city,
                        open_to_hire=False,
                    )
                )
                await self.otp.send_account_credentials(
                    to_email=email,
                    full_name=user.full_name,
                    temp_password=temp_password,
                    institution_name=institution.name,
                    cohort_label=cohort_label,
                )
                dispatched_previews.append(
                    {"email": email, "full_name": user.full_name, "cohort": cohort_label, "temp_password": temp_password}
                )
                created_count += 1

        batch = RosterImportBatch(
            institution_id=institution.id,
            uploaded_by_user_id=uploaded_by_user_id,
            file_name=filename,
            total_rows=len(raw_rows),
            created_accounts=created_count,
            linked_accounts=linked_count,
            failed_rows=len(failed_rows),
        )
        db.add(batch)
        await db.commit()

        return {
            "batch_id": batch.id,
            "file_name": filename,
            "total_rows": len(raw_rows),
            "created_accounts": created_count,
            "linked_accounts": linked_count,
            "failed_rows": failed_rows,
            "emails_dispatched": len(dispatched_previews),
            "credential_previews": dispatched_previews[:50],
        }

    async def build_analytics(
        self,
        db: AsyncSession,
        *,
        institution: Institution,
        department: Optional[str] = None,
        year_or_class: Optional[str] = None,
        section: Optional[str] = None,
        login_status: str = "ALL",
        sort_by: str = "ai_score",
        sort_dir: str = "desc",
        search: str = "",
    ) -> Dict[str, Any]:
        cohorts = (
            await db.execute(select(Cohort).where(Cohort.institution_id == institution.id))
        ).scalars().all()
        cohort_map = {c.id: c for c in cohorts}

        students = (
            await db.execute(
                select(User).where(User.institution_id == institution.id, User.role == "STUDENT")
            )
        ).scalars().all()
        user_ids = [u.id for u in students]

        profiles_map: Dict[str, StudentProfile] = {}
        latest_snap_map: Dict[str, ScoreSnapshot] = {}
        mastery_by_user: Dict[str, List[ConceptMastery]] = defaultdict(list)
        ratings_by_user: Dict[str, List[ConceptRating]] = defaultdict(list)
        attempts_by_user: Dict[str, List[AssessmentAttempt]] = defaultdict(list)
        watch_secs_by_user: Dict[str, int] = defaultdict(int)

        if user_ids:
            for p in (await db.execute(select(StudentProfile).where(StudentProfile.user_id.in_(user_ids)))).scalars().all():
                profiles_map[p.user_id] = p

            snaps = (
                await db.execute(
                    select(ScoreSnapshot)
                    .where(ScoreSnapshot.user_id.in_(user_ids))
                    .order_by(ScoreSnapshot.created_at.desc())
                )
            ).scalars().all()
            for sn in snaps:
                if sn.user_id not in latest_snap_map:
                    latest_snap_map[sn.user_id] = sn

            for cm in (await db.execute(select(ConceptMastery).where(ConceptMastery.user_id.in_(user_ids)))).scalars().all():
                mastery_by_user[cm.user_id].append(cm)

            for cr in (await db.execute(select(ConceptRating).where(ConceptRating.user_id.in_(user_ids)))).scalars().all():
                ratings_by_user[cr.user_id].append(cr)

            for att in (await db.execute(select(AssessmentAttempt).where(AssessmentAttempt.user_id.in_(user_ids)))).scalars().all():
                attempts_by_user[att.user_id].append(att)

            for wp in (await db.execute(select(VideoWatchProgress).where(VideoWatchProgress.user_id.in_(user_ids)))).scalars().all():
                watch_secs_by_user[wp.user_id] += int(wp.unique_watched_seconds or 0)

        # Build full enriched student rows first to compute accurate cohort/campus rank
        all_rows: List[Dict[str, Any]] = []
        subject_scores: Dict[str, List[float]] = defaultdict(list)
        weak_counter: Counter[str] = Counter()
        strong_counter: Counter[str] = Counter()

        for u in students:
            cohort = cohort_map.get(u.cohort_id or "")
            dept_val = cohort.department_or_stream if cohort else "General"
            yr_val = cohort.year_or_class if cohort else "General"
            sec_val = cohort.section if cohort else "A"

            snap = latest_snap_map.get(u.id)
            ai_score = round(float(snap.ai_verified_score), 1) if snap else 0.0
            claimed_score = round(float(snap.self_reported_score), 1) if snap else 0.0
            prof = profiles_map.get(u.id)

            logged_in = u.last_login_at is not None
            att_secs = sum(int((a.integrity_telemetry_json or {}).get("active_seconds", 0)) for a in attempts_by_user.get(u.id, []))
            session_secs = int(u.total_session_seconds or 0) + att_secs + int(watch_secs_by_user.get(u.id, 0))

            strong_topics: List[str] = []
            weak_topics: List[str] = []
            per_subject: Dict[str, List[float]] = defaultdict(list)

            for cm in mastery_by_user.get(u.id, []):
                score_val = float(cm.mastery_score or 0.0)
                if cm.skill_name:
                    per_subject[cm.skill_name].append(score_val)
                    subject_scores[cm.skill_name].append(score_val)
                label = f"{cm.concept_name} ({round(score_val)}%)"
                if score_val >= 65.0:
                    strong_topics.append(label)
                    strong_counter[cm.concept_name] += 1
                else:
                    weak_topics.append(label)
                    weak_counter[cm.concept_name] += 1

            if not weak_topics:
                for cr in ratings_by_user.get(u.id, []):
                    if cr.star_rating <= 2:
                        weak_topics.append(f"{cr.concept_name} ({cr.star_rating}★)")
                        weak_counter[cr.concept_name] += 1

            # Also extract copy risk from latest evaluated attempt
            eval_attempts = [a for a in attempts_by_user.get(u.id, []) if a.status == "EVALUATED"]
            latest_copy_risk = (
                (eval_attempts[-1].consistency_evaluation_json or {}).get("copy_risk_flag", "LOW")
                if eval_attempts
                else "NONE"
            )

            all_rows.append(
                {
                    "user_id": u.id,
                    "roll_number": u.roll_number,
                    "full_name": u.full_name or u.email.split("@")[0],
                    "email": u.email,
                    "department_or_stream": dept_val,
                    "year_or_class": yr_val,
                    "section": sec_val,
                    "cohort_id": u.cohort_id,
                    "learner_segment": u.learner_segment,
                    "logged_in": logged_in,
                    "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None,
                    "session_seconds": session_secs,
                    "ai_verified_score": ai_score,
                    "claimed_score": claimed_score,
                    "assessments_completed": len(eval_attempts),
                    "copy_risk": latest_copy_risk,
                    "strong_topics": strong_topics[:4],
                    "topics_need_work": weak_topics[:4],
                    "subject_averages": {k: round(sum(v) / len(v), 1) for k, v in per_subject.items()},
                    "onboarding_stage": prof.onboarding_stage if prof else "AUTH_DONE",
                }
            )

        # Assign deterministic global institution rank by ai_verified_score desc, session_seconds desc
        ranked = sorted(all_rows, key=lambda r: (r["ai_verified_score"], r["session_seconds"], r["claimed_score"]), reverse=True)
        for idx, row in enumerate(ranked, start=1):
            row["rank"] = idx

        # Apply UI filters
        filtered = ranked
        if department and department != "ALL":
            filtered = [r for r in filtered if r["department_or_stream"] == department]
        if year_or_class and year_or_class != "ALL":
            filtered = [r for r in filtered if r["year_or_class"] == year_or_class]
        if section and section != "ALL":
            filtered = [r for r in filtered if r["section"] == section]
        if login_status == "LOGGED_IN":
            filtered = [r for r in filtered if r["logged_in"]]
        elif login_status == "NEVER_LOGGED_IN":
            filtered = [r for r in filtered if not r["logged_in"]]
        if search.strip():
            q = search.strip().lower()
            filtered = [
                r
                for r in filtered
                if q in r["full_name"].lower()
                or q in r["email"].lower()
                or q in r["roll_number"].lower()
                or any(q in t.lower() for t in r["strong_topics"] + r["topics_need_work"])
            ]

        reverse = sort_dir.lower() != "asc"
        sort_keys = {
            "rank": lambda r: r["rank"],
            "ai_score": lambda r: r["ai_verified_score"],
            "claimed_score": lambda r: r["claimed_score"],
            "session_seconds": lambda r: r["session_seconds"],
            "name": lambda r: r["full_name"].lower(),
            "last_login": lambda r: r["last_login_at"] or "",
        }
        key_fn = sort_keys.get(sort_by, sort_keys["ai_score"])
        filtered = sorted(filtered, key=key_fn, reverse=reverse)

        total_uploaded = len(all_rows)
        logged_in_count = sum(1 for r in all_rows if r["logged_in"])
        avg_ai = round(sum(r["ai_verified_score"] for r in all_rows) / max(1, total_uploaded), 1)
        avg_claimed = round(sum(r["claimed_score"] for r in all_rows) / max(1, total_uploaded), 1)
        avg_session_mins = round(
            sum(r["session_seconds"] for r in all_rows) / max(1, total_uploaded) / 60.0, 1
        )

        # Cohort filter facets
        departments = sorted({c.department_or_stream for c in cohorts})
        years = sorted({c.year_or_class for c in cohorts})
        sections = sorted({c.section for c in cohorts})

        invites = (
            await db.execute(
                select(CampusDriveInvite, CompanyWorkspace)
                .join(CompanyWorkspace, CampusDriveInvite.company_id == CompanyWorkspace.id)
                .where(CampusDriveInvite.institution_id == institution.id)
                .order_by(CampusDriveInvite.created_at.desc())
            )
        ).all()

        batches = (
            await db.execute(
                select(RosterImportBatch)
                .where(RosterImportBatch.institution_id == institution.id)
                .order_by(RosterImportBatch.created_at.desc())
            )
        ).scalars().all()

        return {
            "institution": {
                "id": institution.id,
                "name": institution.name,
                "institution_type": institution.institution_type,
                "code": institution.code,
                "city": institution.city,
                "campus_hiring_mode": institution.campus_hiring_mode,
                "seat_limit": institution.seat_limit,
                "minor_privacy_locked": institution.institution_type == "SCHOOL",
            },
            "summary": {
                "total_uploaded_students": total_uploaded,
                "logged_in_count": logged_in_count,
                "never_logged_in_count": total_uploaded - logged_in_count,
                "adoption_pct": round((logged_in_count / max(1, total_uploaded)) * 100.0, 1),
                "avg_ai_score": avg_ai,
                "avg_claimed_score": avg_claimed,
                "avg_session_minutes": avg_session_mins,
                "top_weak_topics": [{"topic": t, "count": cnt} for t, cnt in weak_counter.most_common(6)],
                "top_strong_topics": [{"topic": t, "count": cnt} for t, cnt in strong_counter.most_common(6)],
                "subject_performance": [
                    {
                        "subject": subj,
                        "avg_score": round(sum(vals) / len(vals), 1),
                        "assessed_students": len(vals),
                    }
                    for subj, vals in sorted(subject_scores.items(), key=lambda x: sum(x[1]) / len(x[1]))
                ],
            },
            "facets": {
                "departments": departments,
                "years_or_classes": years,
                "sections": sections,
                "cohorts": [
                    {
                        "id": c.id,
                        "department_or_stream": c.department_or_stream,
                        "year_or_class": c.year_or_class,
                        "section": c.section,
                        "is_archived": c.is_archived,
                    }
                    for c in cohorts
                ],
            },
            "students": filtered,
            "import_batches": [
                {
                    "id": b.id,
                    "file_name": b.file_name,
                    "total_rows": b.total_rows,
                    "created_accounts": b.created_accounts,
                    "linked_accounts": b.linked_accounts,
                    "failed_rows": b.failed_rows,
                    "created_at": b.created_at.isoformat(),
                }
                for b in batches
            ],
            "drive_invites": [
                {
                    "id": inv.id,
                    "company_name": comp.name,
                    "company_city": comp.city,
                    "role_title": inv.role_title,
                    "min_ai_score": inv.min_ai_score,
                    "eligible_count": inv.eligible_count,
                    "message_to_tpo": inv.message_to_tpo,
                    "status": inv.status,
                    "created_at": inv.created_at.isoformat(),
                }
                for inv, comp in invites
            ],
        }
