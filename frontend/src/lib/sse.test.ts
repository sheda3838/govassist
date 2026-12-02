import { describe, expect, it } from "vitest";

import { parseSseBlock, readSse } from "./sse";

/** Builds a stream that delivers `chunks` one by one, like a slow network. */
function streamOf(chunks: string[]) {
  const encoder = new TextEncoder();
  return new ReadableStream<Uint8Array>({
    start(controller) {
      chunks.forEach((c) => controller.enqueue(encoder.encode(c)));
      controller.close();
    },
  });
}

async function collect(chunks: string[]) {
  const events = [];
  for await (const e of readSse(streamOf(chunks))) events.push(e);
  return events;
}

describe("readSse", () => {
  it("reads the assistant's events in order", async () => {
    const events = await collect([
      'event: token\ndata: {"text": "Bring "}\n\n',
      'event: token\ndata: {"text": "your NIC."}\n\n',
      'event: citations\ndata: {"citations": []}\n\nevent: done\ndata: {"answer": "Bring your NIC."}\n\n',
    ]);
    expect(events.map((e) => e.event)).toEqual(["token", "token", "citations", "done"]);
    expect(events[1].data).toEqual({ text: "your NIC." });
  });

  it("joins an event split across network chunks", async () => {
    const events = await collect(['event: tok', 'en\ndata: {"te', 'xt": "ශ්‍රී"}\n', "\n"]);
    expect(events).toEqual([{ event: "token", data: { text: "ශ්‍රී" } }]);
  });

  it("handles Windows line endings and a final event without a blank line", async () => {
    const events = await collect(['event: error\r\ndata: {"error": {"code": "x"}}']);
    expect(events[0].event).toBe("error");
  });
});

describe("parseSseBlock", () => {
  it("ignores blocks without data (e.g. comments)", () => {
    expect(parseSseBlock(": keep-alive")).toBeNull();
  });
});
