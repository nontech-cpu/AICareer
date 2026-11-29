import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowUpRight, Award, BrainCircuit, CheckCircle2, ClipboardCheck, Compass, Info, LineChart } from "lucide-react";
import { apiFetch } from "../api/client";
import { CreativeLoader } from "../components/CreativeLoader";
import { useAuth } from "../context/AuthContext";

interface RecentAssessmentItem {
  id: string;
  skill_name: string;
  concept_name: string;
  assessment_mode: string;
  difficulty: string;
  status: string;
  verification_stage: string;
  mathematical_score: number | null;
  evidence_awarded: string;
  submitted_answer: string;
  logic_explanation: string;
  feedback: string;
  copy_risk_flag: string;
  cross_exam_turns?: { id: string; question: string; answer: string }[];
  submitted_at: string | null;
}

interface ConceptMasteryItem {
  skill_name: string;
  concept_name: string;
  mastery_score: number;
  status: string;
  updated_at: string;
}

interface DashboardData {
  dual_scores: {
    candidate_score_label: string;
    self_reported_score: number;
    ai_score_label: string;
    ai_verified_score: number;
    consistency_pct: number;
    checkin_count: number;
  };
  extracted_insights?: {
    full_name: string;
    preferred_language: string;
    college_or_class: string;
    degree: string;
    target_goal: string;
    interests: string[];
    discovery_memory: Record<string, unknown>;
  };
  latest_score: {
    resume_score: number | null;
    skill_score: number;
    projects_score: number;
    communication_score: number;
    trigger_reason: string;
    explanation: {
      role_title: string;
      skill_breakdown: {
        skill_id: string;
        skill_name: string;
        domain?: string;
        evidence_status: string;
        self_reported_score: number;
        verified_score: number;
        weight: number;
      }[];
      improvement_actions: string[];
    };
  };
  progress_history: {
    id: string;
    self_reported_score: number;
    ai_verified_score: number;
    trigger_reason: string;
    created_at: string;
  }[];
  recent_assessments?: RecentAssessmentItem[];
  concept_mastery?: ConceptMasteryItem[];
  concept_ratings_count: number;
}

export function DashboardPage() {
  const { t } = useAuth();
  const [data, setData] = useState<DashboardData | null>(null);
  const [openInfo, setOpenInfo] = useState<"SELF" | "AI" | null>(null);

  useEffect(() => {
    apiFetch<DashboardData>("/dashboard").then(setData);
  }, []);

  if (!data) {
    return (
      <CreativeLoader
        variant="panel"
        label="Computing your dual-score intelligence..."
        sublabel="Syncing self-reported baseline and verified AI progress"
      />
    );
  }

  const ds = data.dual_scores;
  const s = data.latest_score;
  const ins = data.extracted_insights;
  const assessments = data.recent_assessments || [];
  const masteryList = data.concept_mastery || [];

  return (
    <div className="space-y-6 animate-fade-up">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 border-b border-[#CBB79B]/55 pb-5">
        <div>
          <h1 className="font-display text-2xl sm:text-3xl font-semibold text-[#1E1F21] tracking-tight">
            Dual-score career dashboard
          </h1>
          <p className="text-sm text-[#5C4F3E] mt-1">
            Goal: <span className="font-medium text-[#1E1F21]">{ins?.target_goal || s.explanation.role_title}</span> • Language:{" "}
            <span className="font-mono uppercase text-[#3B3124] font-medium">{ins?.preferred_language}</span>
          </p>
        </div>
        <div className="flex flex-wrap gap-3">
          <Link
            to="/refine"
            className="h-9 px-3.5 rounded-lg border border-[#CBB79B] bg-[#FDFBF6] hover:bg-[#E8DBC6] text-xs font-medium text-[#3B3124] hover:text-[#1E1F21] inline-flex items-center transition-colors"
          >
            Update 1–5★ ({data.concept_ratings_count})
          </Link>
          <Link
            to="/plan"
            className="h-9 px-4 rounded-lg bg-[#3B3124] hover:bg-[#1E1F21] text-xs font-medium text-[#F9F5EA] inline-flex items-center gap-1.5 transition-colors shadow-sm"
          >
            <span>{t("openPlanCta")}</span>
            <ArrowUpRight className="w-3.5 h-3.5" />
          </Link>
        </div>
      </div>

      {/* Dual Named Score Cards with (i) Info Buttons */}
      <div className="grid md:grid-cols-2 gap-6">
        {/* Card 1: <CandidateName>Score (Self-Reported Baseline) */}
        <div className="surface-card rounded-xl p-6 border border-[#CBB79B] space-y-5">
          <div className="flex items-start justify-between gap-4">
            <div>
              <span className="inline-flex items-center px-2.5 py-0.5 rounded text-[11px] font-mono bg-[#E8DBC6]/70 text-[#8C5A1E] border border-[#CBB79B]">
                {t("selfReportedBadge")}
              </span>
              <div className="flex items-center gap-2 mt-2.5">
                <h2 className="font-display text-xl font-semibold text-[#1E1F21]">{ds.candidate_score_label}</h2>
                <button
                  type="button"
                  aria-label={`Info about ${ds.candidate_score_label}`}
                  onClick={() => setOpenInfo(openInfo === "SELF" ? null : "SELF")}
                  className="w-6 h-6 rounded-full border border-[#CBB79B] bg-[#F9F5EA] hover:bg-[#E8DBC6] text-[#5C4F3E] hover:text-[#1E1F21] flex items-center justify-center transition-colors"
                >
                  <Info className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
            <div className="text-right">
              <div className="font-mono text-4xl font-medium text-[#8C5A1E] tabular-nums">
                {ds.self_reported_score}%
              </div>
              <div className="text-xs text-[#857561] mt-0.5">Self-reported</div>
            </div>
          </div>

          {openInfo === "SELF" && (
            <div className="p-3.5 rounded-lg bg-[#E8DBC6]/50 border border-[#CBB79B] text-xs text-[#3B3124] leading-relaxed">
              {t("selfReportedInfo", { scoreName: ds.candidate_score_label })}
            </div>
          )}

          <div className="grid grid-cols-2 gap-3 text-xs">
            <div className="p-3.5 rounded-lg bg-[#F9F5EA] border border-[#CBB79B]/55">
              <div className="text-[#857561]">Resume quality</div>
              <div className="font-mono font-medium text-[#1E1F21] mt-1 tabular-nums">
                {s.resume_score !== null ? `${s.resume_score}%` : "No resume"}
              </div>
            </div>
            <div className="p-3.5 rounded-lg bg-[#F9F5EA] border border-[#CBB79B]/55">
              <div className="text-[#857561]">Projects and activities</div>
              <div className="font-mono font-medium text-[#1E1F21] mt-1 tabular-nums">{s.projects_score}%</div>
            </div>
          </div>
        </div>

        {/* Card 2: theAIScore (Verified Evidence Score — starts at 0%) */}
        <div className="surface-card rounded-xl p-6 border border-[#3B3124]/30 space-y-5">
          <div className="flex items-start justify-between gap-4">
            <div>
              <span className="inline-flex items-center px-2.5 py-0.5 rounded text-[11px] font-mono bg-[#3B3124] text-[#F9F5EA]">
                {t("aiScoreBadge")}
              </span>
              <div className="flex items-center gap-2 mt-2.5">
                <h2 className="font-display text-xl font-semibold text-[#1E1F21]">{ds.ai_score_label}</h2>
                <button
                  type="button"
                  aria-label="Info about theAIScore"
                  onClick={() => setOpenInfo(openInfo === "AI" ? null : "AI")}
                  className="w-6 h-6 rounded-full border border-[#CBB79B] bg-[#F9F5EA] hover:bg-[#E8DBC6] text-[#5C4F3E] hover:text-[#1E1F21] flex items-center justify-center transition-colors"
                >
                  <Info className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
            <div className="text-right">
              <div className="font-mono text-4xl font-medium text-[#1E1F21] tabular-nums">
                {ds.ai_verified_score}%
              </div>
              <div className="text-xs text-[#857561] mt-0.5">Verified and streak</div>
            </div>
          </div>

          {openInfo === "AI" && (
            <div className="p-3.5 rounded-lg bg-[#E8DBC6]/50 border border-[#CBB79B] text-xs text-[#1E1F21] leading-relaxed">
              {t("aiScoreInfo")}
            </div>
          )}

          <div className="grid grid-cols-3 gap-3 text-xs">
            <div className="p-3.5 rounded-lg bg-[#F9F5EA] border border-[#CBB79B]/55">
              <div className="text-[#857561]">Verified skills</div>
              <div className="font-mono font-medium text-[#2F5E41] mt-1 tabular-nums">{s.skill_score}%</div>
            </div>
            <div className="p-3.5 rounded-lg bg-[#F9F5EA] border border-[#CBB79B]/55">
              <div className="text-[#857561]">Logic / Comm</div>
              <div className="font-mono font-medium text-[#3B3124] mt-1 tabular-nums">{s.communication_score}%</div>
            </div>
            <div className="p-3.5 rounded-lg bg-[#F9F5EA] border border-[#CBB79B]/55">
              <div className="text-[#857561]">Session days</div>
              <div className="font-mono font-medium text-[#8C5A1E] mt-1 tabular-nums">
                {ds.checkin_count}d ({ds.consistency_pct}%)
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Mock Test Results, Submitted Answers & AI Feedback */}
      <div className="surface-card rounded-xl p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-display text-lg font-semibold text-[#1E1F21] flex items-center gap-2">
            <ClipboardCheck className="w-4 h-4 text-[#3B3124]" />
            Mock tests and verification results
          </h2>
          <Link to="/verify" className="text-xs font-medium text-[#3B3124] hover:text-[#1E1F21] hover:underline">
            Take new verification →
          </Link>
        </div>

        {assessments.length === 0 ? (
          <div className="p-5 rounded-lg bg-[#F9F5EA] border border-[#CBB79B]/55 text-xs sm:text-sm text-[#5C4F3E] leading-relaxed">
            No completed mock tests or verifications yet. Learn a topic inside{" "}
            <strong className="font-medium text-[#1E1F21]">Plan &amp; Action</strong> or open Practice &amp; Verify to submit your first answer—your scores, explanations, and AI review will appear here.
          </div>
        ) : (
          <div className="grid md:grid-cols-2 gap-4">
            {assessments.map((a) => (
              <div key={a.id} className="p-4 rounded-xl bg-[#F9F5EA] border border-[#CBB79B]/60 space-y-2.5 text-xs">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="font-display text-base font-medium text-[#1E1F21]">{a.concept_name}</div>
                    <div className="text-[#5C4F3E]">{a.skill_name} • {a.difficulty}</div>
                  </div>
                  <div className="text-right shrink-0">
                    <span className="font-mono font-medium text-sm text-[#3B3124] tabular-nums">
                      {a.mathematical_score !== null ? `${a.mathematical_score}%` : a.status}
                    </span>
                    <div className="text-[11px] font-mono text-[#857561]">{a.evidence_awarded}</div>
                  </div>
                </div>
                {a.submitted_answer && (
                  <div className="p-3 rounded-lg bg-[#FDFBF6] border border-[#CBB79B]/50 text-[#5C4F3E]">
                    <span className="text-[11px] font-medium text-[#857561] block mb-0.5">Your submitted answer</span>
                    <p className="line-clamp-3 whitespace-pre-wrap text-[#1E1F21]">{a.submitted_answer}</p>
                  </div>
                )}
                {a.logic_explanation && (
                  <div className="text-[#5C4F3E]">
                    <span className="text-[11px] font-mono text-[#3B3124]">Logic / Reasoning: </span>
                    <span className="line-clamp-2">{a.logic_explanation}</span>
                  </div>
                )}
                {a.feedback && (
                  <div className="p-3 rounded-lg bg-[#E8DBC6]/55 border border-[#CBB79B] text-[#1E1F21] leading-relaxed">
                    <strong className="font-medium text-[#2F5E41]">AI Feedback:</strong> {a.feedback}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}

        {masteryList.length > 0 && (
          <div className="pt-2 space-y-2">
            <div className="text-xs font-medium text-[#5C4F3E] flex items-center gap-1.5">
              <Award className="w-3.5 h-3.5 text-[#8C5A1E]" /> Verified concept mastery
            </div>
            <div className="flex flex-wrap gap-2">
              {masteryList.map((cm) => (
                <span
                  key={`${cm.skill_name}-${cm.concept_name}`}
                  className={`px-3 py-1 rounded-md text-xs border flex items-center gap-1.5 ${
                    cm.status === "MASTERED"
                      ? "bg-[#2F5E41]/10 border-[#2F5E41]/25 text-[#2F5E41]"
                      : "bg-[#E8DBC6] border-[#CBB79B] text-[#3B3124]"
                  }`}
                >
                  <CheckCircle2 className="w-3.5 h-3.5" />
                  <span>{cm.concept_name}</span>
                  <strong className="font-mono tabular-nums">{cm.mastery_score}%</strong>
                </span>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* AI-Captured Memory & Profile Insights */}
      {ins && (
        <div className="surface-card rounded-xl p-6 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-display text-lg font-semibold text-[#1E1F21] flex items-center gap-2">
              <BrainCircuit className="w-4 h-4 text-[#3B3124]" />
              AI-captured profile memory
            </h2>
            <Link to="/profile/review" className="text-xs font-medium text-[#3B3124] hover:text-[#1E1F21] hover:underline">
              Edit profile →
            </Link>
          </div>
          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
            <div className="p-3.5 rounded-lg bg-[#F9F5EA] border border-[#CBB79B]/55">
              <div className="text-[11px] font-medium text-[#857561]">Class or education</div>
              <div className="text-[#1E1F21] mt-1">{ins.college_or_class || ins.degree || "Not set yet"}</div>
            </div>
            <div className="p-3.5 rounded-lg bg-[#F9F5EA] border border-[#CBB79B]/55">
              <div className="text-[11px] font-medium text-[#857561]">Target goal</div>
              <div className="text-[#3B3124] font-medium mt-1">{ins.target_goal || "Not set yet"}</div>
            </div>
            <div className="p-3.5 rounded-lg bg-[#F9F5EA] border border-[#CBB79B]/55">
              <div className="text-[11px] font-medium text-[#857561]">Focus and interests</div>
              <div className="text-[#1E1F21] mt-1">{ins.interests?.length ? ins.interests.join(", ") : "Captured in chat"}</div>
            </div>
            <div className="p-3.5 rounded-lg bg-[#F9F5EA] border border-[#CBB79B]/55">
              <div className="text-[11px] font-medium text-[#857561]">Language across web</div>
              <div className="text-[#2F5E41] font-mono uppercase mt-1">{ins.preferred_language}</div>
            </div>
          </div>
        </div>
      )}

      {/* Skill Comparison Matrix (Asymmetric 7/5 layout: Breakdown + Priority & History) */}
      <div className="grid lg:grid-cols-12 gap-6">
        <div className="lg:col-span-7 surface-card rounded-xl p-6 space-y-3">
          <h2 className="font-display text-lg font-semibold text-[#1E1F21]">
            Component breakdown: {ds.candidate_score_label} vs {ds.ai_score_label}
          </h2>
          <div className="space-y-2.5">
            {s.explanation.skill_breakdown.map((sb) => (
              <div
                key={sb.skill_name}
                className="p-3.5 rounded-lg bg-[#F9F5EA] border border-[#CBB79B]/55 flex flex-col sm:flex-row sm:items-center justify-between gap-3 hover:border-[#CBB79B] transition-colors"
              >
                <div>
                  <div className="text-sm font-medium text-[#1E1F21]">
                    {sb.skill_name}{" "}
                    {sb.domain && <span className="text-[11px] font-mono text-[#857561]">({sb.domain})</span>}
                  </div>
                  <div className="text-[11px] font-mono text-[#5C4F3E] mt-0.5 tabular-nums">
                    Self-reported: <span className="text-[#8C5A1E] font-medium">{sb.self_reported_score ?? 0}%</span> • Verified:{" "}
                    <span className="text-[#3B3124] font-medium">{sb.verified_score ?? 0}%</span>
                  </div>
                </div>
                <Link
                  to={`/verify?skillId=${encodeURIComponent(sb.skill_id)}`}
                  className="px-3 py-1.5 rounded-lg border border-[#CBB79B] bg-[#FDFBF6] text-[#3B3124] hover:bg-[#3B3124] hover:text-[#F9F5EA] hover:border-[#3B3124] text-xs font-medium self-start sm:self-auto transition-colors"
                >
                  {sb.verified_score > 0 ? "Re-verify" : "Test & Verify (0%→)"}
                </Link>
              </div>
            ))}
          </div>
        </div>

        <div className="lg:col-span-5 space-y-6">
          <div className="surface-card rounded-xl p-6 space-y-3">
            <h2 className="font-display text-lg font-semibold text-[#1E1F21] flex items-center gap-2">
              <Compass className="w-4 h-4 text-[#3B3124]" /> Priority actions
            </h2>
            <ul className="space-y-2 text-xs sm:text-sm text-[#5C4F3E] list-disc pl-5 leading-relaxed">
              {s.explanation.improvement_actions.map((act, idx) => (
                <li key={idx}>{act}</li>
              ))}
            </ul>
          </div>

          <div className="surface-card rounded-xl p-6 space-y-3">
            <h2 className="font-display text-lg font-semibold text-[#1E1F21] flex items-center gap-2">
              <LineChart className="w-4 h-4 text-[#3B3124]" /> Score history ({data.progress_history.length})
            </h2>
            <div className="space-y-2 max-h-48 overflow-y-auto pr-1">
              {data.progress_history.map((h) => (
                <div
                  key={h.id}
                  className="text-xs p-3 rounded-lg bg-[#F9F5EA] border border-[#CBB79B]/55 flex justify-between items-center gap-3"
                >
                  <span className="text-[#5C4F3E]">{h.trigger_reason}</span>
                  <span className="font-mono text-[#3B3124] font-medium shrink-0 tabular-nums">
                    AI: {h.ai_verified_score}%
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
