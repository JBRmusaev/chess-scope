import json
import requests

BASE_URL = "https://lichess.org/api"
HEADERS = {"User-Agent": "ChessStats-App/1.0"}

def get_player_data(username: str) -> dict:
    """Возвращает очищенный словарь с профилем, статистикой и рейтингами."""
    response = requests.get(
        f"{BASE_URL}/user/{username.strip()}", headers=HEADERS
    )
    response.raise_for_status()
    raw = response.json()

    count = raw.get("count", {})
    perfs = raw.get("perfs", {})

    total = count.get("all", 0)
    wins = count.get("win", 0)

    return {
        "username": raw.get("username", username),
        "title": raw.get("title"),
        "online": raw.get("online", False),
        "created_at": raw.get("createdAt"),
        "tos_violation": raw.get("tosViolation", False),
        "total_games": total,
        "wins": wins,
        "losses": count.get("loss", 0),
        "draws": count.get("draw", 0),
        "winrate": round((wins / total) * 100, 1) if total > 0 else 0.0,
        "ratings": {
            "bullet": perfs.get("bullet", {}).get("rating"),
            "blitz": perfs.get("blitz", {}).get("rating"),
            "rapid": perfs.get("rapid", {}).get("rating"),
            "classical": perfs.get("classical", {}).get("rating"),
        },
    }

def get_player_games(username: str, max_games: int = 15) -> list[dict]:
    """Возвращает список очищенных партий (только то, что нужно для ML-моделей)."""
    params = {
        "max": max_games,
        "pgnInJson": "true",
        "clocks": "true",
        "evals": "true",
        "opening": "true",
    }
    headers = {**HEADERS, "Accept": "application/x-ndjson"}

    response = requests.get(
        f"{BASE_URL}/games/user/{username.strip().lower()}",
        params=params,
        headers=headers,
    )
    response.raise_for_status()

    clean_games = []
    for line in response.text.splitlines():
        if not line.strip():
            continue

        game = json.loads(line)
        players = game.get("players") or {}
        white_user = (players.get("white") or {}).get("user") or {}
        black_user = (players.get("black") or {}).get("user") or {}
        opening = game.get("opening") or {}

        clean_games.append({
            "id": game.get("id"),
            "speed": game.get("speed"),
            "winner": game.get("winner"),
            "status": game.get("status"),
            "white_user": white_user.get("name"),
            "black_user": black_user.get("name"),
            "opening": opening.get("name"),
            "pgn": game.get("pgn"),
            "clocks": game.get("clocks", []),
            "evals": game.get("evals", []),
        })


    return clean_games
