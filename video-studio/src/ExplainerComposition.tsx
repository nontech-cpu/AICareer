import React from "react";
import { AbsoluteFill, Sequence, useCurrentFrame } from "remotion";
import { StudioShell } from "./components/StudioShell";
import { ChecklistScene } from "./scenes/ChecklistScene";
import { CodeTypingScene } from "./scenes/CodeTypingScene";
import { ComparisonScene } from "./scenes/ComparisonScene";
import { FlowScene } from "./scenes/FlowScene";
import { HookScene } from "./scenes/HookScene";
import { SlidingArrayScene } from "./scenes/SlidingArrayScene";
import { PALETTE, StoryboardScene, VideoStoryboard } from "./types";

function renderSceneBody(scene: StoryboardScene) {
  switch (scene.kind) {
    case "hook":
      return <HookScene data={scene} />;
    case "comparison":
      return <ComparisonScene data={scene} />;
    case "sliding_window":
      return <SlidingArrayScene data={scene} />;
    case "flow":
      return <FlowScene data={scene} />;
    case "code_typing":
      return <CodeTypingScene data={scene} />;
    case "checklist":
      return <ChecklistScene data={scene} />;
  }
}

export function getStoryboardTotalFrames(storyboard: VideoStoryboard): number {
  return storyboard.scenes.reduce(
    (sum, s) => sum + Math.round(s.durationSec * storyboard.fps),
    0
  );
}

export const ExplainerComposition: React.FC<{ storyboard: VideoStoryboard }> = ({
  storyboard,
}) => {
  const globalFrame = useCurrentFrame();
  const totalFrames = getStoryboardTotalFrames(storyboard);

  let cursor = 0;
  return (
    <AbsoluteFill style={{ backgroundColor: PALETTE.ivoryPaper }}>
      <style>
        {`@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap'); * { box-sizing: border-box; }`}
      </style>
      {storyboard.scenes.map((scene) => {
        const durationInFrames = Math.round(scene.durationSec * storyboard.fps);
        const from = cursor;
        cursor += durationInFrames;

        return (
          <Sequence key={scene.id} from={from} durationInFrames={durationInFrames}>
            <StudioShell
              category={storyboard.category}
              brandName={storyboard.brandName}
              brandHandle={storyboard.brandHandle}
              stepTag={scene.stepTag}
              title={scene.title}
              accentWord={scene.accentWord}
              subtitle={scene.subtitle}
              caption={scene.caption}
              globalFrame={globalFrame}
              totalFrames={totalFrames}
            >
              {renderSceneBody(scene)}
            </StudioShell>
          </Sequence>
        );
      })}
    </AbsoluteFill>
  );
};
