import pytest

from app.adapters.youtube import YouTubeAdapter, parse_iso8601_duration, parse_youtube_video_id
from app.core.config import get_settings


def test_youtube_url_and_duration_parsing_without_regexes():
    assert parse_youtube_video_id("https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=42s") == "dQw4w9WgXcQ"
    assert parse_youtube_video_id("https://youtu.be/aircAruvnKk?si=xyz") == "aircAruvnKk"
    assert parse_youtube_video_id("https://www.youtube.com/embed/kCc8FmEb1nY") == "kCc8FmEb1nY"
    assert parse_youtube_video_id("kCc8FmEb1nY") == "kCc8FmEb1nY"
    assert parse_youtube_video_id("https://evil.example.com/watch?v=bad") is None
    assert parse_iso8601_duration("PT1H24M10S") == 5050
    assert parse_iso8601_duration("PT18M5S") == 1085


@pytest.mark.asyncio
async def test_study_player_curation_anti_skip_and_2stage_cross_exam_e2e(client, monkeypatch):
    # 1. Authenticate new student
    otp_req = await client.post("/api/v1/auth/otp/request", json={"email": "nlp.learner@example.com"})
    assert otp_req.status_code == 200
    verify_res = await client.post(
        "/api/v1/auth/otp/verify",
        json={
            "email": "nlp.learner@example.com",
            "otp_code": otp_req.json()["dev_preview_otp"],
            "full_name": "Priya Nair",
            "phone": "+919811112222",
            "preferred_language": "en",
        },
    )
    assert verify_res.status_code == 200
    headers = {"Authorization": f"Bearer {verify_res.json()['access_token']}"}

    # Complete chat discovery cleanly for AI/ML + NLP (creates CASE_RUBRIC & CODING_CLI dynamic skills + plan)
    choose = await client.post("/api/v1/onboarding/choose-path", headers=headers, json={"path": "NO_RESUME"})
    assert choose.status_code == 200
    for ans in [
        "B.Tech Final Year",
        "AI/ML & NLP Engineer",
        "NLP, Transformers, Python, Communication",
        "Built sentiment classification project",
        "3 months interview readiness",
    ]:
        turn_res = await client.post("/api/v1/onboarding/discovery/turn", headers=headers, json={"answer": ans})
        assert turn_res.status_code == 200

    menu_res = await client.get("/api/v1/refine/menu", headers=headers)
    assert menu_res.status_code == 200
    skills = menu_res.json()["skills"]
    assert len(skills) > 0
    # Ensure at least one CASE_RUBRIC skill exists (fallback Communication or AI/ML concepts)
    case_skill = next((s for s in skills if s["assessment_mode"] == "CASE_RUBRIC"), skills[0])

    # Load Work Plan & verify initial theAIScore is 0.0%
    dash_before = await client.get("/api/v1/dashboard", headers=headers)
    assert dash_before.status_code == 200
    assert dash_before.json()["dual_scores"]["ai_verified_score"] == 0.0

    plan_res = await client.get("/api/v1/plan", headers=headers)
    assert plan_res.status_code == 200
    tasks = plan_res.json()["tasks"]
    assert len(tasks) > 0
    target_task = tasks[0]

    # 2. Mock YouTube API + Transcript API to verify dynamic AI completeness filtering (reject 3-min teaser, keep full lecture)
    monkeypatch.setenv("YOUTUBE_API_KEY", "fake-yt-key-for-test")
    get_settings.cache_clear()

    async def fake_search(self, **kwargs):
        return [
            {
                "youtube_video_id": "TeaserClip1",
                "title": "NLP in 3 Minutes!",
                "channel_name": "QuickClips",
                "description_excerpt": "Short hype summary",
                "chapters": [],
                "duration_seconds": 180,
                "view_count": 50000,
                "external_url": "https://www.youtube.com/watch?v=TeaserClip1",
                "default_audio_language": "en",
            },
            {
                "youtube_video_id": "FullLectur1",
                "title": f"Complete Lecture: {target_task['title']}",
                "channel_name": "DeepTech University",
                "description_excerpt": "00:00 Intuition\n10:15 Core Mechanics\n22:00 Worked Example\n34:00 Pitfalls",
                "chapters": ["00:00 Intuition", "10:15 Core Mechanics", "22:00 Worked Example"],
                "duration_seconds": 2280,
                "view_count": 120000,
                "external_url": "https://www.youtube.com/watch?v=FullLectur1",
                "default_audio_language": "en",
            },
        ]

    async def fake_transcript(self, video_id: str, **kwargs):
        if video_id == "FullLectur1":
            return (
                "Today we derive the full mathematics, intuition, edge cases, complexity trade-offs, "
                "and end-to-end worked example step by step..."
            )
        return ""

    monkeypatch.setattr(YouTubeAdapter, "search_embeddable_lectures", fake_search)
    monkeypatch.setattr(YouTubeAdapter, "fetch_transcript_excerpt", fake_transcript)

    res_curate = await client.get(f"/api/v1/resources/for-task/{target_task['id']}", headers=headers)
    assert res_curate.status_code == 200
    body_c = res_curate.json()
    assert len(body_c["required_subtopics"]) >= 4
    assert body_c["study_guide"]["key_concepts"]
    assert len(body_c["resources"]) == 1
    chosen = body_c["resources"][0]
    assert chosen["youtube_video_id"] == "FullLectur1"
    assert chosen["channel_name"] == "DeepTech University"
    assert chosen["completeness_score"] >= 75

    # Reset env cache cleanly
    monkeypatch.setenv("YOUTUBE_API_KEY", "")
    get_settings.cache_clear()

    # 3. Anti-skip Watch Heartbeat verification (skipping does NOT complete video; watching does NOT raise theAIScore)
    skip_hb = await client.post(
        "/api/v1/resources/watch-heartbeat",
        headers=headers,
        json={
            "task_id": target_task["id"],
            "youtube_video_id": "FullLectur1",
            "duration_seconds": 300,
            "newly_watched_buckets": [0, 59],  # Jumped straight from 0s to 295s
        },
    )
    assert skip_hb.status_code == 200
    assert skip_hb.json()["unique_watched_seconds"] == 10
    assert skip_hb.json()["is_completed"] is False

    # Simulate genuine watching across 54 of 60 buckets (90% >= 85%) in chunks of <= 12
    for start in range(0, 54, 10):
        chunk = list(range(start, min(54, start + 10)))
        hb = await client.post(
            "/api/v1/resources/watch-heartbeat",
            headers=headers,
            json={
                "task_id": target_task["id"],
                "youtube_video_id": "FullLectur1",
                "duration_seconds": 300,
                "newly_watched_buckets": chunk,
            },
        )
        assert hb.status_code == 200
    assert hb.json()["is_completed"] is True

    # Confirm passive watching alone NEVER raises theAIScore
    dash_after_watch = await client.get("/api/v1/dashboard", headers=headers)
    assert dash_after_watch.json()["dual_scores"]["ai_verified_score"] == 0.0

    # 4. 2-Stage Non-Coding Verification (Applied Scenario -> Live Feynman Cross-Exam -> ConceptMastery + theAIScore)
    raw_concepts = case_skill.get("concepts") or []
    concept = raw_concepts[0]["concept_name"] if raw_concepts and isinstance(raw_concepts[0], dict) else (raw_concepts[0] if raw_concepts else "Core Concept")
    start_assm = await client.post(
        "/api/v1/assessments/start",
        headers=headers,
        json={"skill_id": case_skill["skill_id"], "concept_name": concept},
    )
    assert start_assm.status_code == 200
    attempt_id = start_assm.json()["attempt_id"]

    ce_start = await client.post(
        f"/api/v1/assessments/{attempt_id}/cross-exam/start",
        headers=headers,
        json={
            "submitted_code": "I analyzed edge cases, baseline assumptions, latency vs accuracy trade-offs, and quantitative metrics to validate system outcomes reliably.",
            "logic_explanation": "Structured reasoning comparing alternative methods step by step with concrete validation thresholds and fallback handling.",
            "integrity_telemetry": {"paste_attempts": 0, "tab_switches": 0, "active_seconds": 95},
        },
    )
    assert ce_start.status_code == 200
    probes = ce_start.json()["probes"]
    assert len(probes) >= 1
    assert ce_start.json()["verification_stage"] == "CROSS_EXAM_ACTIVE"

    ce_submit = await client.post(
        f"/api/v1/assessments/{attempt_id}/cross-exam/submit",
        headers=headers,
        json={
            "answers": [
                {
                    "probe_id": p["id"],
                    "question": p["question"],
                    "answer": "Because removing the baseline assumption causes silent failure under skewed inputs, so we calibrate thresholds dynamically and monitor variance.",
                }
                for p in probes
            ],
            "integrity_telemetry": {"paste_attempts": 0, "tab_switches": 0, "active_seconds": 145},
        },
    )
    assert ce_submit.status_code == 200
    ce_data = ce_submit.json()
    assert ce_data["verification_stage"] == "EVALUATED"
    assert ce_data["mathematical_score"] > 0.0
    assert ce_data["updated_dashboard_score"]["ai_verified_score"] > 0.0

    mastery_res = await client.get("/api/v1/resources/concept-mastery", headers=headers)
    assert mastery_res.status_code == 200
    mastery_items = mastery_res.json()["concepts"]
    assert len(mastery_items) == 1
    assert mastery_items[0]["concept_name"] == concept
    assert mastery_items[0]["mastery_score"] == ce_data["mathematical_score"]

    dash_final = await client.get("/api/v1/dashboard", headers=headers)
    assert len(dash_final.json()["recent_assessments"]) >= 1
    plan_final = await client.get("/api/v1/plan", headers=headers)
    assert plan_final.json()["game_progress"]["total_xp"] > 0
    assert plan_final.json()["game_progress"]["completed_videos"] >= 1


@pytest.mark.asyncio
async def test_phone_identity_isolation_and_step_by_step_resume(client):
    # 1. Student A (Neerav) registers with phone +919900001111 on shared inbox
    otp1 = await client.post("/api/v1/auth/otp/request", json={"email": "shared.inbox@example.com"})
    v1 = await client.post(
        "/api/v1/auth/otp/verify",
        json={
            "email": "shared.inbox@example.com",
            "otp_code": otp1.json()["dev_preview_otp"],
            "full_name": "Neerav",
            "phone": "+919900001111",
            "preferred_language": "en",
        },
    )
    assert v1.status_code == 200
    assert v1.json()["is_new_user"] is True
    assert v1.json()["user"]["journey_stage"] == "ONBOARDING"
    assert v1.json()["user"]["resume_route"] == "/onboarding"
    h1 = {"Authorization": f"Bearer {v1.json()['access_token']}"}

    # Neerav advances to DISCOVERY step
    await client.post("/api/v1/onboarding/choose-path", headers=h1, json={"path": "NO_RESUME"})
    me1 = await client.get("/api/v1/auth/me", headers=h1)
    assert me1.json()["journey_stage"] == "DISCOVERY"
    assert me1.json()["resume_route"] == "/discovery"

    # 2. Student B (Bhunesh) enters a NEW phone number +919900002222 on same email -> isolated fresh user!
    otp2 = await client.post("/api/v1/auth/otp/request", json={"email": "shared.inbox@example.com"})
    v2 = await client.post(
        "/api/v1/auth/otp/verify",
        json={
            "email": "shared.inbox@example.com",
            "otp_code": otp2.json()["dev_preview_otp"],
            "full_name": "Bhunesh",
            "phone": "+919900002222",
            "preferred_language": "hinglish",
        },
    )
    assert v2.status_code == 200
    assert v2.json()["is_new_user"] is True
    assert v2.json()["user"]["full_name"] == "Bhunesh"
    assert v2.json()["user"]["journey_stage"] == "ONBOARDING"
    assert v2.json()["user"]["resume_route"] == "/onboarding"
    assert v2.json()["user"]["id"] != v1.json()["user"]["id"]

    # 3. Returning Student A (Neerav) signs back in with +919900001111 -> resumes exactly at /discovery!
    otp3 = await client.post("/api/v1/auth/otp/request", json={"email": "shared.inbox@example.com"})
    v3 = await client.post(
        "/api/v1/auth/otp/verify",
        json={
            "email": "shared.inbox@example.com",
            "otp_code": otp3.json()["dev_preview_otp"],
            "phone": "+919900001111",
        },
    )
    assert v3.status_code == 200
    assert v3.json()["is_new_user"] is False
    assert v3.json()["user"]["full_name"] == "Neerav"
    assert v3.json()["user"]["journey_stage"] == "DISCOVERY"
    assert v3.json()["user"]["resume_route"] == "/discovery"


@pytest.mark.asyncio
async def test_multi_path_deep_discovery_premature_guard_and_edit_rewind(client, monkeypatch):
    from app.adapters.llm import LLMGateway

    otp = await client.post("/api/v1/auth/otp/request", json={"email": "explorer@example.com"})
    ver = await client.post(
        "/api/v1/auth/otp/verify",
        json={
            "email": "explorer@example.com",
            "otp_code": otp.json()["dev_preview_otp"],
            "full_name": "Rohan Das",
            "phone": "+919900003333",
            "preferred_language": "en",
        },
    )
    assert ver.status_code == 200
    headers = {"Authorization": f"Bearer {ver.json()['access_token']}"}

    await client.post("/api/v1/onboarding/choose-path", headers=headers, json={"path": "NO_RESUME"})

    # 1. Turn 1: background
    t1 = await client.post(
        "/api/v1/onboarding/discovery/turn",
        headers=headers,
        json={"answer": "B.Tech 2nd Year CSE"},
    )
    assert t1.status_code == 200
    assert t1.json()["session_status"] == "IN_PROGRESS"
    # Role selection allows selecting multiple paths when confused/exploring
    assert t1.json()["allow_multiple"] is True

    # 2. Turn 2: Student ticks MULTIPLE conflicting paths -> AI stays IN_PROGRESS and asks clarification
    roles_in_opts = t1.json()["quick_options"]
    assert len(roles_in_opts) >= 2
    t2 = await client.post(
        "/api/v1/onboarding/discovery/turn",
        headers=headers,
        json={"selected_options": [roles_in_opts[0], roles_in_opts[1]]},
    )
    assert t2.status_code == 200
    assert t2.json()["session_status"] == "IN_PROGRESS"
    assert "multiple" in t2.json()["ai_message"].lower() or "Hybrid" in " ".join(t2.json()["quick_options"])

    # 3. Inspect state turns and EDIT Turn 2 -> rewind downstream & change direction to single path cleanly
    st = await client.get("/api/v1/onboarding/state", headers=headers)
    student_turns = [t for t in st.json()["turns"] if t["speaker"] == "STUDENT"]
    assert len(student_turns) == 2
    turn2_id = student_turns[1]["id"]

    edit_res = await client.patch(
        f"/api/v1/onboarding/discovery/turn/{turn2_id}",
        headers=headers,
        json={"answer": "Digital Marketing Specialist", "selected_options": []},
    )
    assert edit_res.status_code == 200
    assert edit_res.json()["session_status"] == "IN_PROGRESS"
    # Verify stale explored_paths from the undone multi-select were cleanly rewound
    assert "explored_paths" not in edit_res.json()["collected_state"]

    # 4. Verify Premature Completion Guard when LLM tries to finish after only 2-3 turns
    async def premature_llm(self, db, *, feature, **kwargs):
        if feature == "chat_discovery":
            return {
                "updated_state": {"target_role_title": "Digital Marketing Specialist"},
                "needs_path_clarification": False,
                "missing_pillars": ["projects_or_practical_exposure", "timeline_constraints_and_weak_areas"],
                "is_completed": True,  # Premature attempt!
                "next_question": "I have created your personalized 1-5 star section.",
                "quick_options": [],
                "allow_multiple": True,
                "needs_confirmation": True,
            }
        if feature == "chat_discovery_deepen":
            return {
                "updated_state": {"target_role_title": "Digital Marketing Specialist", "skills_or_subjects": "SEO"},
                "needs_path_clarification": False,
                "missing_pillars": ["projects_or_practical_exposure"],
                "is_completed": False,
                "next_question": "Have you run any campaigns or marketing projects yet?",
                "quick_options": ["No campaigns yet", "College event promo"],
                "allow_multiple": True,
                "needs_confirmation": False,
            }
        return None

    monkeypatch.setattr(LLMGateway, "generate_json", premature_llm)
    t3_guarded = await client.post(
        "/api/v1/onboarding/discovery/turn",
        headers=headers,
        json={"answer": "SEO basics only"},
    )
    assert t3_guarded.status_code == 200
    assert t3_guarded.json()["session_status"] == "IN_PROGRESS"
    assert "campaigns or marketing projects" in t3_guarded.json()["ai_message"]


@pytest.mark.asyncio
async def test_llm_timeout_retry_and_fallback_never_resets_captured_state(client, monkeypatch):
    import httpx
    from app.adapters.llm import LLMGateway

    otp = await client.post("/api/v1/auth/otp/request", json={"email": "resilience@example.com"})
    ver = await client.post(
        "/api/v1/auth/otp/verify",
        json={
            "email": "resilience@example.com",
            "otp_code": otp.json()["dev_preview_otp"],
            "full_name": "Karan",
            "phone": "+919900004444",
            "preferred_language": "en",
        },
    )
    headers = {"Authorization": f"Bearer {ver.json()['access_token']}"}
    await client.post("/api/v1/onboarding/choose-path", headers=headers, json={"path": "NO_RESUME"})

    # Turn 1: provide college
    await client.post("/api/v1/onboarding/discovery/turn", headers=headers, json={"answer": "B.Tech JIET College"})

    # Turn 2: simulate LLM dropping keys -> _merge_preserved_state keeps education_or_class intact!
    # Also simulate 1st call timing out (ReadTimeout) and 2nd call (retry) succeeding!
    call_models = []

    async def flaky_call_gemini(self, api_key, model, system_prompt, user_text, timeout):
        call_models.append(model)
        if len(call_models) == 1:
            raise httpx.ReadTimeout("")
        return (
            {
                "updated_state": {"target_role_title": "Website Developer"},  # Notice education_or_class omitted!
                "needs_path_clarification": False,
                "missing_pillars": ["current_foundation_and_subtopics"],
                "is_completed": False,
                "next_question": "Which web technologies have you tried?",
                "quick_options": ["HTML/CSS", "JavaScript"],
                "allow_multiple": True,
            },
            100,
            50,
        )

    monkeypatch.setenv("LLM_API_KEY", "test-key")
    get_settings.cache_clear()
    monkeypatch.setattr(LLMGateway, "_call_gemini", flaky_call_gemini)

    t2 = await client.post("/api/v1/onboarding/discovery/turn", headers=headers, json={"answer": "Website Developer"})
    assert t2.status_code == 200
    assert len(call_models) == 2
    assert t2.json()["collected_state"]["education_or_class"] == "B.Tech JIET College"
    assert t2.json()["collected_state"]["target_role_title"] == "Website Developer"

    # Turn 3: If BOTH attempts fail with a key configured -> retryable 503 (no canned fallback that could
    # end the interview), and nothing captured so far is lost.
    async def always_timeout(self, *args, **kwargs):
        raise httpx.ReadTimeout("")

    monkeypatch.setattr(LLMGateway, "_call_gemini", always_timeout)
    t3 = await client.post("/api/v1/onboarding/discovery/turn", headers=headers, json={"answer": "Not sure about web stack"})
    assert t3.status_code == 503
    state = (await client.get("/api/v1/onboarding/state", headers=headers)).json()
    assert state["session"]["status"] != "COMPLETED"
    assert state["session"]["collected_state"]["education_or_class"] == "B.Tech JIET College"

    monkeypatch.setenv("LLM_API_KEY", "")
    get_settings.cache_clear()

