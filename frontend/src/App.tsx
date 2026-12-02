import React, { useState } from "react";
import { BrowserRouter, Link, Navigate, Route, Routes } from "react-router-dom";
import {
  ArrowRight,
  BookOpen,
  Bot,
  Briefcase,
  Building2,
  CheckCircle2,
  Lock,
  Mail,
  PlayCircle,
  ShieldCheck,
  Terminal,
  Users,
} from "lucide-react";
import { Layout } from "./components/Layout";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { AdminKnowledgePage } from "./pages/AdminKnowledgePage";
import { AuthPage } from "./pages/AuthPage";
import { CampusDashboardPage } from "./pages/CampusDashboardPage";
import { CampusLandingPage } from "./pages/CampusLandingPage";
import { ChatDiscoveryPage } from "./pages/ChatDiscoveryPage";
import { CompanyDashboardPage } from "./pages/CompanyDashboardPage";
import { CompanyHiringPage } from "./pages/CompanyHiringPage";
import { ConceptRefinePage } from "./pages/ConceptRefinePage";
import { DashboardPage } from "./pages/DashboardPage";
import { OnboardingPage } from "./pages/OnboardingPage";
import { PlanAndMocksPage } from "./pages/PlanAndMocksPage";
import { PrivacyPage } from "./pages/PrivacyPage";
import { ProfileReviewPage } from "./pages/ProfileReviewPage";
import { VerificationCLIPage } from "./pages/VerificationCLIPage";

type PreviewTab = "CHAT" | "STUDY" | "VERIFY" | "SCORE";

function HomePage() {
  const { user } = useAuth();
  const [activePreview, setActivePreview] = useState<PreviewTab>("CHAT");

  const pillars = [
    {
      num: "01",
      title: "Honest intake discovery",
      desc: "Upload a resume or begin in chat across any stream, college major, or school board without generic assumptions",
    },
    {
      num: "02",
      title: "Calibrated 1–5★ map",
      desc: "Rate each sub-concept to record your starting confidence baseline separately from tested proof",
    },
    {
      num: "03",
      title: "Level 0 to mastery track",
      desc: "Follow a personalized study plan pairing full YouTube lectures with structured AI notes",
    },
    {
      num: "04",
      title: "Verified theAIScore",
      desc: "Starts at 0.0% and rises only when you pass paste-blocked tests and defend reasoning in Feynman cross-exams",
    },
  ];

  const previewTabs: { id: PreviewTab; label: string; badge: string }[] = [
    { id: "CHAT", label: "01 AI Discovery Chat", badge: "Multi-select + Edit" },
    { id: "STUDY", label: "02 Level 0 → Mastery & Study", badge: "Videos + Notes" },
    { id: "VERIFY", label: "03 Paste-Blocked Studio", badge: "Coding + Non-Tech" },
    { id: "SCORE", label: "04 Dual-Score Ledger", badge: "Zero Fake Claims" },
  ];

  return (
    <div className="space-y-16 pb-10 animate-fade-up">
      {/* Section 1: Asymmetric Split Hero */}
      <section className="grid lg:grid-cols-12 gap-8 lg:gap-12 items-center pt-4 lg:pt-6">
        <div className="lg:col-span-6 space-y-6">
          <div className="text-xs font-mono text-[#5C4F3E]">
            Evidence-backed career &amp; study ledger • 180+ languages
          </div>

          <h1 className="font-display font-semibold text-3xl sm:text-4xl lg:text-[46px] text-[#1E1F21] leading-[1.12] tracking-tight">
            Separate what you claim from what you can prove.
          </h1>

          <p className="text-base sm:text-[17px] text-[#5C4F3E] max-w-xl leading-relaxed">
            Your self-reported readiness and <strong className="font-semibold text-[#1E1F21]">theAIScore</strong> sit side by side—starting at 0% and rising only as you study full lectures, solve unseen problems without pasting, and defend your logic in your own language.
          </p>

          <div className="flex flex-wrap items-center gap-3 pt-1">
            <Link
              to={user ? user.portal_route || user.resume_route || "/onboarding" : "/auth"}
              className="h-11 px-6 rounded-lg bg-[#3B3124] hover:bg-[#1E1F21] font-medium text-sm text-[#F9F5EA] flex items-center gap-2 transition-colors duration-150 shadow-sm"
            >
              <Mail className="w-4 h-4" strokeWidth={1.5} />
              <span>
                {user
                  ? user.role === "INSTITUTION_ADMIN" || user.role === "RECRUITER"
                    ? "Open workspace"
                    : user.journey_stage === "DASHBOARD"
                      ? "Open dossier dashboard"
                      : "Resume step-by-step setup"
                  : "Continue with email OTP"}
              </span>
              <ArrowRight className="w-4 h-4" strokeWidth={1.5} />
            </Link>
            <a
              href="#inside-preview"
              className="h-11 px-5 rounded-lg border border-[#CBB79B] bg-[#FDFBF6] hover:bg-[#E8DBC6] text-sm font-medium text-[#3B3124] hover:text-[#1E1F21] flex items-center transition-colors"
            >
              See how it works ↓
            </a>
          </div>

          <div className="flex flex-wrap items-center gap-6 pt-1 text-xs text-[#857561]">
            <span className="flex items-center gap-1.5">
              <CheckCircle2 className="w-4 h-4 text-[#3B3124]" strokeWidth={1.5} /> Free email OTP sign-in
            </span>
            <span className="flex items-center gap-1.5">
              <Lock className="w-4 h-4 text-[#5C4F3E]" strokeWidth={1.5} /> Paste-blocked verification studio
            </span>
          </div>
        </div>

        {/* Product Moment: Authentic Evidence Dossier Preview */}
        <div className="lg:col-span-6">
          <div className="surface-card rounded-2xl p-6 space-y-5 border border-[#CBB79B]/55">
            <div className="flex items-center justify-between pb-4 border-b border-[#3B3124]/10">
              <div>
                <div className="text-xs text-[#857561]">Dossier sample • Candidate view</div>
                <div className="text-sm font-medium text-[#1E1F21] mt-0.5">
                  Piyush — NLP &amp; Applied Systems
                </div>
              </div>
              <span className="text-xs font-mono text-[#3B3124] px-2.5 py-1 rounded bg-[#E8DBC6] border border-[#CBB79B]/60">
                Verified stage 2
              </span>
            </div>

            <div className="grid grid-cols-2 gap-4">
              <div className="p-4 rounded-xl bg-[#E8DBC6]/55 border border-[#CBB79B]/55">
                <div className="text-xs text-[#5C4F3E]">PiyushScore (Claimed)</div>
                <div className="font-mono text-3xl font-medium text-[#8C5A1E] tabular-nums mt-1">
                  72.0%
                </div>
                <div className="text-[11px] text-[#857561] mt-1">Self-rated 1–5★ confidence</div>
              </div>
              <div className="p-4 rounded-xl bg-[#FDFBF6] border border-[#3B3124]/25">
                <div className="text-xs text-[#5C4F3E]">theAIScore (Verified)</div>
                <div className="font-mono text-3xl font-medium text-[#1E1F21] tabular-nums mt-1">
                  81.4%
                </div>
                <div className="text-[11px] text-[#857561] mt-1">Unseen sandbox + cross-exam</div>
              </div>
            </div>

            <div className="space-y-2.5 text-xs">
              <div className="flex items-center justify-between py-2 border-b border-[#3B3124]/10">
                <span className="text-[#1E1F21] font-medium">Tokenization &amp; BPE merge rules</span>
                <span className="font-mono text-[#2F5E41] tabular-nums">92.0% • Verified</span>
              </div>
              <div className="flex items-center justify-between py-2 border-b border-[#3B3124]/10">
                <span className="text-[#1E1F21] font-medium">Self-attention complexity trade-offs</span>
                <span className="font-mono text-[#2F5E41] tabular-nums">78.5% • Cross-examined</span>
              </div>
              <div className="flex items-center justify-between py-2">
                <span className="text-[#5C4F3E]">Structured communication defense</span>
                <span className="font-mono text-[#857561] tabular-nums">Pending lecture (68%)</span>
              </div>
            </div>

            <div className="p-3.5 rounded-xl bg-[#E8DBC6]/45 border border-[#CBB79B]/50 text-xs text-[#5C4F3E] font-mono leading-relaxed">
              &ldquo;Quadratic O(n²) attention bottlenecks on long contexts, so chunking and KV caching reduce inference latency cleanly.&rdquo;
            </div>
          </div>
        </div>
      </section>

      {/* Section 2: Interactive "See Inside Before You Sign In" Walkthrough */}
      <section id="inside-preview" className="surface-card rounded-2xl p-6 sm:p-8 border border-[#CBB79B] space-y-6">
        <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 border-b border-[#CBB79B]/55 pb-5">
          <div>
            <span className="font-mono text-xs text-[#8C5A1E]">See inside before signing in</span>
            <h2 className="font-display text-2xl font-semibold text-[#1E1F21] mt-1">
              What happens after you log in
            </h2>
          </div>
          <div className="flex flex-wrap gap-2">
            {previewTabs.map((tab) => (
              <button
                key={tab.id}
                type="button"
                onClick={() => setActivePreview(tab.id)}
                className={`px-3.5 py-2 rounded-lg text-xs font-medium border transition-colors ${
                  activePreview === tab.id
                    ? "bg-[#3B3124] border-[#3B3124] text-[#F9F5EA]"
                    : "bg-[#F9F5EA] border-[#CBB79B] text-[#5C4F3E] hover:bg-[#E8DBC6] hover:text-[#1E1F21]"
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>
        </div>

        {activePreview === "CHAT" && (
          <div className="grid lg:grid-cols-12 gap-6 items-center">
            <div className="lg:col-span-5 space-y-3">
              <span className="font-mono text-xs px-2.5 py-1 rounded bg-[#E8DBC6] text-[#3B3124] border border-[#CBB79B]">
                No rigid forms • 1 question at a time
              </span>
              <h3 className="font-display text-xl font-semibold text-[#1E1F21]">
                AI Discovery Chat that never guesses your stream
              </h3>
              <p className="text-sm text-[#5C4F3E] leading-relaxed">
                Whether you are in Class 10, B.Tech CSE, MBA Marketing, or Law—select multiple options at once, type in your language, or edit any earlier reply to branch your entire plan automatically.
              </p>
            </div>
            <div className="lg:col-span-7 p-5 rounded-xl bg-[#F9F5EA] border border-[#CBB79B] space-y-3 text-xs">
              <div className="flex items-start gap-2.5">
                <div className="w-7 h-7 rounded-lg bg-[#FDFBF6] border border-[#CBB79B] flex items-center justify-center shrink-0">
                  <Bot className="w-4 h-4 text-[#3B3124]" />
                </div>
                <div className="p-3 rounded-xl bg-[#FDFBF6] border border-[#CBB79B]/70 text-[#1E1F21]">
                  Which areas are you curious about exploring? You can select more than one.
                </div>
              </div>
              <div className="flex flex-wrap gap-2 pl-9">
                <span className="px-3 py-1.5 rounded-lg bg-[#E8DBC6] border border-[#3B3124] text-[#1E1F21] font-medium">
                  ✓ Software Engineering
                </span>
                <span className="px-3 py-1.5 rounded-lg bg-[#E8DBC6] border border-[#3B3124] text-[#1E1F21] font-medium">
                  ✓ AI / ML Engineering
                </span>
                <span className="px-3 py-1.5 rounded-lg bg-[#FDFBF6] border border-[#CBB79B] text-[#5C4F3E]">
                  Digital Marketing &amp; SEO
                </span>
              </div>
              <div className="flex justify-end">
                <div className="px-3.5 py-2.5 rounded-xl bg-[#3B3124] text-[#F9F5EA]">
                  Selected: Software Engineering + AI/ML (Editable anytime)
                </div>
              </div>
            </div>
          </div>
        )}

        {activePreview === "STUDY" && (
          <div className="grid lg:grid-cols-12 gap-6 items-center">
            <div className="lg:col-span-5 space-y-3">
              <span className="font-mono text-xs px-2.5 py-1 rounded bg-[#E8DBC6] text-[#3B3124] border border-[#CBB79B]">
                Level 0 → Mastery Route
              </span>
              <h3 className="font-display text-xl font-semibold text-[#1E1F21]">
                Curated Lectures + Structured Study Notes
              </h3>
              <p className="text-sm text-[#5C4F3E] leading-relaxed">
                Start at Level 0 with a 30/90/180-day plan tailored to your daily hours. Watch audited YouTube lectures with anti-skip progress tracking and read concise AI study guides before testing.
              </p>
            </div>
            <div className="lg:col-span-7 p-5 rounded-xl bg-[#F9F5EA] border border-[#CBB79B] space-y-4">
              <div className="flex items-center justify-between text-xs font-mono text-[#3B3124]">
                <span className="px-2.5 py-1 rounded bg-[#3B3124] text-[#F9F5EA]">LVL 2 • 225 XP</span>
                <span>2/5 Stages Mastered</span>
              </div>
              <div className="h-2 rounded-full bg-[#E8DBC6] overflow-hidden">
                <div className="h-full w-2/5 bg-[#3B3124] rounded-full" />
              </div>
              <div className="grid sm:grid-cols-2 gap-3 text-xs">
                <div className="p-3.5 rounded-xl bg-[#FDFBF6] border border-[#3B3124] space-y-2">
                  <div className="font-mono text-[#2F5E41]">Stage 2 • Active</div>
                  <div className="font-medium text-[#1E1F21]">Arrays &amp; Sliding Window</div>
                  <span className="inline-flex items-center gap-1 text-[#3B3124] font-medium">
                    <PlayCircle className="w-3.5 h-3.5" /> Video + Study Notes ready
                  </span>
                </div>
                <div className="p-3.5 rounded-xl bg-[#FDFBF6] border border-[#CBB79B] space-y-2">
                  <div className="font-mono text-[#857561]">Stage 3 • Upcoming</div>
                  <div className="font-medium text-[#1E1F21]">SQL Joins &amp; Indexing</div>
                  <span className="inline-flex items-center gap-1 text-[#5C4F3E]">
                    <BookOpen className="w-3.5 h-3.5" /> Unlocks next milestone
                  </span>
                </div>
              </div>
            </div>
          </div>
        )}

        {activePreview === "VERIFY" && (
          <div className="grid lg:grid-cols-12 gap-6 items-center">
            <div className="lg:col-span-5 space-y-3">
              <span className="font-mono text-xs px-2.5 py-1 rounded bg-[#E8DBC6] text-[#3B3124] border border-[#CBB79B]">
                Zero Copy-Paste
              </span>
              <h3 className="font-display text-xl font-semibold text-[#1E1F21]">
                Coding CLI for Tech • Live Feynman Cross-Exam for Non-Tech
              </h3>
              <p className="text-sm text-[#5C4F3E] leading-relaxed">
                Technical skills run in a paste-blocked sandbox against hidden edge tests. Marketing, Law, Finance, and School subjects trigger Stage 2 Live Feynman Cross-Examination to verify real understanding.
              </p>
            </div>
            <div className="lg:col-span-7 p-5 rounded-xl bg-[#1E1F21] text-[#F9F5EA] border border-[#3B3124] space-y-3 text-xs font-mono">
              <div className="flex items-center justify-between text-[#CBB79B] border-b border-[#F9F5EA]/15 pb-2">
                <span className="flex items-center gap-1.5">
                  <Terminal className="w-3.5 h-3.5" /> CLI Sandbox • Paste Disabled
                </span>
                <span>Tabs: 0 • Pastes: 0</span>
              </div>
              <div className="text-[#E8DBC6]">
                {`def max_subarray_sum(nums, k):`}
                <br />
                {`    win_sum = sum(nums[:k]) ...`}
              </div>
              <div className="p-3 rounded-lg bg-[#FDFBF6] text-[#1E1F21] font-sans">
                <strong className="font-medium">Explain Your Logic (Hinglish / English / Any Language):</strong>{" "}
                &ldquo;Window slide karte waqt left element minus aur right add karne se O(n*k) se O(n) ho jaata hai.&rdquo;
              </div>
            </div>
          </div>
        )}

        {activePreview === "SCORE" && (
          <div className="grid lg:grid-cols-12 gap-6 items-center">
            <div className="lg:col-span-5 space-y-3">
              <span className="font-mono text-xs px-2.5 py-1 rounded bg-[#E8DBC6] text-[#3B3124] border border-[#CBB79B]">
                Radical Transparency
              </span>
              <h3 className="font-display text-xl font-semibold text-[#1E1F21]">
                Your Claimed Score Never Inflates Your Verified Score
              </h3>
              <p className="text-sm text-[#5C4F3E] leading-relaxed">
                Even if a resume claims 90% readiness, <strong className="font-semibold text-[#1E1F21]">theAIScore</strong> starts strictly at 0% and climbs only from passed tests, concept mastery, and daily consistency.
              </p>
            </div>
            <div className="lg:col-span-7 grid sm:grid-cols-2 gap-4 text-xs">
              <div className="p-4 rounded-xl bg-[#F9F5EA] border border-[#CBB79B] space-y-2">
                <div className="text-[#8C5A1E] font-mono">Self-Reported Baseline</div>
                <div className="text-3xl font-mono font-medium text-[#8C5A1E]">72%</div>
                <div className="text-[#5C4F3E]">Built from resume &amp; 1–5★ confidence ratings. Never trusted alone.</div>
              </div>
              <div className="p-4 rounded-xl bg-[#FDFBF6] border border-[#2F5E41]/40 space-y-2">
                <div className="text-[#2F5E41] font-mono">Verified Evidence (theAIScore)</div>
                <div className="text-3xl font-mono font-medium text-[#1E1F21]">81.4%</div>
                <div className="text-[#5C4F3E]">Backed by anti-cheat scorecards, logic defense &amp; daily check-ins.</div>
              </div>
            </div>
          </div>
        )}
      </section>

      {/* Section 3: Four-Column Ruled Ledger Index */}
      <section className="border-t border-[#CBB79B]/55 pt-8 grid sm:grid-cols-2 lg:grid-cols-4 gap-6">
        {pillars.map((p) => (
          <div key={p.num} className="space-y-2">
            <span className="font-mono text-xs text-[#3B3124] tabular-nums">{p.num}</span>
            <h3 className="font-display font-medium text-[#1E1F21] text-base">{p.title}</h3>
            <p className="text-xs sm:text-sm text-[#5C4F3E] leading-relaxed">{p.desc}</p>
          </div>
        ))}
      </section>

      {/* Section 4: Dedicated Ecosystem Portals (Individuals, Campuses, Companies) */}
      <section className="space-y-6 border-t border-[#CBB79B]/55 pt-10">
        <div className="space-y-1">
          <span className="font-mono text-xs text-[#8C5A1E]">One score engine • Three dedicated portals</span>
          <h2 className="font-display text-2xl sm:text-3xl font-semibold text-[#1E1F21]">
            Built for learners, campuses, and hiring teams
          </h2>
        </div>

        <div className="grid md:grid-cols-3 gap-6">
          <div className="surface-card rounded-2xl p-6 border border-[#CBB79B] flex flex-col justify-between gap-5">
            <div className="space-y-3">
              <div className="w-10 h-10 rounded-lg bg-[#E8DBC6] border border-[#CBB79B] flex items-center justify-center text-[#3B3124]">
                <Users className="w-5 h-5" strokeWidth={1.5} />
              </div>
              <h3 className="font-display text-xl font-semibold text-[#1E1F21]">For Individuals</h3>
              <p className="text-sm text-[#5C4F3E] leading-relaxed">
                Get an honest baseline, a customized 30–180 day study track, mock tests, and a verified <strong className="font-medium text-[#1E1F21]">theAIScore</strong> dossier across any career or stream.
              </p>
            </div>
            <Link
              to="/auth"
              className="h-10 px-4 rounded-lg bg-[#3B3124] hover:bg-[#1E1F21] text-xs font-medium text-[#F9F5EA] flex items-center justify-center gap-1.5 transition-colors"
            >
              <span>Start free as learner</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>

          <div className="surface-card rounded-2xl p-6 border border-[#CBB79B] flex flex-col justify-between gap-5">
            <div className="space-y-3">
              <div className="w-10 h-10 rounded-lg bg-[#E8DBC6] border border-[#CBB79B] flex items-center justify-center text-[#3B3124]">
                <Building2 className="w-5 h-5" strokeWidth={1.5} />
              </div>
              <h3 className="font-display text-xl font-semibold text-[#1E1F21]">For Colleges &amp; Schools</h3>
              <p className="text-sm text-[#5C4F3E] leading-relaxed">
                Bulk-onboard 10,000 students via CSV, track 3rd/4th year placements by Department/Section—or Class 10–12 boards safely isolated from recruiters.
              </p>
            </div>
            <Link
              to="/campus"
              className="h-10 px-4 rounded-lg border border-[#CBB79B] bg-[#FDFBF6] hover:bg-[#E8DBC6] text-xs font-medium text-[#3B3124] hover:text-[#1E1F21] flex items-center justify-center gap-1.5 transition-colors"
            >
              <span>Explore Campus &amp; School page</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>

          <div className="surface-card rounded-2xl p-6 border border-[#CBB79B] flex flex-col justify-between gap-5">
            <div className="space-y-3">
              <div className="w-10 h-10 rounded-lg bg-[#E8DBC6] border border-[#CBB79B] flex items-center justify-center text-[#3B3124]">
                <Briefcase className="w-5 h-5" strokeWidth={1.5} />
              </div>
              <h3 className="font-display text-xl font-semibold text-[#1E1F21]">For Companies Hiring</h3>
              <p className="text-sm text-[#5C4F3E] leading-relaxed">
                Paste a JD (e.g. Data Engineer in Jaipur, 2–3 yrs) and export a live spreadsheet of opt-in candidates ranked by verified subtopic proof and low copy risk.
              </p>
            </div>
            <Link
              to="/hire"
              className="h-10 px-4 rounded-lg border border-[#CBB79B] bg-[#FDFBF6] hover:bg-[#E8DBC6] text-xs font-medium text-[#3B3124] hover:text-[#1E1F21] flex items-center justify-center gap-1.5 transition-colors"
            >
              <span>Try JD-to-Sheet simulator</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>
        </div>
      </section>

      {/* Section 5: Crisp FAQ + Privacy Assurance */}
      <section className="surface-card rounded-2xl p-6 sm:p-8 border border-[#CBB79B] flex flex-col md:flex-row md:items-center justify-between gap-6">
        <div className="space-y-2 max-w-2xl">
          <div className="flex items-center gap-2 text-xs font-mono text-[#2F5E41]">
            <ShieldCheck className="w-4 h-4" /> Honest verification guarantee
          </div>
          <h2 className="font-display text-xl font-semibold text-[#1E1F21]">
            Works for Coding, Marketing, Law, Commerce, and School Boards
          </h2>
          <p className="text-sm text-[#5C4F3E] leading-relaxed">
            Explain reasoning in any of 180+ languages, study verified lectures, and prove your skill without copy-paste shortcuts. Ready to compute your baseline?
          </p>
        </div>
        <Link
          to={user ? user.portal_route || user.resume_route || "/onboarding" : "/auth"}
          className="h-11 px-6 rounded-lg bg-[#3B3124] hover:bg-[#1E1F21] text-sm font-medium text-[#F9F5EA] flex items-center justify-center gap-2 shrink-0 transition-colors"
        >
          <span>
            {user?.role === "INSTITUTION_ADMIN" || user?.role === "RECRUITER" ? "Open workspace" : "Get started now"}
          </span>
          <ArrowRight className="w-4 h-4" />
        </Link>
      </section>
    </div>
  );
}

const STAGE_RANK: Record<string, number> = {
  ONBOARDING: 0,
  DISCOVERY: 1,
  REFINE: 2,
  DASHBOARD: 3,
};

function Protected({
  children,
  minStage,
  allowedRoles,
}: {
  children: React.ReactNode;
  minStage?: "ONBOARDING" | "DISCOVERY" | "REFINE" | "DASHBOARD";
  allowedRoles?: string[];
}) {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="flex items-center justify-center py-20 text-sm text-[#5C4F3E]">
        Loading workspace...
      </div>
    );
  }
  if (!user) return <Navigate to="/auth" replace />;

  if (allowedRoles && !allowedRoles.includes(user.role)) {
    return <Navigate to={user.portal_route || "/"} replace />;
  }

  if (minStage && (user.role === "INSTITUTION_ADMIN" || user.role === "RECRUITER")) {
    return <Navigate to={user.portal_route || "/"} replace />;
  }

  const curStage =
    user.journey_stage ||
    ((user.onboarding_path && user.onboarding_path !== "UNSET") || user.is_profile_confirmed
      ? "DISCOVERY"
      : "ONBOARDING");
  if (minStage && (STAGE_RANK[curStage] ?? 0) < STAGE_RANK[minStage]) {
    return <Navigate to={user.resume_route || "/onboarding"} replace />;
  }
  return <>{children}</>;
}

export function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Layout>
          <Routes>
            <Route path="/" element={<HomePage />} />
            <Route path="/campus" element={<CampusLandingPage />} />
            <Route path="/hire" element={<CompanyHiringPage />} />
            <Route path="/auth" element={<AuthPage />} />
            <Route path="/campus/dashboard" element={<Protected allowedRoles={["INSTITUTION_ADMIN", "ADMIN"]}><CampusDashboardPage /></Protected>} />
            <Route path="/school/dashboard" element={<Protected allowedRoles={["INSTITUTION_ADMIN", "ADMIN"]}><CampusDashboardPage /></Protected>} />
            <Route path="/company/dashboard" element={<Protected allowedRoles={["RECRUITER", "ADMIN"]}><CompanyDashboardPage /></Protected>} />
            <Route path="/onboarding" element={<Protected><OnboardingPage /></Protected>} />
            <Route path="/discovery" element={<Protected minStage="DISCOVERY"><ChatDiscoveryPage /></Protected>} />
            <Route path="/profile/review" element={<Protected minStage="DISCOVERY"><ProfileReviewPage /></Protected>} />
            <Route path="/refine" element={<Protected minStage="REFINE"><ConceptRefinePage /></Protected>} />
            <Route path="/dashboard" element={<Protected minStage="DASHBOARD"><DashboardPage /></Protected>} />
            <Route path="/plan" element={<Protected minStage="DASHBOARD"><PlanAndMocksPage /></Protected>} />
            <Route path="/verify" element={<Protected minStage="DASHBOARD"><VerificationCLIPage /></Protected>} />
            <Route path="/privacy" element={<Protected><PrivacyPage /></Protected>} />
            <Route path="/admin/knowledge" element={<Protected><AdminKnowledgePage /></Protected>} />
          </Routes>
        </Layout>
      </BrowserRouter>
    </AuthProvider>
  );
}

export default App;
