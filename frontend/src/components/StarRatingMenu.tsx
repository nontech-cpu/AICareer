import { Star } from "lucide-react";

export interface ConceptRatingEntry {
  concept_name: string;
  star_rating: number;
}

export interface SkillMenuGroup {
  skill_id: string;
  skill_slug: string;
  skill_name: string;
  assessment_mode: string;
  concepts: ConceptRatingEntry[];
}

interface StarRatingMenuProps {
  skills: SkillMenuGroup[];
  calibrationPolicy: {
    easy_max_stars: number;
    medium_min_stars: number;
    default_easy_level: string;
    default_medium_level: string;
    default_bridge_level: string;
  };
  ratings: Record<string, number>;
  onChange: (skillId: string, conceptName: string, stars: number) => void;
}

export function StarRatingMenu({ skills, calibrationPolicy, ratings, onChange }: StarRatingMenuProps) {
  const getCalibrationBadge = (stars: number) => {
    if (!stars) {
      return { text: "Unrated", cls: "bg-[#E8DBC6]/60 text-[#857561] border-[#CBB79B]/70" };
    }
    if (stars <= calibrationPolicy.easy_max_stars) {
      return {
        text: `Calibrates ${calibrationPolicy.default_easy_level}`,
        cls: "bg-[#2F5E41]/10 text-[#2F5E41] border-[#2F5E41]/25",
      };
    }
    if (stars >= calibrationPolicy.medium_min_stars) {
      return {
        text: `Calibrates ${calibrationPolicy.default_medium_level}`,
        cls: "bg-[#8C5A1E]/10 text-[#8C5A1E] border-[#8C5A1E]/25",
      };
    }
    return {
      text: `Calibrates ${calibrationPolicy.default_bridge_level}`,
      cls: "bg-[#E8DBC6] text-[#3B3124] border-[#CBB79B]",
    };
  };

  return (
    <div className="space-y-5">
      {skills.map((skill) => (
        <div key={skill.skill_id} className="surface-card rounded-2xl p-5 sm:p-6">
          <div className="flex flex-wrap items-center justify-between gap-2 pb-4 border-b border-[#CBB79B]/50">
            <div>
              <h3 className="font-display text-lg font-semibold text-[#1E1F21]">{skill.skill_name}</h3>
              <p className="text-xs text-[#5C4F3E] mt-0.5">
                {skill.assessment_mode === "CODING_CLI"
                  ? "Verified via paste-blocked coding CLI and logic explanation"
                  : "Verified via applied scenario and live Feynman cross-exam"}
              </p>
            </div>
            <span className="text-xs font-mono text-[#857561] tabular-nums">
              {skill.concepts.length} concepts
            </span>
          </div>

          <div className="divide-y divide-[#CBB79B]/35 mt-2">
            {skill.concepts.map((c) => {
              const key = `${skill.skill_id}::${c.concept_name}`;
              const current = ratings[key] ?? c.star_rating ?? 0;
              const badge = getCalibrationBadge(current);
              return (
                <div key={key} className="py-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div className="flex items-center gap-3 flex-wrap">
                    <span className="font-medium text-sm text-[#1E1F21]">{c.concept_name}</span>
                    <span className={`text-[11px] font-mono px-2 py-0.5 rounded border ${badge.cls}`}>
                      {badge.text}
                    </span>
                  </div>
                  <div className="flex items-center gap-1" role="group" aria-label={`Rate ${c.concept_name}`}>
                    {[1, 2, 3, 4, 5].map((star) => (
                      <button
                        key={star}
                        type="button"
                        aria-label={`${c.concept_name} ${star} star`}
                        onClick={() => onChange(skill.skill_id, c.concept_name, star)}
                        className="p-1.5 rounded-lg hover:bg-[#E8DBC6] transition-colors active:scale-95"
                      >
                        <Star
                          strokeWidth={1.5}
                          className={`w-4 h-4 transition-colors ${
                            star <= current
                              ? "fill-[#8C5A1E] text-[#8C5A1E]"
                              : "text-[#CBB79B] hover:text-[#8C5A1E]"
                          }`}
                        />
                      </button>
                    ))}
                    <span className="ml-2 text-xs font-mono text-[#5C4F3E] w-9 text-right tabular-nums">
                      {current ? `${current}/5` : "-"}
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      ))}
    </div>
  );
}
