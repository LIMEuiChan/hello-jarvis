"""API 서버 테스트 — 서버를 켜지 않고 `python server/test_api.py` 로 실행.

가짜 OCR + 임시 DB로 사진 올리기 → 일정 후보 → 저장 → 조회 → 수정 → 삭제를 한 번에 확인한다.
"""

import contextlib
import io
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
tmp = tempfile.mkdtemp()
os.environ["DB_PATH"] = os.path.join(tmp, "test.db")
os.environ["OCR_BACKEND"] = "fake"
os.environ["TODAY"] = "2026-11-25"
sys.path.insert(0, HERE)

import app as server  # noqa: E402

server.UPLOAD_DIR = os.path.join(tmp, "uploads")
client = server.app.test_client()
fails = 0


def check(name, cond):
    global fails
    print(f"  {'통과' if cond else '[실패]'} {name}")
    if not cond:
        fails += 1


r = client.get("/api/health")
check("상태 확인", r.status_code == 200 and r.json["ocr_backend"] == "fake")

# 사진 2장을 한 번에 올리기
photos = [(io.BytesIO(b"fake-jpg"), "a.jpg"), (io.BytesIO(b"fake-jpg"), "b.jpg")]
r = client.post("/api/scan", data={"photos": photos}, content_type="multipart/form-data")
check("사진 2장 업로드", r.status_code == 200 and len(r.json["photos"]) == 2)
events = r.json["results"]
check("후보가 나옴 (응답 이름은 results)", len(events) > 0)
check("두 사진의 같은 항목은 하나로 합침", all(len(e["photos"]) == 2 for e in events)
      and len({(e["title"], e["date"]) for e in events}) == len(events))
only_events = [e for e in events if e["type"] == "event"]
check("일정은 날짜순, 할 일은 그 뒤 (할 일은 날짜가 없을 수 있음)",
      [e["date"] for e in only_events] == sorted(e["date"] for e in only_events)
      and all(e["type"] == "todo" for e in events[len(only_events):]))
check("확신도 낮으면 '맞나요?' 표시", any(e["needs_check"] for e in events))
check("OCR 처리 시간(ms) 기록", "ocr_ms" in r.json["photos"][0])
check("photo는 원래 파일 이름", [p["photo"] for p in r.json["photos"]] == ["a.jpg", "b.jpg"]
      and events[0]["photos"] == ["a.jpg", "b.jpg"])
V02_KEYS = {"type", "title", "date", "time", "end_date", "end_time", "items",
            "source_conf", "warnings", "photos", "needs_check"}
check("v0.2 키가 전부 있음", all(V02_KEYS <= set(e) for e in events))

r = client.post("/api/scan", data={"photos": [(io.BytesIO(b"x"), "notice_two_col.jpg")]},
                content_type="multipart/form-data")
check("두 단 가짜 데이터도 처리", r.status_code == 200 and len(r.json["photos"][0]["lines"]) == 6)

real_ocr = server.ocr
server.ocr = lambda path: (_ for _ in ()).throw(ValueError("not an image"))
r = client.post("/api/scan", data={"photos": [(io.BytesIO(b"x"), "broken.jpg")]},
                content_type="multipart/form-data")
check("읽을 수 없는 사진은 400 + error", r.status_code == 400 and "error" in r.json)

# 리뷰 1: ocr()가 다른 에러(예: NPU Device not found)를 내도 HTML이 아니라 JSON
server.ocr = lambda path: (_ for _ in ()).throw(RuntimeError("Device not found"))
with contextlib.redirect_stderr(io.StringIO()):  # 서버가 남기는 에러 로그는 테스트 화면에서 숨김
    r = client.post("/api/scan", data={"photos": [(io.BytesIO(b"x"), "a.jpg")]},
                    content_type="multipart/form-data")
check("OCR 다른 에러는 500 + JSON (원인 포함)", r.status_code == 500 and r.is_json
      and "Device not found" in r.json["error"])
server.ocr = real_ocr

# 리뷰 2: 너무 큰 요청도 JSON
server.app.config["MAX_CONTENT_LENGTH"] = 1000
r = client.post("/api/scan", data={"photos": [(io.BytesIO(b"x" * 5000), "big.jpg")]},
                content_type="multipart/form-data")
check("너무 크면 413 + JSON", r.status_code == 413 and r.is_json and "error" in r.json)
server.app.config["MAX_CONTENT_LENGTH"] = server.MAX_MB * 1024 * 1024

# 리뷰 3: 사진은 OCR 뒤 지우고, 내려받는 주소도 없음
left = os.listdir(server.UPLOAD_DIR) if os.path.isdir(server.UPLOAD_DIR) else []
check("OCR 끝난 사진은 서버에 남지 않음", left == [])
r = client.get("/uploads/anything.jpg")
check("사진 내려받기 주소 없음 (404 + JSON)", r.status_code == 404 and r.is_json)
check("기본 실행 주소는 127.0.0.1 (보드 밖에서 바로 못 붙음)", "HOST=127.0.0.1" in server.__doc__)

r = client.post("/api/scan", data={"photos": [(io.BytesIO(b"x"), "notice_blank.jpg")]},
                content_type="multipart/form-data")
check("글자 없는 사진은 빈 결과", r.status_code == 200 and r.json["results"] == []
      and r.json["photos"][0]["lines"] == [])

r = client.post("/api/scan", data={"photos": [(io.BytesIO(b"x"), "a.gif")]},
                content_type="multipart/form-data")
check("지원하지 않는 형식은 거절", r.status_code == 400)

# 수락한 일정만 저장 (첫 번째 후보 + 날짜 없는 할 일 하나)
first = dict(events[0])
r = client.post("/api/events", json={"results": [first, {"title": "체육복 챙기기", "type": "todo"}]})
check("저장", r.status_code == 201 and len(r.json) == 2)
saved_id = r.json[0]["id"]
check("나중에 추가될 칸(type)도 보관", r.json[1].get("type") == "todo")

r = client.post("/api/events", json={"title": "", "date": "2026-12-04"})
check("제목 없으면 거절", r.status_code == 400)
r = client.post("/api/events", json={"title": "x", "date": "12월 4일"})
check("날짜 형식 틀리면 거절", r.status_code == 400)
r = client.post("/api/events", json={"title": "x", "date": "2026-13-45"})
check("없는 날짜(2026-13-45)는 거절", r.status_code == 400)
r = client.post("/api/events", json={"title": "x", "type": "meeting"})
check("type이 event/todo가 아니면 거절", r.status_code == 400)

r = client.get("/api/events?from=2026-12-01&to=2026-12-31")
check("기간 조회 (날짜 없는 할 일도 함께)", any(e["title"] == "체육복 챙기기" for e in r.json))

r = client.patch(f"/api/events/{saved_id}", json={"time": "10:00", "title": "체험학습"})
check("수정", r.status_code == 200 and r.json["time"] == "10:00" and r.json["title"] == "체험학습")

# 리뷰 4: PATCH도 end_date·end_time을 실제 날짜·시간으로 검사
bad = [{"end_date": "아무거나"}, {"date": "2026-13-45"}, {"end_time": "25:00"}, {"time": "9시"},
       {"date": "2026-12-08", "end_date": "2026-12-01"}]
check("PATCH 잘못된 날짜·시간은 모두 400",
      all(client.patch(f"/api/events/{saved_id}", json=b).status_code == 400 for b in bad))
r = client.patch(f"/api/events/{saved_id}", json={"end_date": "2026-12-05", "end_time": "17:00"})
check("PATCH 올바른 끝 날짜·시간은 저장", r.status_code == 200 and r.json["end_time"] == "17:00")

# PR #6 리뷰 후속: PATCH는 저장된 값과 합친 뒤 검사 (보낸 칸만 보면 놓침)
r = client.patch(f"/api/events/{saved_id}", json={"end_date": "2026-12-01"})
check("PATCH end_date만 저장된 date보다 앞으로 → 400", r.status_code == 400)
r = client.patch(f"/api/events/{saved_id}", json={"date": "2026-12-09"})
check("PATCH date만 저장된 end_date보다 뒤로 → 400", r.status_code == 400)
check("거절된 PATCH는 저장 안 됨", client.get("/api/events").json and
      any(e["id"] == saved_id and e["end_date"] == "2026-12-05" for e in client.get("/api/events").json))

r = client.delete(f"/api/events/{saved_id}")
check("삭제", r.status_code == 204)
check("없는 일정 삭제는 404", client.delete(f"/api/events/{saved_id}").status_code == 404)

print(f"\nAPI 테스트 → {'모두 통과 ✅' if fails == 0 else f'실패 {fails}개 ❌'}")
raise SystemExit(1 if fails else 0)
