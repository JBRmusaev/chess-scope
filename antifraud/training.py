"""Player-group split, calibration and simulated intervention benchmark."""
import json
from pathlib import Path
import joblib
import numpy as np
from sklearn.model_selection import GroupShuffleSplit
from sklearn.metrics import roc_auc_score, average_precision_score
from .features import extract
from .model import fit_model, score_model


def split_rows(rows):
    players = [r["context"]["player"].casefold() for r in rows]
    train_cal, test = next(GroupShuffleSplit(n_splits=1, test_size=.2, random_state=42).split(rows, groups=players))
    tr, ca = next(GroupShuffleSplit(n_splits=1, test_size=.25, random_state=43).split(
        train_cal, groups=[players[i] for i in train_cal]))
    return ([rows[i] for i in train_cal[tr]], [rows[i] for i in train_cal[ca]], [rows[i] for i in test])


def simulate(moves, fraction, rng):
    """Counterfactual feature-level intervention; not a legal replayed game."""
    rows = [dict(m) for m in moves]
    for i in rng.choice(len(rows), size=round(len(rows) * fraction), replace=False):
        rows[i].update(top1=True, top3=True, loss_cp=0)
    return extract(rows)


def evaluate(model, test):
    if not test:
        raise ValueError("Empty held-out set")
    rng = np.random.default_rng(42)
    normal = [score_model(model, r["features"], r["context"])["score"] for r in test]
    result = {"held_out_games": len(test), "reference_alert_rate_at_80": float(np.mean(np.asarray(normal) >= 80)),
              "reference_mean_score": float(np.mean(normal)), "simulated": {}}
    for fraction in [.25, .50, .75, 1.0]:
        assisted = [score_model(model, simulate(r["moves"], fraction, rng), r["context"])["score"] for r in test]
        labels = [0] * len(normal) + [1] * len(assisted)
        scores = normal + assisted
        result["simulated"][str(fraction)] = {
            "roc_auc": float(roc_auc_score(labels, scores)),
            "average_precision": float(average_precision_score(labels, scores)),
            "alert_rate_at_80": float(np.mean(np.asarray(assisted) >= 80)),
            "mean_score": float(np.mean(assisted))}
    return result


def train(input_path, model_path, report_path):
    with open(input_path, encoding="utf-8") as handle:
        rows = [json.loads(line) for line in handle if line.strip()]
    train_set, calibration, test = split_rows(rows)
    model = fit_model(train_set, calibration)
    if any(r["engine_config"] != model["engine_config"] for r in test):
        raise ValueError("Incompatible test engine configuration")
    report = evaluate(model, test)
    report.update(train_games=len(train_set), calibration_games=len(calibration),
                  cohorts=len(model["groups"]), engine_config=model["engine_config"],
                  caveat="Unverified reference games and feature-level simulated assistance; not real cheating labels.")
    model_path, report_path = Path(model_path), Path(report_path)
    model_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, model_path)
    report_path.write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")
    return report
