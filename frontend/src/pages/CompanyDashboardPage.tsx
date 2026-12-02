import React, { useCallback, useEffect, useState } from "react";
import {
  Briefcase,
  Building2,
  CheckCircle2,
  Download,
  FileSpreadsheet,
  FileText,
  Lock,
  MapPin,
  Plus,
  Send,
  ShieldCheck,
  Sparkles,
  Upload,
  X,
} from "lucide-react";
import { apiFetch } from "../api/client";
import { CreativeLoader } from "../components/CreativeLoader";

interface RequirementCriteria {
  role_title: string;
  location: string;
  work_mode: "ANY" | "WFH" | "WFO" | "HYBRID";
  min_experience_years: number;
  max_experience_years: number;
  min_ai_score: number;
  required_skills: string[];
  summary: string;
}

interface CompanyOverview {
  company: { id: string; name: string; code: string; city: string; industry: string };
  requirements: {
    id: string;
    source_file_name: string;
    extracted_json: RequirementCriteria;
    verified_criteria_json: RequirementCriteria;
    is_verified_by_company: boolean;
    created_at: string;
  }[];
  sent_invites: {
    id: string;
    institution_id: string;
    institution_name: string;
    institution_city: string;
    role_title: string;
    min_ai_score: number;
    eligible_count: number;
    status: string;
  }[];
}

interface DirectCandidate {
  rank: number;
  user_id: string;
  full_name: string;
  email: string;
  learner_segment: string;
  target_goal: string;
  city: string;
  work_mode_preference: string;
  experience_years: number;
  the_ai_score: number;
  claimed_score: number;
  match_score: number;
  skill_scores: Record<string, number>;
  copy_risk: string;
  strong_topics: string[];
}

interface CampusPool {
  institution_id: string;
  institution_name: string;
  city: string;
  eligible_count: number;
  avg_ai_score: number;
  avg_claimed_score: number;
  avg_match_score: number;
  skill_averages: Record<string, number>;
  invite_status: string | null;
}

interface RecommendationPayload {
  requirement_id: string;
  is_verified_by_company: boolean;
  criteria: RequirementCriteria;
  direct_candidates: DirectCandidate[];
  campus_pools: CampusPool[];
  privacy_notice: string;
}

export function CompanyDashboardPage() {
  const [overview, setOverview] = useState<CompanyOverview | null>(null);
  const [rawJd, setRawJd] = useState("");
  const [jdFile, setJdFile] = useState<File | null>(null);
  const [parsing, setParsing] = useState(false);

  const [activeReqId, setActiveReqId] = useState<string | null>(null);
  const [criteria, setCriteria] = useState<RequirementCriteria>({
    role_title: "",
    location: "Any",
    work_mode: "ANY",
    min_experience_years: 0,
    max_experience_years: 5,
    min_ai_score: 0,
    required_skills: [],
    summary: "",
  });
  const [newSkillInput, setNewSkillInput] = useState("");
  const [verifying, setVerifying] = useState(false);
  const [recs, setRecs] = useState<RecommendationPayload | null>(null);

  // Live sheet filters
  const [filterWorkMode, setFilterWorkMode] = useState<string>("ANY");
  const [filterLocation, setFilterLocation] = useState<string>("");
  const [filterMinScore, setFilterMinScore] = useState<number>(0);

  const [error, setError] = useState<string | null>(null);
  const [inviteBusyInstId, setInviteBusyInstId] = useState<string | null>(null);

  const loadRecommendations = useCallback(
    async (reqId: string, wm = filterWorkMode, loc = filterLocation, minScore = filterMinScore) => {
      const qs = new URLSearchParams();
      if (wm) qs.set("work_mode", wm);
      if (loc.trim()) qs.set("location", loc.trim());
      qs.set("min_ai_score", String(minScore));
      const res = await apiFetch<RecommendationPayload>(
        `/company/requirements/${encodeURIComponent(reqId)}/recommendations?${qs.toString()}`
      );
      setRecs(res);
    },
    [filterWorkMode, filterLocation, filterMinScore]
  );

  const loadOverview = useCallback(async () => {
    const ov = await apiFetch<CompanyOverview>("/company/overview");
    setOverview(ov);
    if (!activeReqId && ov.requirements.length > 0) {
      const latest = ov.requirements[0];
      setActiveReqId(latest.id);
      const c = latest.verified_criteria_json || latest.extracted_json;
      setCriteria(c);
      setFilterWorkMode(c.work_mode || "ANY");
      setFilterLocation(c.location && c.location !== "Any" ? c.location : "");
      setFilterMinScore(c.min_ai_score || 0);
      await loadRecommendations(latest.id, c.work_mode || "ANY", c.location === "Any" ? "" : c.location, c.min_ai_score || 0);
    }
  }, [activeReqId, loadRecommendations]);

  useEffect(() => {
    void loadOverview();
  }, [loadOverview]);

  const handleParseJd = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setParsing(true);
    try {
      const form = new FormData();
      if (rawJd.trim()) form.append("raw_text", rawJd.trim());
      if (jdFile) form.append("file", jdFile);
      const parsed = await apiFetch<{
        id: string;
        extracted_json: RequirementCriteria;
        verified_criteria_json: RequirementCriteria;
      }>("/company/requirements/parse", {
        method: "POST",
        body: form,
      });
      setActiveReqId(parsed.id);
      const c = parsed.verified_criteria_json || parsed.extracted_json;
      setCriteria(c);
      setFilterWorkMode(c.work_mode || "ANY");
      setFilterLocation(c.location && c.location !== "Any" ? c.location : "");
      setFilterMinScore(c.min_ai_score || 0);
      setJdFile(null);
      await loadOverview();
      await loadRecommendations(parsed.id, c.work_mode || "ANY", c.location === "Any" ? "" : c.location, c.min_ai_score || 0);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setParsing(false);
    }
  };

  const handleVerifyAndMatch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeReqId) return;
    setError(null);
    setVerifying(true);
    try {
      await apiFetch(`/company/requirements/${encodeURIComponent(activeReqId)}/verify`, {
        method: "PUT",
        body: JSON.stringify(criteria),
      });
      setFilterWorkMode(criteria.work_mode);
      setFilterLocation(criteria.location === "Any" ? "" : criteria.location);
      setFilterMinScore(criteria.min_ai_score);
      await loadRecommendations(
        activeReqId,
        criteria.work_mode,
        criteria.location === "Any" ? "" : criteria.location,
        criteria.min_ai_score
      );
      await loadOverview();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setVerifying(false);
    }
  };

  const handleSendInvite = async (instId: string) => {
    if (!activeReqId) return;
    setInviteBusyInstId(instId);
    try {
      await apiFetch("/company/invites", {
        method: "POST",
        body: JSON.stringify({
          institution_id: instId,
          requirement_id: activeReqId,
          message_to_tpo: `Hiring drive invitation for ${criteria.role_title} (${criteria.location}, ${criteria.work_mode}).`,
        }),
      });
      await loadRecommendations(activeReqId);
      await loadOverview();
    } finally {
      setInviteBusyInstId(null);
    }
  };

  const exportSheetCsv = () => {
    if (!recs) return;
    const skillCols = criteria.required_skills;
    const header = [
      "Rank",
      "Name",
      "Email",
      "Segment",
      "City",
      "Work Mode",
      "Exp (Yrs)",
      "Match %",
      "theAIScore",
      "Claimed Score",
      "Copy Risk",
      ...skillCols,
    ];
    const rows = recs.direct_candidates.map((c) =>
      [
        c.rank,
        c.full_name,
        c.email,
        c.learner_segment,
        c.city,
        c.work_mode_preference,
        c.experience_years,
        c.match_score,
        c.the_ai_score,
        c.claimed_score,
        c.copy_risk,
        ...skillCols.map((sk) => c.skill_scores[sk] ?? 0),
      ]
        .map((val) => `"${String(val).replace(/"/g, '""')}"`)
        .join(",")
    );
    const csv = [header.join(","), ...rows].join("\n");
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${criteria.role_title.replace(/\s+/g, "_").toLowerCase() || "candidates"}_verified_sheet.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  if (!overview) {
    return <CreativeLoader variant="panel" label="Loading company hiring workspace..." />;
  }

  return (
    <div className="space-y-6 animate-fade-up">
      {/* Header */}
      <div className="surface-card rounded-2xl p-6 border border-[#CBB79B] flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="space-y-1">
          <div className="flex items-center gap-2 text-xs font-mono">
            <span className="px-2.5 py-0.5 rounded bg-[#3B3124] text-[#F9F5EA]">COMPANY WORKSPACE</span>
            <span className="px-2.5 py-0.5 rounded bg-[#E8DBC6] border border-[#CBB79B] text-[#3B3124]">
              {overview.company.city || "India"}
            </span>
          </div>
          <h1 className="font-display text-2xl sm:text-3xl font-semibold text-[#1E1F21]">
            {overview.company.name} — Talent Matching
          </h1>
          <p className="text-xs sm:text-sm text-[#5C4F3E]">
            Upload or paste your requirement document, verify extracted criteria, and screen verified candidates ranked by <strong className="font-medium text-[#1E1F21]">theAIScore</strong>.
          </p>
        </div>

        {overview.requirements.length > 0 && (
          <div className="min-w-[220px]">
            <label className="block text-[11px] font-medium text-[#5C4F3E] mb-1">Saved JD Searches</label>
            <select
              value={activeReqId || ""}
              onChange={(e) => {
                const found = overview.requirements.find((r) => r.id === e.target.value);
                if (found) {
                  setActiveReqId(found.id);
                  const c = found.verified_criteria_json || found.extracted_json;
                  setCriteria(c);
                  setFilterWorkMode(c.work_mode || "ANY");
                  setFilterLocation(c.location && c.location !== "Any" ? c.location : "");
                  setFilterMinScore(c.min_ai_score || 0);
                  void loadRecommendations(found.id, c.work_mode || "ANY", c.location === "Any" ? "" : c.location, c.min_ai_score || 0);
                }
              }}
              className="w-full h-9 rounded-lg border border-[#CBB79B] bg-[#F9F5EA] px-3 text-xs text-[#1E1F21]"
            >
              {overview.requirements.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.verified_criteria_json?.role_title || r.extracted_json?.role_title || r.source_file_name}
                </option>
              ))}
            </select>
          </div>
        )}
      </div>

      {error && (
        <div className="p-3.5 rounded-xl bg-[#FEF2F2] border border-[#991B1B]/30 text-xs sm:text-sm text-[#991B1B]">
          {error}
        </div>
      )}

      {/* Step 1 + Step 2: Parse JD & Verify Extracted Criteria */}
      <div className="grid lg:grid-cols-12 gap-6">
        <form onSubmit={handleParseJd} className="lg:col-span-5 surface-card rounded-2xl p-6 border border-[#CBB79B] space-y-4">
          <div className="flex items-center gap-2">
            <FileText className="w-4 h-4 text-[#3B3124]" />
            <h2 className="font-display text-lg font-semibold text-[#1E1F21]">1. Upload or Paste Requirement Document</h2>
          </div>

          <textarea
            rows={5}
            value={rawJd}
            onChange={(e) => setRawJd(e.target.value)}
            placeholder="Paste JD text here (e.g. Looking for a Data Engineer in Jaipur with 2-3 years experience, strong SQL, PySpark, ETL Pipelines, WFH/Hybrid)..."
            className="w-full rounded-xl border border-[#CBB79B] bg-[#F9F5EA] p-3.5 text-sm text-[#1E1F21] placeholder:text-[#857561] focus:border-[#3B3124] focus:outline-none"
          />

          <label className="flex items-center justify-between gap-2 p-3 rounded-lg border border-dashed border-[#CBB79B] bg-[#F9F5EA] hover:bg-[#E8DBC6]/50 cursor-pointer text-xs text-[#5C4F3E] transition-colors">
            <span className="flex items-center gap-2 truncate">
              <Upload className="w-4 h-4 text-[#3B3124] shrink-0" />
              {jdFile ? jdFile.name : "Or attach JD document (.pdf, .docx, .txt)"}
            </span>
            <input
              type="file"
              accept=".pdf,.docx,.txt"
              onChange={(e) => setJdFile(e.target.files?.[0] || null)}
              className="hidden"
            />
          </label>

          <button
            type="submit"
            disabled={parsing || (!rawJd.trim() && !jdFile)}
            className="w-full h-10 rounded-lg bg-[#3B3124] hover:bg-[#1E1F21] disabled:opacity-45 text-xs sm:text-sm font-medium text-[#F9F5EA] transition-colors"
          >
            {parsing ? "AI Extracting Criteria..." : "Extract Requirements with AI"}
          </button>
        </form>

        {/* Step 2: Verify & Edit Extracted Details Before Matching */}
        <form onSubmit={handleVerifyAndMatch} className="lg:col-span-7 surface-card rounded-2xl p-6 border border-[#CBB79B] space-y-4">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 text-[#2F5E41]" />
              <h2 className="font-display text-lg font-semibold text-[#1E1F21]">2. Verify &amp; Edit Extracted Details</h2>
            </div>
            {recs && (
              <span
                className={`px-2.5 py-0.5 rounded font-mono text-[11px] border ${
                  recs.is_verified_by_company
                    ? "bg-[#F3F6F1] text-[#2F5E41] border-[#2F5E41]/30"
                    : "bg-[#E8DBC6] text-[#8C5A1E] border-[#CBB79B]"
                }`}
              >
                {recs.is_verified_by_company ? "VERIFIED BY YOU" : "REVIEW AI EXTRACTION"}
              </span>
            )}
          </div>

          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <div className="sm:col-span-2">
              <label className="block text-[11px] font-medium text-[#5C4F3E] mb-1">Target Role</label>
              <input
                value={criteria.role_title}
                onChange={(e) => setCriteria((c) => ({ ...c, role_title: e.target.value }))}
                placeholder="e.g. Data Engineer"
                className="w-full h-9 rounded-lg border border-[#CBB79B] bg-[#F9F5EA] px-3 text-xs text-[#1E1F21]"
              />
            </div>
            <div>
              <label className="block text-[11px] font-medium text-[#5C4F3E] mb-1">City / Location</label>
              <input
                value={criteria.location}
                onChange={(e) => setCriteria((c) => ({ ...c, location: e.target.value }))}
                placeholder="e.g. Jaipur"
                className="w-full h-9 rounded-lg border border-[#CBB79B] bg-[#F9F5EA] px-3 text-xs text-[#1E1F21]"
              />
            </div>
            <div>
              <label className="block text-[11px] font-medium text-[#5C4F3E] mb-1">Work Mode</label>
              <select
                value={criteria.work_mode}
                onChange={(e) => setCriteria((c) => ({ ...c, work_mode: e.target.value as any }))}
                className="w-full h-9 rounded-lg border border-[#CBB79B] bg-[#F9F5EA] px-3 text-xs text-[#1E1F21]"
              >
                <option value="ANY">Any (WFH / WFO / Hybrid)</option>
                <option value="WFH">Work From Home (WFH)</option>
                <option value="WFO">Work From Office (WFO)</option>
                <option value="HYBRID">Hybrid</option>
              </select>
            </div>

            <div>
              <label className="block text-[11px] font-medium text-[#5C4F3E] mb-1">Min Exp (Yrs)</label>
              <input
                type="number"
                step="0.5"
                min="0"
                value={criteria.min_experience_years}
                onChange={(e) => setCriteria((c) => ({ ...c, min_experience_years: Number(e.target.value) || 0 }))}
                className="w-full h-9 rounded-lg border border-[#CBB79B] bg-[#F9F5EA] px-3 text-xs font-mono text-[#1E1F21]"
              />
            </div>
            <div>
              <label className="block text-[11px] font-medium text-[#5C4F3E] mb-1">Max Exp (Yrs)</label>
              <input
                type="number"
                step="0.5"
                min="0"
                value={criteria.max_experience_years}
                onChange={(e) => setCriteria((c) => ({ ...c, max_experience_years: Number(e.target.value) || 0 }))}
                className="w-full h-9 rounded-lg border border-[#CBB79B] bg-[#F9F5EA] px-3 text-xs font-mono text-[#1E1F21]"
              />
            </div>
            <div className="sm:col-span-2">
              <label className="block text-[11px] font-medium text-[#5C4F3E] mb-1">Minimum theAIScore (%)</label>
              <input
                type="number"
                min="0"
                max="100"
                value={criteria.min_ai_score}
                onChange={(e) => setCriteria((c) => ({ ...c, min_ai_score: Number(e.target.value) || 0 }))}
                className="w-full h-9 rounded-lg border border-[#CBB79B] bg-[#F9F5EA] px-3 text-xs font-mono text-[#1E1F21]"
              />
            </div>
          </div>

          <div className="space-y-2">
            <label className="block text-[11px] font-medium text-[#5C4F3E]">Required Skills &amp; Subtopics (Verified against candidates)</label>
            <div className="flex flex-wrap gap-1.5">
              {criteria.required_skills.map((sk) => (
                <span
                  key={sk}
                  className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md bg-[#E8DBC6] border border-[#CBB79B] text-xs text-[#3B3124]"
                >
                  {sk}
                  <button
                    type="button"
                    onClick={() =>
                      setCriteria((c) => ({ ...c, required_skills: c.required_skills.filter((x) => x !== sk) }))
                    }
                    className="hover:text-[#991B1B]"
                  >
                    <X className="w-3 h-3" />
                  </button>
                </span>
              ))}
            </div>
            <div className="flex gap-2">
              <input
                value={newSkillInput}
                onChange={(e) => setNewSkillInput(e.target.value)}
                placeholder="Add skill/subtopic (e.g., PySpark, SQL Joins)..."
                className="flex-1 h-8 rounded-lg border border-[#CBB79B] bg-[#F9F5EA] px-3 text-xs text-[#1E1F21]"
              />
              <button
                type="button"
                onClick={() => {
                  if (!newSkillInput.trim()) return;
                  setCriteria((c) => ({
                    ...c,
                    required_skills: [...new Set([...c.required_skills, newSkillInput.trim()])],
                  }));
                  setNewSkillInput("");
                }}
                className="h-8 px-3 rounded-lg border border-[#CBB79B] bg-[#FDFBF6] hover:bg-[#E8DBC6] text-xs font-medium text-[#3B3124] flex items-center gap-1"
              >
                <Plus className="w-3.5 h-3.5" /> Add
              </button>
            </div>
          </div>

          <button
            type="submit"
            disabled={verifying || !activeReqId}
            className="w-full h-10 rounded-lg bg-[#3B3124] hover:bg-[#1E1F21] disabled:opacity-45 text-xs sm:text-sm font-medium text-[#F9F5EA] transition-colors"
          >
            {verifying ? "Updating Recommendation Sheet..." : "Confirm Criteria & Recommend Candidates"}
          </button>
        </form>
      </div>

      {/* Step 3: Live Recommendation Sheet + Partner Campus Pools */}
      {recs && (
        <div className="space-y-6">
          {/* Quick Opportunity Filters (WFH / WFO / Location / Score) */}
          <div className="surface-card rounded-2xl p-5 border border-[#CBB79B] space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <FileSpreadsheet className="w-4 h-4 text-[#3B3124]" />
                <h2 className="font-display text-lg font-semibold text-[#1E1F21]">
                  3. Recommended Candidate Sheet ({recs.direct_candidates.length} Direct • {recs.campus_pools.length} Partner Campuses)
                </h2>
              </div>
              <button
                type="button"
                onClick={exportSheetCsv}
                className="h-9 px-3.5 rounded-lg bg-[#3B3124] hover:bg-[#1E1F21] text-xs font-medium text-[#F9F5EA] flex items-center gap-1.5"
              >
                <Download className="w-3.5 h-3.5" />
                Export Excel / CSV Sheet
              </button>
            </div>

            <div className="flex flex-wrap items-center gap-3 p-3 rounded-xl bg-[#F9F5EA] border border-[#CBB79B]/70 text-xs">
              <span className="font-medium text-[#5C4F3E]">Live Filters:</span>
              <div className="flex gap-1">
                {["ANY", "WFH", "WFO", "HYBRID"].map((wm) => (
                  <button
                    key={wm}
                    type="button"
                    onClick={() => {
                      setFilterWorkMode(wm);
                      if (activeReqId) void loadRecommendations(activeReqId, wm, filterLocation, filterMinScore);
                    }}
                    className={`px-2.5 py-1 rounded border transition-colors ${
                      filterWorkMode === wm
                        ? "bg-[#3B3124] border-[#3B3124] text-[#F9F5EA]"
                        : "bg-[#FDFBF6] border-[#CBB79B] text-[#5C4F3E] hover:bg-[#E8DBC6]"
                    }`}
                  >
                    {wm === "ANY" ? "All Modes" : wm}
                  </button>
                ))}
              </div>
              <div className="flex items-center gap-1.5">
                <MapPin className="w-3.5 h-3.5 text-[#857561]" />
                <input
                  value={filterLocation}
                  onChange={(e) => setFilterLocation(e.target.value)}
                  placeholder="Filter city (e.g. Jaipur)"
                  className="h-7 rounded border border-[#CBB79B] bg-[#FDFBF6] px-2.5 text-xs text-[#1E1F21] w-40"
                />
              </div>
              <div className="flex items-center gap-1.5">
                <span className="text-[#5C4F3E]">Min theAIScore:</span>
                <input
                  type="number"
                  min={0}
                  max={100}
                  value={filterMinScore}
                  onChange={(e) => setFilterMinScore(Number(e.target.value) || 0)}
                  className="h-7 w-16 rounded border border-[#CBB79B] bg-[#FDFBF6] px-2 text-xs font-mono text-[#1E1F21]"
                />
              </div>
              <button
                type="button"
                onClick={() => activeReqId && void loadRecommendations(activeReqId)}
                className="h-7 px-3 rounded border border-[#CBB79B] bg-[#E8DBC6] text-[#1E1F21] font-medium"
              >
                Apply Filters
              </button>
            </div>

            {/* Direct Candidates Excel Table */}
            <div className="overflow-x-auto rounded-xl border border-[#CBB79B]">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="bg-[#E8DBC6]/75 border-b border-[#CBB79B] text-[#3B3124] font-mono">
                    <th className="py-2.5 px-3">Rank</th>
                    <th className="py-2.5 px-3">Candidate (Personal / Alumni)</th>
                    <th className="py-2.5 px-3">City / Mode / Exp</th>
                    <th className="py-2.5 px-3">Fit %</th>
                    <th className="py-2.5 px-3">theAIScore</th>
                    <th className="py-2.5 px-3">Claimed</th>
                    <th className="py-2.5 px-3">Verified Subtopic Scores</th>
                    <th className="py-2.5 px-3">Copy Risk &amp; Strong Topics</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#CBB79B]/45 bg-[#FDFBF6]">
                  {recs.direct_candidates.length === 0 ? (
                    <tr>
                      <td colSpan={8} className="py-8 text-center text-[#857561]">
                        No opt-in Personal or Alumni candidates matched these exact filters yet. Try lowering minimum score or switching work mode to All Modes.
                      </td>
                    </tr>
                  ) : (
                    recs.direct_candidates.map((c) => (
                      <tr key={c.user_id} className="hover:bg-[#F9F5EA]/85 transition-colors">
                        <td className="py-3 px-3 font-mono font-semibold text-[#3B3124]">#{c.rank}</td>
                        <td className="py-3 px-3">
                          <div className="font-medium text-[#1E1F21]">{c.full_name}</div>
                          <div className="text-[11px] font-mono text-[#857561]">
                            {c.email} • {c.learner_segment}
                          </div>
                        </td>
                        <td className="py-3 px-3 font-mono text-[#5C4F3E]">
                          <div>
                            {c.city} ({c.work_mode_preference})
                          </div>
                          <div className="text-[11px] text-[#857561]">{c.experience_years} yrs exp</div>
                        </td>
                        <td className="py-3 px-3 font-mono font-semibold text-[#3B3124] tabular-nums">{c.match_score}%</td>
                        <td className="py-3 px-3 font-mono font-semibold text-sm text-[#2F5E41] tabular-nums">
                          {c.the_ai_score}%
                        </td>
                        <td className="py-3 px-3 font-mono text-[#8C5A1E] tabular-nums">{c.claimed_score}%</td>
                        <td className="py-3 px-3 font-mono">
                          <div className="flex flex-wrap gap-1">
                            {Object.entries(c.skill_scores).map(([sk, val]) => (
                              <span
                                key={sk}
                                className="px-1.5 py-0.5 rounded bg-[#F9F5EA] border border-[#CBB79B]/70 text-[10px]"
                              >
                                {sk}: <strong>{val}%</strong>
                              </span>
                            ))}
                          </div>
                        </td>
                        <td className="py-3 px-3">
                          <span className="inline-block px-1.5 py-0.5 rounded bg-[#F3F6F1] text-[#2F5E41] font-mono text-[10px] mr-1">
                            {c.copy_risk} RISK
                          </span>
                          <span className="text-[11px] text-[#5C4F3E]">{c.strong_topics.join(", ") || c.target_goal}</span>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>

            {/* Section B: Partner Colleges (Invite via TPO — Zero Poaching) */}
            <div className="pt-3 space-y-3">
              <div className="flex items-center gap-2">
                <Building2 className="w-4 h-4 text-[#3B3124]" />
                <h3 className="font-display text-base font-semibold text-[#1E1F21]">
                  Partner Campus Verified Batches (Invite via College TPO)
                </h3>
              </div>
              {recs.campus_pools.length === 0 ? (
                <p className="text-xs text-[#857561]">
                  No TPO-routed college batches match this requirement filter right now.
                </p>
              ) : (
                <div className="grid md:grid-cols-2 gap-4">
                  {recs.campus_pools.map((pool) => (
                    <div
                      key={pool.institution_id}
                      className="p-4 rounded-xl bg-[#F9F5EA] border border-[#CBB79B] flex flex-col justify-between gap-3"
                    >
                      <div className="space-y-1.5 text-xs">
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-display text-base font-semibold text-[#1E1F21]">
                            {pool.institution_name}
                          </span>
                          <span className="px-2 py-0.5 rounded bg-[#E8DBC6] border border-[#CBB79B] font-mono text-[#3B3124]">
                            {pool.eligible_count} Eligible Students
                          </span>
                        </div>
                        <div className="text-[#5C4F3E] font-mono">
                          City: {pool.city} • Avg theAIScore: <strong>{pool.avg_ai_score}%</strong> (Claimed: {pool.avg_claimed_score}%)
                        </div>
                        <div className="flex flex-wrap gap-1 pt-1">
                          {Object.entries(pool.skill_averages).map(([sk, avg]) => (
                            <span
                              key={sk}
                              className="px-2 py-0.5 rounded bg-[#FDFBF6] border border-[#CBB79B]/70 font-mono text-[10px]"
                            >
                              {sk}: {avg}%
                            </span>
                          ))}
                        </div>
                      </div>

                      {pool.invite_status ? (
                        <div className="px-3 py-2 rounded-lg bg-[#E8DBC6] border border-[#CBB79B] text-xs font-mono text-[#3B3124]">
                          Campus Drive Invite Status: {pool.invite_status}
                        </div>
                      ) : (
                        <button
                          type="button"
                          disabled={inviteBusyInstId === pool.institution_id}
                          onClick={() => void handleSendInvite(pool.institution_id)}
                          className="h-9 px-4 rounded-lg bg-[#3B3124] hover:bg-[#1E1F21] text-xs font-medium text-[#F9F5EA] flex items-center justify-center gap-1.5 transition-colors"
                        >
                          <Send className="w-3.5 h-3.5" />
                          <span>Send Campus Drive Invite to TPO</span>
                        </button>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="p-3.5 rounded-xl bg-[#E8DBC6]/50 border border-[#CBB79B] text-xs text-[#3B3124] flex items-center justify-between gap-3">
              <span className="flex items-center gap-2">
                <ShieldCheck className="w-4 h-4 text-[#2F5E41] shrink-0" />
                {recs.privacy_notice}
              </span>
              <Lock className="w-3.5 h-3.5 text-[#5C4F3E] shrink-0" />
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
