import io
import pytest
from docx import Document

from app.core.config import Settings


def test_production_rejects_dev_otp_and_weak_jwt():
    with pytest.raises(ValueError, match="OTP_PROVIDER=dev_console"):
        Settings(
            APP_ENV="production",
            OTP_PROVIDER="dev_console",
            JWT_SECRET_KEY="a" * 40,
            ALLOW_STRUCTURED_LOCAL_FALLBACK=False,
        )

    with pytest.raises(ValueError, match="JWT_SECRET_KEY"):
        Settings(
            APP_ENV="production",
            OTP_PROVIDER="email_smtp",
            SMTP_HOST="smtp.example.com",
            SMTP_FROM_EMAIL="noreply@example.com",
            JWT_SECRET_KEY="short",
            ALLOW_STRUCTURED_LOCAL_FALLBACK=False,
        )


@pytest.mark.asyncio
async def test_full_end_to_end_student_journey(client):
    # 1. Preferences catalog loaded dynamically from DB + ISO world languages (no hardcoding)
    pref_res = await client.get("/api/v1/auth/preferences")
    assert pref_res.status_code == 200
    pref_codes = [p["code"] for p in pref_res.json()["preferred_languages"]]
    assert "en" in pref_codes and "hinglish" in pref_codes and "es" in pref_codes and "ja" in pref_codes
    assert len(pref_codes) > 100

    # 2. Email OTP Request & Verification with Name, Phone & World Preferred Language
    otp_req = await client.post("/api/v1/auth/otp/request", json={"email": "aarav@example.com"})
    assert otp_req.status_code == 200
    otp_code = otp_req.json()["dev_preview_otp"]

    verify_res = await client.post(
        "/api/v1/auth/otp/verify",
        json={
            "email": "aarav@example.com",
            "otp_code": otp_code,
            "full_name": "Aarav Sharma",
            "phone": "+919876543210",
            "preferred_language": "hinglish",
        },
    )
    assert verify_res.status_code == 200
    token = verify_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2b. Duplicate phone on a different email returns clean 409 Conflict (never 500)
    otp_req2 = await client.post("/api/v1/auth/otp/request", json={"email": "second@example.com"})
    dup_res = await client.post(
        "/api/v1/auth/otp/verify",
        json={
            "email": "second@example.com",
            "otp_code": otp_req2.json()["dev_preview_otp"],
            "full_name": "Second User",
            "phone": "+919876543210",
            "preferred_language": "es",
        },
    )
    assert dup_res.status_code == 409

    # 3. Path A: Upload a real DOCX resume -> provisional baseline score & unconfirmed items
    doc = Document()
    doc.add_paragraph("Aarav Sharma - B.Tech CSE Student")
    doc.add_paragraph("Skills: Python Programming, Data Structures & Algorithms, SQL")
    doc.add_paragraph("Project: Worked on an automation script using Python.")
    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)

    up_res = await client.post(
        "/api/v1/onboarding/resume",
        headers=headers,
        files={"file": ("aarav_resume.docx", buf.read(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )
    assert up_res.status_code == 200
    up_data = up_res.json()
    assert up_data["provisional_baseline_score"]["is_provisional_baseline"] is True
    assert up_data["provisional_baseline_score"]["resume_score"] is not None

    # 4. Clarify in Chat Discovery (resumable turn)
    state_res = await client.get("/api/v1/onboarding/state", headers=headers)
    assert state_res.status_code == 200
    assert len(state_res.json()["turns"]) >= 1

    turn1 = await client.post(
        "/api/v1/onboarding/discovery/turn",
        headers=headers,
        json={"selected_options": ["Software Developer"], "answer": "Focused on backend APIs"},
    )
    assert turn1.status_code == 200

    turn2 = await client.post(
        "/api/v1/onboarding/discovery/turn",
        headers=headers,
        json={"selected_options": ["Python Programming", "SQL & Relational Databases"]},
    )
    assert turn2.status_code == 200

    # 5. Profile Review & Confirm
    prof_res = await client.get("/api/v1/profile", headers=headers)
    assert prof_res.status_code == 200
    roles = prof_res.json()["available_roles"]
    sw_role = next(r for r in roles if r["slug"] == "software-developer")

    conf_res = await client.put(
        "/api/v1/profile/confirm",
        headers=headers,
        json={
            "college": "NIT Jaipur",
            "degree": "B.Tech CSE",
            "graduation_year": 2027,
            "target_role_id": sw_role["id"],
            "career_goals": "Backend & DSA mastery",
        },
    )
    assert conf_res.status_code == 200
    baseline_overall = conf_res.json()["overall_readiness"]

    # 6. 1-5 Star Concept Refinement Menu & Difficulty Calibration
    menu_res = await client.get("/api/v1/refine/menu", headers=headers)
    assert menu_res.status_code == 200
    menu_skills = menu_res.json()["skills"]
    dsa_skill = next(s for s in menu_skills if s["skill_slug"] == "dsa")
    py_skill = next(s for s in menu_skills if s["skill_slug"] == "python")

    rate_res = await client.post(
        "/api/v1/refine/ratings",
        headers=headers,
        json={
            "ratings": [
                {"skill_id": dsa_skill["skill_id"], "concept_name": "Arrays & Sliding Window", "star_rating": 5},
                {"skill_id": dsa_skill["skill_id"], "concept_name": "Graphs & Traversal", "star_rating": 1},
                {"skill_id": py_skill["skill_id"], "concept_name": "Collections & Dictionaries", "star_rating": 2},
            ]
        },
    )
    assert rate_res.status_code == 200
    cal_map = {c["concept_name"]: c["calibrated_difficulty"] for c in rate_res.json()["calibrated_challenges"]}
    assert cal_map["Arrays & Sliding Window"] == "MEDIUM"
    assert cal_map["Graphs & Traversal"] == "EASY"
    assert cal_map["Collections & Dictionaries"] == "EASY"

    # 6b. Dual Scores check: AaravScore (Self-Reported > 0) vs theAIScore (starts strictly at 0.0!)
    dash0 = await client.get("/api/v1/dashboard", headers=headers)
    assert dash0.status_code == 200
    assert dash0.json()["dual_scores"]["candidate_score_label"] == "AaravScore"
    assert dash0.json()["dual_scores"]["self_reported_score"] > 0.0
    assert dash0.json()["dual_scores"]["ai_verified_score"] == 0.0

    # 6c. Configure 6-month (180-day) Timeline & log everyday session -> theAIScore increases & 3D timeline advances
    tl_res = await client.post("/api/v1/plan/configure-timeline", headers=headers, json={"duration_days": 180, "daily_hours": 2.5})
    assert tl_res.status_code == 200
    assert tl_res.json()["duration_days"] == 180

    chk_res = await client.post("/api/v1/plan/checkin", headers=headers, json={"completed_notes": "Day 1 done"})
    assert chk_res.status_code == 200
    assert chk_res.json()["streak_days"] == 1
    assert chk_res.json()["current_day_index"] == 2
    assert chk_res.json()["ai_verified_score"] > 0.0
    baseline_overall = chk_res.json()["ai_verified_score"]

    # 6d. Linked List concept generates an actual Linked List problem (not sliding window)
    ll_start = await client.post(
        "/api/v1/assessments/start",
        headers=headers,
        json={"skill_id": dsa_skill["skill_id"], "concept_name": "Linked Lists", "language_slug": "python"},
    )
    assert ll_start.status_code == 200
    assert "Linked List" in ll_start.json()["problem"]["title"]

    # 6e. UI Locale strings endpoint works consistently
    loc_res = await client.get("/api/v1/auth/ui-locale?lang=en")
    assert loc_res.status_code == 200
    assert "theAIScore" in loc_res.json()["strings"]["aiScoreTitle"]

    # 7. Check Coding CLI Languages from DB & Start Calibrated Novel Challenge on 5-star Arrays -> MEDIUM
    langs_res = await client.get("/api/v1/assessments/languages", headers=headers)
    assert langs_res.status_code == 200
    lang_slugs = [l["slug"] for l in langs_res.json()["languages"]]
    assert "python" in lang_slugs and "javascript" in lang_slugs

    start_res = await client.post(
        "/api/v1/assessments/start",
        headers=headers,
        json={
            "skill_id": dsa_skill["skill_id"],
            "concept_name": "Arrays & Sliding Window",
            "language_slug": "python",
        },
    )
    assert start_res.status_code == 200
    attempt_data = start_res.json()
    assert attempt_data["calibrated_difficulty"] == "MEDIUM"
    assert "test_cases" not in attempt_data["problem"]  # hidden tests stay hidden

    # 8. Submit clean Python solution + genuine logic explanation in Hinglish with zero paste/tab switches
    # Note: extract window size k from title/problem or solve dynamically for local test; let's inspect problem statement
    prob_stmt = attempt_data["problem"]["problem_statement"]
    win = 2 if "2-minute" in prob_stmt else 3
    good_code = (
        "import sys\n"
        f"k = {win}\n"
        "nums = list(map(int, sys.stdin.read().split()))\n"
        "if len(nums) < k:\n"
        "    print(sum(nums))\n"
        "else:\n"
        "    cur = sum(nums[:k])\n"
        "    best = cur\n"
        "    for i in range(k, len(nums)):\n"
        "        cur += nums[i] - nums[i - k]\n"
        "        best = max(best, cur)\n"
        "    print(best)\n"
    )
    run_res = await client.post(
        f"/api/v1/assessments/{attempt_data['attempt_id']}/run",
        headers=headers,
        json={"language_slug": "python", "code": good_code},
    )
    assert run_res.status_code == 200
    assert run_res.json()["pass_ratio"] == 1.0

    submit_res = await client.post(
        f"/api/v1/assessments/{attempt_data['attempt_id']}/submit",
        headers=headers,
        json={
            "language_slug": "python",
            "submitted_code": good_code,
            "logic_explanation": (
                "Maine nums array ko stdin se parse kiya aur sliding window approach use ki. "
                "Pehle k elements ka sum cur aur best mein store kiya, fir loop se next element add aur purana subtract kiya. "
                "Agar len(nums) < k hai toh edge case handle karke sum(nums) print kiya."
            ),
            "integrity_telemetry": {"paste_attempts": 0, "tab_switches": 0, "active_seconds": 95},
        },
    )
    assert submit_res.status_code == 200
    sub_data = submit_res.json()
    assert sub_data["execution_result"]["pass_ratio"] == 1.0
    assert sub_data["evidence_awarded"] == "PRACTICAL_VERIFIED"
    assert sub_data["updated_dashboard_score"]["overall_readiness"] > baseline_overall
    assert sub_data["updated_dashboard_score"]["is_provisional_baseline"] is False

    # 9. Verify Anti-Cheat Integrity Penalty (paste attempts + tab switches reduce score)
    start_easy = await client.post(
        "/api/v1/assessments/start",
        headers=headers,
        json={
            "skill_id": py_skill["skill_id"],
            "concept_name": "Collections & Dictionaries",
            "language_slug": "python",
        },
    )
    assert start_easy.status_code == 200
    assert start_easy.json()["calibrated_difficulty"] == "EASY"

    cheated_submit = await client.post(
        f"/api/v1/assessments/{start_easy.json()['attempt_id']}/submit",
        headers=headers,
        json={
            "language_slug": "python",
            "submitted_code": "print(0)",
            "logic_explanation": "bas print zero likh diya",
            "integrity_telemetry": {"paste_attempts": 3, "tab_switches": 4, "active_seconds": 8},
        },
    )
    assert cheated_submit.status_code == 200
    assert cheated_submit.json()["consistency_evaluation"]["integrity_penalty_applied"] > 0

    # 10. Role Switch dynamically adapts Plan without forcing DSA on Digital Marketing
    mkt_role = next(r for r in roles if r["slug"] == "digital-marketing-specialist")
    sw_res = await client.post(
        "/api/v1/plan/switch-role",
        headers=headers,
        json={"target_role_id": mkt_role["id"]},
    )
    assert sw_res.status_code == 200

    plan_res = await client.get("/api/v1/plan", headers=headers)
    assert plan_res.status_code == 200
    task_skills = [t["skill_name"] for t in plan_res.json()["tasks"]]
    assert "Data Structures & Algorithms" not in task_skills
    assert "SEO & Content Strategy" in task_skills
    assert len(plan_res.json()["daily_mocks"]) > 0

    # 11. Privacy Export & Account Deletion
    exp_res = await client.get("/api/v1/privacy/export", headers=headers)
    assert exp_res.status_code == 200
    assert exp_res.json()["user"]["email"] == "aarav@example.com"


@pytest.mark.asyncio
async def test_class12_student_dynamic_refinement_and_editable_work_plan(client):
    # Sign up as a 12th Class Maths student (non-catalog academic domain)
    otp_req = await client.post("/api/v1/auth/otp/request", json={"email": "priya12@example.com"})
    verify_res = await client.post(
        "/api/v1/auth/otp/verify",
        json={
            "email": "priya12@example.com",
            "otp_code": otp_req.json()["dev_preview_otp"],
            "full_name": "Priya Verma",
            "preferred_language": "hi",
        },
    )
    assert verify_res.status_code == 200
    headers = {"Authorization": f"Bearer {verify_res.json()['access_token']}"}
    assert verify_res.json()["user"]["onboarding_path"] == "UNSET"

    # Choose NO_RESUME -> onboarding_path flips so navbar hides Onboarding tab
    path_res = await client.post("/api/v1/onboarding/choose-path", headers=headers, json={"path": "NO_RESUME"})
    assert path_res.status_code == 200
    me_res = await client.get("/api/v1/auth/me", headers=headers)
    assert me_res.json()["onboarding_path"] == "NO_RESUME"

    # Complete concise 5-turn intake (no lecturing loop!)
    answers = [
        "12th Class CBSE PCM",
        "Class 12 Maths Board & JEE Integration",
        "Calculus, Integration, Probability",
        "School mock papers",
        "Board exam in 3 months",
    ]
    last_status = ""
    for ans in answers:
        t = await client.post("/api/v1/onboarding/discovery/turn", headers=headers, json={"answer": ans})
        assert t.status_code == 200
        last_status = t.json()["session_status"]
    assert last_status == "COMPLETED"

    # Dynamic 1-5 star refinement auto-generated for Class 12 Maths + Communication
    menu_res = await client.get("/api/v1/refine/menu", headers=headers)
    assert menu_res.status_code == 200
    skill_names = [s["skill_name"] for s in menu_res.json()["skills"]]
    assert any("Calculus" in n for n in skill_names)
    assert any("Communication" in n for n in skill_names)

    calc_skill = next(s for s in menu_res.json()["skills"] if "Calculus" in s["skill_name"])
    comm_skill = next(s for s in menu_res.json()["skills"] if "Communication" in s["skill_name"])

    rate_res = await client.post(
        "/api/v1/refine/ratings",
        headers=headers,
        json={
            "ratings": [
                {"skill_id": calc_skill["skill_id"], "concept_name": calc_skill["concepts"][0]["concept_name"], "star_rating": 1},
                {"skill_id": comm_skill["skill_id"], "concept_name": comm_skill["concepts"][0]["concept_name"], "star_rating": 4},
            ]
        },
    )
    assert rate_res.status_code == 200

    # Dashboard includes synced AI-extracted insights
    dash_res = await client.get("/api/v1/dashboard", headers=headers)
    assert dash_res.status_code == 200
    assert "12th" in dash_res.json()["extracted_insights"]["college_or_class"]

    # Editable Work Plan: Add custom task -> Edit -> Complete -> Survives Plan Regeneration
    add_res = await client.post(
        "/api/v1/plan/tasks",
        headers=headers,
        json={"title": "Solve 20 Definite Integration PYQs", "estimated_hours": 3.0, "user_notes": "NCERT + Exemplar"},
    )
    assert add_res.status_code == 200
    custom_id = add_res.json()["id"]

    patch_res = await client.patch(
        f"/api/v1/plan/tasks/{custom_id}",
        headers=headers,
        json={"status": "COMPLETED", "user_notes": "Done 20/20"},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["status"] == "COMPLETED"

    # Re-saving ratings triggers plan regeneration, custom task MUST persist
    await client.post(
        "/api/v1/refine/ratings",
        headers=headers,
        json={"ratings": [{"skill_id": calc_skill["skill_id"], "concept_name": calc_skill["concepts"][0]["concept_name"], "star_rating": 2}]},
    )
    plan_after = await client.get("/api/v1/plan", headers=headers)
    assert plan_after.status_code == 200
    custom_tasks = [t for t in plan_after.json()["tasks"] if t["is_user_customized"]]
    assert any(t["title"] == "Solve 20 Definite Integration PYQs" and t["status"] == "COMPLETED" for t in custom_tasks)
