"""실제 자료(npu/ocr_fake.FAKE_LINES_REAL1~7)로 파서 성공률을 센다 — `python parser/score_real.py`

정답은 각 FAKE_LINES_REAL 위 주석의 "사람이 읽으면"이다.
  - 날짜 맞음: 정답과 date·time·end_date·end_time이 같은 항목이 있음 (제목은 안 봄)
  - 제목 맞음: 그 항목 제목에 정답 핵심 말이 들어 있음
  - 잘못 나온 항목: 정답이 아닌 항목 수 (확인 화면에서 사람이 지워야 하는 것)
REAL6·7은 PR #32에서 들어온다. ocr_fake.py에 아직 없으면 그 줄은 건너뛴다
옛 파서와 비교할 때: python parser/score_real.py --parser <옛 schedule_parser.py가 있는 폴더>
"""

import datetime as dt
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if "--parser" in sys.argv:
    sys.path.insert(0, os.path.abspath(sys.argv[sys.argv.index("--parser") + 1]))
else:
    sys.path.insert(0, HERE)
sys.path.insert(1, os.path.join(HERE, "..", "npu"))

import ocr_fake  # noqa: E402
from schedule_parser import parse  # noqa: E402

TODAY = dt.date(2026, 11, 25)

# (이름, 정답 목록[(type, 제목 핵심 말, date, time, end_date, end_time)])
ANSWERS = [
    ("REAL1 가정통신문", [("event", "체육대회대체활동", "2021-05-28", "09:00", None, "14:00")]),
    ("REAL2 장학금 공지", [("todo", "지역인재장학금", "2026-12-01", None, "2026-12-18", None)]),
    ("REAL3 강의 시간표", []),
    ("REAL4 특강 포스터", [("event", "새빛명사특강", "2026-12-03", "14:00", None, "15:30")]),
    ("REAL5 행사 초대장", [("event", "성과공유회", "2026-11-26", None, "2026-11-27", None)]),
    ("REAL6 교육 포스터", [("todo", "NCS온라인교육", "2026-10-12", None, "2026-10-28", None),
                           ("event", "NCS온라인교육", "2026-10-29", "18:00", "2026-11-12", "21:00")]),
    ("REAL7 교육 회차표", [("event", key, d, "18:00", None, "21:00") for key, d in [
        ("공기업", "2026-10-29"), ("의사소통능력", "2026-11-02"), ("문제해결능력기초", "2026-11-04"),
        ("자원관리능력기초", "2026-11-06"), ("수리능력기초", "2026-11-09"), ("문제해결능력심화", "2026-11-10"),
        ("자원관리능력심화", "2026-11-11"), ("수리능력심화", "2026-11-12")]]
     + [("todo", "NCS특강신청", "2026-10-12", None, "2026-10-28", None)]),
]


def score():
    rows = []
    for i, (name, answers) in enumerate(ANSWERS, 1):
        lines = getattr(ocr_fake, f"FAKE_LINES_REAL{i}", None)
        if lines is None:
            continue
        got = parse(lines, TODAY)
        date_ok = title_ok = 0
        used = set()
        for typ, key, d, t, ed, et in answers:
            for j, r in enumerate(got):
                if j not in used and (r["type"], r["date"], r["time"], r["end_date"], r["end_time"]) == (typ, d, t, ed, et):
                    used.add(j)
                    date_ok += 1
                    title_ok += key in r["title"].replace(" ", "")
                    break
        rows.append((name, len(answers), date_ok, title_ok, len(got) - len(used)))
    return rows


if __name__ == "__main__":
    rows = score()
    print("| 자료 | 정답 | 날짜 맞음 | 제목 맞음 | 잘못 나온 항목 |")
    print("|---|---|---|---|---|")
    for name, n, d, t, junk in rows:
        print(f"| {name} | {n} | {d} | {t} | {junk} |")
    n, d, t, junk = (sum(r[k] for r in rows) for k in (1, 2, 3, 4))
    print(f"| **합계** | {n} | {d}/{n} | {t}/{n} | {junk} |")
