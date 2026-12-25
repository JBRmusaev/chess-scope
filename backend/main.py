from pathlib import Path
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi import FastAPI
from fastapi import HTTPException
from fastapi.middleware.cors import CORSMiddleware

from backend.models import Player
from ml.playstyle_ml import analyze_playstyle
from antifraud import AntiFraud

app = FastAPI()

# Разрешаем запросы с фронтенда (на этапе разработки разрешаем все источники)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Находим путь к папке frontend относительно текущего файла main.py
FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"

# Подключаем папку frontend, чтобы открывались player.html, CSS и JS
app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")

# Простой словарь, чтобы запомнить PGN партий для кнопки "Проверить"
saved_pgns = {}

@app.get("/")
def start_page():
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/index.html")
def start_page2():
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/player.html")
def player_page():
    return FileResponse(FRONTEND_DIR / "player.html")


@app.get("/player/{username}")
def get_player_full_stats(username: str):
    """Отдаёт json со всей статистикой"""
    player = Player(username)
    try:
        player.load_data()
    except:
        raise HTTPException(status_code=400,
                            detail="Игрок не найден")

    # Запоминаем PGN каждой партии по её ID
    for g in player.games:
        saved_pgns[g["id"]] = g["pgn"]

    response = player.get_data()
    response["playstyle"] = analyze_playstyle(player)
    return response


@app.post("/analyze-game/{game_id}")
def predict_anticheat(game_id: str, username: str):
    """Твоя функция predict_anticheat — вызывается при нажатии на кнопку в таблице."""
    pgn = saved_pgns.get(game_id)
    if not pgn:
        raise HTTPException(status_code=404, detail="Партия не найдена")

    with AntiFraud(depth=12) as detector:
        res = detector.analyze(pgn, username)

    return {
        "status": res.get("status"),
        "score": res.get("score"),
        "method": res.get("method"),
    }

    






def predict_anticheat(player: Player) -> dict:
    """Модель друга на процент читерства."""
    return {
        "suspicion_percent": 8.5,
        "verdict": "Чистый игрок",
    }
