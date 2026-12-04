"""진짜 ocr() — 팀원 A가 채운다. 웹은 OCR_BACKEND=npu 로 실행하면 이 파일을 쓴다.

지켜야 할 약속 (docs/interface.md):
    ocr(image_path: str) -> list[dict]
    [{"text": "12월 4일(금) 현장체험학습", "box": [x1, y1, x2, y2], "conf": 0.93}, ...]
    - 위에서 아래 순서로 정렬
    - box는 원본 사진 기준 픽셀 좌표
    - conf는 0~1

할 일 (npu/README.md 참고):
    1. 글자 찾기(det) .dxnn 실행 → 글자 줄 박스들
    2. 박스마다 잘라서 높이 48로 맞추기
    3. 글자 읽기(rec, korean_PP-OCRv5_mobile_rec) 실행 → 글자 번호 목록
    4. 번호 → 글자 바꾸기 (CTC 디코딩: 같은 번호 연속은 하나로, 빈칸 번호는 버림)
    5. 위 형식으로 묶어서 반환
"""


def ocr(image_path):
    raise NotImplementedError(
        "아직 NPU OCR이 연결되지 않았어요. 웹은 OCR_BACKEND=fake 로 실행하거나, "
        "npu/ocr_npu.py 의 ocr() 를 완성해 주세요."
    )
