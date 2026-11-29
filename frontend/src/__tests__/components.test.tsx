import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { AntiCheatCodeEditor } from "../components/AntiCheatCodeEditor";
import { Layout } from "../components/Layout";
import { LogicExplanationBox } from "../components/LogicExplanationBox";
import { StarRatingMenu } from "../components/StarRatingMenu";
import { Timeline3D } from "../components/Timeline3D";
import { ChatDiscoveryPage } from "../pages/ChatDiscoveryPage";

describe("AI Career Interactive Components", () => {
  it("renders 1-5 star concept refinement menu and updates ratings", () => {
    const onChange = vi.fn();
    render(
      <StarRatingMenu
        skills={[
          {
            skill_id: "s1",
            skill_slug: "dsa",
            skill_name: "DSA",
            assessment_mode: "CODING_CLI",
            concepts: [
              { concept_name: "Arrays & Sliding Window", star_rating: 0 },
              { concept_name: "Graphs & Traversal", star_rating: 1 },
            ],
          },
        ]}
        calibrationPolicy={{
          easy_max_stars: 2,
          medium_min_stars: 4,
          default_easy_level: "EASY",
          default_medium_level: "MEDIUM",
          default_bridge_level: "EASY_MEDIUM",
        }}
        ratings={{}}
        onChange={onChange}
      />
    );

    fireEvent.click(screen.getByLabelText("Arrays & Sliding Window 5 star"));
    expect(onChange).toHaveBeenCalledWith("s1", "Arrays & Sliding Window", 5);
  });

  it("blocks paste in AntiCheatCodeEditor and increments paste telemetry", () => {
    const onTelemetry = vi.fn();
    render(
      <AntiCheatCodeEditor
        value="print(1)"
        onChange={() => {}}
        languageSlug="python"
        pasteBlockedMessage="Paste is disabled!"
        onTelemetryChange={onTelemetry}
      />
    );

    const editor = screen.getByLabelText("Coding CLI Editor");
    fireEvent.paste(editor);
    expect(screen.getByText("Paste is disabled!")).toBeInTheDocument();
    expect(onTelemetry).toHaveBeenLastCalledWith(expect.objectContaining({ paste_attempts: 1 }));
  });

  it("renders LogicExplanationBox in user's preferred language", () => {
    const onChange = vi.fn();
    render(
      <LogicExplanationBox
        title="Apna Logic Samjhayein"
        placeholder="Hinglish mein likhein"
        preferredLanguage="hinglish"
        value=""
        onChange={onChange}
      />
    );

    expect(screen.getByText("Language: HINGLISH")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Explain Your Logic"), { target: { value: "Sliding window lagaya" } });
    expect(onChange).toHaveBeenCalledWith("Sliding window lagaya");
  });

  it("allows multi-selecting multiple option chips before submitting in ChatDiscoveryPage", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/onboarding/state")) {
        return new Response(
          JSON.stringify({
            session: { status: "IN_PROGRESS", collected_state: {} },
            turns: [
              {
                id: "t1",
                speaker: "AI",
                message_text: "Which skills do you know?",
                quick_options: ["Python Programming", "Machine Learning Fundamentals", "SQL"],
                allow_multiple: true,
                needs_confirmation: false,
              },
            ],
          }),
          { status: 200 }
        );
      }
      return new Response(
        JSON.stringify({
          session_status: "IN_PROGRESS",
          collected_state: { interests: "Python Programming, Machine Learning Fundamentals" },
        }),
        { status: 200 }
      );
    });

    render(
      <MemoryRouter>
        <ChatDiscoveryPage />
      </MemoryRouter>
    );

    await screen.findByText("Python Programming");
    fireEvent.click(screen.getByText("Python Programming"));
    fireEvent.click(screen.getByText("Machine Learning Fundamentals"));

    expect(screen.getByText("2 selected")).toBeInTheDocument();
    fireEvent.click(screen.getByText("Send (2)"));

    await waitFor(() => {
      const postCall = fetchSpy.mock.calls.find(([u]) => String(u).includes("/onboarding/discovery/turn"));
      expect(postCall).toBeTruthy();
      const body = JSON.parse(String(postCall?.[1]?.body));
      expect(body.selected_options).toEqual(["Python Programming", "Machine Learning Fundamentals"]);
    });

    fetchSpy.mockRestore();
  });

  it("hides Onboarding tab in Layout when user is not logged in or already onboarded", () => {
    render(
      <MemoryRouter>
        <Layout>
          <div>Content</div>
        </Layout>
      </MemoryRouter>
    );
    expect(screen.queryByText("Onboarding")).not.toBeInTheDocument();
  });

  it("renders Timeline3D phases and triggers daily session check-in", () => {
    const onCheckin = vi.fn();
    render(
      <Timeline3D
        durationDays={90}
        currentDay={1}
        streakDays={0}
        todayCheckedIn={false}
        phases={[
          {
            id: "p1",
            skill_id: "s1",
            title: "Phase 1: Python",
            day_start: 1,
            day_end: 30,
            daily_session_goal: "2h/day drills",
            status: "PENDING",
            priority_rank: 1,
          },
        ]}
        onCheckin={onCheckin}
        checkinBusy={false}
        onLaunchVerify={() => {}}
        checkinLabel="Log Today's Session & Advance 3D Timeline"
      />
    );
    expect(screen.getByText("LVL 0 • 0 XP")).toBeInTheDocument();
    expect(screen.getByText("Start Learning")).toBeInTheDocument();
    fireEvent.click(screen.getByText("Log Today's Session & Advance 3D Timeline"));
    expect(onCheckin).toHaveBeenCalledTimes(1);
  });

  it("allows editing a previous student chat response and branches via PATCH", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.endsWith("/onboarding/state")) {
        return new Response(
          JSON.stringify({
            session: { status: "IN_PROGRESS", collected_state: { education_or_class: "12th" } },
            turns: [
              { id: "a1", speaker: "AI", message_text: "What is your class?", quick_options: [], needs_confirmation: false },
              { id: "s1", speaker: "STUDENT", message_text: "12th Commerce", quick_options: [], needs_confirmation: false },
            ],
          }),
          { status: 200 }
        );
      }
      if (url.includes("/onboarding/discovery/turn/s1") && init?.method === "PATCH") {
        return new Response(
          JSON.stringify({
            session_status: "IN_PROGRESS",
            collected_state: { education_or_class: "12th PCM" },
          }),
          { status: 200 }
        );
      }
      return new Response("{}", { status: 200 });
    });

    render(
      <MemoryRouter>
        <ChatDiscoveryPage />
      </MemoryRouter>
    );

    const editBtn = await screen.findByLabelText("Edit message: 12th Commerce");
    fireEvent.click(editBtn);

    const textarea = screen.getByLabelText("Edit your answer");
    fireEvent.change(textarea, { target: { value: "12th PCM" } });
    fireEvent.click(screen.getByText("Save & Update AI"));

    await waitFor(() => {
      const patchCall = fetchSpy.mock.calls.find(
        ([u, i]) => String(u).includes("/onboarding/discovery/turn/s1") && i?.method === "PATCH"
      );
      expect(patchCall).toBeTruthy();
      const body = JSON.parse(String(patchCall?.[1]?.body));
      expect(body.answer).toBe("12th PCM");
    });

    fetchSpy.mockRestore();
  });
});
