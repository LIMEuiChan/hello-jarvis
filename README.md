# 찰칵캘린더 (Chalkak Calendar)

일정표나 가정통신문 사진을 찍으면 **보드 NPU가 글자를 읽고**, 날짜·시간·준비물을 뽑아 **캘린더 파일(.ics)** 로 만들어 주는 웹 서비스.

- 수업: 기업실무(반도체) 기말 2인 팀 프로젝트
- 하드웨어: Orange Pi 5 Plus + DEEPX DX-M1 NPU
- 모델 변환: PC(WSL Ubuntu 22.04) + DX-COM 2.4.1

## 전체 흐름

```
[사진] → ocr(image)  ──글자 줄 목록──▶  parse(lines) ──일정 목록──▶ [웹 화면 / .ics 파일]
          팀원 A (NPU)        docs/interface.md        팀원 B (해석·웹)
```

## 역할 분담

| 구분 | 팀원 A: NPU·OCR 담당 | 팀원 B: 해석·저장·웹 담당 |
|---|---|---|
| 이름 | (입력) | (입력) |
| GitHub | (입력) | (입력) |
| 핵심 업무 | OCR 모델 ONNX 변환 → DX-COM → 보드 NPU 실행 | 날짜·시간·준비물 추출 규칙, .ics 생성, 웹 화면 |
| 작업 장소 | PC(WSL Ubuntu) + 보드 | 보드(웹 서버) + PC(화면 개발) |
| 결과물 | `ocr(image)` 함수, NPU 처리 시간 측정표 | `parse(lines)` 함수, 웹 페이지, .ics 파일 |
| 테스트 데이터 | 다양한 사진(조명·각도·손글씨) | 날짜 표현 샘플 문장 |

공통: 보드 환경 점검, 시연용 가상 가정통신문 촬영, 발표 자료, 매일 회의록.

## 협업 규칙

1. **교차 리뷰**: 내 코드는 상대방이 PR에서 승인해야 `main`에 합친다
2. **페어 작업**: 30분 넘게 막히면 혼자 붙잡지 않고 둘이 한 화면을 본다
3. **역할 바꿔 보기**: 마지막 날 전에 서로의 코드를 한 번씩 실행·수정해 본다
4. **약속 변경은 이슈로**: `docs/interface.md`를 바꾸려면 이슈를 열고 합의 후 수정한다

## 폴더 구조

```
chalkak-calendar/
├── npu/        # A: OCR 모델 변환·실행 코드 (ocr_fake.py = 약속 형식의 가짜 데이터)
├── parser/     # B: 날짜·일정 추출 규칙 (schedule_parser.py)
├── web/        # B: 웹 화면 (Flask)
├── samples/    # 공통: 테스트용 가상 일정표·가정통신문 사진
└── docs/
    ├── interface.md        # 함수 입출력 약속
    ├── meetings/           # 날짜별 회의록
    ├── troubleshooting.md  # 문제 해결 기록
    └── evidence/           # 협업 사진
```

## 실행해 보기

```bash
# 웹 앱 (가짜 OCR로 전체 흐름 동작)
python3 -m venv venv && source venv/bin/activate
pip install -r web/requirements.txt
python3 web/app.py                 # http://localhost:5000 (보드면 http://보드IP:5000)

# 파서 테스트 (pip 설치 불필요)
cd parser && python3 test_parse.py
```

자세한 내용: 웹은 `web/README.md`, NPU는 `npu/README.md`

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
