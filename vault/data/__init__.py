"""Open data for chart scenes: Our World in Data and the World Bank (WDI). Both cite their source."""

from __future__ import annotations

import re

ENTITY = re.compile(r"^(?:[A-Z]{3}|World)$")
INDICATOR = re.compile(r"^[A-Za-z0-9._-]{1,120}$")
MAX_POINTS = 24


def tokens(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) > 2}
