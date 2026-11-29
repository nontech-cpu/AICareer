import React from "react";
import { Composition } from "remotion";
import { ExplainerComposition, getStoryboardTotalFrames } from "./ExplainerComposition";
import { slidingWindowStoryboard } from "./storyboards/slidingWindow";

export const RemotionRoot: React.FC = () => {
  const durationInFrames = getStoryboardTotalFrames(slidingWindowStoryboard);

  return (
    <>
      {/* 16:9 Widescreen YouTube / Study Player Format */}
      <Composition
        id="SlidingWindow16x9"
        component={ExplainerComposition}
        durationInFrames={durationInFrames}
        fps={slidingWindowStoryboard.fps}
        width={1920}
        height={1080}
        defaultProps={{ storyboard: slidingWindowStoryboard }}
      />

      {/* 9:16 Vertical Reels / YouTube Shorts Format */}
      <Composition
        id="SlidingWindow9x16"
        component={ExplainerComposition}
        durationInFrames={durationInFrames}
        fps={slidingWindowStoryboard.fps}
        width={1080}
        height={1920}
        defaultProps={{ storyboard: slidingWindowStoryboard }}
      />
    </>
  );
};
