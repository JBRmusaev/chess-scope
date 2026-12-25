"""Versioned game-level features; clock information is diagnostic only."""
import numpy as np

SCHEMA_VERSION = 1
MIN_MOVES = 8
FEATURES = ("top1_rate", "top3_rate", "mean_loss_cp", "median_loss_cp",
            "blunder_rate", "decisive_match_rate")


def extract(rows):
    if len(rows) < MIN_MOVES:
        return None
    losses = np.asarray([row["loss_cp"] for row in rows], dtype=float)
    decisive = [r for r in rows if r["gap_cp"] >= 50]
    # Shrink sparse decisive positions toward the general match rate.
    top1 = float(np.mean([r["top1"] for r in rows]))
    clocks = np.asarray([r["seconds"] for r in rows if r.get("seconds") is not None])
    return {"top1_rate": top1,
            "top3_rate": float(np.mean([r["top3"] for r in rows])),
            "mean_loss_cp": float(losses.mean()), "median_loss_cp": float(np.median(losses)),
            "blunder_rate": float(np.mean(losses >= 100)),
            "decisive_match_rate": float((sum(r["top1"] for r in decisive) + 3 * top1) / (len(decisive) + 3)),
            "analyzed_moves": len(rows), "decisive_moves": len(decisive),
            "clock_coverage": len(clocks) / len(rows),
            "median_move_seconds": float(np.median(clocks)) if len(clocks) else None,
            "clock_cv": float(clocks.std() / clocks.mean()) if len(clocks) >= 5 and clocks.mean() > 0 else None}


def vector(features):
    return [float(features[key]) for key in FEATURES]


def cohort(ctx):
    rating, speed = ctx.get("rating"), ctx.get("speed")
    if rating is None or speed == "unknown":
        return None
    return (rating // 400 * 400, speed)


def personal_comparison(features, history):
    """History must contain earlier games of the same player and engine config."""
    valid = [h for h in history if h is not None]
    if len(valid) < 10:
        return None
    result = {"reference_games": len(valid)}
    for key in FEATURES:
        values = [float(h[key]) for h in valid]
        med = float(np.median(values))
        result[key] = {"median": med, "difference": float(features[key] - med)}
    return result
