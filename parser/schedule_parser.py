"""parse(lines) — OCR 글자 줄 목록에서 일정(날짜·시간·제목·준비물)을 뽑는다.

입출력 형식: docs/interface.md
파이썬 기본 기능만 사용 (보드에서 pip 설치 없이 실행 가능).

※ 파일 이름을 parser.py 로 하지 않은 이유: 파이썬 3.9에는 'parser' 라는
  기본 모듈이 있어서 이름이 겹치면 엉뚱한 모듈을 불러올 수 있다.
"""

import datetime as dt
import re

WEEKDAYS = "월화수목금토일"  # date.weekday() 순서: 월=0 ... 일=6

# 연도 없는 날짜가 기준일보다 이만큼 넘게 과거면 다음 해로 본다
YEAR_ROLLOVER_DAYS = 60

# ---------------------------------------------------------------------------
# 1) 글자 정리: OCR이 숫자를 영문자로 잘못 읽는 경우(0↔O, 1↔l) 보정
# ---------------------------------------------------------------------------
_CONFUSABLE = str.maketrans({"O": "0", "o": "0", "D": "0", "I": "1", "l": "1", "|": "1", "S": "5"})
# 숫자와 헷갈리는 글자가 섞인 '날짜처럼 생긴' 덩어리만 고친다 (일반 영어 단어는 건드리지 않음)
_DATEISH = re.compile(r"[0-9OoDIl|S]{1,4}(?=\s*[년월일시./:\-])|(?<=[./\-:])\s*[0-9OoDIl|S]{1,2}")


def normalize(text):
    """전각 문자·공백 정리 + 날짜 주변 숫자 오인식 보정."""
    text = text.replace("：", ":").replace("（", "(").replace("）", ")").replace("～", "~")
    text = re.sub(r"\s+", " ", text).strip()

    def fix(m):
        chunk = m.group(0)
        # 진짜 숫자가 하나라도 있어야 고친다 (예: "lO월"처럼 전부 문자면 그대로)
        if not re.search(r"\d", chunk) and len(chunk.strip()) > 1:
            return chunk
        return chunk.translate(_CONFUSABLE)

    return _DATEISH.sub(fix, text)


# ---------------------------------------------------------------------------
# 2) 날짜 찾기
# ---------------------------------------------------------------------------
_FULL_DATE = re.compile(r"(\d{4})\s*[년.\-/]\s*(\d{1,2})\s*[월.\-/]\s*(\d{1,2})\s*일?\.?")
_KOR_DATE = re.compile(r"(\d{1,2})\s*월\s*(\d{1,2})\s*일")
_DOT_DATE = re.compile(r"(?<![\d.:])(\d{1,2})\s*[./]\s*(\d{1,2})(?![\d:])\.?")
_REL_WEEK = re.compile(r"(이번|다음|다다음)\s*주\s*([월화수목금토일])요일")
_BARE_WEEKDAY = re.compile(r"(?<![가-힣])([월화수목금토일])요일")
_REL_DAY = re.compile(r"(오늘|내일|모레|글피)")
_WEEKDAY_PAREN = re.compile(r"\(\s*([월화수목금토일])\s*(?:요일)?\s*\)")
_RANGE_MARK = re.compile(r"[~∼]|부터")
# 기간의 끝 날짜 부분 (예: "~ 12월 5일(토)", "~5일", "~12.5.", "부터 5일까지") — 제목에서 지우기 위해 찾는다
_RANGE_END = re.compile(
    r"\s*(?:[~∼\-]|부터)\s*(?:(?:\d{1,2}\s*월\s*)?\d{1,2}\s*일|\d{1,2}\s*[./]\s*\d{1,2}\.?)"
    r"(?:\s*\(\s*[월화수목금토일]\s*(?:요일)?\s*\))?\s*(?:까지)?"
)


def _make_date(year, month, day):
    try:
        return dt.date(year, month, day)
    except ValueError:
        return None


def _guess_year(month, day, today):
    d = _make_date(today.year, month, day)
    if d and (today - d).days > YEAR_ROLLOVER_DAYS:
        d = _make_date(today.year + 1, month, day)
    return d


def find_date(text, today):
    """글자 한 줄에서 첫 번째 날짜를 찾는다.

    돌려주는 값: (date 또는 None, 날짜 부분의 (시작, 끝) 위치들, 경고 목록)
    """
    warnings = []

    m = _FULL_DATE.search(text)
    if m:
        d = _make_date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if d:
            return d, [m.span()], warnings

    m = _KOR_DATE.search(text)
    if not m:
        m = _DOT_DATE.search(text)
        if m and not (1 <= int(m.group(1)) <= 12 and 1 <= int(m.group(2)) <= 31):
            m = None
    if m:
        d = _guess_year(int(m.group(1)), int(m.group(2)), today)
        if d:
            spans = [m.span()]
            # 바로 뒤 "(금)" 같은 요일 표시를 확인
            p = _WEEKDAY_PAREN.match(text, m.end()) or _WEEKDAY_PAREN.match(text, m.end() + 1)
            if p:
                spans.append(p.span())
                written = p.group(1)
                actual = WEEKDAYS[d.weekday()]
                if written != actual:
                    warnings.append(
                        f"요일 불일치: {d.isoformat()}은 {actual}요일인데 사진에는 ({written})"
                    )
            r = _RANGE_END.match(text, spans[-1][1])
            if r:
                spans.append(r.span())
                warnings.append("기간 표시가 있어 첫 날짜만 사용함")
            elif _RANGE_MARK.search(text[m.end():]):
                warnings.append("기간 표시가 있어 첫 날짜만 사용함")
            return d, spans, warnings

    m = _REL_WEEK.search(text)
    if m:
        offset = {"이번": 0, "다음": 1, "다다음": 2}[m.group(1)]
        monday = today - dt.timedelta(days=today.weekday())
        d = monday + dt.timedelta(days=7 * offset + WEEKDAYS.index(m.group(2)))
        return d, [m.span()], warnings

    m = _REL_DAY.search(text)
    if m:
        add = {"오늘": 0, "내일": 1, "모레": 2, "글피": 3}[m.group(1)]
        return today + dt.timedelta(days=add), [m.span()], warnings

    m = _BARE_WEEKDAY.search(text)
    if m:
        # "금요일"만 있으면 오늘 이후 가장 가까운 그 요일
        ahead = (WEEKDAYS.index(m.group(1)) - today.weekday()) % 7
        return today + dt.timedelta(days=ahead), [m.span()], warnings

    return None, [], warnings


# ---------------------------------------------------------------------------
# 3) 시간 찾기
# ---------------------------------------------------------------------------
_COLON_TIME = re.compile(r"(오전|오후)?\s*(\d{1,2})\s*:\s*(\d{2})")
_KOR_TIME = re.compile(r"(오전|오후)?\s*(\d{1,2})\s*시\s*(?:(\d{1,2})\s*분|(반))?")


def find_time(text):
    """돌려주는 값: ("HH:MM" 또는 None, 시간 부분의 (시작, 끝))"""
    for pattern in (_COLON_TIME, _KOR_TIME):
        m = pattern.search(text)
        if not m:
            continue
        ampm, hour = m.group(1), int(m.group(2))
        if pattern is _COLON_TIME:
            minute = int(m.group(3))
        else:
            minute = 30 if m.group(4) else int(m.group(3) or 0)
        if ampm == "오후" and hour < 12:
            hour += 12
        elif ampm is None and pattern is _KOR_TIME and 1 <= hour <= 6:
            # 학교 일정에서 "2시"는 보통 오후 2시
            hour += 12
        if 0 <= hour <= 23 and 0 <= minute <= 59:
            return f"{hour:02d}:{minute:02d}", m.span()
    return None, None


# ---------------------------------------------------------------------------
# 4) 준비물 줄
# ---------------------------------------------------------------------------
_ITEMS_LABEL = re.compile(r"(준비\s*물|지참물|지참|챙길\s*것)\s*[:：]?\s*")
_ITEM_SPLIT = re.compile(r"\s*(?:,|，|、|·|/| 및 )\s*")


def find_items(text):
    m = _ITEMS_LABEL.search(text)
    if not m:
        return None
    rest = text[m.end():]
    return [x.strip(" .") for x in _ITEM_SPLIT.split(rest) if x.strip(" .")]


# ---------------------------------------------------------------------------
# 5) 제목 정리
# ---------------------------------------------------------------------------
_LABELS = re.compile(r"(일시|날짜|일자|시간|기간|장소)\s*[:：]?")


def _cut(text, spans):
    """날짜·시간이 있던 자리를 지우고 남은 글자를 제목 후보로 만든다."""
    for start, end in sorted(spans, reverse=True):
        text = text[:start] + " " + text[end:]
    text = _LABELS.sub(" ", text)
    text = re.sub(r"[~∼]|부터|까지", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip(" -:·,.()[]")


# ---------------------------------------------------------------------------
# 6) parse — 전체 조립
# ---------------------------------------------------------------------------
def parse(lines, today=None):
    """ocr() 결과(글자 줄 목록)를 일정 목록으로 바꾼다. 형식: docs/interface.md"""
    today = today or dt.date.today()
    events = []
    pending_items = []      # 일정보다 먼저 나온 준비물 줄
    last_plain = None       # 날짜도 준비물도 없는 바로 앞 줄 (제목 후보)

    for line in lines:
        text = normalize(line.get("text", ""))
        conf = float(line.get("conf", 1.0))
        if not text:
            continue

        items = find_items(text)
        if items is not None:
            if events:
                events[-1]["items"].extend(items)
                events[-1]["source_conf"] = min(events[-1]["source_conf"], conf)
            else:
                pending_items.extend(items)
            continue

        date, date_spans, warnings = find_date(text, today)
        if date is None:
            last_plain = (text, conf)
            continue

        time, time_span = find_time(text)
        spans = date_spans + ([time_span] if time_span else [])
        title = _cut(text, spans)
        used_conf = conf

        if not title and last_plain:
            title, used_conf = last_plain[0], min(conf, last_plain[1])
            title = re.sub(r"\s*(안내|알림)$", "", title) or last_plain[0]
        if not title:
            title = "(제목 없음)"
            warnings.append("제목을 찾지 못함")

        events.append({
            "title": title,
            "date": date.isoformat(),
            "time": time,
            "items": pending_items,
            "source_conf": round(used_conf, 2),
            "warnings": warnings,
        })
        pending_items = []
        last_plain = None

    return events


if __name__ == "__main__":
    import json
    import os
    import sys

    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "npu"))
    from ocr_fake import ocr

    result = parse(ocr("samples/아무사진.jpg"), today=dt.date(2026, 11, 25))
    print(json.dumps(result, ensure_ascii=False, indent=2))
