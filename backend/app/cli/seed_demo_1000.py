import asyncio
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

from openpyxl import Workbook
from sqlalchemy import delete, func, select

from app.cli.load_knowledge import load_knowledge_into_db
from app.core.security import hash_password
from app.db.models import (
    AssessmentAttempt,
    Base,
    CampusDriveInvite,
    CareerRole,
    Cohort,
    CompanyRequirement,
    CompanyWorkspace,
    ConceptMastery,
    ConceptRating,
    Institution,
    RosterImportBatch,
    ScoreSnapshot,
    Skill,
    StudentProfile,
    User,
    UserDynamicSkill,
)
from app.db.session import AsyncSessionLocal, engine

FIRST_NAMES = [
    "Aarav", "Vivaan", "Aditya", "Vihaan", "Arjun", "Reyansh", "Rohan", "Kabir", "Ishaan", "Karan",
    "Siddharth", "Pranav", "Nikhil", "Rahul", "Manish", "Harsh", "Devansh", "Yash", "Tarun", "Deepak",
    "Ananya", "Diya", "Sanya", "Meera", "Priya", "Sneha", "Kavya", "Riya", "Nisha", "Pooja",
    "Aditi", "Nandini", "Shruti", "Tanvi", "Kritika", "Simran", "Muskan", "Pallavi", "Aishwarya", "Neha",
    "Gaurav", "Abhishek", "Varun", "Mayank", "Piyush", "Tushar", "Akash", "Mohit", "Saurabh", "Ankit",
]
LAST_NAMES = [
    "Sharma", "Verma", "Gupta", "Patel", "Mehta", "Agarwal", "Rathore", "Singh", "Jain", "Bansal",
    "Kulkarni", "Nair", "Iyer", "Reddy", "Malhotra", "Kapoor", "Joshi", "Choudhary", "Mathur", "Saxena",
    "Tiwari", "Mishra", "Pandey", "Bhatt", "Deshmukh", "Chauhan", "Soni", "Khandelwal", "Garg", "Arora",
]

CITIES = ["Jaipur", "Bengaluru", "Delhi NCR", "Pune", "Mumbai", "Hyderabad", "Indore", "Chennai", "Ahmedabad", "Kolkata"]
WORK_MODES = ["WFO", "WFH", "HYBRID", "ANY"]

CAREER_TRACKS: List[Dict[str, Any]] = [
    {
        "field": "Data Analytics",
        "role_slug": "data-analyst",
        "skill_packs": [
            ("SQL & Relational Databases", "CASE_RUBRIC", ["JOINs & Subqueries", "Window Functions", "GROUP BY & Aggregations", "Query Optimization"]),
            ("Applied Statistics & Probability", "CASE_RUBRIC", ["Hypothesis Testing & p-values", "A/B Test Design", "Descriptive Statistics"]),
            ("BI Dashboards & Excel Analytics", "CASE_RUBRIC", ["Pivot Tables & Cohort KPIs", "Power BI DAX Measures", "Funnel Visualization"]),
        ],
    },
    {
        "field": "Data Engineering",
        "role_slug": "ai-ml-engineer",
        "skill_packs": [
            ("SQL & Relational Databases", "CODING_CLI", ["Window Functions", "Partitioning & Indexing", "Data Warehouse Modeling"]),
            ("Python Programming", "CODING_CLI", ["Error Handling & File I/O", "Collections & Dictionaries", "Async ETL Scripts"]),
            ("ETL Pipelines & Spark", "CODING_CLI", ["Incremental CDC Loads", "Airflow DAG Orchestration", "PySpark Joins & Skew Tuning"]),
        ],
    },
    {
        "field": "Project Management",
        "role_slug": "business-product-analyst",
        "skill_packs": [
            ("Product Metrics & Funnel Thinking", "CASE_RUBRIC", ["North-Star & Guardrail Metrics", "Retention & Churn Cohorts", "Feature Prioritization"]),
            ("Agile Delivery & Risk Management", "CASE_RUBRIC", ["Sprint Velocity & Capacity", "Critical Path & Dependencies", "Stakeholder Escalation"]),
            ("Structured Communication & Explanation", "CASE_RUBRIC", ["STAR Storytelling", "Trade-off Articulation", "Executive Reporting"]),
        ],
    },
    {
        "field": "Digital Marketing",
        "role_slug": "digital-marketing-specialist",
        "skill_packs": [
            ("SEO & Content Strategy", "CASE_RUBRIC", ["Search Intent & Keyword Research", "Technical SEO Basics", "Content Funnel Mapping"]),
            ("Campaign Planning & ROAS Analytics", "CASE_RUBRIC", ["CAC, LTV & ROAS", "Audience Segmentation", "Ad Creative Testing"]),
            ("Structured Communication & Explanation", "CASE_RUBRIC", ["Stakeholder Framing", "Copy Clarity & Hooks"]),
        ],
    },
    {
        "field": "Software Engineering",
        "role_slug": "software-developer",
        "skill_packs": [
            ("Python Programming", "CODING_CLI", ["OOP & Modules", "Collections & Dictionaries", "Functions & Recursion"]),
            ("Data Structures & Algorithms", "CODING_CLI", ["Arrays & Sliding Window", "Hashing & Maps", "Trees & Recursion", "Dynamic Programming"]),
            ("APIs & Backend Engineering", "CODING_CLI", ["HTTP & REST Semantics", "Auth & Sessions", "Async Concurrency"]),
        ],
    },
    {
        "field": "AI / ML Engineering",
        "role_slug": "ai-ml-engineer",
        "skill_packs": [
            ("Machine Learning Fundamentals", "CODING_CLI", ["Cross-Validation & Overfitting", "Evaluation Metrics (F1/AUC)", "LLM Prompting & RAG Basics"]),
            ("Python Programming", "CODING_CLI", ["Collections & Dictionaries", "OOP & Modules"]),
            ("Applied Statistics & Probability", "CASE_RUBRIC", ["Probability & Bayes", "Correlation vs Causation"]),
        ],
    },
    {
        "field": "Finance & Commerce",
        "role_slug": "business-product-analyst",
        "skill_packs": [
            ("Financial Modeling & FP&A", "CASE_RUBRIC", ["Three-Statement Forecasting", "Unit Economics & Burn", "Variance Analysis"]),
            ("Applied Statistics & Probability", "CASE_RUBRIC", ["Descriptive Statistics", "Regression Forecasting"]),
            ("Structured Communication & Explanation", "CASE_RUBRIC", ["Stakeholder Framing", "Trade-off Articulation"]),
        ],
    },
    {
        "field": "Corporate & Legal Compliance",
        "role_slug": "business-product-analyst",
        "skill_packs": [
            ("Contract Drafting & Compliance", "CASE_RUBRIC", ["Indemnity & Liability Clauses", "DPDP Privacy Audits", "Vendor SLA Review"]),
            ("Structured Communication & Explanation", "CASE_RUBRIC", ["Clause Ambiguity Defense", "Risk Memo Structuring"]),
        ],
    },
]

SCHOOL_STREAMS: Dict[str, List[Tuple[str, List[str]]]] = {
    "Foundation": [
        ("Mathematics", ["Quadratic Equations", "Trigonometry Basics", "Triangles & Coordinate Geometry", "Linear Equations"]),
        ("Science", ["Chemical Reactions", "Electricity & Circuits", "Light Reflection & Refraction", "Life Processes"]),
        ("English", ["Reading Comprehension", "Analytical Paragraph Writing", "Grammar & Editing"]),
        ("Social Science", ["Indian Nationalism", "Federalism & Civics", "Macroeconomic Basics"]),
    ],
    "PCM Science": [
        ("Mathematics", ["Calculus & Continuity", "Vectors & 3D Geometry", "Probability Bayes Theorem", "Matrices & Determinants"]),
        ("Physics", ["Electrostatics & Gauss Law", "Current Electricity", "Electromagnetic Induction", "Ray Optics"]),
        ("Chemistry", ["Chemical Kinetics", "Coordination Compounds", "Aldehydes & Ketones", "Electrochemistry"]),
        ("Computer Science", ["Python File Handling", "SQL Queries & Joins", "Stacks & Networking"]),
    ],
    "Commerce": [
        ("Accountancy", ["Partnership Admission", "Company Share Capital", "Cash Flow Statement", "Financial Ratios"]),
        ("Economics", ["National Income Accounting", "Money & Banking", "Aggregate Demand & Supply"]),
        ("Applied Mathematics", ["Financial Math & Annuities", "Linear Programming", "Matrices"]),
        ("Business Studies", ["Marketing Mix", "Financial Markets", "Principles of Management"]),
    ],
    "Humanities": [
        ("Political Science", ["Indian Constitution & Rights", "International Organizations", "Globalization"]),
        ("History", ["Harappan Civilization", "Mughal Chronicles", "Modern Constitutional Debates"]),
        ("Economics", ["Rural Development", "Employment & Growth", "Budget & Fiscal Deficit"]),
        ("English", ["Editorial Critique", "Argumentative Essays"]),
    ],
}


def _gen_name(rng: random.Random) -> str:
    return f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"


async def seed_demo_data() -> Dict[str, Any]:
    rng = random.Random(20261202)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with AsyncSessionLocal() as db:
        await load_knowledge_into_db(db, Path(__file__).resolve().parents[3] / "knowledge")

        roles = (await db.execute(select(CareerRole))).scalars().all()
        role_by_slug = {r.slug: r for r in roles}
        default_role_id = roles[0].id if roles else None

        skills = (await db.execute(select(Skill))).scalars().all()
        skill_by_name = {s.name: s for s in skills}

        # Clean previously seeded demo batch (@demo-seed.local / @jit.edu / @apex.edu / @jcps.edu / @pinkcitytech.com)
        demo_emails_q = (
            await db.execute(
                select(User.id).where(
                    User.email.like("%@demo1000.local")
                    | User.email.like("%@demo1000.example.com")
                    | User.email.in_(["tpo@jit.edu", "tpo@apex.edu", "principal@jcps.edu", "hr@pinkcitytech.com"])
                )
            )
        ).scalars().all()
        if demo_emails_q:
            # Remove in FK-safe order
            for model in (ConceptMastery, ConceptRating, AssessmentAttempt, ScoreSnapshot, UserDynamicSkill):
                await db.execute(delete(model).where(model.user_id.in_(demo_emails_q)))
            prof_ids = (
                await db.execute(select(StudentProfile.id).where(StudentProfile.user_id.in_(demo_emails_q)))
            ).scalars().all()
            if prof_ids:
                await db.execute(delete(StudentProfile).where(StudentProfile.id.in_(prof_ids)))
            await db.execute(delete(User).where(User.id.in_(demo_emails_q)))
            await db.flush()

        # Recreate clean demo orgs (FK-safe order)
        old_inst_ids = (
            await db.execute(select(Institution.id).where(Institution.code.in_(["jit-demo", "apex-demo", "jcps-demo"])))
        ).scalars().all()
        if old_inst_ids:
            await db.execute(delete(CampusDriveInvite).where(CampusDriveInvite.institution_id.in_(old_inst_ids)))
            await db.execute(delete(RosterImportBatch).where(RosterImportBatch.institution_id.in_(old_inst_ids)))
            await db.execute(delete(Cohort).where(Cohort.institution_id.in_(old_inst_ids)))
            await db.execute(delete(Institution).where(Institution.id.in_(old_inst_ids)))
        old_comp_ids = (
            await db.execute(select(CompanyWorkspace.id).where(CompanyWorkspace.code == "pinkcity-demo"))
        ).scalars().all()
        if old_comp_ids:
            await db.execute(delete(CampusDriveInvite).where(CampusDriveInvite.company_id.in_(old_comp_ids)))
            await db.execute(delete(CompanyRequirement).where(CompanyRequirement.company_id.in_(old_comp_ids)))
            await db.execute(delete(CompanyWorkspace).where(CompanyWorkspace.id.in_(old_comp_ids)))
        await db.flush()

        jit = Institution(
            name="Jaipur Institute of Engineering",
            institution_type="COLLEGE",
            code="jit-demo",
            city="Jaipur",
            campus_hiring_mode="TPO_ROUTED_HIRING",
            seat_limit=5000,
        )
        apex = Institution(
            name="Apex Institute of Technology",
            institution_type="COLLEGE",
            code="apex-demo",
            city="Bengaluru",
            campus_hiring_mode="TPO_ROUTED_HIRING",
            seat_limit=4000,
        )
        jcps = Institution(
            name="Jaipur Central Public School",
            institution_type="SCHOOL",
            code="jcps-demo",
            city="Jaipur",
            campus_hiring_mode="PRIVATE_ONLY",
            seat_limit=2500,
        )
        pinkcity = CompanyWorkspace(
            name="PinkCity Data & Growth Tech",
            code="pinkcity-demo",
            city="Jaipur",
            industry="Data, AI & SaaS",
        )
        db.add_all([jit, apex, jcps, pinkcity])
        await db.flush()

        # Org Admin + Recruiter logins
        college_admin = User(
            email="tpo@jit.edu",
            full_name="Dr. Meera Rathore (TPO)",
            preferred_language="en",
            role="INSTITUTION_ADMIN",
            password_hash=hash_password("College@123"),
            learner_segment="NONE",
            institution_id=jit.id,
        )
        apex_admin = User(
            email="tpo@apex.edu",
            full_name="Prof. Vivek Kulkarni (TPO)",
            preferred_language="en",
            role="INSTITUTION_ADMIN",
            password_hash=hash_password("College@123"),
            learner_segment="NONE",
            institution_id=apex.id,
        )
        school_admin = User(
            email="principal@jcps.edu",
            full_name="Principal Sunita Nair",
            preferred_language="en",
            role="INSTITUTION_ADMIN",
            password_hash=hash_password("School@123"),
            learner_segment="NONE",
            institution_id=jcps.id,
        )
        recruiter_user = User(
            email="hr@pinkcitytech.com",
            full_name="Vikram Malhotra (Talent Lead)",
            preferred_language="en",
            role="RECRUITER",
            password_hash=hash_password("Company@123"),
            learner_segment="NONE",
            company_id=pinkcity.id,
        )
        db.add_all([college_admin, apex_admin, school_admin, recruiter_user])
        await db.flush()

        # Pre-create cohorts cleanly
        cohort_cache: Dict[Tuple[str, str, str, str], Cohort] = {}

        async def get_cohort(inst_id: str, dept: str, yr: str, sec: str) -> Cohort:
            key = (inst_id, dept, yr, sec)
            if key not in cohort_cache:
                c = Cohort(
                    institution_id=inst_id,
                    department_or_stream=dept,
                    year_or_class=yr,
                    section=sec,
                )
                db.add(c)
                await db.flush()
                cohort_cache[key] = c
            return cohort_cache[key]

        # Compute password hash once for fast bulk insert of 1000 demo students
        shared_student_pw_hash = hash_password("Student@123")
        now = datetime.now(timezone.utc)

        async def create_student_record(
            *,
            idx: int,
            segment: str,
            email: str,
            full_name: str,
            city: str,
            exp_years: float,
            work_mode: str,
            open_to_hire: bool,
            track: Dict[str, Any] | None,
            institution: Institution | None = None,
            cohort: Cohort | None = None,
            roll_number: str = "",
            degree_label: str = "",
            grad_year: int | None = None,
            school_stream: str | None = None,
            logged_in: bool = True,
        ) -> None:
            session_secs = rng.randint(600, 18000) if logged_in else 0
            last_login = (now - timedelta(hours=rng.randint(1, 240))) if logged_in else None

            user = User(
                email=email,
                full_name=full_name,
                preferred_language=rng.choice(["en", "en", "en", "hinglish", "hi"]),
                role="STUDENT",
                password_hash=shared_student_pw_hash,
                learner_segment=segment,
                institution_id=institution.id if institution else None,
                cohort_id=cohort.id if cohort else None,
                roll_number=roll_number,
                last_login_at=last_login,
                total_session_seconds=session_secs,
            )
            db.add(user)
            await db.flush()

            role_obj = role_by_slug.get(track["role_slug"]) if track else None
            target_title = track["field"] if track else (school_stream or "Board Excellence")
            stage = "PLAN_ACTIVE" if logged_in else "AUTH_DONE"

            profile = StudentProfile(
                user_id=user.id,
                college=institution.name if institution else rng.choice(["NIT Jaipur", "RTU Kota", "BITS Pilani", "Delhi University", "Pune University", "Self-Taught / Working"]),
                degree=degree_label,
                graduation_year=grad_year,
                target_role_id=role_obj.id if role_obj else default_role_id,
                career_goals=f"{target_title} ({city})" if segment != "SCHOOL_STUDENT" else f"Class {cohort.year_or_class if cohort else '10/12'} {school_stream}",
                onboarding_path="CAREER_PATH" if segment != "SCHOOL_STUDENT" else "SCHOOL_BOARD",
                onboarding_stage=stage,
                is_profile_confirmed=logged_in,
                completeness_pct=92.0 if logged_in else 20.0,
                city=city,
                willing_to_relocate=["Anywhere"] if work_mode in {"ANY", "WFO"} and rng.random() > 0.35 else [city],
                experience_years=exp_years,
                work_mode_preference=work_mode,
                open_to_hire=False if segment == "SCHOOL_STUDENT" else open_to_hire,
            )
            db.add(profile)

            if not logged_in:
                return

            # Realistic verified vs claimed scores & per-topic mastery
            base_skill = rng.uniform(44.0, 95.0)
            claimed_score = round(min(96.0, max(48.0, base_skill + rng.uniform(-6.0, 14.0))), 1)
            verified_score = round(base_skill, 1)

            db.add(
                ScoreSnapshot(
                    user_id=user.id,
                    is_provisional_baseline=False,
                    self_reported_score=claimed_score,
                    ai_verified_score=verified_score,
                    overall_readiness=verified_score,
                    resume_score=round(rng.uniform(55.0, 92.0), 1),
                    skill_score=verified_score,
                    projects_score=round(max(40.0, verified_score + rng.uniform(-8.0, 6.0)), 1),
                    communication_score=round(max(45.0, verified_score + rng.uniform(-7.0, 8.0)), 1),
                    trigger_reason="Seeded verified assessment snapshot",
                )
            )

            copy_risk = rng.choices(["LOW", "LOW", "LOW", "MEDIUM", "HIGH"], weights=[60, 20, 10, 7, 3])[0]
            db.add(
                AssessmentAttempt(
                    user_id=user.id,
                    skill_id=None,
                    skill_name=target_title,
                    concept_name=f"{target_title} Core Trade-offs",
                    assessment_mode="CASE_RUBRIC",
                    difficulty="MEDIUM",
                    status="EVALUATED",
                    verification_stage="EVALUATED",
                    logic_explanation="Submitted reasoned trade-off defense across edge cases.",
                    integrity_telemetry_json={"active_seconds": min(900, session_secs), "paste_attempts": 0},
                    consistency_evaluation_json={"copy_risk_flag": copy_risk},
                    mathematical_score=verified_score,
                    evidence_awarded="VERIFIED_CASE",
                )
            )

            if segment == "SCHOOL_STUDENT" and school_stream:
                subject_defs = SCHOOL_STREAMS.get(school_stream, SCHOOL_STREAMS["Foundation"])
                for subj_idx, (subj_name, topics) in enumerate(subject_defs):
                    dyn = UserDynamicSkill(
                        user_id=user.id,
                        skill_slug=f"subj-{subj_idx}-{subj_name.lower().replace(' ', '-')}"[:70],
                        skill_name=subj_name,
                        domain="School Board",
                        assessment_mode="CASE_RUBRIC",
                        concepts=topics,
                    )
                    db.add(dyn)
                    await db.flush()
                    # Make Mathematics slightly more varied to surface genuine weak/strong insights
                    subj_bias = rng.uniform(-14.0, 10.0) if "Math" in subj_name else rng.uniform(-10.0, 10.0)
                    for topic in topics[:3]:
                        m_score = round(min(98.0, max(28.0, verified_score + subj_bias + rng.uniform(-12.0, 12.0))), 1)
                        db.add(
                            ConceptMastery(
                                user_id=user.id,
                                dynamic_skill_id=dyn.id,
                                skill_name=subj_name,
                                concept_name=topic,
                                mastery_score=m_score,
                                status="MASTERED" if m_score >= 65.0 else "ASSESSED",
                            )
                        )
            elif track:
                for sk_idx, (sk_name, mode, concepts) in enumerate(track["skill_packs"]):
                    sk_row = skill_by_name.get(sk_name)
                    sk_slug = f"{sk_idx}-{sk_name.lower().replace(' ', '-').replace('&', 'and').replace('/', '-')}"[:70]
                    dyn = UserDynamicSkill(
                        user_id=user.id,
                        skill_slug=sk_slug,
                        skill_name=sk_name,
                        domain=track["field"],
                        assessment_mode=mode,
                        concepts=concepts,
                        linked_catalog_skill_id=sk_row.id if sk_row else None,
                    )
                    db.add(dyn)
                    await db.flush()
                    sk_bias = rng.uniform(-10.0, 10.0)
                    for topic in concepts[:3]:
                        m_score = round(min(98.0, max(30.0, verified_score + sk_bias + rng.uniform(-14.0, 12.0))), 1)
                        db.add(
                            ConceptMastery(
                                user_id=user.id,
                                dynamic_skill_id=dyn.id,
                                skill_name=sk_name,
                                concept_name=topic,
                                mastery_score=m_score,
                                status="MASTERED" if m_score >= 65.0 else "ASSESSED",
                            )
                        )
                        db.add(
                            ConceptRating(
                                user_id=user.id,
                                skill_key=dyn.id,
                                skill_id=sk_row.id if sk_row else None,
                                dynamic_skill_id=dyn.id,
                                concept_name=topic,
                                star_rating=min(5, max(1, round(m_score / 20.0))),
                            )
                        )

        # ------------------------------------------------------------------
        # 1. 300 COLLEGE STUDENTS (COLLEGE_STUDENT — TPO_ROUTED_HIRING)
        # ------------------------------------------------------------------
        college_depts = [
            ("CSE", CAREER_TRACKS[4]),
            ("Data Science", CAREER_TRACKS[1]),
            ("Analytics", CAREER_TRACKS[0]),
            ("AI & ML", CAREER_TRACKS[5]),
            ("MBA / Marketing", CAREER_TRACKS[3]),
            ("ECE", CAREER_TRACKS[4]),
        ]
        for i in range(300):
            inst = jit if i < 200 else apex
            dept_name, track = rng.choice(college_depts)
            yr = rng.choice(["3rd Year", "4th Year"])
            sec = rng.choice(["A", "B", "C"])
            cohort = await get_cohort(inst.id, dept_name, yr, sec)
            is_logged = (i % 5) != 4  # 80% active, 20% never logged in
            grad_yr = 2026 if yr == "4th Year" else 2027
            await create_student_record(
                idx=i,
                segment="COLLEGE_STUDENT",
                email=f"clg.{i+1:04d}@demo1000.example.com",
                full_name=_gen_name(rng),
                city=inst.city,
                exp_years=0.0 if yr == "3rd Year" else round(rng.choice([0.0, 0.5, 1.0]), 1),
                work_mode=rng.choice(["WFO", "HYBRID", "ANY"]),
                open_to_hire=False,
                track=track,
                institution=inst,
                cohort=cohort,
                roll_number=f"{'JIT' if i < 200 else 'APX'}{grad_yr % 100}{dept_name[:2].upper()}{i+1:03d}",
                degree_label=f"B.Tech {dept_name}" if "MBA" not in dept_name else "MBA Marketing",
                grad_year=grad_yr,
                logged_in=is_logged,
            )
            if (i + 1) % 100 == 0:
                await db.commit()

        # ------------------------------------------------------------------
        # 2. 200 DEDICATED JOB-SEEKERS (120 PERSONAL + 80 COLLEGE_ALUMNI, open_to_hire=True)
        #    Diverse fields: Marketing, Data Analytics, Data Engineering, Project Manager, SWE, AI/ML, Finance, Law
        # ------------------------------------------------------------------
        for j in range(200):
            is_alumni = j < 80
            seg = "COLLEGE_ALUMNI" if is_alumni else "PERSONAL"
            track = CAREER_TRACKS[j % len(CAREER_TRACKS)]
            # Keep strong representation in Jaipur as well as pan-India hubs
            city = "Jaipur" if j % 4 == 0 else rng.choice(CITIES)
            exp = round(rng.uniform(0.0, 2.0), 1) if is_alumni else round(rng.uniform(0.5, 6.0), 1)
            mode = rng.choice(WORK_MODES)
            await create_student_record(
                idx=300 + j,
                segment=seg,
                email=f"job.{j+1:04d}@demo1000.example.com",
                full_name=_gen_name(rng),
                city=city,
                exp_years=exp,
                work_mode=mode,
                open_to_hire=True,
                track=track,
                degree_label=f"B.Tech / Graduate — {track['field']}",
                grad_year=rng.choice([2022, 2023, 2024, 2025]),
                logged_in=True,
            )
            if (j + 1) % 100 == 0:
                await db.commit()

        # ------------------------------------------------------------------
        # 3. 150 INDIVIDUAL LEARNERS (PERSONAL — varied experience & goals across all fields)
        # ------------------------------------------------------------------
        for k in range(150):
            track = CAREER_TRACKS[(k * 3) % len(CAREER_TRACKS)]
            city = rng.choice(CITIES)
            # Mix of experienced working upskillers (not looking right now) and active explorers
            experienced_upskiller = (k % 3) != 0
            exp = round(rng.uniform(1.5, 7.5), 1) if experienced_upskiller else 0.0
            open_hire = True if (k % 5 in {0, 1}) else False
            await create_student_record(
                idx=500 + k,
                segment="PERSONAL",
                email=f"ind.{k+1:04d}@demo1000.example.com",
                full_name=_gen_name(rng),
                city=city,
                exp_years=exp,
                work_mode=rng.choice(WORK_MODES),
                open_to_hire=open_hire,
                track=track,
                degree_label=f"{track['field']} Professional" if exp >= 2 else f"{track['field']} Learner",
                grad_year=rng.choice([2019, 2020, 2021, 2024, 2026]),
                logged_in=True,
            )
            if (k + 1) % 75 == 0:
                await db.commit()

        # ------------------------------------------------------------------
        # 4. 350 SCHOOL STUDENTS (SCHOOL_STUDENT — Class 10 & Class 12, strict privacy lock)
        # ------------------------------------------------------------------
        school_classes = [
            ("Class 10", "Foundation"),
            ("Class 10", "Foundation"),
            ("Class 12", "PCM Science"),
            ("Class 12", "Commerce"),
            ("Class 12", "Humanities"),
        ]
        for s_idx in range(350):
            yr_cls, stream_name = school_classes[s_idx % len(school_classes)]
            sec = rng.choice(["A", "B", "C"])
            cohort = await get_cohort(jcps.id, stream_name, yr_cls, sec)
            is_logged = (s_idx % 6) != 5  # ~83% logged in
            await create_student_record(
                idx=650 + s_idx,
                segment="SCHOOL_STUDENT",
                email=f"sch.{s_idx+1:04d}@demo1000.example.com",
                full_name=_gen_name(rng),
                city="Jaipur",
                exp_years=0.0,
                work_mode="ANY",
                open_to_hire=False,
                track=None,
                institution=jcps,
                cohort=cohort,
                roll_number=f"JCPS{10 if '10' in yr_cls else 12}{sec}{s_idx+1:03d}",
                degree_label=f"{yr_cls} ({stream_name})",
                grad_year=2026 if "12" in yr_cls else 2028,
                school_stream=stream_name,
                logged_in=is_logged,
            )
            if (s_idx + 1) % 100 == 0:
                await db.commit()

        await db.commit()

        counts_by_seg = dict(
            (
                await db.execute(
                    select(User.learner_segment, func.count(User.id))
                    .where(User.role == "STUDENT")
                    .group_by(User.learner_segment)
                )
            ).all()
        )
        open_to_hire_cnt = (
            await db.execute(
                select(func.count(StudentProfile.id)).where(StudentProfile.open_to_hire == True)  # noqa: E712
            )
        ).scalar_one()

        return {
            "total_students_in_db": sum(int(v) for v in counts_by_seg.values()),
            "counts_by_segment": counts_by_seg,
            "open_to_hire_count": int(open_to_hire_cnt),
        }


def write_sample_upload_files() -> List[str]:
    out_dir = Path(__file__).resolve().parents[3] / "demo_uploads"
    out_dir.mkdir(parents=True, exist_ok=True)
    created: List[str] = []

    # 1. Sample College Roster Excel (.xlsx)
    wb_clg = Workbook()
    ws_clg = wb_clg.active
    assert ws_clg is not None
    ws_clg.append(["Full Name", "Email", "Roll Number", "Department", "Year", "Section", "City"])
    for idx, row in enumerate(
        [
            ["Kavita Soni", "kavita.new2026@demo1000.example.com", "JIT26CS901", "CSE", "4th Year", "A", "Jaipur"],
            ["Manav Joshi", "manav.new2026@demo1000.example.com", "JIT26CS902", "CSE", "4th Year", "A", "Jaipur"],
            ["Neha Agarwal", "neha.new2026@demo1000.example.com", "JIT26DS903", "Data Science", "3rd Year", "B", "Jaipur"],
            ["Yash Sharma", "yash.new2026@demo1000.example.com", "JIT26EC904", "ECE", "3rd Year", "A", "Jaipur"],
            ["Tanvi Jain", "tanvi.new2026@demo1000.example.com", "JIT26MB905", "MBA / Marketing", "4th Year", "B", "Jaipur"],
            ["Harshvardhan Singh", "harsh.new2026@demo1000.example.com", "JIT26AI906", "AI & ML", "3rd Year", "C", "Jaipur"],
        ],
        start=1,
    ):
        ws_clg.append(row)
    clg_path = out_dir / "college_new_batch_upload.xlsx"
    wb_clg.save(clg_path)
    created.append(str(clg_path))

    # 2. Sample School Roster Excel (.xlsx)
    wb_sch = Workbook()
    ws_sch = wb_sch.active
    assert ws_sch is not None
    ws_sch.append(["Full Name", "Email", "Roll Number", "Stream", "Class", "Section", "City"])
    for row in [
        ["Aarohi Bansal", "aarohi.10a@demo1000.example.com", "JCPS10A901", "Foundation", "Class 10", "A", "Jaipur"],
        ["Reyansh Gupta", "reyansh.10b@demo1000.example.com", "JCPS10B902", "Foundation", "Class 10", "B", "Jaipur"],
        ["Ishika Tiwari", "ishika.12pcm@demo1000.example.com", "JCPS12A903", "PCM Science", "Class 12", "A", "Jaipur"],
        ["Devansh Khandelwal", "devansh.12com@demo1000.example.com", "JCPS12B904", "Commerce", "Class 12", "B", "Jaipur"],
    ]:
        ws_sch.append(row)
    sch_path = out_dir / "school_class10_12_upload.xlsx"
    wb_sch.save(sch_path)
    created.append(str(sch_path))

    # 3. Sample Company JD Documents (.txt)
    jd1 = out_dir / "jd_data_engineer_jaipur.txt"
    jd1.write_text(
        "Job Title: Data Engineer\n"
        "Location: Jaipur (Work From Office / WFO)\n"
        "Experience Required: 1 to 4 years\n"
        "Minimum Verified AI Score: 55%\n\n"
        "About the Role:\n"
        "We are hiring a Data Engineer in Jaipur to build scalable ETL pipelines, optimize relational data warehouses,\n"
        "and automate ingestion workflows.\n\n"
        "Required Skills & Subtopics:\n"
        "- SQL & Relational Databases (Window Functions, Query Optimization, Partitioning)\n"
        "- Python Programming (ETL scripts, Error Handling, Collections)\n"
        "- ETL Pipelines & Spark (Incremental CDC, Airflow DAGs)\n",
        encoding="utf-8",
    )
    created.append(str(jd1))

    jd2 = out_dir / "jd_project_manager_marketing_hybrid.txt"
    jd2.write_text(
        "Role: Product / Project Manager (Analytics & Growth)\n"
        "Location: Any / Remote / Hybrid\n"
        "Work Mode: ANY\n"
        "Experience: 1 to 5 years\n"
        "Required Skills: Product Metrics & Funnel Thinking, Agile Delivery & Risk Management, Structured Communication & Explanation, Campaign Planning & ROAS Analytics\n",
        encoding="utf-8",
    )
    created.append(str(jd2))

    return created


if __name__ == "__main__":
    summary = asyncio.run(seed_demo_data())
    files = write_sample_upload_files()
    print("SEED_SUMMARY:", summary)
    print("SAMPLE_FILES:", files)
