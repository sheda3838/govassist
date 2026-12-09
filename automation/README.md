# Reminder emails with n8n (GA-047)

GovAssist's backend decides **which** reminder emails to send and writes them. n8n, running on
your own computer, only **sends** them. n8n never decides whether a step is done, locked or
still needed.

```
n8n (localhost:5678), every 5 minutes
  1. POST /api/automation/reminders/claim   -> emails ready to send (backend checked every rule)
  2. Send email (Gmail SMTP)                -> one per item
  3. POST /api/automation/reminders/{id}/sent    (or /failed: retried later, 3 tries in total)
```

The backend only returns a due reminder if the saved service has an email, reminders are
switched on, the step isn't completed, and it isn't locked (an earlier journey step isn't done).
A due reminder that fails a rule is marked "Not sent" and never fires late. Each claimed reminder
is reserved for 10 minutes, so two runs can't send it twice.

## One-time setup

### 1. The automation key
In `govassist/.env`, set `AUTOMATION_KEY` to a long random value, then restart the backend.
Share it with teammates privately, never on GitHub.

### 2. A Gmail app password (to send from Gmail)
1. Use a Gmail account for sending (a separate one for the project is best).
2. Google Account → **Security** → turn on **2-Step Verification**.
3. Google Account → search **App passwords** → create one named `n8n`.
4. Copy the 16-character password. You'll paste it into n8n once; it never goes in the repo.

### 3. Start n8n
```powershell
npx n8n
```
Open http://localhost:5678 and create the local owner account (it stays on your computer).

### 4. Import the workflow
**Workflows → ⋯ → Import from file** → choose `automation/n8n/govassist-reminders.json`.

### 5. Add the two credentials
- **GovAssist automation key** (type *Header Auth*): Name `X-Automation-Key`, Value = your
  `AUTOMATION_KEY`. Select it on the three HTTP nodes (Claim, Mark sent, Mark failed).
- **Gmail SMTP** (type *SMTP*): User = your Gmail address, Password = the app password,
  Host `smtp.gmail.com`, Port `465`, SSL/TLS **on**. Select it on **Send email**, and change
  the **From** address there to the same Gmail address.

## Test it
1. Start the backend and the frontend.
2. Save a service (or a journey), open it in **My journeys**, enter your email and save it.
3. Add a reminder for a time a minute or two from now, then wait until that time.
4. In n8n click **Execute workflow**. The email arrives, and the reminder shows **Sent**.
5. Switch the workflow to **Active**: it then runs every 5 minutes while n8n is running.

Emails only go out while your computer, the backend and n8n are running.

## If something goes wrong
| What you see | Why |
|---|---|
| 401 on Claim | The key in n8n doesn't match `AUTOMATION_KEY` in `.env` (or `.env` has none) |
| "The service refused the connection" | The backend isn't running on port 8000, or a node still says `localhost`: n8n may turn it into the IPv6 address `::1`, which the backend doesn't listen on. Use `127.0.0.1` |
| Claim returns `items: []` | Nothing is due yet (n8n only gets reminders whose time has passed), or the reminder was skipped (see "Not sent" on the journey page) |
| A due reminder never goes out | The workflow isn't **Active**: an inactive workflow only runs when you click Execute workflow |
| Send email fails | Wrong Gmail app password, or 2-Step Verification is off; the reminder is retried, then shows "Couldn't send" |
| n8n runs in Docker | Use `http://host.docker.internal:8000` instead of `http://127.0.0.1:8000` in the three HTTP nodes |
