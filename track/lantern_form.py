"""lantern_form.py: the shape of the standard red lantern, shared by paint_lantern.py and lantern.py (units of the small lantern; lantern.py multiplies them by BIG)."""
import numpy as np
R, CAP, H, RIBS = 10., 4.4, 8., 24          # widest radius, radius where the gold band sits, half height of the whole ball, wires
P0 = float(np.arcsin((CAP / R) ** (1 / .85))); EDGE = H * float(np.cos(P0))          # the silk ends at +-EDGE
def outline(q):
    """radius and height of the silk at q = 0 (upper band) .. 1 (lower band)"""
    f = P0 + (np.pi - 2 * P0) * np.asarray(q, float); return R * np.sin(f) ** .85, H * np.cos(f)
def along(n=2001): r, z = outline(np.linspace(0, 1, n)); return np.r_[0, np.cumsum(np.hypot(np.diff(r), np.diff(z)))]          # way along the silk from the upper band
LONG = float(along()[-1])
