"""OCR 전처리·후처리 — dx_engine 없이 돌아가는 부분.

보드의 ocr_npu.py와 PC(WSL)의 모델 변환 스크립트(npu/convert/)가 같이 쓴다.
보정할 때와 실행할 때 전처리가 같아야 양자화 뒤 정확도가 덜 깎이므로, 한 곳에 둔다.

    사진 ─▶ det_input() ─▶ [det NPU] ─▶ det_boxes() ─▶ 글자 줄 사각형들
         ─▶ crop_quad() ─▶ split_line() ─▶ rec_input() ─▶ [rec NPU] ─▶ ctc_decode()
"""

import cv2
import numpy as np

# ---------------------------------------------------------------------------
# rec 폭 구간: 줄 이미지의 가로/세로 비율 → 입력 폭 (높이는 48 고정)
# ---------------------------------------------------------------------------
REC_HEIGHT = 48
# 키는 그 폭이 덧대지 않고 담을 수 있는 최대 비율(폭/48). 120만 2.5라 비율 2.5~3 줄이 눌리지 않게 240으로 간다
REC_WIDTH = {2.5: 120, 5: 240, 10: 480, 15: 720, 25: 1200, 35: 1680}
# 1200·1680 모델은 8비트 양자화 뒤 글자를 많이 놓쳐서(#11) 긴 줄은 잘라 폭 720 이하로 읽는다
MAX_RATIO = 15
# 비율 15~17 줄은 자르지 않고, 가로를 최대 88%까지 줄여 폭 720에 넣는다 (#15).
# 자르면 "2026. 12."의 점 뒤 빈칸에서 잘리기 쉽고, rec가 조각 끝의 점을 못 읽어 "202612."가 된다.
# 가로를 이만큼 줄여도 시험 페이지·폰 사진의 오류율은 오르지 않았다.
SPLIT_RATIO = 17


def ratio_bucket(w, h):
    """줄 이미지의 가로/세로 비율이 들어가는 가장 작은 구간."""
    r = w / max(h, 1)
    for b in REC_WIDTH:
        if r <= b:
            return b
    return max(REC_WIDTH)


def crop_quad(img, quad):
    """네 꼭짓점(왼위, 오위, 오아, 왼아) 사각형을 반듯한 직사각형 이미지로 잘라 낸다."""
    q = np.asarray(quad, dtype=np.float32)
    w = int(round(max(np.linalg.norm(q[0] - q[1]), np.linalg.norm(q[2] - q[3]))))
    h = int(round(max(np.linalg.norm(q[0] - q[3]), np.linalg.norm(q[1] - q[2]))))
    w, h = max(w, 1), max(h, 1)
    m = cv2.getPerspectiveTransform(q, np.float32([[0, 0], [w, 0], [w, h], [0, h]]))
    out = cv2.warpPerspective(img, m, (w, h), borderMode=cv2.BORDER_REPLICATE)
    # 세로로 긴 상자는 세로쓰기로 보고 눕힌다
    return np.rot90(out) if h / w >= 1.5 else out


SPACE_GAP = 0.35  # 자른 자리의 빈 열이 줄 높이의 이만큼 이상이면 띄어쓰기로 본다


def split_line(line, max_ratio=MAX_RATIO, split_ratio=SPLIT_RATIO):
    """비율이 split_ratio를 넘는 줄을 글자 사이 빈틈에서 잘라 (조각, 앞에 띄어쓰기가 있는지) 목록으로 돌려준다.

    조각 수는 조각마다 비율이 max_ratio 이하가 되게 정하고, 자를 자리는 이상적인 위치 ±20% 안에서
    세로 잉크 합이 가장 작은 열(=글자 사이)로 고른다. 그래도 split_ratio를 넘는 조각은 다시 자른다.
    자른 자리는 대개 단어 사이라, 앞 조각 끝과 뒤 조각 시작에 걸친 띄어쓰기는 rec가 볼 수 없다.
    그래서 자른 자리의 빈 열 폭으로 띄어쓰기를 따로 판단한다.
    """
    h, w = line.shape[:2]
    if w / h <= split_ratio:
        return [(line, False)]
    k = int(np.ceil(w / h / max_ratio))
    ink = (255 - cv2.cvtColor(line, cv2.COLOR_BGR2GRAY).astype(np.float32)).sum(0)
    blank = ink <= ink.min() + 0.15 * (np.percentile(ink, 90) - ink.min())
    cuts, start, slack = [], 0, int(0.2 * w / k)
    for i in range(1, k):
        ideal = int(w * i / k)
        lo, hi = max(start + 1, ideal - slack), min(w - 1, ideal + slack)
        cuts.append(lo + int(np.argmin(ink[lo:hi])) if hi > lo else ideal)
        start = cuts[-1]

    def gap_at(x):
        a = b = x
        while a > 0 and blank[a - 1]:
            a -= 1
        while b < w - 1 and blank[b + 1]:
            b += 1
        return (b - a + 1) if blank[x] else 0

    edges = [0] + cuts + [w]
    spaces = [False] + [gap_at(x) >= SPACE_GAP * h for x in cuts]
    out = []
    for (a, b), space in zip(zip(edges, edges[1:]), spaces):
        if b - a <= 2:
            continue
        piece = line[:, a:b]
        if b - a > max_ratio * h:
            sub = split_line(piece, max_ratio)
            out.append((sub[0][0], space))
            out.extend(sub[1:])
        else:
            out.append((piece, space))
    return out


def rec_input(line, bucket):
    """오른쪽을 줄의 배경색으로 덧대 비율을 맞춘 뒤 48×W로 줄인 uint8 HWC (BGR).

    회색(114)으로 덧대면 글자와 회색의 경계를 NPU rec가 "L"로 읽는 일이 잦아서 배경색으로 덧댄다.
    보정 이미지도 이 함수로 만들므로 덧대는 방식을 바꾸면 모델을 다시 컴파일해야 한다.
    /255와 (x-0.5)/0.5 정규화는 컴파일 때 NPU 안으로 들어갔으므로 여기서 하지 않는다.
    """
    W = REC_WIDTH[bucket]
    h, w = line.shape[:2]
    target = W / REC_HEIGHT
    if w / h < target:
        line = cv2.copyMakeBorder(line, 0, 0, 0, int(h * target) - w, cv2.BORDER_CONSTANT,
                                  value=_background(line))
    return cv2.resize(line, (W, REC_HEIGHT), interpolation=cv2.INTER_LINEAR)


def _background(line):
    """줄 이미지의 맨 위·맨 아래 픽셀 중 밝기가 가운데인 색 (글자보다 배경이 많이 걸리는 자리)."""
    border = np.concatenate([line[0], line[-1]]).astype(np.int32)
    return [int(v) for v in border[np.argsort(border.sum(1))[len(border) // 2]]]


def load_dict(path):
    """CTC 글자표: 0번은 빈칸(blank), 사전 글자들, 마지막은 띄어쓰기."""
    with open(path, encoding="utf-8") as f:
        return ["<blank>"] + f.read().splitlines() + [" "]


_AFTER_DIGIT = set("0123456789:.")


def ctc_decode(prob, chars):
    """칸마다 가장 높은 글자를 고르고, 같은 글자 연속은 하나로, 빈칸은 버린다.

    앞이 숫자이고 뒤가 숫자·":"·"."인 자리에 영문자가 나오면, 그 칸에서 확률이 가장 높은 숫자로 바꾼다.
    폰트에 따라 모델이 "18:00"의 8을 B로 확신하고 읽는다('B' 0.993, '8' 0.006, #32).
    바꾼 글자의 확률은 고른 숫자의 확률이라 줄 conf가 그만큼 내려간다.
    "3x4" 같은 곱하기 표시는 그대로 둔다 (#33 리뷰).

    돌려주는 값: (글자, 고른 글자들의 평균 확률)
    """
    idx, conf = prob.argmax(1), prob.max(1)
    out, confs, steps, prev = [], [], [], -1
    for t, (i, c) in enumerate(zip(idx, conf)):
        if i != prev and i != 0:
            out.append(chars[i])
            confs.append(float(c))
            steps.append(t)
        prev = i

    digits = None
    for k in range(1, len(out) - 1):
        if (out[k].isascii() and out[k].isalpha() and out[k] not in "xX"
                and out[k - 1].isdigit() and out[k + 1] in _AFTER_DIGIT):
            digits = digits or [chars.index(d) for d in "0123456789"]
            best = max(digits, key=lambda j: prob[steps[k], j])
            out[k], confs[k] = chars[best], float(prob[steps[k], best])
    return "".join(out), (sum(confs) / len(confs) if confs else 0.0)


# ---------------------------------------------------------------------------
# det: 회색으로 정사각형을 만든 뒤 960×960 uint8 (정규화는 NPU 안에서)
# ---------------------------------------------------------------------------
# 640은 페이지 전체를 줄이면 작은 글자 줄이 3픽셀 아래로 얇아져 통째로 빠진다 (정답 페이지 13줄 중 1줄)
DET_SIZE = 960
PAD_GRAY = (114, 114, 114)  # DEEPX가 det 모델을 보정할 때 쓴 덧대기 색


def det_input(img, size=DET_SIZE):
    """돌려주는 값: (size×size uint8 HWC, 원본 좌표로 되돌릴 배율)"""
    h, w = img.shape[:2]
    s = max(h, w)
    square = cv2.copyMakeBorder(img, 0, s - h, 0, s - w, cv2.BORDER_CONSTANT, value=PAD_GRAY)
    return cv2.resize(square, (size, size), interpolation=cv2.INTER_LINEAR), s / size


def det_boxes(prob, scale, image_shape, thresh=0.3, box_thresh=0.6, unclip_ratio=1.5, min_size=3):
    """DB(Differentiable Binarization) 확률 지도에서 글자 줄 사각형들을 뽑는다.

    PaddleOCR(Apache-2.0)의 DBPostProcess와 같은 순서로 직접 구현했다:
    문턱값으로 이진화 → 덩어리마다 최소 외접 사각형 → 덩어리 안 평균 확률로 거르기
    → 사각형을 바깥으로 넓히기(unclip) → 다시 최소 외접 사각형 → 원본 좌표로.
    """
    prob = np.squeeze(prob)
    contours, _ = cv2.findContours((prob > thresh).astype(np.uint8), cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    h, w = image_shape[:2]
    quads = []
    for c in contours[:1000]:
        rect = cv2.minAreaRect(c)
        if min(rect[1]) < min_size:
            continue
        if _mean_score(prob, cv2.boxPoints(rect)) < box_thresh:
            continue
        expanded = _unclip(cv2.boxPoints(rect), unclip_ratio)
        if expanded is None:
            continue
        rect = cv2.minAreaRect(expanded)
        if min(rect[1]) < min_size + 2:
            continue
        q = _order_points(cv2.boxPoints(rect)) * scale
        q[:, 0] = np.clip(q[:, 0], 0, w - 1)
        q[:, 1] = np.clip(q[:, 1], 0, h - 1)
        quads.append(q)
    return quads


def _mean_score(prob, pts):
    h, w = prob.shape
    xs, ys = pts[:, 0], pts[:, 1]
    x0, x1 = int(np.clip(np.floor(xs.min()), 0, w - 1)), int(np.clip(np.ceil(xs.max()), 0, w - 1))
    y0, y1 = int(np.clip(np.floor(ys.min()), 0, h - 1)), int(np.clip(np.ceil(ys.max()), 0, h - 1))
    mask = np.zeros((y1 - y0 + 1, x1 - x0 + 1), dtype=np.uint8)
    cv2.fillPoly(mask, [(pts - [x0, y0]).astype(np.int32)], 1)
    return cv2.mean(prob[y0:y1 + 1, x0:x1 + 1], mask)[0]


def _unclip(pts, ratio):
    # det 후처리에서만 쓰므로 여기서 불러온다 (DX-COM 변환 환경엔 pyclipper가 없어도 되게)
    import pyclipper

    area, length = cv2.contourArea(pts), cv2.arcLength(pts, True)
    if length == 0:
        return None
    offset = pyclipper.PyclipperOffset()
    offset.AddPath([tuple(p) for p in pts.astype(np.int64)], pyclipper.JT_ROUND, pyclipper.ET_CLOSEDPOLYGON)
    out = offset.Execute(area * ratio / length)
    return np.array(out[0], dtype=np.float32) if out else None


def _order_points(pts):
    """꼭짓점을 왼위, 오위, 오아, 왼아 순서로."""
    pts = pts[np.argsort(pts[:, 0])]
    left, right = pts[:2][np.argsort(pts[:2, 1])], pts[2:][np.argsort(pts[2:, 1])]
    return np.array([left[0], right[0], right[1], left[1]], dtype=np.float32)


def reading_order(quads):
    """위→아래, 같은 줄이면 왼쪽→오른쪽 (docs/interface.md 1절).

    사진이 기울면 줄도 비스듬해서 상자의 가장 높은 점으로 정렬하면 긴 줄이 위 줄보다 앞선다.
    그래서 긴 줄들의 윗변 기울기(중앙값)만큼 좌표를 되돌린 뒤, 상자 가운데 높이로 정렬한다.
    가운데 높이가 줄 두께의 절반 안에서 비슷하면 같은 줄로 본다.
    """
    if not quads:
        return []
    q = np.asarray(quads, dtype=np.float32)
    top = q[:, 1] - q[:, 0]
    widths = np.linalg.norm(top, axis=1)
    angle = float(np.median(np.arctan2(top[:, 1], top[:, 0])[widths >= np.median(widths)]))
    center = q.mean(axis=1)
    ys = -np.sin(angle) * center[:, 0] + np.cos(angle) * center[:, 1]
    xs = np.cos(angle) * center[:, 0] + np.sin(angle) * center[:, 1]
    tol = max(float(np.median(np.linalg.norm(q[:, 3] - q[:, 0], axis=1))) * 0.5, 5)
    rows = []
    for i in np.argsort(ys):
        if rows and abs(ys[i] - ys[rows[-1][0]]) <= tol:
            rows[-1].append(i)
        else:
            rows.append([i])
    return [quads[i] for row in rows for i in sorted(row, key=lambda i: xs[i])]


def quad_to_box(quad):
    """네 꼭짓점 → [x1, y1, x2, y2] (원본 사진 픽셀 좌표)."""
    q = np.asarray(quad)
    return [int(q[:, 0].min()), int(q[:, 1].min()), int(q[:, 0].max()), int(q[:, 1].max())]
