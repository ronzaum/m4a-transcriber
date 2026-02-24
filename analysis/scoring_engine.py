"""
Scoring Engine — deterministic linguistic marker-based cognitive measurement.

Scores each transcript across 8 dimensions on a 1–5 scale:
  1 = predominantly fixed/defensive markers
  3 = mixed / neutral
  5 = predominantly growth/learning markers

The scoring is DETERMINISTIC — no LLM involved. This prevents score drift
across sessions and gives stable longitudinal tracking. LLM is used only
for the qualitative coaching narrative, not for numeric scoring.

Longitudinal metrics computed:
  - moving_average : mean of last 10 overall scores
  - volatility     : std dev of last 5 overall scores (emotional stability proxy)
  - slope          : linear regression slope of last 10 (growth acceleration)
  - delta          : current overall score - previous overall score
  - phase          : Baseline (0-10) / Intervention (10-20) / Convergence (20+)
"""

import json
import re
from pathlib import Path
from typing import Optional

import numpy as np

# Load marker definitions once at import time
_MARKERS_PATH = Path(__file__).parent / "linguistic_markers.json"

with open(_MARKERS_PATH, "r", encoding="utf-8") as _f:
    _MARKERS = json.load(_f)

_SCORING_CFG    = _MARKERS["scoring"]
_DIMENSIONS     = _MARKERS["dimensions"]
_BASE_SCORE     = float(_SCORING_CFG["base_score"])
_MIN_SCORE      = float(_SCORING_CFG["min_score"])
_MAX_SCORE      = float(_SCORING_CFG["max_score"])
_NORM_WORDS     = float(_SCORING_CFG["normalization_words"])
_SENSITIVITY    = float(_SCORING_CFG["sensitivity"])

# Public dimension key → display label mapping (used by charts + coaching)
DIMENSION_LABELS = {
    "attribution_style":          "Attribution",
    "failure_response_profile":   "Failure\nResponse",
    "challenge_orientation":      "Challenge",
    "effort_framing_quality":     "Effort\nFraming",
    "feedback_utilization":       "Feedback\nUse",
    "identity_plasticity":        "Identity\nFlex",
    "emotional_regulation":       "Emotion\nReg.",
    "learning_orientation_density": "Learning\nDensity",
}

# Level labels based on moving average score
_LEVEL_THRESHOLDS = [
    (4.5, "LEGENDARY"),
    (4.0, "MASTER"),
    (3.5, "EXPERT"),
    (3.0, "ADEPT"),
    (2.5, "PRACTITIONER"),
    (2.0, "JOURNEYMAN"),
    (1.5, "APPRENTICE"),
    (0.0, "INITIATE"),
]


def _extract_speech_text(transcript: str) -> str:
    """
    Strip speaker labels from transcript, keeping only spoken content.
    Handles both 'Speaker N: text' and 'Name: text' formats.
    """
    parts = []
    for line in transcript.splitlines():
        m = re.match(r"^[^:]+:\s*(.+)", line)
        if m:
            parts.append(m.group(1).strip())
        elif line.strip():
            parts.append(line.strip())
    return " ".join(parts)


def _count_words(text: str) -> int:
    """Count words in text (simple whitespace split)."""
    return len([w for w in text.split() if w.strip()])


def _score_dimension(
    text_lower: str,
    fixed_markers: list[dict],
    growth_markers: list[dict],
    word_count: int,
) -> float:
    """
    Score a single cognitive dimension.

    Algorithm:
      1. Count weighted hits for fixed and growth markers
      2. Normalize by word count (per _NORM_WORDS words)
      3. score = BASE + (growth_norm - fixed_norm) * SENSITIVITY
      4. Clip to [MIN, MAX] and round to 2 decimals

    Returns a float in [1.0, 5.0].
    """
    normalizer = max(1.0, word_count / _NORM_WORDS)

    fixed_score = sum(
        text_lower.count(m["pattern"].lower()) * m["weight"]
        for m in fixed_markers
    ) / normalizer

    growth_score = sum(
        text_lower.count(m["pattern"].lower()) * m["weight"]
        for m in growth_markers
    ) / normalizer

    raw = _BASE_SCORE + (growth_score - fixed_score) * _SENSITIVITY
    return round(max(_MIN_SCORE, min(_MAX_SCORE, raw)), 2)


def score_transcript(transcript_text: str) -> dict:
    """
    Score a transcript across all 8 cognitive dimensions.

    Args:
        transcript_text: Raw transcript content (with or without speaker labels).

    Returns:
        Dict with keys:
            - dimension_scores : dict[str, float]  (8 dimension keys → 1–5 scores)
            - overall_score    : float              (mean of all dimensions)
    """
    speech_text = _extract_speech_text(transcript_text)
    text_lower  = speech_text.lower()
    word_count  = _count_words(speech_text)

    dimension_scores: dict[str, float] = {}

    for key, dim in _DIMENSIONS.items():
        dimension_scores[key] = _score_dimension(
            text_lower,
            dim["fixed_markers"],
            dim["growth_markers"],
            word_count,
        )

    overall = round(float(np.mean(list(dimension_scores.values()))), 2)

    return {
        "dimension_scores": dimension_scores,
        "overall_score":    overall,
    }


def compute_longitudinal(
    all_scores: list[dict],
    current_overall: float,
) -> dict:
    """
    Compute longitudinal metrics from historical + current overall scores.

    Args:
        all_scores:      List of past metadata dicts that may contain
                         `cognitive_scores.overall_score`. Most recent last.
        current_overall: The just-computed overall score for the current transcript.

    Returns:
        Dict with keys:
            - moving_average  : float   (mean of last 10 including current)
            - volatility      : float   (std of last 5 including current)
            - slope           : float   (linear regression over last 10)
            - delta           : float   (current - previous, or 0.0)
            - phase           : str     ("Baseline" | "Intervention" | "Convergence")
            - level           : str     (e.g. "ADEPT")
            - trend           : str     ("▲ Improving" | "■ Stable" | "▼ Declining")
            - total_count     : int     (total transcripts including current)
    """
    # Extract historical overall scores (skip entries with no score data)
    historical: list[float] = []
    for entry in all_scores:
        cs = entry.get("cognitive_scores")
        if cs and isinstance(cs.get("overall_score"), (int, float)):
            historical.append(float(cs["overall_score"]))

    # Full series = historical + current
    series = historical + [current_overall]
    total_count = len(series)

    # Moving average — last 10
    window_avg = series[-10:]
    moving_average = round(float(np.mean(window_avg)), 2)

    # Volatility — std of last 5 (emotional instability proxy)
    window_vol = series[-5:]
    volatility = round(float(np.std(window_vol)) if len(window_vol) > 1 else 0.0, 3)

    # Slope — linear regression over last 10
    window_slope = series[-10:]
    if len(window_slope) >= 2:
        x = np.arange(len(window_slope), dtype=float)
        slope_val = float(np.polyfit(x, window_slope, 1)[0])
    else:
        slope_val = 0.0
    slope = round(slope_val, 3)

    # Delta — current minus previous
    delta = round(current_overall - historical[-1], 2) if historical else 0.0

    # Phase logic (by total transcripts processed)
    if total_count <= 10:
        phase = "Baseline"
    elif total_count <= 20:
        phase = "Intervention"
    else:
        phase = "Convergence"

    # Level from moving average
    level = "INITIATE"
    for threshold, label in _LEVEL_THRESHOLDS:
        if moving_average >= threshold:
            level = label
            break

    # Trend from slope
    if slope > 0.05:
        trend = "▲ Improving"
    elif slope < -0.05:
        trend = "▼ Declining"
    else:
        trend = "■ Stable"

    return {
        "moving_average": moving_average,
        "volatility":     volatility,
        "slope":          slope,
        "delta":          delta,
        "phase":          phase,
        "level":          level,
        "trend":          trend,
        "total_count":    total_count,
    }


def get_score_indicator(delta: Optional[float]) -> str:
    """
    Return sidebar emoji indicator based on score delta.
      🟢  delta >= +0.5 (improving significantly)
      🔴  delta <= -0.5 (declining significantly)
      🟡  otherwise (stable / minor change)
      ""  no score data
    """
    if delta is None:
        return ""
    if delta >= 0.5:
        return "🟢"
    if delta <= -0.5:
        return "🔴"
    return "🟡"


def get_score_tooltip(scores: dict) -> str:
    """
    Build hover tooltip string from stored cognitive_scores dict.
    Returns empty string if no valid score data.
    """
    if not scores:
        return ""
    overall  = scores.get("overall_score", "?")
    slope    = scores.get("slope", 0)
    vol      = scores.get("volatility", 0)
    sign     = "+" if isinstance(slope, float) and slope >= 0 else ""
    return f"Score: {overall} | Slope: {sign}{slope} | Volatility: {vol}"
