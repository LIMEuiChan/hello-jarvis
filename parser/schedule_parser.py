"""parse(lines) — OCR 글자 줄 목록에서 일정·할 일(날짜·시간·제목·준비물)을 뽑는다.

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
_FULL_DATE = re.compile(r"(\d{4})\s*[년.\-/,]\s*(\d{1,2})\s*[월.\-/]\s*(\d{1,2})\s*일?\.?")
_KOR_DATE = re.compile(r"(\d{1,2})\s*월\s*(\d{1,2})\s*일")
_DOT_DATE = re.compile(r"(?<![\d.:])(\d{1,2})\s*[./]\s*(\d{1,2})(?![\d:])\.?")
_REL_WEEK = re.compile(r"(이번|다음|다다음)\s*주\s*([월화수목금토일])요일")
_BARE_WEEKDAY = re.compile(r"(?<![가-힣])([월화수목금토일])요일")
_REL_DAY = re.compile(r"(오늘|내일|모레|글피)")
_WEEKDAY_PAREN = re.compile(r"\(\s*([월화수목금토일])\s*(?:요일)?\s*\)")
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


def _range_end(chunk, start):
    """기간의 끝 부분(예: "~ 12월 5일(토)", "~5일", "~12.5.")에서 끝 날짜를 만든다."""
    m = re.search(r"(\d{1,2})\s*[./]\s*(\d{1,2})", chunk)
    if m:
        month, day = int(m.group(1)), int(m.group(2))
    else:
        m = re.search(r"(?:(\d{1,2})\s*월\s*)?(\d{1,2})\s*일", chunk)
        if not m:
            return None
        month = int(m.group(1)) if m.group(1) else None
        day = int(m.group(2))

    if month is None:
        # "12월 4일~5일"처럼 끝에 월이 없으면 시작과 같은 달. 날짜가 거꾸로면 다음 달 (12월 30일~2일)
        end = _make_date(start.year, start.month, day)
        if end and end < start:
            next_month = start.month % 12 + 1
            end = _make_date(start.year + (start.month == 12), next_month, day)
        return end
    # 끝 월이 시작 월보다 작으면 해가 바뀐 것 (12월 30일~1월 2일)
    return _make_date(start.year + (month < start.month), month, day)


def find_date(text, today):
    """글자 한 줄에서 첫 번째 날짜를 찾는다.

    돌려주는 값: (date 또는 None, 날짜 부분의 (시작, 끝) 위치들, 경고 목록)
    기간의 끝 날짜까지 필요하면 find_date_range()를 쓴다.
    """
    d, _, spans, warnings = find_date_range(text, today)
    return d, spans, warnings


def find_date_range(text, today):
    """글자 한 줄에서 첫 번째 날짜와, 기간이면 끝 날짜를 찾는다.

    돌려주는 값: (시작 date 또는 None, 끝 date 또는 None, 날짜 부분 위치들, 경고 목록)
    """
    warnings = []
    end = None

    d = None
    m = _FULL_DATE.search(text)
    if m:
        d = _make_date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    if d is None:
        m = _KOR_DATE.search(text)
        if not m:
            m = _DOT_DATE.search(text)
            if m and not (1 <= int(m.group(1)) <= 12 and 1 <= int(m.group(2)) <= 31):
                m = None
        if m:
            d = _guess_year(int(m.group(1)), int(m.group(2)), today)
    if m:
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
                end = _range_end(r.group(0), d)
                if end is None or end < d:
                    end = None
                    warnings.append("기간 끝 날짜를 읽지 못해 첫 날짜만 사용함")
            elif re.match(r"\s*(?:[~∼]|부터)", text[spans[-1][1]:]):
                # 날짜 바로 뒤에 "~"가 있는데 끝 날짜 모양이 아님 (시간 범위 "10:00~17:00"은 해당 없음)
                warnings.append("기간 끝 날짜를 읽지 못해 첫 날짜만 사용함")
            return d, end, spans, warnings

    m = _REL_WEEK.search(text)
    if m:
        offset = {"이번": 0, "다음": 1, "다다음": 2}[m.group(1)]
        monday = today - dt.timedelta(days=today.weekday())
        d = monday + dt.timedelta(days=7 * offset + WEEKDAYS.index(m.group(2)))
        return d, None, [m.span()], warnings

    m = _REL_DAY.search(text)
    if m:
        add = {"오늘": 0, "내일": 1, "모레": 2, "글피": 3}[m.group(1)]
        return today + dt.timedelta(days=add), None, [m.span()], warnings

    m = _BARE_WEEKDAY.search(text)
    if m:
        # "금요일"만 있으면 오늘 이후 가장 가까운 그 요일
        ahead = (WEEKDAYS.index(m.group(1)) - today.weekday()) % 7
        return today + dt.timedelta(days=ahead), None, [m.span()], warnings

    return None, None, [], warnings


# ---------------------------------------------------------------------------
# 3) 시간 찾기
# ---------------------------------------------------------------------------
_COLON_TIME = re.compile(r"(오전|오후)?\s*(\d{1,2})\s*:\s*(\d{2})")
_KOR_TIME = re.compile(r"(오전|오후)?\s*(\d{1,2})\s*시(?!간)\s*(?:(\d{1,2})\s*분|(반))?")


_TIME_RANGE_SEP = re.compile(r"\s*(?:[~∼\-–]|부터)\s*")


def _to_hhmm(m, pattern):
    """정규식 결과를 "HH:MM"으로. 말이 안 되는 시간이면 None."""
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
        return f"{hour:02d}:{minute:02d}"
    return None


def find_time(text):
    """돌려주는 값: ("HH:MM" 또는 None, 시간 부분의 (시작, 끝))"""
    for pattern in (_COLON_TIME, _KOR_TIME):
        m = pattern.search(text)
        if m:
            hhmm = _to_hhmm(m, pattern)
            if hhmm:
                return hhmm, m.span()
    return None, None


def _time_at(text, pos):
    """text의 pos 위치에서 바로 시작하는 시간을 읽는다."""
    for pattern in (_COLON_TIME, _KOR_TIME):
        m = pattern.match(text, pos)
        if m:
            hhmm = _to_hhmm(m, pattern)
            if hhmm:
                return hhmm, m.span()
    return None, None


def find_time_range(text):
    """시작 시간과, "10:00~17:00"·"10시부터 17시" 같은 범위면 끝 시간까지 찾는다.

    돌려주는 값: (시작 "HH:MM" 또는 None, 끝 "HH:MM" 또는 None, 지울 위치들)
    """
    start, span = find_time(text)
    if not start:
        return None, None, []
    sep = _TIME_RANGE_SEP.match(text, span[1])
    if sep:
        end, end_span = _time_at(text, sep.end())
        if end:
            # 시작 시간부터 끝 시간까지 한 덩어리로 지운다 (끝 시간이 제목에 남지 않게)
            return start, end, [(span[0], end_span[1])]
    return start, None, [span]


# ---------------------------------------------------------------------------
# 4) 준비물 줄
# ---------------------------------------------------------------------------
_ITEMS_LABEL = re.compile(r"(준비\s*물|지참\s*물|지참(?=\s*[:：])|챙길\s*것)\s*[:：]?\s*")
_BULLET = re.compile(r"^\s*[-·•▪◦*]\s*")  # 준비물 제목 줄 아래 목록의 머리표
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
    text = _WEEKDAY_PAREN.sub(" ", text)
    text = _LABELS.sub(" ", text)
    text = re.sub(r"[~∼]|부터|까지", " ", text)
    return _clean_title(text)


_NUMBERING = re.compile(r"^\s*(?:\d{1,2}|[가나다라마바사아자차카타파하])\s*[.)]\s*")   # "1." "7)" "다." 같은 항목 번호 ([가-하]는 "강"까지 포함해서 안 씀)
_SCHOOL_YEAR = re.compile(r"^\s*\d{4}\s*학년도\s*")


def _clean_title(text):
    text = re.sub(r"\s+", " ", text).strip(" -:·,.()[]")
    text = _NUMBERING.sub("", text)
    text = _SCHOOL_YEAR.sub("", text)
    text = text.strip(" -:·,.()[]")
    # 한글이 하나도 없으면 OCR 잡음("L")이나 폰 상태 표시줄("SKT")로 본다
    return text if re.search(r"[가-힣]", text) else ""


def _is_sentence(text):
    """인사말·안내 문장("...바랍니다.", "※ ...")은 제목 후보가 아니다."""
    t = text.strip()
    return t.startswith("※") or bool(re.search(r"(다|요|까|음|함|임)\s*[.?!]?$", t) and len(t) > 15)


# ---------------------------------------------------------------------------
# 6) parse — 전체 조립
# ---------------------------------------------------------------------------
# 할 일로 보는 말 (docs/interface.md v0.2 2절). "준비"는 "준비물:" 줄과, "까지"는 기간과 겹쳐서 넣지 않는다
TODO_WORDS = ("제출", "회신", "신청", "접수", "납부", "반납", "챙기기", "가져오기")  # "접수": 포스터의 "접수기간" (PR #32 리뷰)


def _is_todo(text):
    return any(w in text for w in TODO_WORDS)


def _box(line):
    b = line.get("box")
    return b if b and len(b) == 4 and b[2] > b[0] else None


def _rows(lines):
    """같은 높이(세로 가운데가 줄 높이 절반 안)에 있는 줄끼리 한 행으로 묶는다. 행 안은 왼쪽→오른쪽."""
    rows = []
    for ln in sorted(lines, key=lambda l: (_box(l)[1] + _box(l)[3]) / 2):
        b = _box(ln)
        mid, h = (b[1] + b[3]) / 2, b[3] - b[1]
        if rows and abs(mid - rows[-1][0]) <= max(h, rows[-1][1]) / 2:
            rows[-1][2].append(ln)
        else:
            rows.append([mid, h, [ln]])
    return [sorted(r[2], key=lambda l: _box(l)[0]) for r in rows]


def _cell_kind(text, today):
    """표 칸 종류: when(날짜·시간만) / short(4글자 이하) / text"""
    t = normalize(text)
    d, _, d_spans, _ = find_date_range(t, today)
    tm, _, t_spans = find_time_range(t)
    rest = re.sub(r"[^0-9A-Za-z가-힣]", "", _cut(t, d_spans + t_spans))
    if (d or tm) and len(rest) <= 1:      # "(화)" 같은 요일 한 글자는 남아도 됨
        return "when"
    return "short" if len(rest) <= 4 else "text"


def _is_table(rows, split, today):
    """왼쪽·오른쪽 칸이 같은 행에 짝지어 있고, 짝지은 행 대부분에서 양쪽 칸 종류가 다르면 표.

    두 단 안내문은 같은 높이에 줄이 있어도 양쪽이 비슷한 종류(날짜+제목 / 날짜+제목)고,
    표는 한쪽이 날짜·시간·짧은 말(날짜 칸, 비고 칸)이고 다른 쪽이 긴 내용이다.
    """
    paired = differ = 0
    for row in rows:
        left = " ".join(l["text"] for l in row if _box(l)[2] <= split)
        right = " ".join(l["text"] for l in row if _box(l)[0] >= split)
        if left and right:
            paired += 1
            differ += _cell_kind(left, today) != _cell_kind(right, today)
    return paired >= 2 and differ * 10 >= paired * 6


def _has_date(lines, today):
    """줄 가운데 날짜가 있는 줄이 하나라도 있는지."""
    return any(find_date_range(normalize(l.get("text", "")), today)[0] for l in lines)


def _merge_row(row):
    """표의 한 행(칸 여러 개)을 글자 줄 하나로 합친다."""
    if len(row) == 1:
        return row[0]
    bs = [_box(l) for l in row]
    return {"text": " ".join(l.get("text", "") for l in row),
            "box": [min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs)],
            "conf": min(float(l.get("conf", 1.0)) for l in row)}


def _merge_flow(lines):
    """한 단으로 읽는 줄들에서, 같은 높이에 나뉘어 나온 상자(시간 칸 + 내용 칸 등)를 한 줄로 합친다."""
    if len(lines) < 2 or not all(_box(l) for l in lines):
        return lines
    return [_merge_row(r) for r in _rows(lines)]


def split_columns(lines, today=None):
    """두 단 편집이면 box의 x 좌표로 단을 나눈다 (docs/interface.md v0.2, #7).

    ocr()는 위→아래, 같은 줄이면 왼쪽→오른쪽으로 주기 때문에 두 단 안내문은 왼쪽·오른쪽 줄이 번갈아 섞여 들어온다.
    1. 단 경계 x를 찾는다 (경계 왼쪽에서 끝나는 줄·경계에서 시작하는 줄이 각각 2줄 이상,
       경계를 가로지르는 줄은 3분의 1 이하)
    2. 경계를 가로지르는 줄(제목, 본문 문단)을 구분선으로 보고, 그 사이 구간마다 따로 판단한다
       - 양쪽에 2줄 이상 + 양쪽 다 날짜 있는 줄이 있음 + 표가 아님 → 두 단: [왼쪽 단], [오른쪽 단]
       - 표 → 같은 행 칸을 한 줄로 합쳐 한 단처럼 읽는다
    3. 한 단으로 읽는 부분은 위→아래 순서 그대로 이어 붙인다 (문맥이 끊기지 않게)
    돌려주는 값: 줄 묶음 목록. 한 단이면 [전체]
    today: 날짜를 읽을 기준 날짜. parse()가 받은 값을 그대로 넘긴다 (v0.2.5)
    """
    today = today or dt.date.today()
    valid = [_box(ln) for ln in lines if _box(ln)]
    if len(valid) < 4:
        return [lines]

    best = None
    for split in sorted({b[0] for b in valid}):
        left = [b for b in valid if b[2] <= split]
        right = [b for b in valid if b[0] >= split]
        cross = len(valid) - len(left) - len(right)
        if len(left) >= 2 and len(right) >= 2 and cross * 3 <= len(valid):
            score = min(len(left), len(right))
            if best is None or score > best[0]:
                best = (score, split)
    if best is None:
        return [_merge_flow(lines)]
    split = best[1]

    groups, flow, segment = [], [], []   # flow: 한 단으로 이어 읽는 줄, segment: 구분선 사이 줄

    def close_segment():
        nonlocal flow
        if not segment:
            return
        rows = _rows(segment)
        left = [l for l in segment if _box(l)[2] <= split]
        right = [l for l in segment if _box(l)[0] >= split]
        if _is_table(rows, split, today):
            flow += [_merge_row(r) for r in rows]
        # 두 단 안내문은 양쪽 단에 각각 일정(날짜)이 있다. 한쪽에만 날짜가 있으면 표의 "비고" 칸이나
        # 포스터의 강사 소개 칸이라, 나누면 준비물·날짜 줄이 일정과 다른 묶음으로 떨어진다 (#15)
        elif len(left) >= 2 and len(right) >= 2 and _has_date(left, today) and _has_date(right, today):
            if flow:
                groups.append(flow)
            groups.extend([left, right])
            flow = []
        else:
            flow += _merge_flow(segment)
        segment.clear()

    for ln in lines:
        b = _box(ln)
        if b is None or (b[0] < split < b[2]):   # box 없음 / 경계를 가로지르는 줄 = 구분선
            close_segment()
            flow.append(ln)
        else:
            segment.append(ln)
    close_segment()
    if flow:
        groups.append(flow)
    return groups


def _item(type_, title, date, time, end_date, end_time, items, conf, warnings):
    # 키 순서는 docs/interface.md v0.2 표 순서
    return {
        "type": type_,
        "title": title,
        "date": date.isoformat() if date else None,
        "time": time,
        "end_date": end_date.isoformat() if end_date else None,
        "end_time": end_time,
        "items": items,
        "source_conf": round(conf, 2),
        "warnings": warnings,
    }


TIMETABLE_MIN = 3   # 날짜 줄 사이에 "시간+내용" 줄이 이만큼 있으면 시간표 (v0.2.5)
TIMETABLE_AFTER_END = 60   # 위 일정 끝보다 이만큼(분) 넘게 뒤에 시작하는 줄은 덩어리 안이어도 할 일로 남김 (PR #31 리뷰)


def _minutes(hhmm):
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def _timetable_lines(lines, today):
    """시간표 줄 번호 모음 (#15 원인 3, docs/interface.md v0.2.5).

    날짜만 있는 줄("2일차 11.27(금)" 같은 머리 줄) 사이(단의 처음·끝 포함)에서 날짜 없는 "시간+내용" 줄을 센다.
    3줄 이상이면 행사 시간표(1일차 일정, 강의 시간표)로 보고 그 줄들은 항목을 만들지 않는다.
    - 날짜와 시간이 같이 있는 줄은 덩어리를 끊지 않는다. 옆 칸의 큰 날짜 글자가 시간표 한 행에
      합쳐져 들어오는 일이 있어서다 (REAL5 초대장). 그 줄 자체는 원래대로 일정이 된다
    - 할 일 말("제출" 등)이 있는 줄은 세지 않는다 → 할 일로 남는다
    - 덩어리 안이어도 위 일정(덩어리가 시작되기 전 마지막 날짜+시간 줄) 끝보다 1시간 넘게 뒤에 시작하는 줄은
      표시하지 않는다 → 원래 규칙대로 할 일로 남는다 ("학부모 설명회 19:00"이 조용히 사라지지 않게, PR #31 리뷰).
      위 일정에 끝 시간이 없으면 길이를 모르니 이 예외는 안 쓴다
    """
    marked, run = set(), []   # run: (줄 번호, 시작 시간, 위 일정 끝 시간)
    end_above = None          # 덩어리가 시작되기 전 마지막 일정의 끝 시간

    def close():
        if len(run) >= TIMETABLE_MIN:
            for i, start, end in run:
                if end is None or _minutes(start) <= _minutes(end) + TIMETABLE_AFTER_END:
                    marked.add(i)
        run.clear()

    for i, line in enumerate(lines):
        text = normalize(line.get("text", ""))
        if not text or find_items(text) is not None:
            continue
        date = find_date_range(text, today)[0]
        time, end_time, spans = find_time_range(text)
        if date:
            if not time:
                close()
                end_above = None
            elif not run:
                end_above = end_time   # 덩어리 앞의 일정. 덩어리 중간에 합쳐 들어온 날짜 줄(REAL5)은 기준으로 안 씀
            continue
        if time and _cut(text, spans) and not _is_todo(text):
            run.append((i, time, end_above))
    close()
    return marked


def _parse_group(lines, today):
    """한 단(또는 한 단짜리 안내문 전체)을 위에서 아래로 읽는다."""
    out = []
    pending_items = []      # 일정보다 먼저 나온 준비물 줄
    last_plain = None       # 날짜도 준비물도 없는 바로 앞 줄 (제목 후보)
    last_event = None       # 같은 단에서 가장 최근 event (붙는 줄이 여기 붙음)
    item_list = False       # "4. 공통 준비물"처럼 제목만 있는 줄 다음이면, 아래 "-" 목록을 준비물로 받는다
    label = None            # 바로 앞 줄이 "접수기간"처럼 할 일 말 + 이름표뿐인 줄이면 그 할 일 말 (v0.2.5)

    def add_items(items, conf):
        if last_event is not None:
            last_event["items"].extend(items)
            last_event["source_conf"] = round(min(last_event["source_conf"], conf), 2)
        else:
            pending_items.extend(items)

    timetable = _timetable_lines(lines, today)
    for i, line in enumerate(lines):
        if i in timetable:      # 시간표 덩어리 (v0.2.5)
            continue
        text = normalize(line.get("text", ""))
        conf = float(line.get("conf", 1.0))
        if not text:
            continue
        use_label, label = label, None   # 이름표는 바로 다음 줄에만 쓴다

        # 붙는 줄 0: 준비물 제목 줄 아래의 "-" 목록 (#15-2)
        if item_list and _BULLET.match(text):
            add_items([x.strip(" .") for x in _ITEM_SPLIT.split(_BULLET.sub("", text)) if x.strip(" .")], conf)
            continue
        item_list = False

        # 붙는 줄 1: "준비물:" 줄 → 바로 위 event에. 뒤에 아무것도 없으면 다음 "-" 줄들이 목록
        items = find_items(text)
        if items is not None:
            add_items(items, conf)
            item_list = not items
            continue

        date, end_date, date_spans, warnings = find_date_range(text, today)
        time, end_time, time_spans = find_time_range(text)
        title = _cut(text, date_spans + time_spans)

        if date is None:
            # 붙는 줄 2: 시간만 있는 줄 (예: "10:00~17:00") → 바로 위 event에
            if time and not title:
                if last_event is not None and last_event["time"] is None:
                    last_event["time"], last_event["end_time"] = time, end_time
                    last_event["source_conf"] = round(min(last_event["source_conf"], conf), 2)
                continue
            # 날짜 없이 시간+내용만 있는 줄이 일정 아래에 오고, 그 시간이 일정 시간 범위 안이면
            # 그 일정의 시간표(표의 한 행)로 보고 따로 만들지 않는다 (#15).
            # 범위 밖("학부모 설명회 19:00")이면 할 일로 남겨서 확인 화면에서 사람이 거른다 (PR #21 리뷰, #12)
            if (time and title and last_event is not None and not _is_todo(text)
                    and last_event["time"] and last_event["time"] <= time
                    and (end_time or time) <= (last_event["end_time"] or last_event["time"])):
                continue
            # "접수기간"처럼 이름표를 빼면 할 일 말 하나만 남는 줄은 따로 만들지 않고, 날짜가 옆 칸(다음 줄)에 있는
            # 포스터 모양으로 보고 다음 날짜 줄의 제목·종류(todo)로 쓴다 (REAL6, PR #32 리뷰)
            if title in TODO_WORDS and not time:
                label = title
                continue
            # type 규칙 1: 날짜가 없으면 todo. 다만 할 일 말도 시간도 없는 줄은
            # 머리말("가정통신문")이나 다음 줄의 제목 후보("현장체험학습 안내")로 본다
            if title and (time or _is_todo(text)):
                out.append(_item("todo", title, None, time, None, end_time, [], conf, warnings))
                last_plain = None
                continue
            # 인사말·안내 문장은 제목 후보로 안 쓰고, 앞의 제목 후보를 그대로 둔다 (#15-4)
            if not _is_sentence(text):
                last_plain = (text, conf)
            continue

        used_conf = conf
        if not title and use_label:
            title = use_label
        # 제목이 "신청"·"제출"처럼 할 일 말 하나뿐이면 위 줄 제목을 앞에 붙인다 ("겨울 독서 교실" + "신청기간: ...")
        if title in TODO_WORDS and last_plain:
            title, used_conf = f"{_clean_title(last_plain[0])} {title}".strip(), min(conf, last_plain[1])
        if not title and last_plain:
            plain = _clean_title(last_plain[0])
            title, used_conf = re.sub(r"\s*(안내|알림)$", "", plain) or plain, min(conf, last_plain[1])
        if not title:
            # 제목 후보도 없이 날짜만 있는 줄 (맨 아래 발행일 "2026년 12월 4일" 등)은 일정으로 만들지 않는다 (#15-4)
            if not time and not end_date:
                continue
            title = "(제목 없음)"
            warnings.append("제목을 찾지 못함")

        # type 규칙 2·3: 날짜가 있어도 할 일 말이 있으면 todo(date는 마감일), 나머지는 event
        if _is_todo(text) or use_label:
            out.append(_item("todo", title, date, time, end_date, end_time, [], used_conf, warnings))
        else:
            ev = _item("event", title, date, time, end_date, end_time, pending_items, used_conf, warnings)
            out.append(ev)
            pending_items = []
            last_event = ev
        last_plain = None

    return out


def parse(lines, today=None):
    """ocr() 결과(글자 줄 목록)를 일정·할 일 목록으로 바꾼다. 형식: docs/interface.md v0.2"""
    today = today or dt.date.today()
    results = []
    for group in split_columns(lines, today):
        results.extend(_parse_group(group, today))
    return results


if __name__ == "__main__":
    import json
    import os
    import sys

    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "npu"))
    from ocr_fake import ocr

    result = parse(ocr(__file__), today=dt.date(2026, 11, 25))
    print(json.dumps(result, ensure_ascii=False, indent=2))
