import { describe, expect, it } from "vitest";

import { scriptLang } from "./lang";

describe("scriptLang", () => {
  it("finds Sinhala and Tamil by their script", () => {
    expect(scriptLang("මගේ ජාතික හැඳුනුම්පත නැති වුණා")).toBe("si");
    expect(scriptLang("எனது கடவுச்சீட்டை புதுப்பிக்க வேண்டும்")).toBe("ta");
  });

  it("uses the main script when a question mixes in English words", () => {
    expect(scriptLang("මගේ NIC එක නැති වුණා")).toBe("si");
  });

  it("keeps the site language for Latin letters", () => {
    expect(scriptLang("How do I renew my passport?")).toBeNull();
    expect(scriptLang("mage NIC eka nathi una")).toBeNull();
  });
});
