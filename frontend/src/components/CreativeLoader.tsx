interface CreativeLoaderProps {
  label?: string;
  sublabel?: string;
  variant?: "inline" | "panel" | "chat";
}

export function CreativeLoader({
  label = "Thinking...",
  sublabel,
  variant = "inline",
}: CreativeLoaderProps) {
  if (variant === "inline") {
    return (
      <span className="inline-flex items-center gap-2">
        <span className="relative inline-flex w-4 h-4 items-center justify-center">
          <span className="w-4 h-4 rounded-full border-2 border-current/25 border-t-current animate-spin" />
        </span>
        {label && <span>{label}</span>}
      </span>
    );
  }

  if (variant === "chat") {
    return (
      <div className="flex items-end gap-2.5 justify-start animate-fade-up">
        <div className="w-7 h-7 rounded-lg bg-[#E8DBC6] border border-[#CBB79B] flex items-center justify-center text-[#3B3124] shrink-0">
          <span className="w-3.5 h-3.5 rounded-full border-2 border-[#3B3124]/25 border-t-[#3B3124] animate-spin" />
        </div>
        <div className="rounded-xl px-4 py-3 bg-[#FDFBF6] border border-[#CBB79B]/60 flex items-center gap-3 text-xs sm:text-sm text-[#1E1F21]">
          <div>
            <div className="font-medium text-[#1E1F21]">{label}</div>
            {sublabel && <div className="text-[11px] text-[#857561]">{sublabel}</div>}
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="surface-card rounded-2xl p-10 flex flex-col items-center justify-center text-center gap-3 animate-fade-up">
      <div className="w-9 h-9 rounded-full border-2 border-[#CBB79B] border-t-[#3B3124] animate-spin" />
      <div className="space-y-1">
        <p className="font-display font-medium text-[#1E1F21] text-base">{label}</p>
        {sublabel && <p className="text-xs text-[#5C4F3E]">{sublabel}</p>}
      </div>
    </div>
  );
}
