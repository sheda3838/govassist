import { describe, expect, it } from "vitest";

import { groupJourneys, orderSteps } from "./journeys";
import type { Application } from "./types";

function app(id: string, extra: Partial<Application> = {}): Application {
  return {
    id,
    service_slug: id,
    answers: {},
    completed_documents: [],
    completed_steps: [],
    status: "not_started",
    reminders: [],
    created_at: "2026-12-03T10:00:00Z",
    updated_at: "2026-12-03T10:00:00Z",
    ...extra,
  };
}

describe("journeys", () => {
  it("orders steps after the steps they depend on", () => {
    const birth = app("birth", { journey_id: "j" });
    const nic = app("nic", { journey_id: "j", depends_on: ["birth"] });
    const passport = app("passport", { journey_id: "j", depends_on: ["nic", "birth"] });
    // The list endpoint sorts by last update, so a later step can come first.
    expect(orderSteps([passport, birth, nic]).map((a) => a.id)).toEqual([
      "birth",
      "nic",
      "passport",
    ]);
  });

  it("ignores a dependency that was deleted", () => {
    const passport = app("passport", { journey_id: "j", depends_on: ["gone"] });
    expect(orderSteps([passport]).map((a) => a.id)).toEqual(["passport"]);
  });

  it("groups journeys and keeps single services apart", () => {
    const { journeys, single } = groupJourneys([
      app("passport", { journey_id: "j1", depends_on: ["nic"] }),
      app("licence"),
      app("nic", { journey_id: "j1" }),
      app("police", { journey_id: "j2" }),
    ]);
    expect(journeys.map((j) => [j.id, j.steps.map((s) => s.id)])).toEqual([
      ["j1", ["nic", "passport"]],
      ["j2", ["police"]],
    ]);
    expect(single.map((a) => a.id)).toEqual(["licence"]);
  });
});
