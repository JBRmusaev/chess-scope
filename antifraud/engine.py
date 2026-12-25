"""UCI analysis of completed standard chess games."""
import io
import os
import shutil
import re
from dataclasses import dataclass, asdict

import chess
import chess.engine
import chess.pgn


@dataclass(frozen=True)
class MoveEvidence:
    ply: int
    san: str
    played: str
    best: str
    loss_cp: int
    top1: bool
    top3: bool
    gap_cp: int
    seconds: float | None


def parse_game(pgn: str):
    game = chess.pgn.read_game(io.StringIO(pgn))
    if game is None or game.errors:
        raise ValueError("Invalid PGN")
    if type(game.board()) is not chess.Board or game.board().chess960:
        raise ValueError("Only standard chess is supported")
    if game.headers.get("Result") not in {"1-0", "0-1", "1/2-1/2"}:
        raise ValueError("Only completed games are supported")
    return game


def resolve_player(game, username):
    matches = [color for color, tag in [(chess.WHITE, "White"), (chess.BLACK, "Black")]
               if game.headers.get(tag, "").casefold() == username.casefold()]
    if len(matches) != 1:
        raise ValueError("Player must occur exactly once in the PGN")
    return matches[0]


def context(game, color):
    tag = "White" if color else "Black"
    try:
        rating = int(game.headers[tag + "Elo"])
    except (KeyError, ValueError):
        rating = None
    tc = game.headers.get("TimeControl", "")
    match = re.fullmatch(r"(\d+)\+(\d+)", tc)
    estimate = int(match[1]) + 40 * int(match[2]) if match else None
    speed = ("unknown" if estimate is None else "bullet" if estimate < 180 else
             "blitz" if estimate < 480 else "rapid" if estimate < 1500 else "classical")
    return {"rating": rating, "speed": speed, "player": game.headers.get(tag, "?")}


class StockfishAnalyzer:
    def __init__(self, path=None, depth=12, opening_plies=16, max_plies=240):
        if not 4 <= depth <= 24 or opening_plies < 0 or max_plies <= opening_plies:
            raise ValueError("Invalid engine configuration")
        self.path = path or os.getenv("STOCKFISH_PATH") or shutil.which("stockfish") or "/usr/games/stockfish"
        self.depth, self.opening_plies, self.max_plies = depth, opening_plies, max_plies
        self.engine = None

    def __enter__(self):
        self.engine = chess.engine.SimpleEngine.popen_uci(self.path, timeout=60)
        try:
            self.engine.configure({"Threads": 1, "Hash": 64})
        except Exception:
            self.engine.quit()
            self.engine = None
            raise
        return self

    def __exit__(self, *_):
        if self.engine is not None:
            self.engine.quit()
            self.engine = None

    @property
    def config(self):
        if self.engine is None:
            raise RuntimeError("Use StockfishAnalyzer as a context manager")
        return {"engine": self.engine.id.get("name", "unknown"), "depth": self.depth,
                "opening_plies": self.opening_plies, "max_plies": self.max_plies,
                "max_abs_cp": 500, "mate_score": 10000, "multipv": 3}

    @staticmethod
    def _cp(info, color):
        return info["score"].pov(color).score(mate_score=10000)

    def analyze(self, game, color):
        if self.engine is None:
            raise RuntimeError("Engine not started")
        board = game.board()
        tc = re.fullmatch(r"(\d+)\+(\d+)", game.headers.get("TimeControl", ""))
        clocks = {c: float(tc[1]) if tc else None for c in chess.COLORS}
        increment = int(tc[2]) if tc else None
        rows = []
        limit = chess.engine.Limit(depth=self.depth)
        for ply, node in enumerate(game.mainline(), 1):
            if ply > self.max_plies:
                break
            move, mover = node.move, board.turn
            clock, previous = node.clock(), clocks[mover]
            elapsed = None
            if previous is not None and clock is not None and increment is not None:
                elapsed = max(0.0, previous + increment - clock)
            clocks[mover] = clock
            if mover == color and ply > self.opening_plies and board.legal_moves.count() >= 3:
                infos = self.engine.analyse(board, limit, multipv=3, game=game)
                if len(infos) != 3:
                    board.push(move)
                    continue
                choices = [item["pv"][0] for item in infos]
                best_cp = self._cp(infos[0], mover)
                if abs(best_cp) <= 500:
                    if move in choices:
                        played_cp = self._cp(infos[choices.index(move)], mover)
                    else:
                        actual = self.engine.analyse(board, limit, root_moves=[move], game=game)
                        played_cp = self._cp(actual, mover)
                    rows.append(MoveEvidence(ply, board.san(move), move.uci(), choices[0].uci(),
                        min(1000, max(0, best_cp - played_cp)), move == choices[0],
                        move in choices, max(0, best_cp - self._cp(infos[1], mover)), elapsed))
            board.push(move)
        return [asdict(row) for row in rows]
