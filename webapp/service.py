"""Bounded local worker queue and model-versioned persistent results."""
import hashlib
import json
import os
import shutil
import sqlite3
import threading
import time
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from antifraud import AntiFraud
from .lichess import load_profile

ROOT = Path(__file__).resolve().parents[1]
MODEL = Path(os.getenv("CHESS_SCOPE_MODEL", str(ROOT/"antifraud/models/model.joblib")))
ENGINE = os.getenv("STOCKFISH_PATH") or shutil.which("stockfish") or "/usr/games/stockfish"
DEPTH = int(os.getenv("CHESS_SCOPE_DEPTH", "12"))
RUNTIME = Path(os.getenv("CHESS_SCOPE_RUNTIME", str(ROOT/"webapp/runtime")))


class Service:
    def __init__(self, runtime=RUNTIME, model=MODEL, engine=ENGINE, depth=DEPTH):
        self.model, self.engine, self.depth = Path(model), engine, depth
        self.runtime = Path(runtime)
        self.runtime.mkdir(parents=True, exist_ok=True)
        self.db = self.runtime / "results.sqlite3"
        self.lock = threading.RLock()
        self.load_lock = threading.Lock()
        self.profiles = OrderedDict()
        self.jobs = {}
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="antifraud")
        with sqlite3.connect(self.db) as conn:
            conn.execute("CREATE TABLE IF NOT EXISTS results (key TEXT PRIMARY KEY, payload TEXT NOT NULL)")
        self.version = self._version()

    def _version(self):
        if not self.model.is_file() or not Path(self.engine).is_file():
            return None
        h = hashlib.sha256()
        for file in (self.model, Path(self.engine), ROOT/"antifraud/engine.py", ROOT/"antifraud/features.py",
                     ROOT/"antifraud/model.py", ROOT/"antifraud/predict.py"):
            with file.open("rb") as f:
                for chunk in iter(lambda: f.read(1024*1024), b""):
                    h.update(chunk)
        h.update(str(self.depth).encode())
        return h.hexdigest()

    def close(self):
        self.pool.shutdown(wait=False, cancel_futures=True)

    def profile(self, name):
        with self.load_lock:
            with self.lock:
                if name in self.profiles:
                    stamp, profile = self.profiles[name]
                    if time.monotonic()-stamp < 300:
                        self.profiles.move_to_end(name)
                        return profile
            profile = load_profile(name)
            with self.lock:
                self.profiles[name] = (time.monotonic(), profile)
                self.profiles.move_to_end(name)
                while len(self.profiles)>20:
                    self.profiles.popitem(last=False)
            return profile

    def cached_profile(self, name):
        with self.lock:
            if name not in self.profiles:
                raise KeyError("Search for player first")
            return self.profiles[name][1]

    def _key(self, name, gid):
        return f"{self.version}:{name}:{gid}"

    def result(self, name, gid):
        key = self._key(name, gid)
        if not self.version:
            return {"status":"model_missing", "score":None}
        with sqlite3.connect(self.db) as conn:
            row = conn.execute("SELECT payload FROM results WHERE key=?", (key,)).fetchone()
        if row:
            return json.loads(row[0])
        with self.lock:
            return dict(self.jobs.get(key, {"status":"pending","score":None}))

    def submit(self, name, games):
        if not self.version:
            raise RuntimeError("Model or Stockfish missing; install model and restart the app")
        with self.lock:
            eligible = [g for g in games if self.result(name,g["id"])["status"] in {"pending","error"}]
            busy = sum(j["status"] in {"queued","running"} for j in self.jobs.values())
            if busy + len(eligible) > 200:
                raise OverflowError("Queue full; try later")
            for g in eligible:
                key = self._key(name,g["id"])
                self.jobs[key] = {"status":"queued","score":None}
                self.pool.submit(self._run,name,g,key)
            return len(eligible)

    def _run(self, name, game, key):
        with self.lock:
            self.jobs[key] = {"status":"running","score":None}
        try:
            # One process at a time; each game gets independent engine search state.
            with AntiFraud(str(self.model), engine_path=self.engine, depth=self.depth) as detector:
                result = detector.analyze(game["pgn"],name)
            with sqlite3.connect(self.db) as conn:
                conn.execute("INSERT OR REPLACE INTO results VALUES (?,?)",
                             (key,json.dumps(result,allow_nan=False)))
            with self.lock:
                self.jobs.pop(key,None)
        except Exception as exc:
            with self.lock:
                self.jobs[key] = {"status":"error","score":None,"message":str(exc)[:200]}
                errors = [k for k,v in self.jobs.items() if v["status"]=="error"]
                for k in errors[:-200]:
                    self.jobs.pop(k,None)
