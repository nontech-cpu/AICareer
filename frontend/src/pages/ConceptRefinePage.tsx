import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { RefreshCw } from "lucide-react";
import { apiFetch } from "../api/client";
import { CreativeLoader } from "../components/CreativeLoader";
import { SkillMenuGroup, StarRatingMenu } from "../components/StarRatingMenu";
import { useAuth } from "../context/AuthContext";

interface RefineMenuResponse {
  skills: (SkillMenuGroup & { domain?: string; rationale?: string })[];
  calibration_policy: {
    easy_max_stars: number;
    medium_min_stars: number;
    default_easy_level: string;
    default_medium_level: string;
    default_bridge_level: string;
  };
}

export function ConceptRefinePage() {
  const nav = useNavigate();
  const { refreshUser } = useAuth();
  const [menu, setMenu] = useState<RefineMenuResponse | null>(null);
  const [ratings, setRatings] = useState<Record<string, number>>({});
  const [saving, setSaving] = useState(false);
  const [regenerating, setRegenerating] = useState(false);

  const applyMenu = (res: RefineMenuResponse) => {
    setMenu(res);
    const init: Record<string, number> = {};
    res.skills.forEach((s) =>
      s.concepts.forEach((c) => {
        if (c.star_rating > 0) init[`${s.skill_id}::${c.concept_name}`] = c.star_rating;
      })
    );
    setRatings(init);
  };

  useEffect(() => {
    apiFetch<RefineMenuResponse>("/refine/menu").then(applyMenu);
  }, []);

  const handleChange = (skillId: string, conceptName: string, stars: number) => {
    setRatings((prev) => ({ ...prev, [`${skillId}::${conceptName}`]: stars }));
  };

  const handleRegenerate = async () => {
    setRegenerating(true);
    try {
      const res = await apiFetch<RefineMenuResponse>("/refine/regenerate", { method: "POST" });
      applyMenu(res);
    } finally {
      setRegenerating(false);
    }
  };

  const handleSave = async () => {
    if (!menu) return;
    setSaving(true);
    try {
      const payload = Object.entries(ratings).map(([k, star_rating]) => {
        const [skill_id, concept_name] = k.split("::");
        return { skill_id, concept_name, star_rating };
      });
      await apiFetch("/refine/ratings", {
        method: "POST",
        body: JSON.stringify({ ratings: payload }),
      });
      await refreshUser();
      nav("/dashboard");
    } finally {
      setSaving(false);
    }
  };

  if (!menu) {
    return (
      <CreativeLoader
        variant="panel"
        label="Preparing your 1–5★ skill calibration sheet"
        sublabel="Tailoring modules and sub-concepts from your discovery notes"
      />
    );
  }

  return (
    <div className="max-w-5xl mx-auto space-y-6 animate-fade-up">
      <div className="surface-card rounded-2xl p-6 flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="space-y-1">
          <span className="font-mono text-xs text-[#3B3124]">Step 03 • Self-reported baseline</span>
          <h1 className="font-display font-semibold text-2xl sm:text-3xl text-[#1E1F21]">1–5 star concept calibration</h1>
          <p className="text-xs sm:text-sm text-[#5C4F3E]">
            Built from your discovery answers. Saving records your self-reported baseline and updates your personalized study roadmap.
          </p>
        </div>
        <div className="flex flex-wrap gap-2.5 shrink-0">
          <button
            type="button"
            onClick={() => void handleRegenerate()}
            disabled={regenerating}
            className="h-10 px-4 rounded-lg border border-[#CBB79B] bg-[#FDFBF6] hover:bg-[#E8DBC6] text-xs font-medium text-[#3B3124] hover:text-[#1E1F21] flex items-center gap-1.5 transition-colors"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${regenerating ? "animate-spin" : ""}`} strokeWidth={1.5} />
            <span>{regenerating ? "Refreshing..." : "Refresh from chat"}</span>
          </button>
          <button
            onClick={() => void handleSave()}
            disabled={saving || Object.keys(ratings).length === 0}
            className="h-10 px-5 rounded-lg bg-[#3B3124] hover:bg-[#1E1F21] text-xs sm:text-sm font-medium text-[#F9F5EA] disabled:opacity-40 transition-colors"
          >
            {saving ? <CreativeLoader label="Syncing dossier..." /> : "Save & open dashboard"}
          </button>
        </div>
      </div>

      <StarRatingMenu
        skills={menu.skills}
        calibrationPolicy={menu.calibration_policy}
        ratings={ratings}
        onChange={handleChange}
      />
    </div>
  );
}
