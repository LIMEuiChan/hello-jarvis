// 날짜·정렬 같은 공통 도구 (docs/interface.md v0.2 규칙)

export const DATE_RE = /^\d{4}-\d{2}-\d{2}$/;
export const TIME_RE = /^\d{2}:\d{2}$/;
export const CONF_CHECK = 0.7; // 이보다 낮으면 "맞나요?"

const pad = (n) => String(n).padStart(2, '0');

export function ymd(d) {
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

export function today() {
  return ymd(new Date());
}

export function needsCheck(it) {
  if (typeof it.needs_check === 'boolean') return it.needs_check;
  return (it.source_conf ?? 1) < CONF_CHECK || (it.warnings || []).length > 0;
}

export function dateText(it) {
  if (!it.date) return '날짜 없음';
  return it.end_date ? `${it.date} ~ ${it.end_date}` : it.date;
}

export function timeText(it) {
  if (!it.time) return '하루 종일';
  return it.end_time ? `${it.time} ~ ${it.end_time}` : it.time;
}

// 이 날짜에 걸쳐 있는 일정인지 (기간 일정 포함)
export function covers(it, day) {
  if (!it.date) return false;
  const end = it.end_date || it.date;
  return it.date <= day && day <= end;
}

const cmp = (a, b) => (a < b ? -1 : a > b ? 1 : 0);

// 일정: 날짜·시간순
export function sortEvents(list) {
  return [...list].sort(
    (a, b) =>
      cmp(a.date || '9999', b.date || '9999') ||
      cmp(a.time || '99:99', b.time || '99:99') ||
      cmp(a.title, b.title)
  );
}

// 할 일: 안 끝난 것 먼저 → 마감일 → 시간 → 이름
export function sortTodos(list) {
  return [...list].sort(
    (a, b) =>
      (a.done ? 1 : 0) - (b.done ? 1 : 0) ||
      cmp(a.date || '9999', b.date || '9999') ||
      cmp(a.time || '99:99', b.time || '99:99') ||
      a.title.localeCompare(b.title, 'ko')
  );
}

// 실제로 있는 날짜인지 (2026-13-45, 2026-02-30 같은 날짜 거르기)
export function isRealDate(v) {
  if (!DATE_RE.test(v)) return false;
  const [y, m, d] = v.split('-').map(Number);
  const dt = new Date(y, m - 1, d);
  return dt.getFullYear() === y && dt.getMonth() === m - 1 && dt.getDate() === d;
}

// 00:00 ~ 23:59 인지
export function isRealTime(v) {
  if (!TIME_RE.test(v)) return false;
  const [h, m] = v.split(':').map(Number);
  return h < 24 && m < 60;
}

// 사용자가 고친 항목이 저장 가능한지. 문제 있으면 이유 문장, 괜찮으면 null
export function validate(it) {
  if (!String(it.title || '').trim()) return '제목이 비어 있어요';
  if (it.type === 'event' && !it.date) return '일정은 날짜가 꼭 있어야 해요 (날짜를 넣거나 할 일로 바꿔 주세요)';
  if (it.date && !isRealDate(it.date)) return '날짜는 2026-12-08 처럼 실제 있는 날짜로 적어 주세요';
  if (it.end_date && !isRealDate(it.end_date)) return '끝 날짜는 2026-12-09 처럼 실제 있는 날짜로 적어 주세요';
  if (it.end_date && !it.date) return '끝 날짜만 있을 수는 없어요. 시작 날짜도 넣어 주세요';
  if (it.time && !isRealTime(it.time)) return '시간은 10:00 처럼 00:00~23:59 사이로 적어 주세요';
  if (it.end_time && !isRealTime(it.end_time)) return '끝 시간은 17:00 처럼 00:00~23:59 사이로 적어 주세요';
  if (it.end_date && it.end_date < it.date) return '끝 날짜가 시작 날짜보다 빨라요';
  // 하루짜리(또는 같은 날 끝나는) 일정은 끝 시간이 시작 시간보다 빠를 수 없다
  const sameDay = !it.end_date || it.end_date === it.date;
  if (sameDay && it.time && it.end_time && it.end_time < it.time) return '끝 시간이 시작 시간보다 빨라요';
  return null;
}
