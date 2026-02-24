"""
Philosophy Loader — scans /philosophies/*.txt files at runtime.

File format (every .txt must start with these two header lines):
    ROLE: Wizard          ← or Guru
    NAME: Carol Dweck

    ... free-text principles follow ...

Adding a new philosopher requires zero code changes — just drop a .txt file
in the /philosophies/ folder. Malformed or missing-header files are skipped
with a warning; they never crash the app.
"""

import warnings
from pathlib import Path
from typing import Optional

# Resolve philosophies/ relative to this file's location (project root)
_PHILOSOPHIES_DIR = Path(__file__).parent.parent / "philosophies"

# Supported roles and their display labels / framing context
ROLE_DISPLAY = {
    "wizard": {
        "label": "Wizard",
        "emoji": "🔮",
        "framing": (
            "You are a Wizard — a master builder and skill craftsman. "
            "Your critique focuses on technique, execution, craft discipline, "
            "and practical skill-acquisition patterns in what was said."
        ),
    },
    "guru": {
        "label": "Guru",
        "emoji": "📿",
        "framing": (
            "You are a Guru — a keeper of timeless principles and mindset frameworks. "
            "Your critique focuses on belief patterns, mental models, "
            "and the underlying principles governing how the speaker approaches challenges."
        ),
    },
}


def load_philosophies() -> list[dict]:
    """
    Scan /philosophies/*.txt and parse each into a structured dict.

    Returns:
        List of dicts, each with keys:
            - role: str          ("wizard" | "guru")
            - label: str         ("Wizard" | "Guru")
            - emoji: str         ("🔮" | "📿")
            - name: str          (e.g. "Carol Dweck")
            - framing: str       (prompt context for this role)
            - content: str       (full principles text, headers stripped)
            - filename: str      (source filename, for debugging)

        Empty list if folder doesn't exist or no valid files found.
    """
    if not _PHILOSOPHIES_DIR.exists():
        return []

    philosophers = []

    for path in sorted(_PHILOSOPHIES_DIR.glob("*.txt")):
        parsed = _parse_philosophy_file(path)
        if parsed is not None:
            philosophers.append(parsed)

    return philosophers


def _parse_philosophy_file(path: Path) -> Optional[dict]:
    """
    Parse a single philosophy .txt file.

    Expects the first two non-empty lines to be:
        ROLE: <value>
        NAME: <value>

    Everything after those headers is treated as the principles content.

    Returns:
        Parsed dict, or None if the file is missing required headers.
    """
    try:
        text = path.read_text(encoding="utf-8").strip()
    except IOError as e:
        warnings.warn(f"Could not read philosophy file {path.name}: {e}", UserWarning)
        return None

    lines = text.splitlines()

    role_raw: Optional[str] = None
    name_raw: Optional[str] = None
    content_start_idx = 0

    # Walk through lines looking for ROLE: and NAME: headers
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped.upper().startswith("ROLE:") and role_raw is None:
            role_raw = stripped.split(":", 1)[1].strip().lower()
            content_start_idx = i + 1
        elif stripped.upper().startswith("NAME:") and name_raw is None:
            name_raw = stripped.split(":", 1)[1].strip()
            content_start_idx = i + 1

        # Stop scanning headers after the first two non-empty content lines
        if role_raw is not None and name_raw is not None:
            content_start_idx = i + 1
            break

    if not role_raw or not name_raw:
        warnings.warn(
            f"Philosophy file {path.name} is missing ROLE: or NAME: header — skipped.",
            UserWarning,
        )
        return None

    role_info = ROLE_DISPLAY.get(role_raw)
    if role_info is None:
        warnings.warn(
            f"Philosophy file {path.name} has unknown ROLE '{role_raw}' "
            f"(expected 'Wizard' or 'Guru') — skipped.",
            UserWarning,
        )
        return None

    content = "\n".join(lines[content_start_idx:]).strip()

    return {
        "role":     role_raw,
        "label":    role_info["label"],
        "emoji":    role_info["emoji"],
        "name":     name_raw,
        "framing":  role_info["framing"],
        "content":  content,
        "filename": path.name,
    }
