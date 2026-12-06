"""3단계: 폭마다 입력 크기를 고정하고 DX-COM으로 .dxnn을 만든다 (PC/WSL, x86).

    # DX-COM은 의존성이 많아 venv를 따로 둔다. 휠은 보드 ~/deepx/dx_com_whl_v2.4.1.tar.gz 안에 있다
    pip install dx_com-2.4.1-cp312-cp312-manylinux_2_31_x86_64.whl
    python npu/convert/3_compile.py [--all]

결과: npu/convert/work/out/w{폭}/korean_rec_w{폭}.dxnn → 보드 npu/models/korean/ 으로 복사
기본은 실제로 쓰는 폭(비율 15 이하: 120, 240, 480, 720)만. --all이면 1200, 1680도 (#11 참고).

컴파일러가 /255와 (x-0.5)/0.5 정규화를 NPU 안으로 넣어서, NPU 입력은 uint8 NHWC [1, 48, 폭, 3]이 된다.
"""

import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
from ocr_preprocess import MAX_RATIO, REC_HEIGHT, REC_WIDTH  # noqa: E402

WORK = os.path.join(HERE, "work")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true", help="1200, 1680 폭도 컴파일")
    args = ap.parse_args()

    os.makedirs(os.path.join(WORK, "build"), exist_ok=True)
    for b, w in REC_WIDTH.items():
        if b > MAX_RATIO and not args.all:
            continue
        name = f"korean_rec_w{w}"
        onnx_path = os.path.join(WORK, "build", f"{name}.onnx")
        cfg_path = os.path.join(WORK, "build", f"{name}.json")
        subprocess.run([sys.executable, "-m", "onnxruntime.tools.make_dynamic_shape_fixed",
                        "--input_name", "x", "--input_shape", f"1,3,{REC_HEIGHT},{w}",
                        os.path.join(WORK, "korean_rec.onnx"), onnx_path], check=True)
        cfg = {
            "inputs": {"x": [1, 3, REC_HEIGHT, w]},
            "calibration_method": "ema",
            "calibration_num": 100,
            "default_loader": {
                "dataset_path": os.path.join(WORK, "calib", f"w{w}"),
                "file_extensions": ["png"],
                # 한국어 rec 학습 설정(inference.yml)과 같게: BGR 그대로, /255, (x-0.5)/0.5, HWC→CHW
                "preprocessings": [
                    {"div": {"x": 255}},
                    {"normalize": {"mean": [0.5, 0.5, 0.5], "std": [0.5, 0.5, 0.5]}},
                    {"transpose": {"axis": [2, 0, 1]}},
                ],
            },
        }
        with open(cfg_path, "w") as f:
            json.dump(cfg, f, indent=2)
        out_dir = os.path.join(WORK, "out", f"w{w}")
        subprocess.run(["dxcom", "-m", onnx_path, "-c", cfg_path, "-o", out_dir, "--gen_log"], check=True)
        print(f"{name}.dxnn 완료 → {out_dir}")


if __name__ == "__main__":
    main()
