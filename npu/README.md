# npu/ — 팀원 A: OCR을 보드 NPU에서 돌리기

`ocr(image_path)` 하나를 만든다. 출력 형식은 `docs/interface.md` 1절.
서버는 `OCR_BACKEND=npu`로 켜면 `ocr_npu.py`를, 아니면 `ocr_fake.py`(가짜 데이터)를 쓴다.

| 파일 | 하는 일 |
|---|---|
| `ocr_npu.py` | 진짜 `ocr()`. 보드 NPU에서 det → rec |
| `ocr_preprocess.py` | 자르기·크기 맞추기·det 후처리·CTC 디코딩. `dx_engine` 없이 돌아서 PC 변환 스크립트와 같이 쓴다 |
| `ocr_fake.py` | 가짜 `ocr()`. 파일 이름으로 한 단(기본) / 두 단(`two_col`) / 표 있는 안내문(`table`) / 빈 결과(`blank`)를 고른다 |
| `bench_cpu_npu.py` | 같은 사진을 NPU와 보드 CPU로 돌려 속도·CPU 사용·정확도 비교 |
| `convert/` | 한국어 rec 모델을 `.dxnn`으로 만드는 스크립트 (PC/WSL) |

## OCR은 모델 2개가 이어 달리기를 한다

```
사진 ─▶ [글자 찾기 det] ─▶ 글자 줄 사각형들 ─▶ 줄마다 잘라 펴기 ─▶ [글자 읽기 rec] ─▶ "1. 일시: 12. 11.(금) 09:00-15:00"
         DEEPX 변환 모델 그대로                  (긴 줄은 나눠서)       한국어 모델을 직접 변환
```

- det는 언어와 상관없이 "여기 글자가 있다"만 찾는다. DEEPX가 변환해 둔 PP-OCRv5 det(960×960)를 그대로 쓴다
- rec는 언어마다 모델이 따로 있다. DEEPX 예제의 rec 사전(18383자)에는 한글이 '오', '으' 두 글자뿐이라
  `korean_PP-OCRv5_mobile_rec`(Apache-2.0, 사전 11945자 중 한글 11172자)를 직접 변환했다
- rec 입력은 높이 48에 폭이 120 / 240 / 480 / 720 중 하나다. 줄의 가로/세로 비율로 고르고,
  비율이 17을 넘는 긴 줄은 글자 사이에서 잘라 나눠 읽는다 (#11, #15). 15~17은 자르지 않고 가로로 조금 줄여 폭 720에 넣는다
- 정규화는 컴파일할 때 NPU 안으로 들어가서, 두 모델 모두 입력이 `uint8` NHWC다

## 보드에서 쓰기

### 1. 파이썬 환경 (#9)

보드에는 C++ 런타임만 설치돼 있어서 `dx_engine`을 소스에서 설치해야 한다.

```bash
cd ~/hello-jarvis
python3 -m venv .venv && source .venv/bin/activate
pip install ~/deepx/dx_rt/python_package                  # dx_engine
pip install numpy opencv-python-headless pyclipper flask  # flask는 서버용
```

NPU 드라이버가 안 올라와 있으면 `dxrt-cli -s`가 `Device not found`를 낸다. `sudo modprobe dxrt_driver` (#8)

### 2. 모델 (저장소에 없음, `npu/models/`는 `.gitignore`)

```
npu/models/
├── ppocr_v5/det_v5_960.dxnn        DEEPX 배포 모델
└── korean/
    ├── korean_rec_w{120,240,480,720}.dxnn
    └── korean_dict.txt
```

- det: DEEPX 예제(`dx-agent-dev-showcase/paddleocr-video-ocr`)의 `setup.sh`가 받는 묶음에 들어 있다
  ```bash
  mkdir -p npu/models/ppocr_v5 npu/models/korean
  curl -fSL --retry 15 --retry-all-errors -C - \
    https://sdk.deepx.ai/res/assets/dx_baidu_PPOCR/server.tar.gz -o /tmp/ppocr_server.tar.gz
  tar -xzf /tmp/ppocr_server.tar.gz -C npu/models/ppocr_v5
  ```
- 한국어 rec: 아래 "모델 만드는 법"으로 PC에서 만들어 `scp`로 옮긴다
- 다른 곳에 두었으면 `OCR_MODEL_DIR=/경로/models`로 알려 준다

### 3. 실행

```bash
python npu/ocr_npu.py 사진.jpg                       # 글자 줄 목록(JSON)과 걸린 시간
OCR_BACKEND=npu python server/app.py                # 서버에 연결
```

DEEPX 예제 코드는 DEEPX 전용 라이선스(무단 공유 금지)라 이 저장소에 복사하지 않았다.
det 후처리는 PaddleOCR(Apache-2.0)의 DB 후처리와 같은 순서로 `ocr_preprocess.py`에 직접 구현했다.

## 모델 만드는 법 (PC/WSL, x86)

DX-COM은 x86에서만 돈다. Ubuntu 24.04(WSL)에서 확인했다.

| 단계 | 스크립트 | 하는 일 |
|---|---|---|
| 1 | `convert/1_get_model.py` | Hugging Face에서 받아 Paddle → ONNX, 글자 사전 뽑기 |
| 2 | `convert/2_gen_calib.py` | 보정(calibration) 이미지를 폭마다 150장 만들기 |
| 3 | `convert/3_compile.py` | 폭마다 입력 크기를 고정하고 DX-COM으로 `.dxnn` 만들기 |

```bash
# 변환용 venv (1, 2단계)
pip install huggingface_hub paddlepaddle paddle2onnx onnx onnxruntime pyyaml opencv-python-headless pillow
sudo apt install fonts-noto-cjk
python npu/convert/1_get_model.py              # --cpu-det: CPU 비교용 det 원래 모델도 받기
python npu/convert/2_gen_calib.py --real 사진.jpg 사진_quads.json   # --real은 여러 번 줄 수 있다

# DX-COM venv (3단계). 휠은 보드 ~/deepx/dx_com_whl_v2.4.1.tar.gz 안에 파이썬 버전별로 있다
pip install dx_com-2.4.1-cp312-cp312-manylinux_2_31_x86_64.whl
python npu/convert/3_compile.py
ssh <보드> mkdir -p hello-jarvis/npu/models/korean
scp npu/convert/work/out/w*/korean_rec_w*.dxnn npu/models/korean/korean_dict.txt <보드>:hello-jarvis/npu/models/korean/
```

보정 이미지는 8비트 양자화의 값 범위를 정하는 샘플이다. 실제 입력과 비슷해야 정확도가 덜 깎이므로,
안내문에 나올 법한 문장을 한글 폰트 여러 개로 그리고, 실제 안내문 사진에서 자른 줄을 섞는다.
실습 때 YOLO는 `bus.jpg` 한 장으로 보정했다.

실제 사진 줄은 아래 결과처럼 정확도를 꽤 올린다. 사진의 det 사각형은 보드에서 뽑아 PC로 가져온다.

```bash
python npu/ocr_npu.py 사진.jpg --quads 사진_quads.json      # 보드에서
```

저작권이 있는 사진과 사각형 파일은 저장소에 올리지 않는다.

## 1일차 결과 (2026-12-04, 보드 PRISCHE V3 + DX-M1, DXRT 3.4.2)

사진 두 장으로 쟀다.

- 실제 초등학교 가정통신문 사진 1장 (992×1403, 글자 줄 54개). 저작권 때문에 저장소에 없다
- 정답을 아는 시험 페이지 1장 (992×1403, 13줄). 안내문 문장을 폰트로 그렸다. 실제 사진보다 깨끗해서 품질의 상한에 가깝다

오류율은 글자 단위 편집 거리를 정답 글자 수로 나눈 값이다.
시험 페이지를 읽은 결과(왼쪽 det 박스, 오른쪽 읽은 글자)는 `docs/evidence/2026-12-04_npu_ocr_test_page.png`.

### det: 960을 쓴다

| 모델 | 시험 페이지 줄 | 오류율 | 띄어쓰기 빼고 | 실제 안내문 한 장 |
|---|---|---|---|---|
| det_v5_640 | 12 / 13 | 17.4% | 12.5% | 1.76초 |
| det_v5_960 | 13 / 13 | 7.6% | 1.0% | 2.22초 |

640은 페이지 전체를 크게 줄여서, 글자 높이 22픽셀짜리 줄이 확률 지도에서 3픽셀 두께가 되고
후처리의 최소 크기 조건에 걸려 통째로 빠졌다. 휴대폰 사진은 더 크므로 더 많이 빠질 수 있다.
실제 안내문에서는 둘 다 54~55줄을 찾아서 이 차이가 보이지 않았다.

### rec: 긴 줄은 나눠 읽고, 배경색으로 덧대고, 보정에 실제 사진 줄을 섞는다

지금 쓰는 설정의 시험 페이지 오류율은 7.1%, 띄어쓰기 빼고 1.0%다.
아래는 그 설정에 이르기까지 한 가지씩 바꿔 가며 잰 결과다.

| 바꾼 것 | 전 | 후 | 무엇으로 쟀나 |
|---|---|---|---|
| 긴 줄(비율 15 초과)을 잘라 폭 720 이하로 읽기 (#11) | 20.9% | 2.3% | 실제 안내문, PC CPU 결과 대비, 띄어쓰기 빼고 |
| 자른 자리 띄어쓰기를 빈 열 폭(줄 높이의 0.35배 이상)으로 판단 | 8.4% | 7.6% | 시험 페이지 오류율 |
| 보정에 실제 안내문 줄 54개를 섞기 (합성만 → 섞기) | 2.3% | 1.0% | 시험 페이지, 띄어쓰기 빼고 (회색 덧대기 때) |
| 덧대기를 회색(114) → 줄 배경색, 보정도 같은 방식으로 다시 | 11줄 | 0줄 | 실제 자료 5장 268줄 중 끝에 없는 "L"이 붙은 줄 |
| 비율 17까지는 자르지 않기 (자르기 시작: 비율 12 → 17) (#15) | 1.3% | 1.0% | 시험 페이지, 띄어쓰기 빼고 |

- 폭 1200·1680 모델은 8비트 양자화 뒤 긴 줄에서 글자를 절반 넘게 놓쳤다 (#11)
- 회색으로 덧대면 글자와 회색의 경계를 "L"로 읽어 `14:00~14:30L` 같은 줄이 생겼고, 파서가 이를 제목 "L"인 할 일로 만들었다.
  배경색으로 바꾼 뒤 시험 페이지 오류율(띄어쓰기 빼고)은 1.0% → 1.3%로, 300자 중 한 글자쯤 차이다
- 숫자 사이는 간격이 넓어도 띄어쓰기를 넣지 않는다. 넣으면 "12."가 "1 2."가 되어 날짜가 깨진다
- 전에는 비율 12부터 잘랐다. "2026. 12. 1."처럼 점 뒤에 빈칸이 있으면 그 빈칸에서 잘리고, rec가 조각 끝의 점을 못 읽어
  "202612.1."이 됐다 (실제 자료 5장의 날짜 줄 4개). 15~17을 가로로 줄여(최대 88%) 폭 720에 넣어도 오류율은 오르지 않아서 17부터 자른다.
  자른 조각 가장자리를 배경색으로 덧대거나 조각끼리 조금 겹치게 자르는 방법도 재 봤다. 비율 17이 넘는 줄의 점은 여전히 빠졌고, 겹치면 글자가 두 번 나왔다
- 남은 오류는 대부분 띄어쓰기다 ("2026학년도3학년", "1.일시:")

### NPU vs 보드 CPU

같은 사진, 같은 전처리로 NPU(8비트 `.dxnn`)와 보드 CPU(onnxruntime, 32비트 원래 모델, 8코어)를 비교했다.
CPU 쪽 det는 DEEPX 모델의 원래 모델인 PP-OCRv5 server det다. 3번 돌린 중앙값이고, 측정은 `bench_cpu_npu.py`.

| 사진 | | det | rec | 한 장 | CPU를 쓴 시간 |
|---|---|---|---|---|---|
| 실제 안내문 (54줄) | NPU | 0.26초 | 1.33초 | **1.6초** | 2.3초 (8코어 중 약 15%) |
| | CPU | 6.27초 | 5.29초 | 11.6초 | 91.2초 (8코어 거의 전부) |
| 시험 페이지 (13줄) | NPU | 0.26초 | 0.54초 | **0.8초** | 0.9초 |
| | CPU | 5.83초 | 1.81초 | 7.6초 | 59.4초 |

- 한 장이 약 7배 빠르다. det는 20배가 넘고, rec는 줄마다 작은 모델을 여러 번 불러서 3~4배다
- CPU로 돌리면 8코어를 10초 넘게 거의 다 써서, 같은 보드의 서버·파서가 함께 느려진다. NPU는 CPU가 할 일을 약 40분의 1로 줄인다
- 사진 10장이면 CPU는 2분 가까이 걸려 앱의 응답 대기 시간(120초)에 닿는다
- 정확도: 시험 페이지에서 NPU는 오류율 7.6%(띄어쓰기 빼고 1.3%), CPU는 14.4%(3.0%)였다 (12/04, 줄 자르기 기준을 바꾸기 전).
  det 박스를 똑같이 맞춰도 비슷해서 차이는 rec에서 나온다. 대부분 띄어쓰기이고, 32비트 원래 모델이 띄어쓰기를 더 자주 뺐다.
  페이지 한 장(약 300자) 결과라 "8비트로 바꿔도 정확도가 떨어지지 않았다"까지만 말할 수 있다
- NPU 온도: 대기 71~72°C, 측정을 연달아 돌리는 동안 78~85°C

### 휴대폰으로 찍은 사진

시험 페이지를 A4로 출력해 휴대폰(4000×3000)으로 세 장 찍었다. 앱처럼 500만 화소로 줄여서 읽었다.

| 찍은 방법 | 찾은 줄 | 오류율 | 띄어쓰기 빼고 | 한 장 |
|---|---|---|---|---|
| 손에 들고 살짝 기울임 (종이가 휨, 손가락) | 13 / 13 | 13.6% | 1.7% | 0.65초 |
| 정면 가까이 | 13 / 13 | 13.0% | 2.0% | 0.70초 |
| 비스듬히 많이 기울임 (위쪽이 멀어 흐림) | 13 / 13 | 12.5% | 7.9% | 0.66초 |

- 찍은 사진도 깨끗한 시험 페이지(띄어쓰기 빼고 1.0%)와 비슷하다. 남은 오류는 대부분 띄어쓰기다
- 많이 기울인 사진은 처음에 56.8%였다. 글자보다 줄 순서가 문제였다. 비스듬한 긴 줄은 오른쪽 끝이 들려서,
  상자의 가장 높은 점으로 정렬하면 바로 위 짧은 줄보다 앞섰다. 줄 기울기만큼 되돌린 뒤 상자 가운데 높이로 정렬하게 고쳤다
- 이런 사진은 긴 변 1600으로 줄여도 비슷했다. 줄였을 때 크게 나빠진 건 세로로 긴 폰 화면 캡처(1080×2520)였다 (#14)

## 남은 일

- 실제 안내문 사진으로 `parse()`까지 거친 일정 추출 결과 재기 (파서 v0.3, #15)
