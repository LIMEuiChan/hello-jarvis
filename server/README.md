# server/ — 헬로 자비스 API 서버 (B 담당)

Android 앱(Expo)이 사진을 보내면 `ocr()` → `parse()`를 거쳐 일정·할 일 후보를 돌려주고,
사용자가 수락한 항목을 SQLite에 저장·조회하는 Flask 서버. 형식은 `docs/interface.md` v0.2를 따른다.

## 실행

저장소 맨 위 폴더(`README.md`가 있는 곳)에서:

```bash
pip install flask                 # 보드에서는 venv 안에서 (PEP 668)
python server/test_api.py         # 서버를 켜지 않고 API 전체 테스트
python server/app.py              # http://127.0.0.1:5050, 가짜 OCR
```

| 환경 변수 | 기본값 | 뜻 |
|---|---|---|
| `OCR_BACKEND` | `fake` | `npu`로 바꾸면 A의 `npu/ocr_npu.py` 사용 |
| `PORT` | `5050` | 공용 보드에서 다른 팀과 겹치면 바꾸기 |
| `TODAY` | 오늘 | `2026-12-08`처럼 고정하면 "다음 주 수요일" 결과가 항상 같음 (시연용) |
| `HOST` | `127.0.0.1` | 보드에서는 그대로 (폰은 SSH 터널로 붙음). PC에서 폰으로 바로 시험할 때만 `0.0.0.0` |
| `KEEP_UPLOADS` | 없음 | `1`이면 올린 사진을 지우지 않음 (디버깅용). 기본은 OCR 뒤 삭제 |

- Windows cmd: `set OCR_BACKEND=npu` 후 실행 / PowerShell: `$env:OCR_BACKEND="npu"`
- 리눅스(보드): `OCR_BACKEND=npu python server/app.py`

## API

| 요청 | 하는 일 |
|---|---|
| `GET /api/health` | 서버 상태, OCR 종류, 기준 날짜 |
| `POST /api/scan` | 사진(form-data `photos`, 여러 장) → 일정·할 일 후보. **저장하지 않음** |
| `GET /api/events?from=YYYY-MM-DD&to=YYYY-MM-DD` | 저장된 항목 조회 (날짜 없는 할 일도 함께) |
| `POST /api/events` | 수락한 항목 저장. `{"results": [...]}`, `{"events": [...]}`, 목록, 항목 하나 모두 가능 |
| `PATCH /api/events/<id>` | 수정 (바꿀 칸만 보내면 됨. 예: `{"done": true}`) |
| `DELETE /api/events/<id>` | 삭제 |

### `POST /api/scan` (interface.md 3절)

```json
{
  "ocr_backend": "fake",
  "photos": [{"photo": "notice_01.jpg", "ocr_ms": 12.3, "lines": [ ...ocr() 출력... ]}],
  "results": [
    {"type": "event", "title": "현장체험학습", "date": "2026-12-04", "time": "09:00",
     "end_date": null, "end_time": null, "items": ["도시락", "우비"],
     "source_conf": 0.88, "warnings": [], "photos": ["notice_01.jpg"], "needs_check": false}
  ]
}
```

- `photo`, `photos`는 **올린 사진의 원래 파일 이름**. 서버는 겹치지 않게 `시간_랜덤_원래이름`으로 저장한다
- 여러 장: 사진마다 `ocr()` → `parse()` 후 한 목록으로 모은다. `type`·제목·날짜·시간이 같으면 하나로 합치고, `items`·`warnings`·`photos`는 합치고(같은 값은 한 번), `source_conf`는 더 낮은 값
- `needs_check`: `source_conf < 0.7`이거나 `warnings`가 있으면 `true`
- 정렬: 일정은 날짜·시간순, 할 일은 그 뒤
- 에러는 항상 JSON `{"error": "이유"}`
  - 400: 사진 없음, 형식 안 맞음(jpg/png/webp/bmp), 읽을 수 없는 사진(`ocr()`의 `ValueError`)
  - 413: 40MB 초과
  - 500: `ocr()`의 그 밖의 에러(예: NPU `Device not found`). 원인이 `error`에 들어가고, 서버 터미널에는 자세한 로그
- 올린 사진은 OCR이 끝나면 지운다 (안내문에 개인정보가 있을 수 있음)
- `ocr_backend`는 문서에 없는 추가 키 (앱 화면에 어느 OCR을 썼는지 보여 주는 용도)

### 파서 v0.2 전 임시 장치

지금 파서(PR #2)는 v0.1 형식이라 `type`, `end_date`, `end_time`을 주지 않는다.
서버의 `fill_v02()`가 빠진 키를 채워서(날짜 있으면 `event`, 없으면 `todo`) 앱은 항상 v0.2 형식을 받는다.
파서가 v0.2 키를 주기 시작하면 그 값을 그대로 쓴다.

## 저장 구조

정해진 칸(title, date, time, items, source_conf, photo)은 열로, 나머지(type, end_date, end_time, photos, done 등)는
`extra`(JSON)에 그대로 저장한다. 약속이 바뀌어도 DB 구조를 고치지 않고 쓸 수 있다.
DB 파일(`server/data/`)과 올린 사진(`server/uploads/`)은 `.gitignore`로 저장소에서 뺀다.
저장할 때 `date`·`end_date`는 실제 있는 날짜, `time`·`end_time`은 00:00~23:59인지, `type`은 `event`/`todo`인지 검사한다.
