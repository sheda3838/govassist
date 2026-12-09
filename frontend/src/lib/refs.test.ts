import { describe, expect, it } from "vitest";

import { hideRefs } from "./refs";

describe("hideRefs", () => {
  it("removes passage refs the model writes", () => {
    expect(hideRefs("File a police complaint first. [S1] Then apply [S2, S3].")).toBe(
      "File a police complaint first. Then apply.",
    );
  });

  it("hides a ref that is still arriving", () => {
    expect(hideRefs("File a police complaint [S")).toBe("File a police complaint");
    expect(hideRefs("File a police complaint [S1, S")).toBe("File a police complaint");
  });

  it("hides document and step ids the model copied from the tool data", () => {
    expect(hideRefs("Bring your NIC [nic] and birth certificate [birth-cert, studio-ack].")).toBe(
      "Bring your NIC and birth certificate.",
    );
  });

  it("leaves normal brackets alone", () => {
    expect(hideRefs("Form [K-35A] costs Rs 100.")).toBe("Form [K-35A] costs Rs 100.");
  });
});
