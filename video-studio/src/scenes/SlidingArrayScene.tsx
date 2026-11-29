import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { FONTS, PALETTE, SlidingWindowSceneData } from "../types";

export const SlidingArrayScene: React.FC<{ data: SlidingWindowSceneData }> = ({ data }) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const isVertical = height > width;

  const totalSteps = Math.max(1, data.array.length - data.windowSize + 1);
  const totalFrames = Math.max(30, data.durationSec * fps);
  const stepIndex = Math.min(
    totalSteps - 1,
    Math.floor(interpolate(frame, [16, totalFrames - 20], [0, totalSteps - 0.01], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }))
  );

  const curWindow = data.array.slice(stepIndex, stepIndex + data.windowSize);
  const curSum = curWindow.reduce((a, b) => a + b, 0);

  // Best sum up to current step
  let bestSum = -Infinity;
  for (let s = 0; s <= stepIndex; s++) {
    const sum = data.array.slice(s, s + data.windowSize).reduce((a, b) => a + b, 0);
    if (sum > bestSum) bestSum = sum;
  }

  const droppedVal = stepIndex > 0 ? data.array[stepIndex - 1] : null;
  const addedVal = stepIndex > 0 ? data.array[stepIndex + data.windowSize - 1] : null;
  const prevSum = stepIndex > 0
    ? data.array.slice(stepIndex - 1, stepIndex - 1 + data.windowSize).reduce((a, b) => a + b, 0)
    : curSum;

  // Operation count comparison
  const opsCount = data.mode === "brute_force" ? (stepIndex + 1) * data.windowSize : data.windowSize + stepIndex;

  const cellW = isVertical ? 96 : 112;
  const gap = isVertical ? 12 : 16;

  const cardPop = spring({ frame: Math.max(0, frame - 4), fps, config: { damping: 18 } });

  return (
    <div
      style={{
        width: isVertical ? "100%" : 1160,
        backgroundColor: PALETTE.crispPaper,
        border: `1.5px solid ${PALETTE.ledgerTan}`,
        borderRadius: 22,
        padding: isVertical ? "36px 28px" : "36px 46px",
        boxShadow: "0 12px 32px rgba(59, 49, 36, 0.08)",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        gap: isVertical ? 28 : 24,
        opacity: cardPop,
      }}
    >
      {/* Top Status Strip */}
      <div
        style={{
          width: "100%",
          display: "flex",
          flexWrap: "wrap",
          alignItems: "center",
          justifyContent: "space-between",
          gap: 12,
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          <span
            style={{
              fontFamily: FONTS.mono,
              fontSize: isVertical ? 20 : 15,
              fontWeight: 600,
              color: PALETTE.inkBrown,
              backgroundColor: PALETTE.warmParchment,
              padding: "6px 14px",
              borderRadius: 8,
              border: `1px solid ${PALETTE.ledgerTan}`,
            }}
          >
            {data.goalLabel}
          </span>
          <span
            style={{
              fontFamily: FONTS.mono,
              fontSize: isVertical ? 20 : 15,
              color: PALETTE.mutedInk,
            }}
          >
            Step {stepIndex + 1} / {totalSteps}
          </span>
        </div>

        <span
          style={{
            fontFamily: FONTS.mono,
            fontSize: isVertical ? 20 : 15,
            fontWeight: 600,
            color: data.mode === "sliding" ? PALETTE.positive : PALETTE.negative,
            backgroundColor: data.mode === "sliding" ? "#F3F6F1" : "#FEF2F2",
            border: `1px solid ${data.mode === "sliding" ? PALETTE.positive : PALETTE.negative}45`,
            padding: "6px 14px",
            borderRadius: 8,
          }}
        >
          Operations so far: {opsCount}
        </span>
      </div>

      {/* Animated Array + Sliding Frame */}
      <div style={{ position: "relative", display: "flex", gap, padding: "26px 12px" }}>
        {/* Moving Border Highlight */}
        <div
          style={{
            position: "absolute",
            top: 10,
            left: 2 + stepIndex * (cellW + gap),
            width: data.windowSize * cellW + (data.windowSize - 1) * gap + 20,
            height: cellW + 32,
            borderRadius: 18,
            border: `3px solid ${data.mode === "sliding" ? PALETTE.inkBrown : PALETTE.negative}`,
            backgroundColor: data.mode === "sliding" ? "rgba(232, 219, 198, 0.42)" : "rgba(153, 27, 27, 0.06)",
            transition: "left 0.35s cubic-bezier(0.22, 1, 0.36, 1)",
          }}
        />

        {data.array.map((val, idx) => {
          const inWin = idx >= stepIndex && idx < stepIndex + data.windowSize;
          const justDropped = data.mode === "sliding" && stepIndex > 0 && idx === stepIndex - 1;
          const justAdded = data.mode === "sliding" && stepIndex > 0 && idx === stepIndex + data.windowSize - 1;

          return (
            <div
              key={idx}
              style={{
                position: "relative",
                width: cellW,
                height: cellW,
                borderRadius: 14,
                backgroundColor: inWin
                  ? data.mode === "sliding"
                    ? PALETTE.inkBrown
                    : PALETTE.negative
                  : justDropped
                    ? "#FEF2F2"
                    : PALETTE.ivoryPaper,
                border: `1.5px solid ${
                  inWin
                    ? data.mode === "sliding"
                      ? PALETTE.inkBrown
                      : PALETTE.negative
                    : justDropped
                      ? `${PALETTE.negative}66`
                      : PALETTE.ledgerTan
                }`,
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
                justifyContent: "center",
                color: inWin ? PALETTE.ivoryPaper : justDropped ? PALETTE.negative : PALETTE.deepInk,
              }}
            >
              {justDropped && (
                <span
                  style={{
                    position: "absolute",
                    top: -28,
                    fontFamily: FONTS.mono,
                    fontSize: isVertical ? 18 : 14,
                    fontWeight: 600,
                    color: PALETTE.negative,
                  }}
                >
                  -{val} out
                </span>
              )}
              {justAdded && (
                <span
                  style={{
                    position: "absolute",
                    top: -28,
                    fontFamily: FONTS.mono,
                    fontSize: isVertical ? 18 : 14,
                    fontWeight: 600,
                    color: PALETTE.positive,
                  }}
                >
                  +{val} in
                </span>
              )}
              <span style={{ fontFamily: FONTS.mono, fontSize: isVertical ? 36 : 36, fontWeight: 600 }}>
                {val}
              </span>
              <span
                style={{
                  fontFamily: FONTS.mono,
                  fontSize: 12,
                  color: inWin ? PALETTE.warmParchment : PALETTE.mutedInk,
                }}
              >
                [{idx}]
              </span>
            </div>
          );
        })}
      </div>

      {/* Equation / Live Metrics Row */}
      <div
        style={{
          width: "100%",
          display: "grid",
          gridTemplateColumns: isVertical ? "1fr" : "1.5fr 1fr 1fr",
          gap: 14,
        }}
      >
        <div
          style={{
            padding: "14px 20px",
            borderRadius: 12,
            backgroundColor: PALETTE.warmParchment,
            border: `1px solid ${PALETTE.ledgerTan}`,
            fontFamily: FONTS.mono,
            fontSize: isVertical ? 23 : 18,
            fontWeight: 600,
            color: PALETTE.deepInk,
            textAlign: "center",
          }}
        >
          {data.mode === "sliding" && stepIndex > 0 && droppedVal !== null && addedVal !== null
            ? `sum = ${prevSum} - ${droppedVal} + ${addedVal} = ${curSum}`
            : `sum([${curWindow.join(" + ")}]) = ${curSum}`}
        </div>
        <div
          style={{
            padding: "14px 20px",
            borderRadius: 12,
            backgroundColor: PALETTE.ivoryPaper,
            border: `1px solid ${PALETTE.ledgerTan}`,
            fontFamily: FONTS.mono,
            fontSize: isVertical ? 23 : 18,
            fontWeight: 500,
            color: PALETTE.secondaryInk,
            textAlign: "center",
          }}
        >
          Current: {curSum}
        </div>
        <div
          style={{
            padding: "14px 20px",
            borderRadius: 12,
            backgroundColor: "#F3F6F1",
            border: `1px solid ${PALETTE.positive}45`,
            fontFamily: FONTS.mono,
            fontSize: isVertical ? 23 : 18,
            fontWeight: 600,
            color: PALETTE.positive,
            textAlign: "center",
          }}
        >
          Best Max: {bestSum}
        </div>
      </div>
    </div>
  );
};
