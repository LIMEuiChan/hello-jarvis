# 헬로 자비스 (Hello Jarvis)

가정통신문이나 일정표 사진을 앱으로 올리면 **보드 NPU가 글자를 읽고**, 날짜·시간·준비물을 뽑아
일정·할 일 후보로 보여 주는 Android 앱. 사용자가 후보마다 수락·수정·거절하면 보드 DB에 저장되어 앱 안 캘린더와 할 일 목록에 표시된다.

- 수업: 기업실무(반도체) 기말 2인 팀 프로젝트
- 하드웨어: PRISCHE V3 (RK3588) + DEEPX DX-M1 NPU (M.2), DX-RT 3.4.2
- 모델 변환: PC(WSL Ubuntu 24.04) + DX-COM 2.4.1

## 전체 흐름

```
[Android 앱] 사진 여러 장
     │  POST /api/scan
     ▼
[보드 서버]  ocr(image) ──글자 줄 목록──▶ parse(lines) ──일정·할 일 후보──┐
              팀원 A (NPU)    docs/interface.md    팀원 B (파서·서버)     │ JSON
     ┌────────────────────────────────────────────────────────────────────┘
     ▼
[Android 앱] 수락 / 수정 / 거절 → 캘린더·할 일 (보드 DB에 저장)
```

함수와 API의 입출력 약속은 `docs/interface.md`에 있다.

## 역할 분담

| 구분 | 팀원 A: NPU·OCR 담당 | 팀원 B: 파서·서버·앱 담당 |
|---|---|---|
| GitHub | mur0327 | LIMEuiChan |
| 핵심 업무 | 글자 찾기(det) 연동·한국어 글자 읽기(rec) 모델 DX-COM 변환 → 보드 NPU 실행 | 날짜·시간·준비물 추출 규칙, 보드 API 서버, Android 앱 화면 |
| 작업 장소 | PC(WSL Ubuntu) + 보드 | PC(앱·서버 개발) + 보드(서버) |
| 결과물 | `ocr(image)` 함수, NPU 처리 시간·정확도 측정 | `parse(lines)` 함수, `/api/scan` 서버, Android 앱 |
| 테스트 데이터 | 실제 안내문 사진, 정답을 아는 시험 페이지 | 날짜 표현 샘플 문장, 가짜 OCR 데이터 |

공통: 보드 환경 점검, 시연용 가상 가정통신문 촬영, 발표 자료, 매일 회의록.

## 협업 규칙

1. **교차 리뷰**: 내 코드는 상대방이 PR에서 승인해야 `main`에 합친다
2. **페어 작업**: 30분 넘게 막히면 혼자 붙잡지 않고 둘이 한 화면을 본다
3. **역할 바꿔 보기**: 마지막 날 전에 서로의 코드를 한 번씩 실행·수정해 본다
4. **약속 변경은 이슈로**: `docs/interface.md`를 바꾸려면 이슈를 열고 합의 후 수정한다

## 폴더 구조

```
hello-jarvis/
├── app/        # B: Android 앱 (Expo)
├── server/     # B: 보드 API 서버 (Flask, POST /api/scan)
├── parser/     # B: 날짜·일정 추출 규칙 (schedule_parser.py)
├── npu/        # A: OCR (ocr_npu.py = 보드 NPU, ocr_fake.py = 약속 형식의 가짜 데이터)
└── docs/
    ├── interface.md        # 함수·API 입출력 약속
    ├── meetings/           # 날짜별 회의록
    ├── troubleshooting.md  # 문제 해결 기록
    └── evidence/           # 협업·결과 증거 사진
```

## 실행해 보기

저장소 맨 위 폴더에서:

```bash
# 파서 테스트 (pip 설치 불필요)
python parser/test_parse.py

# 서버 (가짜 OCR로 전체 흐름 동작)
pip install flask                  # 보드에서는 venv 안에서
python server/test_api.py          # 서버를 켜지 않고 API 테스트
python server/app.py               # http://127.0.0.1:5050

# 앱 (폰의 Expo Go로 QR 찍기)
cd app && npm install && npx expo start
```

보드 NPU로 진짜 OCR을 돌리려면 보드 `.venv`로 `OCR_BACKEND=npu .venv/bin/python server/app.py`. 보드 설정과 모델 준비는 `npu/README.md`.
자세한 내용: 서버는 `server/README.md`, 앱은 `app/README.md`.

## Git 규칙

| 항목 | 규칙 | 예시 |
|---|---|---|
| 브랜치 | `main`은 항상 실행되는 상태, 작업은 기능별 브랜치 | `feat/ocr-npu`, `feat/parser`, `fix/dxcom-shape` |
| 커밋 메시지 | `종류: 내용 (#이슈번호)` | `fix: OCR 입력 크기 640으로 고정 (#3)` |
| 커밋 종류 | feat(기능), fix(수정), docs(문서), test(테스트) | `docs: Day2 회의록` |
| PR | 상대방 승인 1건 필수, 리뷰 코멘트 최소 1개 | |
| 이슈 | 트러블은 `trouble`, 약속 변경은 `interface`, 할 일은 `task`. 템플릿으로 열면 라벨이 자동으로 붙는다. 해결 커밋에서 번호로 연결 | `[트러블] DX-COM 변환 실패` |

- 커밋은 **각자 자기 계정으로**. 페어 작업은 메시지 끝에 `Co-authored-by: 이름 <이메일>`
- 보드 비밀번호, 실제 학교명·아이 이름은 저장소에 올리지 않는다

## 사용한 도구

- 코드 초안과 문서 정리에 AI 도우미(Claude)를 사용했고, 실행·검증·수정은 팀원이 직접 했다
