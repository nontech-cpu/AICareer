import React, { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowRight, CheckCircle2, ChevronDown, Globe2, Mail, Search, ShieldCheck } from "lucide-react";
import { apiFetch, setTokens } from "../api/client";
import { CreativeLoader } from "../components/CreativeLoader";
import { useAuth } from "../context/AuthContext";

interface PrefLang {
  code: string;
  label: string;
  native_label: string;
}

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

  const [step, setStep] = useState<"REQUEST" | "VERIFY">("REQUEST");
  const [email, setEmail] = useState("");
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

  return (
    <div className="max-w-5xl mx-auto mt-6 grid lg:grid-cols-12 gap-10 items-center animate-fade-up">
      <div className="lg:col-span-5 space-y-5">
        <div className="text-xs font-mono text-[#3B3124]">Email OTP verification</div>
        <h1 className="font-display font-semibold text-3xl sm:text-4xl text-[#1E1F21] leading-[1.14]">
          Build an evidence-backed career &amp; study record
        </h1>
        <p className="text-sm text-[#5C4F3E] leading-relaxed">
          Select any language in the world for AI intake and logic defense while deterministic rubrics keep your verified score transparent.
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
          <div>
            <h2 className="font-display text-2xl font-semibold text-[#1E1F21]">{t("authTitle")}</h2>
            <p className="text-xs sm:text-sm text-[#5C4F3E] mt-1">{t("authSubtitle")}</p>
          </div>

          {error && (
            <div className="p-3.5 rounded-lg bg-[#FEF2F2] border border-[#991B1B]/25 text-[#991B1B] text-xs leading-relaxed">
              {error}
            </div>
          )}

          {step === "REQUEST" ? (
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

              {/* Searchable World Languages Dropdown */}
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
        </div>
      </div>
    </div>
  );
}
