import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { FlowSceneData, FONTS, PALETTE } from "../types";

export const FlowScene: React.FC<{ data: FlowSceneData }> = ({ data }) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const isVertical = height > width;

  const badgeEnter = spring({ frame: Math.max(0, frame - 4), fps, config: { damping: 16 } });
  const resultEnter = spring({ frame: Math.max(0, frame - 42), fps, config: { damping: 16 } });

  return (
    <div
      style={{
        width: isVertical ? "100%" : 1140,
        backgroundColor: PALETTE.crispPaper,
        border: `1.5px solid ${PALETTE.ledgerTan}`,
        borderRadius: 22,
        padding: isVertical ? "40px 28px" : "44px 48px",
        boxShadow: "0 12px 32px rgba(59, 49, 36, 0.08)",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        gap: isVertical ? 28 : 30,
      }}
    >
      <div
        style={{
          fontFamily: FONTS.mono,
          fontSize: isVertical ? 22 : 16,
          fontWeight: 600,
          color: PALETTE.inkBrown,
          backgroundColor: PALETTE.warmParchment,
          border: `1px solid ${PALETTE.ledgerTan}`,
          padding: "8px 18px",
          borderRadius: 999,
          opacity: badgeEnter,
          transform: `scale(${interpolate(badgeEnter, [0, 1], [0.92, 1])})`,
        }}
      >
        {data.operationTag}
      </div>

      {/* Animated Connected Nodes */}
      <div
        style={{
          width: "100%",
          display: "flex",
          flexDirection: isVertical ? "column" : "row",
          alignItems: "center",
          justifyContent: "center",
          gap: isVertical ? 14 : 16,
        }}
      >
        {data.nodes.map((node, idx) => {
          const nodeSpring = spring({
            frame: Math.max(0, frame - (10 + idx * 10)),
            fps,
            config: { damping: 16, stiffness: 130 },
          });
          const pulseDot = ((frame + idx * 12) % 36) / 36;

          return (
            <React.Fragment key={idx}>
              <div
                style={{
                  flex: isVertical ? "unset" : 1,
                  width: isVertical ? "100%" : "auto",
                  backgroundColor: node.highlight ? PALETTE.inkBrown : PALETTE.ivoryPaper,
                  border: `1.5px solid ${node.highlight ? PALETTE.inkBrown : PALETTE.ledgerTan}`,
                  borderRadius: 16,
                  padding: isVertical ? "22px 24px" : "24px 20px",
                  textAlign: "center",
                  opacity: nodeSpring,
                  transform: `translateY(${interpolate(nodeSpring, [0, 1], [18, 0])}px)`,
                }}
              >
                <div
                  style={{
                    fontFamily: FONTS.sans,
                    fontSize: isVertical ? 28 : 22,
                    fontWeight: 600,
                    color: node.highlight ? PALETTE.ivoryPaper : PALETTE.deepInk,
                  }}
                >
                  {node.label}
                </div>
                <div
                  style={{
                    fontFamily: FONTS.mono,
                    fontSize: isVertical ? 20 : 15,
                    color: node.highlight ? PALETTE.warmParchment : PALETTE.secondaryInk,
                    marginTop: 6,
                  }}
                >
                  {node.sub}
                </div>
              </div>

              {idx < data.nodes.length - 1 && (
                <div
                  style={{
                    position: "relative",
                    width: isVertical ? 4 : 52,
                    height: isVertical ? 36 : 4,
                    backgroundColor: PALETTE.ledgerTan,
                    borderRadius: 99,
                    flexShrink: 0,
                  }}
                >
                  <div
                    style={{
                      position: "absolute",
                      width: 11,
                      height: 11,
                      borderRadius: 99,
                      backgroundColor: PALETTE.inkBrown,
                      left: isVertical ? -3.5 : `${pulseDot * 80}%`,
                      top: isVertical ? `${pulseDot * 72}%` : -3.5,
                    }}
                  />
                </div>
              )}
            </React.Fragment>
          );
        })}
      </div>

      {/* Bottom Result Callout */}
      <div
        style={{
          padding: isVertical ? "16px 26px" : "14px 26px",
          borderRadius: 12,
          backgroundColor: "#F3F6F1",
          border: `1.5px solid ${PALETTE.positive}45`,
          fontFamily: FONTS.mono,
          fontSize: isVertical ? 24 : 19,
          fontWeight: 600,
          color: PALETTE.positive,
          opacity: resultEnter,
          transform: `translateY(${interpolate(resultEnter, [0, 1], [12, 0])}px)`,
        }}
      >
        {data.resultPill}
      </div>
    </div>
  );
};
