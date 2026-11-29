import { BookOpen, CheckCircle2, Compass, Flame, PlayCircle, Trophy } from "lucide-react";

export interface TimelinePhase {
  id: string;
  skill_id: string | null;
  title: string;
  day_start: number;
  day_end: number;
  daily_session_goal: string;
  status: string;
  priority_rank: number;
  level_index?: number;
  video_watch_pct?: number;
  video_completed?: boolean;
  verified_score?: number | null;
  has_study_guide?: boolean;
}

export interface GameProgressInfo {
  player_level: number;
  total_xp: number;
  xp_in_level: number;
  xp_per_level: number;
  track_progress_pct: number;
  completed_videos: number;
  verified_milestones: number;
  total_milestones: number;
  checkins_count: number;
}

interface Timeline3DProps {
  durationDays: number;
  currentDay: number;
  streakDays: number;
  todayCheckedIn: boolean;
  phases: TimelinePhase[];
  gameProgress?: GameProgressInfo;
  onCheckin: () => void;
  checkinBusy: boolean;
  onStartLearning?: (phase: TimelinePhase) => void;
  onLaunchVerify: (skillId: string) => void;
  checkinLabel: string;
}

export function Timeline3D({
  durationDays,
  currentDay,
  streakDays,
  todayCheckedIn,
  phases,
  gameProgress,
  onCheckin,
  checkinBusy,
  onStartLearning,
  onLaunchVerify,
  checkinLabel,
}: Timeline3DProps) {
  const playerLevel = gameProgress?.player_level ?? 0;
  const totalXp = gameProgress?.total_xp ?? 0;
  const xpInLevel = gameProgress?.xp_in_level ?? 0;
  const xpPerLevel = gameProgress?.xp_per_level ?? 100;
  const trackPct = Math.min(
    100,
    Math.max(0, Math.round(gameProgress?.track_progress_pct ?? 0))
  );
  // Display rail starts strictly at Level 0 (2% visual origin) and advances with verified progress
  const avatarRailPct = Math.min(98, Math.max(2, trackPct));

  return (
    <div className="surface-card rounded-xl p-6 space-y-6 border border-[#CBB79B]/70 overflow-hidden">
      {/* Level Header & Daily Session Check-in */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div className="space-y-2">
          <div className="flex flex-wrap items-center gap-2">
            <span className="px-2.5 py-0.5 rounded-md text-xs font-mono bg-[#3B3124] text-[#F9F5EA] flex items-center gap-1.5 tabular-nums font-medium">
              <Trophy className="w-3.5 h-3.5 text-[#E8DBC6]" />
              LVL {playerLevel} • {totalXp} XP
            </span>
            <span className="px-2.5 py-0.5 rounded-md text-xs font-mono bg-[#E8DBC6]/80 text-[#8C5A1E] border border-[#CBB79B] flex items-center gap-1 tabular-nums">
              <Flame className="w-3 h-3" /> {streakDays} day streak
            </span>
            <span className="px-2.5 py-0.5 rounded-md text-xs font-mono bg-[#F9F5EA] text-[#5C4F3E] border border-[#CBB79B]/70 tabular-nums">
              Day {currentDay} / {durationDays} • Mastery {trackPct}%
            </span>
          </div>
          <h2 className="font-display text-xl font-semibold text-[#1E1F21] flex items-center gap-2">
            <Compass className="w-4 h-4 text-[#3B3124]" />
            Level 0 to mastery learning route
          </h2>
          <p className="text-xs sm:text-sm text-[#5C4F3E] leading-relaxed">
            Start at Level 0. Watch full lectures, read AI study notes, and pass verification to advance your marker forward ({xpInLevel}/{xpPerLevel} XP to Level {playerLevel + 1}).
          </p>
        </div>

        <button
          type="button"
          onClick={onCheckin}
          disabled={checkinBusy || todayCheckedIn}
          className={`h-10 px-4 rounded-lg text-xs font-medium flex items-center gap-2 transition-colors shrink-0 ${
            todayCheckedIn
              ? "bg-[#2F5E41]/10 text-[#2F5E41] border border-[#2F5E41]/30 cursor-default"
              : "bg-[#3B3124] hover:bg-[#1E1F21] text-[#F9F5EA] shadow-sm"
          }`}
        >
          <CheckCircle2 className="w-4 h-4" />
          <span>{todayCheckedIn ? `Day ${currentDay} session logged (+25 XP)` : checkinBusy ? "Advancing timeline..." : checkinLabel}</span>
        </button>
      </div>

      {/* 3D Perspective Stage with Moving Route Marker */}
      <div
        className="relative py-5 px-2 overflow-x-auto"
        style={{ perspective: "1100px" }}
      >
        {/* Warm Ivory Route Rail with Level 0 Origin + Moving Player Marker */}
        <div className="relative min-w-[720px] pt-7 mb-6">
          <div className="flex items-center justify-between text-[11px] font-mono text-[#5C4F3E] mb-2 tabular-nums">
            <span className="text-[#3B3124] font-medium">LVL 0 • Start line</span>
            <span>
              Videos: {gameProgress?.completed_videos ?? 0}/{phases.length} • Verified: {gameProgress?.verified_milestones ?? 0}/{phases.length}
            </span>
            <span className="text-[#2F5E41] font-medium">Goal mastery (100%)</span>
          </div>
          <div className="relative h-2.5 rounded-full bg-[#E8DBC6]/70 border border-[#CBB79B]/70 overflow-hidden">
            <div
              className="h-full rounded-full bg-[#3B3124] transition-[width] duration-700"
              style={{ width: `${avatarRailPct}%` }}
            />
          </div>

          {/* Crisp Ledger Marker Pin */}
          <div
            className="absolute top-0 transition-[left] duration-700 flex flex-col items-center pointer-events-none"
            style={{ left: `calc(${avatarRailPct}% - 28px)` }}
          >
            <div className="px-2 py-0.5 rounded bg-[#1E1F21] text-[#F9F5EA] font-mono font-medium text-[10px] whitespace-nowrap mb-1 shadow-sm tabular-nums">
              YOU • LVL {playerLevel}
            </div>
            <div className="w-5 h-5 rounded-full bg-[#3B3124] border-2 border-[#F9F5EA] shadow-sm flex items-center justify-center">
              <span className="w-1.5 h-1.5 rounded-full bg-[#F9F5EA]" />
            </div>
          </div>
        </div>

        {/* 3D Tilted Route Stage Cards */}
        <div
          className="grid grid-flow-col auto-cols-[minmax(256px,1fr)] gap-4 min-w-[720px] py-2"
          style={{ transformStyle: "preserve-3d" }}
        >
          {phases.map((p, idx) => {
            const levelNum = p.level_index ?? idx + 1;
            const videoPct = p.video_watch_pct ?? 0;
            const isVerified =
              p.status === "VERIFIED" ||
              p.status === "COMPLETED" ||
              (p.verified_score !== null && p.verified_score !== undefined && p.verified_score >= 65);
            const isActiveStage =
              !isVerified &&
              (idx === 0 ||
                phases[idx - 1]?.status === "VERIFIED" ||
                phases[idx - 1]?.status === "COMPLETED" ||
                (phases[idx - 1]?.verified_score ?? 0) >= 65 ||
                (phases[idx - 1]?.video_completed ?? false));
            const tiltDeg = isActiveStage ? 0 : idx % 2 === 0 ? -3 : 3;
            const depthZ = isActiveStage ? "translateZ(14px) scale(1.02)" : "translateZ(0px)";

            return (
              <div
                key={p.id}
                style={{
                  transform: `rotateX(4deg) rotateY(${tiltDeg}deg) ${depthZ}`,
                  transition: "transform 0.35s cubic-bezier(0.22, 1, 0.36, 1), border-color 0.25s ease",
                }}
                className={`rounded-xl p-4 border flex flex-col justify-between gap-3 ${
                  isVerified
                    ? "bg-[#F3F6F1] border-[#2F5E41]/35 shadow-sm"
                    : isActiveStage
                      ? "bg-[#FDFBF6] border-[#3B3124] shadow-md"
                      : "bg-[#F9F5EA] border-[#CBB79B]/75"
                }`}
              >
                <div className="space-y-2">
                  <div className="flex items-center justify-between text-[11px] font-mono tabular-nums">
                    <span className="text-[#3B3124] font-medium">
                      Stage {levelNum} • Days {p.day_start}–{p.day_end}
                    </span>
                    <span
                      className={`px-2 py-0.5 rounded border text-[10px] ${
                        isVerified
                          ? "bg-[#2F5E41]/10 text-[#2F5E41] border-[#2F5E41]/30"
                          : isActiveStage
                            ? "bg-[#3B3124] text-[#F9F5EA] border-[#3B3124]"
                            : "bg-[#E8DBC6] text-[#5C4F3E] border-[#CBB79B]"
                      }`}
                    >
                      {isVerified ? "Mastered" : isActiveStage ? "Active" : `LVL ${levelNum}`}
                    </span>
                  </div>
                  <h3 className="font-display text-base font-medium text-[#1E1F21] leading-snug">{p.title}</h3>
                  <p className="text-xs text-[#5C4F3E] leading-relaxed">
                    {p.daily_session_goal || "Watch curated lecture and study document, then prove mastery."}
                  </p>

                  {/* Video + Study Doc Progress Meter */}
                  <div className="pt-1 space-y-1">
                    <div className="flex items-center justify-between text-[11px] font-mono text-[#5C4F3E] tabular-nums">
                      <span className="flex items-center gap-1">
                        <BookOpen className="w-3 h-3 text-[#3B3124]" />
                        Video and notes: {p.video_completed ? "100%" : `${videoPct}%`}
                      </span>
                      {p.verified_score !== null && p.verified_score !== undefined && (
                        <span className="text-[#2F5E41] font-medium">Score {p.verified_score}%</span>
                      )}
                    </div>
                    <div className="h-1.5 rounded-full bg-[#E8DBC6] overflow-hidden">
                      <div
                        className="h-full rounded-full bg-[#3B3124] transition-[width] duration-300"
                        style={{ width: `${p.video_completed ? 100 : videoPct}%` }}
                      />
                    </div>
                  </div>
                </div>

                <div className="flex items-center gap-2 pt-1">
                  <button
                    type="button"
                    onClick={() =>
                      onStartLearning ? onStartLearning(p) : p.skill_id && onLaunchVerify(p.skill_id)
                    }
                    className="flex-1 h-9 px-3 rounded-lg bg-[#3B3124] hover:bg-[#1E1F21] text-xs font-medium text-[#F9F5EA] flex items-center justify-center gap-1.5 transition-colors"
                  >
                    <PlayCircle className="w-3.5 h-3.5" />
                    <span>Start Learning</span>
                  </button>
                  {p.skill_id && (
                    <button
                      type="button"
                      onClick={() => onLaunchVerify(p.skill_id!)}
                      className="h-9 px-2.5 rounded-lg border border-[#CBB79B] bg-[#FDFBF6] hover:bg-[#E8DBC6] text-xs font-medium text-[#3B3124] hover:text-[#1E1F21] transition-colors"
                      title="Prove mastery in Verification Studio"
                    >
                      Verify →
                    </button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
