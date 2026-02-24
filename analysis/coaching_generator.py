"""
Coaching Generator — Ollama-powered RPG-format performance review.

Architecture:
  - Deterministic numeric scoring is done by scoring_engine.py (stable, no drift)
  - This module generates ONLY the qualitative coaching narrative via local LLM
  - Ollama runs locally (free, no API cost, works offline)
  - Default model: llama3.2:3b (fast, good quality for structured output)

Output format: RPG-style markdown (≤500 words), assembled from:
  1. Python-computed header block (LEVEL, SCORE, TREND — never hallucinated)
  2. LLM-generated body (CORE SUMMARY, WEAKNESSES, ADJUSTMENTS, NEXT REP CHALLENGE)
  3. Per-philosopher mini-sections (one per loaded .txt in /philosophies/)

If Ollama is unavailable or the call fails, returns a graceful fallback string.
"""

import json
import warnings
from typing import Optional

# Ollama model to use. llama3.2:3b is fast and free on Apple Silicon.
_DEFAULT_MODEL = "llama3.2:3b"

# Max characters of transcript to send (prevents huge context on very long recordings)
_MAX_TRANSCRIPT_CHARS = 12_000


def check_ollama_available(model: str = _DEFAULT_MODEL) -> bool:
    """
    Check if Ollama is running locally and the target model is available.

    Returns:
        True if Ollama responds and the model is loaded or pullable.
        False if Ollama is not installed, not running, or the model is missing.
    """
    try:
        import ollama  # type: ignore
        models = ollama.list()
        available = [m.model for m in models.models] if hasattr(models, "models") else []
        # Accept if the model name starts with our default (handles tag suffixes)
        return any(m.startswith(model.split(":")[0]) for m in available)
    except Exception:
        return False


def get_ollama_install_instructions() -> str:
    """Return user-friendly Ollama setup instructions."""
    return (
        "══════════════════════════\n"
        "⚡ COACHING ENGINE OFFLINE\n"
        "══════════════════════════\n\n"
        "To enable AI coaching, install Ollama:\n\n"
        "  1. brew install ollama\n"
        "  2. ollama serve\n"
        f"  3. ollama pull {_DEFAULT_MODEL}\n\n"
        "Then re-analyse this transcript with the ⚡ button.\n\n"
        "Ollama runs 100% locally — no API costs, no internet required."
    )


def generate_coaching(
    transcript_text: str,
    dimension_scores: dict,
    overall_score: float,
    longitudinal: dict,
    philosophers: list[dict],
    model: str = _DEFAULT_MODEL,
) -> str:
    """
    Generate the full RPG coaching output for a transcript.

    Args:
        transcript_text : Raw transcript content.
        dimension_scores: Dict of 8 dimension keys → scores (1-5).
        overall_score   : Mean of dimension scores.
        longitudinal    : Output of scoring_engine.compute_longitudinal().
        philosophers    : Output of philosophy_loader.load_philosophies().
        model           : Ollama model name.

    Returns:
        Formatted coaching markdown string.
        Falls back to error message if Ollama is unavailable.
    """
    try:
        import ollama  # type: ignore
    except ImportError:
        return get_ollama_install_instructions()

    level  = longitudinal.get("level",  "ADEPT")
    trend  = longitudinal.get("trend",  "■ Stable")
    phase  = longitudinal.get("phase",  "Baseline")
    delta  = longitudinal.get("delta",  0.0)
    moving = longitudinal.get("moving_average", overall_score)

    # Truncate transcript if very long
    excerpt = transcript_text[:_MAX_TRANSCRIPT_CHARS]
    if len(transcript_text) > _MAX_TRANSCRIPT_CHARS:
        excerpt += "\n[... transcript truncated for analysis ...]"

    # Format dimension scores for prompt
    scores_text = "\n".join(
        f"  {k.replace('_', ' ').title()}: {v}/5"
        for k, v in dimension_scores.items()
    )

    # Format philosopher profiles
    philosopher_profiles = _format_philosopher_profiles(philosophers)
    philosopher_names    = [p["name"] for p in philosophers]

    # Build the full prompt
    prompt = _build_prompt(
        excerpt, scores_text, overall_score, philosopher_profiles,
        philosopher_names, level, trend, phase, delta, moving,
    )

    # Call Ollama
    try:
        response = ollama.chat(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            options={"temperature": 0.7, "num_predict": 800},
        )
        raw_content = response["message"]["content"].strip()
    except Exception as e:
        warnings.warn(f"Ollama coaching call failed: {e}", UserWarning)
        return _build_fallback_output(level, overall_score, trend, str(e))

    # Parse the JSON response and assemble the final formatted output
    return _assemble_coaching_output(
        raw_content, level, overall_score, trend, philosophers,
    )


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _format_philosopher_profiles(philosophers: list[dict]) -> str:
    """Format philosopher profiles for the prompt."""
    if not philosophers:
        return "No philosopher profiles loaded."

    sections = []
    for p in philosophers:
        # Truncate content to keep prompt manageable (first 1500 chars)
        content_excerpt = p["content"][:1500]
        if len(p["content"]) > 1500:
            content_excerpt += "\n[... truncated ...]"

        sections.append(
            f"--- {p['emoji']} {p['label']}: {p['name']} ---\n"
            f"Role framing: {p['framing']}\n\n"
            f"{content_excerpt}\n"
        )
    return "\n\n".join(sections)


def _build_prompt(
    transcript: str,
    scores_text: str,
    overall_score: float,
    philosopher_profiles: str,
    philosopher_names: list[str],
    level: str,
    trend: str,
    phase: str,
    delta: float,
    moving_avg: float,
) -> str:
    """Construct the coaching prompt sent to Ollama."""

    philosopher_json_spec = ""
    if philosopher_names:
        philosopher_json_spec = (
            '"philosopher_critiques": {\n'
            + ",\n".join(
                f'  "{name}": {{"critique": "<2-3 sentence critique from their lens>"}}'
                for name in philosopher_names
            )
            + "\n}"
        )
    else:
        philosopher_json_spec = '"philosopher_critiques": {}'

    delta_str = f"+{delta:.2f}" if delta >= 0 else f"{delta:.2f}"

    return f"""You are a sharp, no-nonsense cognitive performance coach generating an RPG-style session review.

PHILOSOPHER MENTORS (use their specific lens for critique):
{philosopher_profiles}

─────────────────────────────
TRANSCRIPT (this session):
─────────────────────────────
{transcript}

─────────────────────────────
COGNITIVE DIMENSION SCORES (1=fixed mindset, 5=growth mindset):
{scores_text}
OVERALL SCORE: {overall_score}/5
DELTA FROM LAST: {delta_str}
MOVING AVERAGE: {moving_avg}/5
PHASE: {phase}
─────────────────────────────

Generate a coaching review. Be direct, specific, and grounded in what was ACTUALLY said in the transcript. No generic filler.

Respond ONLY with valid JSON in this exact structure:
{{
  "core_summary": "<3-5 sentences identifying the dominant cognitive pattern this session. Be specific — quote or reference actual content.>",
  "weaknesses": [
    "<specific weakness 1 grounded in transcript>",
    "<specific weakness 2>",
    "<specific weakness 3>",
    "<specific weakness 4 (optional, omit if fewer than 4 genuine weaknesses)>"
  ],
  "strategic_adjustments": "<2-3 specific behavioral shifts. Not generic advice — tailored to what was said.>",
  "next_rep_challenge": "<Single concrete behavioral commitment for the next session. One sentence, action-oriented.>",
  {philosopher_json_spec}
}}

Rules:
- Weaknesses array: 2-4 items only
- All fields must be present
- No markdown, no preamble, ONLY the JSON object
- Max ~400 words total across all text fields"""


def _assemble_coaching_output(
    raw_content: str,
    level: str,
    overall_score: float,
    trend: str,
    philosophers: list[dict],
) -> str:
    """
    Parse LLM JSON response and assemble the final RPG-formatted coaching string.
    Falls back gracefully if JSON parsing fails.
    """
    # Try to parse JSON
    parsed = _extract_json(raw_content)

    if parsed is None:
        # Fallback: return raw content wrapped in minimal formatting
        return (
            f"══════════════════════════\n"
            f"🎮 PERFORMANCE REVIEW\n"
            f"══════════════════════════\n\n"
            f"LEVEL: {level}\n"
            f"SCORE: {overall_score} / 5\n"
            f"TREND: {trend}\n\n"
            f"{raw_content}"
        )

    core_summary         = parsed.get("core_summary", "").strip()
    weaknesses           = parsed.get("weaknesses", [])
    strategic_adj        = parsed.get("strategic_adjustments", "").strip()
    next_rep             = parsed.get("next_rep_challenge", "").strip()
    philosopher_critiques = parsed.get("philosopher_critiques", {})

    # Build output sections
    lines = [
        "══════════════════════════",
        "🎮 PERFORMANCE REVIEW",
        "══════════════════════════",
        "",
        f"LEVEL: {level}",
        f"SCORE: {overall_score} / 5",
        f"TREND: {trend}",
        "",
        "🧠 CORE SUMMARY",
        core_summary,
        "",
        "⚔ WEAKNESS DETECTED",
    ]

    for w in weaknesses[:4]:
        lines.append(f"• {w.strip()}")

    lines += [
        "",
        "🛠 STRATEGIC ADJUSTMENTS",
        strategic_adj,
        "",
        "🎯 NEXT REP CHALLENGE",
        next_rep,
        "",
        "══════════════════════════",
    ]

    # Per-philosopher mini sections
    for p in philosophers:
        critique_data = philosopher_critiques.get(p["name"], {})
        critique = (
            critique_data.get("critique", "").strip()
            if isinstance(critique_data, dict)
            else str(critique_data).strip()
        )
        if critique:
            lines += [
                "",
                f"──────── {p['emoji']} {p['label']}: {p['name']} ────────",
                critique,
            ]

    return "\n".join(lines)


def _extract_json(text: str) -> Optional[dict]:
    """
    Extract and parse JSON from LLM response text.
    Handles cases where the model wraps JSON in code fences or adds preamble.
    """
    # Strip markdown code fences if present
    text = text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        text = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])

    # Try direct parse
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Try to find the JSON object within the text
    start = text.find("{")
    end   = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        try:
            return json.loads(text[start:end + 1])
        except json.JSONDecodeError:
            pass

    return None


def _build_fallback_output(level: str, score: float, trend: str, error: str) -> str:
    """Minimal output when Ollama call fails."""
    return (
        f"══════════════════════════\n"
        f"🎮 PERFORMANCE REVIEW\n"
        f"══════════════════════════\n\n"
        f"LEVEL: {level}\n"
        f"SCORE: {score} / 5\n"
        f"TREND: {trend}\n\n"
        f"🧠 Analysis pending.\n\n"
        f"Could not reach Ollama for narrative generation.\n"
        f"Scores above are computed from linguistic markers.\n\n"
        f"Error: {error[:200]}"
    )
