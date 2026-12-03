"""가짜 ocr() — 진짜 NPU OCR이 준비되기 전까지 B가 웹·파서를 개발할 때 쓴다.

docs/interface.md 의 ocr() 출력 형식을 그대로 따른다.
진짜 ocr() 가 완성되면 web 쪽 import 한 줄만 바꾸면 된다.
"""

FAKE_LINES = [
    {"text": "가정통신문", "box": [200, 20, 420, 60], "conf": 0.97},
    {"text": "현장체험학습 안내", "box": [150, 80, 470, 112], "conf": 0.95},
    {"text": "일시: 12월 4일(금) 오전 9시", "box": [34, 120, 410, 152], "conf": 0.93},
    {"text": "준비물: 도시락, 우비, 물병", "box": [34, 160, 360, 190], "conf": 0.88},
    {"text": "학부모 상담주간 다음 주 수요일 오후 2시 30분", "box": [34, 220, 560, 252], "conf": 0.66},
    {"text": "12.1O. 겨울방학식", "box": [34, 270, 280, 300], "conf": 0.81},
]


def ocr(image_path):
    """사진 경로를 받아 글자 줄 목록을 돌려준다 (지금은 항상 같은 가짜 데이터)."""
    return [dict(line) for line in FAKE_LINES]


if __name__ == "__main__":
    for line in ocr("samples/아무사진.jpg"):
        print(line)
