"""Reminder email (GA-047), written by the backend so n8n only sends it.

Only what the citizen needs: their reminder title, its time in their time zone, the service, the
next pending steps, a link back to the journey and the official link. No answers or other personal
details. Each email has an HTML version and a plain-text one for mail apps that don't show HTML.
Sinhala and Tamil need a native speaker's review.
"""

from datetime import datetime
from html import escape
from zoneinfo import ZoneInfo

from app.catalogue import localise
from app.config import settings

MAX_STEPS = 3  # enough to be useful, short enough to read

TEXT = {
    "en": {
        "subject": "GovAssist reminder: {title}",
        "intro": "Hello,\n\nThis is the reminder you asked GovAssist for:",
        "when": "When",
        "service": "Service",
        "next": "Your next steps",
        "official": "Official information",
        "open": "Open my journey",
        "footer": (
            "You get this email because you asked GovAssist to remind you. To stop reminders, "
            "open this journey in GovAssist on the device you used and turn email reminders off.\n"
            "GovAssist gives guidance from official sources. It is not a government service."
        ),
    },
    "si": {
        "subject": "GovAssist සිහිකැඳවීම: {title}",
        "intro": "ආයුබෝවන්,\n\nඔබ GovAssist වෙතින් ඉල්ලූ සිහිකැඳවීම මෙයයි:",
        "when": "කවදාද",
        "service": "සේවාව",
        "next": "ඔබේ ඊළඟ පියවර",
        "official": "නිල තොරතුරු",
        "open": "මගේ ගමන විවෘත කරන්න",
        "footer": (
            "ඔබ GovAssist වෙතින් සිහිකැඳවීමක් ඉල්ලූ නිසා මෙම ඊමේල් පණිවිඩය ලැබේ. සිහිකැඳවීම් "
            "නැවැත්වීමට, ඔබ භාවිත කළ උපාංගයේ GovAssist හි මෙම ගමන විවෘත කර ඊමේල් සිහිකැඳවීම් "
            "අක්‍රිය කරන්න.\nGovAssist නිල මූලාශ්‍රවලින් මඟ පෙන්වයි. එය රජයේ සේවාවක් නොවේ."
        ),
    },
    "ta": {
        "subject": "GovAssist நினைவூட்டல்: {title}",
        "intro": "வணக்கம்,\n\nநீங்கள் GovAssist இடம் கேட்ட நினைவூட்டல் இது:",
        "when": "எப்போது",
        "service": "சேவை",
        "next": "உங்கள் அடுத்த படிகள்",
        "official": "அதிகாரப்பூர்வ தகவல்",
        "open": "என் பயணத்தைத் திறக்கவும்",
        "footer": (
            "நீங்கள் GovAssist இடம் நினைவூட்டக் கேட்டதால் இந்த மின்னஞ்சல் வருகிறது. நினைவூட்டல்களை "
            "நிறுத்த, நீங்கள் பயன்படுத்திய சாதனத்தில் GovAssist இல் இந்தப் பயணத்தைத் திறந்து "
            "மின்னஞ்சல் நினைவூட்டல்களை அணைக்கவும்.\nGovAssist அதிகாரப்பூர்வ மூலங்களிலிருந்து "
            "வழிகாட்டுகிறது. இது அரசாங்கச் சேவை அல்ல."
        ),
    },
}


def local_time(when: datetime, timezone: str) -> str:
    """e.g. "2026-12-05 09:00 (Asia/Colombo)": the same in every language."""
    return f"{when.astimezone(ZoneInfo(timezone)):%Y-%m-%d %H:%M} ({timezone})"


def build(application: dict, reminder: dict, service: dict | None) -> dict[str, str]:
    """{subject, text, html} for one reminder, in the language it was created in."""
    lang = reminder.get("lang", "en")
    words = TEXT.get(lang, TEXT["en"])
    title = reminder["title"]
    when = local_time(reminder["due_at"], reminder.get("timezone", "Asia/Colombo"))
    journey = f"{settings.app_url.rstrip('/')}/journeys/{application['_id']}"
    name, pending, link = None, [], None
    if service:
        content, _ = localise(service, lang)
        name = content["name"]
        done = set(application.get("completed_steps", []))
        steps = [s["title"] for s in content.get("steps", []) if s["id"] not in done]
        pending = steps[:MAX_STEPS]
        link = service.get("apply_online_url") or service.get("source_url")

    lines = [words["intro"], "", f"  {title}", f"  {words['when']}: {when}"]
    if name:
        lines.append(f"  {words['service']}: {name}")
    if pending:
        lines += ["", f"{words['next']}:", *(f"  - {s}" for s in pending)]
    lines += ["", f"{words['open']}: {journey}"]
    if link:
        lines.append(f"{words['official']}: {link}")
    lines += ["", "--", words["footer"]]

    return {
        "subject": words["subject"].format(title=title),
        "text": "\n".join(lines),
        "html": _html(lang, words, title, when, name, pending, journey, link),
    }


# Email apps ignore stylesheets, so every style is inline and the layout is a table.
BRAND, BRAND_DARK, GOLD, INK, MUTED, LINE = (
    "#1747a8",
    "#12367f",
    "#b98300",
    "#1b2230",
    "#5b6475",
    "#e3e8f2",
)
FONT = "font-family:'Segoe UI',Roboto,'Noto Sans Sinhala','Noto Sans Tamil',Arial,sans-serif;"


def _html(
    lang: str,
    words: dict,
    title: str,
    when: str,
    name: str | None,
    pending: list[str],
    journey: str,
    link: str | None,
) -> str:
    e = escape
    intro = e(words["intro"].split("\n\n")[-1])
    rows = f"""<tr><td style="padding:4px 0;color:{MUTED};width:90px;">{e(words["when"])}</td>
<td style="padding:4px 0;color:{INK};font-weight:600;">{e(when)}</td></tr>"""
    if name:
        rows += f"""<tr><td style="padding:4px 0;color:{MUTED};">{e(words["service"])}</td>
<td style="padding:4px 0;color:{INK};">{e(name)}</td></tr>"""
    steps = ""
    if pending:
        items = "".join(
            f"""<tr><td style="vertical-align:top;padding:6px 10px 6px 0;">
<span style="display:inline-block;width:22px;height:22px;line-height:22px;border-radius:11px;
background:#eef4ff;color:{BRAND};font-size:12px;font-weight:700;text-align:center;">{i}</span></td>
<td style="padding:6px 0;color:{INK};font-size:15px;">{e(s)}</td></tr>"""
            for i, s in enumerate(pending, 1)
        )
        steps = f"""<p style="margin:24px 0 8px;font-size:13px;font-weight:700;letter-spacing:.04em;
text-transform:uppercase;color:{MUTED};">{e(words["next"])}</p>
<table role="presentation" cellpadding="0" cellspacing="0">{items}</table>"""
    official = ""
    if link:
        official = f"""<p style="margin:20px 0 0;font-size:14px;color:{MUTED};">
{e(words["official"])}: <a href="{e(link)}" style="color:{BRAND};">{e(link)}</a></p>"""
    footer = "<br>".join(e(part) for part in words["footer"].split("\n"))
    return f"""<!DOCTYPE html>
<html lang="{lang}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(title)}</title></head>
<body style="margin:0;padding:0;background:#f3f6fb;{FONT}">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f3f6fb;">
<tr><td align="center" style="padding:32px 12px;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0"
 style="max-width:560px;background:#ffffff;border-radius:16px;overflow:hidden;
 border:1px solid {LINE};">
<tr><td style="background:{BRAND};background:linear-gradient(135deg,{BRAND},{BRAND_DARK});
 padding:22px 28px;border-bottom:4px solid {GOLD};">
<span style="font-size:20px;font-weight:700;color:#ffffff;">Gov<span
 style="color:#f2c14e;">Assist</span></span>
<span style="float:right;font-size:22px;line-height:28px;">&#128276;</span></td></tr>
<tr><td style="padding:28px;">
<p style="margin:0 0 6px;font-size:15px;color:{MUTED};">{intro}</p>
<h1 style="margin:0 0 16px;font-size:22px;line-height:1.3;color:{INK};">{e(title)}</h1>
<table role="presentation" cellpadding="0" cellspacing="0" width="100%"
 style="font-size:15px;border-top:1px solid {LINE};border-bottom:1px solid {LINE};
 padding:8px 0;">{rows}</table>
{steps}
<table role="presentation" cellpadding="0" cellspacing="0" style="margin:28px 0 0;"><tr>
<td style="border-radius:10px;background:{BRAND};">
<a href="{e(journey)}" style="display:inline-block;padding:13px 24px;font-size:15px;
 font-weight:700;color:#ffffff;text-decoration:none;border-radius:10px;">
{e(words["open"])} &rarr;</a>
</td></tr></table>
{official}
</td></tr>
<tr><td style="padding:18px 28px;background:#f8fafd;border-top:1px solid {LINE};
 font-size:12px;line-height:1.6;color:{MUTED};">{footer}</td></tr>
</table></td></tr></table></body></html>"""
