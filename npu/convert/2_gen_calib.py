"""2단계: DX-COM 보정(calibration)용 글자 줄 이미지를 rec 폭 구간마다 만든다 (PC/WSL).

    pip install opencv-python-headless pillow
    sudo apt install fonts-noto-cjk          # 한글 폰트 (WSL이면 Windows 폰트도 같이 씀)
    python npu/convert/2_gen_calib.py [--real 사진.jpg 박스.json ...]

결과: npu/convert/work/calib/w{폭}/*.png (폭마다 150장, 이미 48×폭으로 맞춘 상태)

8비트 양자화의 범위를 정하려면 실제 입력과 비슷한 이미지가 필요하다.
안내문에 나올 법한 문장을 여러 한글 폰트로 그리고, 있으면 실제 사진에서 자른 줄을 섞는다.
--real: 실제 사진과, 그 사진에서 det가 찾은 네 꼭짓점 목록(JSON). 실제 사진 줄을 섞으면 정확도가 꽤 오른다(npu/README.md).
        JSON은 보드에서 `python npu/ocr_npu.py 사진.jpg --quads 사진_quads.json`으로 만든다.
        저작권 있는 사진은 저장소에 넣지 않는다.
"""

import argparse
import glob
import json
import os
import random
import sys

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
from ocr_preprocess import REC_WIDTH, crop_quad, ratio_bucket, rec_input  # noqa: E402

PER_BUCKET = 150
WIN_FONTS = ["H2GTRM.TTF", "H2MJRE.TTF", "H2HDRM.TTF", "H2PORM.TTF", "malgun.ttf", "batang.ttc", "gulim.ttc"]
FONTS = sorted(glob.glob("/usr/share/fonts/opentype/noto/Noto*CJK-*.ttc")) + [
    p for p in (f"/mnt/c/Windows/Fonts/{n}" for n in WIN_FONTS) if os.path.exists(p)]

YO = "월화수목금토일"
EVENTS = ["현장체험학습", "겨울방학식", "성과공유회 전시회", "학부모 상담주간", "수학여행", "체육대회", "졸업식", "입학식",
          "학예회", "교내 과학탐구대회", "방과후학교 수강신청", "건강검진", "안전교육", "독서골든벨", "학부모 공개수업"]
ITEMS = ["도시락", "우비", "물병", "실내화 가방", "작품 설명 카드", "편안한 복장", "운동화", "간식", "필기도구", "체육복",
         "여벌옷", "개인 수건", "돗자리", "모자", "선크림", "학생증", "마스크", "음료수"]
TODO = ["참가 동의서 회신", "가정통신문 회신서 제출", "체험학습 신청서 제출", "우유급식 신청", "방과후 수강료 납부", "도서 반납",
        "준비물 챙기기", "사진 가져오기"]
BODY = ["학부모님 안녕하십니까? 평소 본교 교육활동에 관심을 가져 주셔서 감사드립니다.",
        "다음과 같이 현장체험학습을 실시하오니 가정에서도 지도하여 주시기 바랍니다.",
        "당일 우천에 상관없이 행사는 진행됩니다.", "상기 일정은 사정에 따라 변경되어 운영될 수 있음.",
        "통학버스를 이용하여 활동 장소로 집합하고 일정을 마친 뒤 하교합니다.",
        "자세한 사항은 담임선생님께 문의하여 주시기 바랍니다.", "학생들의 안전을 위하여 각별히 지도하여 주십시오."]


def rand_text():
    m, d = random.randint(1, 12), random.randint(1, 28)
    hh, mm = random.randint(8, 17), random.choice(["00", "10", "20", "30", "40", "50"])
    hh2 = min(hh + random.randint(1, 4), 21)
    ev, its = random.choice(EVENTS), ", ".join(random.sample(ITEMS, random.randint(1, 5)))
    t = random.choice([
        f"{m}월 {d}일({random.choice(YO)}) {ev}",
        f"{random.randint(1, 7)}. 일시: 2026. {m}. {d}.({random.choice(YO)}) {hh:02d}:{mm}-{hh2:02d}:{mm}",
        f"준비물: {its}", f"- {its}", f"{hh:02d}:{mm}~{hh2:02d}:{mm}", f"오전 {random.randint(8, 11)}시",
        f"오후 {random.randint(1, 5)}시 {mm}분", random.choice(TODO), f"{m}월 {d}일까지 {random.choice(TODO)}",
        f"{m}.{d}.({random.choice(YO)}) {ev}", random.choice(BODY), f"{ev} 안내", f"가정통신문 제{random.randint(1, 60)}호",
        f"{random.randint(1, 6)}학년 {random.randint(1, 9)}반", f"문의: 교무실 ({random.randint(100, 999)}-{random.randint(1000, 9999)})",
    ])
    while random.random() < 0.35:  # 긴 줄 구간도 채우려고 가끔 이어 붙인다
        t += " " + random.choice([random.choice(BODY), f"준비물: {its}", ev])
    return t


def render(text):
    font = ImageFont.truetype(random.choice(FONTS), random.randint(26, 44))
    x0, y0, x1, y1 = font.getbbox(text)
    pad_x, pad_y = random.randint(4, 14), random.randint(5, 14)
    bg, ink = random.randint(225, 255), random.randint(0, 60)
    img = Image.new("RGB", (x1 - x0 + 2 * pad_x, y1 - y0 + 2 * pad_y), (bg, bg, bg))
    ImageDraw.Draw(img).text((pad_x - x0, pad_y - y0), text, font=font, fill=(ink, ink, ink))
    a = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)
    if random.random() < 0.5:
        a = cv2.GaussianBlur(a, (3, 3), 0)
    if random.random() < 0.5:  # 사진처럼 압축 흔적
        a = cv2.imdecode(cv2.imencode(".jpg", a, [cv2.IMWRITE_JPEG_QUALITY, random.randint(40, 90)])[1], 1)
    return a


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", nargs=2, action="append", default=[], metavar=("IMAGE", "BOXES_JSON"))
    args = ap.parse_args()
    if not FONTS:
        sys.exit("한글 폰트가 없습니다. sudo apt install fonts-noto-cjk")

    random.seed(0)
    out_dir = os.path.join(HERE, "work", "calib")
    count = {b: 0 for b in REC_WIDTH}
    for w in REC_WIDTH.values():
        os.makedirs(os.path.join(out_dir, f"w{w}"), exist_ok=True)

    def save(line, tag):
        b = ratio_bucket(line.shape[1], line.shape[0])
        if count[b] < PER_BUCKET:
            cv2.imwrite(os.path.join(out_dir, f"w{REC_WIDTH[b]}", f"{tag}_{count[b]:03d}.png"), rec_input(line, b))
            count[b] += 1

    for image_path, boxes_path in args.real:
        img = cv2.imread(image_path)
        for quad in json.load(open(boxes_path)):
            save(crop_quad(img, quad), "real")
    real = dict(count)
    tries = 0
    while min(count.values()) < PER_BUCKET and tries < 200000:
        save(render(rand_text()), "syn")
        tries += 1
    print("실제 줄:", real, "| 최종:", count, "| 폰트", len(FONTS), "개")


if __name__ == "__main__":
    main()
