"""Public Lichess exports. No live-game analysis."""
import io
import re
import threading
import time
from datetime import datetime
import chess
import chess.pgn
import requests

NAME = re.compile(r"[A-Za-z0-9_-]{2,30}")
GAME_ID = re.compile(r"[A-Za-z0-9]{8}")
_lock = threading.Lock()
_retry_at = 0.0


def validate_username(name):
    if not NAME.fullmatch(name):
        raise ValueError("Invalid Lichess username")
    return name.lower()


class LichessError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def get(path, params=None, accept="application/json"):
    global _retry_at
    with _lock:
        if time.monotonic() < _retry_at:
            raise LichessError(429, "Lichess rate limit; try again in one minute")
        try:
            r = requests.get("https://lichess.org" + path, params=params,
                             headers={"Accept": accept, "User-Agent": "ChessScopeStudentProject/1.0"},
                             timeout=(10, 90))
        except requests.RequestException as exc:
            raise LichessError(502, "Lichess connection failed") from exc
        if r.status_code == 429:
            _retry_at = time.monotonic() + 60
            raise LichessError(429, "Lichess rate limit; try again in one minute")
        if r.status_code == 404:
            raise LichessError(404, "Lichess player not found")
        if not r.ok:
            raise LichessError(502, "Lichess API request failed")
        return r


def _integer(value):
    try:
        return int(value)
    except (ValueError, TypeError):
        return None


def load_profile(username):
    username = validate_username(username)
    profile = get("/api/user/" + username).json()
    canonical = profile.get("username", username)
    # Request a single PGN export, then analyze locally without further API calls.
    pgn = get("/api/games/user/" + username,
              {"max": 100, "ongoing": "false", "finished": "true", "clocks": "true",
               "evals": "false", "opening": "true", "perfType": "bullet,blitz,rapid,classical,correspondence"},
              "application/x-chess-pgn").text
    handle = io.StringIO(pgn)
    games = []
    ids = set()
    while len(games) < 100:
        game = chess.pgn.read_game(handle)
        if game is None:
            break
        h = game.headers
        if game.errors or type(game.board()) is not chess.Board or game.board().chess960:
            continue
        if h.get("Result") not in {"1-0", "0-1", "1/2-1/2"}:
            continue
        sides = [c for c in ("White", "Black") if h.get(c, "").lower() == username]
        if len(sides) != 1:
            continue
        gid = h.get("Site", "").rstrip("/").split("/")[-1]
        if not GAME_ID.fullmatch(gid) or gid in ids:
            continue
        ids.add(gid)
        side = sides[0]
        other = "Black" if side == "White" else "White"
        result = "draw" if h["Result"] == "1/2-1/2" else (
            "win" if h["Result"] == ("1-0" if side == "White" else "0-1") else "loss")
        moves = list(game.mainline_moves())
        games.append({"id": gid, "side": side.lower(), "opponent": h.get(other, "?"),
                      "opponent_rating": _integer(h.get(other+"Elo")),
                      "rating": _integer(h.get(side+"Elo")),
                      "date": h.get("UTCDate", h.get("Date", "?")),
                      "opening": h.get("Opening", h.get("ECO", "—")),
                      "time_control": h.get("TimeControl", "—"),
                      "result": result, "plies": len(moves),
                      "pgn": game.accept(chess.pgn.StringExporter(headers=True, variations=False, comments=True))})
    ratings = {k: v.get("rating") for k,v in profile.get("perfs",{}).items()
               if k in {"bullet","blitz","rapid","classical","correspondence"} and v.get("games",0)}
    return {"username": canonical, "ratings": ratings, "games": games}


def board_history(pgn):
    game = chess.pgn.read_game(io.StringIO(pgn))
    board = game.board()
    positions = [{"fen": board.fen(), "san": "Начальная позиция"}]
    for move in game.mainline_moves():
        san = board.san(move)
        board.push(move)
        positions.append({"fen": board.fen(), "san": san})
    return positions
