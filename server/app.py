"""헬로 자비스 API 서버 (Flask) — Android 앱(Expo)이 사진을 보내고 결과를 받는 곳.

실행 (저장소 맨 위 폴더에서):
    python server/app.py                 → http://0.0.0.0:5050
환경 변수:
    OCR_BACKEND=fake (기본, 가짜 데이터) / npu (A가 만든 npu/ocr_npu.py)
    PORT=5050                             공용 보드에서 다른 팀과 겹치지 않게
    TODAY=2026-12-01                      "다음 주 수요일" 결과를 고정하고 싶을 때

흐름: 사진(여러 장) → ocr() → parse() → 앱 확인 화면(수락/수정/거절) → 저장 → 캘린더·할 일
"""

import datetime as dt
import os
import re
import sys
import time
import uuid

from flask import Flask, abort, jsonify, request, send_from_directory

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "parser"))
sys.path.insert(0, os.path.join(ROOT, "npu"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import store  # noqa: E402
from schedule_parser import parse  # noqa: E402

OCR_BACKEND = os.environ.get("OCR_BACKEND", "fake")
if OCR_BACKEND == "npu":
    from ocr_npu import ocr  # noqa: E402  (A 담당)
else:
    from ocr_fake import ocr  # noqa: E402

CONF_CHECK = 0.7  # docs/interface.md: 이보다 낮거나 warnings가 있으면 "맞나요?"
UPLOAD_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "uploads")
ALLOWED_EXT = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TIME_RE = re.compile(r"^\d{2}:\d{2}$")

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 40 * 1024 * 1024  # 한 번에 최대 40MB


def today():
    fixed = os.environ.get("TODAY")
    return dt.date.fromisoformat(fixed) if fixed else dt.date.today()


def error(status, message):
    return jsonify({"error": message}), status


@app.after_request
def allow_any_origin(resp):
    # Expo 웹 미리보기에서도 부를 수 있게 (휴대폰 앱은 없어도 됨)
    resp.headers["Access-Control-Allow-Origin"] = "*"
    resp.headers["Access-Control-Allow-Headers"] = "Content-Type"
    resp.headers["Access-Control-Allow-Methods"] = "GET,POST,PATCH,DELETE,OPTIONS"
    return resp


# ---------------------------------------------------------------------------
# 상태 확인
# ---------------------------------------------------------------------------
@app.get("/api/health")
def health():
    return jsonify({"ok": True, "ocr_backend": OCR_BACKEND, "today": today().isoformat()})


# ---------------------------------------------------------------------------
# 사진 → 일정·할 일 후보 (저장은 하지 않음. 앱에서 수락한 것만 POST /api/events 로 저장)
# ---------------------------------------------------------------------------
@app.post("/api/scan")
def scan():
    files = request.files.getlist("photos")
    if not files:
        return error(400, "사진이 없습니다. form-data 'photos' 로 보내 주세요")

    os.makedirs(UPLOAD_DIR, exist_ok=True)
    photos, found_all = [], []
    for i, f in enumerate(files):
        original = os.path.basename((f.filename or "").replace("\\", "/")) or f"photo_{i + 1}.jpg"
        ext = os.path.splitext(original)[1].lower() or ".jpg"
        if ext not in ALLOWED_EXT:
            return error(400, f"지원하지 않는 사진 형식: {ext} (jpg/png만)")
        # 저장 이름: 겹치지 않게 시간을 앞에 붙이고, 원래 이름을 뒤에 남긴다
        # (가짜 OCR이 "two_col", "blank" 같은 이름으로 결과를 고르기 때문)
        stem = re.sub(r"[^0-9A-Za-z_\-]", "", os.path.splitext(original)[0])[:40] or "photo"
        saved = dt.datetime.now().strftime("%Y%m%d_%H%M%S_") + uuid.uuid4().hex[:6] + "_" + stem + ext
        path = os.path.join(UPLOAD_DIR, saved)
        f.save(path)

        t0 = time.perf_counter()
        try:
            lines = ocr(path)
        except ValueError:  # interface.md: 사진으로 읽을 수 없는 파일
            return error(400, f"사진을 읽을 수 없습니다: {original}")
        ocr_ms = round((time.perf_counter() - t0) * 1000, 1)

        for r in parse(lines, today()):
            found_all.append((fill_v02(r), original))
        # interface.md 3절: photo는 올린 사진의 원래 파일 이름
        photos.append({"photo": original, "ocr_ms": ocr_ms, "lines": lines})

    results = merge_same(found_all)
    for r in results:
        r["needs_check"] = r["source_conf"] < CONF_CHECK or bool(r["warnings"])
    results.sort(key=sort_key)
    return jsonify({"ocr_backend": OCR_BACKEND, "photos": photos, "results": results})


def fill_v02(r):
    """parse() 결과에 v0.2 키가 빠져 있으면 채운다.

    파서가 v0.2로 바뀌기 전(type, end_date, end_time 없음)에도 앱이 같은 형식을 받게 하는 임시 장치.
    파서가 v0.2 키를 주면 그 값을 그대로 쓴다.
    """
    r = dict(r)
    r.setdefault("type", "event" if r.get("date") else "todo")
    r.setdefault("date", None)
    r.setdefault("time", None)
    r.setdefault("end_date", None)
    r.setdefault("end_time", None)
    r["items"] = list(r.get("items") or [])
    r["warnings"] = list(r.get("warnings") or [])
    r.setdefault("source_conf", 1.0)
    return r


def merge_same(found):
    """여러 사진에서 같은 항목이 나오면 하나로 합친다 (interface.md v0.2).

    같은 항목: type·제목·날짜·시간이 같음. 준비물·경고·사진은 합치고 source_conf는 더 낮은 값.
    """
    merged = {}
    for r, photo in found:
        key = (r.get("type", "event"), r["title"].replace(" ", ""), r.get("date"), r.get("time"))
        if key not in merged:
            r = dict(r)
            r["photos"] = [photo]
            merged[key] = r
            continue
        m = merged[key]
        m["items"] += [x for x in r.get("items", []) if x not in m["items"]]
        m["warnings"] += [w for w in r.get("warnings", []) if w not in m["warnings"]]
        m["source_conf"] = min(m["source_conf"], r["source_conf"])
        if photo not in m["photos"]:
            m["photos"].append(photo)
    return list(merged.values())


def sort_key(r):
    """일정은 날짜·시간순, 할 일은 그 뒤에 시간순(없으면 이름순)."""
    is_todo = r.get("type") == "todo"
    return (is_todo, r.get("date") or "9999-99-99", r.get("time") or "99:99", r["title"])


# ---------------------------------------------------------------------------
# 저장된 일정
# ---------------------------------------------------------------------------
def _check(ev, partial=False):
    """잘못된 값이 있으면 오류 문장, 괜찮으면 None."""
    if not partial or "title" in ev:
        if not str(ev.get("title") or "").strip():
            return "title(제목)이 비어 있습니다"
    if ev.get("date") and not DATE_RE.match(ev["date"]):
        return "date는 YYYY-MM-DD 형식이어야 합니다"
    if ev.get("time") and not TIME_RE.match(ev["time"]):
        return "time은 HH:MM 형식이어야 합니다"
    if "items" in ev and not isinstance(ev["items"], list):
        return "items는 목록이어야 합니다"
    return None


@app.get("/api/events")
def list_events():
    return jsonify(store.between(request.args.get("from"), request.args.get("to")))


@app.post("/api/events")
def add_events():
    body = request.get_json(silent=True)
    if body is None:
        return error(400, "JSON으로 보내 주세요")
    evs = body
    if isinstance(body, dict):
        evs = body.get("results", body.get("events", body))
    if isinstance(evs, dict):
        evs = [evs]
    for ev in evs:
        msg = _check(ev)
        if msg:
            return error(400, msg)
    ids = [store.add(ev) for ev in evs]
    return jsonify([store.get(i) for i in ids]), 201


@app.patch("/api/events/<int:event_id>")
def edit_event(event_id):
    changes = request.get_json(silent=True) or {}
    msg = _check(changes, partial=True)
    if msg:
        return error(400, msg)
    ev = store.update(event_id, changes)
    return jsonify(ev) if ev else error(404, "없는 일정입니다")


@app.delete("/api/events/<int:event_id>")
def remove_event(event_id):
    return ("", 204) if store.delete(event_id) else error(404, "없는 일정입니다")


@app.get("/uploads/<path:name>")
def uploaded(name):
    if "/" in name or "\\" in name:
        abort(404)
    return send_from_directory(UPLOAD_DIR, name)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5050"))
    print(f"헬로 자비스 API 서버: http://0.0.0.0:{port}  (OCR={OCR_BACKEND})")
    app.run(host="0.0.0.0", port=port)
