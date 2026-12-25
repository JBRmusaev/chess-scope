"""Synchronous integration interface; call in a background worker."""
from pathlib import Path
import joblib
from .engine import StockfishAnalyzer, parse_game, resolve_player, context
from .features import extract, personal_comparison
from .model import score_model, score_heuristic

DISCLAIMER = "Experimental evidence index, not a probability or proof of cheating."


class AntiFraud:
    def __init__(self, model_path=None, *, engine_path=None, depth=12):
        # Load only trusted, locally generated joblib files.
        self.model = joblib.load(Path(model_path)) if model_path else None
        self.analyzer = StockfishAnalyzer(engine_path, depth)

    def __enter__(self):
        self.analyzer.__enter__()
        if self.model and self.model["engine_config"] != self.analyzer.config:
            self.analyzer.__exit__()
            raise ValueError("Stockfish version/settings differ from training")
        return self

    def __exit__(self, *exc):
        self.analyzer.__exit__(*exc)

    def analyze(self, pgn, username, history=()):
        game = parse_game(pgn)
        color = resolve_player(game, username)
        ctx = context(game, color)
        rows = self.analyzer.analyze(game, color)
        f = extract(rows)
        base = {"player": ctx["player"], "color": "white" if color else "black",
                "engine_config": self.analyzer.config, "disclaimer": DISCLAIMER,
                "moves": rows, "analyzed_moves": len(rows)}
        if f is None:
            return dict(base, status="insufficient_data", score=None, method=None, features=None)
        result = score_model(self.model, f, ctx) if self.model else score_heuristic(f)
        return dict(base, **result, status="ok", features=f,
                    personal_comparison=personal_comparison(f, history))
