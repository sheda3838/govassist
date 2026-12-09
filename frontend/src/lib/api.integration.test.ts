/**
 * End-to-end check of api.ts against a running backend. Skipped unless RUN_API_TESTS=1.
 *
 *   (backend running on :8000)  RUN_API_TESTS=1 npx vitest run api.integration
 *
 * Add RUN_LIVE_GEMINI=1 to also stream one real answer from the assistant.
 */
import { beforeAll, describe, expect, it } from "vitest";

import * as api from "./api";

const run = process.env.RUN_API_TESTS === "1";

beforeAll(() => {
  // Node has no browser storage; the session token lives here during the test.
  const store = new Map<string, string>();
  globalThis.localStorage = {
    getItem: (k: string) => store.get(k) ?? null,
    setItem: (k: string, v: string) => void store.set(k, v),
    removeItem: (k: string) => void store.delete(k),
    clear: () => store.clear(),
    key: () => null,
    length: 0,
  } as Storage;
});

describe.skipIf(!run)("frontend ↔ backend", () => {
  it("browses services and categories in Sinhala", async () => {
    const categories = await api.getCategories("si");
    expect(categories.length).toBeGreaterThan(0);
    const list = await api.searchServices("si", "passport");
    expect(list.items.map((s) => s.slug)).toContain("passport");
  });

  it("builds a personalised checklist", async () => {
    const service = await api.getService("passport", "en");
    expect(service.questions.length).toBeGreaterThan(0);
    const checklist = await api.buildChecklist("passport", { is_renewal: true, age_group: "adult" }, "en");
    expect(checklist.documents.some((d) => d.id === "old-passport" && d.required)).toBe(true);
  });

  it("saves a journey, ticks items, adds and cancels a reminder, then removes it", async () => {
    const app = await api.createApplication("passport", { is_renewal: true });
    expect((await api.listApplications()).map((a) => a.id)).toContain(app.id);

    const ticked = await api.updateApplication(app.id, {
      completed_documents: ["old-passport"],
      status: "in_progress",
    });
    expect(ticked.completed_documents).toEqual(["old-passport"]);

    const due = new Date(Date.now() + 86_400_000).toISOString();
    const reminder = await api.addReminder(app.id, { kind: "custom", title: "Office visit", due_at: due });
    await api.cancelReminder(app.id, reminder.id);

    await api.deleteApplication(app.id);
    await expect(api.getApplication(app.id)).rejects.toMatchObject({ status: 404 });
  });

  it("turns a bad request into a readable ApiError", async () => {
    await expect(api.getService("not-a-service", "en")).rejects.toBeInstanceOf(api.ApiError);
  });

  it.skipIf(process.env.RUN_LIVE_GEMINI !== "1")(
    "streams a cited answer from the assistant",
    async () => {
      let streamed = "";
      const answer = await api.askAssistant(
        { question: "I'm an adult renewing my passport. What do I need?", lang: "en" },
        { onToken: (t) => (streamed += t), onCitations: () => {} },
      );
      console.log("\nLIVE ANSWER:\n" + answer.answer + "\nSOURCES: " + answer.citations.map((c) => c.url));
      expect(streamed.length).toBeGreaterThan(0);
      expect(answer.citations.length).toBeGreaterThan(0);
    },
    90_000,
  );
});
