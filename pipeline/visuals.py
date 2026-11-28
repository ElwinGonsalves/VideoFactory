"""Visual validator: no scene may be plain text on an empty background.

`CONCRETE` types draw something (a diagram, counter, sketch, paper cutout, timeline, stick figure,
chart, map or photo). `headline`, `bullets` and `quote` are text-first, so `ensure_concrete` upgrades
them to a concrete type that suits the look (vox -> cutout, whiteboard -> sketch, others -> diagram/sketch)
and picks an icon from the narration. The Remotion templates apply the same rule at render time.
"""

from __future__ import annotations

import re
from typing import Any

CONCRETE = {"stat", "counter", "chart", "flow", "diagram", "sketch", "cutout", "timeline", "stickman", "image", "map",
            "video"}  # fmt: skip
TEXT_FIRST = {"headline", "bullets", "quote"}
STICK_POSES = ("idle", "point", "shrug", "run", "celebrate", "panic", "think")

# Order matters: on equal keyword hits the earlier icon wins.
ICON_KEYWORDS: dict[str, tuple[str, ...]] = {
    "coins": ("money", "price", "cost", "cash", "dollar", "pay", "profit", "revenue", "cheap", "afford"),
    "wallet": ("budget", "spend", "save", "saving", "bank", "loan", "debt"),
    "trending-up": ("grow", "rise", "increase", "surge", "boom", "double", "climb"),
    "trending-down": ("fall", "drop", "decline", "crash", "collapse", "shrink", "loss"),
    "brain": ("brain", "mind", "think", "psycholog", "bias", "memory", "lie", "lied", "truth"),
    "users": ("people", "customer", "audience", "crowd", "society", "everyone", "viewer"),
    "globe": ("world", "global", "country", "countries", "nation", "international"),
    "clock": ("time", "year", "years", "day", "hour", "minute", "history", "decade"),
    "rocket": ("launch", "startup", "fast", "space", "scale", "rocket"),
    "shield": ("safe", "protect", "security", "risk", "defend"),
    "lightbulb": ("idea", "invent", "discover", "learn", "secret", "insight"),
    "scale": ("law", "court", "fair", "justice", "trade-off", "balance", "choice"),
    "search": ("find", "search", "investigate", "research", "why", "how"),
    "lock": ("private", "lock", "hidden", "locked", "password"),
    "flame": ("hot", "fire", "viral", "trend", "burn"),
    "book-open": ("book", "story", "read", "school", "teach"),
    "factory": ("factory", "produce", "manufactur", "supply", "industry"),
    "handshake": ("deal", "partner", "agree", "trust", "negotiat"),
    "megaphone": ("announce", "say", "said", "ad", "advert", "market", "tell"),
    "target": ("goal", "target", "aim", "focus", "win"),
    "heart": ("love", "feel", "kind", "care", "emotion"),
    "building": ("company", "business", "firm", "brand", "corporation", "store"),
    "zap": ("power", "energy", "electric", "instant", "shock"),
    "atom": ("atom", "physics", "quantum", "particle", "nuclear"),
    "bar-chart": ("data", "statistic", "percent", "chart", "survey", "graph"),
    "briefcase": ("job", "work", "career", "employ", "office", "salary", "boss"),
    "calendar": ("date", "schedule", "week", "month", "deadline", "season"),
    "camera": ("photo", "camera", "picture", "selfie", "instagram"),
    "car": ("cars", "automobile", "drive", "vehicle", "traffic", "road"),
    "cloud": ("cloud", "weather", "rain", "storm", "sky"),
    "code": ("code", "software", "program", "developer", "website", "internet"),
    "cpu": ("computer", "chip", "robot", "algorithm", "artificial", "tech"),
    "crown": ("king", "queen", "royal", "empire", "monarch", "emperor"),
    "database": ("database", "storage", "server", "record", "archive"),
    "dna": ("dna", "gene", "genetic", "evolution", "cell", "species"),
    "droplet": ("water", "drink", "liquid", "oil", "blood"),
    "eye": ("watch", "look", "vision", "surveil", "attention", "spy"),
    "film": ("movie", "film", "cinema", "hollywood", "netflix", "director"),
    "flask": ("chemistry", "chemical", "experiment", "laborator", "scien"),
    "gamepad": ("game", "gaming", "player", "console", "nintendo"),
    "gavel": ("crime", "police", "arrest", "jail", "prison", "illegal", "fraud"),
    "gem": ("diamond", "gold", "luxury", "rare", "jewel"),
    "gift": ("gift", "free", "reward", "bonus", "present"),
    "graduation-cap": ("university", "college", "student", "degree", "exam"),
    "house": ("home", "house", "rent", "mortgage", "family"),
    "key": ("key", "unlock", "access", "solution", "answer"),
    "landmark": ("government", "tax", "policy", "president", "politic", "vote", "election"),
    "leaf": ("nature", "plant", "tree", "forest", "climate", "green"),
    "map-pin": ("city", "place", "location", "local", "town", "map"),
    "message-circle": ("chat", "message", "talk", "convers", "social", "comment"),
    "microscope": ("microscope", "tiny", "bacteria", "virus", "germ"),
    "moon": ("night", "sleep", "dark", "moon", "dream"),
    "music": ("music", "song", "sound", "singer", "band", "album"),
    "newspaper": ("news", "report", "journal", "headline", "media", "press"),
    "package": ("product", "package", "deliver", "box", "amazon", "parcel"),
    "plane": ("travel", "flight", "fly", "plane", "airport", "tourism"),
    "smartphone": ("phone", "mobile", "iphone", "smartphone", "screen"),
    "stethoscope": ("health", "doctor", "hospital", "medic", "disease", "patient"),
    "trophy": ("champion", "award", "prize", "best", "success", "winner"),
    "truck": ("truck", "shipping", "logistic", "transport", "cargo"),
    "skull": ("death", "dead", "deadly", "kill", "danger", "poison"),
    "sun": ("sun", "summer", "solar", "morning", "heat"),
    "wrench": ("fix", "repair", "tool", "build", "engineer"),
}

# Must match the keys of studio/src/components/visuals/icons.tsx (tests/test_visuals.py checks).
ICON_NAMES = sorted([*ICON_KEYWORDS, "sparkles"])

# No keyword hit: rotate through these by scene index so unmatched scenes don't all get the same icon.
FALLBACK_ICONS = ("sparkles", "lightbulb", "target", "search", "rocket", "key", "eye", "zap")


def _hits(words: tuple[str, ...], low: str) -> int:
    return sum(1 for w in words if re.search(rf"\b{re.escape(w)}", low))


def pick_icon(*texts: str, exclude: set[str] | frozenset[str] = frozenset(), index: int = 0) -> str:
    """Icon with the most keyword hits (heading hits outrank narration hits), skipping `exclude` while
    another icon hits. With no hit at all, an unused fallback icon chosen by scene `index`."""
    lows = [(t or "").lower() for t in texts]
    scored = [(tuple(_hits(words, low) for low in lows), icon) for icon, words in ICON_KEYWORDS.items()]
    hits = [(score, icon) for score, icon in scored if any(score)]
    for pool in ([h for h in hits if h[1] not in exclude], hits):
        if pool:
            return max(pool, key=lambda h: h[0])[1]  # max keeps the first of equal scores
    free = [i for i in FALLBACK_ICONS if i not in exclude] or list(FALLBACK_ICONS)
    return free[index % len(free)]


def _look_type(look: str) -> str:
    return {"vox": "cutout", "whiteboard": "sketch"}.get(look, "sketch")


# The look's choices, in order, when the previous scene already has the upgraded type.
ALTERNATES: dict[str, tuple[str, ...]] = {
    "concept": ("diagram", "sketch", "counter"),
    "vox": ("cutout", "timeline"),
    "whiteboard": ("sketch", "diagram", "stickman"),
}
_NUMBER = re.compile(r"[$€£]?\d[\d,.]*(?:\s?(?:%|x|k|m|bn|million|billion)\b)?", re.I)


def _clauses(text: str) -> list[str]:
    """Up to 4 short labels (first 4 words of each clause) for a diagram or timeline drawn from narration."""
    parts = re.split(r"[.;:!?,]|\b(?:and|but|so|then)\b", text)
    return [" ".join(p.split()[:4]) for p in parts if len(p.split()) >= 2][:4]


def _alternate(out: dict[str, Any], narration: str, look: str, prev: str) -> dict[str, Any]:
    """The first of the look's other types that has the data it needs, else `out` unchanged."""
    heading = out.get("heading", "")
    items = out.get("draw_cues") or out.get("items") or _clauses(narration)
    for kind in ALTERNATES.get(look, ALTERNATES["concept"]):
        if kind == prev:
            continue
        if kind in ("sketch", "cutout"):
            return {**out, "type": kind}
        if kind in ("diagram", "timeline") and len(items) >= 2:
            return {"type": kind, "heading": heading, "icon": out.get("icon"), "items": list(items)[:4]}
        if kind == "counter" and (m := _NUMBER.search(f"{heading} {narration}")):
            return {"type": "counter", "value": m.group().strip(), "label": heading}
        if kind == "stickman":
            return {"type": "stickman", "pose": "point", "bubble": heading[:60]}
    return out


def ensure_concrete(
    visual: dict[str, Any],
    narration: str,
    look: str = "concept",
    *,
    used: set[str] | frozenset[str] = frozenset(),
    index: int = 0,
    prev: str | None = None,
) -> dict[str, Any]:
    """Return a visual that draws something. Concrete visuals pass through (an icon is added where useful).
    `used` holds the icons earlier scenes took, so the picked icon differs while another keyword hits.
    `prev` is the previous scene's type: an upgraded scene takes another type of the look instead of repeating it."""
    v = dict(visual)
    kind = v.get("type", "headline")
    if kind == "image" and not v.get("src"):  # no photo was found: draw the look's concrete type instead
        kind = "headline"
    heading = v.get("heading") or v.get("text") or ""

    def icon_for() -> str:
        given = v.get("icon")
        return (
            given
            if given in ICON_NAMES and given not in used
            else pick_icon(heading, narration, exclude=used, index=index)
        )

    if kind in CONCRETE:
        if kind in ("sketch", "cutout", "diagram"):
            v["icon"] = icon_for()
        return v
    icon = icon_for()
    out: dict[str, Any]
    if kind == "bullets" and len(v.get("items") or []) >= 2:
        out = {**v, "type": "diagram", "icon": icon}
    elif kind == "quote":
        quote = v.get("text") or heading or narration
        out = {"type": "cutout", "heading": quote[:90], "label": v.get("label", ""), "icon": icon or "megaphone"}
    else:
        out = {"type": _look_type(look), "heading": heading[:60] or narration[:60], "icon": icon}
        if v.get("items"):
            out["draw_cues"] = [str(i)[:32] for i in v["items"][:4]]
        if v.get("text") and v.get("heading"):
            out["label"] = str(v["text"])[:60]
    out = _alternate(out, narration, look, prev) if prev and out["type"] == prev else out
    return {**out, "punch_in": True} if v.get("punch_in") else out  # the Ghost Critic's add_motion survives


def validate_script(script: dict[str, Any], look: str = "concept") -> list[str]:
    """Upgrade every text-first scene in place. Returns a note per scene that was changed."""
    notes = []
    used: set[str] = set()
    prev: str | None = None
    for i, scene in enumerate(script.get("scenes", [])):
        if scene.get("beat") == "credits":
            continue  # the credits card stays readable text (common.assets.apply_credits)
        before = (scene.get("visual") or {}).get("type", "headline")
        scene["visual"] = ensure_concrete(
            scene.get("visual") or {}, scene.get("narration", ""), look, used=used, index=i, prev=prev
        )
        if scene["visual"].get("icon"):
            used.add(scene["visual"]["icon"])
        after = prev = scene["visual"]["type"]
        if after != before:
            notes.append(f"scene {i + 1}: {before} -> {after} (text-only scenes are not allowed)")
    return notes
