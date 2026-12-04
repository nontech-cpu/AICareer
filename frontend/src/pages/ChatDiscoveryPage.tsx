import React, { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Bot, Check, CheckSquare, Edit3, Send, SkipForward, User, X } from "lucide-react";
import { apiFetch } from "../api/client";
import { CreativeLoader } from "../components/CreativeLoader";
import { useAuth } from "../context/AuthContext";

interface Turn {
  id: string;
  speaker: "AI" | "STUDENT";
  message_text: string;
  quick_options: string[];
  allow_multiple?: boolean;
  needs_confirmation: boolean;
}

export function ChatDiscoveryPage() {
  const nav = useNavigate();
  const { refreshUser } = useAuth();
  const [turns, setTurns] = useState<Turn[]>([]);
  const [status, setStatus] = useState("IN_PROGRESS");
  const [collectedState, setCollectedState] = useState<Record<string, unknown>>({});
  const [selectedOptions, setSelectedOptions] = useState<string[]>([]);
  const [input, setInput] = useState("");
  const [editingTurnId, setEditingTurnId] = useState<string | null>(null);
  const [editingText, setEditingText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const scrollRef = useRef<HTMLDivElement | null>(null);

  const loadState = async () => {
    const res = await apiFetch<{
      turns: Turn[];
      session: { status: string; collected_state: Record<string, unknown> } | null;
    }>("/onboarding/state");
    setTurns(res.turns);
    if (res.session) {
      setStatus(res.session.status);
      setCollectedState(res.session.collected_state || {});
    }
  };

  useEffect(() => {
    void loadState();
  }, []);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [turns, busy]);

  const lastAiTurn = [...turns].reverse().find((t) => t.speaker === "AI");
  const allowMultiple = lastAiTurn?.allow_multiple !== false;

  const toggleOption = (opt: string) => {
    setSelectedOptions((prev) => {
      if (!allowMultiple) {
        return prev.includes(opt) ? [] : [opt];
      }
      return prev.includes(opt) ? prev.filter((x) => x !== opt) : [...prev, opt];
    });
  };

  const sendTurn = async (skip = false) => {
    if (!skip && selectedOptions.length === 0 && !input.trim()) return;
    setError(null);
    setBusy(true);
    try {
      const res = await apiFetch<{ session_status: string; collected_state: Record<string, unknown> }>(
        "/onboarding/discovery/turn",
        {
          method: "POST",
          body: JSON.stringify({
            selected_options: skip ? [] : selectedOptions,
            answer: skip ? null : input.trim() || null,
            skip,
          }),
        }
      );
      setInput("");
      setSelectedOptions([]);
      setStatus(res.session_status);
      setCollectedState(res.collected_state || {});
      await loadState();
      if (res.session_status === "COMPLETED") {
        await refreshUser();
      }
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    void sendTurn(false);
  };

  const startEditingTurn = (turn: Turn) => {
    setEditingTurnId(turn.id);
    setEditingText(turn.message_text);
  };

  const saveEditedTurn = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingTurnId || !editingText.trim()) return;
    setError(null);
    setBusy(true);
    try {
      const res = await apiFetch<{ session_status: string; collected_state: Record<string, unknown> }>(
        `/onboarding/discovery/turn/${encodeURIComponent(editingTurnId)}`,
        {
          method: "PATCH",
          body: JSON.stringify({ answer: editingText.trim(), selected_options: [] }),
        }
      );
      setEditingTurnId(null);
      setEditingText("");
      setSelectedOptions([]);
      setStatus(res.session_status);
      setCollectedState(res.collected_state || {});
      await loadState();
      await refreshUser();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const capturedEntries = Object.entries(collectedState).filter(([k, v]) => !k.startsWith("_") && Boolean(v));

  // State values come from the LLM and can be nested; render readable text instead of raw JSON.
  const formatValue = (v: unknown): string => {
    if (v === null || v === undefined) return "";
    if (Array.isArray(v)) return v.map(formatValue).filter(Boolean).join(", ");
    if (typeof v === "object") {
      return Object.entries(v as Record<string, unknown>)
        .filter(([k, x]) => k !== "confidence" && formatValue(x))
        .map(([k, x]) => `${k.replace(/_/g, " ")}: ${formatValue(x)}`)
        .join(" · ");
    }
    return String(v);
  };

  return (
    <div className="grid lg:grid-cols-12 gap-6 animate-fade-up">
      {/* Left Rail: Live Discovery Ledger */}
      <aside className="lg:col-span-4 space-y-4">
        <div className="surface-card rounded-2xl p-5 space-y-4">
          <div className="flex items-center justify-between pb-3 border-b border-[#CBB79B]/55">
            <span className="text-xs font-medium text-[#1E1F21]">Discovery ledger</span>
            <span
              className={`text-[11px] font-mono px-2 py-0.5 rounded border ${
                status === "COMPLETED"
                  ? "bg-[#2F5E41]/10 text-[#2F5E41] border-[#2F5E41]/25"
                  : "bg-[#E8DBC6] text-[#3B3124] border-[#CBB79B]"
              }`}
            >
              {status === "COMPLETED" ? "Complete" : "In progress"}
            </span>
          </div>

          <p className="text-xs text-[#5C4F3E] leading-relaxed">
            Progress saves on every turn. You can tick one or multiple choices, type details, or edit any earlier answer.
          </p>

          <div className="space-y-2 pt-1">
            {capturedEntries.length === 0 ? (
              <div className="p-3 rounded-lg bg-[#F9F5EA] border border-[#CBB79B]/50 text-xs text-[#857561]">
                Captured notes appear here as the interview progresses
              </div>
            ) : (
              capturedEntries.map(([key, val]) => (
                <div key={key} className="p-3 rounded-lg bg-[#F9F5EA] border border-[#CBB79B]/50">
                  <div className="text-[11px] font-mono text-[#857561] capitalize">{key.replace(/_/g, " ")}</div>
                  {Array.isArray(val) && val.some((x) => x && typeof x === "object") ? (
                    <ul className="text-xs text-[#1E1F21] mt-0.5 break-words list-disc pl-4 space-y-0.5">
                      {val.map((item, i) => (
                        <li key={i}>{formatValue(item)}</li>
                      ))}
                    </ul>
                  ) : (
                    <div className="text-xs text-[#1E1F21] mt-0.5 break-words">{formatValue(val)}</div>
                  )}
                </div>
              ))
            )}
          </div>

          <button
            onClick={() => nav("/profile/review")}
            className="w-full h-9 rounded-lg border border-[#CBB79B] bg-[#FDFBF6] hover:bg-[#E8DBC6] text-xs font-medium text-[#3B3124] hover:text-[#1E1F21] transition-colors"
          >
            Review profile draft
          </button>
        </div>
      </aside>

      {/* Right Main Chat Workspace */}
      <section className="lg:col-span-8 flex flex-col surface-card rounded-2xl overflow-hidden min-h-[560px]">
        <div className="px-6 py-4 border-b border-[#CBB79B]/55 flex items-center justify-between bg-[#FDFBF6]">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-lg bg-[#E8DBC6] border border-[#CBB79B] flex items-center justify-center text-[#3B3124]">
              <Bot className="w-4 h-4" strokeWidth={1.5} />
            </div>
            <div>
              <h1 className="font-display font-semibold text-base text-[#1E1F21]">AI discovery counselor</h1>
              <p className="text-xs text-[#857561]">One focused question at a time • Auto-saved</p>
            </div>
          </div>
        </div>

        {error && (
          <div className="mx-6 mt-4 p-3 rounded-lg bg-[#FEF2F2] border border-[#991B1B]/25 text-[#991B1B] text-xs">
            {error}
          </div>
        )}

        <div ref={scrollRef} className="flex-1 p-5 sm:p-6 space-y-4 max-h-[430px] overflow-y-auto bg-[#F9F5EA]/70">
          {turns.map((turn) => {
            const isStudent = turn.speaker === "STUDENT";
            const isEditing = editingTurnId === turn.id;
            return (
              <div key={turn.id} className={`flex items-end gap-2.5 group ${isStudent ? "justify-end" : "justify-start"}`}>
                {!isStudent && (
                  <div className="w-7 h-7 rounded-lg bg-[#FDFBF6] border border-[#CBB79B] flex items-center justify-center text-[#5C4F3E] shrink-0">
                    <Bot className="w-4 h-4" strokeWidth={1.5} />
                  </div>
                )}
                {isStudent && !isEditing && (
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => startEditingTurn(turn)}
                    aria-label={`Edit message: ${turn.message_text}`}
                    title="Edit this answer and branch AI response"
                    className="opacity-70 group-hover:opacity-100 p-1.5 rounded-lg border border-[#CBB79B] bg-[#FDFBF6] hover:bg-[#E8DBC6] text-[#5C4F3E] hover:text-[#1E1F21] transition-colors shrink-0"
                  >
                    <Edit3 className="w-3.5 h-3.5" strokeWidth={1.5} />
                  </button>
                )}
                <div
                  className={`max-w-[82%] rounded-xl px-4 py-3 text-sm leading-relaxed ${
                    isStudent
                      ? "bg-[#3B3124] text-[#F9F5EA]"
                      : "bg-[#FDFBF6] text-[#1E1F21] border border-[#CBB79B]/70"
                  }`}
                >
                  {isEditing ? (
                    <form onSubmit={saveEditedTurn} className="space-y-2 min-w-[240px]">
                      <textarea
                        rows={2}
                        value={editingText}
                        onChange={(e) => setEditingText(e.target.value)}
                        aria-label="Edit your answer"
                        className="w-full rounded-lg border border-[#F9F5EA]/30 bg-[#1E1F21] px-3 py-2 text-xs sm:text-sm text-[#F9F5EA] focus:outline-none"
                      />
                      <div className="flex items-center justify-end gap-1.5">
                        <button
                          type="button"
                          onClick={() => setEditingTurnId(null)}
                          className="px-2.5 py-1 rounded bg-[#1E1F21] hover:bg-black text-xs text-[#F9F5EA]/90 flex items-center gap-1 transition-colors"
                        >
                          <X className="w-3 h-3" strokeWidth={1.5} /> Cancel
                        </button>
                        <button
                          type="submit"
                          disabled={busy || !editingText.trim()}
                          className="px-3 py-1 rounded bg-[#E8DBC6] hover:bg-[#FDFBF6] text-xs font-medium text-[#1E1F21] transition-colors"
                        >
                          {busy ? "Updating..." : "Save & Update AI"}
                        </button>
                      </div>
                    </form>
                  ) : (
                    <p className="whitespace-pre-wrap">{turn.message_text}</p>
                  )}
                </div>
                {isStudent && (
                  <div className="w-7 h-7 rounded-lg bg-[#E8DBC6] border border-[#CBB79B] flex items-center justify-center text-[#3B3124] shrink-0">
                    <User className="w-4 h-4" strokeWidth={1.5} />
                  </div>
                )}
              </div>
            );
          })}
          {busy && (
            <CreativeLoader
              variant="chat"
              label="Analyzing your answer..."
              sublabel="Updating discovery context and checking remaining pillars"
            />
          )}
        </div>

        {/* Bottom Selection & Input Dock */}
        <div className="p-4 sm:p-5 border-t border-[#CBB79B]/55 bg-[#FDFBF6] space-y-3">
          {status === "COMPLETED" ? (
            <div className="p-4 rounded-xl border border-[#CBB79B] bg-[#E8DBC6]/55 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <span className="text-sm text-[#1E1F21]">
                Personalized 1–5★ Skill &amp; Concept Refinement map is ready. Rate your familiarity to build your plan.
              </span>
              <button
                onClick={() => nav("/refine")}
                className="h-9 px-4 rounded-lg bg-[#3B3124] hover:bg-[#1E1F21] text-xs font-medium text-[#F9F5EA] shrink-0 transition-colors"
              >
                Open 1–5★ Refine
              </button>
            </div>
          ) : (
            <>
              {lastAiTurn && lastAiTurn.quick_options?.length > 0 && (
                <div className="space-y-2">
                  <div className="flex items-center justify-between text-xs">
                    <span className="text-[#5C4F3E] flex items-center gap-1.5">
                      <CheckSquare className="w-3.5 h-3.5 text-[#3B3124]" strokeWidth={1.5} />
                      {allowMultiple
                        ? "Multi-select enabled: tick any that apply, then press Send"
                        : "Select an option below or type your own answer"}
                    </span>
                    {selectedOptions.length > 0 && (
                      <span className="font-mono text-xs text-[#3B3124] font-medium tabular-nums">
                        {selectedOptions.length} selected
                      </span>
                    )}
                  </div>

                  <div className="flex flex-wrap gap-2">
                    {lastAiTurn.quick_options.map((opt) => {
                      const checked = selectedOptions.includes(opt);
                      return (
                        <button
                          key={opt}
                          type="button"
                          disabled={busy}
                          onClick={() => toggleOption(opt)}
                          aria-pressed={checked}
                          className={`px-3 py-2 rounded-lg text-xs font-medium flex items-center gap-2 border transition-colors ${
                            checked
                              ? "bg-[#E8DBC6] border-[#3B3124] text-[#1E1F21]"
                              : "bg-[#F9F5EA] border-[#CBB79B]/75 text-[#3B3124] hover:bg-[#E8DBC6]/75 hover:border-[#3B3124]/40 hover:text-[#1E1F21]"
                          }`}
                        >
                          <span
                            className={`w-4 h-4 rounded flex items-center justify-center border ${
                              checked
                                ? "bg-[#3B3124] border-[#3B3124] text-[#F9F5EA]"
                                : "border-[#CBB79B] bg-[#FDFBF6]"
                            }`}
                          >
                            {checked && <Check className="w-3 h-3" strokeWidth={2} />}
                          </span>
                          <span>{opt}</span>
                        </button>
                      );
                    })}
                  </div>
                </div>
              )}

              <form onSubmit={handleSubmit} className="flex flex-wrap sm:flex-nowrap gap-2">
                <input
                  type="text"
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  placeholder={
                    selectedOptions.length > 0
                      ? "Add optional notes or press Send..."
                      : "Type your answer in your chosen language..."
                  }
                  disabled={busy}
                  className="flex-1 min-w-[200px] h-10 rounded-lg border border-[#CBB79B] bg-[#F9F5EA] px-3.5 text-sm text-[#1E1F21] placeholder:text-[#857561] focus:border-[#3B3124] focus:outline-none"
                />
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void sendTurn(true)}
                  className="h-10 px-3.5 rounded-lg border border-[#CBB79B] bg-[#FDFBF6] text-[#5C4F3E] hover:bg-[#E8DBC6] hover:text-[#1E1F21] text-xs font-medium flex items-center gap-1.5 transition-colors"
                >
                  <SkipForward className="w-3.5 h-3.5" strokeWidth={1.5} />
                  Skip
                </button>
                <button
                  type="submit"
                  disabled={busy || (selectedOptions.length === 0 && !input.trim())}
                  className="h-10 px-5 rounded-lg bg-[#3B3124] hover:bg-[#1E1F21] text-[#F9F5EA] text-xs font-medium flex items-center gap-1.5 disabled:opacity-40 transition-colors"
                >
                  {busy ? (
                    <CreativeLoader label="Sending..." />
                  ) : (
                    <>
                      <Send className="w-3.5 h-3.5" strokeWidth={1.5} />
                      <span>{selectedOptions.length > 1 ? `Send (${selectedOptions.length})` : "Send"}</span>
                    </>
                  )}
                </button>
              </form>
            </>
          )}
        </div>
      </section>
    </div>
  );
}
