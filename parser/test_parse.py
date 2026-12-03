"""parse() 테스트 — pytest 없이 `python3 test_parse.py` 로 실행.

새 날짜 표현을 못 읽으면: 여기에 케이스를 먼저 추가(실패 확인) → 규칙 수정 → 통과 확인.
기준 날짜는 2026-11-25(수)로 고정한다.
"""

import datetime as dt

from schedule_parser import find_date, find_time, normalize, parse

TODAY = dt.date(2026, 11, 25)  # 수요일


def L(text, conf=0.9):
    return {"text": text, "box": [0, 0, 0, 0], "conf": conf}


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

    # 기간 표시
    ev = parse([L("12월 4일 ~ 12월 5일 수학여행")], TODAY)
    fails += check("기간 → 첫날 + 경고", ev and ev[0]["date"] == "2026-12-04" and ev[0]["warnings"])
    fails += check("기간 제목", ev and ev[0]["title"] == "수학여행")
    for text in ("12월 4일~5일 수학여행", "12.4.~12.5. 수학여행", "12월 4일(금)부터 5일(토)까지 수학여행"):
        ev = parse([L(text)], TODAY)
        fails += check(f"기간 제목 '{text}'", ev and ev[0]["title"] == "수학여행")

    # 준비물이 일정보다 먼저 나오면 다음 일정에 붙는다
    ev = parse([L("준비물: 체육복"), L("12월 7일 체육대회")], TODAY)
    fails += check("먼저 나온 준비물", ev and ev[0]["items"] == ["체육복"])

    # 날짜 없는 줄만 있으면 일정 없음
    fails += check("날짜 없으면 빈 목록", parse([L("가정통신문"), L("학부모님께")], TODAY) == [])

    # 영어 단어는 숫자 보정하지 않음
    fails += check("영어 단어 보존", normalize("School OL") == "School OL")

    # 한 줄에 여러 일정은 아직 첫 번째만 (알려진 한계)
    return fails


if __name__ == "__main__":
    total = 0
    for fn in (test_dates, test_times, test_parse_scenarios):
        f = fn()
        total += f
        print(f"{fn.__name__}: {'통과' if f == 0 else f'{f}개 실패'}")
    n = len(DATE_CASES) + len(TIME_CASES)
    print(f"\n날짜 {len(DATE_CASES)}개 + 시간 {len(TIME_CASES)}개 + 시나리오 테스트 → "
          f"{'모두 통과 ✅' if total == 0 else f'실패 {total}개 ❌'}")
    raise SystemExit(1 if total else 0)
