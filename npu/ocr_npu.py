"""진짜 ocr() — 보드 NPU(DEEPX DX-M1)에서 글자 찾기(det)와 한국어 글자 읽기(rec)를 돌린다.

약속 (docs/interface.md 1절):
    ocr(image_path: str) -> list[dict]
    [{"text": "1. 일시: 2026. 12. 11.(금) 09:00-15:00", "box": [x1, y1, x2, y2], "conf": 0.93}, ...]
    - 위→아래, 같은 줄이면 왼쪽→오른쪽
    - 글자를 하나도 못 찾으면 [], 파일이 없으면 FileNotFoundError, 사진이 아니면 ValueError

모델 (저장소에 없음, 받는 법은 npu/README.md):
    npu/models/ppocr_v5/det_v5_960.dxnn         DEEPX가 변환해 둔 PP-OCRv5 det
    npu/models/korean/korean_rec_w{폭}.dxnn     korean_PP-OCRv5_mobile_rec를 직접 변환 (npu/convert/)
    npu/models/korean/korean_dict.txt
    다른 곳에 두었으면 OCR_MODEL_DIR 환경 변수로 알려 준다.
"""

import os
import threading

import cv2
import numpy as np
import pyclipper  # noqa: F401  det 후처리에서 쓴다. 없으면 첫 요청이 아니라 서버 시작 때 바로 실패하게
from dx_engine import InferenceEngine

from ocr_preprocess import (
    DET_SIZE, MAX_RATIO, REC_WIDTH, crop_quad, ctc_decode, det_boxes, det_input, load_dict,
    quad_to_box, ratio_bucket, reading_order, rec_input, split_line,
)

MODEL_DIR = os.environ.get("OCR_MODEL_DIR", os.path.join(os.path.dirname(os.path.abspath(__file__)), "models"))

# 모델은 import할 때 한 번만 NPU에 올린다 (서버가 요청마다 부르므로)
_det = InferenceEngine(os.path.join(MODEL_DIR, "ppocr_v5", f"det_v5_{DET_SIZE}.dxnn"))
_rec = {
    b: InferenceEngine(os.path.join(MODEL_DIR, "korean", f"korean_rec_w{w}.dxnn"))
    for b, w in REC_WIDTH.items() if b <= MAX_RATIO
}
_chars = load_dict(os.path.join(MODEL_DIR, "korean", "korean_dict.txt"))

# Flask 개발 서버는 요청마다 스레드를 쓰므로 NPU 호출을 한 번에 하나로 묶는다
_lock = threading.Lock()


def _read_image(image_path):
    if not os.path.isfile(image_path):
        raise FileNotFoundError(image_path)
    img = cv2.imread(image_path, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError(f"사진으로 읽을 수 없는 파일: {image_path}")
    return img


def _detect(img):
    """det만 돌려 글자 줄 사각형(네 꼭짓점)들을 읽는 순서대로. _lock 안에서 부른다."""
    det_img, scale = det_input(img)
    prob = _det.run([np.ascontiguousarray(det_img[None])])[0]
    return reading_order(det_boxes(prob, scale, img.shape))


def ocr(image_path):
    """사진 경로를 받아 글자 줄 목록을 돌려준다."""
    img = _read_image(image_path)
    with _lock:
        quads = _detect(img)
        lines = []
        for quad in quads:
            parts, confs = [], []
            for piece, space_before in split_line(crop_quad(img, quad)):
                b = min(ratio_bucket(piece.shape[1], piece.shape[0]), MAX_RATIO)
                out = _rec[b].run([np.ascontiguousarray(rec_input(piece, b)[None])])[0]
                text, conf = ctc_decode(np.squeeze(out, 0), _chars)
                if text:  # 글자가 안 나온 조각의 확률 0이 줄 전체 conf를 끌어내리지 않게
                    # 숫자 사이는 폰트에 따라 간격이 넓어도 띄우지 않는다 ("12"가 "1 2"가 되면 날짜가 깨진다)
                    between_digits = parts and parts[-1][-1:].isdigit() and text[:1].isdigit()
                    parts.append((" " if space_before and not between_digits else "") + text)
                    confs.append(conf)
            text = "".join(parts).strip()
            if text:
                lines.append({"text": text, "box": quad_to_box(quad), "conf": round(min(confs), 2)})
    return lines


if __name__ == "__main__":
    import argparse
    import json
    import sys
    import time

    ap = argparse.ArgumentParser(description="사진 한 장을 NPU OCR로 읽는다")
    ap.add_argument("image")
    ap.add_argument("--quads", metavar="JSON", help="det 사각형(네 꼭짓점)을 저장. 모델 보정 때 convert/2_gen_calib.py --real에 쓴다")
    args = ap.parse_args()

    t0 = time.perf_counter()
    if args.quads:
        with _lock:
            quads = _detect(_read_image(args.image))
        with open(args.quads, "w") as f:
            json.dump([q.tolist() for q in quads], f)
        print(f"사각형 {len(quads)}개 → {args.quads}", file=sys.stderr)
    else:
        result = ocr(args.image)
        print(json.dumps(result, ensure_ascii=False, indent=1))
        print(f"{len(result)}줄, {time.perf_counter() - t0:.2f}초", file=sys.stderr)
