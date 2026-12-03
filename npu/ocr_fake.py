"""가짜 ocr() — 진짜 NPU OCR이 준비되기 전까지 B가 앱·파서를 개발할 때 쓴다.

docs/interface.md 의 ocr() 약속(출력 형식, 실패할 때 동작)을 그대로 따른다.
진짜 ocr() 가 완성되면 import 한 줄만 바꾸면 된다.

사진 내용은 읽지 않고, 파일 이름으로 돌려줄 가짜 결과를 고른다.
    이름에 "two_col" 이 들어 있으면 → 두 단 편집 안내문 (FAKE_LINES_TWO_COL)
    이름에 "blank" 가 들어 있으면   → 글자 없음 []
    그 밖의 이름                    → 한 단 안내문 (FAKE_LINES)
파일이 실제로 없으면 진짜 ocr() 처럼 FileNotFoundError 를 낸다.
"""

import os

# 한 단 안내문: OCR 오인식(1O), 상대 날짜, 낮은 conf, 날짜 없는 할 일 포함
FAKE_LINES = [
    {"text": "가정통신문", "box": [200, 20, 420, 60], "conf": 0.97},
    {"text": "현장체험학습 안내", "box": [150, 80, 470, 112], "conf": 0.95},
    {"text": "일시: 12월 4일(금) 오전 9시", "box": [34, 120, 410, 152], "conf": 0.93},
    {"text": "준비물: 도시락, 우비, 물병", "box": [34, 160, 360, 190], "conf": 0.88},
    {"text": "학부모 상담주간 다음 주 수요일 오후 2시 30분", "box": [34, 220, 560, 252], "conf": 0.66},
    {"text": "12.1O. 겨울방학식", "box": [34, 270, 280, 300], "conf": 0.81},
    {"text": "참가 동의서 회신", "box": [34, 320, 250, 350], "conf": 0.90},
]

# 두 단 안내문: 위→아래, 같은 줄이면 왼쪽→오른쪽으로 정렬돼서 두 단 줄이 번갈아 섞인다
# 왼쪽 단 x: 30~300, 오른쪽 단 x: 330~600
FAKE_LINES_TWO_COL = [
    {"text": "12월 8일(화) 성과공유회 전시회", "box": [30, 100, 300, 132], "conf": 0.94},
    {"text": "12월 23일(수) 겨울방학식", "box": [330, 100, 560, 132], "conf": 0.92},
    {"text": "10:00~17:00", "box": [30, 140, 180, 170], "conf": 0.91},
    {"text": "오전 11시", "box": [330, 140, 450, 170], "conf": 0.89},
    {"text": "준비물: 작품 설명 카드", "box": [30, 180, 280, 210], "conf": 0.86},
    {"text": "준비물: 실내화 가방", "box": [330, 180, 540, 210], "conf": 0.87},
]


def ocr(image_path):
    """사진 경로를 받아 글자 줄 목록을 돌려준다 (가짜 데이터)."""
    if not os.path.isfile(image_path):
        raise FileNotFoundError(image_path)

    name = os.path.basename(image_path)
    if "blank" in name:
        return []
    if "two_col" in name:
        return [dict(line) for line in FAKE_LINES_TWO_COL]
    return [dict(line) for line in FAKE_LINES]


if __name__ == "__main__":
    import sys

    path = sys.argv[1] if len(sys.argv) > 1 else __file__
    for line in ocr(path):
        print(line)
