import { useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  Building2,
  CheckCircle2,
  Download,
  FileSpreadsheet,
  GraduationCap,
  Lock,
  School,
  ShieldCheck,
  Users,
} from "lucide-react";

type CampusMode = "COLLEGE" | "SCHOOL";

interface RosterRow {
  id: string;
  name: string;
  cohort: string;
  claimed: number;
  verified: number;
  copyRisk: "LOW" | "MEDIUM";
  weakTopic: string;
  readiness: string;
}

const COLLEGE_ROSTER: RosterRow[] = [
  {
    id: "c1",
    name: "Rohan Verma",
    cohort: "CSE • 4th Year • Sec A",
    claimed: 84,
    verified: 81,
    copyRisk: "LOW",
    weakTopic: "Graph DP",
    readiness: "Interview Ready",
  },
  {
    id: "c2",
    name: "Ananya Joshi",
    cohort: "AI & ML • 4th Year • Sec B",
    claimed: 90,
    verified: 34,
    copyRisk: "MEDIUM",
    weakTopic: "SQL Joins & Windowing",
    readiness: "Needs Practice",
  },
  {
    id: "c3",
    name: "Karan Patel",
    cohort: "CSE • 3rd Year • Sec A",
    claimed: 62,
    verified: 76,
    copyRisk: "LOW",
    weakTopic: "System Caching",
    readiness: "Rising Fast",
  },
  {
    id: "c4",
    name: "Meera Nair",
    cohort: "MBA Analytics • 2nd Year",
    claimed: 75,
    verified: 79,
    copyRisk: "LOW",
    weakTopic: "Cohort Retention Math",
    readiness: "Interview Ready",
  },
];

const SCHOOL_ROSTER: RosterRow[] = [
  {
    id: "s1",
    name: "Aditya Kulkarni",
    cohort: "Class 12 • Science (PCM) • Sec A",
    claimed: 82,
    verified: 78,
    copyRisk: "LOW",
    weakTopic: "Definite Integration",
    readiness: "On Track",
  },
  {
    id: "s2",
    name: "Sneha Gupta",
    cohort: "Class 12 • Commerce • Sec B",
    claimed: 88,
    verified: 41,
    copyRisk: "LOW",
    weakTopic: "Cash Flow Ratios",
    readiness: "Needs Revision",
  },
  {
    id: "s3",
    name: "Kabir Singh",
    cohort: "Class 10 • Board Batch • Sec A",
    claimed: 65,
    verified: 73,
    copyRisk: "LOW",
    weakTopic: "Ohm's Law & Circuits",
    readiness: "Strong Concepts",
  },
  {
    id: "s4",
    name: "Diya Sharma",
    cohort: "Class 10 • Board Batch • Sec C",
    claimed: 70,
    verified: 68,
    copyRisk: "LOW",
    weakTopic: "Quadratic Applications",
    readiness: "On Track",
  },
];

export function CampusLandingPage() {
  const [mode, setMode] = useState<CampusMode>("COLLEGE");
  const [selectedFilter, setSelectedFilter] = useState<string>("ALL");
  const [exportNotice, setExportNotice] = useState<string | null>(null);

  const rows = mode === "COLLEGE" ? COLLEGE_ROSTER : SCHOOL_ROSTER;
  const filters =
    mode === "COLLEGE"
      ? ["ALL", "4th Year", "3rd Year", "CSE", "AI & ML"]
      : ["ALL", "Class 12", "Class 10", "Science", "Commerce"];

  const visibleRows =
    selectedFilter === "ALL"
      ? rows
      : rows.filter((r) => r.cohort.toLowerCase().includes(selectedFilter.toLowerCase()));

  return (
    <div className="space-y-12 pb-10 animate-fade-up">
      {/* Hero Section */}
      <section className="grid lg:grid-cols-12 gap-8 lg:gap-10 items-center pt-4">
        <div className="lg:col-span-6 space-y-5">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-[#E8DBC6] border border-[#CBB79B] text-xs font-mono text-[#3B3124]">
            <Building2 className="w-3.5 h-3.5" strokeWidth={1.5} />
            <span>For Colleges, Universities &amp; Schools</span>
          </div>

          <h1 className="font-display font-semibold text-3xl sm:text-4xl lg:text-[44px] text-[#1E1F21] leading-[1.12] tracking-tight">
            Onboard 10,000 students in 5 minutes. Track real readiness, not resume claims.
          </h1>

          <p className="text-base text-[#5C4F3E] leading-relaxed max-w-xl">
            Manage your entire 3rd &amp; 4th year placement cohorts—or Class 10 &amp; 12 board sections—in one department-wise dashboard powered by paste-blocked <strong className="font-semibold text-[#1E1F21]">theAIScore</strong> verification.
          </p>

          <div className="flex flex-wrap items-center gap-3 pt-1">
            <Link
              to="/auth?role=campus"
              className="h-11 px-6 rounded-lg bg-[#3B3124] hover:bg-[#1E1F21] text-sm font-medium text-[#F9F5EA] flex items-center gap-2 transition-colors shadow-sm"
            >
              <span>Request campus or school plan</span>
              <ArrowRight className="w-4 h-4" strokeWidth={1.5} />
            </Link>
            <Link
              to="/hire"
              className="h-11 px-5 rounded-lg border border-[#CBB79B] bg-[#FDFBF6] hover:bg-[#E8DBC6] text-sm font-medium text-[#3B3124] hover:text-[#1E1F21] flex items-center transition-colors"
            >
              See company hiring view →
            </Link>
          </div>

          <div className="flex flex-wrap gap-5 pt-2 text-xs text-[#857561]">
            <span className="flex items-center gap-1.5">
              <FileSpreadsheet className="w-4 h-4 text-[#3B3124]" strokeWidth={1.5} /> 1-click ERP CSV import
            </span>
            <span className="flex items-center gap-1.5">
              <Lock className="w-4 h-4 text-[#2F5E41]" strokeWidth={1.5} /> School minors strictly isolated from companies
            </span>
          </div>
        </div>

        {/* Interactive Live Cohort Ledger Demo */}
        <div className="lg:col-span-6">
          <div className="surface-card rounded-2xl p-5 sm:p-6 border border-[#CBB79B] space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-[#CBB79B]/55">
              <div className="inline-flex p-1 rounded-lg bg-[#E8DBC6]/70 border border-[#CBB79B]">
                <button
                  type="button"
                  onClick={() => {
                    setMode("COLLEGE");
                    setSelectedFilter("ALL");
                    setExportNotice(null);
                  }}
                  className={`px-3 py-1.5 rounded-md text-xs font-medium flex items-center gap-1.5 transition-colors ${
                    mode === "COLLEGE" ? "bg-[#3B3124] text-[#F9F5EA]" : "text-[#5C4F3E] hover:text-[#1E1F21]"
                  }`}
                >
                  <GraduationCap className="w-3.5 h-3.5" />
                  College (3rd &amp; 4th Yr)
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setMode("SCHOOL");
                    setSelectedFilter("ALL");
                    setExportNotice(null);
                  }}
                  className={`px-3 py-1.5 rounded-md text-xs font-medium flex items-center gap-1.5 transition-colors ${
                    mode === "SCHOOL" ? "bg-[#3B3124] text-[#F9F5EA]" : "text-[#5C4F3E] hover:text-[#1E1F21]"
                  }`}
                >
                  <School className="w-3.5 h-3.5" />
                  School (Class 10 &amp; 12)
                </button>
              </div>

              <span className="font-mono text-[11px] px-2.5 py-1 rounded bg-[#F9F5EA] border border-[#CBB79B] text-[#5C4F3E]">
                Interactive preview
              </span>
            </div>

            {/* Filters */}
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap gap-1.5">
                {filters.map((f) => (
                  <button
                    key={f}
                    type="button"
                    onClick={() => setSelectedFilter(f)}
                    className={`px-2.5 py-1 rounded-md text-xs font-medium border transition-colors ${
                      selectedFilter === f
                        ? "bg-[#E8DBC6] border-[#3B3124] text-[#1E1F21]"
                        : "bg-[#F9F5EA] border-[#CBB79B]/70 text-[#5C4F3E] hover:bg-[#E8DBC6]/60"
                    }`}
                  >
                    {f}
                  </button>
                ))}
              </div>
              <button
                type="button"
                onClick={() =>
                  setExportNotice(
                    mode === "COLLEGE"
                      ? `Sample CSV preview ready: ${visibleRows.length} verified placement records exported.`
                      : `Sample School report ready: ${visibleRows.length} student board progress rows exported.`
                  )
                }
                className="px-3 py-1.5 rounded-lg border border-[#CBB79B] bg-[#FDFBF6] hover:bg-[#E8DBC6] text-xs font-medium text-[#3B3124] flex items-center gap-1.5 transition-colors"
              >
                <Download className="w-3.5 h-3.5" />
                Export CSV
              </button>
            </div>

            {exportNotice && (
              <div className="p-2.5 rounded-lg bg-[#F3F6F1] border border-[#2F5E41]/30 text-xs text-[#2F5E41]">
                {exportNotice}
              </div>
            )}

            {/* Roster Rows */}
            <div className="space-y-2">
              {visibleRows.map((row) => (
                <div
                  key={row.id}
                  className="p-3 rounded-xl bg-[#F9F5EA] border border-[#CBB79B]/60 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs"
                >
                  <div>
                    <div className="font-medium text-[#1E1F21]">{row.name}</div>
                    <div className="text-[#857561]">{row.cohort}</div>
                    <div className="text-[11px] text-[#5C4F3E] mt-0.5">Focus gap: {row.weakTopic}</div>
                  </div>
                  <div className="flex items-center gap-3 shrink-0 font-mono tabular-nums">
                    <div className="text-right">
                      <div className="text-[10px] text-[#857561]">Claimed</div>
                      <div className="text-[#8C5A1E] font-medium">{row.claimed}%</div>
                    </div>
                    <div className="text-right">
                      <div className="text-[10px] text-[#857561]">theAIScore</div>
                      <div className="text-[#1E1F21] font-semibold">{row.verified}%</div>
                    </div>
                    <span
                      className={`px-2 py-0.5 rounded text-[10px] border ${
                        row.verified >= 70
                          ? "bg-[#2F5E41]/10 text-[#2F5E41] border-[#2F5E41]/25"
                          : "bg-[#E8DBC6] text-[#8C5A1E] border-[#CBB79B]"
                      }`}
                    >
                      {row.readiness}
                    </span>
                  </div>
                </div>
              ))}
            </div>

            {mode === "SCHOOL" && (
              <div className="p-3 rounded-lg bg-[#E8DBC6]/55 border border-[#CBB79B] text-xs text-[#3B3124] flex items-center gap-2">
                <ShieldCheck className="w-4 h-4 text-[#2F5E41] shrink-0" />
                <span>School privacy lock active: Class 10 &amp; 12 student data never enters the company hiring pool.</span>
              </div>
            )}
          </div>
        </div>
      </section>

      {/* How 10,000 Students Onboard Without Manual Effort */}
      <section className="surface-card rounded-2xl p-6 sm:p-8 border border-[#CBB79B] space-y-6">
        <div className="space-y-1">
          <span className="font-mono text-xs text-[#8C5A1E]">Zero manual account creation</span>
          <h2 className="font-display text-2xl font-semibold text-[#1E1F21]">
            How a 10,000-student college or school goes live in 3 steps
          </h2>
        </div>

        <div className="grid md:grid-cols-3 gap-5">
          {[
            {
              step: "01",
              title: "1 Institution Admin + ERP CSV",
              desc: "We provision 1 TPO/Principal admin login. Upload your existing student sheet (Name, Email, Department/Stream, Year/Class, Section).",
            },
            {
              step: "02",
              title: "Students Auto-Link via Email OTP",
              desc: "Share one campus notice or join code. When a student logs in via Email OTP, they automatically map to their exact department and section.",
            },
            {
              step: "03",
              title: "Track Gaps & Roll Over Seats",
              desc: "Filter weak topics across sections, export verified placement shortlists, and archive graduating batches to reuse seats every year.",
            },
          ].map((item) => (
            <div key={item.step} className="p-5 rounded-xl bg-[#F9F5EA] border border-[#CBB79B]/65 space-y-2">
              <span className="font-mono text-xs text-[#3B3124] font-medium">{item.step}</span>
              <h3 className="font-display text-base font-semibold text-[#1E1F21]">{item.title}</h3>
              <p className="text-xs sm:text-sm text-[#5C4F3E] leading-relaxed">{item.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Role Hierarchy Comparison */}
      <section className="grid md:grid-cols-3 gap-6">
        {[
          {
            icon: Users,
            title: "Dean / TPO / Principal",
            points: [
              "Full campus view across all streams & years",
              "Claimed Score vs theAIScore gap radar",
              "1-click recruiter-ready shortlist export",
            ],
          },
          {
            icon: GraduationCap,
            title: "HOD / Section Coordinator",
            points: [
              "Scoped view for assigned class or section",
              "Spot weak concepts across 60 students fast",
              "Track mock test streaks and video progress",
            ],
          },
          {
            icon: CheckCircle2,
            title: "Student Workspace",
            points: [
              "Same personalized AI Chat + 1–5★ map",
              "Curated Study Room + Paste-Blocked Studio",
              "Optional opt-in for college placements",
            ],
          },
        ].map((card) => {
          const Icon = card.icon;
          return (
            <div key={card.title} className="surface-card rounded-xl p-6 border border-[#CBB79B]/70 space-y-3">
              <div className="w-9 h-9 rounded-lg bg-[#E8DBC6] border border-[#CBB79B] flex items-center justify-center text-[#3B3124]">
                <Icon className="w-4 h-4" strokeWidth={1.5} />
              </div>
              <h3 className="font-display text-lg font-semibold text-[#1E1F21]">{card.title}</h3>
              <ul className="space-y-1.5 text-xs sm:text-sm text-[#5C4F3E]">
                {card.points.map((p) => (
                  <li key={p} className="flex items-start gap-2">
                    <span className="text-[#3B3124] mt-1">•</span>
                    <span>{p}</span>
                  </li>
                ))}
              </ul>
            </div>
          );
        })}
      </section>
    </div>
  );
}
