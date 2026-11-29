import { MessageSquare } from "lucide-react";

interface LogicExplanationBoxProps {
  title?: string;
  placeholder?: string;
  preferredLanguage: string;
  promptHint?: string;
  value: string;
  onChange: (val: string) => void;
}

export function LogicExplanationBox({
  title = "Explain your logic (Feynman reasoning)",
  placeholder = "Explain the why behind your approach, time/space complexity or trade-offs, and key edge cases...",
  preferredLanguage,
  promptHint,
  value,
  onChange,
}: LogicExplanationBoxProps) {
  return (
    <div className="surface-card rounded-xl p-5 space-y-3 border border-[#CBB79B]/70">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <MessageSquare className="w-4 h-4 text-[#3B3124]" />
          <h3 className="font-display text-base font-semibold text-[#1E1F21]">{title}</h3>
        </div>
        <span className="text-[11px] font-mono px-2.5 py-1 rounded bg-[#E8DBC6] text-[#3B3124] border border-[#CBB79B]">
          Language: {preferredLanguage.toUpperCase()}
        </span>
      </div>
      {promptHint && <p className="text-xs text-[#5C4F3E] leading-relaxed">{promptHint}</p>}
      <textarea
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder}
        aria-label="Explain Your Logic"
        rows={5}
        className="w-full rounded-lg border border-[#CBB79B] bg-[#F9F5EA] px-4 py-3 text-sm text-[#1E1F21] placeholder:text-[#857561] focus:border-[#3B3124] focus:outline-none transition-colors leading-relaxed"
      />
      <p className="text-[11px] text-[#857561] leading-relaxed">
        Evaluated on reasoning clarity and domain structure, not English fluency.
      </p>
    </div>
  );
}
