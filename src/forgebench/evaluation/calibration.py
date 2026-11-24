"""Difficulty calibration: success rate of a calibration population -> difficulty band, with a confidence interval.

For each task, the trials of the calibration agents (configurable; never the oracle/nop baselines) with a valid
reward give k successes in n trials. The Wilson score interval at the configured confidence bounds the true
success rate. The task gets the band that contains the point estimate, and a status:

  confident     n >= min_samples and the whole interval lies inside that band
  provisional   n >= min_samples but the interval crosses a band boundary
  insufficient  n < min_samples (band shown for information only)

`samples_for(p, half_width)` says how many trials a target precision needs, to plan the next experiment.
"""

from __future__ import annotations

import math
from statistics import NormalDist


def z_for(confidence: float) -> float:
    return NormalDist().inv_cdf((1 + confidence) / 2)


def wilson(k: int, n: int, confidence: float = 0.95) -> tuple[float, float]:
    if n == 0:
        return (0.0, 1.0)
    z = z_for(confidence)
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, centre - half), min(1.0, centre + half))


def samples_for(p: float, half_width: float, confidence: float = 0.95) -> int:
    """Trials needed for a normal-approximation interval of +/- half_width around rate p (p=0.5 is worst case)."""
    z = z_for(confidence)
    p = min(max(p, 0.05), 0.95)          # avoid 0 at the extremes
    return math.ceil(z * z * p * (1 - p) / (half_width * half_width))


def band_for(rate: float, bands: list[dict]) -> str:
    for b in sorted(bands, key=lambda b: b["min"]):
        if b["min"] <= rate < b["max"] or (b["max"] == 1 and rate == 1):
            return b["name"]
    raise ValueError(f"no band for {rate}")


def bands_spanned(lo: float, hi: float, bands: list[dict]) -> list[str]:
    """Bands the interval [lo, hi] overlaps, hardest last."""
    return [b["name"] for b in sorted(bands, key=lambda b: -b["min"])
            if b["min"] <= hi and (lo < b["max"] or (b["max"] == 1 and lo == 1))]


def calibrate(trials: list[dict], population: list[str], bands: list[dict], confidence: float = 0.95,
              min_samples: int = 10) -> dict[str, dict]:
    """task name -> calibration record."""
    out: dict[str, dict] = {}
    tasks = sorted({t["task_name"] for t in trials})
    for task in tasks:
        rows = [t for t in trials if t["task_name"] == task and t["agent_id"] in population
                and t["outcome"] in ("pass", "fail")]
        n = len(rows)
        k = sum(1 for t in rows if t["outcome"] == "pass")
        per_agent = {}
        for a in population:
            ar = [t for t in rows if t["agent_id"] == a]
            if ar:
                per_agent[a] = {"n": len(ar), "k": sum(t["outcome"] == "pass" for t in ar),
                                "rate": round(sum(t["outcome"] == "pass" for t in ar) / len(ar), 4)}
        rec = {"task": task, "n": n, "k": k, "population": population, "per_agent": per_agent,
               "confidence": confidence, "min_samples": min_samples}
        if n == 0:
            rec.update(rate=None, ci=None, band=None, status="insufficient", spanned=[])
        else:
            rate = k / n
            lo, hi = wilson(k, n, confidence)
            band = band_for(rate, bands)
            b = next(x for x in bands if x["name"] == band)
            inside = lo >= b["min"] - 1e-12 and (hi <= b["max"] + 1e-12)
            status = "insufficient" if n < min_samples else ("confident" if inside else "provisional")
            rec.update(rate=round(rate, 4), ci=[round(lo, 4), round(hi, 4)], band=band, status=status,
                       spanned=bands_spanned(lo, hi, bands),
                       samples_for_0_1=samples_for(rate, 0.10, confidence))
        out[task] = rec
    return out
