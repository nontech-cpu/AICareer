import React, { createContext, useContext, useEffect, useState } from "react";
import { apiFetch, clearTokens, getAccessToken } from "../api/client";
import en from "../i18n/locales/en.json";
import hi from "../i18n/locales/hi.json";
import hinglish from "../i18n/locales/hinglish.json";

const LOCAL_FALLBACKS: Record<string, Record<string, string>> = { en, hi, hinglish };

export interface UserInfo {
  id: string;
  email: string;
  phone: string | null;
  full_name: string;
  preferred_language: string;
  role: string;
  learner_segment?: string;
  institution_id?: string | null;
  institution_type?: "COLLEGE" | "SCHOOL" | null;
  institution_name?: string;
  company_id?: string | null;
  company_name?: string;
  portal_route?: string;
  onboarding_path?: string;
  is_profile_confirmed?: boolean;
  discovery_status?: string;
  dynamic_skills_count?: number;
  has_coding_skills?: boolean;
  ratings_count?: number;
  plan_configured?: boolean;
  journey_stage?: "ONBOARDING" | "DISCOVERY" | "REFINE" | "DASHBOARD";
  resume_route?: string;
}

interface AuthContextValue {
  user: UserInfo | null;
  loading: boolean;
  refreshUser: () => Promise<UserInfo | null>;
  logout: () => void;
  t: (key: string, vars?: Record<string, string>) => string;
}

const AuthContext = createContext<AuthContextValue>({
  user: null,
  loading: true,
  refreshUser: async () => null,
  logout: () => {},
  t: (k) => k,
});

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserInfo | null>(null);
  const [loading, setLoading] = useState(true);
  const [remoteStrings, setRemoteStrings] = useState<Record<string, string>>({});

  const loadLocale = async (lang: string) => {
    try {
      const res = await apiFetch<{ strings: Record<string, string> }>(
        `/auth/ui-locale?lang=${encodeURIComponent(lang)}`
      );
      setRemoteStrings(res.strings || {});
    } catch {
      setRemoteStrings({});
    }
  };

  const refreshUser = async (): Promise<UserInfo | null> => {
    if (!getAccessToken()) {
      setUser(null);
      setLoading(false);
      return null;
    }
    try {
      const me = await apiFetch<UserInfo>("/auth/me");
      setUser(me);
      void loadLocale(me.preferred_language || "en");
      return me;
    } catch {
      clearTokens();
      setUser(null);
      return null;
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void refreshUser();
  }, []);

  // Track real active study/platform session seconds for College & School analytics
  useEffect(() => {
    if (!user || user.role !== "STUDENT") return;
    const timer = window.setInterval(() => {
      if (typeof document !== "undefined" && document.hidden) return;
      void apiFetch("/auth/session-ping", {
        method: "POST",
        body: JSON.stringify({ seconds: 30 }),
      }).catch(() => {});
    }, 30000);
    return () => window.clearInterval(timer);
  }, [user?.id, user?.role]);

  const logout = () => {
    clearTokens();
    setUser(null);
    setRemoteStrings({});
  };

  const t = (key: string, vars?: Record<string, string>): string => {
    const lang = user?.preferred_language || "en";
    let text = remoteStrings[key] || LOCAL_FALLBACKS[lang]?.[key] || LOCAL_FALLBACKS.en[key] || key;
    if (vars) {
      for (const [k, v] of Object.entries(vars)) {
        text = text.replace(`{${k}}`, v);
      }
    }
    return text;
  };

  return (
    <AuthContext.Provider value={{ user, loading, refreshUser, logout, t }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
