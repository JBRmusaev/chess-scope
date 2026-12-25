import backend.lichess_api as lichess

class Player:
    """Класс, который хранит всю информацию об игроке"""

    def __init__(self, username):
        self.username = username
        self.title = "None"  # Шахматное звание(GM, FM)
        self.created_at = "None"  # Дата создания account
        # Общая статистика
        self.count_games = 0
        self.count_wins = 0
        self.count_losses = 0
        self.count_draws = 0
        self.winrate = 0.0
        self.ratings = {}
        # Партии (для ml)
        self.games = []


    def load_data(self, max_games: int = 50):
        profile = lichess.get_player_data(self.username)
        self.title = profile["title"]
        self.created_at = profile["created_at"]
        self.count_games = profile["total_games"]
        self.count_wins = profile["wins"]
        self.count_losses = profile["losses"]
        self.count_draws = profile["draws"]
        self.winrate = profile["winrate"]
        self.ratings = profile["ratings"]
        # 2. Забираем очищенные партии
        self.games = lichess.get_player_games(
            self.username, max_games=max_games
        )


    def get_data(self) -> dict:
        """Возвращает базовые данные игрока и список партий для ответа API."""
        games_summary = []
        for g in self.games:
            games_summary.append({
                "id": g["id"],
                "speed": g["speed"],
                "winner": g["winner"],
                "status": g["status"],
                "white_user": g["white_user"],
                "black_user": g["black_user"],
                "opening": g["opening"] or "Неизвестный дебют",
            })

        return {
            "username": self.username,
            "title": self.title,
            "stats": {
                "count_games": self.count_games,
                "count_wins": self.count_wins,
                "count_losses": self.count_losses,
                "count_draws": self.count_draws,
                "winrate": self.winrate,
            },
            "ratings": self.ratings,
            "analyzed_games_count": len(self.games),
            "games": games_summary,
        }




