import React, { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  Archive,
  BarChart3,
  Building2,
  CheckCircle2,
  Clock,
  Download,
  FileSpreadsheet,
  Inbox,
  Lock,
  MailCheck,
  Search,
  Settings,
  Upload,
  Users,
} from "lucide-react";
import { apiFetch } from "../api/client";
import { CreativeLoader } from "../components/CreativeLoader";

interface StudentAnalyticsRow {
  user_id: string;
  roll_number: string;
  full_name: string;
  email: string;
  department_or_stream: string;
  year_or_class: string;
  section: string;
  cohort_id: string | null;
  learner_segment: string;
  logged_in: boolean;
  last_login_at: string | null;
  session_seconds: number;
  ai_verified_score: number;
  claimed_score: number;
  assessments_completed: number;
  copy_risk: string;
  strong_topics: string[];
  topics_need_work: string[];
  subject_averages: Record<string, number>;
  rank: number;
}

interface CampusAnalyticsResponse {
  institution: {
    id: string;
    name: string;
    institution_type: "COLLEGE" | "SCHOOL";
    code: string;
    city: string;
    campus_hiring_mode: string;
    seat_limit: number;
    minor_privacy_locked: boolean;
  };
  summary: {
    total_uploaded_students: number;
    logged_in_count: number;
    never_logged_in_count: number;
    adoption_pct: number;
    avg_ai_score: number;
    avg_claimed_score: number;
    avg_session_minutes: number;
    top_weak_topics: { topic: string; count: number }[];
    top_strong_topics: { topic: string; count: number }[];
    subject_performance: { subject: string; avg_score: number; assessed_students: number }[];
  };
  facets: {
    departments: string[];
    years_or_classes: string[];
    sections: string[];
    cohorts: { id: string; department_or_stream: string; year_or_class: string; section: string; is_archived: boolean }[];
  };
  students: StudentAnalyticsRow[];
  import_batches: {
    id: string;
    file_name: string;
    total_rows: number;
    created_accounts: number;
    linked_accounts: number;
    failed_rows: number;
    created_at: string;
  }[];
  drive_invites: {
    id: string;
    company_name: string;
    company_city: string;
    role_title: string;
    min_ai_score: number;
    eligible_count: number;
    message_to_tpo: string;
    status: string;
    created_at: string;
  }[];
}

interface UploadRosterResponse {
  batch_id: string;
  file_name: string;
  total_rows: number;
  created_accounts: number;
  linked_accounts: number;
  failed_rows: { row: number; reason: string }[];
  emails_dispatched: number;
  credential_previews: { email: string; full_name: string; cohort: string; temp_password: string }[];
}

function formatDuration(secs: number): string {
  if (!secs || secs <= 0) return "0m";
  const hrs = Math.floor(secs / 3600);
  const mins = Math.floor((secs % 3600) / 60);
  const rem = secs % 60;
  if (hrs > 0) return `${hrs}h ${mins}m`;
  if (mins > 0) return `${mins}m ${rem}s`;
  return `${rem}s`;
}

export function CampusDashboardPage() {
  const [tab, setTab] = useState<"ANALYTICS" | "UPLOAD" | "INVITES" | "SETTINGS">("ANALYTICS");
  const [data, setData] = useState<CampusAnalyticsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Analytics filters & sorting
  const [deptFilter, setDeptFilter] = useState("ALL");
  const [yearFilter, setYearFilter] = useState("ALL");
  const [secFilter, setSecFilter] = useState("ALL");
  const [loginFilter, setLoginFilter] = useState("ALL");
  const [sortBy, setSortBy] = useState("rank");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("asc");
  const [search, setSearch] = useState("");

  // Upload roster state
  const [uploading, setUploading] = useState(false);
  const [uploadResult, setUploadResult] = useState<UploadRosterResponse | null>(null);

  // Settings state
  const [instName, setInstName] = useState("");
  const [instCity, setInstCity] = useState("");
  const [hiringMode, setHiringMode] = useState("TPO_ROUTED_HIRING");
  const [savingSettings, setSavingSettings] = useState(false);
  const [settingsMsg, setSettingsMsg] = useState<string | null>(null);

  const loadAnalytics = useCallback(async () => {
    setError(null);
    try {
      const qs = new URLSearchParams({
        department: deptFilter,
        year_or_class: yearFilter,
        section: secFilter,
        login_status: loginFilter,
        sort_by: sortBy,
        sort_dir: sortDir,
        search,
      });
      const res = await apiFetch<CampusAnalyticsResponse>(`/campus/analytics?${qs.toString()}`);
      setData(res);
      setInstName(res.institution.name);
      setInstCity(res.institution.city);
      setHiringMode(res.institution.campus_hiring_mode);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setLoading(false);
    }
  }, [deptFilter, yearFilter, secFilter, loginFilter, sortBy, sortDir, search]);

  useEffect(() => {
    void loadAnalytics();
  }, [loadAnalytics]);

  const handleUploadFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setError(null);
    setUploading(true);
    try {
      const form = new FormData();
      form.append("file", file);
      const res = await apiFetch<UploadRosterResponse>("/campus/upload-roster", {
        method: "POST",
        body: form,
      });
      setUploadResult(res);
      await loadAnalytics();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setUploading(false);
    }
  };

  const downloadSampleCsv = () => {
    const isSchool = data?.institution.institution_type === "SCHOOL";
    const sample = isSchool
      ? [
          "roll_no,name,email,stream,class,section,city",
          "1001,Aarav Gupta,aarav.12a@school.edu,Science PCM,Class 12,A,Jaipur",
          "1002,Diya Sharma,diya.10b@school.edu,General,Class 10,B,Jaipur",
        ].join("\n")
      : [
          "roll_no,name,email,department,year,section,city",
          "21CSE042,Rohan Verma,rohan.cse@college.edu,CSE,4th Year,A,Jaipur",
          "22MBA015,Meera Nair,meera.mba@college.edu,MBA,3rd Year,B,Jaipur",
        ].join("\n");
    const blob = new Blob([sample], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = isSchool ? "sample_school_roster.csv" : "sample_college_roster.csv";
    a.click();
    URL.revokeObjectURL(url);
  };

  const exportAnalyticsCsv = () => {
    if (!data) return;
    const header = [
      "Rank",
      "Roll Number",
      "Name",
      "Email",
      "Department/Stream",
      "Year/Class",
      "Section",
      "Login Status",
      "Session Seconds",
      "Claimed Score",
      "theAIScore",
      "Copy Risk",
      "Strong Topics",
      "Topics Need Work",
    ];
    const lines = data.students.map((s) =>
      [
        s.rank,
        s.roll_number,
        s.full_name,
        s.email,
        s.department_or_stream,
        s.year_or_class,
        s.section,
        s.logged_in ? "LOGGED_IN" : "NEVER_LOGGED_IN",
        s.session_seconds,
        s.claimed_score,
        s.ai_verified_score,
        s.copy_risk,
        s.strong_topics.join(" | "),
        s.topics_need_work.join(" | "),
      ]
        .map((cell) => `"${String(cell ?? "").replace(/"/g, '""')}"`)
        .join(",")
    );
    const csv = [header.join(","), ...lines].join("\n");
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${data.institution.code}_analytics.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleSaveSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingSettings(true);
    setSettingsMsg(null);
    try {
      await apiFetch("/campus/settings", {
        method: "PATCH",
        body: JSON.stringify({
          name: instName,
          city: instCity,
          campus_hiring_mode: hiringMode,
        }),
      });
      setSettingsMsg("Institution settings updated.");
      await loadAnalytics();
    } finally {
      setSavingSettings(false);
    }
  };

  const handleArchiveCohort = async (cohortId: string) => {
    await apiFetch(`/campus/cohorts/${encodeURIComponent(cohortId)}/archive-alumni`, { method: "POST" });
    await loadAnalytics();
  };

  const handleInviteDecision = async (inviteId: string, decision: "APPROVED" | "DECLINED") => {
    await apiFetch(`/campus/invites/${encodeURIComponent(inviteId)}/respond`, {
      method: "POST",
      body: JSON.stringify({ decision }),
    });
    await loadAnalytics();
  };

  if (loading || !data) {
    return <CreativeLoader variant="panel" label="Loading institution workspace & analytics..." />;
  }

  const isSchool = data.institution.institution_type === "SCHOOL";

  return (
    <div className="space-y-6 animate-fade-up">
      {/* Header Bar */}
      <div className="surface-card rounded-2xl p-6 border border-[#CBB79B] flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2 text-xs font-mono">
            <span className="px-2.5 py-0.5 rounded bg-[#3B3124] text-[#F9F5EA]">
              {isSchool ? "SCHOOL WORKSPACE" : "COLLEGE WORKSPACE"}
            </span>
            <span className="px-2.5 py-0.5 rounded bg-[#E8DBC6] border border-[#CBB79B] text-[#3B3124]">
              Code: {data.institution.code}
            </span>
            <span className="text-[#857561]">
              Seats: {data.summary.total_uploaded_students} / {data.institution.seat_limit}
            </span>
          </div>
          <h1 className="font-display text-2xl sm:text-3xl font-semibold text-[#1E1F21]">
            {data.institution.name}
          </h1>
          <p className="text-xs sm:text-sm text-[#5C4F3E]">
            {data.institution.city || "India"} •{" "}
            {isSchool
              ? "Board & Stream Mastery Dashboard (Minor privacy lock active — isolated from company hiring)"
              : `Campus Hiring Mode: ${data.institution.campus_hiring_mode}`}
          </p>
        </div>

        {/* Navigation Tabs */}
        <div className="flex flex-wrap gap-1.5 p-1 rounded-xl bg-[#E8DBC6]/70 border border-[#CBB79B]">
          {[
            { id: "ANALYTICS" as const, label: "View Analytics", icon: BarChart3 },
            { id: "UPLOAD" as const, label: "Upload Excel / CSV", icon: Upload },
            ...(!isSchool
              ? [{ id: "INVITES" as const, label: `TPO Invites (${data.drive_invites.length})`, icon: Inbox }]
              : []),
            { id: "SETTINGS" as const, label: "Settings", icon: Settings },
          ].map((item) => {
            const Icon = item.icon;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => setTab(item.id)}
                className={`h-9 px-3.5 rounded-lg text-xs font-medium flex items-center gap-1.5 transition-colors ${
                  tab === item.id ? "bg-[#3B3124] text-[#F9F5EA]" : "text-[#5C4F3E] hover:text-[#1E1F21]"
                }`}
              >
                <Icon className="w-3.5 h-3.5" />
                <span>{item.label}</span>
              </button>
            );
          })}
        </div>
      </div>

      {error && (
        <div className="p-3.5 rounded-xl bg-[#FEF2F2] border border-[#991B1B]/30 text-xs sm:text-sm text-[#991B1B]">
          {error}
        </div>
      )}

      {/* TAB 1: VIEW ANALYTICS */}
      {tab === "ANALYTICS" && (
        <div className="space-y-6">
          {/* KPI Strip */}
          <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
            <div className="surface-card rounded-xl p-4 border border-[#CBB79B]/70">
              <div className="text-xs text-[#857561]">Total in Excel / CSV</div>
              <div className="font-mono text-2xl font-semibold text-[#1E1F21] mt-1 tabular-nums">
                {data.summary.total_uploaded_students}
              </div>
              <div className="text-[11px] text-[#5C4F3E] mt-0.5">Provisioned accounts</div>
            </div>
            <div className="surface-card rounded-xl p-4 border border-[#CBB79B]/70">
              <div className="text-xs text-[#857561]">Logged In &amp; Active</div>
              <div className="font-mono text-2xl font-semibold text-[#2F5E41] mt-1 tabular-nums">
                {data.summary.logged_in_count}
              </div>
              <div className="text-[11px] text-[#5C4F3E] mt-0.5">{data.summary.adoption_pct}% adoption</div>
            </div>
            <div className="surface-card rounded-xl p-4 border border-[#CBB79B]/70">
              <div className="text-xs text-[#857561]">Never Logged In</div>
              <div className="font-mono text-2xl font-semibold text-[#991B1B] mt-1 tabular-nums">
                {data.summary.never_logged_in_count}
              </div>
              <div className="text-[11px] text-[#5C4F3E] mt-0.5">Pending first sign-in</div>
            </div>
            <div className="surface-card rounded-xl p-4 border border-[#CBB79B]/70">
              <div className="text-xs text-[#857561]">Avg theAIScore</div>
              <div className="font-mono text-2xl font-semibold text-[#1E1F21] mt-1 tabular-nums">
                {data.summary.avg_ai_score}%
              </div>
              <div className="text-[11px] text-[#8C5A1E] mt-0.5 tabular-nums">
                Avg claimed: {data.summary.avg_claimed_score}%
              </div>
            </div>
            <div className="surface-card rounded-xl p-4 border border-[#CBB79B]/70 col-span-2 lg:col-span-1">
              <div className="text-xs text-[#857561]">Avg Session Time</div>
              <div className="font-mono text-2xl font-semibold text-[#3B3124] mt-1 tabular-nums">
                {data.summary.avg_session_minutes}m
              </div>
              <div className="text-[11px] text-[#5C4F3E] mt-0.5">Verified study + test time</div>
            </div>
          </div>

          {/* Subject Performance & Weak vs Strong Topic Radar */}
          <div className="grid lg:grid-cols-12 gap-6">
            <div className="lg:col-span-6 surface-card rounded-xl p-5 border border-[#CBB79B]/70 space-y-3">
              <h2 className="font-display text-base font-semibold text-[#1E1F21]">
                {isSchool ? "Subject-wise mastery (Maths, Science, Streams)" : "Skill & subject averages"}
              </h2>
              {data.summary.subject_performance.length === 0 ? (
                <p className="text-xs text-[#857561]">
                  Subject scores appear automatically as students complete concept assessments.
                </p>
              ) : (
                <div className="space-y-2.5">
                  {data.summary.subject_performance.map((sp) => (
                    <div key={sp.subject} className="space-y-1 text-xs">
                      <div className="flex justify-between font-mono">
                        <span className="font-sans font-medium text-[#1E1F21]">{sp.subject}</span>
                        <span className="text-[#3B3124] tabular-nums">
                          {sp.avg_score}% ({sp.assessed_students} evaluations)
                        </span>
                      </div>
                      <div className="h-2 rounded-full bg-[#E8DBC6] overflow-hidden">
                        <div className="h-full bg-[#3B3124]" style={{ width: `${Math.min(100, sp.avg_score)}%` }} />
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="lg:col-span-6 surface-card rounded-xl p-5 border border-[#CBB79B]/70 grid sm:grid-cols-2 gap-4">
              <div className="space-y-2">
                <div className="text-xs font-medium text-[#991B1B] flex items-center gap-1.5">
                  <AlertTriangle className="w-3.5 h-3.5" /> Topics Needing Attention
                </div>
                {data.summary.top_weak_topics.length === 0 ? (
                  <p className="text-xs text-[#857561]">No flagged weak topics yet.</p>
                ) : (
                  <div className="flex flex-wrap gap-1.5">
                    {data.summary.top_weak_topics.map((wt) => (
                      <span
                        key={wt.topic}
                        className="px-2.5 py-1 rounded bg-[#FEF2F2] border border-[#991B1B]/25 text-[11px] text-[#991B1B]"
                      >
                        {wt.topic} ({wt.count})
                      </span>
                    ))}
                  </div>
                )}
              </div>

              <div className="space-y-2">
                <div className="text-xs font-medium text-[#2F5E41] flex items-center gap-1.5">
                  <CheckCircle2 className="w-3.5 h-3.5" /> Strong Campus Topics
                </div>
                {data.summary.top_strong_topics.length === 0 ? (
                  <p className="text-xs text-[#857561]">No verified strong topics yet.</p>
                ) : (
                  <div className="flex flex-wrap gap-1.5">
                    {data.summary.top_strong_topics.map((st) => (
                      <span
                        key={st.topic}
                        className="px-2.5 py-1 rounded bg-[#F3F6F1] border border-[#2F5E41]/25 text-[11px] text-[#2F5E41]"
                      >
                        {st.topic} ({st.count})
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </div>

          {/* Filter, Sort & Search Controls */}
          <div className="surface-card rounded-xl p-5 border border-[#CBB79B] space-y-4">
            <div className="flex flex-wrap items-end gap-3">
              <div className="flex-1 min-w-[180px]">
                <label className="block text-[11px] font-medium text-[#5C4F3E] mb-1">Search student or topic</label>
                <div className="relative">
                  <Search className="w-3.5 h-3.5 text-[#857561] absolute left-3 top-2.5" />
                  <input
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                    placeholder="Name, email, roll no, or topic..."
                    className="w-full h-9 rounded-lg border border-[#CBB79B] bg-[#F9F5EA] pl-8 pr-3 text-xs text-[#1E1F21] focus:border-[#3B3124] focus:outline-none"
                  />
                </div>
              </div>

              <div>
                <label className="block text-[11px] font-medium text-[#5C4F3E] mb-1">
                  {isSchool ? "Stream" : "Department / Stream"}
                </label>
                <select
                  value={deptFilter}
                  onChange={(e) => setDeptFilter(e.target.value)}
                  className="h-9 rounded-lg border border-[#CBB79B] bg-[#F9F5EA] px-3 text-xs text-[#1E1F21]"
                >
                  <option value="ALL">All</option>
                  {data.facets.departments.map((d) => (
                    <option key={d} value={d}>
                      {d}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-[11px] font-medium text-[#5C4F3E] mb-1">
                  {isSchool ? "Class" : "Year"}
                </label>
                <select
                  value={yearFilter}
                  onChange={(e) => setYearFilter(e.target.value)}
                  className="h-9 rounded-lg border border-[#CBB79B] bg-[#F9F5EA] px-3 text-xs text-[#1E1F21]"
                >
                  <option value="ALL">All</option>
                  {data.facets.years_or_classes.map((y) => (
                    <option key={y} value={y}>
                      {y}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-[11px] font-medium text-[#5C4F3E] mb-1">Section</label>
                <select
                  value={secFilter}
                  onChange={(e) => setSecFilter(e.target.value)}
                  className="h-9 rounded-lg border border-[#CBB79B] bg-[#F9F5EA] px-3 text-xs text-[#1E1F21]"
                >
                  <option value="ALL">All</option>
                  {data.facets.sections.map((s) => (
                    <option key={s} value={s}>
                      {s}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-[11px] font-medium text-[#5C4F3E] mb-1">Login status</label>
                <select
                  value={loginFilter}
                  onChange={(e) => setLoginFilter(e.target.value)}
                  className="h-9 rounded-lg border border-[#CBB79B] bg-[#F9F5EA] px-3 text-xs text-[#1E1F21]"
                >
                  <option value="ALL">All Students</option>
                  <option value="LOGGED_IN">Logged In Only</option>
                  <option value="NEVER_LOGGED_IN">Never Logged In</option>
                </select>
              </div>

              <div>
                <label className="block text-[11px] font-medium text-[#5C4F3E] mb-1">Sort by</label>
                <div className="flex gap-1">
                  <select
                    value={sortBy}
                    onChange={(e) => setSortBy(e.target.value)}
                    className="h-9 rounded-lg border border-[#CBB79B] bg-[#F9F5EA] px-3 text-xs text-[#1E1F21]"
                  >
                    <option value="rank">Rank</option>
                    <option value="ai_score">theAIScore</option>
                    <option value="claimed_score">Claimed Score</option>
                    <option value="session_seconds">Session Duration</option>
                    <option value="last_login">Last Login</option>
                    <option value="name">Name</option>
                  </select>
                  <button
                    type="button"
                    onClick={() => setSortDir((d) => (d === "asc" ? "desc" : "asc"))}
                    className="h-9 px-2.5 rounded-lg border border-[#CBB79B] bg-[#FDFBF6] hover:bg-[#E8DBC6] text-xs font-mono text-[#3B3124]"
                  >
                    {sortDir === "asc" ? "↑" : "↓"}
                  </button>
                </div>
              </div>

              <button
                type="button"
                onClick={exportAnalyticsCsv}
                className="h-9 px-3.5 rounded-lg bg-[#3B3124] hover:bg-[#1E1F21] text-xs font-medium text-[#F9F5EA] flex items-center gap-1.5 transition-colors"
              >
                <Download className="w-3.5 h-3.5" />
                Export CSV ({data.students.length})
              </button>
            </div>

            {/* Student Performance Ledger Table */}
            <div className="overflow-x-auto rounded-xl border border-[#CBB79B]">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="bg-[#E8DBC6]/75 border-b border-[#CBB79B] text-[#3B3124] font-mono">
                    <th className="py-2.5 px-3">Rank</th>
                    <th className="py-2.5 px-3">Student &amp; Roll</th>
                    <th className="py-2.5 px-3">{isSchool ? "Stream / Class / Sec" : "Dept / Year / Sec"}</th>
                    <th className="py-2.5 px-3">Login &amp; Session</th>
                    <th className="py-2.5 px-3">Claimed</th>
                    <th className="py-2.5 px-3">theAIScore</th>
                    <th className="py-2.5 px-3">Strong Topics</th>
                    <th className="py-2.5 px-3">Topics Need Work</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#CBB79B]/45 bg-[#FDFBF6]">
                  {data.students.length === 0 ? (
                    <tr>
                      <td colSpan={8} className="py-8 text-center text-[#857561]">
                        No students found yet. Go to <strong>Upload Excel / CSV</strong> tab to import students.
                      </td>
                    </tr>
                  ) : (
                    data.students.map((s) => (
                      <tr key={s.user_id} className="hover:bg-[#F9F5EA]/85 transition-colors">
                        <td className="py-3 px-3 font-mono font-semibold text-[#3B3124] tabular-nums">#{s.rank}</td>
                        <td className="py-3 px-3">
                          <div className="font-medium text-[#1E1F21]">{s.full_name}</div>
                          <div className="text-[11px] font-mono text-[#857561]">
                            {s.roll_number ? `${s.roll_number} • ` : ""}
                            {s.email}
                          </div>
                        </td>
                        <td className="py-3 px-3 text-[#5C4F3E]">
                          <div>{s.department_or_stream}</div>
                          <div className="text-[11px] font-mono text-[#857561]">
                            {s.year_or_class} • Sec {s.section}
                          </div>
                        </td>
                        <td className="py-3 px-3 font-mono tabular-nums">
                          <span
                            className={`inline-block px-2 py-0.5 rounded text-[10px] border ${
                              s.logged_in
                                ? "bg-[#F3F6F1] text-[#2F5E41] border-[#2F5E41]/25"
                                : "bg-[#FEF2F2] text-[#991B1B] border-[#991B1B]/25"
                            }`}
                          >
                            {s.logged_in ? "ACTIVE" : "NEVER LOGGED IN"}
                          </span>
                          <div className="text-[11px] text-[#5C4F3E] flex items-center gap-1 mt-1">
                            <Clock className="w-3 h-3" /> {formatDuration(s.session_seconds)}
                          </div>
                        </td>
                        <td className="py-3 px-3 font-mono text-[#8C5A1E] tabular-nums">{s.claimed_score}%</td>
                        <td className="py-3 px-3 font-mono font-semibold text-sm text-[#1E1F21] tabular-nums">
                          {s.ai_verified_score}%
                        </td>
                        <td className="py-3 px-3 max-w-[180px]">
                          {s.strong_topics.length === 0 ? (
                            <span className="text-[#857561]">-</span>
                          ) : (
                            <div className="flex flex-wrap gap-1">
                              {s.strong_topics.map((t) => (
                                <span key={t} className="px-1.5 py-0.5 rounded bg-[#F3F6F1] text-[#2F5E41] text-[10px]">
                                  {t}
                                </span>
                              ))}
                            </div>
                          )}
                        </td>
                        <td className="py-3 px-3 max-w-[180px]">
                          {s.topics_need_work.length === 0 ? (
                            <span className="text-[#857561]">-</span>
                          ) : (
                            <div className="flex flex-wrap gap-1">
                              {s.topics_need_work.map((t) => (
                                <span key={t} className="px-1.5 py-0.5 rounded bg-[#FEF2F2] text-[#991B1B] text-[10px]">
                                  {t}
                                </span>
                              ))}
                            </div>
                          )}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* TAB 2: UPLOAD EXCEL / CSV */}
      {tab === "UPLOAD" && (
        <div className="space-y-6">
          <div className="surface-card rounded-2xl p-6 border border-[#CBB79B] space-y-5">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div>
                <h2 className="font-display text-xl font-semibold text-[#1E1F21]">
                  Bulk Student Roster Upload (Excel `.xlsx` or `.csv`)
                </h2>
                <p className="text-xs sm:text-sm text-[#5C4F3E] mt-1">
                  Uploading a sheet automatically creates platform accounts, maps students to their Department/Stream, Year/Class &amp; Section, and emails login credentials to each student.
                </p>
              </div>
              <button
                type="button"
                onClick={downloadSampleCsv}
                className="h-9 px-3.5 rounded-lg border border-[#CBB79B] bg-[#FDFBF6] hover:bg-[#E8DBC6] text-xs font-medium text-[#3B3124] flex items-center gap-1.5 shrink-0 transition-colors"
              >
                <FileSpreadsheet className="w-3.5 h-3.5" />
                Download Sample CSV
              </button>
            </div>

            <label className="block border-2 border-dashed border-[#CBB79B] hover:border-[#3B3124] bg-[#F9F5EA] hover:bg-[#E8DBC6]/45 rounded-xl p-8 text-center cursor-pointer transition-colors">
              <input
                type="file"
                accept=".xlsx,.csv"
                onChange={handleUploadFile}
                disabled={uploading}
                className="hidden"
              />
              <div className="flex flex-col items-center gap-2">
                <Upload className="w-7 h-7 text-[#3B3124]" strokeWidth={1.5} />
                <div className="text-sm font-medium text-[#1E1F21]">
                  {uploading ? "Creating accounts and emailing credentials..." : "Click to upload Student Excel (.xlsx) or CSV (.csv)"}
                </div>
                <div className="text-xs text-[#857561]">
                  Flexible columns supported: Roll No, Name, Email, {isSchool ? "Stream, Class, Section" : "Department, Year, Section"}, Phone, City
                </div>
              </div>
            </label>

            {uploadResult && (
              <div className="p-5 rounded-xl bg-[#F9F5EA] border border-[#CBB79B] space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2 text-sm font-semibold text-[#2F5E41]">
                    <MailCheck className="w-4 h-4" />
                    Imported {uploadResult.total_rows} rows • {uploadResult.created_accounts} new accounts provisioned • {uploadResult.emails_dispatched} credential emails dispatched
                  </div>
                </div>

                {uploadResult.credential_previews.length > 0 && (
                  <div className="space-y-2">
                    <div className="text-xs font-medium text-[#5C4F3E]">
                      Emailed Credentials Preview (Students sign in at /auth using Email + Temp Password or Email OTP):
                    </div>
                    <div className="overflow-x-auto rounded-lg border border-[#CBB79B]">
                      <table className="w-full text-left text-xs font-mono">
                        <thead className="bg-[#E8DBC6]/70 text-[#3B3124]">
                          <tr>
                            <th className="p-2">Name</th>
                            <th className="p-2">Email</th>
                            <th className="p-2">Cohort</th>
                            <th className="p-2">Temporary Password</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-[#CBB79B]/40 bg-[#FDFBF6]">
                          {uploadResult.credential_previews.map((c) => (
                            <tr key={c.email}>
                              <td className="p-2 font-sans text-[#1E1F21]">{c.full_name}</td>
                              <td className="p-2 text-[#3B3124]">{c.email}</td>
                              <td className="p-2 font-sans text-[#5C4F3E]">{c.cohort}</td>
                              <td className="p-2 font-semibold text-[#8C5A1E]">{c.temp_password}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                )}
              </div>
            )}

            {/* Import History */}
            {data.import_batches.length > 0 && (
              <div className="space-y-2 pt-2">
                <h3 className="font-display text-sm font-semibold text-[#1E1F21]">Past Roster Uploads</h3>
                <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
                  {data.import_batches.map((b) => (
                    <div key={b.id} className="p-3.5 rounded-xl bg-[#F9F5EA] border border-[#CBB79B]/60 text-xs space-y-1">
                      <div className="font-medium text-[#1E1F21] truncate">{b.file_name}</div>
                      <div className="font-mono text-[#5C4F3E]">
                        {b.total_rows} rows • {b.created_accounts} new • {b.linked_accounts} updated
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB 3: TPO CAMPUS DRIVE INVITES (College Only) */}
      {tab === "INVITES" && !isSchool && (
        <div className="surface-card rounded-2xl p-6 border border-[#CBB79B] space-y-4">
          <div>
            <h2 className="font-display text-xl font-semibold text-[#1E1F21]">
              Incoming Company Campus Drive Invites
            </h2>
            <p className="text-xs sm:text-sm text-[#5C4F3E] mt-1">
              Companies matching your verified students send drive requests here—you decide whether to approve and share your eligible shortlist.
            </p>
          </div>
          {data.drive_invites.length === 0 ? (
            <div className="p-6 rounded-xl bg-[#F9F5EA] border border-[#CBB79B]/60 text-xs text-[#857561]">
              No incoming company invites yet.
            </div>
          ) : (
            <div className="space-y-3">
              {data.drive_invites.map((inv) => (
                <div
                  key={inv.id}
                  className="p-4 rounded-xl bg-[#F9F5EA] border border-[#CBB79B] flex flex-col sm:flex-row sm:items-center justify-between gap-4"
                >
                  <div className="space-y-1 text-xs">
                    <div className="flex items-center gap-2">
                      <span className="font-display text-base font-semibold text-[#1E1F21]">{inv.company_name}</span>
                      <span className="px-2 py-0.5 rounded bg-[#E8DBC6] text-[#3B3124] font-mono">
                        {inv.status}
                      </span>
                    </div>
                    <div className="text-[#3B3124] font-medium">
                      Role: {inv.role_title} • Min theAIScore: {inv.min_ai_score}% • Eligible Batch Count: {inv.eligible_count}
                    </div>
                    <p className="text-[#5C4F3E]">{inv.message_to_tpo}</p>
                  </div>
                  {inv.status === "PENDING" && (
                    <div className="flex gap-2 shrink-0">
                      <button
                        type="button"
                        onClick={() => void handleInviteDecision(inv.id, "APPROVED")}
                        className="h-9 px-4 rounded-lg bg-[#3B3124] hover:bg-[#1E1F21] text-xs font-medium text-[#F9F5EA]"
                      >
                        Approve &amp; Share Batch
                      </button>
                      <button
                        type="button"
                        onClick={() => void handleInviteDecision(inv.id, "DECLINED")}
                        className="h-9 px-3 rounded-lg border border-[#CBB79B] bg-[#FDFBF6] hover:bg-[#FEF2F2] text-xs text-[#991B1B]"
                      >
                        Decline
                      </button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* TAB 4: SETTINGS & COHORT MANAGEMENT */}
      {tab === "SETTINGS" && (
        <div className="grid lg:grid-cols-12 gap-6">
          <form onSubmit={handleSaveSettings} className="lg:col-span-6 surface-card rounded-2xl p-6 border border-[#CBB79B] space-y-4">
            <h2 className="font-display text-lg font-semibold text-[#1E1F21]">Institution Settings</h2>
            <div>
              <label className="block text-xs font-medium text-[#5C4F3E] mb-1">Institution Name</label>
              <input
                value={instName}
                onChange={(e) => setInstName(e.target.value)}
                className="w-full h-10 rounded-lg border border-[#CBB79B] bg-[#F9F5EA] px-3.5 text-sm text-[#1E1F21]"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-[#5C4F3E] mb-1">City</label>
              <input
                value={instCity}
                onChange={(e) => setInstCity(e.target.value)}
                className="w-full h-10 rounded-lg border border-[#CBB79B] bg-[#F9F5EA] px-3.5 text-sm text-[#1E1F21]"
              />
            </div>

            {isSchool ? (
              <div className="p-3.5 rounded-lg bg-[#E8DBC6]/60 border border-[#CBB79B] text-xs text-[#3B3124] flex items-center gap-2">
                <Lock className="w-4 h-4 text-[#2F5E41] shrink-0" />
                <span>School privacy mode is permanently locked to PRIVATE_ONLY (invisible to companies).</span>
              </div>
            ) : (
              <div>
                <label className="block text-xs font-medium text-[#5C4F3E] mb-1">Campus Hiring Visibility Mode</label>
                <select
                  value={hiringMode}
                  onChange={(e) => setHiringMode(e.target.value)}
                  className="w-full h-10 rounded-lg border border-[#CBB79B] bg-[#F9F5EA] px-3.5 text-sm text-[#1E1F21]"
                >
                  <option value="TPO_ROUTED_HIRING">TPO-Routed Hiring (Anonymized count + Invite via TPO)</option>
                  <option value="PRIVATE_ONLY">Private Campus Only (Hidden from public company search)</option>
                  <option value="OPEN_DIRECT_AFTER_GRADUATION">Open Direct After Graduation</option>
                </select>
              </div>
            )}

            {settingsMsg && <p className="text-xs text-[#2F5E41] font-medium">{settingsMsg}</p>}
            <button
              type="submit"
              disabled={savingSettings}
              className="h-10 px-5 rounded-lg bg-[#3B3124] hover:bg-[#1E1F21] text-xs font-medium text-[#F9F5EA] transition-colors"
            >
              {savingSettings ? "Saving..." : "Save Settings"}
            </button>
          </form>

          {!isSchool && (
            <div className="lg:col-span-6 surface-card rounded-2xl p-6 border border-[#CBB79B] space-y-4">
              <div className="flex items-center gap-2">
                <Users className="w-4 h-4 text-[#3B3124]" />
                <h2 className="font-display text-lg font-semibold text-[#1E1F21]">Cohorts &amp; Batch Rollover</h2>
              </div>
              <p className="text-xs text-[#5C4F3E]">
                When a 4th-year batch graduates, archive them to move consenting graduates into the Alumni pool cleanly.
              </p>
              <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
                {data.facets.cohorts.map((c) => (
                  <div
                    key={c.id}
                    className="p-3 rounded-lg bg-[#F9F5EA] border border-[#CBB79B]/60 flex items-center justify-between gap-2 text-xs"
                  >
                    <div>
                      <span className="font-medium text-[#1E1F21]">
                        {c.department_or_stream} • {c.year_or_class} • Sec {c.section}
                      </span>
                    </div>
                    {c.is_archived ? (
                      <span className="px-2 py-0.5 rounded bg-[#E8DBC6] text-[#5C4F3E] font-mono text-[10px]">
                        ARCHIVED ALUMNI
                      </span>
                    ) : (
                      <button
                        type="button"
                        onClick={() => void handleArchiveCohort(c.id)}
                        className="px-2.5 py-1 rounded border border-[#CBB79B] bg-[#FDFBF6] hover:bg-[#E8DBC6] text-[#3B3124] flex items-center gap-1"
                      >
                        <Archive className="w-3 h-3" /> Rollover Alumni
                      </button>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
