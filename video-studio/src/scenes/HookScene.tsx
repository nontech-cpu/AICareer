import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { FONTS, HookSceneData, PALETTE } from "../types";

export const HookScene: React.FC<{ data: HookSceneData }> = ({ data }) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const isVertical = height > width;

  const cardSpring = spring({ frame: Math.max(0, frame - 6), fps, config: { damping: 16, stiffness: 120 } });
  const cardScale = interpolate(cardSpring, [0, 1], [0.94, 1]);
  const cardOpacity = interpolate(cardSpring, [0, 1], [0, 1]);

  // Smooth sliding highlight preview across the array
  const slideOffset = Math.min(
    data.previewArray.length - data.windowSize,
    Math.floor(interpolate(frame, [28, fps * data.durationSec - 15], [0, 2.2], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }))
  );
  const windowSum = data.previewArray
    .slice(slideOffset, slideOffset + data.windowSize)
    .reduce((acc, v) => acc + v, 0);

  const cellSize = isVertical ? 96 : 104;
  const cellGap = isVertical ? 14 : 18;

  return (
    <div
      style={{
        width: isVertical ? "100%" : 1120,
        backgroundColor: PALETTE.crispPaper,
        border: `1.5px solid ${PALETTE.ledgerTan}`,
        borderRadius: 22,
        padding: isVertical ? "44px 32px" : "40px 48px",
        boxShadow: "0 12px 32px rgba(59, 49, 36, 0.08)",
        transform: `scale(${cardScale})`,
        opacity: cardOpacity,
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        gap: isVertical ? 32 : 26,
      }}
    >
      {/* Window Chrome Strip */}
      <div
        style={{
          width: "100%",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          paddingBottom: 16,
          borderBottom: `1px solid ${PALETTE.warmParchment}`,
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
              color: PALETTE.secondaryInk,
            }}
          >
            {data.badgeText}
          </span>
        </div>
        <span
          style={{
            fontFamily: FONTS.mono,
            fontSize: isVertical ? 20 : 15,
            fontWeight: 500,
            color: PALETTE.inkBrown,
            backgroundColor: PALETTE.warmParchment,
            padding: "4px 14px",
            borderRadius: 8,
            border: `1px solid ${PALETTE.ledgerTan}`,
          }}
        >
          k = {data.windowSize}
        </span>
      </div>

      {/* Animated Array + Sliding Frame */}
      <div style={{ position: "relative", display: "flex", gap: cellGap, padding: "22px 12px" }}>
        {/* Moving Warm Ink Window Frame */}
        <div
          style={{
            position: "absolute",
            top: 8,
            left: 4 + slideOffset * (cellSize + cellGap),
            width: data.windowSize * cellSize + (data.windowSize - 1) * cellGap + 16,
            height: cellSize + 28,
            borderRadius: 18,
            border: `3px solid ${PALETTE.inkBrown}`,
            backgroundColor: "rgba(232, 219, 198, 0.35)",
            transition: "left 0.35s cubic-bezier(0.22, 1, 0.36, 1)",
          }}
        />
        {data.previewArray.map((num, idx) => {
          const inWindow = idx >= slideOffset && idx < slideOffset + data.windowSize;
          return (
            <div
              key={idx}
              style={{
                position: "relative",
                width: cellSize,
                height: cellSize,
                borderRadius: 14,
                backgroundColor: inWindow ? PALETTE.inkBrown : PALETTE.ivoryPaper,
                border: `1.5px solid ${inWindow ? PALETTE.inkBrown : PALETTE.ledgerTan}`,
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
                justifyContent: "center",
                color: inWindow ? PALETTE.ivoryPaper : PALETTE.deepInk,
              }}
            >
              <span style={{ fontFamily: FONTS.mono, fontSize: isVertical ? 36 : 34, fontWeight: 600 }}>
                {num}
              </span>
              <span
                style={{
                  fontFamily: FONTS.mono,
                  fontSize: 12,
                  color: inWindow ? PALETTE.warmParchment : PALETTE.mutedInk,
                  marginTop: 2,
                }}
              >
                i={idx}
              </span>
            </div>
          );
        })}
      </div>

      {/* Live Window Sum Readout */}
      <div
        style={{
          display: "flex",
          flexWrap: "wrap",
          alignItems: "center",
          justifyContent: "center",
          gap: 16,
        }}
      >
        <div
          style={{
            padding: "12px 24px",
            borderRadius: 12,
            backgroundColor: PALETTE.warmParchment,
            border: `1px solid ${PALETTE.ledgerTan}`,
            fontFamily: FONTS.mono,
            fontSize: isVertical ? 26 : 20,
            fontWeight: 600,
            color: PALETTE.deepInk,
          }}
        >
          Window Sum = {windowSum}
        </div>
        <div
          style={{
            padding: "12px 22px",
            borderRadius: 12,
            backgroundColor: PALETTE.ivoryPaper,
            border: `1px solid ${PALETTE.ledgerTan}`,
            fontSize: isVertical ? 22 : 17,
            color: PALETTE.secondaryInk,
            fontWeight: 500,
          }}
        >
          {data.targetNote}
        </div>
      </div>
    </div>
  );
};
