from pathlib import Path
from fastapi.testclient import TestClient
from webapp.lichess import validate_username, board_history
from webapp.analytics import profile_stats
from webapp import main
from webapp.service import Service
import pytest

PGN = (Path(__file__).resolve().parents[2]/"antifraud/tests/sample.pgn").read_text()
GAME = dict(id="abcdefgh",side="white",opponent="DemoBlack",opponent_rating=1700,
            rating=1700,date="?",opening="Test",time_control="300+3",result="draw",plies=48,pgn=PGN)


def test_analytics():
    stats = profile_stats([GAME],[])
    assert stats["draws"]==1 and stats["win_rate"]==0
    assert stats["accuracy_proxy"] is None
    assert 0 <= stats["castling_rate"] <= 100
    assert len(board_history(PGN))==49
    assert validate_username("DemoWhite")=="demowhite"
    with pytest.raises(ValueError):
        validate_username("../test")


def test_api(tmp_path,monkeypatch):
    s = Service(runtime=tmp_path,model=tmp_path/"missing")
    monkeypatch.setattr(main,"Service",lambda:s)
    monkeypatch.setattr("webapp.service.load_profile",lambda name:{"username":"DemoWhite","ratings":{"blitz":1700},"games":[GAME]})
    with TestClient(main.app) as c:
        assert c.get("/").status_code==200
        p = c.get("/api/player/DemoWhite").json()
        assert p["games"][0]["score"] is None and not p["model_ready"]
        assert "pgn" not in p["games"][0]
        assert c.get("/api/player/DemoWhite/status").status_code==200
        d = c.get("/api/player/DemoWhite/game/abcdefgh").json()
        assert len(d["positions"])==49
        assert c.post("/api/player/DemoWhite/analyze").status_code==503
        assert c.get("/api/player/DemoWhite/game/notfound").status_code==404
