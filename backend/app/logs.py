"""Backend log: the console, plus backend/logs/backend.log (rotated, not in git).

The file lets a problem seen in the browser be traced afterwards, without copying it out of the
terminal. Log messages never include the citizen's question, email or answers.
"""

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

LOG_FILE = Path(__file__).resolve().parents[1] / "logs" / "backend.log"


def setup() -> None:
    logger = logging.getLogger("app")
    if logger.handlers:  # --reload imports the app again in the same process
        return
    if "pytest" in sys.modules:  # the tests' scripted failures don't belong in the real log
        return
    LOG_FILE.parent.mkdir(exist_ok=True)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    file = RotatingFileHandler(LOG_FILE, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
    console = logging.StreamHandler()
    for handler in (file, console):
        handler.setFormatter(fmt)
        logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
