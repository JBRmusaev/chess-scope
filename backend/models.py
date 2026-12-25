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
        # Партии (для ml)
        self.games = []


    def load_data(self, max_games: int = 50):
        profile = lichess.get_player_data(self.username)
        self.title = profile["title"]
        self.created_at = profile["created_at"]
        self.total_games = profile["total_games"]
        self.wins = profile["wins"]
        self.losses = profile["losses"]
        self.draws = profile["draws"]
        self.winrate = profile["winrate"]
        self.ratings = profile["ratings"]
        # 2. Забираем очищенные партии
        self.games = lichess.get_player_games(
            self.username, max_games=max_games
        )


    def get_data(self) -> dict:
        """Возвращает базовые данные игрока в виде словаря для ответа API."""
        return {
            "username": self.username,
            "title": getattr(self, "title", None),
            "stats": {
                "total_games": getattr(self, "total_games", 0),
                "wins": getattr(self, "wins", 0),
                "losses": getattr(self, "losses", 0),
                "draws": getattr(self, "draws", 0),
                "winrate": getattr(self, "winrate", 0.0),
            },
            "ratings": getattr(self, "ratings", {}),
            "analyzed_games_count": len(getattr(self, "games", [])),
        }




