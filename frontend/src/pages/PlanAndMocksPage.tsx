import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { CalendarClock, Check, Clock, Compass, Edit3, PlayCircle, Plus, Terminal, Trash2 } from "lucide-react";
import { apiFetch } from "../api/client";
import { CreativeLoader } from "../components/CreativeLoader";
import { StudyVideoPlayer } from "../components/StudyVideoPlayer";
import { GameProgressInfo, Timeline3D, TimelinePhase } from "../components/Timeline3D";
import { useAuth } from "../context/AuthContext";

interface PlanTaskItem extends TimelinePhase {
  skill_name: string;
  assessment_mode: string;
  description: string;
  expected_outcome: string;
  estimated_hours: number;
  rationale: string;
  dependency_skill_slugs: string[];
  is_user_customized: boolean;
  user_notes: string;
}

interface PlanResponse {
  plan: {
    id: string;
    version: number;
    target_role_id: string | null;
    target_role_title: string;
    duration_days: number;
    daily_hours: number;
    current_day_index: number;
    streak_days: number;
    is_timeline_configured: boolean;
    today_checked_in: boolean;
    trigger_reason: string;
  };
  game_progress?: GameProgressInfo;
  timeline_options: { label: string; days: number }[];
  tasks: PlanTaskItem[];
  daily_mocks: {
    id: string;
    skill_id: string;
    skill_name: string;
    concept_name: string;
    difficulty: string;
    scheduled_date: string;
    status: string;
    score: number | null;
  }[];
}

export function PlanAndMocksPage() {
  const nav = useNavigate();
  const { t } = useAuth();
  const [data, setData] = useState<PlanResponse | null>(null);

  const [showTimelineConfig, setShowTimelineConfig] = useState(false);
  const [selectedDays, setSelectedDays] = useState(90);
  const [dailyHours, setDailyHours] = useState("2");
  const [configuring, setConfiguring] = useState(false);
  const [checkinBusy, setCheckinBusy] = useState(false);

  const [showAdd, setShowAdd] = useState(false);
  const [newTitle, setNewTitle] = useState("");
  const [newHours, setNewHours] = useState("2");
  const [newNotes, setNewNotes] = useState("");

  const [editingId, setEditingId] = useState<string | null>(null);
  const [editTitle, setEditTitle] = useState("");
  const [editHours, setEditHours] = useState("2");
  const [editNotes, setEditNotes] = useState("");
  const [studyTask, setStudyTask] = useState<PlanTaskItem | null>(null);

  const load = async () => {
    const planRes = await apiFetch<PlanResponse>("/plan");
    setData(planRes);
    setSelectedDays(planRes.plan.duration_days);
    setDailyHours(String(planRes.plan.daily_hours));
    if (!planRes.plan.is_timeline_configured) setShowTimelineConfig(true);
  };

  useEffect(() => {
    void load();
  }, []);

  const handleConfigureTimeline = async (e: React.FormEvent) => {
    e.preventDefault();
    setConfiguring(true);
    try {
      await apiFetch("/plan/configure-timeline", {
        method: "POST",
        body: JSON.stringify({ duration_days: selectedDays, daily_hours: Number(dailyHours) || 2 }),
      });
      setShowTimelineConfig(false);
      await load();
    } finally {
      setConfiguring(false);
    }
  };

  const handleCheckin = async () => {
    setCheckinBusy(true);
    try {
      await apiFetch("/plan/checkin", {
        method: "POST",
        body: JSON.stringify({ completed_notes: "Completed daily timeline session" }),
      });
      await load();
    } finally {
      setCheckinBusy(false);
    }
  };

  const handleAddTask = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTitle.trim()) return;
    await apiFetch("/plan/tasks", {
      method: "POST",
      body: JSON.stringify({
        title: newTitle.trim(),
        estimated_hours: Number(newHours) || 2,
        user_notes: newNotes.trim(),
      }),
    });
    setNewTitle("");
    setNewNotes("");
    setShowAdd(false);
    await load();
  };

  const startEdit = (tItem: PlanTaskItem) => {
    setEditingId(tItem.id);
    setEditTitle(tItem.title);
    setEditHours(String(tItem.estimated_hours));
    setEditNotes(tItem.user_notes || "");
  };

  const saveEdit = async (taskId: string) => {
    await apiFetch(`/plan/tasks/${taskId}`, {
      method: "PATCH",
      body: JSON.stringify({
        title: editTitle.trim(),
        estimated_hours: Number(editHours) || 2,
        user_notes: editNotes.trim(),
      }),
    });
    setEditingId(null);
    await load();
  };

  const toggleStatus = async (tItem: PlanTaskItem) => {
    const nextStatus = tItem.status === "COMPLETED" ? "PENDING" : "COMPLETED";
    await apiFetch(`/plan/tasks/${tItem.id}`, {
      method: "PATCH",
      body: JSON.stringify({ status: nextStatus }),
    });
    await load();
  };

  const deleteTask = async (taskId: string) => {
    await apiFetch(`/plan/tasks/${taskId}`, { method: "DELETE" });
    await load();
  };

  if (!data) {
    return (
      <CreativeLoader
        variant="panel"
        label="Loading your action timeline..."
        sublabel="Preparing dynamic milestones and daily adaptive mocks"
      />
    );
  }

  return (
    <div className="space-y-8 animate-fade-up">
      <div className="surface-card rounded-xl p-6 flex flex-col md:flex-row md:items-center justify-between gap-4 border border-[#CBB79B]/65">
        <div>
          <span className="text-xs font-mono text-[#3B3124] flex items-center gap-1.5">
            <Compass className="w-3.5 h-3.5" /> Plan &amp; Action • Version {data.plan.version}
          </span>
          <h1 className="font-display text-2xl sm:text-3xl font-semibold text-[#1E1F21] mt-1">
            {data.plan.target_role_title}
          </h1>
          <p className="text-xs sm:text-sm text-[#5C4F3E] mt-1 leading-relaxed">{data.plan.trigger_reason}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            onClick={() => setShowTimelineConfig((x) => !x)}
            className="h-9 px-3.5 rounded-lg border border-[#CBB79B] bg-[#E8DBC6]/70 text-[#3B3124] hover:bg-[#E8DBC6] hover:text-[#1E1F21] text-xs font-medium flex items-center gap-1.5 transition-colors tabular-nums"
          >
            <Clock className="w-3.5 h-3.5" />
            {data.plan.duration_days} Days • {data.plan.daily_hours}h/day
          </button>
          <button
            type="button"
            onClick={() => nav("/discovery")}
            className="h-9 px-3.5 rounded-lg border border-[#CBB79B] bg-[#FDFBF6] text-xs font-medium text-[#3B3124] hover:bg-[#E8DBC6] hover:text-[#1E1F21] transition-colors"
            title="Update goal or preferences via AI discovery chat"
          >
            Adjust via AI Chat →
          </button>
        </div>
      </div>

      {/* Timeline Horizon Selector */}
      {showTimelineConfig && (
        <form onSubmit={handleConfigureTimeline} className="surface-card rounded-xl p-6 border border-[#CBB79B] space-y-4">
          <div>
            <h2 className="font-display text-lg font-semibold text-[#1E1F21]">{t("timelineSetupTitle")}</h2>
            <p className="text-xs sm:text-sm text-[#5C4F3E] mt-0.5">{t("timelineSetupSubtitle")}</p>
          </div>
          <div className="flex flex-wrap gap-2.5">
            {data.timeline_options.map((opt) => (
              <button
                key={opt.days}
                type="button"
                onClick={() => setSelectedDays(opt.days)}
                className={`h-10 px-4 rounded-lg text-xs font-medium border transition-colors ${
                  selectedDays === opt.days
                    ? "bg-[#3B3124] border-[#3B3124] text-[#F9F5EA]"
                    : "bg-[#F9F5EA] border-[#CBB79B]/75 text-[#3B3124] hover:bg-[#E8DBC6] hover:text-[#1E1F21]"
                }`}
              >
                {opt.label} ({opt.days} days)
              </button>
            ))}
            <div className="h-10 flex items-center gap-2 bg-[#F9F5EA] border border-[#CBB79B] rounded-lg px-3">
              <span className="text-xs text-[#5C4F3E]">Custom days:</span>
              <input
                type="number"
                min={7}
                max={365}
                value={selectedDays}
                onChange={(e) => setSelectedDays(Number(e.target.value) || 30)}
                className="w-16 bg-transparent text-xs font-mono text-[#1E1F21] focus:outline-none tabular-nums"
              />
            </div>
            <div className="h-10 flex items-center gap-2 bg-[#F9F5EA] border border-[#CBB79B] rounded-lg px-3">
              <span className="text-xs text-[#5C4F3E]">Hours/day:</span>
              <input
                type="number"
                step="0.5"
                min={0.5}
                max={16}
                value={dailyHours}
                onChange={(e) => setDailyHours(e.target.value)}
                className="w-14 bg-transparent text-xs font-mono text-[#1E1F21] focus:outline-none tabular-nums"
              />
            </div>
            <button
              type="submit"
              disabled={configuring}
              className="h-10 px-5 rounded-lg bg-[#3B3124] hover:bg-[#1E1F21] disabled:opacity-60 text-xs font-medium text-[#F9F5EA] transition-colors"
            >
              {configuring ? "Building timeline..." : "Build my timeline →"}
            </button>
          </div>
        </form>
      )}

      {/* Interactive Progression Route */}
      <Timeline3D
        durationDays={data.plan.duration_days}
        currentDay={data.plan.current_day_index}
        streakDays={data.plan.streak_days}
        todayCheckedIn={data.plan.today_checked_in}
        phases={data.tasks}
        gameProgress={data.game_progress}
        onCheckin={() => void handleCheckin()}
        checkinBusy={checkinBusy}
        onStartLearning={(phase) => {
          const matched = data.tasks.find((task) => task.id === phase.id);
          if (matched) setStudyTask(matched);
        }}
        onLaunchVerify={(sid) => nav(`/verify?skillId=${encodeURIComponent(sid)}`)}
        checkinLabel={t("checkinButton")}
      />

      {/* Daily Adaptive Mock Tests */}
      <section className="space-y-4">
        <h2 className="font-display text-xl font-semibold text-[#1E1F21] flex items-center gap-2">
          <CalendarClock className="w-5 h-5 text-[#3B3124]" />
          Everyday adaptive mock tests
        </h2>
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {data.daily_mocks.map((m) => (
            <div
              key={m.id}
              className="surface-card rounded-xl p-5 flex flex-col justify-between gap-4 hover:border-[#3B3124]/40 transition-colors"
            >
              <div>
                <div className="flex items-center justify-between text-xs font-mono tabular-nums">
                  <span className="text-[#857561]">{m.scheduled_date}</span>
                  <span className="px-2 py-0.5 rounded bg-[#E8DBC6] text-[#3B3124] border border-[#CBB79B]">
                    {m.difficulty}
                  </span>
                </div>
                <div className="font-display text-base font-medium text-[#1E1F21] mt-3">{m.concept_name}</div>
                <div className="text-xs text-[#5C4F3E] mt-0.5">{m.skill_name}</div>
              </div>
              {m.status === "COMPLETED" ? (
                <div className="px-3 py-2 rounded-lg bg-[#F3F6F1] border border-[#2F5E41]/25 text-xs font-mono font-medium text-[#2F5E41] tabular-nums">
                  Completed • Score: {m.score}%
                </div>
              ) : (
                <button
                  type="button"
                  onClick={() =>
                    nav(`/verify?skillId=${encodeURIComponent(m.skill_id)}&concept=${encodeURIComponent(m.concept_name)}&mockId=${encodeURIComponent(m.id)}`)
                  }
                  className="w-full h-9 rounded-lg bg-[#3B3124] hover:bg-[#1E1F21] text-xs font-medium text-[#F9F5EA] flex items-center justify-center gap-1.5 transition-colors"
                >
                  <Terminal className="w-3.5 h-3.5" />
                  Launch mock in studio →
                </button>
              )}
            </div>
          ))}
        </div>
      </section>

      {/* Editable Milestone Tasks */}
      <section className="surface-card rounded-xl p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="font-display text-xl font-semibold text-[#1E1F21]">Editable milestone tasks</h2>
            <p className="text-xs sm:text-sm text-[#5C4F3E]">
              Customize tasks anytime; personal items remain synced across plan updates.
            </p>
          </div>
          <button
            type="button"
            onClick={() => setShowAdd((x) => !x)}
            className="h-9 px-3.5 rounded-lg bg-[#3B3124] hover:bg-[#1E1F21] text-xs font-medium text-[#F9F5EA] flex items-center gap-1.5 transition-colors"
          >
            <Plus className="w-4 h-4" />
            Add custom task
          </button>
        </div>

        {showAdd && (
          <form onSubmit={handleAddTask} className="p-4 rounded-xl border border-[#CBB79B] bg-[#F9F5EA] space-y-3">
            <div className="grid sm:grid-cols-4 gap-3">
              <input
                required
                value={newTitle}
                onChange={(e) => setNewTitle(e.target.value)}
                placeholder="Task title..."
                className="sm:col-span-3 h-9 rounded-lg border border-[#CBB79B] bg-[#FDFBF6] px-3.5 text-sm text-[#1E1F21] placeholder:text-[#857561] focus:border-[#3B3124] focus:outline-none"
              />
              <input
                type="number"
                step="0.5"
                min="0.5"
                value={newHours}
                onChange={(e) => setNewHours(e.target.value)}
                className="h-9 rounded-lg border border-[#CBB79B] bg-[#FDFBF6] px-3.5 text-sm text-[#1E1F21] focus:border-[#3B3124] focus:outline-none tabular-nums"
              />
            </div>
            <div className="flex gap-2">
              <input
                value={newNotes}
                onChange={(e) => setNewNotes(e.target.value)}
                placeholder="Optional notes..."
                className="flex-1 h-9 rounded-lg border border-[#CBB79B] bg-[#FDFBF6] px-3.5 text-xs text-[#1E1F21] placeholder:text-[#857561] focus:border-[#3B3124] focus:outline-none"
              />
              <button
                type="submit"
                className="h-9 px-4 rounded-lg bg-[#3B3124] hover:bg-[#1E1F21] text-xs font-medium text-[#F9F5EA] transition-colors"
              >
                Save task
              </button>
            </div>
          </form>
        )}

        <div className="space-y-3">
          {data.tasks.map((tItem) => (
            <div key={tItem.id} className="p-4 rounded-xl border border-[#CBB79B]/55 bg-[#F9F5EA] space-y-3">
              {editingId === tItem.id ? (
                <div className="space-y-3">
                  <div className="grid sm:grid-cols-4 gap-3">
                    <input
                      value={editTitle}
                      onChange={(e) => setEditTitle(e.target.value)}
                      className="sm:col-span-3 h-9 rounded-lg border border-[#CBB79B] bg-[#FDFBF6] px-3 text-sm text-[#1E1F21] focus:border-[#3B3124] focus:outline-none"
                    />
                    <input
                      type="number"
                      step="0.5"
                      min="0.5"
                      value={editHours}
                      onChange={(e) => setEditHours(e.target.value)}
                      className="h-9 rounded-lg border border-[#CBB79B] bg-[#FDFBF6] px-3 text-sm text-[#1E1F21] focus:border-[#3B3124] focus:outline-none tabular-nums"
                    />
                  </div>
                  <input
                    value={editNotes}
                    onChange={(e) => setEditNotes(e.target.value)}
                    placeholder="Personal notes..."
                    className="w-full h-9 rounded-lg border border-[#CBB79B] bg-[#FDFBF6] px-3 text-xs text-[#1E1F21] focus:border-[#3B3124] focus:outline-none"
                  />
                  <div className="flex gap-2">
                    <button
                      type="button"
                      onClick={() => void saveEdit(tItem.id)}
                      className="h-8 px-4 rounded-lg bg-[#3B3124] hover:bg-[#1E1F21] text-xs font-medium text-[#F9F5EA] transition-colors"
                    >
                      Save
                    </button>
                    <button
                      type="button"
                      onClick={() => setEditingId(null)}
                      className="h-8 px-4 rounded-lg border border-[#CBB79B] bg-[#FDFBF6] hover:bg-[#E8DBC6] text-xs text-[#5C4F3E] transition-colors"
                    >
                      Cancel
                    </button>
                  </div>
                </div>
              ) : (
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                  <div className="space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <button
                        type="button"
                        onClick={() => void toggleStatus(tItem)}
                        aria-label={`Toggle ${tItem.title}`}
                        className={`w-5 h-5 rounded flex items-center justify-center border transition-colors ${
                          tItem.status === "COMPLETED" || tItem.status === "VERIFIED"
                            ? "bg-[#3B3124] border-[#3B3124] text-[#F9F5EA]"
                            : "border-[#CBB79B] bg-[#FDFBF6] hover:border-[#3B3124] hover:bg-[#E8DBC6]"
                        }`}
                      >
                        {(tItem.status === "COMPLETED" || tItem.status === "VERIFIED") && <Check className="w-3.5 h-3.5" />}
                      </button>
                      <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-[#E8DBC6] text-[#3B3124] border border-[#CBB79B]/70 tabular-nums">
                        Days {tItem.day_start}–{tItem.day_end}
                      </span>
                      <h3
                        className={`font-display text-base font-medium ${
                          tItem.status === "COMPLETED" ? "line-through text-[#857561]" : "text-[#1E1F21]"
                        }`}
                      >
                        {tItem.title}
                      </h3>
                      <span
                        className={`text-[10px] font-mono px-2 py-0.5 rounded border ${
                          tItem.status === "VERIFIED" || tItem.status === "COMPLETED"
                            ? "bg-[#2F5E41]/10 text-[#2F5E41] border-[#2F5E41]/25"
                            : "bg-[#E8DBC6]/70 text-[#8C5A1E] border-[#CBB79B]"
                        }`}
                      >
                        {tItem.status}
                      </span>
                      {tItem.is_user_customized && (
                        <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-[#E8DBC6] text-[#5C4F3E] border border-[#CBB79B]">
                          Customized
                        </span>
                      )}
                    </div>
                    <p className="text-xs text-[#5C4F3E] leading-relaxed">{tItem.rationale}</p>
                    {tItem.user_notes && <p className="text-xs text-[#3B3124] font-mono">Note: {tItem.user_notes}</p>}
                  </div>
                  <div className="flex flex-wrap items-center gap-2 shrink-0">
                    <button
                      type="button"
                      onClick={() => setStudyTask(tItem)}
                      className="h-9 px-3.5 rounded-lg bg-[#3B3124] hover:bg-[#1E1F21] text-[#F9F5EA] text-xs font-medium flex items-center gap-1.5 transition-colors"
                    >
                      <PlayCircle className="w-3.5 h-3.5" />
                      Start Learning
                    </button>
                    {tItem.skill_id && (
                      <button
                        type="button"
                        onClick={() => nav(`/verify?skillId=${encodeURIComponent(tItem.skill_id!)}`)}
                        className="h-9 px-3.5 rounded-lg border border-[#CBB79B] bg-[#FDFBF6] text-[#3B3124] hover:bg-[#E8DBC6] hover:text-[#1E1F21] text-xs font-medium transition-colors"
                      >
                        Verify →
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => startEdit(tItem)}
                      className="h-9 w-9 rounded-lg border border-[#CBB79B] bg-[#FDFBF6] text-[#5C4F3E] hover:bg-[#E8DBC6] hover:text-[#1E1F21] flex items-center justify-center transition-colors"
                      title="Edit task"
                    >
                      <Edit3 className="w-3.5 h-3.5" />
                    </button>
                    <button
                      type="button"
                      onClick={() => void deleteTask(tItem.id)}
                      className="h-9 w-9 rounded-lg border border-[#991B1B]/25 bg-[#FDFBF6] text-[#991B1B] hover:bg-[#FEF2F2] flex items-center justify-center transition-colors"
                      title="Delete task"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>
      </section>

      {studyTask && (
        <StudyVideoPlayer
          taskId={studyTask.id}
          taskTitle={studyTask.title}
          skillId={studyTask.skill_id}
          onClose={() => {
            setStudyTask(null);
            void load();
          }}
          onLaunchVerify={(sid, concept) =>
            nav(
              `/verify?skillId=${encodeURIComponent(sid)}${
                concept ? `&concept=${encodeURIComponent(concept)}` : ""
              }`
            )
          }
        />
      )}
    </div>
  );
}
