import { useCallback, useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Award, Compass, MessageSquareWarning, Play, Send, ShieldCheck, Terminal } from "lucide-react";
import { apiFetch } from "../api/client";
import { AntiCheatCodeEditor, IntegrityTelemetry } from "../components/AntiCheatCodeEditor";
import { CreativeLoader } from "../components/CreativeLoader";
import { LogicExplanationBox } from "../components/LogicExplanationBox";
import { useAuth } from "../context/AuthContext";

interface CrossExamProbe {
  id: string;
  question: string;
}

interface LanguageItem {
  slug: string;
  display_name: string;
  editor_mode: string;
  starter_template: string;
}

interface StartedAttempt {
  attempt_id: string;
  skill: { id: string; slug: string; name: string; assessment_mode: string };
  concept_name: string;
  star_rating: number;
  calibrated_difficulty: string;
  language_slug: string | null;
  preferred_language: string;
  problem: {
    unique_seed: string;
    title: string;
    problem_statement: string;
    input_format?: string;
    output_format?: string;
    visible_test_cases?: { input: string; expected_output: string }[];
    hidden_test_count?: number;
    rubric_criteria?: string[];
    logic_prompt?: string;
  };
}

export function VerificationCLIPage() {
  const [params] = useSearchParams();
  const { t } = useAuth();

  const [skills, setSkills] = useState<{ id: string; name: string; concepts: string[]; assessment_mode: string }[]>([]);
  const [languages, setLanguages] = useState<LanguageItem[]>([]);
  const [selectedSkillId, setSelectedSkillId] = useState(params.get("skillId") || "");
  const [selectedConcept, setSelectedConcept] = useState(params.get("concept") || "");
  const [selectedLangSlug, setSelectedLangSlug] = useState("python");

  const [attempt, setAttempt] = useState<StartedAttempt | null>(null);
  const [code, setCode] = useState("");
  const [logicExplanation, setLogicExplanation] = useState("");
  const [telemetry, setTelemetry] = useState<IntegrityTelemetry>({ paste_attempts: 0, tab_switches: 0, active_seconds: 0 });
  const [runOutput, setRunOutput] = useState<any>(null);
  const [submitOutput, setSubmitOutput] = useState<any>(null);
  const [crossExamProbes, setCrossExamProbes] = useState<CrossExamProbe[]>([]);
  const [crossExamAnswers, setCrossExamAnswers] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([
      apiFetch<{ available_skills: any[] }>("/profile"),
      apiFetch<{ languages: LanguageItem[] }>("/assessments/languages"),
      apiFetch<{ skills: { skill_id: string; skill_name: string; assessment_mode: string; concepts: { concept_name: string }[] }[] }>("/refine/menu"),
    ]).then(([prof, langRes, refineRes]) => {
      const merged = refineRes.skills.map((s) => ({
        id: s.skill_id,
        name: s.skill_name,
        assessment_mode: s.assessment_mode,
        concepts: s.concepts.map((c) => c.concept_name),
      }));
      const list = merged.length > 0 ? merged : prof.available_skills.map((s) => ({ ...s, concepts: [] }));
      setSkills(list);
      setLanguages(langRes.languages);
      if (!selectedSkillId && list[0]) setSelectedSkillId(list[0].id);
      if (langRes.languages[0]) {
        setSelectedLangSlug(langRes.languages[0].slug);
        setCode(langRes.languages[0].starter_template);
      }
    });
  }, []);

  const handleStart = async () => {
    setError(null);
    setSubmitOutput(null);
    setRunOutput(null);
    setCrossExamProbes([]);
    setCrossExamAnswers({});
    setBusy(true);
    try {
      const res = await apiFetch<StartedAttempt>("/assessments/start", {
        method: "POST",
        body: JSON.stringify({
          skill_id: selectedSkillId,
          concept_name: selectedConcept || undefined,
          language_slug: selectedLangSlug,
          mock_test_id: params.get("mockId") || undefined,
        }),
      });
      setAttempt(res);
      if (res.skill.assessment_mode === "CODING_CLI") {
        const langObj = languages.find((l) => l.slug === (res.language_slug || selectedLangSlug));
        if (langObj) {
          setSelectedLangSlug(langObj.slug);
          setCode(langObj.starter_template);
        }
      } else {
        setCode("");
      }
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const handleLanguageChange = (newSlug: string) => {
    setSelectedLangSlug(newSlug);
    const langObj = languages.find((l) => l.slug === newSlug);
    if (langObj) setCode(langObj.starter_template);
  };

  const handleRunVisible = async () => {
    if (!attempt) return;
    setError(null);
    setBusy(true);
    try {
      const res = await apiFetch(`/assessments/${attempt.attempt_id}/run`, {
        method: "POST",
        body: JSON.stringify({ language_slug: selectedLangSlug, code }),
      });
      setRunOutput(res);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const handleStartCrossExam = async () => {
    if (!attempt) return;
    setError(null);
    setBusy(true);
    try {
      const res = await apiFetch<{ probes: CrossExamProbe[] }>(
        `/assessments/${attempt.attempt_id}/cross-exam/start`,
        {
          method: "POST",
          body: JSON.stringify({
            submitted_code: code,
            logic_explanation: logicExplanation,
            integrity_telemetry: telemetry,
          }),
        }
      );
      setCrossExamProbes(res.probes || []);
      const initAnswers: Record<string, string> = {};
      (res.probes || []).forEach((p) => {
        initAnswers[p.id] = "";
      });
      setCrossExamAnswers(initAnswers);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const handleSubmitCrossExam = async () => {
    if (!attempt || crossExamProbes.length === 0) return;
    setError(null);
    setBusy(true);
    try {
      const res = await apiFetch(`/assessments/${attempt.attempt_id}/cross-exam/submit`, {
        method: "POST",
        body: JSON.stringify({
          answers: crossExamProbes.map((p) => ({
            probe_id: p.id,
            question: p.question,
            answer: crossExamAnswers[p.id] || "",
          })),
          integrity_telemetry: telemetry,
          mock_test_id: params.get("mockId") || undefined,
        }),
      });
      setSubmitOutput(res);
      setCrossExamProbes([]);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const handleSubmit = async () => {
    if (!attempt) return;
    setError(null);
    setBusy(true);
    try {
      const res = await apiFetch(`/assessments/${attempt.attempt_id}/submit`, {
        method: "POST",
        body: JSON.stringify({
          language_slug: attempt.skill.assessment_mode === "CODING_CLI" ? selectedLangSlug : null,
          submitted_code: code,
          logic_explanation: logicExplanation,
          integrity_telemetry: telemetry,
          mock_test_id: params.get("mockId") || undefined,
        }),
      });
      setSubmitOutput(res);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const handleTelemetry = useCallback((val: IntegrityTelemetry) => {
    setTelemetry(val);
  }, []);

  const currentSkill = skills.find((s) => s.id === selectedSkillId);
  const isCodingSkill = currentSkill?.assessment_mode === "CODING_CLI";

  return (
    <div className="space-y-6 animate-fade-up">
      <div className="surface-card rounded-xl p-5 flex flex-wrap items-end gap-4 border border-[#CBB79B]/65">
        <div className="flex-1 min-w-[200px]">
          <label className="block text-xs font-medium text-[#5C4F3E] mb-1.5">Skill to verify</label>
          <select
            value={selectedSkillId}
            onChange={(e) => {
              setSelectedSkillId(e.target.value);
              setSelectedConcept("");
            }}
            className="w-full h-10 rounded-lg border border-[#CBB79B] bg-[#F9F5EA] px-3.5 text-sm text-[#1E1F21] focus:border-[#3B3124] focus:outline-none"
          >
            {skills.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </select>
        </div>

        <div className="flex-1 min-w-[200px]">
          <label className="block text-xs font-medium text-[#5C4F3E] mb-1.5">Concept (calibrated from 1–5★)</label>
          <select
            value={selectedConcept}
            onChange={(e) => setSelectedConcept(e.target.value)}
            className="w-full h-10 rounded-lg border border-[#CBB79B] bg-[#F9F5EA] px-3.5 text-sm text-[#1E1F21] focus:border-[#3B3124] focus:outline-none"
          >
            <option value="">Auto-select concept</option>
            {(currentSkill?.concepts || []).map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </div>

        {isCodingSkill ? (
          <div className="min-w-[190px]">
            <label className="block text-xs font-medium text-[#5C4F3E] mb-1.5">Coding CLI language</label>
            <select
              aria-label="Coding Language"
              value={selectedLangSlug}
              onChange={(e) => handleLanguageChange(e.target.value)}
              className="w-full h-10 rounded-lg border border-[#CBB79B] bg-[#F9F5EA] px-3.5 text-sm text-[#1E1F21] focus:border-[#3B3124] focus:outline-none"
            >
              {languages.map((l) => (
                <option key={l.slug} value={l.slug}>
                  {l.display_name}
                </option>
              ))}
            </select>
          </div>
        ) : (
          <div className="min-w-[210px] px-3.5 py-2 rounded-lg border border-[#CBB79B] bg-[#E8DBC6]/55 text-xs text-[#1E1F21]">
            <span className="block text-[11px] font-mono text-[#3B3124]">Verification mode</span>
            Applied case + Live Feynman cross-exam
          </div>
        )}

        <button
          type="button"
          onClick={() => void handleStart()}
          disabled={busy || !selectedSkillId}
          className="h-10 px-5 rounded-lg bg-[#3B3124] hover:bg-[#1E1F21] disabled:opacity-60 text-xs sm:text-sm font-medium text-[#F9F5EA] flex items-center gap-2 transition-colors"
        >
          {isCodingSkill ? <Terminal className="w-4 h-4" /> : <Compass className="w-4 h-4" />}
          <span>
            {busy && !attempt ? (
              <CreativeLoader label="Crafting unique seed..." />
            ) : attempt ? (
              "Generate New Unique Seed"
            ) : isCodingSkill ? (
              "Launch Calibrated Challenge"
            ) : (
              "Launch Concept Verification"
            )}
          </span>
        </button>
      </div>

      {error && (
        <div className="p-3.5 rounded-lg bg-[#FEF2F2] border border-[#991B1B]/30 text-[#991B1B] text-sm">
          {error}
        </div>
      )}

      {attempt ? (
        <div className="grid lg:grid-cols-12 gap-6">
          <div className="lg:col-span-5 surface-card rounded-xl p-6 space-y-4 self-start">
            <div className="flex flex-wrap items-center gap-2">
              <span className="px-2.5 py-0.5 rounded text-xs font-mono bg-[#3B3124] text-[#F9F5EA]">
                {attempt.calibrated_difficulty}
              </span>
              <span className="px-2.5 py-0.5 rounded text-xs font-mono bg-[#E8DBC6] text-[#8C5A1E] border border-[#CBB79B] tabular-nums">
                Rating: {attempt.star_rating}★
              </span>
              <span className="text-xs font-mono text-[#857561] tabular-nums">Seed #{attempt.problem.unique_seed}</span>
            </div>

            <h2 className="font-display text-xl font-semibold text-[#1E1F21]">{attempt.problem.title}</h2>
            <p className="text-sm text-[#5C4F3E] whitespace-pre-wrap leading-relaxed">{attempt.problem.problem_statement}</p>

            {attempt.problem.input_format && (
              <div className="p-3.5 rounded-lg bg-[#F9F5EA] border border-[#CBB79B]/55 text-xs text-[#5C4F3E] space-y-1.5">
                <div><strong className="font-medium text-[#3B3124]">Input:</strong> {attempt.problem.input_format}</div>
                <div><strong className="font-medium text-[#3B3124]">Output:</strong> {attempt.problem.output_format}</div>
              </div>
            )}

            {attempt.problem.visible_test_cases && attempt.problem.visible_test_cases.length > 0 && (
              <div className="space-y-2">
                <div className="text-xs font-medium text-[#1E1F21] flex items-center justify-between">
                  <span>Visible sample cases</span>
                  <span className="font-mono text-[11px] text-[#857561] tabular-nums">
                    +{attempt.problem.hidden_test_count || 0} hidden edge tests
                  </span>
                </div>
                {attempt.problem.visible_test_cases.map((tc, i) => (
                  <div key={i} className="p-3 rounded-lg bg-[#F9F5EA] border border-[#CBB79B]/55 text-xs font-mono text-[#5C4F3E] space-y-1">
                    <div><span className="text-[#857561]">In:</span> {tc.input}</div>
                    <div className="text-[#2F5E41]"><span className="text-[#857561]">Expected:</span> {tc.expected_output}</div>
                  </div>
                ))}
              </div>
            )}

            {attempt.problem.rubric_criteria && (
              <div className="space-y-1.5">
                <div className="text-xs font-medium text-[#1E1F21]">Evaluation rubric</div>
                <ul className="list-disc pl-5 text-xs text-[#5C4F3E] space-y-1 leading-relaxed">
                  {attempt.problem.rubric_criteria.map((c, idx) => (
                    <li key={idx}>{c}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>

          <div className="lg:col-span-7 space-y-4">
            {attempt.skill.assessment_mode === "CODING_CLI" ? (
              <AntiCheatCodeEditor
                value={code}
                onChange={setCode}
                languageSlug={selectedLangSlug}
                pasteBlockedMessage={t("pasteBlockedWarning")}
                onTelemetryChange={handleTelemetry}
              />
            ) : (
              <div className="surface-card rounded-xl p-5 space-y-2.5">
                <div className="flex items-center justify-between text-xs font-medium text-[#1E1F21]">
                  <span>Stage 1: Your applied case or concept analysis</span>
                  <span className="font-mono text-[11px] text-[#991B1B] tabular-nums">
                    Paste blocked • Pastes: {telemetry.paste_attempts}
                  </span>
                </div>
                <textarea
                  rows={8}
                  value={code}
                  onPaste={(e) => {
                    e.preventDefault();
                    setTelemetry((prev) => ({ ...prev, paste_attempts: prev.paste_attempts + 1 }));
                  }}
                  onChange={(e) => setCode(e.target.value)}
                  placeholder="Write your real-world explanation, steps, and reasoning without pasting..."
                  className="w-full rounded-lg border border-[#CBB79B] bg-[#F9F5EA] p-3.5 text-sm text-[#1E1F21] placeholder:text-[#857561] focus:border-[#3B3124] focus:outline-none leading-relaxed"
                />
              </div>
            )}

            <LogicExplanationBox
              title={t("logicBoxTitle")}
              placeholder={t("logicBoxPlaceholder")}
              preferredLanguage={attempt.preferred_language}
              promptHint={attempt.problem.logic_prompt}
              value={logicExplanation}
              onChange={setLogicExplanation}
            />

            <div className="flex flex-wrap gap-3">
              {attempt.skill.assessment_mode === "CODING_CLI" ? (
                <>
                  <button
                    type="button"
                    onClick={() => void handleRunVisible()}
                    disabled={busy}
                    className="h-10 px-4 rounded-lg border border-[#CBB79B] bg-[#FDFBF6] hover:bg-[#E8DBC6] text-xs sm:text-sm font-medium text-[#1E1F21] flex items-center gap-1.5 transition-colors"
                  >
                    <Play className="w-4 h-4 text-[#3B3124]" />
                    Run Visible Tests
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleSubmit()}
                    disabled={busy || logicExplanation.trim().length < 10 || !code.trim()}
                    className="flex-1 h-10 px-5 rounded-lg bg-[#3B3124] hover:bg-[#1E1F21] text-xs sm:text-sm font-medium text-[#F9F5EA] flex items-center justify-center gap-2 disabled:opacity-40 transition-colors"
                  >
                    <Send className="w-4 h-4" />
                    <span>{busy ? <CreativeLoader label="Evaluating code and logic..." /> : "Submit Solution & Update Mathematical Score"}</span>
                  </button>
                </>
              ) : (
                crossExamProbes.length === 0 && (
                  <button
                    type="button"
                    onClick={() => void handleStartCrossExam()}
                    disabled={busy || logicExplanation.trim().length < 10 || !code.trim()}
                    className="flex-1 h-10 px-5 rounded-lg bg-[#3B3124] hover:bg-[#1E1F21] text-xs sm:text-sm font-medium text-[#F9F5EA] flex items-center justify-center gap-2 disabled:opacity-40 transition-colors"
                  >
                    <MessageSquareWarning className="w-4 h-4" />
                    <span>{busy ? <CreativeLoader label="Generating live Feynman probes..." /> : "Continue to Live Feynman Cross-Exam (Stage 2) →"}</span>
                  </button>
                )
              )}
            </div>

            {crossExamProbes.length > 0 && (
              <div className="surface-card rounded-xl p-5 border border-[#CBB79B] space-y-4">
                <div className="flex items-center justify-between gap-2">
                  <div className="font-display text-lg font-semibold text-[#1E1F21] flex items-center gap-2">
                    <ShieldCheck className="w-4 h-4 text-[#3B3124]" />
                    Stage 2: Live Feynman cross-exam
                  </div>
                  <span className="text-[11px] font-mono text-[#991B1B]">Paste blocked</span>
                </div>
                {crossExamProbes.map((probe, idx) => (
                  <div key={probe.id} className="space-y-1.5">
                    <label className="block text-xs font-medium text-[#3B3124]">
                      Probe #{idx + 1}: {probe.question}
                    </label>
                    <textarea
                      rows={3}
                      value={crossExamAnswers[probe.id] || ""}
                      onPaste={(e) => {
                        e.preventDefault();
                        setTelemetry((prev) => ({ ...prev, paste_attempts: prev.paste_attempts + 1 }));
                      }}
                      onChange={(e) =>
                        setCrossExamAnswers((prev) => ({ ...prev, [probe.id]: e.target.value }))
                      }
                      placeholder="Answer clearly in your own words..."
                      className="w-full rounded-lg border border-[#CBB79B] bg-[#F9F5EA] p-3 text-xs sm:text-sm text-[#1E1F21] placeholder:text-[#857561] focus:border-[#3B3124] focus:outline-none leading-relaxed"
                    />
                  </div>
                ))}
                <button
                  type="button"
                  onClick={() => void handleSubmitCrossExam()}
                  disabled={
                    busy || crossExamProbes.some((p) => (crossExamAnswers[p.id] || "").trim().length < 5)
                  }
                  className="w-full h-10 px-5 rounded-lg bg-[#3B3124] hover:bg-[#1E1F21] text-xs sm:text-sm font-medium text-[#F9F5EA] flex items-center justify-center gap-2 disabled:opacity-40 transition-colors"
                >
                  <Send className="w-4 h-4" />
                  <span>{busy ? <CreativeLoader label="Grading Stage 1 + Stage 2 defense..." /> : "Submit Defense & Update theAIScore →"}</span>
                </button>
              </div>
            )}

            {runOutput && (
              <div className="surface-card p-4 rounded-xl text-xs space-y-2">
                <div className="font-mono font-medium text-[#1E1F21] tabular-nums">
                  Visible sample run: {runOutput.passed_count}/{runOutput.total_count} passed
                </div>
                {runOutput.results?.map((r: any) => (
                  <div
                    key={r.case_index}
                    className={`p-2.5 rounded-lg font-mono tabular-nums ${
                      r.passed
                        ? "bg-[#F3F6F1] text-[#2F5E41] border border-[#2F5E41]/25"
                        : "bg-[#FEF2F2] text-[#991B1B] border border-[#991B1B]/25"
                    }`}
                  >
                    Case #{r.case_index}: {r.passed ? "PASS" : "FAIL"} ({r.runtime_ms}ms) {r.stderr && `• ${r.stderr}`}
                  </div>
                ))}
              </div>
            )}

            {submitOutput && (
              <div className="surface-card p-6 rounded-xl border border-[#2F5E41]/35 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="font-display text-xl font-semibold text-[#1E1F21] flex items-center gap-2 tabular-nums">
                    <Award className="w-5 h-5 text-[#2F5E41]" />
                    Score: {submitOutput.mathematical_score}% • {submitOutput.evidence_awarded}
                  </h3>
                  <span className="text-xs font-mono px-3 py-1 rounded bg-[#E8DBC6] text-[#3B3124] border border-[#CBB79B] tabular-nums">
                    New readiness: {submitOutput.updated_dashboard_score.overall_readiness}% (Plan v{submitOutput.updated_plan_version})
                  </span>
                </div>
                <div className="grid sm:grid-cols-4 gap-3 text-xs font-mono tabular-nums">
                  <div className="p-3 rounded-lg bg-[#F9F5EA] border border-[#CBB79B]/55">
                    <div className="text-[#857561]">Tests</div>
                    <div className="text-[#1E1F21] font-medium mt-0.5">
                      {submitOutput.execution_result?.passed_count ?? 0}/{submitOutput.execution_result?.total_count ?? 0}
                    </div>
                  </div>
                  <div className="p-3 rounded-lg bg-[#F9F5EA] border border-[#CBB79B]/55">
                    <div className="text-[#857561]">Logic match</div>
                    <div className="text-[#2F5E41] font-medium mt-0.5">
                      {submitOutput.consistency_evaluation?.logic_consistency_score}%
                    </div>
                  </div>
                  <div className="p-3 rounded-lg bg-[#F9F5EA] border border-[#CBB79B]/55">
                    <div className="text-[#857561]">Copy risk</div>
                    <div className="text-[#3B3124] font-medium mt-0.5">
                      {submitOutput.consistency_evaluation?.copy_risk_flag}
                    </div>
                  </div>
                  <div className="p-3 rounded-lg bg-[#F9F5EA] border border-[#CBB79B]/55">
                    <div className="text-[#857561]">Penalty</div>
                    <div className="text-[#991B1B] font-medium mt-0.5">
                      -{submitOutput.consistency_evaluation?.integrity_penalty_applied}
                    </div>
                  </div>
                </div>
                <p className="text-sm text-[#5C4F3E] leading-relaxed">
                  {submitOutput.consistency_evaluation?.feedback_in_preferred_language}
                </p>
              </div>
            )}
          </div>
        </div>
      ) : (
        <div className="surface-card rounded-xl p-10 text-center text-sm text-[#5C4F3E]">
          Select a skill and concept above{isCodingSkill ? " (and coding language)" : ""}, then click{" "}
          <strong className="font-medium text-[#1E1F21]">{isCodingSkill ? "Launch Calibrated Challenge" : "Launch Concept Verification"}</strong> to start.
        </div>
      )}
    </div>
  );
}
