import React from "react";
import { Link, useLocation } from "react-router-dom";
import {
  BookOpen,
  Briefcase,
  Building2,
  Compass,
  LayoutDashboard,
  LogOut,
  ShieldCheck,
  Star,
  Terminal,
  UserCheck,
  Users,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";

export function Layout({ children }: { children: React.ReactNode }) {
  const { user, logout, t } = useAuth();
  const loc = useLocation();

  const stageRank: Record<string, number> = {
    ONBOARDING: 0,
    DISCOVERY: 1,
    REFINE: 2,
    DASHBOARD: 3,
  };
  const inferredStage =
    user?.journey_stage ||
    (user && ((user.onboarding_path && user.onboarding_path !== "UNSET") || user.is_profile_confirmed)
      ? "DISCOVERY"
      : "ONBOARDING");
  const curRank = user ? stageRank[inferredStage] ?? 0 : 0;

  const publicNavItems = [
    { to: "/", label: "For Learners", icon: Users, exact: true },
    { to: "/campus", label: "Colleges & Schools", icon: Building2, exact: false },
    { to: "/hire", label: "For Companies", icon: Briefcase, exact: false },
  ];

  const navItems =
    user?.role === "INSTITUTION_ADMIN"
      ? [
          {
            to: user.institution_type === "SCHOOL" ? "/school/dashboard" : "/campus/dashboard",
            label: user.institution_type === "SCHOOL" ? "School Analytics" : "Campus Analytics",
            icon: Building2,
          },
          { to: "/privacy", label: t("navPrivacy") === "navPrivacy" ? "Privacy" : t("navPrivacy"), icon: ShieldCheck },
        ]
      : user?.role === "RECRUITER"
        ? [
            { to: "/company/dashboard", label: "Talent Matching", icon: Briefcase },
            { to: "/privacy", label: t("navPrivacy") === "navPrivacy" ? "Privacy" : t("navPrivacy"), icon: ShieldCheck },
          ]
        : [
            ...(curRank === 0 ? [{ to: "/onboarding", label: "Onboarding", icon: BookOpen }] : []),
            ...(curRank >= 1
              ? [{ to: "/discovery", label: t("navDiscovery") === "navDiscovery" ? "AI Chat" : t("navDiscovery"), icon: UserCheck }]
              : []),
            ...(curRank >= 2
              ? [{ to: "/refine", label: t("navRefine") === "navRefine" ? "1–5★ Refine" : t("navRefine"), icon: Star }]
              : []),
            ...(curRank >= 3
              ? [
                  { to: "/dashboard", label: t("navDashboard") === "navDashboard" ? "Dashboard" : t("navDashboard"), icon: LayoutDashboard },
                  { to: "/plan", label: t("navPlan") === "navPlan" ? "Plan & Action" : t("navPlan"), icon: Compass },
                  {
                    to: "/verify",
                    label: user?.has_coding_skills ? "Coding CLI" : "Practice & Verify",
                    icon: user?.has_coding_skills ? Terminal : BookOpen,
                  },
                ]
              : []),
            { to: "/privacy", label: t("navPrivacy") === "navPrivacy" ? "Privacy" : t("navPrivacy"), icon: ShieldCheck },
          ];

  return (
    <div className="min-h-screen flex flex-col bg-[#F9F5EA] text-[#1E1F21]">
      <header className="sticky top-0 z-40 border-b border-[#CBB79B]/55 bg-[#FDFBF6]/95 backdrop-blur-md">
        <div className="max-w-7xl mx-auto px-4 sm:px-8 h-16 flex items-center justify-between gap-4">
          <Link to="/" className="flex items-center gap-2.5 shrink-0 group">
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <rect x="2" y="3" width="20" height="18" rx="4" stroke="#3B3124" strokeWidth="1.5" />
              <line x1="6" y1="9" x2="14" y2="9" stroke="#CBB79B" strokeWidth="2" strokeLinecap="round" />
              <line x1="6" y1="15" x2="18" y2="15" stroke="#3B3124" strokeWidth="2" strokeLinecap="round" />
            </svg>
            <div className="leading-tight">
              <span className="font-display font-semibold text-base text-[#1E1F21] block group-hover:text-[#3B3124] transition-colors">
                {t("appTitle")}
              </span>
              <span className="text-[11px] text-[#857561] hidden sm:block">
                Verified learning dossier
              </span>
            </div>
          </Link>

          {user ? (
            <nav className="hidden lg:flex items-center gap-1">
              {navItems.map((item) => {
                const Icon = item.icon;
                const active = loc.pathname.startsWith(item.to);
                return (
                  <Link
                    key={item.to}
                    to={item.to}
                    className={`h-9 px-3 rounded-lg text-[13px] font-medium flex items-center gap-2 whitespace-nowrap transition-colors duration-150 ${
                      active
                        ? "bg-[#E8DBC6] text-[#1E1F21] border border-[#CBB79B]"
                        : "text-[#5C4F3E] hover:text-[#1E1F21] hover:bg-[#E8DBC6]/70 border border-transparent hover:border-[#CBB79B]/60"
                    }`}
                  >
                    <Icon className="w-4 h-4 shrink-0 text-[#5C4F3E]" strokeWidth={1.5} />
                    <span>{item.label}</span>
                  </Link>
                );
              })}
              {user.role === "ADMIN" && (
                <Link
                  to="/admin/knowledge"
                  className={`h-9 px-3 rounded-lg text-[13px] font-medium whitespace-nowrap flex items-center transition-colors duration-150 ${
                    loc.pathname.startsWith("/admin")
                      ? "bg-[#E8DBC6] text-[#1E1F21] border border-[#CBB79B]"
                      : "text-[#8C5A1E] hover:bg-[#E8DBC6]/70 hover:text-[#1E1F21]"
                  }`}
                >
                  Admin registry
                </Link>
              )}
            </nav>
          ) : (
            <nav className="hidden md:flex items-center gap-1">
              {publicNavItems.map((item) => {
                const Icon = item.icon;
                const active = item.exact ? loc.pathname === item.to : loc.pathname.startsWith(item.to);
                return (
                  <Link
                    key={item.to}
                    to={item.to}
                    className={`h-9 px-3.5 rounded-lg text-[13px] font-medium flex items-center gap-2 whitespace-nowrap transition-colors duration-150 ${
                      active
                        ? "bg-[#E8DBC6] text-[#1E1F21] border border-[#CBB79B]"
                        : "text-[#5C4F3E] hover:text-[#1E1F21] hover:bg-[#E8DBC6]/70 border border-transparent hover:border-[#CBB79B]/60"
                    }`}
                  >
                    <Icon className="w-4 h-4 shrink-0 text-[#5C4F3E]" strokeWidth={1.5} />
                    <span>{item.label}</span>
                  </Link>
                );
              })}
            </nav>
          )}

          <div className="flex items-center gap-3 text-sm shrink-0">
            {user ? (
              <>
                <div className="hidden sm:flex items-center gap-2 px-3 h-8 rounded-lg bg-[#E8DBC6]/75 border border-[#CBB79B]/70">
                  <span className="w-1.5 h-1.5 rounded-full bg-[#3B3124]" />
                  <span className="text-xs font-medium text-[#1E1F21] max-w-[140px] truncate">
                    {user.full_name || user.email}
                  </span>
                  <span className="text-[11px] font-mono uppercase text-[#5C4F3E] tabular-nums">
                    {user.preferred_language}
                  </span>
                </div>
                <button
                  onClick={logout}
                  className="h-8 px-3 rounded-lg border border-[#CBB79B] bg-[#FDFBF6] text-xs font-medium text-[#5C4F3E] hover:bg-[#E8DBC6] hover:text-[#1E1F21] flex items-center gap-1.5 transition-colors duration-150"
                >
                  <LogOut className="w-3.5 h-3.5" strokeWidth={1.5} />
                  <span className="hidden sm:inline">Sign out</span>
                </button>
              </>
            ) : (
              <Link
                to="/auth"
                className="h-9 px-4 rounded-lg bg-[#3B3124] hover:bg-[#1E1F21] text-xs font-medium text-[#F9F5EA] flex items-center transition-colors duration-150 shadow-sm"
              >
                Sign in with email OTP
              </Link>
            )}
          </div>
        </div>

        {user ? (
          <div className="lg:hidden border-t border-[#CBB79B]/50 px-4 py-2 flex items-center gap-1.5 overflow-x-auto bg-[#F9F5EA]">
            {navItems.map((item) => {
              const Icon = item.icon;
              const active = loc.pathname.startsWith(item.to);
              return (
                <Link
                  key={item.to}
                  to={item.to}
                  className={`h-8 px-3 rounded-lg text-xs flex items-center gap-1.5 whitespace-nowrap transition-colors ${
                    active
                      ? "bg-[#E8DBC6] text-[#1E1F21] font-medium border border-[#CBB79B]"
                      : "text-[#5C4F3E] hover:bg-[#E8DBC6]/60 hover:text-[#1E1F21]"
                  }`}
                >
                  <Icon className="w-3.5 h-3.5" strokeWidth={1.5} />
                  {item.label}
                </Link>
              );
            })}
          </div>
        ) : (
          <div className="md:hidden border-t border-[#CBB79B]/50 px-4 py-2 flex items-center gap-1.5 overflow-x-auto bg-[#F9F5EA]">
            {publicNavItems.map((item) => {
              const Icon = item.icon;
              const active = item.exact ? loc.pathname === item.to : loc.pathname.startsWith(item.to);
              return (
                <Link
                  key={item.to}
                  to={item.to}
                  className={`h-8 px-3 rounded-lg text-xs flex items-center gap-1.5 whitespace-nowrap transition-colors ${
                    active
                      ? "bg-[#E8DBC6] text-[#1E1F21] font-medium border border-[#CBB79B]"
                      : "text-[#5C4F3E] hover:bg-[#E8DBC6]/60 hover:text-[#1E1F21]"
                  }`}
                >
                  <Icon className="w-3.5 h-3.5" strokeWidth={1.5} />
                  {item.label}
                </Link>
              );
            })}
          </div>
        )}
      </header>

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-8 py-8">{children}</main>

      <footer className="border-t border-[#CBB79B]/55 py-6 text-center text-xs text-[#857561]">
        <div className="max-w-7xl mx-auto px-4 sm:px-8 flex flex-col sm:flex-row items-center justify-between gap-2">
          <span>AI Career Platform • Self-reported baselines separated from verified mastery</span>
          <span className="font-mono text-[11px] tabular-nums">Deterministic Scoring • Copy-Protected Verification</span>
        </div>
      </footer>
    </div>
  );
}
