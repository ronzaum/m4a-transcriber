"""
Coaching Charts — retro pixel-style Canvas widgets.

All charts drawn directly on tkinter Canvas (no matplotlib, no lag).
Consistent with app's retro aesthetic: dark backgrounds, pixel borders,
gold/cyan/pink accent colors, Press Start 2P font where available.

Charts rendered:
  1. Radar chart     — 8-dimension spider graph (current session)
  2. Moving avg line — overall score over time (last 10 transcripts)
  3. Volatility bar  — emotional stability indicator
  4. Slope indicator — ▲ Accelerating / ■ Flat / ▼ Declining
"""

import math
import tkinter as tk
from typing import Optional


# ---------------------------------------------------------------------------
# Color constants (match app.py palette)
# ---------------------------------------------------------------------------

_BG        = "#0D0D12"
_PANEL     = "#13131A"
_CARD      = "#1C1C28"
_GOLD      = "#FFD700"
_CYAN      = "#00E5FF"
_PINK      = "#FF69B4"
_GREEN     = "#39FF14"
_RED       = "#EE4444"
_TEXT      = "#F0F0F0"
_MUTED     = "#66667A"
_BORDER    = "#2A2A3C"
_GRID      = "#1E1E2E"   # Subtle chart grid lines


class CoachingCharts(tk.Frame):
    """
    A tkinter Frame containing all four coaching charts on a single Canvas.

    Layout (total: 660 × 240):
    ┌────────────────────────────────────────────────────────────────────┐
    │  Radar Chart (220px)  │  Line Chart (230px)  │  Stats Panel (210px)│
    └────────────────────────────────────────────────────────────────────┘

    Usage:
        charts = CoachingCharts(parent, font_name="Press Start 2P")
        charts.pack(fill="x")
        charts.update_data(dimension_scores, historical_scores, longitudinal)
    """

    WIDTH  = 660
    HEIGHT = 250

    # Section x-boundaries
    RADAR_X1,  RADAR_X2  = 0,   225
    LINE_X1,   LINE_X2   = 225, 450
    STATS_X1,  STATS_X2  = 450, 660

    def __init__(self, parent, font_name: str = "Courier", **kwargs):
        super().__init__(parent, bg=_BG, **kwargs)
        self._font = font_name

        self._canvas = tk.Canvas(
            self,
            width=self.WIDTH,
            height=self.HEIGHT,
            bg=_PANEL,
            highlightthickness=2,
            highlightbackground=_GOLD,
        )
        self._canvas.pack(fill="both", expand=True)

        # Draw empty placeholder state immediately
        self._draw_empty_state()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def update_data(
        self,
        dimension_scores: dict,
        historical_scores: list[float],
        longitudinal: dict,
    ) -> None:
        """
        Redraw all charts with new data.

        Args:
            dimension_scores : dict of dimension key → score (1-5)
            historical_scores: list of past overall scores (newest last)
            longitudinal     : dict from scoring_engine.compute_longitudinal()
        """
        self._canvas.delete("all")
        self._draw_section_dividers()
        self._draw_radar(dimension_scores)
        self._draw_line_chart(historical_scores, longitudinal.get("moving_average", 3.0))
        self._draw_stats_panel(longitudinal)

    def show_no_data(self) -> None:
        """Show empty / no-data placeholder state."""
        self._canvas.delete("all")
        self._draw_empty_state()

    # ------------------------------------------------------------------
    # Section dividers
    # ------------------------------------------------------------------

    def _draw_section_dividers(self) -> None:
        """Draw subtle vertical pixel dividers between chart sections."""
        for x in (self.RADAR_X2, self.LINE_X2):
            self._canvas.create_line(x, 8, x, self.HEIGHT - 8, fill=_BORDER, width=1)

    # ------------------------------------------------------------------
    # 1. Radar chart
    # ------------------------------------------------------------------

    def _draw_radar(self, scores: dict) -> None:
        """
        Draw 8-axis spider chart.
        Center: (112, 125)   Max radius: 78px   1 unit = 15.6px
        """
        from analysis.scoring_engine import DIMENSION_LABELS  # avoid circular at module level

        cx, cy   = 112, 128
        max_r    = 76
        n_axes   = 8
        keys     = list(DIMENSION_LABELS.keys())
        labels   = list(DIMENSION_LABELS.values())

        # Section title
        self._pixel_text(self.RADAR_X1 + 8, 10, "MINDSET MAP", _GOLD, size=6, anchor="nw")

        # Draw ring guides (1-5 scale)
        for ring in range(1, 6):
            r = (ring / 5.0) * max_r
            pts = self._polygon_points(cx, cy, r, n_axes)
            flat = [c for pt in pts for c in pt]
            color = _GRID if ring < 5 else _BORDER
            self._canvas.create_polygon(flat, outline=color, fill="", width=1)

        # Draw axes + labels
        for i, label in enumerate(labels):
            angle = math.radians(i * 360 / n_axes - 90)
            x_end = cx + max_r * math.cos(angle)
            y_end = cy + max_r * math.sin(angle)
            self._canvas.create_line(cx, cy, x_end, y_end, fill=_BORDER, width=1)

            # Label position — slightly beyond the axis endpoint
            lx = cx + (max_r + 14) * math.cos(angle)
            ly = cy + (max_r + 14) * math.sin(angle)

            # Split multi-line labels at \n
            lines = label.split("\n")
            line_h = 9
            for j, ln in enumerate(lines):
                offset_y = j * line_h - (len(lines) - 1) * line_h / 2
                self._pixel_text(lx, ly + offset_y, ln, _MUTED, size=5, anchor="center")

        # Draw score polygon
        if scores:
            score_vals = [scores.get(k, 3.0) for k in keys]
            pts = []
            for i, val in enumerate(score_vals):
                angle = math.radians(i * 360 / n_axes - 90)
                r = (val / 5.0) * max_r
                pts.append((cx + r * math.cos(angle), cy + r * math.sin(angle)))

            flat = [c for pt in pts for c in pt]
            # Filled polygon (low opacity via stipple pattern)
            self._canvas.create_polygon(flat, fill=_CYAN, outline=_CYAN, width=2, stipple="gray25")
            # Outline
            self._canvas.create_polygon(flat, outline=_CYAN, fill="", width=2)

            # Score dots at each axis
            for px, py in pts:
                self._canvas.create_rectangle(px - 3, py - 3, px + 3, py + 3,
                                              fill=_GOLD, outline=_GOLD)

    # ------------------------------------------------------------------
    # 2. Moving average line chart
    # ------------------------------------------------------------------

    def _draw_line_chart(self, historical: list[float], moving_avg: float) -> None:
        """
        Draw last-10 overall scores as a pixel polyline.
        Chart area: x [LINE_X1+15 … LINE_X2-10], y [30 … HEIGHT-30]
        """
        x0 = self.LINE_X1 + 18
        x1 = self.LINE_X2 - 10
        y0 = 28    # top (score=5.0)
        y1 = self.HEIGHT - 28  # bottom (score=1.0)
        chart_w = x1 - x0
        chart_h = y1 - y0

        # Section title
        self._pixel_text(self.LINE_X1 + 8, 10, "SCORE HISTORY", _GOLD, size=6, anchor="nw")

        # Y-axis grid lines at 1, 2, 3, 4, 5
        for score in (1, 2, 3, 4, 5):
            gy = y1 - (score - 1) / 4.0 * chart_h
            self._canvas.create_line(x0, gy, x1, gy, fill=_GRID, width=1, dash=(2, 4))
            self._pixel_text(x0 - 4, gy, str(score), _MUTED, size=5, anchor="e")

        # Draw moving average horizontal reference line
        avg_y = y1 - (moving_avg - 1) / 4.0 * chart_h
        self._canvas.create_line(x0, avg_y, x1, avg_y,
                                  fill=_PINK, width=1, dash=(3, 3))

        # Need at least 2 points for a line
        series = (historical or [])[-10:]
        if len(series) < 2:
            msg = "Not enough data" if len(series) < 1 else "1 session"
            self._pixel_text((x0 + x1) // 2, (y0 + y1) // 2, msg, _MUTED, size=6, anchor="center")
            return

        # Map scores to canvas coordinates
        n = len(series)
        step = chart_w / (n - 1) if n > 1 else chart_w

        def to_canvas(idx: int, score: float):
            px = x0 + idx * step
            py = y1 - (score - 1) / 4.0 * chart_h
            return px, py

        # Draw polyline
        coords = [to_canvas(i, s) for i, s in enumerate(series)]
        flat   = [c for pt in coords for c in pt]
        self._canvas.create_line(flat, fill=_CYAN, width=2)

        # Draw pixel dots at each point
        for px, py in coords:
            self._canvas.create_rectangle(px - 3, py - 3, px + 3, py + 3,
                                          fill=_GOLD, outline=_GOLD)

        # X-axis label (session numbers)
        self._pixel_text(x0, y1 + 6, "1", _MUTED, size=5, anchor="center")
        self._pixel_text(x1, y1 + 6, str(n), _MUTED, size=5, anchor="center")

    # ------------------------------------------------------------------
    # 3 & 4. Stats panel (volatility bar + slope + level)
    # ------------------------------------------------------------------

    def _draw_stats_panel(self, longitudinal: dict) -> None:
        """
        Right panel: volatility bar + slope indicator + key stats text.
        """
        x0    = self.STATS_X1 + 14
        x1    = self.STATS_X2 - 14
        bar_w = x1 - x0

        level  = longitudinal.get("level",  "—")
        trend  = longitudinal.get("trend",  "■ Stable")
        phase  = longitudinal.get("phase",  "—")
        vol    = float(longitudinal.get("volatility",  0.0))
        delta  = longitudinal.get("delta",  0.0)
        moving = longitudinal.get("moving_average", 3.0)

        # Section title
        self._pixel_text(self.STATS_X1 + 8, 10, "STATS", _GOLD, size=6, anchor="nw")

        # Level
        self._pixel_text(x0, 30, "LEVEL", _MUTED, size=5, anchor="nw")
        self._pixel_text(x0, 43, level,   _CYAN,  size=7, anchor="nw")

        # Trend / Slope
        trend_color = _GREEN if "▲" in trend else (_RED if "▼" in trend else _MUTED)
        self._pixel_text(x0, 68, "TREND", _MUTED, size=5, anchor="nw")
        self._pixel_text(x0, 81, trend,   trend_color, size=6, anchor="nw")

        # Moving average score
        self._pixel_text(x0, 106, "AVG SCORE", _MUTED, size=5, anchor="nw")
        self._pixel_text(x0, 119, f"{moving:.1f} / 5", _TEXT, size=6, anchor="nw")

        # Phase
        self._pixel_text(x0, 144, "PHASE", _MUTED, size=5, anchor="nw")
        self._pixel_text(x0, 157, phase,   _GOLD,  size=6, anchor="nw")

        # Volatility bar
        self._pixel_text(x0, 182, "VOLATILITY", _MUTED, size=5, anchor="nw")

        bar_y  = 198
        bar_h  = 12
        # Volatility typically 0-1.5; map to 0-bar_w
        vol_clamped = min(vol / 1.5, 1.0)
        fill_w  = int(vol_clamped * bar_w)

        # Bar background
        self._canvas.create_rectangle(x0, bar_y, x1, bar_y + bar_h,
                                      fill=_BORDER, outline=_GOLD, width=1)
        # Bar fill (green → red based on volatility)
        if fill_w > 0:
            fill_color = _RED if vol_clamped > 0.6 else (_GOLD if vol_clamped > 0.3 else _GREEN)
            self._canvas.create_rectangle(x0, bar_y, x0 + fill_w, bar_y + bar_h,
                                          fill=fill_color, outline="")

        self._pixel_text(x0, bar_y + bar_h + 6, f"{vol:.3f}", _MUTED, size=5, anchor="nw")

    # ------------------------------------------------------------------
    # Empty / placeholder state
    # ------------------------------------------------------------------

    def _draw_empty_state(self) -> None:
        """Draw placeholder when no data is available."""
        self._canvas.create_rectangle(
            0, 0, self.WIDTH, self.HEIGHT,
            fill=_PANEL, outline=_GOLD, width=2,
        )
        self._pixel_text(
            self.WIDTH // 2, self.HEIGHT // 2 - 12,
            "NO ANALYSIS DATA",
            _MUTED, size=8, anchor="center",
        )
        self._pixel_text(
            self.WIDTH // 2, self.HEIGHT // 2 + 8,
            "Enable coaching mode and analyse",
            _BORDER, size=6, anchor="center",
        )

    # ------------------------------------------------------------------
    # Drawing helpers
    # ------------------------------------------------------------------

    def _polygon_points(
        self, cx: float, cy: float, r: float, n: int
    ) -> list[tuple[float, float]]:
        """Return N evenly-spaced polygon vertex coordinates on a circle."""
        pts = []
        for i in range(n):
            angle = math.radians(i * 360 / n - 90)
            pts.append((cx + r * math.cos(angle), cy + r * math.sin(angle)))
        return pts

    def _pixel_text(
        self,
        x: float, y: float,
        text: str,
        color: str,
        size: int = 7,
        anchor: str = "nw",
    ) -> None:
        """Draw text using the retro font (falls back to Courier)."""
        self._canvas.create_text(
            x, y,
            text=text,
            fill=color,
            font=(self._font, size),
            anchor=anchor,
        )
