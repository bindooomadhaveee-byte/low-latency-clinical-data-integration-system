"""SQLite (WAL mode) persistence + in-memory TTL cache for low-latency reads."""
import sqlite3
import threading
import time
from typing import Dict, List, Tuple
from .models import Observation


class TTLCache:
    def __init__(self, ttl: float = 30.0):
        self.ttl = ttl
        self._d: Dict[str, Tuple[float, object]] = {}
        self._lock = threading.Lock()
        self.hits = 0
        self.misses = 0

    def get(self, key):
        with self._lock:
            item = self._d.get(key)
            if item and item[0] > time.monotonic():
                self.hits += 1
                return item[1]
            self.misses += 1
            return None

    def set(self, key, value):
        with self._lock:
            self._d[key] = (time.monotonic() + self.ttl, value)

    def invalidate(self, prefix):
        with self._lock:
            for k in [k for k in self._d if k.startswith(prefix + ":")]:
                del self._d[k]


class Store:
    def __init__(self, path: str = "clinical.db", cache_ttl: float = 30.0):
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA synchronous=NORMAL")
        self.conn.execute("""CREATE TABLE IF NOT EXISTS observations(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id TEXT NOT NULL, code TEXT NOT NULL, display TEXT,
            value REAL, unit TEXT, observed_at TEXT NOT NULL, source TEXT)""")
        self.conn.execute("CREATE INDEX IF NOT EXISTS idx_pat_time ON observations(patient_id, observed_at DESC)")
        self.conn.commit()
        self._lock = threading.Lock()
        self.cache = TTLCache(cache_ttl)

    def insert_many(self, obs: List[Observation]):
        rows = [(o.patient_id, o.code, o.display, o.value, o.unit,
                 o.observed_at.isoformat(), o.source) for o in obs]
        with self._lock:
            self.conn.executemany(
                "INSERT INTO observations(patient_id,code,display,value,unit,observed_at,source) VALUES(?,?,?,?,?,?,?)",
                rows)
            self.conn.commit()
        for pid in {o.patient_id for o in obs}:
            self.cache.invalidate(pid)

    def get_patient(self, patient_id: str, limit: int = 100) -> List[dict]:
        key = f"{patient_id}:{limit}"
        cached = self.cache.get(key)
        if cached is not None:
            return cached
        with self._lock:
            cur = self.conn.execute(
                "SELECT code,display,value,unit,observed_at,source FROM observations "
                "WHERE patient_id=? ORDER BY observed_at DESC LIMIT ?", (patient_id, limit))
            rows = [dict(zip(("code", "display", "value", "unit", "observed_at", "source"), r))
                    for r in cur.fetchall()]
        self.cache.set(key, rows)
        return rows
