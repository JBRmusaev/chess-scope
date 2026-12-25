"""Isolation Forest plus one-sided engine-agreement evidence.

The index is not a probability. Reference games are not verified clean.
"""
import numpy as np
from sklearn.ensemble import IsolationForest
from .features import FEATURES, SCHEMA_VERSION, vector, cohort


def percentile(values, x):
    a = np.asarray(values)
    return float((np.sum(a < x) + 0.5 * np.sum(a == x)) / len(a))


def fit_group(train, calibration):
    x = np.asarray([vector(r["features"]) for r in train])
    c = np.asarray([vector(r["features"]) for r in calibration])
    forest = IsolationForest(n_estimators=200, random_state=42, n_jobs=-1)
    forest.fit(x)
    return {"forest": forest, "anomaly": -forest.score_samples(c), "reference": c,
            "train_size": len(x), "calibration_size": len(c)}


def fit_model(train, calibration):
    if len(train) < 30 or len(calibration) < 15:
        raise ValueError("Need at least 30 training and 15 calibration games")
    configs = [r["engine_config"] for r in train + calibration]
    if any(c != configs[0] for c in configs):
        raise ValueError("Mixed engine configurations")
    groups = {}
    for key in {cohort(r["context"]) for r in train} - {None}:
        a = [r for r in train if cohort(r["context"]) == key]
        b = [r for r in calibration if cohort(r["context"]) == key]
        if len(a) >= 60 and len(b) >= 30:
            groups[key] = fit_group(a, b)
    return {"schema": SCHEMA_VERSION, "features": FEATURES, "engine_config": configs[0],
            "global": fit_group(train, calibration), "groups": groups}


def score_model(model, features, ctx):
    if model["schema"] != SCHEMA_VERSION or tuple(model["features"]) != FEATURES:
        raise ValueError("Incompatible model feature schema")
    key = cohort(ctx)
    matched = key in model["groups"]
    group = model["groups"][key] if matched else model["global"]
    x = np.asarray(vector(features))
    anomaly = percentile(group["anomaly"], -group["forest"].score_samples([x])[0])
    c = group["reference"]
    # High agreement and low loss are the direction associated with engine assistance.
    direction = (percentile(c[:, 0], x[0]) + percentile(-c[:, 2], -x[2])
                 + percentile(c[:, 5], x[5])) / 3
    return {"score": round(100 * min(anomaly, direction)), "method": "isolation_forest",
            "anomaly_percentile": round(100 * anomaly, 1),
            "engine_agreement_percentile": round(100 * direction, 1),
            "reference_games": group["calibration_size"],
            "cohort": list(key) if matched else "global_fallback"}


def score_heuristic(features):
    """Untrained evidence index for integration demos, not a validated ML result."""
    f = features
    quality = max(0.0, 1 - f["mean_loss_cp"] / 120)
    value = 100 * (0.50 * f["top1_rate"] + 0.30 * f["decisive_match_rate"] + 0.20 * quality)
    return {"score": round(value), "method": "untrained_heuristic", "cohort": None}
