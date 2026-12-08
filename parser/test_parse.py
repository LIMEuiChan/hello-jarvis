"""parse() 테스트 — pytest 없이 `python parser/test_parse.py` 로 실행.

새 날짜 표현을 못 읽으면: 여기에 케이스를 먼저 추가(실패 확인) → 규칙 수정 → 통과 확인.
기준 날짜는 2026-11-25(수)로 고정한다.
형식은 docs/interface.md v0.2.
"""

import datetime as dt
import os
import sys

import schedule_parser
from schedule_parser import find_date, find_time, normalize, parse

# v0.2에서 새로 생기는 함수. 파서를 고치기 전에 테스트만 먼저 돌려도 멈추지 않게 한다
find_time_range = getattr(schedule_parser, "find_time_range", None)

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "npu"))
from ocr_fake import FAKE_LINES, FAKE_LINES_TWO_COL  # noqa: E402
import ocr_fake  # noqa: E402  FAKE_LINES_NOTICE는 #13에서 추가됨

TODAY = dt.date(2026, 11, 25)  # 수요일


def L(text, conf=0.9, box=(0, 0, 0, 0)):
    return {"text": text, "box": list(box), "conf": conf}


# (입력 문장, 기대 날짜) — 날짜 표현 샘플 모음. B가 실제 사진에서 모은 표현을 계속 추가한다.
DATE_CASES = [
    ("12월 4일(금) 현장체험학습", "2026-12-04"),
    ("12월4일 현장체험학습", "2026-12-04"),
    ("12 월 4 일 현장체험학습", "2026-12-04"),
    ("2026년 12월 4일 체험학습", "2026-12-04"),
    ("2026.12.04 체험학습", "2026-12-04"),
    ("2026-12-04 체험학습", "2026-12-04"),
    ("12.4. 체험학습", "2026-12-04"),
    ("12.4 체험학습", "2026-12-04"),
    ("12/4 체험학습", "2026-12-04"),
    ("1월 6일 개학", "2027-01-06"),          # 연도 없음 + 지난 달 → 다음 해
    ("11월 20일 공개수업", "2026-11-20"),     # 조금 지난 날짜는 올해 그대로
    ("이번 주 금요일 대청소", "2026-11-27"),
    ("다음 주 수요일 상담", "2026-12-02"),
    ("다음주 월요일 시험", "2026-11-30"),
    ("다다음 주 화요일 발표", "2026-12-08"),
    ("내일 우산 챙기기", "2026-11-26"),
    ("모레 체육복", "2026-11-27"),
    ("오늘 오후 3시 회의", "2026-11-25"),
    ("금요일 대청소", "2026-11-27"),
    ("1O월 1O일 운동회", "2026-10-10"),       # 숫자 0을 O로 잘못 읽음 → 보정 (46일 전이라 올해)
    ("12.1O. 방학식", "2026-12-10"),
    ("l2월 3일 졸업식", "2026-12-03"),        # 1을 l로 잘못 읽음
    ("일시: 12월 4일(금) 09:00", "2026-12-04"),
]

# (입력, 기대 시간)
TIME_CASES = [
    ("오전 9시", "09:00"),
    ("오후 2시 30분", "14:30"),
    ("오후 2시 반", "14:30"),
    ("14:00", "14:00"),
    ("9:05", "09:05"),
    ("2시", "14:00"),          # 오전/오후 표시 없는 1~6시는 오후로 본다
    ("8시 40분", "08:40"),
    ("12월 4일 행사", None),    # 시간 없음
]

# v0.2: (입력, 기대 시작 시간, 기대 끝 시간)
TIME_RANGE_CASES = [
    ("10:00~17:00", "10:00", "17:00"),
    ("10:00 ~ 17:00", "10:00", "17:00"),
    ("14:00-16:00", "14:00", "16:00"),
    ("10시부터 17시", "10:00", "17:00"),
    ("10시~17시까지", "10:00", "17:00"),
    ("오전 10시 ~ 오후 5시", "10:00", "17:00"),
    ("오후 2시", "14:00", None),
    ("12월 4일 행사", None, None),
]

# v0.2: (입력, 기대 시작 날짜, 기대 끝 날짜)
DATE_RANGE_CASES = [
    ("12월 4일~5일 수학여행", "2026-12-04", "2026-12-05"),
    ("12월 4일 ~ 12월 5일 수학여행", "2026-12-04", "2026-12-05"),
    ("12.4.~12.5. 수학여행", "2026-12-04", "2026-12-05"),
    ("12월 4일(금)부터 5일(토)까지 수학여행", "2026-12-04", "2026-12-05"),
    ("12월 30일~1월 2일 겨울캠프", "2026-12-30", "2027-01-02"),   # 해가 바뀌는 기간
    ("12월 30일~2일 겨울캠프", "2026-12-30", "2027-01-02"),      # 끝에 월이 없으면 다음 달
    ("12월 4일 체험학습", "2026-12-04", None),
]


def test_dates():
    fails = 0
    for text, want in DATE_CASES:
        got, _, _ = find_date(normalize(text), TODAY)
        got = got.isoformat() if got else None
        if got != want:
            fails += 1
            print(f"  [실패] 날짜 '{text}': 기대 {want}, 결과 {got}")
    return fails


def test_times():
    fails = 0
    for text, want in TIME_CASES:
        got, _ = find_time(normalize(text))
        if got != want:
            fails += 1
            print(f"  [실패] 시간 '{text}': 기대 {want}, 결과 {got}")
    return fails


def test_time_ranges():
    fails = 0
    for text, want_start, want_end in TIME_RANGE_CASES:
        start, end, _ = find_time_range(normalize(text))
        if (start, end) != (want_start, want_end):
            fails += 1
            print(f"  [실패] 시간 범위 '{text}': 기대 {want_start}~{want_end}, 결과 {start}~{end}")
    return fails


def test_date_ranges():
    fails = 0
    for text, want_start, want_end in DATE_RANGE_CASES:
        ev = parse([L(text)], TODAY)
        got = (ev[0]["date"], ev[0]["end_date"]) if ev else (None, None)
        if got != (want_start, want_end):
            fails += 1
            print(f"  [실패] 기간 '{text}': 기대 {want_start}~{want_end}, 결과 {got[0]}~{got[1]}")
    return fails


def check(name, cond):
    if not cond:
        print(f"  [실패] {name}")
    return 0 if cond else 1


def test_parse_scenarios():
    fails = 0

    # 제목이 윗줄에 있고, 준비물이 아랫줄에 있는 흔한 가정통신문 형태
    ev = parse([L("현장체험학습 안내"), L("일시: 12월 4일(금) 오전 9시", 0.93),
                L("준비물: 도시락, 우비", 0.88)], TODAY)
    fails += check("한 개의 일정", len(ev) == 1)
    if ev:
        e = ev[0]
        fails += check("제목은 윗줄에서 ('안내' 제거)", e["title"] == "현장체험학습")
        fails += check("시간 09:00", e["time"] == "09:00")
        fails += check("준비물 2개", e["items"] == ["도시락", "우비"])
        fails += check("conf는 쓴 줄 중 최솟값", e["source_conf"] == 0.88)
        fails += check("경고 없음", e["warnings"] == [])

    # 요일 불일치 (2026-12-05는 토요일)
    ev = parse([L("12월 5일(금) 현장체험학습")], TODAY)
    fails += check("요일 불일치 경고", ev and any("요일 불일치" in w for w in ev[0]["warnings"]))

    # 기간 표시 (v0.2: 끝 날짜를 end_date에 담고, "첫 날짜만 사용" 경고는 없음)
    ev = parse([L("12월 4일 ~ 12월 5일 수학여행")], TODAY)
    fails += check("기간 → date + end_date", ev and ev[0]["date"] == "2026-12-04"
                   and ev[0]["end_date"] == "2026-12-05" and ev[0]["warnings"] == [])
    fails += check("기간 제목", ev and ev[0]["title"] == "수학여행")
    for text in ("12월 4일~5일 수학여행", "12.4.~12.5. 수학여행", "12월 4일(금)부터 5일(토)까지 수학여행"):
        ev = parse([L(text)], TODAY)
        fails += check(f"기간 제목 '{text}'", ev and ev[0]["title"] == "수학여행")

    # 준비물이 일정보다 먼저 나오면 다음 일정에 붙는다
    ev = parse([L("준비물: 체육복"), L("12월 7일 체육대회")], TODAY)
    fails += check("먼저 나온 준비물", ev and ev[0]["items"] == ["체육복"])

    # 할 일 말도 시간도 없는 날짜 없는 줄은 머리말로 보고 버린다
    fails += check("머리말만 있으면 빈 목록", parse([L("가정통신문"), L("학부모님께")], TODAY) == [])

    # 영어 단어는 숫자 보정하지 않음
    fails += check("영어 단어 보존", normalize("School OL") == "School OL")

    # 한 줄에 여러 일정은 아직 첫 번째만 (알려진 한계)
    return fails


def test_v02():
    """interface.md v0.2 규칙: type, 시간 범위, 붙는 줄, 두 단 편집, 출력 키."""
    fails = 0
    keys = ["type", "title", "date", "time", "end_date", "end_time", "items", "source_conf", "warnings"]

    # 출력 키
    ev = parse([L("12월 7일 체육대회")], TODAY)
    fails += check("출력 키가 v0.2 순서 그대로", ev and list(ev[0].keys()) == keys)
    fails += check("날짜 있고 할 일 말이 없으면 event", ev and ev[0]["type"] == "event")
    fails += check("끝 날짜·끝 시간 없으면 null", ev and ev[0]["end_date"] is None and ev[0]["end_time"] is None)

    # type 규칙 1: 날짜 없음 + 할 일 말 → todo
    ev = parse([L("참가 동의서 회신")], TODAY)
    fails += check("'참가 동의서 회신' → todo", len(ev) == 1 and ev[0]["type"] == "todo"
                   and ev[0]["date"] is None and ev[0]["title"] == "참가 동의서 회신")

    # type 규칙 1: 날짜 없음 + 시간 → todo (날짜는 확인 화면에서 사용자가 채움)
    ev = parse([L("성과공유회 전시회 10시~17시")], TODAY)
    fails += check("날짜 없는 일정 → todo + 시간 범위", len(ev) == 1 and ev[0]["type"] == "todo"
                   and ev[0]["title"] == "성과공유회 전시회"
                   and (ev[0]["time"], ev[0]["end_time"]) == ("10:00", "17:00"))

    # type 규칙 2: 날짜가 있어도 할 일 말이 있으면 todo, date는 마감일
    ev = parse([L("12월 5일까지 동의서 제출")], TODAY)
    fails += check("'12월 5일까지 동의서 제출' → todo(마감일)", len(ev) == 1 and ev[0]["type"] == "todo"
                   and ev[0]["date"] == "2026-12-05" and ev[0]["title"] == "동의서 제출")

    # 시간 범위: 끝 시간이 제목에 남지 않는다
    ev = parse([L("12월 8일 성과공유회 10:00~17:00")], TODAY)
    fails += check("시간 범위 → time + end_time, 제목 깨끗", ev and ev[0]["title"] == "성과공유회"
                   and (ev[0]["time"], ev[0]["end_time"]) == ("10:00", "17:00") and ev[0]["warnings"] == [])

    # 붙는 줄: 시간만 있는 줄은 바로 위 event에 붙는다
    ev = parse([L("12월 8일 성과공유회"), L("10:00~17:00", 0.8)], TODAY)
    fails += check("시간만 있는 줄 → 위 일정에 붙음", len(ev) == 1
                   and (ev[0]["time"], ev[0]["end_time"]) == ("10:00", "17:00") and ev[0]["source_conf"] == 0.8)

    # 한 단 가짜 안내문 (npu/ocr_fake.FAKE_LINES)
    ev = parse(FAKE_LINES, TODAY)
    titles = [(e["type"], e["title"]) for e in ev]
    fails += check("한 단: '참가 동의서 회신'이 todo로 나옴", ("todo", "참가 동의서 회신") in titles)
    fails += check("한 단: 머리말 '가정통신문'은 항목이 아님", all(t != "가정통신문" for _, t in titles))

    # 두 단 가짜 안내문 (npu/ocr_fake.FAKE_LINES_TWO_COL): 줄이 번갈아 섞여서 들어온다
    ev = parse(FAKE_LINES_TWO_COL, TODAY)
    fails += check("두 단: 일정 2개", len(ev) == 2)
    if len(ev) == 2:
        a, b = ev
        fails += check("두 단 왼쪽: 성과공유회 12-08 10:00~17:00 + 작품 설명 카드",
                       (a["title"], a["date"], a["time"], a["end_time"], a["items"])
                       == ("성과공유회 전시회", "2026-12-08", "10:00", "17:00", ["작품 설명 카드"]))
        fails += check("두 단 오른쪽: 겨울방학식 12-23 11:00 + 실내화 가방",
                       (b["title"], b["date"], b["time"], b["items"])
                       == ("겨울방학식", "2026-12-23", "11:00", ["실내화 가방"]))
    return fails


def B(text, x1, y1, x2, conf=0.95):
    """box가 있는 줄 (높이 28px)."""
    return {"text": text, "box": [x1, y1, x2, y1 + 28], "conf": conf}


# 한 단 안내문 안에 표(날짜 | 행사 | 비고)가 있는 경우 (#7, #15-1). 표 칸은 OCR에서 박스가 따로 나온다
TABLE_NOTICE = [
    B("가정통신문", 220, 20, 420),
    B("12월 학교 행사 안내", 160, 70, 480),
    B("이번 달 행사 일정을 아래와 같이 알려 드립니다.", 34, 120, 560),
    B("날짜", 60, 170, 120), B("행사", 260, 170, 320), B("비고", 470, 170, 520),
    B("12월 8일(화)", 40, 210, 170), B("성과공유회 전시회", 200, 210, 400), B("강당", 470, 210, 520),
    B("12월 23일(수)", 40, 250, 175), B("겨울방학식", 200, 250, 330), B("실내화", 470, 250, 540),
    B("12월 24일(목)", 40, 290, 175), B("겨울방학 시작", 200, 290, 360), B("-", 470, 290, 485),
    B("참가 동의서는 12월 5일까지 제출해 주세요.", 34, 340, 560),
]


def test_table():
    """#7: 한 단 안내문의 표 열을 두 단으로 나누지 않고, 같은 행 칸을 한 줄로 합친다."""
    fails = 0
    ev = parse(TABLE_NOTICE, TODAY)
    events = [(e["date"], e["title"]) for e in ev if e["type"] == "event"]
    fails += check("표: 일정 3개, 날짜와 행사 이름이 같은 행끼리 짝지어짐",
                   len(events) == 3
                   and events[0][0] == "2026-12-08" and events[0][1].startswith("성과공유회 전시회")
                   and events[1][0] == "2026-12-23" and events[1][1].startswith("겨울방학식")
                   and events[2][0] == "2026-12-24" and events[2][1].startswith("겨울방학 시작"))
    fails += check("표: '(제목 없음)' 일정이 없음", all(e["title"] != "(제목 없음)" for e in ev))
    fails += check("표: 아래 문장의 '동의서 제출'은 마감일 12-05 할 일",
                   any(e["type"] == "todo" and e["date"] == "2026-12-05" for e in ev))

    # 두 단은 그대로 두 단: 오른쪽 단 시작 x가 '-' 때문에 10~15px 흔들려도 (#7 의람 코멘트)
    shaken = [dict(l) for l in FAKE_LINES_TWO_COL]
    for l, dx in zip(shaken[1::2], (-12, 15, 0)):
        l["box"] = [l["box"][0] + dx, l["box"][1], l["box"][2] + dx, l["box"][3]]
    ev = parse(shaken, TODAY)
    fails += check("두 단: 오른쪽 단 x가 흔들려도 일정 2개 + 준비물 제자리",
                   [(e["title"], e["items"]) for e in ev]
                   == [("성과공유회 전시회", ["작품 설명 카드"]), ("겨울방학식", ["실내화 가방"])])
    return fails


def test_v03():
    """#15 파서 v0.3: 실제 가정통신문 OCR 결과에서 틀리던 것들 (의람 PR #10·#15 리뷰)."""
    fails = 0
    simple = lambda lines: [(e["type"], e["title"], e["date"], e["end_date"], e["time"], e["end_time"])
                            for e in parse(lines, TODAY)]

    # 1) 의람이 만든 실제 안내문 흉내 데이터 (npu/ocr_fake.FAKE_LINES_NOTICE)
    #    사람이 읽으면: event "3학년 현장체험학습" 12/11 09:00~15:00 + 준비물 5개 / todo "참가 동의서 회신" 마감 12/8
    notice = getattr(ocr_fake, "FAKE_LINES_NOTICE", [])
    ev = parse(notice, TODAY)
    fails += check("안내문: 결과는 일정 1개 + 할 일 1개뿐 (표의 시간표 줄·발행일은 따로 안 만듦)",
                   [(e["type"], e["title"], e["date"]) for e in ev]
                   == [("event", "3학년 현장체험학습", "2026-12-11"), ("todo", "참가 동의서 회신", "2026-12-08")])
    fails += check("안내문: 일정 시간 09:00~15:00 (쉼표 날짜 '2026, 12. 11.' 읽기)",
                   bool(ev) and (ev[0]["time"], ev[0]["end_time"]) == ("09:00", "15:00"))
    fails += check("안내문: '준비물' 제목 줄 아래 '-' 목록이 준비물로",
                   bool(ev) and ev[0]["items"] == ["도시락", "물병", "돗자리", "편안한 복장", "운동화(양말 착용)"])

    # 2) 표 안 두 줄짜리 내용 칸 옆 시간 칸 (PR #13 의람 질문: 높이가 비슷한 상자끼리 순서가 바뀔 수 있음)
    shuffled = [dict(l) for l in notice if l["text"] != "과학관 체험 활동"]
    i = next((k for k, l in enumerate(shuffled) if l["text"] == "반별 순환"), 0)
    shuffled[i:i] = [{"text": "과학관 체험", "box": [247, 580, 400, 602], "conf": 0.9},
                     {"text": "활동", "box": [247, 603, 300, 625], "conf": 0.9}]
    fails += check("표: 두 줄짜리 칸·순서 뒤바뀜이 있어도 결과가 같음",
                   [(e["type"], e["title"]) for e in parse(shuffled, TODAY)]
                   == [("event", "3학년 현장체험학습"), ("todo", "참가 동의서 회신")])

    # 3) "1시간"은 시각이 아님
    fails += check("'1시간'을 13:00으로 읽지 않음",
                   simple([L("현장체험학습 12월 11일(금)"), L("귀가: 평소보다 1시간 늦음")])
                   == [("event", "현장체험학습", "2026-12-11", None, None, None)])

    # 4) 띄어쓰기 빠진 OCR: "까지참가" 안의 "지참"을 준비물로 읽지 않음 (#11 B 의견에서 발견)
    r = simple([L("12월5일까지참가동의서제출")])
    fails += check("'까지참가'의 '지참'을 준비물로 안 읽고 할 일로",
                   len(r) == 1 and r[0][0] == "todo" and r[0][2] == "2026-12-05" and "동의서" in r[0][1])

    # 5) 앞 번호·학년도·요일 찌꺼기는 제목에서 지움
    fails += check("제목 앞 번호 '7.' 지움",
                   simple([L("7.참가 동의서 회신: 12월 8일(화)까지")])[0][1:3] == ("참가 동의서 회신", "2026-12-08"))
    fails += check("포스터: 항목 이름(일자·시간·장소)만 있는 줄은 위 큰 글씨를 제목으로, 요일 '목'은 제목 아님",
                   simple([L("2026 겨울 독서 캠프"), L("일자: 2026.12.03.(목)"), L("시간: 14:00~16:00"), L("장소: 도서관")])
                   == [("event", "2026 겨울 독서 캠프", "2026-12-03", None, "14:00", "16:00")])

    # 6) 연도 있는 날짜의 기간 끝 날짜
    r = simple([L("겨울 독서 교실"), L("신청기간: 2026. 12.1.(화)~12. 18.(수)")])
    fails += check("'2026. 12.1.(화)~12. 18.(수)' → 12/1~12/18",
                   len(r) == 1 and r[0][2:4] == ("2026-12-01", "2026-12-18"))
    fails += check("제목이 '신청'뿐이면 위 줄 제목을 붙임 → '겨울 독서 교실 신청'", len(r) == 1 and r[0][1] == "겨울 독서 교실 신청")

    # 7) 폰 캡처 맨 위 상태 표시줄, 한글 없는 한두 글자 잡음은 할 일이 아님
    fails += check("상태 표시줄 'SKT 9:37'은 할 일이 아님",
                   simple([L("SKT 9:37"), L("12월 18일(금) 현장체험학습")])
                   == [("event", "현장체험학습", "2026-12-18", None, None, None)])

    # 8) 발행일·인사말 문장이 제목을 가져가지 않음
    fails += check("맨 아래 발행일이 위 문장을 제목으로 가져가지 않음",
                   simple([L("현장체험학습 안내"), L("12월 11일(금) 09:00~15:00"),
                           L("학부모님께서는 가정에서 지도해 주시기 바랍니다."), L("2026년 12월 4일"), L("햇살초등학교장")])
                   == [("event", "현장체험학습", "2026-12-11", None, "09:00", "15:00")])

    # 9) PR #21 의람 리뷰: 일정 시간 범위 밖의 시간+내용 줄은 시간표가 아니라 할 일로 남긴다 (조용히 사라지지 않게, #12)
    fails += check("범위 밖 '학부모 설명회 19:00'은 사라지지 않고 할 일로 남음",
                   simple([L("12월 11일(금) 현장체험학습 09:00~15:00"), L("학부모 설명회 19:00")])
                   == [("event", "현장체험학습", "2026-12-11", None, "09:00", "15:00"),
                       ("todo", "학부모 설명회", None, None, "19:00", None)])
    fails += check("범위 안 '10:00~12:00 과학관 체험'은 시간표 행이라 따로 안 만듦",
                   simple([L("12월 11일(금) 현장체험학습 09:00~15:00"), L("10:00~12:00 과학관 체험")])
                   == [("event", "현장체험학습", "2026-12-11", None, "09:00", "15:00")])
    fails += check("위 일정에 시간이 없으면 시간+내용 줄은 할 일로 남음",
                   simple([L("12월 11일(금) 현장체험학습"), L("학부모 설명회 19:00")])
                   == [("event", "현장체험학습", "2026-12-11", None, None, None),
                       ("todo", "학부모 설명회", None, None, "19:00", None)])

    # 10) PR #21 의람 리뷰: 한글 항목 번호는 가·나·다…하 14글자만 ("강."은 번호가 아님)
    fails += check("'강. 겨울 캠프'의 '강.'은 지우지 않음",
                   simple([L("강. 겨울 캠프 12월 20일(일)")])[0][1] == "강. 겨울 캠프")
    fails += check("'다. 겨울 캠프'의 '다.'는 번호라 지움",
                   simple([L("다. 겨울 캠프 12월 20일(일)")])[0][1] == "겨울 캠프")
    return fails


def test_real_columns():
    """#15 원인 1: 한 단 문서를 두 단으로 쪼개지 않기 (npu/ocr_fake.FAKE_LINES_REAL1~5, 실제 자료 OCR을 바꾼 것).

    표의 "비고" 칸이나 포스터의 강사 소개 칸에는 날짜가 없다. 양쪽 단에 날짜가 있어야 두 단으로 본다.
    제목을 무엇으로 고르는지는 원인 2(제목 후보)라 여기서는 보지 않는다.
    """
    fails = 0
    if not hasattr(ocr_fake, "FAKE_LINES_REAL1"):
        return check("FAKE_LINES_REAL1~5가 npu/ocr_fake.py에 있음", False)

    ev = [e for e in parse(ocr_fake.FAKE_LINES_REAL1, TODAY) if e["type"] == "event" and e["date"] == "2021-05-28"]
    fails += check("REAL1 안내문: 5/28 일정이 하나 (09:00~14:00)",
                   [(e["time"], e["end_time"]) for e in ev] == [("09:00", "14:00")])
    fails += check("REAL1 안내문: 비고 칸 때문에 단이 갈리지 않아 '-' 준비물 목록이 일정에 붙음",
                   bool(ev) and {"편안한 복장", "물", "음료수", "간식"} <= set(ev[0]["items"]))

    ev = [e for e in parse(ocr_fake.FAKE_LINES_REAL4, TODAY) if e["type"] == "event"]
    fails += check("REAL4 포스터: 강사 소개 칸 때문에 단이 갈리지 않아 12/3 14:00~15:30 일정이 남음",
                   [(e["date"], e["time"], e["end_time"]) for e in ev] == [("2026-12-03", "14:00", "15:30")])
    return fails


def test_v04():
    """#15 원인 3: 날짜 줄 사이에 "시간+내용" 줄이 3줄 이상이면 시간표 → 항목을 안 만든다 (docs/interface.md v0.2.5)."""
    import inspect
    fails = 0
    timed = lambda res: [(r["time"], r["title"]) for r in res if r["time"]]

    # 위 일정 시간 범위 밖이어도 3줄 이상 이어지면 시간표 (일정 자체는 남음)
    res = parse([L("12월 10일 겨울 캠프"), L("08:30~09:00 학교 집결"), L("09:00~12:00 눈썰매"),
                 L("12:00~13:00 점심"), L("13:00~16:00 스키 강습")], TODAY)
    fails += check("v0.4 시간표 4줄 → 일정 하나만 남음", [r["title"] for r in res] == ["겨울 캠프"])
    # 위 일정이 없어도 3줄 이상이면 시간표
    res = parse([L("오리엔테이션"), L("13:00~14:00 AI 트렌드"), L("14:00~15:00 실습"), L("15:00~16:00 회고")], TODAY)
    fails += check("v0.4 날짜 없는 시간표 3줄 → 할 일 안 만듦", timed(res) == [])
    # 2줄이면 예전 규칙 그대로 (할 일로 남겨서 사람이 거름)
    res = parse([L("14:00 학부모 상담"), L("16:00 교사 회의")], TODAY)
    fails += check("v0.4 시간 줄 2줄은 할 일로 남음", len(timed(res)) == 2)
    # 할 일 말이 있는 줄은 세지 않고 할 일로 남김
    res = parse([L("12월 10일 겨울 캠프"), L("09:00~12:00 눈썰매"), L("12:00~13:00 점심"),
                 L("13:00~16:00 스키 강습"), L("18:00 참가 신청서 제출")], TODAY)
    fails += check("v0.4 시간표 속 '제출' 줄은 할 일로 남음",
                   [(r["type"], r["time"]) for r in res if r["type"] == "todo"] == [("todo", "18:00")])

    # PR #31 리뷰(의람): 덩어리 안이어도 위 일정 끝보다 한참 뒤인 줄은 조용히 사라지면 안 됨
    todos = lambda res: [(r["time"], r["title"]) for r in res if r["type"] == "todo"]
    res = parse([L("일시: 12월 11일(금) 09:00~15:00"), L("09:00 학교 출발"), L("12:00 점심"), L("학부모 설명회 19:00")], TODAY)
    fails += check("v0.4 리뷰 ① 시간표 2줄 + 설명회 19:00 → 설명회는 할 일로 남음", todos(res) == [("19:00", "학부모 설명회")])
    res = parse([L("일시: 12월 11일(금) 09:00~15:00"), L("09:00 학교 출발"), L("12:00 점심"), L("15:00 학교 도착"),
                 L("많은 참여 바랍니다."), L("학부모 설명회 19:00")], TODAY)
    fails += check("v0.4 리뷰 ② 시간표 3줄 + 문장 + 설명회 19:00 → 설명회만 할 일로 남음", todos(res) == [("19:00", "학부모 설명회")])
    res = parse([L("12월 10일 겨울 캠프"), L("09:00~12:00 눈썰매"), L("12:00~13:00 점심"), L("13:00~16:00 스키 강습"),
                 L("19:00~20:00 캠프파이어")], TODAY)
    fails += check("v0.4 리뷰 ③ 위 일정에 끝 시간이 없으면 덩어리 그대로 (캠프파이어도 시간표)", timed(res) == [])
    # PR #32 리뷰(의람): 포스터의 "접수기간"도 할 일 (안내문은 "신청기간")
    res = parse([L("접수기간 2026.10.12 (월) ~10.28 (수)")], TODAY)
    fails += check("v0.4 '접수기간 10.12~10.28' → todo",
                   [(r["type"], r["date"], r["end_date"]) for r in res] == [("todo", "2026-10-12", "2026-10-28")])
    res = parse([L("접수기간"), L("2026.10.12 (월) ~10.28 (수)")], TODAY)
    fails += check("v0.4 '접수기간' 칸 + 옆 칸 날짜(다음 줄) → todo 하나",
                   [(r["type"], r["date"], r["end_date"]) for r in res] == [("todo", "2026-10-12", "2026-10-28")])

    # 실제 자료 (npu/ocr_fake.FAKE_LINES_REAL*)
    if hasattr(ocr_fake, "FAKE_LINES_REAL5"):
        fails += check("v0.4 REAL1 가정통신문: 시간표 행(08:40 집결, 14:00 귀가)이 할 일로 안 나옴",
                       [r for r in parse(ocr_fake.FAKE_LINES_REAL1, TODAY) if r["type"] == "todo" and r["time"]] == [])
        fails += check("v0.4 REAL3 강의 시간표: 시간 붙은 항목이 하나도 안 나옴",
                       timed(parse(ocr_fake.FAKE_LINES_REAL3, TODAY)) == [])
        fails += check("v0.4 REAL5 초대장: 1·2일차 시간표 행이 할 일로 안 나옴",
                       [r for r in parse(ocr_fake.FAKE_LINES_REAL5, TODAY) if r["type"] == "todo" and r["time"]] == [])
    else:
        fails += check("FAKE_LINES_REAL1~5가 npu/ocr_fake.py에 있음", False)

    # 두 단·표 판단도 parse()에 준 기준 날짜를 쓴다 (dt.date.today()를 직접 부르지 않음)
    fails += check("v0.4 split_columns(lines, today)로 기준 날짜를 받음",
                   "today" in inspect.signature(schedule_parser.split_columns).parameters)
    return fails


if __name__ == "__main__":
    total = 0
    for fn in (test_dates, test_times, test_time_ranges, test_date_ranges, test_parse_scenarios, test_v02, test_table, test_v03,
               test_real_columns, test_v04):
        try:
            f = fn()
        except Exception as e:  # 아직 없는 기능을 부르면 여기로 온다 (테스트를 먼저 넣었을 때)
            print(f"  [오류] {fn.__name__}: {type(e).__name__}: {e}")
            f = 1
        total += f
        print(f"{fn.__name__}: {'통과' if f == 0 else f'{f}개 실패'}")
    n = len(DATE_CASES) + len(TIME_CASES) + len(TIME_RANGE_CASES) + len(DATE_RANGE_CASES)
    print(f"\n날짜 {len(DATE_CASES)}개 + 시간 {len(TIME_CASES)}개 + 시간 범위 {len(TIME_RANGE_CASES)}개"
          f" + 기간 {len(DATE_RANGE_CASES)}개 + 시나리오·v0.2·v0.3·실제 자료·v0.4 테스트 → "
          f"{'모두 통과 ✅' if total == 0 else f'실패 {total}개 ❌'}")
    raise SystemExit(1 if total else 0)
