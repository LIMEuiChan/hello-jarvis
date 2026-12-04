"""1단계: 한국어 rec 모델을 받아 ONNX로 바꾸고 글자 사전을 뽑는다 (PC/WSL, x86).

    pip install huggingface_hub paddlepaddle paddle2onnx onnx onnxruntime pyyaml
    python npu/convert/1_get_model.py [--cpu-det]

결과: npu/convert/work/korean_rec.onnx, npu/models/korean/korean_dict.txt
모델: Hugging Face PaddlePaddle/korean_PP-OCRv5_mobile_rec (Apache-2.0)

--cpu-det: NPU와 CPU를 비교할 때(npu/bench_cpu_npu.py) 쓸 det 원래 모델도 받는다.
           PaddlePaddle/PP-OCRv5_server_det (Apache-2.0) → npu/convert/work/det_server.onnx
"""

import argparse
import os
import subprocess

import onnx
import yaml
from huggingface_hub import snapshot_download

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, "work")
DICT_DIR = os.path.join(HERE, "..", "models", "korean")


def paddle_to_onnx(repo, name):
    paddle_dir = snapshot_download(repo, local_dir=os.path.join(WORK, f"{name}_paddle"))
    onnx_path = os.path.join(WORK, f"{name}.onnx")
    subprocess.run(["paddle2onnx", "--model_dir", paddle_dir, "--model_filename", "inference.json",
                    "--params_filename", "inference.pdiparams", "--save_file", onnx_path, "--opset_version", "14"],
                   check=True)
    m = onnx.load(onnx_path)
    shape = [d.dim_param or d.dim_value for d in m.graph.input[0].type.tensor_type.shape.dim]
    print(f"{name}.onnx 입력 {m.graph.input[0].name} {shape}")
    return paddle_dir


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cpu-det", action="store_true", help="CPU 비교용 PP-OCRv5 server det도 받기")
    args = ap.parse_args()
    os.makedirs(WORK, exist_ok=True)
    os.makedirs(DICT_DIR, exist_ok=True)

    paddle_dir = paddle_to_onnx("PaddlePaddle/korean_PP-OCRv5_mobile_rec", "korean_rec")
    print("  (폭이 고정 안 돼 있어서 3단계에서 폭마다 고정)")
    with open(os.path.join(paddle_dir, "inference.yml"), encoding="utf-8") as f:
        chars = yaml.safe_load(f)["PostProcess"]["character_dict"]
    with open(os.path.join(DICT_DIR, "korean_dict.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(chars) + "\n")
    print(f"사전 {len(chars)}자, 한글 {sum('가' <= c <= '힣' for c in chars)}자")

    if args.cpu_det:
        paddle_to_onnx("PaddlePaddle/PP-OCRv5_server_det", "det_server")


if __name__ == "__main__":
    main()
