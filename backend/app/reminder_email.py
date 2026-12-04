"""Reminder email text (GA-047), written by the backend so n8n only sends it.

Only what the citizen needs: their reminder title, its time in their time zone, the service, the
next pending steps and the official link. No answers, ids or other personal details.
Sinhala and Tamil need a native speaker's review.
"""

from datetime import datetime
from zoneinfo import ZoneInfo

from app.catalogue import localise

MAX_STEPS = 3  # enough to be useful, short enough to read

TEXT = {
    "en": {
        "subject": "GovAssist reminder: {title}",
        "intro": "Hello,\n\nThis is the reminder you asked GovAssist for:",
        "when": "When",
        "service": "Service",
        "next": "Your next steps",
        "official": "Official information",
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


def build(application: dict, reminder: dict, service: dict | None) -> tuple[str, str]:
    """(subject, text) for one reminder, in the language it was created in."""
    lang = reminder.get("lang", "en")
    words = TEXT.get(lang, TEXT["en"])
    when = local_time(reminder["due_at"], reminder.get("timezone", "Asia/Colombo"))
    lines = [words["intro"], "", f"  {reminder['title']}", f"  {words['when']}: {when}"]
    if service:
        content, _ = localise(service, lang)
        lines.append(f"  {words['service']}: {content['name']}")
        done = set(application.get("completed_steps", []))
        pending = [s["title"] for s in content.get("steps", []) if s["id"] not in done]
        if pending:
            lines += ["", f"{words['next']}:", *(f"  - {s}" for s in pending[:MAX_STEPS])]
        link = service.get("apply_online_url") or service.get("source_url")
        if link:
            lines += ["", f"{words['official']}: {link}"]
    lines += ["", "--", words["footer"]]
    return words["subject"].format(title=reminder["title"]), "\n".join(lines)
