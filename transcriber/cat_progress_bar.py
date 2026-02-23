"""
Retro Nyan Cat-style progress bar: squiggly rainbow bar with outlines,
blocky pixel cat (pink & grey), and white/yellow sparkles.
"""

import tkinter as tk
import math
import random


# Rainbow stripe colors (Nyan Cat trail style) + black outlines
RAINBOW_COLORS = [
    "#FF0000",  # red
    "#FF8800",  # orange
    "#FFFF00",  # yellow
    "#00CC00",  # green
    "#0066FF",  # blue
    "#8800FF",  # purple
]
OUTLINE_COLOR = "#000000"
STRIPE_OUTLINE_WIDTH = 1
BAR_OUTLINE_WIDTH = 2

# Cat colors - Nyan Cat style
CAT_PINK = "#FF69B4"      # face, ears
CAT_GREY = "#808080"      # body
CAT_OUTLINE = "#000000"


class CatProgressBar(tk.Canvas):
    """Animated progress bar with squiggly rainbow, pixel cat, and sparkles."""

    def __init__(self, parent, width=600, height=40, **kwargs):
        super().__init__(parent, width=width, height=height, highlightthickness=0, **kwargs)

        self.width = width
        self.height = height
        self._running = False
        self._cat_position = 40
        self._cat_direction = 1
        self._sparkles = []
        self._animation_id = None
        self._rainbow_offset = 0

        # Sparkles: white and yellow only
        self.sparkle_colors = ["#FFFFFF", "#FFD700"]

        self._draw_background()

    def _draw_background(self):
        """Draw the squiggly rainbow bar with outer and per-segment outlines."""
        n = len(RAINBOW_COLORS)
        stripe_height = self.height / n
        amplitude = 4
        wavelength = 70
        k = 2 * math.pi / wavelength

        for i in range(n):
            points = []
            # Top edge (wavy)
            for x in range(0, self.width + 1, 8):
                y_top = i * stripe_height + amplitude * math.sin((x + self._rainbow_offset) * k)
                points.append((x, y_top))
            # Bottom edge (wavy), reverse order
            for x in range(self.width, -1, -8):
                y_bot = (i + 1) * stripe_height + amplitude * math.sin((x + self._rainbow_offset) * k)
                points.append((x, y_bot))
            flat = [c for p in points for c in p]
            self.create_polygon(flat, fill=RAINBOW_COLORS[i], outline=OUTLINE_COLOR, width=STRIPE_OUTLINE_WIDTH)

        # Outer border
        self.create_rectangle(0, 0, self.width, self.height, fill="", outline=OUTLINE_COLOR, width=BAR_OUTLINE_WIDTH)

    def _draw_cat(self, x):
        """Draw a blocky pixel-style cat: pink face/ears, grey body, black outlines."""
        cat_width = 28
        cat_height = 24
        y = self.height // 2

        # Body (grey rectangle, blocky)
        body_left = x - cat_width // 2
        body_top = y - cat_height // 3
        body_right = x + cat_width // 2
        body_bottom = y + cat_height // 3
        self.create_rectangle(body_left, body_top, body_right, body_bottom,
                              fill=CAT_GREY, outline=CAT_OUTLINE, width=2)

        # Head (pink block above body)
        head_size = 18
        head_left = x - head_size // 2
        head_top = y - cat_height // 3 - head_size
        head_right = x + head_size // 2
        head_bottom = y - cat_height // 3
        self.create_rectangle(head_left, head_top, head_right, head_bottom,
                              fill=CAT_PINK, outline=CAT_OUTLINE, width=2)

        # Ears (pink triangles, angular)
        ear_w = 8
        ear_h = 10
        # Left ear
        self.create_polygon(
            head_left, head_bottom,
            head_left - 2, head_top,
            head_left + ear_w, head_bottom,
            fill=CAT_PINK, outline=CAT_OUTLINE, width=2
        )
        # Right ear
        self.create_polygon(
            head_right - ear_w, head_bottom,
            head_right + 2, head_top,
            head_right, head_bottom,
            fill=CAT_PINK, outline=CAT_OUTLINE, width=2
        )

        # Eyes (white blocks with black outline)
        eye_w = 5
        eye_h = 4
        self.create_rectangle(x - 8, y - 8, x - 8 + eye_w, y - 8 + eye_h,
                              fill="#FFFFFF", outline=CAT_OUTLINE, width=1)
        self.create_rectangle(x + 3, y - 8, x + 3 + eye_w, y - 8 + eye_h,
                              fill="#FFFFFF", outline=CAT_OUTLINE, width=1)

        # Nose (pink triangle)
        self.create_polygon(x - 2, y + 1, x + 2, y + 1, x, y + 5,
                            fill=CAT_PINK, outline=CAT_OUTLINE, width=1)

    def _draw_sparkles(self):
        """Draw sparkle effects (white and yellow)."""
        for sparkle in self._sparkles:
            x, y, size, color, angle = sparkle
            for i in range(4):
                rad = math.radians(angle + i * 90)
                x1 = x + math.cos(rad) * size
                y1 = y + math.sin(rad) * size
                x2 = x - math.cos(rad) * size * 0.5
                y2 = y - math.sin(rad) * size * 0.5
                self.create_line(x, y, x1, y1, fill=color, width=2)
                self.create_line(x, y, x2, y2, fill=color, width=1)
            self.create_oval(x - 2, y - 2, x + 2, y + 2, fill=color, outline=CAT_OUTLINE, width=1)

    def _animate(self):
        """Animation loop: scrolling rainbow, bouncing cat, sparkles."""
        if not self._running:
            return

        self.delete("all")
        self._draw_background()

        # Scroll rainbow (Nyan Cat trail)
        self._rainbow_offset += 3

        # Cat position (bouncing)
        speed = 3
        self._cat_position += speed * self._cat_direction
        if self._cat_position >= self.width - 40:
            self._cat_position = self.width - 40
            self._cat_direction = -1
        elif self._cat_position <= 40:
            self._cat_position = 40
            self._cat_direction = 1

        self._draw_cat(self._cat_position)

        # Sparkles (white and yellow)
        if random.random() < 0.3:
            sparkle_x = random.randint(20, self.width - 20)
            sparkle_y = random.randint(5, self.height - 5)
            sparkle_size = random.randint(3, 8)
            sparkle_color = random.choice(self.sparkle_colors)
            sparkle_angle = random.randint(0, 360)
            self._sparkles.append([sparkle_x, sparkle_y, sparkle_size, sparkle_color, sparkle_angle])

        self._sparkles = [
            [sx, sy, size, color, (angle + 15) % 360]
            for sx, sy, size, color, angle in self._sparkles
            if random.random() > 0.1
        ]
        self._draw_sparkles()

        self._animation_id = self.after(50, self._animate)

    def start(self):
        """Start the animation."""
        if not self._running:
            self._running = True
            self._cat_position = 40
            self._cat_direction = 1
            self._rainbow_offset = 0
            self._sparkles = []
            self._animate()

    def stop(self):
        """Stop the animation."""
        self._running = False
        if self._animation_id:
            self.after_cancel(self._animation_id)
            self._animation_id = None
        self.delete("all")
        self._draw_background()
