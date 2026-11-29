import { render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { StudyVideoPlayer } from "../components/StudyVideoPlayer";

describe("StudyVideoPlayer ToS-Safe Audit UI", () => {
  it("renders creator attribution, completeness score, checkpoints, and segment watch progress", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes("/resources/for-task/task-1")) {
        return new Response(
          JSON.stringify({
            task_id: "task-1",
            task_title: "NLP Tokenization & Attention",
            skill_name: "Natural Language Processing",
            assessment_mode: "CASE_RUBRIC",
            required_subtopics: [
              "Subword tokenization mechanics",
              "Scaled dot-product self-attention",
            ],
            search_queries: ["NLP attention complete lecture"],
            youtube_api_configured: true,
            min_watch_ratio: 0.85,
            any_watch_completed: false,
            tos_notice: "Videos play via the official YouTube Embed Player.",
            resources: [
              {
                id: "res-1",
                title: "Transformers & Attention Complete Mathematical Lecture",
                channel_name: "Stanford CS224N",
                youtube_video_id: "fullLect123",
                external_url: "https://www.youtube.com/watch?v=fullLect123",
                provider_type: "YOUTUBE_EMBED",
                duration_seconds: 2400,
                completeness_score: 94,
                covered_subtopics: ["Subword tokenization mechanics", "Scaled dot-product self-attention"],
                missing_subtopics: [],
                ai_selection_reason: "Covers full derivation and worked code walkthrough.",
                language_code: "en",
                watch_progress: {
                  unique_watched_seconds: 1200,
                  duration_seconds: 2400,
                  watched_buckets: [0, 1, 2],
                  watch_percent: 50,
                  is_completed: false,
                  required_percent: 85,
                },
              },
            ],
          }),
          { status: 200 }
        );
      }
      return new Response("{}", { status: 404 });
    });

    render(
      <StudyVideoPlayer
        taskId="task-1"
        taskTitle="NLP Tokenization & Attention"
        skillId="skill-nlp"
        onClose={() => {}}
        onLaunchVerify={() => {}}
      />
    );

    await waitFor(() => {
      expect(screen.getAllByText("Stanford CS224N").length).toBeGreaterThanOrEqual(1);
    });
    expect(screen.getByText("94% Match")).toBeInTheDocument();
    expect(screen.getByText("Subword tokenization mechanics")).toBeInTheDocument();
    expect(screen.getByText("50%")).toBeInTheDocument();
    expect(screen.getByText("Watch on YouTube")).toBeInTheDocument();

    fetchSpy.mockRestore();
  });
});
