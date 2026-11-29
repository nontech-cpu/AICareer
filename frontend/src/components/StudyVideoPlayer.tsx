import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  BookOpen,
  CheckCircle2,
  CheckSquare,
  ExternalLink,
  Link2,
  PlayCircle,
  RefreshCw,
  ShieldCheck,
  Tv,
  X,
} from "lucide-react";
import { apiFetch } from "../api/client";
import { CreativeLoader } from "./CreativeLoader";

declare global {
  interface Window {
    YT?: {
      Player: new (
        element: HTMLElement | string,
        options: {
          videoId: string;
          playerVars?: Record<string, string | number>;
          events?: {
            onReady?: (event: { target: YTPlayerInstance }) => void;
            onStateChange?: (event: { data: number; target: YTPlayerInstance }) => void;
          };
        }
      ) => YTPlayerInstance;
      PlayerState?: {
        PLAYING: number;
        PAUSED: number;
        ENDED: number;
      };
    };
    onYouTubeIframeAPIReady?: () => void;
  }
}

interface YTPlayerInstance {
  getCurrentTime?: () => number;
  getDuration?: () => number;
  destroy?: () => void;
}

export interface WatchProgressInfo {
  unique_watched_seconds: number;
  duration_seconds: number;
  watched_buckets: number[];
  watch_percent: number;
  is_completed: boolean;
  required_percent: number;
}

export interface CuratedResourceItem {
  id: string;
  title: string;
  channel_name: string;
  youtube_video_id: string | null;
  external_url: string;
  provider_type: string;
  duration_seconds: number;
  completeness_score: number;
  covered_subtopics: string[];
  missing_subtopics: string[];
  ai_selection_reason: string;
  language_code: string;
  watch_progress?: WatchProgressInfo;
}

export interface StudyGuideDoc {
  title?: string;
  overview?: string;
  key_concepts?: { heading: string; summary: string }[];
  worked_example?: string;
  common_mistakes?: string[];
  action_checklist?: string[];
}

export interface TaskResourcesResponse {
  task_id: string;
  task_title: string;
  skill_name: string;
  assessment_mode: string;
  required_subtopics: string[];
  search_queries: string[];
  youtube_api_configured: boolean;
  min_watch_ratio: number;
  any_watch_completed: boolean;
  resources: CuratedResourceItem[];
  study_guide?: StudyGuideDoc;
  tos_notice: string;
}

interface Props {
  taskId: string;
  taskTitle: string;
  skillId: string | null;
  onClose: () => void;
  onLaunchVerify: (skillId: string, conceptName?: string) => void;
}

function loadYouTubeIframeAPI(): Promise<void> {
  if (typeof window === "undefined") return Promise.resolve();
  if (window.YT?.Player) return Promise.resolve();
  return new Promise((resolve) => {
    const existing = document.querySelector('script[src="https://www.youtube.com/iframe_api"]');
    const prevReady = window.onYouTubeIframeAPIReady;
    window.onYouTubeIframeAPIReady = () => {
      prevReady?.();
      resolve();
    };
    if (!existing) {
      const script = document.createElement("script");
      script.src = "https://www.youtube.com/iframe_api";
      script.async = true;
      document.head.appendChild(script);
    }
  });
}

function formatDuration(sec: number): string {
  if (!sec || sec <= 0) return "--:--";
  const hrs = Math.floor(sec / 3600);
  const mins = Math.floor((sec % 3600) / 60);
  const rem = sec % 60;
  if (hrs > 0) return `${hrs}h ${mins}m`;
  return `${mins}m ${String(rem).padStart(2, "0")}s`;
}

export function StudyVideoPlayer({ taskId, taskTitle, skillId, onClose, onLaunchVerify }: Props) {
  const [payload, setPayload] = useState<TaskResourcesResponse | null>(null);
  const [activeTab, setActiveTab] = useState<"VIDEO" | "DOC">("VIDEO");
  const [selectedIdx, setSelectedIdx] = useState(0);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [customUrl, setCustomUrl] = useState("");
  const [addingCustom, setAddingCustom] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [watchedBuckets, setWatchedBuckets] = useState<number[]>([]);
  const [watchPercent, setWatchPercent] = useState(0);
  const [isCompleted, setIsCompleted] = useState(false);
  const [durationSec, setDurationSec] = useState(0);

  const playerMountRef = useRef<HTMLDivElement | null>(null);
  const ytPlayerRef = useRef<YTPlayerInstance | null>(null);
  const pendingBucketsRef = useRef<Set<number>>(new Set());
  const lastSampleRef = useRef<{ wallMs: number; videoSec: number } | null>(null);
  const isPlayingRef = useRef(false);

  const activeResource = payload?.resources?.[selectedIdx] || null;

  const fetchResources = useCallback(
    async (refresh = false) => {
      setError(null);
      if (refresh) setRefreshing(true);
      else setLoading(true);
      try {
        const res = await apiFetch<TaskResourcesResponse>(
          `/resources/for-task/${encodeURIComponent(taskId)}${refresh ? "?refresh=true" : ""}`
        );
        setPayload(res);
        setSelectedIdx(0);
        const first = res.resources[0];
        if (first?.watch_progress) {
          setWatchedBuckets(first.watch_progress.watched_buckets || []);
          setWatchPercent(first.watch_progress.watch_percent || 0);
          setIsCompleted(Boolean(first.watch_progress.is_completed));
          setDurationSec(first.watch_progress.duration_seconds || first.duration_seconds || 0);
        } else {
          setWatchedBuckets([]);
          setWatchPercent(0);
          setIsCompleted(false);
          setDurationSec(first?.duration_seconds || 0);
        }
      } catch (err) {
        setError((err as Error).message);
      } finally {
        setLoading(false);
        setRefreshing(false);
      }
    },
    [taskId]
  );

  useEffect(() => {
    void fetchResources(false);
  }, [fetchResources]);

  useEffect(() => {
    if (!activeResource) return;
    const wp = activeResource.watch_progress;
    setWatchedBuckets(wp?.watched_buckets || []);
    setWatchPercent(wp?.watch_percent || 0);
    setIsCompleted(Boolean(wp?.is_completed));
    setDurationSec(wp?.duration_seconds || activeResource.duration_seconds || 0);
    pendingBucketsRef.current.clear();
    lastSampleRef.current = null;
  }, [activeResource]);

  const flushHeartbeat = useCallback(
    async (videoId: string, totalDur: number) => {
      const batch = Array.from(pendingBucketsRef.current);
      if (batch.length === 0 || totalDur <= 0) return;
      pendingBucketsRef.current.clear();
      try {
        const res = await apiFetch<{
          duration_seconds: number;
          watched_buckets: number[];
          watch_percent: number;
          is_completed: boolean;
        }>("/resources/watch-heartbeat", {
          method: "POST",
          body: JSON.stringify({
            task_id: taskId,
            youtube_video_id: videoId,
            duration_seconds: Math.round(totalDur),
            newly_watched_buckets: batch,
          }),
        });
        setWatchedBuckets(res.watched_buckets || []);
        setWatchPercent(res.watch_percent);
        setIsCompleted(res.is_completed);
        setDurationSec(res.duration_seconds);
      } catch {
        batch.forEach((b) => pendingBucketsRef.current.add(b));
      }
    },
    [taskId]
  );

  useEffect(() => {
    const vid = activeResource?.youtube_video_id;
    if (!vid || !playerMountRef.current) return;

    let cancelled = false;
    let pollTimer: number | undefined;

    void loadYouTubeIframeAPI().then(() => {
      if (cancelled || !playerMountRef.current || !window.YT?.Player) return;
      ytPlayerRef.current?.destroy?.();

      ytPlayerRef.current = new window.YT.Player(playerMountRef.current, {
        videoId: vid,
        // Keep YouTube ToS mandatory controls=1, creator branding & rel=0 intact
        playerVars: {
          controls: 1,
          rel: 0,
          modestbranding: 1,
          origin: window.location.origin,
        },
        events: {
          onReady: (ev) => {
            const d = ev.target.getDuration?.() || 0;
            if (d > 0) setDurationSec(Math.round(d));
          },
          onStateChange: (ev) => {
            const playingCode = window.YT?.PlayerState?.PLAYING ?? 1;
            const endedCode = window.YT?.PlayerState?.ENDED ?? 0;
            isPlayingRef.current = ev.data === playingCode;
            if (ev.data === playingCode) {
              const cur = ev.target.getCurrentTime?.() || 0;
              lastSampleRef.current = { wallMs: Date.now(), videoSec: cur };
            } else {
              const dur = Math.round(ev.target.getDuration?.() || durationSec || 0);
              if (ev.data === endedCode && dur > 0) {
                const lastBucket = Math.floor(Math.max(0, dur - 1) / 5);
                pendingBucketsRef.current.add(lastBucket);
              }
              if (dur > 0) void flushHeartbeat(vid, dur);
              lastSampleRef.current = null;
            }
          },
        },
      });

      pollTimer = window.setInterval(() => {
        const player = ytPlayerRef.current;
        if (!player || !isPlayingRef.current) return;
        const curSec = player.getCurrentTime?.() ?? 0;
        const dur = Math.round(player.getDuration?.() || durationSec || 0);
        if (dur > 0) setDurationSec(dur);

        const nowMs = Date.now();
        const prev = lastSampleRef.current;
        if (prev) {
          const wallDelta = (nowMs - prev.wallMs) / 1000;
          const videoDelta = curSec - prev.videoSec;
          if (videoDelta >= 0 && videoDelta <= Math.max(4.5, wallDelta * 2.25)) {
            const bStart = Math.floor(prev.videoSec / 5);
            const bEnd = Math.floor(curSec / 5);
            for (let b = bStart; b <= bEnd; b++) {
              pendingBucketsRef.current.add(b);
            }
            if (pendingBucketsRef.current.size >= 2 && dur > 0) {
              void flushHeartbeat(vid, dur);
            }
          }
        }
        lastSampleRef.current = { wallMs: nowMs, videoSec: curSec };
      }, 2500);
    });

    return () => {
      cancelled = true;
      if (pollTimer) window.clearInterval(pollTimer);
      const dur = Math.round(ytPlayerRef.current?.getDuration?.() || durationSec || 0);
      if (vid && dur > 0) void flushHeartbeat(vid, dur);
      ytPlayerRef.current?.destroy?.();
      ytPlayerRef.current = null;
    };
  }, [activeResource?.youtube_video_id, flushHeartbeat]);

  const handleAddCustomVideo = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!customUrl.trim()) return;
    setError(null);
    setAddingCustom(true);
    try {
      await apiFetch("/resources/custom-video", {
        method: "POST",
        body: JSON.stringify({ task_id: taskId, video_url_or_id: customUrl.trim() }),
      });
      setCustomUrl("");
      await fetchResources(false);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setAddingCustom(false);
    }
  };

  const segmentGrid = useMemo(() => {
    const totalBuckets = Math.max(12, Math.ceil((durationSec || 600) / 5));
    const displaySlots = 24;
    const set = new Set(watchedBuckets);
    return Array.from({ length: displaySlots }, (_, slotIdx) => {
      const bucketIdx = Math.min(totalBuckets - 1, Math.floor((slotIdx / displaySlots) * totalBuckets));
      return set.has(bucketIdx);
    });
  }, [durationSec, watchedBuckets]);

  return (
    <div className="fixed inset-0 z-50 bg-[#1E1F21]/45 backdrop-blur-sm flex items-center justify-center p-3 sm:p-6 overflow-y-auto">
      <div className="surface-card w-full max-w-5xl rounded-2xl border border-[#CBB79B] p-5 sm:p-7 space-y-5 my-auto shadow-xl">
        <div className="flex items-start justify-between gap-4 border-b border-[#CBB79B]/55 pb-4">
          <div>
            <span className="text-xs font-mono text-[#3B3124] flex items-center gap-1.5">
              <Tv className="w-3.5 h-3.5" /> Verified study room • Video and notes
            </span>
            <h2 className="font-display text-xl sm:text-2xl font-semibold text-[#1E1F21] mt-0.5">{taskTitle}</h2>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => void fetchResources(true)}
              disabled={refreshing}
              className="h-9 px-3 rounded-lg border border-[#CBB79B] bg-[#F9F5EA] text-xs font-medium text-[#5C4F3E] hover:bg-[#E8DBC6] hover:text-[#1E1F21] flex items-center gap-1.5 transition-colors"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${refreshing ? "animate-spin" : ""}`} />
              Re-audit lectures
            </button>
            <button
              type="button"
              onClick={onClose}
              aria-label="Close study player"
              className="h-9 w-9 rounded-lg border border-[#CBB79B] bg-[#F9F5EA] text-[#5C4F3E] hover:bg-[#E8DBC6] hover:text-[#1E1F21] flex items-center justify-center transition-colors"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>

        {error && (
          <div className="p-3 rounded-lg bg-[#FEF2F2] border border-[#991B1B]/30 text-xs text-[#991B1B]">{error}</div>
        )}

        {loading || !payload ? (
          <CreativeLoader
            variant="panel"
            label="Auditing syllabus checkpoints and YouTube lectures..."
            sublabel="Inspecting video depth, chapters, and transcripts before recommending"
          />
        ) : (
          <div className="grid lg:grid-cols-12 gap-5">
            {/* Left / Main Area: Toggle Between Official YouTube Video Lecture & AI Study Document */}
            <div className="lg:col-span-8 space-y-4">
              <div className="inline-flex items-center gap-1 p-1 rounded-lg bg-[#E8DBC6]/70 border border-[#CBB79B]">
                <button
                  type="button"
                  onClick={() => setActiveTab("VIDEO")}
                  className={`h-8 px-3.5 rounded-md text-xs font-medium flex items-center gap-1.5 transition-colors ${
                    activeTab === "VIDEO"
                      ? "bg-[#3B3124] text-[#F9F5EA]"
                      : "text-[#5C4F3E] hover:bg-[#E8DBC6] hover:text-[#1E1F21]"
                  }`}
                >
                  <Tv className="w-3.5 h-3.5" />
                  Full YouTube Lecture
                </button>
                <button
                  type="button"
                  onClick={() => setActiveTab("DOC")}
                  className={`h-8 px-3.5 rounded-md text-xs font-medium flex items-center gap-1.5 transition-colors ${
                    activeTab === "DOC"
                      ? "bg-[#3B3124] text-[#F9F5EA]"
                      : "text-[#5C4F3E] hover:bg-[#E8DBC6] hover:text-[#1E1F21]"
                  }`}
                >
                  <BookOpen className="w-3.5 h-3.5" />
                  AI Study Document &amp; Notes
                </button>
              </div>

              {activeTab === "DOC" ? (
                <div className="p-5 sm:p-6 rounded-xl bg-[#F9F5EA] border border-[#CBB79B]/70 space-y-5 max-h-[540px] overflow-y-auto">
                  <div>
                    <div className="text-xs font-mono text-[#3B3124]">AI personalized study document</div>
                    <h3 className="font-display text-xl font-semibold text-[#1E1F21] mt-0.5">
                      {payload.study_guide?.title || `${payload.task_title} — Complete Study Guide`}
                    </h3>
                    {payload.study_guide?.overview && (
                      <p className="text-xs sm:text-sm text-[#5C4F3E] mt-2 leading-relaxed">
                        {payload.study_guide.overview}
                      </p>
                    )}
                  </div>

                  {payload.study_guide?.key_concepts && payload.study_guide.key_concepts.length > 0 && (
                    <div className="space-y-2.5">
                      <div className="text-xs font-medium text-[#1E1F21]">Core concepts and frameworks</div>
                      {payload.study_guide.key_concepts.map((kc, i) => (
                        <div key={i} className="p-3.5 rounded-lg bg-[#FDFBF6] border border-[#CBB79B]/55 space-y-1">
                          <div className="text-xs font-medium text-[#3B3124]">{kc.heading}</div>
                          <p className="text-xs text-[#5C4F3E] leading-relaxed">{kc.summary}</p>
                        </div>
                      ))}
                    </div>
                  )}

                  {payload.study_guide?.worked_example && (
                    <div className="p-4 rounded-lg bg-[#E8DBC6]/55 border border-[#CBB79B] space-y-1">
                      <div className="text-xs font-medium text-[#2F5E41]">Worked example</div>
                      <p className="text-xs text-[#1E1F21] leading-relaxed whitespace-pre-wrap">
                        {payload.study_guide.worked_example}
                      </p>
                    </div>
                  )}

                  {payload.study_guide?.common_mistakes && payload.study_guide.common_mistakes.length > 0 && (
                    <div className="space-y-1.5">
                      <div className="text-xs font-medium text-[#8C5A1E]">Common mistakes to avoid</div>
                      <ul className="list-disc pl-5 text-xs text-[#5C4F3E] space-y-1 leading-relaxed">
                        {payload.study_guide.common_mistakes.map((m, idx) => (
                          <li key={idx}>{m}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              ) : activeResource && activeResource.youtube_video_id ? (
                <div className="space-y-3">
                  <div className="aspect-video w-full rounded-xl overflow-hidden border border-[#CBB79B] bg-[#1E1F21]">
                    <div ref={playerMountRef} className="w-full h-full" />
                  </div>

                  {/* Creator Attribution & YouTube ToS Bar */}
                  <div className="p-3.5 rounded-xl bg-[#F9F5EA] border border-[#CBB79B]/60 flex flex-wrap items-center justify-between gap-3 text-xs">
                    <div>
                      <div className="font-medium text-[#1E1F21]">{activeResource.title}</div>
                      <div className="text-[#5C4F3E] mt-0.5 tabular-nums">
                        Original Creator: <strong className="font-medium text-[#3B3124]">{activeResource.channel_name}</strong> • Embedded via YouTube ({formatDuration(durationSec)})
                      </div>
                    </div>
                    <a
                      href={activeResource.external_url}
                      target="_blank"
                      rel="noreferrer"
                      className="h-8 px-3 rounded-lg border border-[#CBB79B] bg-[#FDFBF6] text-[#1E1F21] hover:bg-[#E8DBC6] flex items-center gap-1.5 transition-colors"
                    >
                      Watch on YouTube <ExternalLink className="w-3.5 h-3.5" />
                    </a>
                  </div>

                  {/* Segment-Verified Watch Progress */}
                  <div className="p-4 rounded-xl bg-[#F9F5EA] border border-[#CBB79B]/60 space-y-2.5">
                    <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                      <span className="font-medium text-[#1E1F21] flex items-center gap-1.5 tabular-nums">
                        <ShieldCheck className={`w-4 h-4 ${isCompleted ? "text-[#2F5E41]" : "text-[#3B3124]"}`} />
                        Verified segment watch progress: <strong className="font-mono">{watchPercent}%</strong>
                        <span className="text-[#857561] font-normal">(85% real segments unlocks mastery check)</span>
                      </span>
                      {isCompleted && (
                        <span className="px-2.5 py-0.5 rounded bg-[#2F5E41]/10 border border-[#2F5E41]/30 text-[#2F5E41] font-mono text-[11px]">
                          Watch requirement met
                        </span>
                      )}
                    </div>
                    <div
                      className="grid gap-1"
                      style={{ gridTemplateColumns: "repeat(24, minmax(0, 1fr))" }}
                      title="Each block represents a segment of the lecture; skipped intervals stay unlit."
                    >
                      {segmentGrid.map((lit, i) => (
                        <div
                          key={i}
                          className={`h-2 rounded-sm transition-colors ${lit ? "bg-[#3B3124]" : "bg-[#E8DBC6]"}`}
                        />
                      ))}
                    </div>
                    <p className="text-[11px] text-[#857561] leading-relaxed">
                      YouTube player controls remain enabled per YouTube policy, while skipped timeline sections are never credited. Only passing Concept Verification raises <strong className="text-[#3B3124]">theAIScore</strong>.
                    </p>
                  </div>
                </div>
              ) : (
                <div className="p-6 rounded-xl bg-[#F9F5EA] border border-[#CBB79B]/70 space-y-4">
                  <div className="flex items-start gap-3">
                    <PlayCircle className="w-5 h-5 text-[#3B3124] shrink-0 mt-0.5" />
                    <div className="space-y-1">
                      <h3 className="font-display text-base font-medium text-[#1E1F21]">
                        {payload.youtube_api_configured
                          ? "No single lecture passed the completeness threshold yet"
                          : "Add any full YouTube lecture URL below"}
                      </h3>
                      <p className="text-xs text-[#5C4F3E] leading-relaxed">
                        Use the AI-crafted queries below or paste any educational YouTube link to audit transcript coverage and watch inside this player.
                      </p>
                    </div>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {payload.search_queries.map((q) => (
                      <a
                        key={q}
                        href={`https://www.youtube.com/results?search_query=${encodeURIComponent(q)}`}
                        target="_blank"
                        rel="noreferrer"
                        className="px-3 py-1.5 rounded-lg bg-[#FDFBF6] border border-[#CBB79B] text-xs text-[#3B3124] hover:bg-[#E8DBC6] hover:text-[#1E1F21] flex items-center gap-1.5 transition-colors"
                      >
                        Search: “{q}” <ExternalLink className="w-3 h-3" />
                      </a>
                    ))}
                  </div>
                </div>
              )}

              {activeTab === "VIDEO" && (
                <form onSubmit={handleAddCustomVideo} className="flex flex-wrap gap-2">
                  <div className="flex-1 min-w-[240px] relative">
                    <Link2 className="w-4 h-4 text-[#857561] absolute left-3 top-1/2 -translate-y-1/2" />
                    <input
                      value={customUrl}
                      onChange={(e) => setCustomUrl(e.target.value)}
                      placeholder="Paste any YouTube lecture URL to audit and watch..."
                      className="w-full h-9 rounded-lg border border-[#CBB79B] bg-[#F9F5EA] pl-9 pr-3.5 text-xs text-[#1E1F21] placeholder:text-[#857561] focus:border-[#3B3124] focus:outline-none"
                    />
                  </div>
                  <button
                    type="submit"
                    disabled={addingCustom || !customUrl.trim()}
                    className="h-9 px-4 rounded-lg bg-[#3B3124] hover:bg-[#1E1F21] text-xs font-medium text-[#F9F5EA] disabled:opacity-40 transition-colors"
                  >
                    {addingCustom ? "Auditing video..." : "Load & audit video"}
                  </button>
                </form>
              )}
            </div>

            {/* Right Sidebar: Syllabus Completeness Audit + Concept Verification CTA */}
            <div className="lg:col-span-4 space-y-4">
              {payload.resources.length > 0 && (
                <div className="p-4 rounded-xl bg-[#F9F5EA] border border-[#CBB79B]/60 space-y-2.5">
                  <div className="text-xs font-medium text-[#5C4F3E]">
                    Vetted full lectures ({payload.resources.length})
                  </div>
                  {payload.resources.map((r, idx) => (
                    <button
                      key={r.id}
                      type="button"
                      onClick={() => setSelectedIdx(idx)}
                      className={`w-full text-left p-3 rounded-lg border transition-colors space-y-1.5 ${
                        idx === selectedIdx
                          ? "bg-[#E8DBC6] border-[#3B3124] text-[#1E1F21]"
                          : "bg-[#FDFBF6] border-[#CBB79B]/70 text-[#5C4F3E] hover:bg-[#E8DBC6]/60 hover:text-[#1E1F21]"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-medium line-clamp-2 text-[#1E1F21]">{r.title}</span>
                        <span className="shrink-0 px-2 py-0.5 rounded text-[10px] font-mono bg-[#2F5E41]/10 text-[#2F5E41] border border-[#2F5E41]/25 tabular-nums">
                          {r.completeness_score}% Match
                        </span>
                      </div>
                      <div className="text-[11px] text-[#857561]">{r.channel_name}</div>
                      {r.ai_selection_reason && (
                        <div className="text-[11px] text-[#5C4F3E] leading-snug">{r.ai_selection_reason}</div>
                      )}
                    </button>
                  ))}
                </div>
              )}

              <div className="p-4 rounded-xl bg-[#F9F5EA] border border-[#CBB79B]/60 space-y-2.5">
                <div className="text-xs font-medium text-[#3B3124] flex items-center gap-1.5">
                  <CheckSquare className="w-3.5 h-3.5" /> Syllabus checkpoints
                </div>
                <ul className="space-y-1.5">
                  {payload.required_subtopics.map((sub) => {
                    const isCovered = activeResource?.covered_subtopics?.some((c) =>
                      c.toLowerCase().includes(sub.toLowerCase().slice(0, 12))
                    );
                    return (
                      <li key={sub} className="flex items-start gap-2 text-xs text-[#5C4F3E]">
                        <CheckCircle2
                          className={`w-3.5 h-3.5 shrink-0 mt-0.5 ${isCovered ? "text-[#2F5E41]" : "text-[#857561]"}`}
                        />
                        <span>{sub}</span>
                      </li>
                    );
                  })}
                </ul>
              </div>

              {skillId && (
                <button
                  type="button"
                  onClick={() => {
                    onClose();
                    onLaunchVerify(skillId, payload.task_title);
                  }}
                  className="w-full h-10 px-4 rounded-lg bg-[#3B3124] hover:bg-[#1E1F21] text-xs font-medium text-[#F9F5EA] transition-colors"
                >
                  {isCompleted
                    ? "Prove mastery in verification →"
                    : "Already know this? Take verification →"}
                </button>
              )}
              <p className="text-[11px] text-[#857561] leading-relaxed">{payload.tos_notice}</p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
