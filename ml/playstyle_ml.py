import io
import math
import chess
import chess.pgn
import numpy as np


# Эталонные векторы стилей гроссмейстеров: [Агрессия, Позиционность, Эндшпиль, Риск]
GM_PROFILES = {
    "Михаил Таль": {
        "vector": np.array([92.0, 45.0, 58.0, 95.0]),
        "archetype": "Агрессивный тактик",
    },
    "Магнус Карлсен": {
        "vector": np.array([68.0, 88.0, 96.0, 62.0]),
        "archetype": "Универсальный эндшпилист",
    },
    "Анатолий Карпов": {
        "vector": np.array([42.0, 95.0, 86.0, 35.0]),
        "archetype": "Позиционный стратег",
    },
    "Гарри Каспаров": {
        "vector": np.array([90.0, 82.0, 78.0, 84.0]),
        "archetype": "Динамичный атакующий",
    },
    "Хикару Накамура": {
        "vector": np.array([84.0, 74.0, 82.0, 88.0]),
        "archetype": "Скоростной комбинатор",
    },
}


PIECE_VALUES = {
    chess.PAWN: 1,
    chess.KNIGHT: 3,
    chess.BISHOP: 3,
    chess.ROOK: 5,
    chess.QUEEN: 9,
}


def _material_balance(board: chess.Board, color: chess.Color) -> int:
    """Считает материальный перевес игрока в пешках."""
    my_mat = sum(len(board.pieces(pt, color)) * val for pt, val in PIECE_VALUES.items())
    opp_mat = sum(len(board.pieces(pt, not color)) * val for pt, val in PIECE_VALUES.items())
    return my_mat - opp_mat


def _total_pieces_count(board: chess.Board) -> int:
    """Считает общее число фигур (без королей и пешек) на доске."""
    count = 0
    for pt in (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN):
        count += len(board.pieces(pt, chess.WHITE)) + len(board.pieces(pt, chess.BLACK))
    return count


def _clamp_score(value: float) -> int:
    return int(round(max(15.0, min(99.0, value))))


def extract_features_from_games(games: list[dict], username: str) -> np.ndarray:
    """
    Проигрывает партии через python-chess и превращает их в вектор из 4 метрик:
    [Агрессия, Позиционность, Эндшпиль, Риск] в диапазоне 0..100.
    """
    target_user = username.strip().lower()

    total_moves = 0
    checks_count = 0
    captures_count = 0
    queen_moves_early = 0
    sacrifices_count = 0
    opposite_castling_games = 0
    endgame_games = 0
    endgame_wins = 0
    valid_games = 0
    openings_set = set()

    for g in games:
        pgn_text = g.get("pgn")
        if not pgn_text:
            continue

        white_name = (g.get("white_user") or "").lower()
        black_name = (g.get("black_user") or "").lower()

        if white_name == target_user:
            player_color = chess.WHITE
        elif black_name == target_user:
            player_color = chess.BLACK
        else:
            continue

        game_obj = chess.pgn.read_game(io.StringIO(pgn_text))
        if game_obj is None:
            continue

        valid_games += 1
        if g.get("opening"):
            openings_set.add(g["opening"].split(":")[0])

        board = game_obj.board()
        white_castle_side = None
        black_castle_side = None
        reached_endgame = False

        prev_balance = 0
        sacrifice_pending = False

        for ply, move in enumerate(game_obj.mainline_moves()):
            turn_color = board.turn

            # Определяем рокировки
            if board.is_kingside_castling(move):
                if turn_color == chess.WHITE:
                    white_castle_side = "K"
                else:
                    black_castle_side = "K"
            elif board.is_queenside_castling(move):
                if turn_color == chess.WHITE:
                    white_castle_side = "Q"
                else:
                    black_castle_side = "Q"

            is_capture = board.is_capture(move)
            piece_moved = board.piece_type_at(move.from_square)

            board.push(move)
            gives_check = board.is_check()

            if turn_color == player_color:
                total_moves += 1
                if gives_check:
                    checks_count += 1
                if is_capture:
                    captures_count += 1
                if ply < 20 and piece_moved == chess.QUEEN:
                    queen_moves_early += 1

                # Проверка на жертву материала (отдал >= 2 пешек и не отыграл на следующем ходу)
                curr_balance = _material_balance(board, player_color)
                if prev_balance - curr_balance >= 2:
                    sacrifice_pending = True
                elif sacrifice_pending:
                    if prev_balance - curr_balance >= 2:
                        sacrifices_count += 1
                    sacrifice_pending = False
                prev_balance = curr_balance

            # Проверка перехода в эндшпиль (осталось <= 4 лёгких/тяжёлых фигур)
            if ply > 30 and not reached_endgame and _total_pieces_count(board) <= 4:
                reached_endgame = True

        if white_castle_side and black_castle_side and white_castle_side != black_castle_side:
            opposite_castling_games += 1

        if reached_endgame:
            endgame_games += 1
            winner = g.get("winner")
            if (winner == "white" and player_color == chess.WHITE) or (
                winner == "black" and player_color == chess.BLACK
            ):
                endgame_wins += 1

    # Если у игрока нет доступных PGN (например, новый аккаунт)
    if valid_games == 0 or total_moves == 0:
        return np.array([50.0, 50.0, 50.0, 50.0])

    # Нормируем сырые частоты в шкалу 0..100
    check_rate = checks_count / total_moves          # в среднем ~0.04 - 0.12
    capture_rate = captures_count / total_moves      # в среднем ~0.18 - 0.30
    early_queen_rate = queen_moves_early / valid_games
    sacrifice_rate = sacrifices_count / valid_games
    opp_castle_rate = opposite_castling_games / valid_games
    endgame_rate = endgame_games / valid_games
    endgame_win_rate = (endgame_wins / endgame_games) if endgame_games > 0 else 0.5
    opening_diversity = min(1.0, len(openings_set) / max(1, valid_games * 0.6))

    # 1. Агрессия (шахи + взятия + ранние вылазки ферзём)
    aggression = (check_rate * 480) + (capture_rate * 160) + (early_queen_rate * 8)

    # 2. Позиционность (спокойные маневры без форсированных шахов/взятий + репертуар)
    quiet_moves_ratio = 1.0 - (check_rate + capture_rate)
    positional = (quiet_moves_ratio * 95) + (opening_diversity * 22)

    # 3. Эндшпиль (частота доигрывания до эндшпиля + процент побед в нём)
    endgame = (endgame_rate * 65) + (endgame_win_rate * 45)

    # 4. Риск (жертвы материала + разносторонние рокировки + разнообразие дебютов)
    risk = (sacrifice_rate * 55) + (opp_castle_rate * 90) + (opening_diversity * 25) + 18

    return np.array([
        _clamp_score(aggression),
        _clamp_score(positional),
        _clamp_score(endgame),
        _clamp_score(risk),
    ], dtype=float)


def _cosine_similarity(v1: np.ndarray, v2: np.ndarray) -> float:
    norm1 = np.linalg.norm(v1)
    norm2 = np.linalg.norm(v2)
    if norm1 == 0 or norm2 == 0:
        return 0.0
    return float(np.dot(v1, v2) / (norm1 * norm2))


def analyze_playstyle(player) -> dict:
    """Главная функция для вызова из FastAPI."""
    player_vec = extract_features_from_games(player.games, player.username)

    best_gm = "Магнус Карлсен"
    best_archetype = "Универсальный игрок"
    best_sim = -1.0

    # Комбинируем косинусное сходство и евклидово расстояние для точного попадания в профиль
    for gm_name, info in GM_PROFILES.items():
        gm_vec = info["vector"]
        cos_sim = _cosine_similarity(player_vec, gm_vec)
        dist_penalty = np.linalg.norm(player_vec - gm_vec) / 200.0
        score = cos_sim - dist_penalty

        if score > best_sim:
            best_sim = score
            best_gm = gm_name
            best_archetype = info["archetype"]

    return {
        "style": best_archetype,
        "similar_gm": best_gm,
        "metrics": {
            "Агрессия": int(player_vec[0]),
            "Позиционность": int(player_vec[1]),
            "Эндшпиль": int(player_vec[2]),
            "Риск": int(player_vec[3]),
        },
    }
