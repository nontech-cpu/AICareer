export const PALETTE = {
  ivoryPaper: "#F9F5EA",
  crispPaper: "#FDFBF6",
  warmParchment: "#E8DBC6",
  ledgerTan: "#CBB79B",
  inkBrown: "#3B3124",
  deepInk: "#1E1F21",
  secondaryInk: "#5C4F3E",
  mutedInk: "#857561",
  ochre: "#8C5A1E",
  positive: "#2F5E41",
  negative: "#991B1B",
} as const;

export const FONTS = {
  sans: '"Inter", system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif',
  mono: '"JetBrains Mono", ui-monospace, SFMono-Regular, monospace',
} as const;

export type SceneKind =
  | "hook"
  | "comparison"
  | "sliding_window"
  | "flow"
  | "code_typing"
  | "checklist";

export interface BaseScene {
  id: string;
  stepTag: string;      // e.g. "01 • INTUITION"
  title: string;        // Main headline (2-7 words)
  accentWord?: string;  // Highlighted word inside title
  subtitle: string;     // Crisp subtitle explanation
  caption: string;      // Bottom readable on-screen caption (no audio mode)
  durationSec: number;  // Duration in seconds (later driven automatically by TTS)
}

export interface HookSceneData extends BaseScene {
  kind: "hook";
  badgeText: string;
  previewArray: number[];
  windowSize: number;
  targetNote: string;
}

export interface ComparisonSceneData extends BaseScene {
  kind: "comparison";
  left: {
    label: string;
    metric: string;
    detail: string;
    tone: "negative" | "ochre";
  };
  right: {
    label: string;
    metric: string;
    detail: string;
    tone: "positive";
  };
  bottomFormula: string;
}

export interface SlidingWindowSceneData extends BaseScene {
  kind: "sliding_window";
  array: number[];
  windowSize: number;
  goalLabel: string;
  mode: "brute_force" | "sliding";
}

export interface FlowSceneData extends BaseScene {
  kind: "flow";
  nodes: { label: string; sub: string; highlight?: boolean }[];
  operationTag: string;
  resultPill: string;
}

export interface CodeTypingSceneData extends BaseScene {
  kind: "code_typing";
  filename: string;
  codeLines: string[];
  callout: string;
}

export interface ChecklistSceneData extends BaseScene {
  kind: "checklist";
  items: { label: string; badge: string }[];
  closingBanner: string;
}

export type StoryboardScene =
  | HookSceneData
  | ComparisonSceneData
  | SlidingWindowSceneData
  | FlowSceneData
  | CodeTypingSceneData
  | ChecklistSceneData;

export interface VideoStoryboard {
  id: string;
  category: string;
  brandName: string;
  brandHandle: string;
  fps: number;
  scenes: StoryboardScene[];
}
