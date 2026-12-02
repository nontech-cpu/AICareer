import React, { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import {
  ArrowRight,
  Briefcase,
  Building2,
  CheckCircle2,
  ChevronDown,
  Eye,
  EyeOff,
  Globe2,
  GraduationCap,
  KeyRound,
  Mail,
  Search,
  ShieldCheck,
  Users,
} from "lucide-react";
import { apiFetch, setTokens } from "../api/client";
import { CreativeLoader } from "../components/CreativeLoader";
import { useAuth } from "../context/AuthContext";

interface PrefLang {
  code: string;
  label: string;
  native_label: string;
}

type AuthRoleTab = "LEARNER" | "CAMPUS" | "COMPANY";

function getDisplayNativeLabel(lang: PrefLang): string {
  if (lang.native_label && lang.native_label !== lang.label) return lang.native_label;
  try {
    const dn = new Intl.DisplayNames([lang.code], { type: "language" });
    return dn.of(lang.code) || lang.label;
  } catch {
    return lang.label;
  }
}

export function AuthPage() {
  const { refreshUser, t } = useAuth();
  const nav = useNavigate();
  const [params] = useSearchParams();

  const initialRole: AuthRoleTab =
    params.get("role") === "campus"
      ? "CAMPUS"
      : params.get("role") === "company"
        ? "COMPANY"
        : "LEARNER";

  const [roleTab, setRoleTab] = useState<AuthRoleTab>(initialRole);
  const [learnerMode, setLearnerMode] = useState<"OTP" | "PASSWORD">("OTP");
  const [orgAuthMode, setOrgAuthMode] = useState<"LOGIN" | "REGISTER">("LOGIN");
  const [step, setStep] = useState<"REQUEST" | "VERIFY">("REQUEST");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [otpCode, setOtpCode] = useState("");
  const [fullName, setFullName] = useState("");
  const [phone, setPhone] = useState("");
  const [prefLang, setPrefLang] = useState("en");
  const [langs, setLangs] = useState<PrefLang[]>([]);
  const [langSearch, setLangSearch] = useState("");
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const [devPreviewOtp, setDevPreviewOtp] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  // Organization registration & login fields (Campus / School / Company)
  const [institutionType, setInstitutionType] = useState<"COLLEGE" | "SCHOOL">("COLLEGE");
  const [orgName, setOrgName] = useState("");
  const [orgCity, setOrgCity] = useState("");
  const [orgIndustry, setOrgIndustry] = useState("");
  const [hiringMode, setHiringMode] = useState<"TPO_ROUTED_HIRING" | "PRIVATE_ONLY" | "OPEN_DIRECT_AFTER_GRADUATION">("TPO_ROUTED_HIRING");
  const [orgAdminName, setOrgAdminName] = useState("");
  const [orgEmailInput, setOrgEmailInput] = useState("");
  const [orgPasswordInput, setOrgPasswordInput] = useState("");

  useEffect(() => {
    apiFetch<{ preferred_languages: PrefLang[]; default_preferred_language: string }>("/auth/preferences")
      .then((res) => {
        setLangs(res.preferred_languages);
        setPrefLang(res.default_preferred_language || "en");
      })
      .catch(() => {});
  }, []);

  const enrichedLangs = useMemo(
    () =>
      langs.map((l) => ({
        ...l,
        displayNative: getDisplayNativeLabel(l),
      })),
    [langs]
  );

  const filteredLangs = useMemo(() => {
    const q = langSearch.trim().toLowerCase();
    if (!q) return enrichedLangs;
    return enrichedLangs.filter(
      (l) =>
        l.label.toLowerCase().includes(q) ||
        l.displayNative.toLowerCase().includes(q) ||
        l.code.toLowerCase().includes(q)
    );
  }, [enrichedLangs, langSearch]);

  const selectedLangObj = enrichedLangs.find((l) => l.code === prefLang);

  const handleRequestOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const res = await apiFetch<{ message: string; dev_preview_otp?: string }>("/auth/otp/request", {
        method: "POST",
        body: JSON.stringify({ email }),
      });
      setDevPreviewOtp(res.dev_preview_otp || null);
      setStep("VERIFY");
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const handleVerify = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const res = await apiFetch<{
        access_token: string;
        refresh_token: string;
        is_new_user?: boolean;
        user: {
          onboarding_path?: string;
          is_profile_confirmed?: boolean;
          resume_route?: string;
        };
      }>("/auth/otp/verify", {
        method: "POST",
        body: JSON.stringify({
          email,
          otp_code: otpCode,
          full_name: fullName || undefined,
          phone: phone || undefined,
          preferred_language: prefLang,
        }),
      });
      setTokens(res.access_token, res.refresh_token);
      await refreshUser();
      const nextRoute =
        res.user.resume_route ||
        ((res.user.onboarding_path && res.user.onboarding_path !== "UNSET") || res.user.is_profile_confirmed
          ? "/discovery"
          : "/onboarding");
      nav(nextRoute);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const handleLearnerPasswordLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const res = await apiFetch<{
        access_token: string;
        refresh_token: string;
        user: { portal_route?: string; resume_route?: string };
      }>("/auth/password/login", {
        method: "POST",
        body: JSON.stringify({ email: email.trim(), password: password.trim() }),
      });
      setTokens(res.access_token, res.refresh_token);
      const me = await refreshUser();
      nav(me?.portal_route || res.user.portal_route || me?.resume_route || res.user.resume_route || "/onboarding");
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const handleOrgSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      if (orgAuthMode === "LOGIN") {
        const res = await apiFetch<{
          access_token: string;
          refresh_token: string;
          user: { portal_route?: string; role?: string };
        }>("/auth/password/login", {
          method: "POST",
          body: JSON.stringify({ email: orgEmailInput.trim(), password: orgPasswordInput.trim() }),
        });
        setTokens(res.access_token, res.refresh_token);
        const me = await refreshUser();
        nav(
          me?.portal_route ||
            res.user.portal_route ||
            (roleTab === "CAMPUS" ? "/campus/dashboard" : "/company/dashboard")
        );
      } else if (roleTab === "CAMPUS") {
        const res = await apiFetch<{
          access_token: string;
          refresh_token: string;
          user: { portal_route?: string };
        }>("/auth/institution/register", {
          method: "POST",
          body: JSON.stringify({
            institution_type: institutionType,
            institution_name: orgName,
            city: orgCity,
            full_name: orgAdminName,
            email: orgEmailInput,
            password: orgPasswordInput,
            campus_hiring_mode: institutionType === "SCHOOL" ? "PRIVATE_ONLY" : hiringMode,
          }),
        });
        setTokens(res.access_token, res.refresh_token);
        const me = await refreshUser();
        nav(me?.portal_route || res.user.portal_route || (institutionType === "SCHOOL" ? "/school/dashboard" : "/campus/dashboard"));
      } else {
        const res = await apiFetch<{
          access_token: string;
          refresh_token: string;
          user: { portal_route?: string };
        }>("/auth/company/register", {
          method: "POST",
          body: JSON.stringify({
            company_name: orgName,
            city: orgCity,
            industry: orgIndustry,
            full_name: orgAdminName,
            email: orgEmailInput,
            password: orgPasswordInput,
          }),
        });
        setTokens(res.access_token, res.refresh_token);
        const me = await refreshUser();
        nav(me?.portal_route || res.user.portal_route || "/company/dashboard");
      }
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="max-w-5xl mx-auto mt-6 grid lg:grid-cols-12 gap-10 items-center animate-fade-up">
      <div className="lg:col-span-5 space-y-5">
        <div className="text-xs font-mono text-[#3B3124]">
          {roleTab === "LEARNER"
            ? "Email OTP verification"
            : roleTab === "CAMPUS"
              ? "Institution & Campus Portal"
              : "Recruiter & Company Portal"}
        </div>
        <h1 className="font-display font-semibold text-3xl sm:text-4xl text-[#1E1F21] leading-[1.14]">
          {roleTab === "LEARNER"
            ? "Build an evidence-backed career & study record"
            : roleTab === "CAMPUS"
              ? "Manage 10,000+ campus or school learners cleanly"
              : "Hire candidates ranked by verified skill proof"}
        </h1>
        <p className="text-sm text-[#5C4F3E] leading-relaxed">
          {roleTab === "LEARNER"
            ? "Select any language in the world for AI intake and logic defense while deterministic rubrics keep your verified score transparent."
            : roleTab === "CAMPUS"
              ? "Upload one CSV sheet from your ERP, track 3rd/4th year placement gaps by department & section, or keep Class 10–12 board tracking isolated."
              : "Sign in with your Company ID, paste your JD requirement document, and get verified candidate shortlists ranked by theAIScore."}
        </p>

        <div className="space-y-3 pt-3 border-t border-[#CBB79B]/55">
          {[
            "Resumable AI discovery across any academic or career field",
            "1–5 star concept calibration against unseen problems",
            "Paste-blocked studio with live Feynman cross-examination",
          ].map((line) => (
            <div key={line} className="flex items-start gap-2.5 text-xs sm:text-sm text-[#5C4F3E]">
              <CheckCircle2 className="w-4 h-4 text-[#3B3124] shrink-0 mt-0.5" strokeWidth={1.5} />
              <span>{line}</span>
            </div>
          ))}
        </div>
      </div>

      <div className="lg:col-span-7">
        <div className="surface-card rounded-2xl p-6 sm:p-8 space-y-6 border border-[#CBB79B]/60">
          {/* Clean 3-Portal Role Selector Tabs */}
          <div className="grid grid-cols-3 gap-1.5 p-1 rounded-xl bg-[#E8DBC6]/70 border border-[#CBB79B]">
            <button
              type="button"
              onClick={() => {
                setRoleTab("LEARNER");
                setError(null);
              }}
              className={`py-2 px-2.5 rounded-lg text-xs font-medium flex items-center justify-center gap-1.5 transition-colors ${
                roleTab === "LEARNER" ? "bg-[#3B3124] text-[#F9F5EA]" : "text-[#5C4F3E] hover:text-[#1E1F21]"
              }`}
            >
              <Users className="w-3.5 h-3.5" />
              <span>Learner</span>
            </button>
            <button
              type="button"
              onClick={() => {
                setRoleTab("CAMPUS");
                setError(null);
              }}
              className={`py-2 px-2.5 rounded-lg text-xs font-medium flex items-center justify-center gap-1.5 transition-colors ${
                roleTab === "CAMPUS" ? "bg-[#3B3124] text-[#F9F5EA]" : "text-[#5C4F3E] hover:text-[#1E1F21]"
              }`}
            >
              <Building2 className="w-3.5 h-3.5" />
              <span>College / School</span>
            </button>
            <button
              type="button"
              onClick={() => {
                setRoleTab("COMPANY");
                setError(null);
              }}
              className={`py-2 px-2.5 rounded-lg text-xs font-medium flex items-center justify-center gap-1.5 transition-colors ${
                roleTab === "COMPANY" ? "bg-[#3B3124] text-[#F9F5EA]" : "text-[#5C4F3E] hover:text-[#1E1F21]"
              }`}
            >
              <Briefcase className="w-3.5 h-3.5" />
              <span>Company</span>
            </button>
          </div>

          {roleTab === "LEARNER" ? (
            <>
              <div>
                <h2 className="font-display text-2xl font-semibold text-[#1E1F21]">{t("authTitle")}</h2>
                <p className="text-xs sm:text-sm text-[#5C4F3E] mt-1">{t("authSubtitle")}</p>
              </div>

              <div className="inline-flex rounded-lg border border-[#CBB79B] bg-[#F9F5EA] p-0.5 text-xs">
                <button
                  type="button"
                  onClick={() => {
                    setLearnerMode("OTP");
                    setError(null);
                  }}
                  className={`px-3 py-1.5 rounded-md font-medium transition-colors ${
                    learnerMode === "OTP" ? "bg-[#3B3124] text-[#F9F5EA]" : "text-[#5C4F3E] hover:text-[#1E1F21]"
                  }`}
                >
                  Email OTP
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setLearnerMode("PASSWORD");
                    setError(null);
                  }}
                  className={`px-3 py-1.5 rounded-md font-medium transition-colors ${
                    learnerMode === "PASSWORD" ? "bg-[#3B3124] text-[#F9F5EA]" : "text-[#5C4F3E] hover:text-[#1E1F21]"
                  }`}
                >
                  Campus / School Password
                </button>
              </div>

              {error && (
                <div className="p-3.5 rounded-lg bg-[#FEF2F2] border border-[#991B1B]/25 text-[#991B1B] text-xs leading-relaxed">
                  {error}
                </div>
              )}

              {learnerMode === "PASSWORD" ? (
                <form key="learner-pw-form" onSubmit={handleLearnerPasswordLogin} className="space-y-4">
                  <p className="text-xs text-[#5C4F3E]">
                    If your college or school uploaded your email via roster batch, sign in using the temporary or personal password sent to your inbox.
                  </p>
                  <div className="p-2.5 rounded-lg bg-[#E8DBC6]/50 border border-[#CBB79B]/70 flex flex-wrap items-center gap-2 text-[11px]">
                    <span className="text-[#5C4F3E] font-medium">Quick-fill seeded learner:</span>
                    <button
                      type="button"
                      onClick={() => {
                        setEmail("job.0001@demo1000.example.com");
                        setPassword("Student@123");
                        setError(null);
                      }}
                      className="px-2 py-1 rounded bg-[#FDFBF6] border border-[#CBB79B] text-[#1E1F21] hover:bg-[#E8DBC6]"
                    >
                      Job-Seeker
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setEmail("clg.0001@demo1000.example.com");
                        setPassword("Student@123");
                        setError(null);
                      }}
                      className="px-2 py-1 rounded bg-[#FDFBF6] border border-[#CBB79B] text-[#1E1F21] hover:bg-[#E8DBC6]"
                    >
                      College Student
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setEmail("sch.0001@demo1000.example.com");
                        setPassword("Student@123");
                        setError(null);
                      }}
                      className="px-2 py-1 rounded bg-[#FDFBF6] border border-[#CBB79B] text-[#1E1F21] hover:bg-[#E8DBC6]"
                    >
                      School Class 10/12
                    </button>
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-[#1E1F21] mb-1.5">Student email address</label>
                    <div className="relative">
                      <Mail className="w-4 h-4 text-[#857561] absolute left-3.5 top-3" strokeWidth={1.5} />
                      <input
                        type="email"
                        name="learner-pw-email"
                        autoComplete="off"
                        required
                        value={email}
                        onChange={(e) => {
                          setEmail(e.target.value);
                          if (error) setError(null);
                        }}
                        placeholder="student@college.edu"
                        className="w-full h-10 rounded-lg border border-[#CBB79B] bg-[#F9F5EA] pl-10 pr-4 text-sm text-[#1E1F21] focus:border-[#3B3124] focus:outline-none"
                      />
                    </div>
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-[#1E1F21] mb-1.5">Password</label>
                    <div className="relative">
                      <KeyRound className="w-4 h-4 text-[#857561] absolute left-3.5 top-3" strokeWidth={1.5} />
                      <input
                        type={showPassword ? "text" : "password"}
                        name="learner-pw-secret"
                        autoComplete="new-password"
                        required
                        value={password}
                        onChange={(e) => {
                          setPassword(e.target.value);
                          if (error) setError(null);
                        }}
                        placeholder="Password sent to your email"
                        className="w-full h-10 rounded-lg border border-[#CBB79B] bg-[#F9F5EA] pl-10 pr-10 text-sm text-[#1E1F21] focus:border-[#3B3124] focus:outline-none"
                      />
                      <button
                        type="button"
                        onClick={() => setShowPassword((v) => !v)}
                        aria-label={showPassword ? "Hide password" : "Show password"}
                        className="absolute right-2.5 top-2.5 text-[#857561] hover:text-[#1E1F21]"
                      >
                        {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                      </button>
                    </div>
                  </div>
                  <button
                    type="submit"
                    disabled={busy}
                    className="w-full h-11 rounded-lg bg-[#3B3124] hover:bg-[#1E1F21] font-medium text-sm text-[#F9F5EA] flex items-center justify-center gap-2 disabled:opacity-50 transition-colors"
                  >
                    {busy ? <CreativeLoader label="Signing in..." /> : <><span>Sign in to Learner Portal</span><ArrowRight className="w-4 h-4" /></>}
                  </button>
                </form>
              ) : step === "REQUEST" ? (
                <form onSubmit={handleRequestOtp} className="space-y-4">
                  <div>
                    <label className="block text-xs font-medium text-[#1E1F21] mb-1.5">Email address</label>
                    <div className="relative">
                      <Mail className="w-4 h-4 text-[#857561] absolute left-3.5 top-3" strokeWidth={1.5} />
                      <input
                        type="email"
                        required
                        value={email}
                        onChange={(e) => setEmail(e.target.value)}
                        placeholder="student@college.edu"
                        className="w-full h-10 rounded-lg border border-[#CBB79B] bg-[#F9F5EA] pl-10 pr-4 text-sm text-[#1E1F21] placeholder:text-[#857561] focus:border-[#3B3124] focus:outline-none transition-colors"
                      />
                    </div>
                  </div>
                  <button
                    type="submit"
                    disabled={busy}
                    className="w-full h-11 rounded-lg bg-[#3B3124] hover:bg-[#1E1F21] font-medium text-sm text-[#F9F5EA] flex items-center justify-center gap-2 disabled:opacity-50 transition-colors duration-150"
                  >
                    {busy ? (
                      <CreativeLoader label="Sending OTP..." />
                    ) : (
                      <>
                        <span>Send email OTP</span>
                        <ArrowRight className="w-4 h-4" strokeWidth={1.5} />
                      </>
                    )}
                  </button>
                </form>
              ) : (
                <form onSubmit={handleVerify} className="space-y-4">
                  {devPreviewOtp && (
                    <div className="p-3.5 rounded-lg bg-[#E8DBC6]/70 border border-[#CBB79B] text-[#1E1F21] text-xs flex items-center justify-between">
                      <span className="text-[#5C4F3E]">Dev preview code</span>
                      <strong className="font-mono text-base tracking-widest text-[#8C5A1E] tabular-nums">{devPreviewOtp}</strong>
                    </div>
                  )}

                  <div className="grid sm:grid-cols-2 gap-3">
                    <div>
                      <label className="block text-xs font-medium text-[#1E1F21] mb-1">Email OTP code</label>
                      <input
                        type="text"
                        required
                        value={otpCode}
                        onChange={(e) => setOtpCode(e.target.value)}
                        placeholder="6-digit code"
                        className="w-full h-10 rounded-lg border border-[#CBB79B] bg-[#F9F5EA] px-3.5 text-sm font-mono tracking-widest text-[#1E1F21] tabular-nums focus:border-[#3B3124] focus:outline-none"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-medium text-[#1E1F21] mb-1">Full name</label>
                      <input
                        type="text"
                        required
                        value={fullName}
                        onChange={(e) => setFullName(e.target.value)}
                        placeholder="Piyush"
                        className="w-full h-10 rounded-lg border border-[#CBB79B] bg-[#F9F5EA] px-3.5 text-sm text-[#1E1F21] focus:border-[#3B3124] focus:outline-none"
                      />
                    </div>
                  </div>

                  <div>
                    <label className="block text-xs font-medium text-[#1E1F21] mb-1">
                      Phone number (new number starts fresh; existing number resumes saved progress)
                    </label>
                    <input
                      type="tel"
                      value={phone}
                      onChange={(e) => setPhone(e.target.value)}
                      placeholder="+91 9876543210"
                      className="w-full h-10 rounded-lg border border-[#CBB79B] bg-[#F9F5EA] px-3.5 text-sm font-mono text-[#1E1F21] focus:border-[#3B3124] focus:outline-none"
                    />
                  </div>

                  <div className="relative">
                    <label className="block text-xs font-medium text-[#1E1F21] mb-1.5 flex items-center gap-1.5">
                      <Globe2 className="w-3.5 h-3.5 text-[#5C4F3E]" strokeWidth={1.5} />
                      <span>Preferred language ({enrichedLangs.length} languages)</span>
                    </label>

                    <button
                      type="button"
                      onClick={() => setDropdownOpen((o) => !o)}
                      aria-expanded={dropdownOpen}
                      aria-label="Select Preferred Language"
                      className="w-full h-10 rounded-lg border border-[#CBB79B] bg-[#F9F5EA] px-3.5 text-sm text-[#1E1F21] flex items-center justify-between hover:bg-[#E8DBC6]/50 hover:border-[#3B3124]/45 transition-colors"
                    >
                      <span className="truncate">
                        {selectedLangObj
                          ? `${selectedLangObj.displayNative} — ${selectedLangObj.label} (${selectedLangObj.code})`
                          : prefLang}
                      </span>
                      <ChevronDown className={`w-4 h-4 text-[#857561] transition-transform ${dropdownOpen ? "rotate-180" : ""}`} strokeWidth={1.5} />
                    </button>

                    {dropdownOpen && (
                      <div className="absolute z-50 mt-1.5 w-full rounded-xl border border-[#CBB79B] bg-[#FDFBF6] shadow-lg overflow-hidden">
                        <div className="p-2.5 border-b border-[#CBB79B]/55 flex items-center gap-2 bg-[#F9F5EA]">
                          <Search className="w-4 h-4 text-[#857561] shrink-0" strokeWidth={1.5} />
                          <input
                            type="text"
                            autoFocus
                            value={langSearch}
                            onChange={(e) => setLangSearch(e.target.value)}
                            placeholder="Search language (Hindi, Hinglish, English, Spanish...)"
                            className="w-full bg-transparent text-xs text-[#1E1F21] placeholder:text-[#857561] focus:outline-none"
                          />
                        </div>
                        <div className="max-h-56 overflow-y-auto divide-y divide-[#CBB79B]/25">
                          {filteredLangs.length === 0 ? (
                            <div className="p-3 text-xs text-[#857561] text-center">No matching language</div>
                          ) : (
                            filteredLangs.map((l) => (
                              <button
                                key={l.code}
                                type="button"
                                onClick={() => {
                                  setPrefLang(l.code);
                                  setDropdownOpen(false);
                                  setLangSearch("");
                                }}
                                className={`w-full px-3.5 py-2 text-left text-xs flex items-center justify-between transition-colors ${
                                  l.code === prefLang
                                    ? "bg-[#E8DBC6] text-[#1E1F21] font-medium"
                                    : "text-[#1E1F21] hover:bg-[#E8DBC6]/60"
                                }`}
                              >
                                <span>
                                  {l.displayNative} <span className="text-[#857561]">({l.label})</span>
                                </span>
                                <span className="font-mono text-[11px] text-[#857561] uppercase">{l.code}</span>
                              </button>
                            ))
                          )}
                        </div>
                      </div>
                    )}
                  </div>

                  <div className="flex gap-2.5 pt-2">
                    <button
                      type="button"
                      onClick={() => setStep("REQUEST")}
                      className="h-10 px-4 rounded-lg border border-[#CBB79B] bg-[#FDFBF6] text-xs font-medium text-[#5C4F3E] hover:bg-[#E8DBC6] hover:text-[#1E1F21] transition-colors"
                    >
                      Back
                    </button>
                    <button
                      type="submit"
                      disabled={busy}
                      className="flex-1 h-10 rounded-lg bg-[#3B3124] hover:bg-[#1E1F21] font-medium text-sm text-[#F9F5EA] flex items-center justify-center gap-2 disabled:opacity-50 transition-colors"
                    >
                      {busy ? (
                        <CreativeLoader label="Verifying..." />
                      ) : (
                        <>
                          <ShieldCheck className="w-4 h-4" strokeWidth={1.5} />
                          <span>Verify &amp; enter workspace</span>
                        </>
                      )}
                    </button>
                  </div>
                </form>
              )}
            </>
          ) : (
            <form key={`org-${roleTab}-${orgAuthMode}`} onSubmit={handleOrgSubmit} className="space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h2 className="font-display text-2xl font-semibold text-[#1E1F21]">
                    {roleTab === "CAMPUS"
                      ? orgAuthMode === "LOGIN"
                        ? "College & School Admin Sign In"
                        : "Create College or School Workspace"
                      : orgAuthMode === "LOGIN"
                        ? "Company Recruiter Sign In"
                        : "Create Company Hiring Workspace"}
                  </h2>
                  <p className="text-xs sm:text-sm text-[#5C4F3E] mt-1">
                    {roleTab === "CAMPUS"
                      ? "Upload student Excel/CSV rosters, auto-provision accounts, and monitor verified performance analytics."
                      : "Upload or paste a JD document, verify AI-extracted requirements, and review ranked verified candidates."}
                  </p>
                </div>
              </div>

              <div className="inline-flex rounded-lg border border-[#CBB79B] bg-[#F9F5EA] p-0.5 text-xs">
                <button
                  type="button"
                  onClick={() => {
                    setOrgAuthMode("LOGIN");
                    setError(null);
                  }}
                  className={`px-3 py-1.5 rounded-md font-medium transition-colors ${
                    orgAuthMode === "LOGIN" ? "bg-[#3B3124] text-[#F9F5EA]" : "text-[#5C4F3E] hover:text-[#1E1F21]"
                  }`}
                >
                  Sign In
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setOrgAuthMode("REGISTER");
                    setError(null);
                  }}
                  className={`px-3 py-1.5 rounded-md font-medium transition-colors ${
                    orgAuthMode === "REGISTER" ? "bg-[#3B3124] text-[#F9F5EA]" : "text-[#5C4F3E] hover:text-[#1E1F21]"
                  }`}
                >
                  Register New Workspace
                </button>
              </div>

              {error && (
                <div className="p-3.5 rounded-lg bg-[#FEF2F2] border border-[#991B1B]/25 text-[#991B1B] text-xs leading-relaxed">
                  {error}
                </div>
              )}

              {orgAuthMode === "REGISTER" && (
                <div className="space-y-3 p-4 rounded-xl bg-[#F9F5EA] border border-[#CBB79B]/70">
                  {roleTab === "CAMPUS" && (
                    <div>
                      <label className="block text-xs font-medium text-[#1E1F21] mb-1.5">Institution Type</label>
                      <div className="grid grid-cols-2 gap-2">
                        <button
                          type="button"
                          onClick={() => setInstitutionType("COLLEGE")}
                          className={`h-9 px-3 rounded-lg border text-xs font-medium flex items-center justify-center gap-1.5 ${
                            institutionType === "COLLEGE"
                              ? "bg-[#3B3124] text-[#F9F5EA] border-[#3B3124]"
                              : "bg-[#FDFBF6] text-[#5C4F3E] border-[#CBB79B]"
                          }`}
                        >
                          <Building2 className="w-3.5 h-3.5" />
                          <span>College / University</span>
                        </button>
                        <button
                          type="button"
                          onClick={() => setInstitutionType("SCHOOL")}
                          className={`h-9 px-3 rounded-lg border text-xs font-medium flex items-center justify-center gap-1.5 ${
                            institutionType === "SCHOOL"
                              ? "bg-[#3B3124] text-[#F9F5EA] border-[#3B3124]"
                              : "bg-[#FDFBF6] text-[#5C4F3E] border-[#CBB79B]"
                          }`}
                        >
                          <GraduationCap className="w-3.5 h-3.5" />
                          <span>School (Class 1–12)</span>
                        </button>
                      </div>
                    </div>
                  )}

                  <div className="grid sm:grid-cols-2 gap-3">
                    <div>
                      <label className="block text-xs font-medium text-[#1E1F21] mb-1">
                        {roleTab === "CAMPUS" ? "Institution Name" : "Company Name"}
                      </label>
                      <input
                        type="text"
                        required
                        value={orgName}
                        onChange={(e) => setOrgName(e.target.value)}
                        placeholder={roleTab === "CAMPUS" ? (institutionType === "SCHOOL" ? "St. Xavier Public School" : "Jaipur Engineering College") : "Acme Analytics Pvt Ltd"}
                        className="w-full h-9 rounded-lg border border-[#CBB79B] bg-[#FDFBF6] px-3 text-sm text-[#1E1F21] focus:border-[#3B3124] focus:outline-none"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-medium text-[#1E1F21] mb-1">City</label>
                      <input
                        type="text"
                        required
                        value={orgCity}
                        onChange={(e) => setOrgCity(e.target.value)}
                        placeholder="Jaipur"
                        className="w-full h-9 rounded-lg border border-[#CBB79B] bg-[#FDFBF6] px-3 text-sm text-[#1E1F21] focus:border-[#3B3124] focus:outline-none"
                      />
                    </div>
                  </div>

                  <div className="grid sm:grid-cols-2 gap-3">
                    <div>
                      <label className="block text-xs font-medium text-[#1E1F21] mb-1">
                        {roleTab === "CAMPUS" ? "TPO / Principal Name" : "Recruiter Full Name"}
                      </label>
                      <input
                        type="text"
                        required
                        value={orgAdminName}
                        onChange={(e) => setOrgAdminName(e.target.value)}
                        placeholder="Dr. Rajesh Sharma"
                        className="w-full h-9 rounded-lg border border-[#CBB79B] bg-[#FDFBF6] px-3 text-sm text-[#1E1F21] focus:border-[#3B3124] focus:outline-none"
                      />
                    </div>
                    {roleTab === "CAMPUS" ? (
                      institutionType === "COLLEGE" ? (
                        <div>
                          <label className="block text-xs font-medium text-[#1E1F21] mb-1">Campus Hiring Policy</label>
                          <select
                            value={hiringMode}
                            onChange={(e) => setHiringMode(e.target.value as typeof hiringMode)}
                            className="w-full h-9 rounded-lg border border-[#CBB79B] bg-[#FDFBF6] px-2.5 text-xs text-[#1E1F21] focus:border-[#3B3124] focus:outline-none"
                          >
                            <option value="TPO_ROUTED_HIRING">TPO Routed (Protect 3rd/4th Yr)</option>
                            <option value="PRIVATE_ONLY">Private Internal Analytics Only</option>
                            <option value="OPEN_DIRECT_AFTER_GRADUATION">Open Direct After Graduation</option>
                          </select>
                        </div>
                      ) : (
                        <div className="flex items-end">
                          <div className="w-full h-9 px-3 rounded-lg bg-[#E8DBC6]/70 border border-[#CBB79B] text-[11px] text-[#3B3124] flex items-center">
                            Minor Privacy Lock: Hidden from Companies
                          </div>
                        </div>
                      )
                    ) : (
                      <div>
                        <label className="block text-xs font-medium text-[#1E1F21] mb-1">Industry</label>
                        <input
                          type="text"
                          value={orgIndustry}
                          onChange={(e) => setOrgIndustry(e.target.value)}
                          placeholder="Software / Data / FinTech"
                          className="w-full h-9 rounded-lg border border-[#CBB79B] bg-[#FDFBF6] px-3 text-sm text-[#1E1F21] focus:border-[#3B3124] focus:outline-none"
                        />
                      </div>
                    )}
                  </div>
                </div>
              )}

              {orgAuthMode === "LOGIN" && (
                <div className="p-2.5 rounded-lg bg-[#E8DBC6]/50 border border-[#CBB79B]/70 flex flex-wrap items-center gap-2 text-[11px]">
                  <span className="text-[#5C4F3E] font-medium">Quick-fill seeded workspace:</span>
                  {roleTab === "CAMPUS" ? (
                    <>
                      <button
                        type="button"
                        onClick={() => {
                          setOrgEmailInput("tpo@jit.edu");
                          setOrgPasswordInput("College@123");
                          setError(null);
                        }}
                        className="px-2 py-1 rounded bg-[#FDFBF6] border border-[#CBB79B] text-[#1E1F21] hover:bg-[#E8DBC6]"
                      >
                        JIT College TPO (200)
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          setOrgEmailInput("principal@jcps.edu");
                          setOrgPasswordInput("School@123");
                          setError(null);
                        }}
                        className="px-2 py-1 rounded bg-[#FDFBF6] border border-[#CBB79B] text-[#1E1F21] hover:bg-[#E8DBC6]"
                      >
                        JCPS School Principal (350)
                      </button>
                    </>
                  ) : (
                    <button
                      type="button"
                      onClick={() => {
                        setOrgEmailInput("hr@pinkcitytech.com");
                        setOrgPasswordInput("Company@123");
                        setError(null);
                      }}
                      className="px-2 py-1 rounded bg-[#FDFBF6] border border-[#CBB79B] text-[#1E1F21] hover:bg-[#E8DBC6]"
                    >
                      PinkCity Company Recruiter
                    </button>
                  )}
                </div>
              )}

              <div>
                <label className="block text-xs font-medium text-[#1E1F21] mb-1.5">
                  {roleTab === "CAMPUS" ? "Official TPO / Principal Email" : "Official Recruiter Work Email"}
                </label>
                <div className="relative">
                  <Mail className="w-4 h-4 text-[#857561] absolute left-3.5 top-3" strokeWidth={1.5} />
                  <input
                    type="email"
                    name={`org-email-${roleTab}`}
                    autoComplete="off"
                    required
                    value={orgEmailInput}
                    onChange={(e) => {
                      setOrgEmailInput(e.target.value);
                      if (error) setError(null);
                    }}
                    placeholder={roleTab === "CAMPUS" ? "tpo@college.edu" : "talent@company.com"}
                    className="w-full h-10 rounded-lg border border-[#CBB79B] bg-[#F9F5EA] pl-10 pr-4 text-sm text-[#1E1F21] placeholder:text-[#857561] focus:border-[#3B3124] focus:outline-none"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-medium text-[#1E1F21] mb-1.5">Password</label>
                <div className="relative">
                  <KeyRound className="w-4 h-4 text-[#857561] absolute left-3.5 top-3" strokeWidth={1.5} />
                  <input
                    type={showPassword ? "text" : "password"}
                    name={`org-password-${roleTab}`}
                    autoComplete="new-password"
                    required
                    minLength={6}
                    value={orgPasswordInput}
                    onChange={(e) => {
                      setOrgPasswordInput(e.target.value);
                      if (error) setError(null);
                    }}
                    placeholder="Minimum 6 characters"
                    className="w-full h-10 rounded-lg border border-[#CBB79B] bg-[#F9F5EA] pl-10 pr-10 text-sm text-[#1E1F21] placeholder:text-[#857561] focus:border-[#3B3124] focus:outline-none"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((v) => !v)}
                    aria-label={showPassword ? "Hide password" : "Show password"}
                    className="absolute right-2.5 top-2.5 text-[#857561] hover:text-[#1E1F21]"
                  >
                    {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
                </div>
              </div>

              <div className="flex flex-wrap gap-2.5 pt-1">
                <button
                  type="submit"
                  disabled={busy}
                  className="flex-1 h-10 px-4 rounded-lg bg-[#3B3124] hover:bg-[#1E1F21] text-xs sm:text-sm font-medium text-[#F9F5EA] flex items-center justify-center gap-2 disabled:opacity-50 transition-colors"
                >
                  {busy ? (
                    <CreativeLoader label={orgAuthMode === "LOGIN" ? "Signing in..." : "Creating workspace..."} />
                  ) : (
                    <>
                      <span>
                        {orgAuthMode === "LOGIN"
                          ? roleTab === "CAMPUS"
                            ? "Sign in to Campus / School Dashboard"
                            : "Sign in to Company Dashboard"
                          : roleTab === "CAMPUS"
                            ? "Create Workspace & Open Dashboard"
                            : "Create Company Workspace"}
                      </span>
                      <ArrowRight className="w-4 h-4" />
                    </>
                  )}
                </button>
                <Link
                  to={roleTab === "CAMPUS" ? "/campus" : "/hire"}
                  className="h-10 px-4 rounded-lg border border-[#CBB79B] bg-[#FDFBF6] hover:bg-[#E8DBC6] text-xs font-medium text-[#3B3124] flex items-center transition-colors"
                >
                  Product preview
                </Link>
              </div>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}
