"""Stream PGNs from a local file or Lichess public database URL."""
import gzip
import io
import json
import random
from contextlib import contextmanager, ExitStack
from pathlib import Path
import chess
import chess.pgn
import requests
import zstandard
from .engine import StockfishAnalyzer, context
from .features import extract


@contextmanager
def open_pgn(source):
    source = str(source)
    with ExitStack() as stack:
        if source.startswith("https://database.lichess.org/"):
            response = stack.enter_context(requests.get(source, stream=True, timeout=(15, 120)))
            response.raise_for_status()
            raw = response.raw
        elif "://" in source:
            raise ValueError("Only official Lichess database URLs are allowed")
        else:
            raw = stack.enter_context(open(source, "rb"))
        if source.endswith(".zst"):
            raw = stack.enter_context(zstandard.ZstdDecompressor().stream_reader(raw))
        elif source.endswith(".gz"):
            raw = stack.enter_context(gzip.GzipFile(fileobj=raw))
        handle = stack.enter_context(io.TextIOWrapper(raw, encoding="utf-8", errors="replace"))
        yield handle


def prepare(source, output, max_games=500, depth=12, engine_path=None):
    if max_games < 1:
        raise ValueError("max_games must be positive")
    path = Path(output)
    path.parent.mkdir(parents=True, exist_ok=True)
    rng = random.Random(42)
    written = 0
    seen = set()
    with open_pgn(source) as handle, StockfishAnalyzer(engine_path, depth) as engine, path.open("w", encoding="utf-8") as out:
        for index in range(max_games * 10):
            if written >= max_games:
                break
            game = chess.pgn.read_game(handle)
            if game is None:
                break
            if game.errors or type(game.board()) is not chess.Board or game.board().chess960:
                continue
            if game.headers.get("Result") not in {"1-0", "0-1", "1/2-1/2"}:
                continue
            color = rng.choice([chess.WHITE, chess.BLACK])
            ctx = context(game, color)
            if ctx["rating"] is None or ctx["player"] in {"?", ""}:
                continue
            # One randomly selected side per game. Avoid duplicate games.
            site = game.headers.get("Site", "?")
            game_id = site if site != "?" else (game.headers.get("White"), game.headers.get("Black"), tuple(m.uci() for m in game.mainline_moves()))
            if game_id in seen:
                continue
            seen.add(game_id)
            moves = engine.analyze(game, color)
            f = extract(moves)
            if f is None:
                continue
            row = {"id": str(game_id), "context": ctx, "features": f,
                   "moves": moves, "engine_config": engine.config}
            out.write(json.dumps(row, allow_nan=False) + "\n")
            out.flush()
            written += 1
            if written % 25 == 0:
                print(f"Prepared {written}/{max_games}", flush=True)
    return written
