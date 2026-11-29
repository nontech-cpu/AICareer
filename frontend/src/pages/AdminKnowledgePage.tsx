import { useEffect, useState } from "react";
import { apiFetch } from "../api/client";
import { CreativeLoader } from "../components/CreativeLoader";

export function AdminKnowledgePage() {
  const [data, setData] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiFetch("/admin/knowledge")
      .then(setData)
      .catch((e) => setError((e as Error).message));
  }, []);

  if (error) {
    return (
      <div className="p-4 rounded-lg bg-[#FEF2F2] border border-[#991B1B]/30 text-[#991B1B] text-sm">
        {error}
      </div>
    );
  }
  if (!data) return <CreativeLoader variant="panel" label="Loading career knowledge catalog..." />;

  return (
    <div className="space-y-6 animate-fade-up">
      <div>
        <h1 className="font-display text-2xl sm:text-3xl font-semibold text-[#1E1F21]">Career knowledge catalog</h1>
        <p className="text-sm text-[#5C4F3E] mt-1">Database roles, scoring weights, and verified skill concepts.</p>
      </div>
      <div className="grid md:grid-cols-2 gap-6">
        <div className="surface-card rounded-xl p-6 space-y-3">
          <h2 className="font-display text-lg font-semibold text-[#1E1F21]">Career roles ({data.roles.length})</h2>
          {data.roles.map((r: any) => (
            <div key={r.id} className="p-3.5 rounded-lg bg-[#F9F5EA] border border-[#CBB79B]/55 text-xs space-y-1">
              <div className="font-medium text-[#3B3124]">{r.title} ({r.category})</div>
              <div className="text-[#5C4F3E] font-mono tabular-nums">Weights: {JSON.stringify(r.scoring_weights)}</div>
            </div>
          ))}
        </div>
        <div className="surface-card rounded-xl p-6 space-y-3">
          <h2 className="font-display text-lg font-semibold text-[#1E1F21]">Skills and star concepts ({data.skills.length})</h2>
          {data.skills.map((s: any) => (
            <div key={s.id} className="p-3.5 rounded-lg bg-[#F9F5EA] border border-[#CBB79B]/55 text-xs space-y-1">
              <div className="font-medium text-[#1E1F21]">
                {s.name} <span className="font-mono text-[#3B3124]">[{s.assessment_mode}]</span>
              </div>
              <div className="text-[#5C4F3E]">Concepts: {(s.concepts || []).join(", ")}</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
