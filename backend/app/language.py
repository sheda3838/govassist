"""Which language to answer in.

The question's script decides: Sinhala (U+0D80-U+0DFF) or Tamil (U+0B80-U+0BFF). Text in Latin
letters keeps the language the citizen chose on the site: that covers English, and Sinhala or
Tamil typed in English letters by someone using the Sinhala or Tamil site. The web app applies
the same rule (frontend/src/lib/lang.ts) and switches the site's language to match.
"""

import re

from app.schemas.catalogue import Lang

_SINHALA = re.compile(r"[඀-෿]")
_TAMIL = re.compile(r"[஀-௿]")


def answer_language(question: str, chosen: Lang) -> Lang:
    si, ta = len(_SINHALA.findall(question)), len(_TAMIL.findall(question))
    if not si and not ta:
        return chosen
    return "si" if si >= ta else "ta"
