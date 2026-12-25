import shutil
from pathlib import Path
import numpy as np
import pytest
from antifraud.engine import parse_game, resolve_player
from antifraud.features import extract, personal_comparison
from antifraud.model import fit_model, score_model, score_heuristic, percentile
from antifraud.training import split_rows, simulate, evaluate
from antifraud.predict import AntiFraud


def moves(n=20, best=10):
    return [dict(ply=i*2+17, san="e4", played="e2e4", best="e2e4",
                 top1=i<best, top3=i<best+3, loss_cp=0 if i<best else 120,
                 gap_cp=80, seconds=None) for i in range(n)]


def rows(n=150):
    result = []
    for i in range(n):
        m = moves(best=2+i%14)
        result.append(dict(context={"player":f"user{i//2}", "rating":1700,"speed":"blitz"},
                           features=extract(m), moves=m, engine_config={"depth":12}))
    return result


def test_features():
    assert extract(moves(7)) is None
    f = extract(moves())
    assert f["top1_rate"] == .5
    assert f["mean_loss_cp"] == 60
    assert f["blunder_rate"] == .5
    assert f["clock_coverage"] == 0
    assert f["median_move_seconds"] is None
    assert personal_comparison(f, [f]*9) is None
    assert personal_comparison(f, [f]*10)["top1_rate"]["difference"] == 0


def test_model():
    train, cal, test = split_rows(rows())
    groups = lambda rs: {r["context"]["player"] for r in rs}
    assert not groups(train)&groups(cal)
    assert not groups(train)&groups(test)
    assert not groups(cal)&groups(test)
    model = fit_model(train, cal)
    f = extract(moves())
    assert 0 <= score_model(model, f, test[0]["context"])["score"] <= 100
    assert score_heuristic(f)["method"] == "untrained_heuristic"
    assert 0 <= evaluate(model, test)["simulated"]["1.0"]["roc_auc"] <= 1
    assert percentile([1, 2, 2, 3], 2) == .5
    assert simulate(moves(), 1, np.random.default_rng(42))["top1_rate"] == 1


def test_parser():
    game = parse_game('[White "Alice"]\n[Black "Bob"]\n[Result "1-0"]\n\n1. e4 e5 1-0')
    assert resolve_player(game, "alice")
    with pytest.raises(ValueError):
        resolve_player(game, "other")
    with pytest.raises(ValueError):
        parse_game("1. e4 *")


def test_stockfish_smoke():
    engine = shutil.which("stockfish") or "/usr/games/stockfish"
    if not Path(engine).exists():
        pytest.skip("Stockfish unavailable")
    pgn = (Path(__file__).parent / "sample.pgn").read_text()
    with AntiFraud(engine_path=engine, depth=6) as detector:
        output = detector.analyze(pgn, "DemoWhite")
    assert output["status"] in {"ok", "insufficient_data"}
    assert output["score"] is None or 0 <= output["score"] <= 100
    assert output["analyzed_moves"] > 0
