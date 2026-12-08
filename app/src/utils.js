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

// ---------------------------------------------------------------------------
// 올리기 전 사진 처리 계획 (PR #14 리뷰)
// - 500만 화소 이하 JPEG·PNG는 원본 그대로 보낸다. 긴 변 기준으로 줄이면 세로로 긴 폰 캡처(1080×2520)의
//   작은 글씨가 망가지고, 줄일 필요가 없어도 JPEG로 다시 저장하면 글씨가 흐려지기 때문
// - 500만 화소를 넘으면 비율을 유지한 채 500만 화소 이하로 줄인다 (PNG는 PNG로, 나머지는 JPEG로 저장)
// - HEIC 등 보드가 못 읽는 형식은 크기와 상관없이 JPEG로 바꾼다
// 실제로 줄이고 저장하는 건 api.js(expo-image-manipulator). 여기는 계산만 해서 Expo 없이 테스트한다
// ---------------------------------------------------------------------------
export const MAX_PIXELS = 5000000;

const KEEP_TYPES = { 'image/jpeg': 'jpg', 'image/png': 'png' };
const EXT_TYPES = {
  jpg: 'image/jpeg', jpeg: 'image/jpeg', png: 'image/png',
  heic: 'image/heic', heif: 'image/heif', webp: 'image/webp',
};

function imageType(asset) {
  const m = (asset.mimeType || '').toLowerCase();
  if (m) return m === 'image/jpg' ? 'image/jpeg' : m;
  const ext = ((asset.fileName || asset.uri || '').match(/\.([a-z0-9]+)(?:\?.*)?$/i) || [])[1];
  return EXT_TYPES[(ext || '').toLowerCase()] || '';
}

// 돌려주는 값: { resize: {width, height} | null, format: null(원본 그대로) | 'jpeg' | 'png', name, type }
export function uploadPlan(asset, i = 0) {
  const type = imageType(asset);
  const original = asset.fileName || `photo_${i + 1}.${KEEP_TYPES[type] || 'jpg'}`;
  const w = asset.width || 0;
  const h = asset.height || 0;
  const tooBig = w * h > MAX_PIXELS;

  if (KEEP_TYPES[type] && !tooBig) {
    return { resize: null, format: null, name: original, type };
  }
  const format = type === 'image/png' ? 'png' : 'jpeg';
  const name = original.replace(/\.[^.]+$/, '') + (format === 'png' ? '.png' : '.jpg');
  let resize = null;
  if (tooBig) {
    const s = Math.sqrt(MAX_PIXELS / (w * h));
    resize = { width: Math.floor(w * s), height: Math.floor(h * s) };
  }
  return { resize, format, name, type: format === 'png' ? 'image/png' : 'image/jpeg' };
}

// ---------------------------------------------------------------------------
// #23 원본 사진 보기: 서버 결과의 photos(사진 이름)로 폰에 있는 원본 사진을 찾는다
// ---------------------------------------------------------------------------

// 같은 이름 사진이 두 장이면 서버 결과만 보고는 어느 사진인지 모르니, 보낼 때 이름을 겹치지 않게 한다
export function uniqueNames(names) {
  const used = new Set();
  return names.map((n) => {
    const dot = n.lastIndexOf('.');
    const stem = dot > 0 ? n.slice(0, dot) : n;
    const ext = dot > 0 ? n.slice(dot) : '';
    let name = n;
    for (let k = 2; used.has(name.toLowerCase()); k++) name = `${stem}_${k}${ext}`;
    used.add(name.toLowerCase());
    return name;
  });
}

// 항목의 photos 이름 → 보낸 사진 [{ name, uri, width, height }]. 못 찾으면 빈 목록(엉뚱한 사진은 안 보여 줌)
export function photosFor(item, sent) {
  const found = (item.photos || []).map((n) => sent.find((p) => p.name === n)).filter(Boolean);
  if (found.length) return found;
  return sent.length === 1 ? [sent[0]] : [];
}
