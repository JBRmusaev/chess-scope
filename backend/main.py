from fastapi import FastAPI
from fastapi import HTTPException
from fastapi.middleware.cors import CORSMiddleware

from backend.models import Player

app = FastAPI()

# Разрешаем запросы с фронтенда (на этапе разработки разрешаем все источники)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def start_page():
    return 123


@app.get("/player/{username}")
def get_player_full_stats(username: str):
    """Отдаёт json со всей статистикой"""
    player = Player(username)
    try:
        player.load_data()
    except:
        raise HTTPException(status_code=400,
                            detail="Игрок не найден")

    response = player.get_data()
    return response

    


















def predict_playstyle(player: Player) -> dict:
    """Твоя модель стиля игры."""
    return {
        "style": "Агрессивный тактик",
        "similar_gm": "Михаил Таль",
        "metrics": {
            "Агрессия": 82,
            "Позиционность": 55,
            "Эндшпиль": 65,
            "Риск": 75,
        },
    }

def predict_anticheat(player: Player) -> dict:
    """Модель друга на процент читерства."""
    return {
        "suspicion_percent": 8.5,
        "verdict": "Чистый игрок",
    }
