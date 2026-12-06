"""일정 저장소 (SQLite). 파이썬 기본 기능만 사용한다.

interface.md가 아직 바뀌는 중이라, 정해진 칸(title, date, time, items ...)은 열로 저장하고
나중에 추가될 칸(type, end_date, end_time, memo 등)은 extra(JSON)에 그대로 담아 둔다.
그래서 약속이 바뀌어도 DB 구조를 고치지 않고 프로토타입을 계속 쓸 수 있다.
"""

import json
import os
import sqlite3

DB_PATH = os.environ.get(
    "DB_PATH",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "hello_jarvis.db"),
)

COLUMNS = ("title", "date", "time", "items", "source_conf", "photo")


def _conn():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("""
        CREATE TABLE IF NOT EXISTS events (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            title       TEXT NOT NULL,
            date        TEXT,                    -- YYYY-MM-DD (할 일은 비어 있을 수 있음)
            time        TEXT,                    -- HH:MM 또는 NULL
            items       TEXT NOT NULL DEFAULT '[]',
            source_conf REAL,
            photo       TEXT,                    -- 원본 사진 파일 이름
            extra       TEXT NOT NULL DEFAULT '{}',
            created_at  TEXT DEFAULT (datetime('now', 'localtime'))
        )""")
    return con


def _to_dict(row):
    d = dict(row)
    d["items"] = json.loads(d["items"])
    extra = json.loads(d.pop("extra"))
    extra.update(d)  # 정해진 칸이 extra보다 우선
    return extra


def _split(ev):
    """일정 dict를 (정해진 칸 값들, extra) 로 나눈다."""
    base = {k: ev.get(k) for k in COLUMNS}
    base["items"] = json.dumps(ev.get("items") or [], ensure_ascii=False)
    skip = set(COLUMNS) | {"id", "created_at", "needs_check"}
    extra = {k: v for k, v in ev.items() if k not in skip}
    return base, json.dumps(extra, ensure_ascii=False)


def add(ev):
    base, extra = _split(ev)
    with _conn() as con:
        cur = con.execute(
            "INSERT INTO events (title, date, time, items, source_conf, photo, extra) "
            "VALUES (?,?,?,?,?,?,?)",
            (base["title"], base["date"], base["time"], base["items"],
             base["source_conf"], base["photo"], extra))
        return cur.lastrowid


def get(event_id):
    with _conn() as con:
        r = con.execute("SELECT * FROM events WHERE id=?", (event_id,)).fetchone()
        return _to_dict(r) if r else None


def update(event_id, changes):
    old = get(event_id)
    if old is None:
        return None
    old.update(changes)
    base, extra = _split(old)
    with _conn() as con:
        con.execute(
            "UPDATE events SET title=?, date=?, time=?, items=?, source_conf=?, photo=?, extra=? "
            "WHERE id=?",
            (base["title"], base["date"], base["time"], base["items"],
             base["source_conf"], base["photo"], extra, event_id))
    return get(event_id)


def delete(event_id):
    with _conn() as con:
        cur = con.execute("DELETE FROM events WHERE id=?", (event_id,))
        return cur.rowcount > 0


def between(start=None, end=None):
    """start <= date <= end. 날짜가 없는 항목(할 일)은 범위와 상관없이 함께 돌려준다."""
    start = start or "0000-01-01"
    end = end or "9999-12-31"
    with _conn() as con:
        rows = con.execute(
            "SELECT * FROM events WHERE date IS NULL OR date BETWEEN ? AND ? "
            "ORDER BY date IS NULL, date, time IS NULL, time, title",
            (start, end)).fetchall()
        return [_to_dict(r) for r in rows]
