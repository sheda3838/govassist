# Demo video script (3 minutes or less)

One citizen's story, matching the judging criteria: impact, Google AI and depth, originality, a working prototype, and responsible AI.

## Before you record

1. **Use the production build** so the Next.js "N" dev button doesn't appear: in `frontend`, run `npm run build`, then `npm start`.
2. **Restart the backend** (`uvicorn app.main:app`). Don't run the accuracy test today: it uses up the Gemini quota.
3. **Use a fresh browser window** (a new Edge profile or InPrivate) so My journeys starts empty. Set the zoom to 110–125% so the text is readable in the video.
4. **Leave about a minute between AI questions.** The free Gemini tier limits questions per minute. Record continuously and cut the waiting out afterwards.
5. **Reminder email:** do it beforehand (add a reminder for 2 minutes ahead, run n8n) and keep the email open in another tab to show.
6. **Recorder:** Xbox Game Bar (`Win + Alt + R`) or Clipchamp (both free on Windows). Use 1080p. Turn on Do Not Disturb.
7. **Have `docs/images/architecture.png` open** in a tab for the "under the hood" part.

## The script

| Time | On screen | Say |
|---|---|---|
| 0:00–0:15 | GovAssist home page | "Getting a passport or an NIC in Sri Lanka often takes more than one trip. The rules are spread over different sites, mostly in English, and you find out at the counter what's missing. GovAssist fixes that." |
| 0:15–0:50 | Type **How do I renew my passport?** The answer streams in. Point at the fee and the **Official sources** link. Tap **16 or over**, then **Show my checklist**, then **Save to My journeys**. | "Ask in your own words. The answer comes from official data: the fee, the documents and the steps, with the official page it came from. It asks only what matters for my checklist, here my age, and builds the exact list for me. One tap saves it." |
| 0:50–1:25 | **New chat.** Type **I need a passport but I don't have an NIC or a birth certificate copy**. Show the order, click **Start this journey**, open **My journeys**: steps 2 and 3 are **Locked**. Tick one document on step 1. | "Services depend on each other. GovAssist knows a passport needs an NIC, and an NIC needs a birth certificate, so it plans the order. My journey unlocks each step when the one before is done." |
| 1:25–1:50 | Switch to **සිංහල**. Ask **මගේ ජාතික හැඳුනුම්පත නැති වුණා. මම කුමක් කළ යුතුද?** (or click a suggestion). The Sinhala answer appears with its source. | "It works in Sinhala and Tamil too, for the many people who can't use English-only government pages." |
| 1:50–2:10 | Switch back to English. Ask **The passport fee is Rs 500, right?** It corrects the fee. | "It doesn't just agree with you. It corrects wrong facts from the official data. It declines questions outside government services, and when it isn't sure it gives the office's contact details instead of guessing." |
| 2:10–2:35 | The architecture diagram | "Under the hood: a Google ADK agent on Gemini, with seven tools that read our official data, build the checklist and plan journeys. Gemini embeddings search official passages for special cases. On our 30-question test it scores 97%, with no unsafe answer." |
| 2:35–2:50 | A journey page: the **Reminders** box, then the email in Gmail | "Add a reminder and an n8n automation emails you, but only if the step is still needed." |
| 2:50–3:00 | Back to the home page | "GovAssist: the right documents, the first time, in your language. Built with Gemini and Google ADK by team Sky Builders." |

## After recording

- Trim the waits, check the video is **3:00 or shorter**, and that the text is readable.
- Upload to **YouTube as Unlisted** (or Google Drive shared as "Anyone with the link"). Open the link in a private window to make sure it plays.
- Paste the link into the submission form.
