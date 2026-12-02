import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Check, Trash2 } from "lucide-react";
import { apiFetch } from "../api/client";

interface ProfileResponse {
  profile: {
    college: string;
    degree: string;
    graduation_year: number | null;
    target_role_id: string | null;
    career_goals: string;
    city?: string;
    willing_to_relocate?: string[];
    experience_years?: number;
    work_mode_preference?: string;
    open_to_hire?: boolean;
    learner_segment?: string;
  };
  items: { id: string; item_type: string; title: string; source: string; confidence: number; confirmation_status: string }[];
  skills: { id: string; skill_id: string; skill_name: string; evidence_status: string }[];
  available_roles: { id: string; title: string; category: string; description: string }[];
  available_skills: { id: string; name: string; domain: string }[];
}

export function ProfileReviewPage() {
  const nav = useNavigate();
  const [data, setData] = useState<ProfileResponse | null>(null);
  const [college, setCollege] = useState("");
  const [degree, setDegree] = useState("");
  const [gradYear, setGradYear] = useState("");
  const [targetRoleId, setTargetRoleId] = useState("");
  const [goals, setGoals] = useState("");
  const [city, setCity] = useState("");
  const [expYears, setExpYears] = useState("0");
  const [workModePref, setWorkModePref] = useState("ANY");
  const [willingRelocate, setWillingRelocate] = useState(true);
  const [openToHire, setOpenToHire] = useState(true);
  const [selectedSkillIds, setSelectedSkillIds] = useState<string[]>([]);
  const [saving, setSaving] = useState(false);

  const load = async () => {
    const res = await apiFetch<ProfileResponse>("/profile");
    setData(res);
    setCollege(res.profile.college || "");
    setDegree(res.profile.degree || "");
    setGradYear(res.profile.graduation_year ? String(res.profile.graduation_year) : "");
    setTargetRoleId(res.profile.target_role_id || res.available_roles[0]?.id || "");
    setGoals(res.profile.career_goals || "");
    setCity(res.profile.city || "");
    setExpYears(res.profile.experience_years != null ? String(res.profile.experience_years) : "0");
    setWorkModePref(res.profile.work_mode_preference || "ANY");
    setWillingRelocate(res.profile.willing_to_relocate ? res.profile.willing_to_relocate.length > 0 : true);
    setOpenToHire(res.profile.learner_segment === "SCHOOL_STUDENT" ? false : (res.profile.open_to_hire ?? true));
    setSelectedSkillIds(res.skills.map((s) => s.skill_id));
  };

  useEffect(() => {
    void load();
  }, []);

  const toggleSkill = (id: string) => {
    setSelectedSkillIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const handleDeleteItem = async (id: string) => {
    await apiFetch(`/profile/items/${id}`, { method: "DELETE" });
    await load();
  };

  const handleConfirm = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await apiFetch("/profile/confirm", {
        method: "PUT",
        body: JSON.stringify({
          college,
          degree,
          graduation_year: gradYear ? Number(gradYear) : null,
          target_role_id: targetRoleId,
          career_goals: goals,
          claimed_skill_ids: selectedSkillIds,
          city,
          willing_to_relocate: willingRelocate ? ["Anywhere"] : [],
          experience_years: expYears ? Number(expYears) : 0,
          work_mode_preference: workModePref,
          open_to_hire: data?.profile.learner_segment === "SCHOOL_STUDENT" ? false : openToHire,
        }),
      });
      nav("/refine");
    } finally {
      setSaving(false);
    }
  };

  if (!data) return <p className="text-sm text-[#5C4F3E]">Loading profile...</p>;

  return (
    <div className="max-w-4xl mx-auto space-y-6 animate-fade-up">
      <div className="space-y-1">
        <h1 className="font-display text-2xl sm:text-3xl font-semibold text-[#1E1F21]">Review and confirm structured profile</h1>
        <p className="text-sm text-[#5C4F3E] leading-relaxed">
          Every fact tracks provenance and confidence. Claimed skills stay{" "}
          <span className="text-[#8C5A1E] font-mono text-xs px-1.5 py-0.5 rounded bg-[#E8DBC6] border border-[#CBB79B]">SELF_REPORTED</span>{" "}
          until practically verified.
        </p>
      </div>

      <form onSubmit={handleConfirm} className="space-y-6">
        <div className="surface-card rounded-xl p-6 grid sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-medium text-[#5C4F3E] mb-1.5">College or university</label>
            <input
              value={college}
              onChange={(e) => setCollege(e.target.value)}
              className="w-full h-10 rounded-lg border border-[#CBB79B] bg-[#F9F5EA] px-3.5 text-sm text-[#1E1F21] focus:border-[#3B3124] focus:outline-none"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-[#5C4F3E] mb-1.5">Degree and branch</label>
            <input
              value={degree}
              onChange={(e) => setDegree(e.target.value)}
              className="w-full h-10 rounded-lg border border-[#CBB79B] bg-[#F9F5EA] px-3.5 text-sm text-[#1E1F21] focus:border-[#3B3124] focus:outline-none"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-[#5C4F3E] mb-1.5">Graduation year</label>
            <input
              type="number"
              value={gradYear}
              onChange={(e) => setGradYear(e.target.value)}
              className="w-full h-10 rounded-lg border border-[#CBB79B] bg-[#F9F5EA] px-3.5 text-sm text-[#1E1F21] focus:border-[#3B3124] focus:outline-none tabular-nums"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-[#5C4F3E] mb-1.5">Target career role</label>
            <select
              value={targetRoleId}
              onChange={(e) => setTargetRoleId(e.target.value)}
              className="w-full h-10 rounded-lg border border-[#CBB79B] bg-[#F9F5EA] px-3.5 text-sm text-[#1E1F21] focus:border-[#3B3124] focus:outline-none"
            >
              {data.available_roles.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.title} ({r.category})
                </option>
              ))}
            </select>
          </div>
          <div className="sm:col-span-2">
            <label className="block text-xs font-medium text-[#5C4F3E] mb-1.5">Career goals</label>
            <textarea
              rows={2}
              value={goals}
              onChange={(e) => setGoals(e.target.value)}
              className="w-full rounded-lg border border-[#CBB79B] bg-[#F9F5EA] px-3.5 py-2.5 text-sm text-[#1E1F21] focus:border-[#3B3124] focus:outline-none"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-[#5C4F3E] mb-1.5">City / Preferred location</label>
            <input
              value={city}
              onChange={(e) => setCity(e.target.value)}
              placeholder="e.g., Jaipur"
              className="w-full h-10 rounded-lg border border-[#CBB79B] bg-[#F9F5EA] px-3.5 text-sm text-[#1E1F21] focus:border-[#3B3124] focus:outline-none"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium text-[#5C4F3E] mb-1.5">Experience (years)</label>
              <input
                type="number"
                step="0.5"
                min="0"
                value={expYears}
                onChange={(e) => setExpYears(e.target.value)}
                className="w-full h-10 rounded-lg border border-[#CBB79B] bg-[#F9F5EA] px-3.5 text-sm text-[#1E1F21] focus:border-[#3B3124] focus:outline-none tabular-nums"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-[#5C4F3E] mb-1.5">Work mode preference</label>
              <select
                value={workModePref}
                onChange={(e) => setWorkModePref(e.target.value)}
                className="w-full h-10 rounded-lg border border-[#CBB79B] bg-[#F9F5EA] px-2.5 text-xs text-[#1E1F21] focus:border-[#3B3124] focus:outline-none"
              >
                <option value="ANY">Any (WFH / WFO / Hybrid)</option>
                <option value="WFH">Work from Home (WFH)</option>
                <option value="WFO">Work from Office (WFO)</option>
                <option value="HYBRID">Hybrid</option>
              </select>
            </div>
          </div>
          <div className="sm:col-span-2 flex flex-wrap items-center gap-6 pt-1 text-xs text-[#1E1F21]">
            <label className="inline-flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={willingRelocate}
                onChange={(e) => setWillingRelocate(e.target.checked)}
                className="rounded border-[#CBB79B]"
              />
              <span>Willing to relocate for verified roles</span>
            </label>
            {data.profile.learner_segment === "SCHOOL_STUDENT" ? (
              <span className="font-mono text-[11px] text-[#2F5E41] px-2 py-0.5 rounded bg-[#E8DBC6] border border-[#CBB79B]">
                School Minor Privacy Lock: Hidden from Company Hiring
              </span>
            ) : (
              <label className="inline-flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={openToHire}
                  onChange={(e) => setOpenToHire(e.target.checked)}
                  className="rounded border-[#CBB79B]"
                />
                <span>Opt in to verified recruiter shortlists</span>
              </label>
            )}
          </div>
        </div>

        <div className="surface-card rounded-xl p-6 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="font-display text-lg font-semibold text-[#1E1F21]">Claimed skills (multi-select)</h2>
            <span className="text-xs font-mono text-[#3B3124] tabular-nums">{selectedSkillIds.length} selected</span>
          </div>
          <div className="flex flex-wrap gap-2">
            {data.available_skills.map((sk) => {
              const active = selectedSkillIds.includes(sk.id);
              return (
                <button
                  key={sk.id}
                  type="button"
                  onClick={() => toggleSkill(sk.id)}
                  className={`px-3.5 py-2 rounded-lg text-xs font-medium border flex items-center gap-2 transition-colors ${
                    active
                      ? "bg-[#E8DBC6] border-[#3B3124] text-[#1E1F21]"
                      : "bg-[#F9F5EA] border-[#CBB79B]/75 text-[#5C4F3E] hover:bg-[#E8DBC6]/70 hover:text-[#1E1F21]"
                  }`}
                >
                  <span className={`w-3.5 h-3.5 rounded flex items-center justify-center border ${active ? "bg-[#3B3124] border-[#3B3124] text-[#F9F5EA]" : "border-[#CBB79B] bg-[#FDFBF6]"}`}>
                    {active && <Check className="w-2.5 h-2.5" />}
                  </span>
                  {sk.name}
                </button>
              );
            })}
          </div>
        </div>

        <div className="surface-card rounded-xl p-6 space-y-3">
          <h2 className="font-display text-lg font-semibold text-[#1E1F21]">Extracted projects and activities ({data.items.length})</h2>
          {data.items.length === 0 ? (
            <p className="text-xs text-[#5C4F3E]">No items added yet; beginner profiles are completely valid.</p>
          ) : (
            <div className="space-y-2.5">
              {data.items.map((item) => (
                <div key={item.id} className="p-3.5 rounded-lg bg-[#F9F5EA] border border-[#CBB79B]/60 flex items-center justify-between gap-3">
                  <div>
                    <div className="text-sm font-medium text-[#1E1F21]">{item.title}</div>
                    <div className="text-[11px] font-mono text-[#857561] mt-0.5 tabular-nums">
                      {item.item_type} • {item.source} • {Math.round(item.confidence * 100)}% conf • {item.confirmation_status}
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => void handleDeleteItem(item.id)}
                    className="p-2 rounded-lg text-[#991B1B] hover:bg-[#FEF2F2] transition-colors"
                    title="Remove item"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>

        <button
          type="submit"
          disabled={saving}
          className="w-full h-11 rounded-lg bg-[#3B3124] hover:bg-[#1E1F21] disabled:opacity-60 font-medium text-sm text-[#F9F5EA] transition-colors"
        >
          {saving ? "Computing baseline and plan..." : "Confirm profile and open 1–5★ refinement"}
        </button>
      </form>
    </div>
  );
}
