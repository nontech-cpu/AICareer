# AI Career — Automated Explainer Video, Voiceover & YouTube Pipeline Architecture

This document captures the full end-to-end architecture, cost/compliance rules, multi-domain syllabus sourcing, and the working **`video-studio/`** implementation for producing branded, concept-level animated videos (`16:9` + `9:16`) across Engineering, AI/DSA, Marketing, SEO, Law, and Class 10–12—and automatically routing them into **AI Career's** `StudyVideoPlayer`.

---

## 1. End-to-End Pipeline Overview

```
[1. Grounded Topic Tree & Missing-Video Demand Queue]
        │  (NCERT TOC, Roadmap.sh, Marketing/SEO, Law, AI Career DB misses)
        ▼
[2. AI Storyboarder + Fact-Check Critic Pass]
        │  Outputs strict JSON matching VideoStoryboard schema
        │  (scene type, visual data, narration lines, readable captions)
        ▼
[3. Pluggable Voiceover Engine + Word/Scene Timestamps]
        │  • Dev / ₹0 Launch: Microsoft Edge TTS / Azure Speech (500K chars/mo free)
        │  • Low-Cost Indian Accent: Sarvam AI Bulbul (~₹20 per 10,000 chars)
        │  • Studio Cinema Voice: ElevenLabs (locked VOICE_ID, eleven_multilingual_v2)
        │  Outputs per-scene audio (.mp3) + exact measured durationSec
        ▼
[4. Remotion Motion Engine — video-studio/ (React → MP4)]
        │  Same JSON renders:
        │  • 16:9 Widescreen (1920×1080) → YouTube & AI Career StudyVideoPlayer
        │  • 9:16 Vertical (1080×1920)   → YouTube Shorts & Instagram Reels
        ▼
[5. Quality Gate + YouTube Scheduled Upload (YouTube Data API v3)]
        │  2–4 scheduled publishes/day (stay within quota & anti-spam rules)
        │  Optional: 1-click Hindi dub track (.mp3) attached via Multi-Language Audio
        ▼
[6. AI Career Platform Priority Sync]
        backend/app/engines/resource_curation_engine.py + adapters/youtube.py
        Priority 1: Match from official YOUTUBE_CHANNEL_ID
        Fallback: Verified external lectures + AI Study Guide
```

---

## 2. Current Working Implementation (`video-studio/`)

The code-driven motion studio is implemented and verified under `video-studio/` with **Warm Ivory Paper + Ink Ledger** visual tokens and persistent **`AI Career (@aicareer)`** branding.

### Directory & Files
- [package.json](file:///c:/Users/neera/OneDrive/Ai_career/video-studio/package.json) — Remotion `4.x`, React `18`, TypeScript, Lucide scripts (`render:landscape`, `render:vertical`, `render:all`)
- [tsconfig.json](file:///c:/Users/neera/OneDrive/Ai_career/video-studio/tsconfig.json) & [remotion.config.ts](file:///c:/Users/neera/OneDrive/Ai_career/video-studio/remotion.config.ts)
- [src/types.ts](file:///c:/Users/neera/OneDrive/Ai_career/video-studio/src/types.ts) — `PALETTE`, `FONTS`, and the strict `VideoStoryboard` / `StoryboardScene` TypeScript schema
- [src/components/StudioShell.tsx](file:///c:/Users/neera/OneDrive/Ai_career/video-studio/src/components/StudioShell.tsx) — Shared responsive frame (`16:9` & `9:16`): top category badge, `01..07` step pill, headline with highlight span, subtitle, center stage, readable caption bar, hairline progress bar, and footer (`AI Career` + `@aicareer` + animated waveform + `MM:SS / MM:SS` timer)
- [src/ExplainerComposition.tsx](file:///c:/Users/neera/OneDrive/Ai_career/video-studio/src/ExplainerComposition.tsx) — Loads `Inter` + `JetBrains Mono` fonts and maps storyboard scenes sequentially into Remotion `<Sequence>` blocks
- [src/Root.tsx](file:///c:/Users/neera/OneDrive/Ai_career/video-studio/src/Root.tsx) & [src/index.ts](file:///c:/Users/neera/OneDrive/Ai_career/video-studio/src/index.ts) — Registers `SlidingWindow16x9` (`1920×1080`) and `SlidingWindow9x16` (`1080×1920`) compositions

### Reusable Scene Primitives (`src/scenes/`)
1. [HookScene.tsx](file:///c:/Users/neera/OneDrive/Ai_career/video-studio/src/scenes/HookScene.tsx) (`kind: "hook"`) — Windowed card preview with animated moving highlight frame + live metric pill.
2. [SlidingArrayScene.tsx](file:///c:/Users/neera/OneDrive/Ai_career/video-studio/src/scenes/SlidingArrayScene.tsx) (`kind: "sliding_window"`) — Dual-mode (`brute_force` vs `sliding`) step-by-step array slide, live `-out` / `+in` indicators, running formula (`sum = prev - out + in`), operation counter, and `Best Max`.
3. [FlowScene.tsx](file:///c:/Users/neera/OneDrive/Ai_career/video-studio/src/scenes/FlowScene.tsx) (`kind: "flow"`) — Multi-node system/process pipeline with animated traveling dots (works for DSA, Marketing Funnels, SEO Crawling, Law Contracts, Integration slicing).
4. [ComparisonScene.tsx](file:///c:/Users/neera/OneDrive/Ai_career/video-studio/src/scenes/ComparisonScene.tsx) (`kind: "comparison"`) — Side-by-side metric comparison cards + bottom invariant formula bar.
5. [CodeTypingScene.tsx](file:///c:/Users/neera/OneDrive/Ai_career/video-studio/src/scenes/CodeTypingScene.tsx) (`kind: "code_typing"`) — Recessed Deep Ink editor with blinking cursor typing code, equations, or structured formulas character by character.
6. [ChecklistScene.tsx](file:///c:/Users/neera/OneDrive/Ai_career/video-studio/src/scenes/ChecklistScene.tsx) (`kind: "checklist"`) — 4-card pattern summary grid + Ink Brown closing CTA banner.

### Verified First Renders (Silent + On-Screen Captions)
- Storyboard: [src/storyboards/slidingWindow.ts](file:///c:/Users/neera/OneDrive/Ai_career/video-studio/src/storyboards/slidingWindow.ts) (7 scenes, 45s at 30fps = `1350` frames)
- Rendered `16:9` MP4: [out/sliding-window-16x9.mp4](file:///c:/Users/neera/OneDrive/Ai_career/video-studio/out/sliding-window-16x9.mp4) (`1920×1080`, `2.56 MB`)
- Rendered `9:16` MP4: [out/sliding-window-9x16.mp4](file:///c:/Users/neera/OneDrive/Ai_career/video-studio/out/sliding-window-9x16.mp4) (`1080×1920`, `3.28 MB`)

### Palette & Typography (Matches Web App)
- `ivoryPaper`: `#F9F5EA` (background)
- `crispPaper`: `#FDFBF6` (cards & caption bar)
- `warmParchment`: `#E8DBC6` (pills, highlight tags, formula callouts)
- `ledgerTan`: `#CBB79B` (1px–1.5px borders & dividers)
- `inkBrown`: `#3B3124` (active array highlight, icons, buttons, progress rule)
- `deepInk`: `#1E1F21` (primary text & code editor frame)
- Semantic accents: `#2F5E41` (Optimal/Verified), `#8C5A1E` (Ochre meta), `#991B1B` (Brute force/Warning)
- Fonts: `Inter` (`400`/`500`/`600`) + `JetBrains Mono` (`tabular-nums`)

### Render Commands
```powershell
cd video-studio
cmd /c "npm run render:landscape"
cmd /c "npm run render:vertical"
cmd /c "npm run render:all"
```

---

## 3. Voiceover Strategy, Sync Architecture & Exact Pricing

### Audio + Frame Sync Design (Next Implementation Upgrade)
1. Add `narration?: string` and `audioSrc?: string` fields on `BaseScene` in `src/types.ts`.
2. Pre-render pipeline generates one `.mp3` per scene (`public/audio/<topic>/<sceneId>.mp3`) and measures exact duration `durMs` via `music-metadata` or `ffprobe`.
3. Scene `durationSec = Math.max(minVisualSec, durMs / 1000 + 0.45)` so voiceover and animations stay frame-locked with zero awkward overlaps.
4. Inside `ExplainerComposition.tsx`, render `<Audio src={staticFile(scene.audioSrc)} />` inside each `<Sequence>`.
5. **Single Video + Bilingual Strategy:** Produce main videos in **clear Indian English** (maximum national + global acceptance and searchability). Reuse the exact same `VideoStoryboard` timing to optionally generate a translated **Hindi audio track** (`hindi_audio.mp3`) for YouTube's Multi-Language Audio track feature—eliminating double video rendering or duplicate channel clutter.

### Verified TTS Provider Options & Cost Table

| Provider | Tier / Cost | Audio Capacity | Commercial Rights | Best Use Stage |
| :--- | :--- | :--- | :--- | :--- |
| **ElevenLabs** | Free (`$0/mo`) | ~10,000 credits (~10 min) | **No** (non-commercial) | Testing voice style only |
| **ElevenLabs** | Starter (`$6/mo`) | ~30,000 credits (~30 min) | **Yes** + Instant Clone | ~30 short 1-min videos/mo |
| **ElevenLabs** | Creator (`$22/mo`) | ~121,000 credits (~2 hrs) | **Yes** + Pro Clone | ~120 short videos/mo (studio quality) |
| **ElevenLabs** | Pro (`$99/mo`) | ~600,000 credits (~10 hrs) | **Yes** (44.1kHz API) | Full-scale daily production |
| **Sarvam AI (`Bulbul`)** | Pay-as-you-go (`₹20 / 10K chars`) | ₹100+ free signup credits | **Yes** | Natural Indian English & Hinglish (`~₹2/min`) |
| **Azure Speech / `edge-tts`** | Free tier (`₹0`) | 500,000 chars/mo (~500 min) | **Yes** (Azure Free Tier) | Prototype & early channel ramp at `₹0` TTS cost |
| **Kokoro-82M (Local)** | Self-hosted (`₹0`) | Unlimited on local GPU/CPU | Open weights | Unlimited English-only drafts |

*(Approx. rule of thumb: 1 minute of fast educational speech = ~800–1,000 characters.)*

---

## 4. Multi-Domain Syllabus & Content Sourcing Engine

Instead of relying on ungrounded LLM guesses for unfamiliar fields, populate a **Master Topic Tree** from structured public/official syllabi:

1. **Class 10 & Class 12:** Official **NCERT / CBSE** syllabus PDFs and chapter indexes (Maths *Integration, Trigonometry*, Physics *Electricity, Optics*, Chemistry, Economics, Commerce).
2. **Engineering / CS / AI / DevOps:** Open-source **Roadmap.sh** JSON graphs + university (MIT OCW / NPTEL) topic ladders with explicit `depends_on` prerequisites.
3. **Marketing & SEO:** **Google Digital Garage**, **HubSpot Academy**, and **Ahrefs SEO Beginner Guide** module trees (*Fundamentals → Audience/ICP → Funnel → Crawl/Index/On-Page/Off-Page SEO → Paid Ads → Analytics/ROAS*).
4. **Law & Compliance:** **CLAT / LLB / Bare Acts** topic structure (*Contract Act: Offer → Acceptance → Consideration → Remedies*, Constitutional Law, IPR).

### Future Generic Visual Scenes Needed (To Cover 90%+ Non-Coding Subjects)
In addition to the 6 built scenes, add 2–3 domain-agnostic visual components in `video-studio/src/scenes/`:
- `MathGraphScene.tsx` — Coordinate curves, tangent/area-under-curve slices (for Integration, Economics demand/supply, Analytics).
- `TimelineCaseScene.tsx` — Stepwise event/statute cards (for Law cases, History, Product case studies).
- `MatrixDiagramScene.tsx` — 2×2 / funnel shapes (for Marketing 4Ps, TOFU/MOFU/BOFU funnels, SWOT).

### Quality Assurance Pass (LLM Critic)
Every generated storyboard JSON goes through a **second verification prompt** before rendering:
- Validates domain accuracy (formulas, definitions, tax/legal terminology, NCERT/SEO accuracy).
- Validates visual constraints (max characters per title/card/caption to avoid frame overflow in `9:16` and `16:9`).

---

## 5. YouTube Automation Rules, Quotas & Platform Integration

### Critical YouTube API Constraints
1. **Daily Quota Ceiling:** Default YouTube Data API v3 allowance is **10,000 units/day**. One `videos.insert` upload costs **~1,600 units** → max **~6 automated uploads/day** unless Google approves a Quota Extension.
2. **OAuth Compliance Audit Lock:** Videos uploaded by an unverified Google Cloud OAuth project stay **permanently locked to Private**. You must pass YouTube API Services Compliance Audit before automated **Public** publishing works.
3. **Anti-Spam Cadence:** Never publish 24 automated videos/day (hourly cron). Instead, **batch-render locally for free**, run a quick 2-minute visual sanity check, and schedule **2–4 videos/day** using YouTube's `status.publishAt` timestamp.

### Demand-First Queue + AI Career Integration
When ready to connect `video-studio/` with the AI Career web platform:
1. Add `YOUTUBE_CHANNEL_ID` in [backend/app/core/config.py](file:///c:/Users/neera/OneDrive/Ai_career/backend/app/core/config.py) and `.env`.
2. Update [backend/app/adapters/youtube.py](file:///c:/Users/neera/OneDrive/Ai_career/backend/app/adapters/youtube.py) and [backend/app/engines/resource_curation_engine.py](file:///c:/Users/neera/OneDrive/Ai_career/backend/app/engines/resource_curation_engine.py):
   - **Priority 1:** Query `channelId=<YOUTUBE_CHANNEL_ID>` for matching concept lectures from your official AI Career YouTube channel.
   - **Demand Logger:** Whenever a student opens a topic via [backend/app/api/v1/resources.py](file:///c:/Users/neera/OneDrive/Ai_career/backend/app/api/v1/resources.py) that is not yet on your channel, log the `(skill, concept)` request count so `video-studio/` renders the highest-demand missing videos first, while external vetted lectures serve as fallback in the meantime.
