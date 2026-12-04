"""1단계: 한국어 rec 모델을 받아 ONNX로 바꾸고 글자 사전을 뽑는다 (PC/WSL, x86).

    pip install huggingface_hub paddlepaddle paddle2onnx onnx onnxruntime pyyaml
    python npu/convert/1_get_model.py

결과: npu/convert/work/korean_rec.onnx, npu/models/korean/korean_dict.txt
모델: Hugging Face PaddlePaddle/korean_PP-OCRv5_mobile_rec (Apache-2.0)
"""

import os
import subprocess

import onnx
import yaml
from huggingface_hub import snapshot_download

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, "work")
DICT_DIR = os.path.join(HERE, "..", "models", "korean")
os.makedirs(WORK, exist_ok=True)
os.makedirs(DICT_DIR, exist_ok=True)

paddle_dir = snapshot_download("PaddlePaddle/korean_PP-OCRv5_mobile_rec", local_dir=os.path.join(WORK, "paddle"))
onnx_path = os.path.join(WORK, "korean_rec.onnx")
subprocess.run(["paddle2onnx", "--model_dir", paddle_dir, "--model_filename", "inference.json",
                "--params_filename", "inference.pdiparams", "--save_file", onnx_path, "--opset_version", "14"],
               check=True)

with open(os.path.join(paddle_dir, "inference.yml"), encoding="utf-8") as f:
    chars = yaml.safe_load(f)["PostProcess"]["character_dict"]
with open(os.path.join(DICT_DIR, "korean_dict.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(chars) + "\n")

m = onnx.load(onnx_path)
shape = [d.dim_param or d.dim_value for d in m.graph.input[0].type.tensor_type.shape.dim]
print(f"ONNX 입력 {m.graph.input[0].name} {shape}  (폭이 고정 안 돼 있어서 3단계에서 폭마다 고정)")
print(f"사전 {len(chars)}자, 한글 {sum('가' <= c <= '힣' for c in chars)}자")
