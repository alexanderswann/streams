"""Small geometry helpers with no area settings (no config import), so tests can load them alone."""
import numpy as np, shapely


def xy_points(xy):
    """Points from a sequence of (x, y) pairs, as a shapely array of shape (n,): n = 0 too. shapely.points() of an
    empty list reads its shape (0,) as a pair with no ordinates and stops ("The ordinate (last) dimension should be 2
    or 3, got 0": w_nc's 06_map on the laptop, 2026-12-02, where every box's buried_reaches.gpkg was empty), so a map
    with nothing to draw through, or a box with no reach, stopped the step instead of drawing nothing."""
    return shapely.points(np.asarray(list(xy), dtype=float).reshape(-1, 2))
