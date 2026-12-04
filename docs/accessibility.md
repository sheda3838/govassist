# Accessibility review (GA-031)

**Target:** WCAG 2.2 AA on the core screens. **Goal (from the board):** no critical
accessibility issues left on the core screens.

**Result (5 Dec 2026):** 9 issues found and fixed. The automatic check now reports **0
problems** on every core screen, in English, Sinhala and Tamil, on desktop (1280 px) and mobile
(375 px).

## How it was checked

- **Automatic:** [axe-core](https://github.com/dequelabs/axe-core) with the WCAG 2.0, 2.1 and
  2.2 A and AA rules plus best practices, run in a real browser (Edge, via Playwright) on:
  - Ask, the chat: empty, after an answer, and after an error;
  - Services;
  - one service page;
  - My journeys;
  - an open journey step;
  - a locked journey step.
- **Reflow:** every screen at 320 px wide (the same as 400% zoom), in Tamil, which has the
  longest words. Nothing may scroll sideways.
- **Keyboard:** Tab through each screen, checking the order and that focus is always visible.
- **By hand:** page titles, page language, headings, form labels, the chat's announcements, and
  links that open a new tab.

## What was found and fixed

| # | Problem | WCAG | Fix |
|---|---|---|---|
| 1 | **The chat re-announced the growing answer** after every few words, because the whole message list was a live region | 4.1.3 Status Messages | One hidden status line: it says "Checking official sources…" while the answer is written, then reads the finished answer (or the error) once |
| 2 | Every page was titled just "GovAssist" | 2.4.2 Page Titled | Each page has its own title in the chosen language, e.g. "Apply for or renew a passport · GovAssist" (`PageTitle`) |
| 3 | No way to skip the header | 2.4.1 Bypass Blocks | A "Skip to main content" link, shown on the first Tab press |
| 4 | Sideways scrolling at 320 px: the menu, the chat's Send button, the email field on a journey, and long journey cards | 1.4.10 Reflow | The menu wraps; inputs and cards can shrink (`min-w-0`) |
| 5 | Locked journey cards were faded (`opacity-75`), so their text was too light (3.4:1) | 1.4.3 Contrast | Normal text; locked steps are shown by a dashed border, a grey background and the 🔒 label |
| 6 | The pulsing "Checking official sources…" text dropped to 2.4:1 contrast as it faded | 1.4.3 Contrast | The text stays solid; a small dot pulses beside it, and only if the device allows motion |
| 7 | Journey progress bars had no name | 4.1.2 Name, Role, Value | Named after the service, e.g. "3 of 11 done" |
| 8 | The chat lost its page heading after the first question; a locked journey jumped from heading 1 to heading 3 | 1.3.1 Info and Relationships | A hidden heading 1 stays in the chat; journeys have a "Your checklist" heading 2 |
| 9 | Links to official sites open a new tab without saying so; "Map" and the menu's name weren't translated | 3.2.5 (AAA, cheap to do), 3.1.2 | `ExternalLink` adds a hidden "(opens in a new tab)"; both texts are translated |

Also: smooth scrolling in the chat turns off when the device asks for reduced motion.

## Already done well
- The page language follows the language buttons (`<html lang>`), so screen readers use
  Sinhala or Tamil voices.
- Personalising questions are radio groups with a legend.
- Checkboxes are labelled with the item's name.
- Errors use `role="alert"`.
- Focus is visible on everything.
- Touch targets meet 2.5.8.

## Not covered yet
- **A finished chat answer after these fixes:** Gemini's free quota was used up by the
  evaluation runs (GA-032), so only the error state was re-checked. Before the fixes, a
  finished answer had only problem 8, which is fixed.
- **A real screen reader:** a short session with NVDA (Windows, free) or TalkBack (Android)
  would confirm the announcements by ear.
- **Sinhala and Tamil wording:** the new texts (skip link, "opens in a new tab") need the same
  native-speaker check as the rest of the interface.
