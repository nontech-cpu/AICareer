import React from "react";
import {
  AbsoluteFill,
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { FONTS, PALETTE } from "../types";

interface StudioShellProps {
  category: string;
  brandName: string;
  brandHandle: string;
  stepTag: string;
  title: string;
  accentWord?: string;
  subtitle: string;
  caption: string;
  globalFrame: number;
  totalFrames: number;
  children: React.ReactNode;
}

function formatTime(sec: number): string {
  const s = Math.max(0, Math.floor(sec));
  const m = Math.floor(s / 60);
  const rem = s % 60;
  return `${String(m).padStart(2, "0")}:${String(rem).padStart(2, "0")}`;
}

export const StudioShell: React.FC<StudioShellProps> = ({
  category,
  brandName,
  brandHandle,
  stepTag,
  title,
  accentWord,
  subtitle,
  caption,
  globalFrame,
  totalFrames,
  children,
}) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const isVertical = height > width;

  const enter = spring({
    frame,
    fps,
    config: { damping: 18, stiffness: 140, mass: 0.8 },
  });

  const titleOpacity = interpolate(enter, [0, 1], [0, 1]);
  const titleY = interpolate(enter, [0, 1], [22, 0]);
  const progressPct = Math.min(100, (globalFrame / Math.max(1, totalFrames - 1)) * 100);

  const curSec = globalFrame / fps;
  const totalSec = totalFrames / fps;

  // Render title with optional accent word highlighted cleanly inside Warm Parchment pill/ink
  const renderTitle = () => {
    if (!accentWord || !title.includes(accentWord)) {
      return <span>{title}</span>;
    }
    const idx = title.indexOf(accentWord);
    const before = title.slice(0, idx);
    const after = title.slice(idx + accentWord.length);
    return (
      <>
        <span>{before}</span>
        <span
          style={{
            backgroundColor: PALETTE.warmParchment,
            color: PALETTE.inkBrown,
            padding: isVertical ? "4px 14px" : "2px 14px",
            borderRadius: 10,
            borderBottom: `3px solid ${PALETTE.inkBrown}`,
            display: "inline-block",
          }}
        >
          {accentWord}
        </span>
        <span>{after}</span>
      </>
    );
  };

  // Smooth deterministic waveform bars synced to frame
  const waveBars = Array.from({ length: isVertical ? 18 : 28 }, (_, i) => {
    const wave = Math.abs(Math.sin(globalFrame * 0.22 + i * 0.65));
    const h = 6 + wave * 18;
    const isActive = (i / (isVertical ? 18 : 28)) * 100 <= progressPct + 4;
    return { h, isActive };
  });

  return (
    <AbsoluteFill
      style={{
        backgroundColor: PALETTE.ivoryPaper,
        fontFamily: FONTS.sans,
        color: PALETTE.deepInk,
        padding: isVertical ? "56px 52px 44px" : "44px 72px 34px",
        display: "flex",
        flexDirection: "column",
        justifyContent: "space-between",
      }}
    >
      {/* Top editorial ledger rule + step badge + headline */}
      <div
        style={{
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          textAlign: "center",
          gap: isVertical ? 14 : 10,
          opacity: titleOpacity,
          transform: `translateY(${titleY}px)`,
        }}
      >
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 10,
            fontFamily: FONTS.mono,
            fontSize: isVertical ? 19 : 14,
            letterSpacing: "0.06em",
            color: PALETTE.ochre,
            fontWeight: 500,
          }}
        >
          <span
            style={{
              width: 7,
              height: 7,
              borderRadius: 99,
              backgroundColor: PALETTE.negative,
              display: "inline-block",
            }}
          />
          <span>{category}</span>
        </div>

        <div
          style={{
            fontFamily: FONTS.mono,
            fontSize: isVertical ? 20 : 14,
            fontWeight: 500,
            color: PALETTE.inkBrown,
            backgroundColor: PALETTE.warmParchment,
            border: `1px solid ${PALETTE.ledgerTan}`,
            borderRadius: 999,
            padding: isVertical ? "6px 20px" : "4px 16px",
          }}
        >
          {stepTag}
        </div>

        <h1
          style={{
            margin: 0,
            marginTop: 4,
            fontSize: isVertical ? 54 : 46,
            lineHeight: 1.15,
            fontWeight: 600,
            letterSpacing: "-0.02em",
            color: PALETTE.deepInk,
            maxWidth: isVertical ? 960 : 1200,
          }}
        >
          {renderTitle()}
        </h1>

        <p
          style={{
            margin: 0,
            fontSize: isVertical ? 27 : 21,
            fontWeight: 400,
            color: PALETTE.secondaryInk,
            maxWidth: isVertical ? 880 : 960,
            lineHeight: 1.38,
          }}
        >
          {subtitle}
        </p>
      </div>

      {/* Center Stage Visual Workspace */}
      <div
        style={{
          flex: 1,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          padding: isVertical ? "28px 0" : "18px 0",
        }}
      >
        {children}
      </div>

      {/* Bottom Caption + Persistent Brand Ledger Footer */}
      <div style={{ display: "flex", flexDirection: "column", gap: isVertical ? 20 : 14 }}>
        {/* Clean On-Screen Explainer Caption (makes silent playback effortless to learn from) */}
        <div
          style={{
            alignSelf: "center",
            backgroundColor: PALETTE.crispPaper,
            border: `1.5px solid ${PALETTE.ledgerTan}`,
            borderRadius: 12,
            padding: isVertical ? "14px 24px" : "10px 22px",
            maxWidth: isVertical ? 940 : 1080,
            textAlign: "center",
            boxShadow: "0 2px 8px rgba(59, 49, 36, 0.06)",
          }}
        >
          <span
            style={{
              fontSize: isVertical ? 24 : 18,
              fontWeight: 500,
              color: PALETTE.deepInk,
              lineHeight: 1.35,
            }}
          >
            {caption}
          </span>
        </div>

        {/* Thin Progress Hairline */}
        <div
          style={{
            width: "100%",
            height: 3,
            backgroundColor: PALETTE.warmParchment,
            borderRadius: 99,
            overflow: "hidden",
          }}
        >
          <div
            style={{
              width: `${progressPct}%`,
              height: "100%",
              backgroundColor: PALETTE.inkBrown,
            }}
          />
        </div>

        {/* Persistent Watermark Bar: AI Career @aicareer | Waveform | Timer */}
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            paddingTop: 2,
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
            <div
              style={{
                width: isVertical ? 44 : 36,
                height: isVertical ? 44 : 36,
                borderRadius: 10,
                backgroundColor: PALETTE.inkBrown,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
              }}
            >
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none">
                <rect x="3" y="4" width="18" height="16" rx="3" stroke={PALETTE.ivoryPaper} strokeWidth="1.8" />
                <line x1="7" y1="9.5" x2="14" y2="9.5" stroke={PALETTE.ledgerTan} strokeWidth="2" strokeLinecap="round" />
                <line x1="7" y1="14.5" x2="17" y2="14.5" stroke={PALETTE.ivoryPaper} strokeWidth="2" strokeLinecap="round" />
              </svg>
            </div>
            <div>
              <div
                style={{
                  fontSize: isVertical ? 22 : 16,
                  fontWeight: 600,
                  color: PALETTE.deepInk,
                  lineHeight: 1.1,
                }}
              >
                {brandName}
              </div>
              <div
                style={{
                  fontFamily: FONTS.mono,
                  fontSize: isVertical ? 16 : 12,
                  color: PALETTE.mutedInk,
                }}
              >
                {brandHandle}
              </div>
            </div>
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: isVertical ? 4 : 3, height: 26 }}>
            {waveBars.map((bar, idx) => (
              <div
                key={idx}
                style={{
                  width: isVertical ? 5 : 4,
                  height: bar.h,
                  borderRadius: 3,
                  backgroundColor: bar.isActive ? PALETTE.inkBrown : PALETTE.ledgerTan,
                }}
              />
            ))}
          </div>

          <div
            style={{
              fontFamily: FONTS.mono,
              fontSize: isVertical ? 20 : 15,
              fontWeight: 500,
              color: PALETTE.secondaryInk,
              fontVariantNumeric: "tabular-nums",
            }}
          >
            {formatTime(curSec)} / {formatTime(totalSec)}
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};
