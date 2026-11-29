import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { ChecklistSceneData, FONTS, PALETTE } from "../types";

export const ChecklistScene: React.FC<{ data: ChecklistSceneData }> = ({ data }) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const isVertical = height > width;

  const bannerSpring = spring({ frame: Math.max(0, frame - 42), fps, config: { damping: 16 } });

  return (
    <div
      style={{
        width: isVertical ? "100%" : 1080,
        display: "flex",
        flexDirection: "column",
        gap: isVertical ? 20 : 16,
      }}
    >
      <div
        style={{
          display: "grid",
          gridTemplateColumns: isVertical ? "1fr" : "1fr 1fr",
          gap: isVertical ? 16 : 18,
        }}
      >
        {data.items.map((item, idx) => {
          const itemSpring = spring({
            frame: Math.max(0, frame - (8 + idx * 8)),
            fps,
            config: { damping: 16, stiffness: 130 },
          });
          return (
            <div
              key={idx}
              style={{
                backgroundColor: PALETTE.crispPaper,
                border: `1.5px solid ${PALETTE.ledgerTan}`,
                borderRadius: 16,
                padding: isVertical ? "22px 24px" : "22px 24px",
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                gap: 16,
                opacity: itemSpring,
                transform: `translateY(${interpolate(itemSpring, [0, 1], [18, 0])}px)`,
                boxShadow: "0 6px 18px rgba(59, 49, 36, 0.05)",
              }}
            >
              <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
                <div
                  style={{
                    width: 28,
                    height: 28,
                    borderRadius: 8,
                    backgroundColor: PALETTE.inkBrown,
                    color: PALETTE.ivoryPaper,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    fontSize: 16,
                    fontWeight: 600,
                    flexShrink: 0,
                  }}
                >
                  ✓
                </div>
                <span
                  style={{
                    fontSize: isVertical ? 25 : 19,
                    fontWeight: 600,
                    color: PALETTE.deepInk,
                  }}
                >
                  {item.label}
                </span>
              </div>
              <span
                style={{
                  fontFamily: FONTS.mono,
                  fontSize: isVertical ? 18 : 13,
                  fontWeight: 500,
                  color: PALETTE.inkBrown,
                  backgroundColor: PALETTE.warmParchment,
                  border: `1px solid ${PALETTE.ledgerTan}`,
                  padding: "4px 10px",
                  borderRadius: 8,
                  whiteSpace: "nowrap",
                }}
              >
                {item.badge}
              </span>
            </div>
          );
        })}
      </div>

      <div
        style={{
          backgroundColor: PALETTE.inkBrown,
          color: PALETTE.ivoryPaper,
          borderRadius: 16,
          padding: isVertical ? "22px 26px" : "18px 28px",
          textAlign: "center",
          fontSize: isVertical ? 26 : 21,
          fontWeight: 600,
          opacity: bannerSpring,
          transform: `translateY(${interpolate(bannerSpring, [0, 1], [14, 0])}px)`,
        }}
      >
        {data.closingBanner}
      </div>
    </div>
  );
};
