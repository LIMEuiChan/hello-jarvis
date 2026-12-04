"""같은 사진, 같은 전처리로 보드 NPU(8비트 .dxnn)와 보드 CPU(onnxruntime, 32비트 원래 모델)를 비교한다.

    pip install onnxruntime
    python npu/bench_cpu_npu.py 사진.jpg [사진2.jpg ...] [--truth 정답.txt]

CPU 쪽 모델 (OCR_CPU_MODEL_DIR, 기본 npu/models/cpu/):
    det_server.onnx   PP-OCRv5 server det    convert/1_get_model.py --cpu-det
    korean_rec.onnx   한국어 rec 원래 ONNX     convert/1_get_model.py (work/korean_rec.onnx)
--truth를 주면 첫 사진의 글자 오류율을 정답(줄마다 한 줄)과 비교한다.
"""

import argparse
import os
import resource
import statistics
import time

import cv2
import numpy as np
import onnxruntime as ort

import ocr_npu as npu
import ocr_preprocess as pp

CPU_DIR = os.environ.get("OCR_CPU_MODEL_DIR", os.path.join(npu.MODEL_DIR, "cpu"))
_det_cpu = ort.InferenceSession(os.path.join(CPU_DIR, "det_server.onnx"), providers=["CPUExecutionProvider"])
_rec_cpu = ort.InferenceSession(os.path.join(CPU_DIR, "korean_rec.onnx"), providers=["CPUExecutionProvider"])
# 32비트 원래 모델은 NPU처럼 정규화가 안에 들어 있지 않아서 학습 설정(inference.yml)대로 직접 한다
DET_MEAN = np.array([0.485, 0.456, 0.406], np.float32)
DET_STD = np.array([0.229, 0.224, 0.225], np.float32)


def detect(img, backend):
    x, scale = pp.det_input(img)
    t0 = time.perf_counter()
    if backend == "npu":
        prob = npu._det.run([np.ascontiguousarray(x[None])])[0]
    else:
        f = ((x.astype(np.float32) / 255 - DET_MEAN) / DET_STD).transpose(2, 0, 1)[None]
        prob = _det_cpu.run(None, {"x": f})[0]
    elapsed = time.perf_counter() - t0
    return pp.reading_order(pp.det_boxes(prob, scale, img.shape)), elapsed


def recognize(img, quads, backend):
    lines, elapsed = [], 0.0
    for quad in quads:
        parts = []
        for piece, space_before in pp.split_line(pp.crop_quad(img, quad)):
            b = min(pp.ratio_bucket(piece.shape[1], piece.shape[0]), pp.MAX_RATIO)
            x = pp.rec_input(piece, b)
            t0 = time.perf_counter()
            if backend == "npu":
                out = npu._rec[b].run([np.ascontiguousarray(x[None])])[0][0]
            else:
                f = ((x.astype(np.float32) / 255 - 0.5) / 0.5).transpose(2, 0, 1)[None]
                out = _rec_cpu.run(None, {"x": f})[0][0]
            elapsed += time.perf_counter() - t0
            text, _ = pp.ctc_decode(out, npu._chars)
            if text:
                between_digits = parts and parts[-1][-1:].isdigit() and text[:1].isdigit()
                parts.append((" " if space_before and not between_digits else "") + text)
        line = "".join(parts).strip()
        if line:
            lines.append(line)
    return lines, elapsed


def edit_distance(a, b):
    d = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        prev, d[0] = d[0], i
        for j, cb in enumerate(b, 1):
            prev, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, prev + (ca != cb))
    return d[-1]


def error_rate(hyp, ref):
    no_space = edit_distance(hyp.replace(" ", ""), ref.replace(" ", "")) / len(ref.replace(" ", ""))
    return edit_distance(hyp, ref) / len(ref), no_space


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("images", nargs="+")
    ap.add_argument("--truth", help="첫 사진의 정답 글자 (줄마다 한 줄)")
    ap.add_argument("--runs", type=int, default=3)
    args = ap.parse_args()

    for i, path in enumerate(args.images):
        img = cv2.imread(path)
        for backend in ("npu", "cpu"):
            recognize(img, detect(img, backend)[0], backend)  # 워밍업
            dets, recs, cpus = [], [], []
            for _ in range(args.runs):
                r0 = resource.getrusage(resource.RUSAGE_SELF)
                quads, td = detect(img, backend)
                lines, tr = recognize(img, quads, backend)
                r1 = resource.getrusage(resource.RUSAGE_SELF)
                dets.append(td)
                recs.append(tr)
                cpus.append((r1.ru_utime - r0.ru_utime) + (r1.ru_stime - r0.ru_stime))
            d, r, c = statistics.median(dets), statistics.median(recs), statistics.median(cpus)
            note = ""
            if i == 0 and args.truth:
                with open(args.truth, encoding="utf-8") as f:
                    e, e_ns = error_rate("\n".join(lines), "\n".join(f.read().splitlines()))
                note = f" | 오류율 {e:.1%}, 띄어쓰기 빼고 {e_ns:.1%}"
            print(f"{os.path.basename(path)} {backend.upper()}: {len(lines)}줄 | det {d * 1000:.0f}ms | "
                  f"rec {r * 1000:.0f}ms | 합 {(d + r) * 1000:.0f}ms | CPU 사용 {c:.1f}초{note}")


if __name__ == "__main__":
    main()
