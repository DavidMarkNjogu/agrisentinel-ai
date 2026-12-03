"""Sentinel-2 L2A index maths, cloud masking and farm-level aggregation."""
from __future__ import annotations
from typing import Optional, Sequence
import numpy as np

# SCL (Scene Classification Layer) classes treated as UNUSABLE:
# 0 no data, 1 saturated/defective, 3 cloud shadow, 8 cloud medium prob,
# 9 cloud high prob, 10 thin cirrus, 11 snow/ice
BAD_SCL = (0, 1, 3, 8, 9, 10, 11)


def to_reflectance(dn: np.ndarray, scale: float = 1e-4, offset: float = 0.0) -> np.ndarray:
    """DN -> surface reflectance. Read scale/offset from the STAC item's
    raster metadata: newer processing baselines use offset=-0.1."""
    return dn.astype("float64") * scale + offset


def ndvi(red: np.ndarray, nir: np.ndarray) -> np.ndarray:
    num, den = nir - red, nir + red
    out = np.full(den.shape, np.nan)
    ok = np.abs(den) > 1e-9
    out[ok] = num[ok] / den[ok]
    return out


def evi(blue: np.ndarray, red: np.ndarray, nir: np.ndarray) -> np.ndarray:
    den = nir + 6.0 * red - 7.5 * blue + 1.0
    out = np.full(den.shape, np.nan)
    ok = np.abs(den) > 1e-9
    out[ok] = 2.5 * (nir[ok] - red[ok]) / den[ok]
    return out


def valid_mask(scl: np.ndarray) -> np.ndarray:
    return ~np.isin(scl, BAD_SCL)


def zonal_mean(index: np.ndarray, valid: np.ndarray, farm: np.ndarray,
               min_valid_fraction: float = 0.5) -> Optional[float]:
    """Mean index inside the farm over valid, finite pixels.
    Returns None (not 0!) if too few usable pixels: honest 'no observation'."""
    inside = farm.astype(bool)
    n_inside = int(inside.sum())
    if n_inside == 0:
        return None
    use = inside & valid & np.isfinite(index)
    if use.sum() / n_inside < min_valid_fraction:
        return None
    return float(index[use].mean())


def zscore_vs_baseline(value: Optional[float], baseline: Sequence[float],
                       min_samples: int = 5) -> Optional[float]:
    """z-score of today's value against same-stage historical values."""
    if value is None or len(baseline) < min_samples:
        return None
    arr = np.asarray(baseline, dtype=float)
    sd = arr.std(ddof=1)
    if sd < 1e-6:
        return None
    return float((value - arr.mean()) / sd)
