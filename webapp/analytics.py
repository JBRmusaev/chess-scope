"""Descriptive style proxies, not inferred psychological traits."""
import io
from collections import Counter
import chess
import chess.pgn


def profile_stats(games, results):
    counts = Counter(g["result"] for g in games)
    moves = captures = checks = castles = 0
    castle_games = 0
    centers = center_moves = 0
    for g in games:
        game = chess.pgn.read_game(io.StringIO(g["pgn"]))
        board = game.board()
        color = g["side"] == "white"
        did_castle = False
        for ply, move in enumerate(game.mainline_moves(), 1):
            if board.turn == color:
                moves += 1
                captures += board.is_capture(move)
                checks += board.gives_check(move)
                did_castle = did_castle or board.is_castling(move)
                if ply <= 20:
                    center_moves += 1
                    centers += move.to_square in (chess.D4, chess.E4, chess.D5, chess.E5)
            board.push(move)
        castle_games += did_castle
    features = [r["features"] for r in results if r.get("status") == "ok" and r.get("features")]
    n = len(games)
    total = sum(f["analyzed_moves"] for f in features)
    weighted = lambda k: round(sum(f[k]*f["analyzed_moves"] for f in features)/total, 2) if total else None
    top3 = weighted("top3_rate")
    percent = lambda a,b: round(100*a/b,1) if b else None
    return {"games": n, "wins": counts["win"], "draws": counts["draw"], "losses": counts["loss"],
            "win_rate": percent(counts["win"], n), "capture_rate": percent(captures,moves),
            "check_rate": percent(checks,moves), "castling_rate": percent(castle_games,n),
            "center_rate": percent(centers,center_moves),
            "accuracy_proxy": round(top3*100,1) if top3 is not None else None,
            "mean_loss_cp": weighted("mean_loss_cp"), "engine_games": len(features),
            "openings": Counter(g["opening"] for g in games).most_common(5)}
