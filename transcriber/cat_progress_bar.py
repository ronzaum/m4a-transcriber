"""
Refined Nyan Cat progress bar.

The rainbow is a left-to-right *fill* that grows as progress increases.
The pixel cat rides the leading edge of the fill.
The unfilled portion is a dark track — no waving, no bleed-through.
"""

import tkinter as tk
import random

# Rainbow stripe colours (top → bottom inside the track)
RAINBOW_COLORS = [
    "#FF2222",  # red
    "#FF8C00",  # orange
    "#FFD700",  # yellow
    "#00CC00",  # green
    "#0055FF",  # blue
    "#8800FF",  # purple
]

# Colours that match the dark app theme
TRACK_BG      = "#13131A"   # unfilled track background
TRACK_BORDER  = "#FFD700"   # gold border — ties into app accent
TRACK_BORDER_W = 2

CAT_PINK    = "#FF69B4"
CAT_GREY    = "#888899"
CAT_OUTLINE = "#000000"

SPARKLE_COLORS = ["#FFFFFF", "#FFD700"]


class CatProgressBar(tk.Canvas):
    """
    Animated progress bar with rainbow fill and Nyan Cat.

    Public API (unchanged from previous version so app.py needs no edits):
        start()               — begin free-bouncing indeterminate animation
        stop()                — stop and clear cleanly
        set_progress(pct)     — pin fill to 0.0–1.0 progress value
    """

    # Inner track geometry (pixels from canvas edge)
    _PAD_X = 6
    _PAD_Y = 8

    def __init__(self, parent, width: int = 600, height: int = 50,
                 app_bg: str = "#0D0D12", **kwargs):
        super().__init__(
            parent,
            width=width,
            height=height,
            highlightthickness=0,
            bg=app_bg,          # matches parent bg — eliminates bleed-through
            **kwargs,
        )
        self.bar_width = width
        self.bar_height = height

        # Track bounds (computed once)
        self._tx1 = self._PAD_X
        self._ty1 = self._PAD_Y
        self._tx2 = width - self._PAD_X
        self._ty2 = height - self._PAD_Y
        self._track_w = self._tx2 - self._tx1
        self._track_h = self._ty2 - self._ty1

        # Animation state
        self._running        = False
        self._progress_mode  = False    # True = fill pinned by set_progress()
        self._fill_px        = 0        # current fill width in pixels
        self._fill_dir       = 1        # bounce direction (+1 / -1)
        self._sparkles: list = []
        self._animation_id   = None

        self._draw_empty_track()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def start(self) -> None:
        """Start free-bouncing indeterminate animation."""
        if not self._running:
            self._running       = True
            self._progress_mode = False
            self._fill_px       = 0
            self._fill_dir      = 1
            self._sparkles      = []
            self._tick()

    def stop(self) -> None:
        """Stop animation and restore clean empty track (no artefacts)."""
        self._running = False
        if self._animation_id:
            self.after_cancel(self._animation_id)
            self._animation_id = None
        self._draw_empty_track()

    def set_progress(self, pct: float) -> None:
        """Pin fill to a fixed percentage (0.0 → 1.0). Switches to pinned mode."""
        self._progress_mode = True
        pct = max(0.0, min(1.0, pct))
        self._fill_px = int(self._track_w * pct)

    # ------------------------------------------------------------------
    # Animation loop
    # ------------------------------------------------------------------

    def _tick(self) -> None:
        if not self._running:
            return

        if not self._progress_mode:
            # Free-bounce: fill travels left ↔ right
            self._fill_px += 5 * self._fill_dir
            if self._fill_px >= self._track_w:
                self._fill_px = self._track_w
                self._fill_dir = -1
            elif self._fill_px <= 0:
                self._fill_px = 0
                self._fill_dir = 1

        self._render_frame()
        self._animation_id = self.after(50, self._tick)

    # ------------------------------------------------------------------
    # Rendering
    # ------------------------------------------------------------------

    def _draw_empty_track(self) -> None:
        """Render the dark empty track with gold border — used at rest."""
        self.delete("all")
        self.create_rectangle(
            self._tx1, self._ty1, self._tx2, self._ty2,
            fill=TRACK_BG, outline=TRACK_BORDER, width=TRACK_BORDER_W,
        )

    def _render_frame(self) -> None:
        """Full frame render: track → fill → sparkles → cat → border overlay."""
        self.delete("all")

        # 1. Dark track base
        self.create_rectangle(
            self._tx1, self._ty1, self._tx2, self._ty2,
            fill=TRACK_BG, outline="", width=0,
        )

        fill_right = self._tx1 + max(0, min(self._fill_px, self._track_w))

        if self._fill_px > 0:
            # 2. Rainbow fill — straight horizontal bands, clipped to fill region
            n = len(RAINBOW_COLORS)
            stripe_h = self._track_h / n

            for i, color in enumerate(RAINBOW_COLORS):
                y1 = self._ty1 + i * stripe_h
                y2 = self._ty1 + (i + 1) * stripe_h
                self.create_rectangle(
                    self._tx1, y1, fill_right, y2,
                    fill=color, outline="",
                )

            # 3. Sparkles (within the filled area)
            self._update_sparkles(fill_right)
            self._draw_sparkles()

            # 4. Pixel cat — sits at the leading edge of the fill
            self._draw_cat(fill_right)

        # 5. Border overlay — drawn last so it sits on top of fill/cat at edges
        self.create_rectangle(
            self._tx1, self._ty1, self._tx2, self._ty2,
            fill="", outline=TRACK_BORDER, width=TRACK_BORDER_W,
        )

    def _draw_cat(self, edge_x: int) -> None:
        """
        Draw a side-profile Nyan Cat at the leading edge.

        Layout (cat faces right):
          [grey pop-tart body] [pink face]  ← direction of travel →
                                ^-- right edge sits at edge_x + 3

        The grey body extends left into the rainbow fill; the pink face
        protrudes just past the edge into the dark track, matching the
        classic Nyan Cat reference look.
        """
        cy = (self._ty1 + self._ty2) // 2

        # --- Face (pink square, front of cat, at the leading edge) ---
        face_r = edge_x + 3
        face_l = edge_x - 13   # 16 px wide
        face_t = cy - 9
        face_b = cy + 7        # 16 px tall

        # --- Body (grey pop-tart, extends left behind face) ---
        body_r = face_l + 5    # slight overlap with face
        body_l = body_r - 18   # 18 px wide
        body_t = cy - 6
        body_b = cy + 7

        # Draw body first (behind face)
        self.create_rectangle(body_l, body_t, body_r, body_b,
                              fill=CAT_GREY, outline=CAT_OUTLINE, width=1)

        # Face on top
        self.create_rectangle(face_l, face_t, face_r, face_b,
                              fill=CAT_PINK, outline=CAT_OUTLINE, width=1)

        # --- Ears (two triangles above the face) ---
        ear_h = 7
        # Left ear
        self.create_polygon(
            face_l + 1, face_t,
            face_l + 6, face_t,
            face_l + 3, face_t - ear_h,
            fill=CAT_PINK, outline=CAT_OUTLINE, width=1,
        )
        # Right ear
        self.create_polygon(
            face_r - 6, face_t,
            face_r - 1, face_t,
            face_r - 3, face_t - ear_h,
            fill=CAT_PINK, outline=CAT_OUTLINE, width=1,
        )

        # --- Eyes (white squares with black pupils) ---
        ey = face_t + 5
        # Left eye
        self.create_rectangle(face_l + 2, ey, face_l + 5, ey + 4,
                              fill="#FFFFFF", outline=CAT_OUTLINE, width=1)
        self.create_rectangle(face_l + 3, ey + 1, face_l + 4, ey + 3,
                              fill="#000000", outline="")
        # Right eye
        self.create_rectangle(face_l + 8, ey, face_l + 11, ey + 4,
                              fill="#FFFFFF", outline=CAT_OUTLINE, width=1)
        self.create_rectangle(face_l + 9, ey + 1, face_l + 10, ey + 3,
                              fill="#000000", outline="")

        # --- Tiny nose ---
        nx = face_l + 6
        ny = face_t + 10
        self.create_polygon(nx, ny, nx + 3, ny, nx + 1, ny + 3,
                            fill="#CC3366", outline="")

        # --- Legs (two small pairs below body) ---
        leg_t = body_b
        leg_b = body_b + 5
        for lx in (body_l + 3, body_l + 9):
            self.create_rectangle(lx, leg_t, lx + 4, leg_b,
                                  fill=CAT_GREY, outline=CAT_OUTLINE, width=1)

    def _update_sparkles(self, max_x: int) -> None:
        """Spawn and age sparkles within the filled region."""
        # Spawn
        if random.random() < 0.25 and max_x > self._tx1 + 15:
            self._sparkles.append({
                "x":     random.randint(self._tx1 + 8, max_x - 8),
                "y":     random.randint(self._ty1 + 2, self._ty2 - 2),
                "size":  random.randint(2, 5),
                "color": random.choice(SPARKLE_COLORS),
                "life":  1.0,
            })

        # Age — remove faded sparkles
        for s in self._sparkles:
            s["life"] -= 0.15
        self._sparkles = [s for s in self._sparkles if s["life"] > 0.1]

    def _draw_sparkles(self) -> None:
        for s in self._sparkles:
            x, y, sz = s["x"], s["y"], int(s["size"] * s["life"]) + 1
            c = s["color"]
            # Simple 4-point cross/star
            self.create_line(x, y - sz, x, y + sz, fill=c, width=1)
            self.create_line(x - sz, y, x + sz, y, fill=c, width=1)
