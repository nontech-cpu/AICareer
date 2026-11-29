import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { ComparisonSceneData, FONTS, PALETTE } from "../types";

export const ComparisonScene: React.FC<{ data: ComparisonSceneData }> = ({ data }) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const isVertical = height > width;

  const leftEnter = spring({ frame: Math.max(0, frame - 6), fps, config: { damping: 16 } });
  const rightEnter = spring({ frame: Math.max(0, frame - 20), fps, config: { damping: 16 } });
  const bottomEnter = spring({ frame: Math.max(0, frame - 36), fps, config: { damping: 16 } });

  return (
    <div
      style={{
        width: isVertical ? "100%" : 1140,
        display: "flex",
        flexDirection: "column",
        gap: isVertical ? 26 : 24,
      }}
    >
      <div
        style={{
          display: "grid",
          gridTemplateColumns: isVertical ? "1fr" : "1fr 1fr",
          gap: isVertical ? 22 : 28,
        }}
      >
        {/* Left Card: Naive / Slow */}
        <div
          style={{
            backgroundColor: PALETTE.crispPaper,
            border: `1.5px solid ${PALETTE.negative}44`,
            borderRadius: 20,
            padding: isVertical ? "32px 28px" : "34px 32px",
            transform: `translateY(${interpolate(leftEnter, [0, 1], [24, 0])}px)`,
            opacity: leftEnter,
            boxShadow: "0 8px 24px rgba(59, 49, 36, 0.05)",
            display: "flex",
            flexDirection: "column",
            gap: 14,
          }}
        >
          <span
            style={{
              alignSelf: "flex-start",
              fontFamily: FONTS.mono,
              fontSize: isVertical ? 18 : 14,
              fontWeight: 600,
              color: PALETTE.negative,
              backgroundColor: "#FEF2F2",
              border: `1px solid ${PALETTE.negative}40`,
              padding: "4px 12px",
              borderRadius: 8,
            }}
          >
            {data.left.label}
          </span>
          <div
            style={{
              fontFamily: FONTS.mono,
              fontSize: isVertical ? 54 : 52,
              fontWeight: 600,
              color: PALETTE.negative,
              lineHeight: 1.05,
            }}
          >
            {data.left.metric}
          </div>
          <p
            style={{
              margin: 0,
              fontSize: isVertical ? 25 : 19,
              color: PALETTE.secondaryInk,
              lineHeight: 1.4,
            }}
          >
            {data.left.detail}
          </p>
        </div>

        {/* Right Card: Optimal / Fast */}
        <div
          style={{
            backgroundColor: PALETTE.crispPaper,
            border: `2px solid ${PALETTE.positive}`,
            borderRadius: 20,
            padding: isVertical ? "32px 28px" : "34px 32px",
            transform: `translateY(${interpolate(rightEnter, [0, 1], [24, 0])}px)`,
            opacity: rightEnter,
            boxShadow: "0 10px 28px rgba(47, 94, 65, 0.10)",
            display: "flex",
            flexDirection: "column",
            gap: 14,
          }}
        >
          <span
            style={{
              alignSelf: "flex-start",
              fontFamily: FONTS.mono,
              fontSize: isVertical ? 18 : 14,
              fontWeight: 600,
              color: PALETTE.positive,
              backgroundColor: "#F3F6F1",
              border: `1px solid ${PALETTE.positive}45`,
              padding: "4px 12px",
              borderRadius: 8,
            }}
          >
            {data.right.label}
          </span>
          <div
            style={{
              fontFamily: FONTS.mono,
              fontSize: isVertical ? 54 : 52,
              fontWeight: 600,
              color: PALETTE.positive,
              lineHeight: 1.05,
            }}
          >
            {data.right.metric}
          </div>
          <p
            style={{
              margin: 0,
              fontSize: isVertical ? 25 : 19,
              color: PALETTE.deepInk,
              lineHeight: 1.4,
            }}
          >
            {data.right.detail}
          </p>
        </div>
      </div>

      {/* Bottom Formula Rule Callout */}
      <div
        style={{
          backgroundColor: PALETTE.warmParchment,
          border: `1.5px solid ${PALETTE.ledgerTan}`,
          borderRadius: 16,
          padding: isVertical ? "22px 26px" : "18px 28px",
          textAlign: "center",
          fontFamily: FONTS.mono,
          fontSize: isVertical ? 26 : 21,
          fontWeight: 600,
          color: PALETTE.inkBrown,
          opacity: bottomEnter,
          transform: `translateY(${interpolate(bottomEnter, [0, 1], [16, 0])}px)`,
        }}
      >
        {data.bottomFormula}
      </div>
    </div>
  );
};
