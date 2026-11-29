import React, { useEffect, useState } from "react";
import { AlertTriangle, Lock, ShieldAlert } from "lucide-react";

export interface IntegrityTelemetry {
  paste_attempts: number;
  tab_switches: number;
  active_seconds: number;
}

interface AntiCheatCodeEditorProps {
  value: string;
  onChange: (val: string) => void;
  languageSlug: string;
  pasteBlockedMessage: string;
  readOnly?: boolean;
  onTelemetryChange: (telemetry: IntegrityTelemetry) => void;
}

export function AntiCheatCodeEditor({
  value,
  onChange,
  languageSlug,
  pasteBlockedMessage,
  readOnly = false,
  onTelemetryChange,
}: AntiCheatCodeEditorProps) {
  const [pasteAttempts, setPasteAttempts] = useState(0);
  const [tabSwitches, setTabSwitches] = useState(0);
  const [activeSeconds, setActiveSeconds] = useState(0);
  const [bannerMsg, setBannerMsg] = useState<string | null>(null);

  useEffect(() => {
    const timer = window.setInterval(() => {
      setActiveSeconds((s) => s + 1);
    }, 1000);

    const handleVisibility = () => {
      if (document.hidden) {
        setTabSwitches((prev) => prev + 1);
      }
    };
    const handleBlur = () => {
      setTabSwitches((prev) => prev + 1);
    };

    document.addEventListener("visibilitychange", handleVisibility);
    window.addEventListener("blur", handleBlur);
    return () => {
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", handleVisibility);
      window.removeEventListener("blur", handleBlur);
    };
  }, []);

  useEffect(() => {
    onTelemetryChange({
      paste_attempts: pasteAttempts,
      tab_switches: tabSwitches,
      active_seconds: activeSeconds,
    });
  }, [pasteAttempts, tabSwitches, activeSeconds, onTelemetryChange]);

  const blockPaste = (e: React.SyntheticEvent) => {
    e.preventDefault();
    setPasteAttempts((p) => p + 1);
    setBannerMsg(pasteBlockedMessage);
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "v") {
      e.preventDefault();
      setPasteAttempts((p) => p + 1);
      setBannerMsg(pasteBlockedMessage);
      return;
    }
    if (e.key === "Tab") {
      e.preventDefault();
      const target = e.currentTarget;
      const start = target.selectionStart;
      const end = target.selectionEnd;
      const updated = value.slice(0, start) + "    " + value.slice(end);
      onChange(updated);
      window.requestAnimationFrame(() => {
        target.selectionStart = target.selectionEnd = start + 4;
      });
    }
  };

  return (
    <div className="rounded-xl border border-[#CBB79B] bg-[#1E1F21] overflow-hidden shadow-sm">
      <div className="px-4 py-2.5 bg-[#E8DBC6] border-b border-[#CBB79B] flex flex-wrap items-center justify-between gap-2 text-xs">
        <div className="flex items-center gap-2">
          <div className="flex items-center gap-1.5 mr-1">
            <span className="w-2.5 h-2.5 rounded-full bg-[#991B1B]/65" />
            <span className="w-2.5 h-2.5 rounded-full bg-[#8C5A1E]/65" />
            <span className="w-2.5 h-2.5 rounded-full bg-[#2F5E41]/65" />
          </div>
          <span className="font-mono text-[#1E1F21] font-medium flex items-center gap-1.5">
            <Lock className="w-3.5 h-3.5 text-[#3B3124]" />
            CLI sandbox ({languageSlug.toUpperCase()}) • Paste disabled
          </span>
        </div>
        <div className="flex items-center gap-3 font-mono text-[11px] text-[#5C4F3E] tabular-nums">
          <span>Time: {activeSeconds}s</span>
          <span className={tabSwitches > 0 ? "text-[#8C5A1E] font-medium" : ""}>Tabs: {tabSwitches}</span>
          <span className={pasteAttempts > 0 ? "text-[#991B1B] font-medium" : ""}>Pastes: {pasteAttempts}</span>
        </div>
      </div>

      {bannerMsg && (
        <div className="px-4 py-2.5 bg-[#FEF2F2] border-b border-[#991B1B]/25 text-[#991B1B] text-xs flex items-center gap-2">
          <ShieldAlert className="w-4 h-4 shrink-0" />
          <span>{bannerMsg}</span>
        </div>
      )}

      <textarea
        value={value}
        onChange={(e) => onChange(e.target.value)}
        onPaste={blockPaste}
        onDrop={blockPaste}
        onContextMenu={(e) => e.preventDefault()}
        onKeyDown={handleKeyDown}
        readOnly={readOnly}
        spellCheck={false}
        aria-label="Coding CLI Editor"
        rows={14}
        className="w-full p-4 bg-[#1E1F21] text-[#F9F5EA] font-mono text-sm leading-6 focus:outline-none resize-y"
      />
      <div className="px-4 py-2.5 bg-[#E8DBC6] border-t border-[#CBB79B] text-[11px] text-[#5C4F3E] flex items-center gap-2">
        <AlertTriangle className="w-3.5 h-3.5 text-[#8C5A1E] shrink-0" />
        <span>Anti-cheat integrity active: clipboard paste is disabled and tab switches are logged for authenticity scoring.</span>
      </div>
    </div>
  );
}
