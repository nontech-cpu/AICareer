import React from "react";
import { BrowserRouter, Link, Navigate, Route, Routes } from "react-router-dom";
import { ArrowRight, CheckCircle2, Lock, Mail } from "lucide-react";
import { Layout } from "./components/Layout";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { AdminKnowledgePage } from "./pages/AdminKnowledgePage";
import { AuthPage } from "./pages/AuthPage";
import { ChatDiscoveryPage } from "./pages/ChatDiscoveryPage";
import { ConceptRefinePage } from "./pages/ConceptRefinePage";
import { DashboardPage } from "./pages/DashboardPage";
import { OnboardingPage } from "./pages/OnboardingPage";
import { PlanAndMocksPage } from "./pages/PlanAndMocksPage";
import { PrivacyPage } from "./pages/PrivacyPage";
import { ProfileReviewPage } from "./pages/ProfileReviewPage";
import { VerificationCLIPage } from "./pages/VerificationCLIPage";

function HomePage() {
  const { user } = useAuth();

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

  return (
    <div className="space-y-12 pb-8 animate-fade-up">
      {/* Asymmetric Editorial Split Hero */}
      <section className="grid lg:grid-cols-12 gap-8 lg:gap-12 items-center pt-4 lg:pt-8">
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

          <div className="flex flex-wrap items-center gap-4 pt-2">
            <Link
              to={user ? user.resume_route || "/onboarding" : "/auth"}
              className="h-11 px-6 rounded-lg bg-[#3B3124] hover:bg-[#1E1F21] font-medium text-sm text-[#F9F5EA] flex items-center gap-2 transition-colors duration-150 shadow-sm"
            >
              <Mail className="w-4 h-4" strokeWidth={1.5} />
              <span>
                {user
                  ? user.journey_stage === "DASHBOARD"
                    ? "Open dossier dashboard"
                    : "Resume step-by-step setup"
                  : "Continue with email OTP"}
              </span>
              <ArrowRight className="w-4 h-4" strokeWidth={1.5} />
            </Link>
          </div>

          <div className="flex flex-wrap items-center gap-6 pt-2 text-xs text-[#857561]">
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

      {/* Four-Column Ruled Ledger Index */}
      <section className="border-t border-[#CBB79B]/55 pt-8 grid sm:grid-cols-2 lg:grid-cols-4 gap-6">
        {pillars.map((p) => (
          <div key={p.num} className="space-y-2">
            <span className="font-mono text-xs text-[#3B3124] tabular-nums">{p.num}</span>
            <h3 className="font-display font-medium text-[#1E1F21] text-base">{p.title}</h3>
            <p className="text-xs sm:text-sm text-[#5C4F3E] leading-relaxed">{p.desc}</p>
          </div>
        ))}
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
}: {
  children: React.ReactNode;
  minStage?: "ONBOARDING" | "DISCOVERY" | "REFINE" | "DASHBOARD";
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
            <Route path="/auth" element={<AuthPage />} />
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
