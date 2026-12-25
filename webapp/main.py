"""Run with python -m uvicorn webapp.main:app."""
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from .lichess import validate_username, LichessError, board_history
from .analytics import profile_stats
from .service import Service


@asynccontextmanager
async def lifespan(app):
    app.state.service = Service()
    yield
    app.state.service.close()


app = FastAPI(title="Chess-Scope", lifespan=lifespan)
STATIC = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/")
def index():
    return FileResponse(STATIC/"index.html")


def name_or_400(username):
    try:
        return validate_username(username)
    except ValueError as exc:
        raise HTTPException(400,str(exc)) from exc


def cached(service, name):
    try:
        return service.cached_profile(name)
    except KeyError as exc:
        raise HTTPException(404,"Search for player first") from exc


def public_profile(service,name,p):
    results = [service.result(name,g["id"]) for g in p["games"]]
    games = []
    for g,r in zip(p["games"],results):
        games.append({**{k:v for k,v in g.items() if k!="pgn"},
                      "status":r["status"],"score":r.get("score")})
    return {"username":p["username"],"ratings":p["ratings"],"games":games,
            "stats":profile_stats(p["games"],results),"model_ready":bool(service.version)}


@app.get("/api/player/{username}")
def player(username:str, request:Request):
    name = name_or_400(username)
    service = request.app.state.service
    try:
        p = service.profile(name)
    except LichessError as exc:
        raise HTTPException(exc.status,str(exc)) from exc
    return public_profile(service,name,p)


@app.get("/api/player/{username}/status")
def status(username:str,request:Request):
    name = name_or_400(username)
    service = request.app.state.service
    return public_profile(service,name,cached(service,name))


@app.post("/api/player/{username}/analyze")
def analyze_all(username:str,request:Request):
    name = name_or_400(username)
    service = request.app.state.service
    try:
        return {"queued":service.submit(name,cached(service,name)["games"])}
    except (RuntimeError,OverflowError) as exc:
        raise HTTPException(503,str(exc)) from exc


def find_game(service,name,gid):
    p = cached(service,name)
    game = next((g for g in p["games"] if g["id"]==gid),None)
    if game is None:
        raise HTTPException(404,"Game not found")
    return game


@app.get("/api/player/{username}/game/{gid}")
def detail(username:str,gid:str,request:Request):
    name = name_or_400(username)
    service = request.app.state.service
    game = find_game(service,name,gid)
    return {"game":{k:v for k,v in game.items() if k!="pgn"},
            "positions":board_history(game["pgn"]),"analysis":service.result(name,gid)}


@app.post("/api/player/{username}/game/{gid}/analyze")
def analyze_one(username:str,gid:str,request:Request):
    name = name_or_400(username)
    service = request.app.state.service
    game = find_game(service,name,gid)
    try:
        return {"queued":service.submit(name,[game])}
    except (RuntimeError,OverflowError) as exc:
        raise HTTPException(503,str(exc)) from exc
