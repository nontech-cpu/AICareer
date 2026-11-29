import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowRight, FileUp, MessageSquare } from "lucide-react";
import { apiFetch } from "../api/client";
import { CreativeLoader } from "../components/CreativeLoader";
import { useAuth } from "../context/AuthContext";

export function OnboardingPage() {
  const nav = useNavigate();
  const { refreshUser } = useAuth();
  const [uploading, setUploading] = useState(false);
  const [startingChat, setStartingChat] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [resumeState, setResumeState] = useState<{ stage: string; hasSession: boolean } | null>(null);

  useEffect(() => {
    apiFetch<{ onboarding_path: string; onboarding_stage: string; is_profile_confirmed: boolean; session: unknown }>("/onboarding/state")
      .then((s) => {
        if (s.is_profile_confirmed) {
          nav("/dashboard", { replace: true });
          return;
        }
        setResumeState({ stage: s.onboarding_stage, hasSession: Boolean(s.session) });
      })
      .catch(() => {});
  }, [nav]);

  const handleUploadResume = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setError(null);
    setUploading(true);
    try {
      const form = new FormData();
      form.append("file", file);
      await apiFetch("/onboarding/resume", { method: "POST", body: form });
      await refreshUser();
      nav("/discovery");
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setUploading(false);
    }
  };

  const startNoResumeChat = async () => {
    setError(null);
    setStartingChat(true);
    try {
      await apiFetch("/onboarding/choose-path", {
        method: "POST",
        body: JSON.stringify({ path: "NO_RESUME" }),
      });
      await refreshUser();
      nav("/discovery");
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setStartingChat(false);
    }
  };

  return (
    <div className="max-w-5xl mx-auto space-y-8 animate-fade-up">
      <div className="space-y-2 border-b border-[#CBB79B]/55 pb-6">
        <span className="font-mono text-xs text-[#3B3124]">Step 01 • Initial baseline</span>
        <h1 className="font-display font-semibold text-3xl text-[#1E1F21]">Choose your starting point</h1>
        <p className="text-sm text-[#5C4F3E] max-w-2xl">
          Both paths build the same verified dossier—either by extracting facts from your resume or through guided first-principles questions.
        </p>
      </div>

      {resumeState?.hasSession && (
        <div className="surface-card p-5 rounded-2xl border border-[#CBB79B] flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <p className="font-medium text-sm text-[#1E1F21]">Saved discovery session active ({resumeState.stage})</p>
            <p className="text-xs text-[#5C4F3E]">Pick up right where you left off—your earlier answers are saved.</p>
          </div>
          <button
            onClick={() => nav("/discovery")}
            className="h-9 px-4 rounded-lg bg-[#3B3124] hover:bg-[#1E1F21] text-xs font-medium text-[#F9F5EA] flex items-center gap-1.5 self-start sm:self-auto transition-colors"
          >
            <span>Resume AI chat</span>
            <ArrowRight className="w-3.5 h-3.5" strokeWidth={1.5} />
          </button>
        </div>
      )}

      {error && (
        <div className="p-3.5 rounded-lg bg-[#FEF2F2] border border-[#991B1B]/25 text-[#991B1B] text-sm">
          {error}
        </div>
      )}

      <div className="grid md:grid-cols-2 gap-6">
        <label className="surface-card cursor-pointer rounded-2xl p-7 hover:bg-[#E8DBC6]/40 hover:border-[#3B3124]/40 transition-colors flex flex-col justify-between gap-6">
          <div className="space-y-4">
            <div className="w-10 h-10 rounded-lg bg-[#E8DBC6] border border-[#CBB79B] text-[#3B3124] flex items-center justify-center">
              <FileUp className="w-5 h-5" strokeWidth={1.5} />
            </div>
            <div>
              <span className="text-xs font-mono text-[#857561]">Path A</span>
              <h2 className="font-display text-xl font-semibold text-[#1E1F21] mt-0.5">I have a resume</h2>
            </div>
            <p className="text-sm text-[#5C4F3E] leading-relaxed">
              Upload your PDF or DOCX. We extract stated experience, compute your <strong className="font-semibold text-[#1E1F21]">self-reported baseline</strong>, and clarify vague claims in chat.
            </p>
          </div>
          <input type="file" accept=".pdf,.docx" onChange={handleUploadResume} className="hidden" disabled={uploading || startingChat} />
          <div className="h-11 px-4 rounded-lg bg-[#3B3124] hover:bg-[#1E1F21] text-center text-sm font-medium text-[#F9F5EA] flex items-center justify-center transition-colors">
            {uploading ? <CreativeLoader label="Analyzing resume..." /> : "Upload PDF or DOCX"}
          </div>
        </label>

        <button
          type="button"
          onClick={startNoResumeChat}
          disabled={uploading || startingChat}
          className="surface-card cursor-pointer text-left rounded-2xl p-7 hover:bg-[#E8DBC6]/40 hover:border-[#3B3124]/40 transition-colors flex flex-col justify-between gap-6 disabled:opacity-60"
        >
          <div className="space-y-4">
            <div className="w-10 h-10 rounded-lg bg-[#E8DBC6] border border-[#CBB79B] text-[#3B3124] flex items-center justify-center">
              <MessageSquare className="w-5 h-5" strokeWidth={1.5} />
            </div>
            <div>
              <span className="text-xs font-mono text-[#857561]">Path B</span>
              <h2 className="font-display text-xl font-semibold text-[#1E1F21] mt-0.5">I don&apos;t have a resume</h2>
            </div>
            <p className="text-sm text-[#5C4F3E] leading-relaxed">
              Answer one focused question at a time with multi-select choices or free text. Zero assumptions—we explore your actual subjects and path first.
            </p>
          </div>
          <div className="h-11 px-4 rounded-lg bg-[#FDFBF6] border border-[#CBB79B] hover:bg-[#E8DBC6] text-center text-sm font-medium text-[#3B3124] flex items-center justify-center transition-colors">
            {startingChat ? <CreativeLoader label="Launching discovery..." /> : "Start guided discovery"}
          </div>
        </button>
      </div>
    </div>
  );
}
