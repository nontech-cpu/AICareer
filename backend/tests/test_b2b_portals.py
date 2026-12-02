import io
import pytest
from openpyxl import Workbook

from app.adapters.llm import LLMGateway


def _build_sample_xlsx(rows: list[list[object]]) -> bytes:
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    for row in rows:
        ws.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


@pytest.mark.asyncio
async def test_b2b_college_school_company_full_isolation_and_workflows(client, monkeypatch):
    # Ensure deterministic non-hardcoded JD extraction in offline test mode
    async def fake_generate_json(self, db, *, user_id=None, feature="", system_prompt="", user_payload=None, **kwargs):
        jd_text = str((user_payload or {}).get("jd_text", "")).lower()
        if feature == "company_jd_extractor" or "jaipur" in jd_text:
            return {
                "role_title": "Data Engineer",
                "location": "Jaipur",
                "work_mode": "WFO",
                "min_experience_years": 2.0,
                "max_experience_years": 4.0,
                "min_ai_score": 50.0,
                "required_skills": ["SQL", "ETL Pipelines", "Python"],
                "summary": "Build warehouse ETL pipelines in Jaipur.",
            }
        return {"concepts": []}

    monkeypatch.setattr(LLMGateway, "generate_json", fake_generate_json)

    # 1. Register a College Admin workspace
    col_reg = await client.post(
        "/api/v1/auth/institution/register",
        json={
            "institution_type": "COLLEGE",
            "institution_name": "Jaipur Institute of Technology",
            "city": "Jaipur",
            "full_name": "Dr.Meera TPO",
            "email": "tpo@jit.edu",
            "password": "StrongPassword123!",
            "campus_hiring_mode": "TPO_ROUTED_HIRING",
        },
    )
    assert col_reg.status_code == 200
    col_data = col_reg.json()
    assert col_data["user"]["portal_route"] == "/campus/dashboard"
    col_headers = {"Authorization": f"Bearer {col_data['access_token']}"}
    college_inst_id = col_data["user"]["institution_id"]

    # 2. College uploads an Excel (.xlsx) student roster with 3rd & 4th year students
    xlsx_bytes = _build_sample_xlsx(
        [
            ["Full Name", "Email", "Roll Number", "Department", "Year", "Section", "City"],
            ["Rohan Verma", "rohan@jit.edu", "JIT22CS01", "CSE", "4th Year", "A", "Jaipur"],
            ["Sneha Patel", "sneha@jit.edu", "JIT23EC04", "ECE", "3rd Year", "B", "Jaipur"],
        ]
    )
    upload_res = await client.post(
        "/api/v1/campus/upload-roster",
        headers=col_headers,
        files={
            "file": (
                "btech_roster.xlsx",
                xlsx_bytes,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert upload_res.status_code == 200
    up_json = upload_res.json()
    assert up_json["total_rows"] == 2
    assert up_json["created_accounts"] == 2
    assert up_json["emails_dispatched"] == 2
    assert len(up_json["credential_previews"]) == 2

    rohan_cred = next(c for c in up_json["credential_previews"] if c["email"] == "rohan@jit.edu")

    # 3. Auto-created College Student signs in with generated temp password & sends session duration ping
    stu_login = await client.post(
        "/api/v1/auth/password/login",
        json={"email": "rohan@jit.edu", "password": rohan_cred["temp_password"]},
    )
    assert stu_login.status_code == 200
    rohan_headers = {"Authorization": f"Bearer {stu_login.json()['access_token']}"}

    ping_res = await client.post(
        "/api/v1/auth/session-ping",
        headers=rohan_headers,
        json={"seconds": 180},
    )
    assert ping_res.status_code == 200
    assert ping_res.json()["total_session_seconds"] >= 180

    # 4. College Analytics tracks uploaded vs logged-in vs never-logged-in + duration + sorting
    analytics_res = await client.get(
        "/api/v1/campus/analytics?sort_by=session_seconds&sort_dir=desc",
        headers=col_headers,
    )
    assert analytics_res.status_code == 200
    ana = analytics_res.json()
    assert ana["summary"]["total_uploaded_students"] == 2
    assert ana["summary"]["logged_in_count"] == 1
    assert ana["summary"]["never_logged_in_count"] == 1
    assert ana["students"][0]["email"] == "rohan@jit.edu"
    assert ana["students"][0]["session_seconds"] >= 180
    assert ana["students"][0]["logged_in"] is True
    assert ana["students"][1]["logged_in"] is False
    cohort_id_4th = next(s["cohort_id"] for s in ana["students"] if s["email"] == "rohan@jit.edu")

    # 5. Register a School Admin (Class 10/12) & verify strict Minor Privacy Lock
    sch_reg = await client.post(
        "/api/v1/auth/institution/register",
        json={
            "institution_type": "SCHOOL",
            "institution_name": "Jaipur Central Public School",
            "city": "Jaipur",
            "full_name": "Principal Nair",
            "email": "principal@jcps.edu",
            "password": "SchoolPassword123!",
            "campus_hiring_mode": "OPEN_DIRECT_AFTER_GRADUATION",
        },
    )
    assert sch_reg.status_code == 200
    assert sch_reg.json()["user"]["portal_route"] == "/school/dashboard"
    sch_headers = {"Authorization": f"Bearer {sch_reg.json()['access_token']}"}

    sch_csv = "Name,Email,Roll No,Stream,Class,Section,City\nAryan Kids,aryan.k10@jcps.edu,10A-01,Science,Class 10,A,Jaipur\n"
    sch_up = await client.post(
        "/api/v1/campus/upload-roster",
        headers=sch_headers,
        files={"file": ("class10.csv", sch_csv.encode("utf-8"), "text/csv")},
    )
    assert sch_up.status_code == 200
    aryan_cred = sch_up.json()["credential_previews"][0]

    aryan_login = await client.post(
        "/api/v1/auth/password/login",
        json={"email": "aryan.k10@jcps.edu", "password": aryan_cred["temp_password"]},
    )
    assert aryan_login.status_code == 200
    aryan_headers = {"Authorization": f"Bearer {aryan_login.json()['access_token']}"}

    # School student CANNOT toggle open_to_hire=True
    pref_patch = await client.patch(
        "/api/v1/profile/career-preferences",
        headers=aryan_headers,
        json={"city": "Jaipur", "experience_years": 0, "work_mode_preference": "ANY", "open_to_hire": True},
    )
    assert pref_patch.status_code == 200
    assert pref_patch.json()["open_to_hire"] is False
    assert pref_patch.json()["learner_segment"] == "SCHOOL_STUDENT"

    # 6. Independent Personal Learner (B2C) verifies OTP & opts in to Jaipur WFO hiring
    p_req = await client.post("/api/v1/auth/otp/request", json={"email": "priya.data@example.com"})
    p_ver = await client.post(
        "/api/v1/auth/otp/verify",
        json={
            "email": "priya.data@example.com",
            "otp_code": p_req.json()["dev_preview_otp"],
            "full_name": "Priya Mathur",
            "preferred_language": "en",
        },
    )
    assert p_ver.status_code == 200
    priya_headers = {"Authorization": f"Bearer {p_ver.json()['access_token']}"}

    priya_pref = await client.patch(
        "/api/v1/profile/career-preferences",
        headers=priya_headers,
        json={"city": "Jaipur", "experience_years": 2.5, "work_mode_preference": "WFO", "open_to_hire": True},
    )
    assert priya_pref.status_code == 200
    assert priya_pref.json()["open_to_hire"] is True

    # 7. Company Admin registers, parses JD doc, verifies/edits criteria, & views filtered recommendations
    comp_reg = await client.post(
        "/api/v1/auth/company/register",
        json={
            "company_name": "PinkCity Analytics",
            "city": "Jaipur",
            "industry": "Data Engineering",
            "full_name": "Vikram HR",
            "email": "hr@pinkcitydata.com",
            "password": "CompanyPassword123!",
        },
    )
    assert comp_reg.status_code == 200
    assert comp_reg.json()["user"]["portal_route"] == "/company/dashboard"
    comp_headers = {"Authorization": f"Bearer {comp_reg.json()['access_token']}"}

    parse_res = await client.post(
        "/api/v1/company/requirements/parse",
        headers=comp_headers,
        data={"raw_text": "Looking for Data Engineer in Jaipur with 2-3 years exp in SQL and ETL pipelines."},
    )
    assert parse_res.status_code == 200
    req_id = parse_res.json()["id"]

    # Company verifies & sets min_ai_score=0 so fresh verified/self profiles can be ranked cleanly
    ver_res = await client.put(
        f"/api/v1/company/requirements/{req_id}/verify",
        headers=comp_headers,
        json={
            "role_title": "Data Engineer",
            "location": "Jaipur",
            "work_mode": "WFO",
            "min_experience_years": 2.0,
            "max_experience_years": 4.0,
            "min_ai_score": 0.0,
            "required_skills": ["SQL", "ETL Pipelines", "Python"],
            "summary": "Verified JD for Jaipur WFO team",
        },
    )
    assert ver_res.status_code == 200
    assert ver_res.json()["is_verified_by_company"] is True

    recs_res = await client.get(
        f"/api/v1/company/requirements/{req_id}/recommendations?work_mode=WFO&location=Jaipur&min_ai_score=0",
        headers=comp_headers,
    )
    assert recs_res.status_code == 200
    recs = recs_res.json()

    direct_names = [c["full_name"] for c in recs["direct_candidates"]]
    direct_emails = [c["email"] for c in recs["direct_candidates"]]
    pool_inst_ids = [p["institution_id"] for p in recs["campus_pools"]]

    # Personal learner Priya appears in direct candidates
    assert "Priya Mathur" in direct_names
    # Enrolled college student Rohan is NOT leaked in direct_candidates; his college appears as an anonymized TPO pool
    assert "rohan@jit.edu" not in direct_emails
    assert college_inst_id in pool_inst_ids
    # School minor Aryan NEVER appears in direct_candidates OR campus_pools
    assert "aryan.k10@jcps.edu" not in direct_emails
    assert sch_reg.json()["user"]["institution_id"] not in pool_inst_ids

    # 8. Company sends TPO Campus Drive Invite -> College TPO approves it
    inv_res = await client.post(
        "/api/v1/company/invites",
        headers=comp_headers,
        json={
            "institution_id": college_inst_id,
            "requirement_id": req_id,
            "message_to_tpo": "Hiring 2026 CSE/ECE Data Engineering interns.",
        },
    )
    assert inv_res.status_code == 200
    invite_id = inv_res.json()["id"]

    col_ana_after_inv = await client.get("/api/v1/campus/analytics", headers=col_headers)
    assert len(col_ana_after_inv.json()["drive_invites"]) == 1
    assert col_ana_after_inv.json()["drive_invites"][0]["status"] == "PENDING"

    resp_res = await client.post(
        f"/api/v1/campus/invites/{invite_id}/respond",
        headers=col_headers,
        json={"decision": "APPROVED"},
    )
    assert resp_res.status_code == 200
    assert resp_res.json()["status"] == "APPROVED"

    # 9. College archives 4th year cohort -> graduated alumni enter open direct hiring pool (WFH/ANY check)
    arch_res = await client.post(
        f"/api/v1/campus/cohorts/{cohort_id_4th}/archive-alumni",
        headers=col_headers,
    )
    assert arch_res.status_code == 200
    assert arch_res.json()["graduated_students"] == 1

    recs_after_grad = await client.get(
        f"/api/v1/company/requirements/{req_id}/recommendations?work_mode=ANY&location=Jaipur&min_ai_score=0",
        headers=comp_headers,
    )
    assert recs_after_grad.status_code == 200
    grad_emails = [c["email"] for c in recs_after_grad.json()["direct_candidates"]]
    assert "rohan@jit.edu" in grad_emails
