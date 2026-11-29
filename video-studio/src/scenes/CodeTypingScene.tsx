import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { CodeTypingSceneData, FONTS, PALETTE } from "../types";

export const CodeTypingScene: React.FC<{ data: CodeTypingSceneData }> = ({ data }) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const isVertical = height > width;

  const fullText = data.codeLines.join("\n");
  const totalFrames = Math.max(40, data.durationSec * fps);
  const typedChars = Math.floor(
    interpolate(frame, [10, totalFrames - 28], [0, fullText.length], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    })
  );

  const visibleLines = fullText.slice(0, typedChars).split("\n");
  const showCursor = Math.floor(frame / 12) % 2 === 0;
  const calloutSpring = spring({ frame: Math.max(0, frame - 32), fps, config: { damping: 18 } });

  return (
    <div
      style={{
        width: isVertical ? "100%" : 1120,
        display: "flex",
        flexDirection: "column",
        gap: isVertical ? 24 : 20,
      }}
    >
      {/* Crisp Recessed Deep Ink Code Card framed in Warm Parchment */}
      <div
        style={{
          backgroundColor: PALETTE.deepInk,
          border: `2px solid ${PALETTE.inkBrown}`,
          borderRadius: 20,
          overflow: "hidden",
          boxShadow: "0 14px 36px rgba(30, 31, 33, 0.16)",
        }}
      >
        <div
          style={{
            backgroundColor: PALETTE.warmParchment,
            borderBottom: `1px solid ${PALETTE.ledgerTan}`,
            padding: isVertical ? "14px 24px" : "12px 24px",
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <span style={{ width: 11, height: 11, borderRadius: 99, backgroundColor: PALETTE.negative, opacity: 0.7 }} />
            <span style={{ width: 11, height: 11, borderRadius: 99, backgroundColor: PALETTE.ochre, opacity: 0.7 }} />
            <span style={{ width: 11, height: 11, borderRadius: 99, backgroundColor: PALETTE.positive, opacity: 0.7 }} />
            <span
              style={{
                marginLeft: 10,
                fontFamily: FONTS.mono,
                fontSize: isVertical ? 20 : 15,
                fontWeight: 600,
                color: PALETTE.deepInk,
              }}
            >
              {data.filename}
            </span>
          </div>
          <span style={{ fontFamily: FONTS.mono, fontSize: isVertical ? 18 : 13, color: PALETTE.secondaryInk }}>
            O(n) Time • O(1) Space
          </span>
        </div>

        <div
          style={{
            padding: isVertical ? "28px 26px" : "26px 32px",
            fontFamily: FONTS.mono,
            fontSize: isVertical ? 23 : 21,
            lineHeight: 1.62,
            color: PALETTE.ivoryPaper,
            minHeight: isVertical ? 420 : 320,
            whiteSpace: "pre",
          }}
        >
          {data.codeLines.map((_, lineIdx) => {
            const lineText = visibleLines[lineIdx] ?? "";
            const isCurrentLine = lineIdx === visibleLines.length - 1;
            const isComment = lineText.trim().startsWith("#") || lineText.trim().startsWith("//");
            return (
              <div key={lineIdx} style={{ display: "flex", gap: 18 }}>
                <span style={{ color: PALETTE.mutedInk, userSelect: "none", width: 26, textAlign: "right" }}>
                  {lineIdx + 1}
                </span>
                <span style={{ color: isComment ? PALETTE.ledgerTan : PALETTE.ivoryPaper }}>
                  {lineText}
                  {isCurrentLine && showCursor && (
                    <span
                      style={{
                        display: "inline-block",
                        width: 10,
                        height: isVertical ? 24 : 21,
                        backgroundColor: PALETTE.warmParchment,
                        verticalAlign: "middle",
                        marginLeft: 2,
                      }}
                    />
                  )}
                </span>
              </div>
            );
          })}
        </div>
      </div>

      {/* Callout Card */}
      <div
        style={{
          backgroundColor: PALETTE.warmParchment,
          border: `1.5px solid ${PALETTE.ledgerTan}`,
          borderRadius: 14,
          padding: isVertical ? "18px 24px" : "14px 24px",
          fontFamily: FONTS.sans,
          fontSize: isVertical ? 24 : 18,
          fontWeight: 500,
          color: PALETTE.inkBrown,
          textAlign: "center",
          opacity: calloutSpring,
          transform: `translateY(${interpolate(calloutSpring, [0, 1], [12, 0])}px)`,
        }}
      >
        {data.callout}
      </div>
    </div>
  );
};
