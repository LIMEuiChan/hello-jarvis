"""ocr_preprocess 테스트 — `python npu/test_ocr_preprocess.py` (cv2·numpy 필요, 보드 .venv에서 돈다)

rec 모델 없이 칸별 확률표를 직접 만들어 ctc_decode()를 확인한다.
"""

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ocr_preprocess import ctc_decode  # noqa: E402

CHARS = ["<blank>", *"0123456789", *"BHhOxX", *":().~", "층", "총", " "]


def probs(*steps):
    """칸마다 (1등 글자, 1등 확률, 2등 글자) — 2등이 나머지 확률을 다 갖는다. 칸 사이에 빈칸을 넣는다."""
    rows = []
    for top, p, second in steps:
        row = np.zeros(len(CHARS), dtype=np.float32)
        row[CHARS.index(top)] = p
        row[CHARS.index(second)] += 1 - p
        rows.append(row)
        blank = np.zeros(len(CHARS), dtype=np.float32)
        blank[0] = 1.0
        rows.append(blank)
    return np.stack(rows)


def text_of(s, second=None):
    """글자마다 확률 0.99로 읽은 확률표. second={위치: 2등 글자}."""
    second = second or {}
    return probs(*[(c, 0.99, second.get(i, "<blank>")) for i, c in enumerate(s)])


def check(name, cond):
    if not cond:
        print(f"  [실패] {name}")
    return 0 if cond else 1


def test_ctc_decode():
    fails = 0
    fails += check("평소에는 1등 글자를 그대로 이어 붙임", ctc_decode(text_of("3h (총"), CHARS)[0] == "3h (총")

    p = probs(("1", 0.98, "<blank>"), ("B", 0.993, "8"), (":", 0.99, "<blank>"), ("0", 0.99, "<blank>"))
    text, conf = ctc_decode(p, CHARS)
    fails += check("앞 숫자·뒤 ':' 사이 영문자는 그 칸에서 가장 높은 숫자로 (1B:0 → 18:0)", text == "18:0")
    fails += check("바꾼 글자의 확률은 고른 숫자의 확률 (평균이 내려감)", conf < 0.8)

    fails += check("숫자 사이 영문자 (2O26 → 2026, 2등이 0)",
                   ctc_decode(text_of("2O26", {1: "0"}), CHARS)[0] == "2026")
    fails += check("뒤가 '.'이어도 바꿈 (1O. → 10.)",
                   ctc_decode(text_of("1O.", {1: "0"}), CHARS)[0] == "10.")
    fails += check("앞에 숫자가 없으면 그대로 (B1층)", ctc_decode(text_of("B1층", {0: "8"}), CHARS)[0] == "B1층")
    fails += check("뒤가 숫자·':'·'.'이 아니면 그대로 (24H))", ctc_decode(text_of("24H)", {2: "8"}), CHARS)[0] == "24H)")
    fails += check("곱하기 x는 그대로 (3x4, 2X2)",
                   ctc_decode(text_of("3x4", {1: "8"}), CHARS)[0] == "3x4"
                   and ctc_decode(text_of("2X2", {1: "8"}), CHARS)[0] == "2X2")
    fails += check("줄 끝 영문자는 그대로 (3h)", ctc_decode(text_of("3h", {1: "8"}), CHARS)[0] == "3h")
    return fails


if __name__ == "__main__":
    total = 0
    for fn in (test_ctc_decode,):
        f = fn()
        total += f
        print(f"{fn.__name__}: {'통과' if f == 0 else f'{f}개 실패'}")
    print(f"\nocr_preprocess 테스트 → {'모두 통과 ✅' if total == 0 else f'실패 {total}개 ❌'}")
    raise SystemExit(1 if total else 0)
