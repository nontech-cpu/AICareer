import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  Briefcase,
  Download,
  Eye,
  FileSpreadsheet,
  Lock,
  MapPin,
  Search,
  ShieldCheck,
} from "lucide-react";

interface TalentRow {
  id: string;
  alias: string;
  realName: string;
  email: string;
  city: string;
  expYears: number;
  roleMatch: string;
  theAIScore: number;
  claimedScore: number;
  subtopicA: { label: string; score: number };
  subtopicB: { label: string; score: number };
  copyRisk: "LOW" | "MEDIUM";
  defenseNote: string;
}

const JD_PRESETS = [
  {
    label: "Data Engineer • Jaipur • 2–3 yrs",
    jd: "Looking for a Data Engineer in Jaipur with 2–3 years experience. Must have strong SQL Optimization, PySpark, and ETL Pipelines.",
    city: "Jaipur",
    expRange: "2–3 yrs",
    subtopics: ["SQL Optimization", "PySpark", "ETL Pipelines"],
    rows: [
      {
        id: "de1",
        alias: "Candidate #1042",
        realName: "Pranav Rathore",
        email: "pranav.de@example.com",
        city: "Jaipur",
        expYears: 2.6,
        roleMatch: "Data Engineer",
        theAIScore: 86,
        claimedScore: 80,
        subtopicA: { label: "SQL", score: 91 },
        subtopicB: { label: "PySpark", score: 84 },
        copyRisk: "LOW" as const,
        defenseNote: "Explained partition skew mitigation & window functions clearly without pasting.",
      },
      {
        id: "de2",
        alias: "Candidate #1089",
        realName: "Neha Shekhawat",
        email: "neha.data@example.com",
        city: "Jaipur (Relocate)",
        expYears: 2.2,
        roleMatch: "Data Engineer",
        theAIScore: 79,
        claimedScore: 76,
        subtopicA: { label: "SQL", score: 82 },
        subtopicB: { label: "PySpark", score: 77 },
        copyRisk: "LOW" as const,
        defenseNote: "Defended incremental CDC pipeline trade-offs in Feynman cross-exam.",
      },
      {
        id: "de3",
        alias: "Candidate #1124",
        realName: "Vikram Jain",
        email: "vikram.j@example.com",
        city: "Jaipur",
        expYears: 3.0,
        roleMatch: "Data Engineer",
        theAIScore: 42,
        claimedScore: 92,
        subtopicA: { label: "SQL", score: 48 },
        subtopicB: { label: "PySpark", score: 36 },
        copyRisk: "MEDIUM" as const,
        defenseNote: "High claimed resume score (92%), but failed unseen Spark join optimization probe.",
      },
    ],
  },
  {
    label: "Python & AI Engineer • Bengaluru • 1–3 yrs",
    jd: "Hiring an AI / ML Engineer in Bengaluru with 1–3 years experience in Python, RAG / LLM Evaluation, and Vector Search.",
    city: "Bengaluru",
    expRange: "1–3 yrs",
    subtopics: ["Python", "RAG & LLM Eval", "Vector Indexing"],
    rows: [
      {
        id: "ai1",
        alias: "Candidate #2014",
        realName: "Riya Deshmukh",
        email: "riya.ai@example.com",
        city: "Bengaluru",
        expYears: 2.0,
        roleMatch: "AI / ML Engineer",
        theAIScore: 88,
        claimedScore: 82,
        subtopicA: { label: "Python", score: 90 },
        subtopicB: { label: "RAG Eval", score: 86 },
        copyRisk: "LOW" as const,
        defenseNote: "Built live chunking + retrieval recall metric with clean complexity breakdown.",
      },
      {
        id: "ai2",
        alias: "Candidate #2057",
        realName: "Arjun Menon",
        email: "arjun.ml@example.com",
        city: "Bengaluru",
        expYears: 1.5,
        roleMatch: "AI / ML Engineer",
        theAIScore: 74,
        claimedScore: 70,
        subtopicA: { label: "Python", score: 78 },
        subtopicB: { label: "RAG Eval", score: 71 },
        copyRisk: "LOW" as const,
        defenseNote: "Clear explanation of cosine vs hybrid BM25 retrieval trade-offs.",
      },
    ],
  },
  {
    label: "Performance Marketing • Remote • 2+ yrs",
    jd: "Need a Growth & Performance Marketing Specialist (Remote, 2+ years) skilled in Technical SEO, Funnel Attribution, and ROAS Math.",
    city: "Remote / India",
    expRange: "2+ yrs",
    subtopics: ["Technical SEO", "Funnel Attribution", "ROAS / CAC Math"],
    rows: [
      {
        id: "mk1",
        alias: "Candidate #3091",
        realName: "Sanya Kapoor",
        email: "sanya.growth@example.com",
        city: "Remote (Delhi NCR)",
        expYears: 2.5,
        roleMatch: "Performance Marketing",
        theAIScore: 83,
        claimedScore: 78,
        subtopicA: { label: "SEO", score: 85 },
        subtopicB: { label: "Attribution", score: 81 },
        copyRisk: "LOW" as const,
        defenseNote: "Defended LTV:CAC payback sensitivity and crawl budget optimization cleanly.",
      },
      {
        id: "mk2",
        alias: "Candidate #3118",
        realName: "Devansh Tiwari",
        email: "devansh.mkt@example.com",
        city: "Remote (Pune)",
        expYears: 3.0,
        roleMatch: "Performance Marketing",
        theAIScore: 75,
        claimedScore: 84,
        subtopicA: { label: "SEO", score: 79 },
        subtopicB: { label: "Attribution", score: 72 },
        copyRisk: "LOW" as const,
        defenseNote: "Solid channel mix breakdown in Stage 2 cross-examination.",
      },
    ],
  },
];

export function CompanyHiringPage() {
  const [presetIdx, setPresetIdx] = useState(0);
  const [jdText, setJdText] = useState(JD_PRESETS[0].jd);
  const [revealedIds, setRevealedIds] = useState<string[]>([]);
  const [exportMsg, setExportMsg] = useState<string | null>(null);

  const activePreset = JD_PRESETS[presetIdx];

  // Dynamic lightweight reflection if user edits the JD city/text live in preview
  const extractedMeta = useMemo(() => {
    const lower = jdText.toLowerCase();
    let city = activePreset.city;
    if (lower.includes("jaipur")) city = "Jaipur";
    else if (lower.includes("bengaluru") || lower.includes("bangalore")) city = "Bengaluru";
    else if (lower.includes("delhi")) city = "Delhi NCR";
    else if (lower.includes("mumbai")) city = "Mumbai";
    else if (lower.includes("remote")) city = "Remote";

    return {
      city,
      expRange: activePreset.expRange,
      subtopics: activePreset.subtopics,
    };
  }, [jdText, activePreset]);

  const toggleReveal = (id: string) => {
    setRevealedIds((prev) => (prev.includes(id) ? prev : [...prev, id]));
  };

  return (
    <div className="space-y-12 pb-10 animate-fade-up">
      {/* Header Hero */}
      <section className="space-y-5 pt-4 max-w-4xl">
        <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-[#E8DBC6] border border-[#CBB79B] text-xs font-mono text-[#3B3124]">
          <Briefcase className="w-3.5 h-3.5" strokeWidth={1.5} />
          <span>For Hiring Companies &amp; Talent Teams</span>
        </div>

        <h1 className="font-display font-semibold text-3xl sm:text-4xl lg:text-[44px] text-[#1E1F21] leading-[1.12] tracking-tight">
          Paste your requirement document. Get a verified candidate sheet ranked by theAIScore.
        </h1>

        <p className="text-base text-[#5C4F3E] leading-relaxed max-w-2xl">
          Stop screening keyword-stuffed PDF resumes. Enter role, city, and experience requirements—our engine filters opt-in verified talent and returns a spreadsheet of exact subtopic scores, copy-risk signals, and reasoning proof.
        </p>

        <div className="flex flex-wrap items-center gap-3">
          <Link
            to="/auth?role=company"
            className="h-11 px-6 rounded-lg bg-[#3B3124] hover:bg-[#1E1F21] text-sm font-medium text-[#F9F5EA] flex items-center gap-2 transition-colors shadow-sm"
          >
            <span>Company login &amp; workspace</span>
            <ArrowRight className="w-4 h-4" strokeWidth={1.5} />
          </Link>
          <Link
            to="/campus"
            className="h-11 px-5 rounded-lg border border-[#CBB79B] bg-[#FDFBF6] hover:bg-[#E8DBC6] text-sm font-medium text-[#3B3124] hover:text-[#1E1F21] flex items-center transition-colors"
          >
            For Colleges &amp; Schools →
          </Link>
        </div>
      </section>

      {/* Interactive Paste-JD -> Live Candidate Spreadsheet Simulator */}
      <section className="surface-card rounded-2xl p-5 sm:p-7 border border-[#CBB79B] space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-[#CBB79B]/55">
          <div>
            <div className="font-mono text-xs text-[#8C5A1E]">Live Interactive Simulator</div>
            <h2 className="font-display text-xl font-semibold text-[#1E1F21]">
              JD Requirement Extractor → Verified Candidate Spreadsheet
            </h2>
          </div>
          <div className="flex flex-wrap gap-2">
            {JD_PRESETS.map((p, idx) => (
              <button
                key={p.label}
                type="button"
                onClick={() => {
                  setPresetIdx(idx);
                  setJdText(p.jd);
                  setExportMsg(null);
                }}
                className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition-colors ${
                  idx === presetIdx
                    ? "bg-[#3B3124] border-[#3B3124] text-[#F9F5EA]"
                    : "bg-[#F9F5EA] border-[#CBB79B] text-[#5C4F3E] hover:bg-[#E8DBC6] hover:text-[#1E1F21]"
                }`}
              >
                {p.label}
              </button>
            ))}
          </div>
        </div>

        {/* JD Input + Extracted Filters */}
        <div className="grid lg:grid-cols-12 gap-5 items-start">
          <div className="lg:col-span-6 space-y-2">
            <label className="block text-xs font-medium text-[#1E1F21]">
              1. Paste JD or requirement note (try editing city or skills)
            </label>
            <textarea
              rows={4}
              value={jdText}
              onChange={(e) => setJdText(e.target.value)}
              className="w-full rounded-xl border border-[#CBB79B] bg-[#F9F5EA] p-3.5 text-sm text-[#1E1F21] focus:border-[#3B3124] focus:outline-none leading-relaxed"
            />
          </div>

          <div className="lg:col-span-6 p-4 rounded-xl bg-[#F9F5EA] border border-[#CBB79B]/70 space-y-3">
            <div className="text-xs font-medium text-[#1E1F21] flex items-center gap-1.5">
              <Search className="w-3.5 h-3.5 text-[#3B3124]" />
              2. Structured query extracted by AI
            </div>
            <div className="grid grid-cols-2 gap-2.5 text-xs">
              <div className="p-2.5 rounded-lg bg-[#FDFBF6] border border-[#CBB79B]/55">
                <span className="text-[#857561] block">Target Location</span>
                <span className="font-mono font-medium text-[#1E1F21] flex items-center gap-1 mt-0.5">
                  <MapPin className="w-3 h-3 text-[#3B3124]" /> {extractedMeta.city}
                </span>
              </div>
              <div className="p-2.5 rounded-lg bg-[#FDFBF6] border border-[#CBB79B]/55">
                <span className="text-[#857561] block">Experience Filter</span>
                <span className="font-mono font-medium text-[#1E1F21] mt-0.5 block">{extractedMeta.expRange}</span>
              </div>
            </div>
            <div className="flex flex-wrap gap-1.5 items-center text-xs">
              <span className="text-[#857561]">Subtopics tested:</span>
              {extractedMeta.subtopics.map((st) => (
                <span
                  key={st}
                  className="px-2 py-0.5 rounded bg-[#E8DBC6] border border-[#CBB79B] text-[#3B3124] font-mono text-[11px]"
                >
                  {st}
                </span>
              ))}
            </div>
          </div>
        </div>

        {/* Excel / Google Sheet Candidate Grid */}
        <div className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="text-xs font-medium text-[#1E1F21] flex items-center gap-2">
              <FileSpreadsheet className="w-4 h-4 text-[#3B3124]" />
              <span>3. Live Ranked Candidate Sheet (Sorted by Verified theAIScore)</span>
            </div>
            <button
              type="button"
              onClick={() =>
                setExportMsg(
                  `Spreadsheet exported (${activePreset.rows.length} rows ranked by theAIScore for ${extractedMeta.city}).`
                )
              }
              className="h-8 px-3 rounded-lg border border-[#CBB79B] bg-[#FDFBF6] hover:bg-[#E8DBC6] text-xs font-medium text-[#3B3124] flex items-center gap-1.5 transition-colors"
            >
              <Download className="w-3.5 h-3.5" />
              Export Excel / Google Sheet
            </button>
          </div>

          {exportMsg && (
            <div className="p-2.5 rounded-lg bg-[#F3F6F1] border border-[#2F5E41]/30 text-xs text-[#2F5E41]">
              {exportMsg}
            </div>
          )}

          <div className="overflow-x-auto rounded-xl border border-[#CBB79B]">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="bg-[#E8DBC6]/75 border-b border-[#CBB79B] text-[#3B3124] font-mono">
                  <th className="py-2.5 px-3">Candidate</th>
                  <th className="py-2.5 px-3">City / Exp</th>
                  <th className="py-2.5 px-3">theAIScore</th>
                  <th className="py-2.5 px-3">Claimed</th>
                  <th className="py-2.5 px-3">Subtopic Proof</th>
                  <th className="py-2.5 px-3">Copy Risk &amp; Reasoning</th>
                  <th className="py-2.5 px-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#CBB79B]/50 bg-[#FDFBF6]">
                {activePreset.rows.map((row: TalentRow) => {
                  const revealed = revealedIds.includes(row.id);
                  return (
                    <tr key={row.id} className="hover:bg-[#F9F5EA]/80 transition-colors">
                      <td className="py-3 px-3">
                        <div className="font-medium text-[#1E1F21]">
                          {revealed ? row.realName : row.alias}
                        </div>
                        <div className="text-[11px] font-mono text-[#857561]">
                          {revealed ? row.email : "Masked until unlocked"}
                        </div>
                      </td>
                      <td className="py-3 px-3 text-[#5C4F3E] font-mono tabular-nums">
                        <div>{row.city}</div>
                        <div className="text-[11px] text-[#857561]">{row.expYears} yrs</div>
                      </td>
                      <td className="py-3 px-3 font-mono font-semibold text-sm tabular-nums">
                        <span className={row.theAIScore >= 70 ? "text-[#2F5E41]" : "text-[#991B1B]"}>
                          {row.theAIScore}%
                        </span>
                      </td>
                      <td className="py-3 px-3 font-mono text-[#8C5A1E] tabular-nums">{row.claimedScore}%</td>
                      <td className="py-3 px-3 font-mono tabular-nums text-[#3B3124]">
                        <div>
                          {row.subtopicA.label}: <strong>{row.subtopicA.score}%</strong>
                        </div>
                        <div>
                          {row.subtopicB.label}: <strong>{row.subtopicB.score}%</strong>
                        </div>
                      </td>
                      <td className="py-3 px-3 max-w-xs">
                        <span
                          className={`inline-block px-1.5 py-0.5 rounded font-mono text-[10px] border mb-1 ${
                            row.copyRisk === "LOW"
                              ? "bg-[#2F5E41]/10 text-[#2F5E41] border-[#2F5E41]/25"
                              : "bg-[#FEF2F2] text-[#991B1B] border-[#991B1B]/25"
                          }`}
                        >
                          {row.copyRisk} COPY RISK
                        </span>
                        <div className="text-[11px] text-[#5C4F3E] leading-snug">{row.defenseNote}</div>
                      </td>
                      <td className="py-3 px-3 text-right">
                        <button
                          type="button"
                          onClick={() => toggleReveal(row.id)}
                          className={`px-3 py-1.5 rounded-lg text-[11px] font-medium inline-flex items-center gap-1 transition-colors ${
                            revealed
                              ? "bg-[#E8DBC6] text-[#1E1F21] border border-[#CBB79B]"
                              : "bg-[#3B3124] hover:bg-[#1E1F21] text-[#F9F5EA]"
                          }`}
                        >
                          <Eye className="w-3 h-3" />
                          {revealed ? "Unlocked" : "Reveal Contact"}
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>

        {/* Strict Minor & Privacy Wall Notice */}
        <div className="p-4 rounded-xl bg-[#E8DBC6]/50 border border-[#CBB79B] flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs text-[#3B3124]">
          <div className="flex items-start sm:items-center gap-2.5">
            <ShieldCheck className="w-4 h-4 text-[#2F5E41] shrink-0" />
            <span>
              <strong>Strict Database Partitioning:</strong> Only opt-in College (3rd/4th year) &amp; Professional users appear in company sheets. School (Class 10–12) cohorts are blocked at the DB layer.
            </span>
          </div>
          <span className="font-mono text-[11px] flex items-center gap-1 text-[#5C4F3E] shrink-0">
            <Lock className="w-3 h-3" /> Opt-In Only
          </span>
        </div>
      </section>
    </div>
  );
}
