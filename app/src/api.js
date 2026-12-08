// 보드 서버와 주고받는 곳. 형식은 docs/interface.md v0.2.1 (3절, 3-1절)
// 설정에서 서버 주소를 비워 두면 "가짜 데이터 모드": 서버 없이 폰 안에서만 동작한다.

import AsyncStorage from '@react-native-async-storage/async-storage';
import { ImageManipulator, SaveFormat } from 'expo-image-manipulator';
import { needsCheck, uniqueNames, uploadPlan } from './utils';

// 500만 화소를 넘어서 줄이거나 HEIC를 바꿔 저장할 때의 JPEG 품질.
// 줄일 필요 없는 JPEG·PNG는 다시 저장하지 않고 원본 그대로 보낸다 (utils.js uploadPlan, PR #14 리뷰)
const JPEG_QUALITY = 0.95;

const KEY_URL = 'hj.serverUrl';
const KEY_LOCAL = 'hj.localItems';

// ---------------------------------------------------------------------------
// 서버 주소
// ---------------------------------------------------------------------------
export async function getServerUrl() {
  return (await AsyncStorage.getItem(KEY_URL)) || '';
}

export async function setServerUrl(url) {
  let u = (url || '').trim().replace(/\/+$/, '');
  if (u && !/^https?:\/\//.test(u)) u = 'http://' + u;
  await AsyncStorage.setItem(KEY_URL, u);
  return u;
}

export async function isFakeMode() {
  return !(await getServerUrl());
}

async function request(path, options = {}) {
  const base = await getServerUrl();
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), options.timeout || 60000);
  try {
    const res = await fetch(base + path, { ...options, signal: ctrl.signal });
    const text = await res.text();
    let data = null;
    try {
      data = text ? JSON.parse(text) : null;
    } catch {
      throw new Error(`서버 응답을 읽을 수 없어요 (${res.status})`);
    }
    if (!res.ok) throw new Error((data && data.error) || `서버 오류 (${res.status})`);
    return data;
  } catch (e) {
    if (e.name === 'AbortError') throw new Error('서버 응답이 없어요 (시간 초과)');
    if (e.message === 'Network request failed')
      throw new Error('서버에 연결할 수 없어요. 주소, 터널, 와이파이를 확인해 주세요');
    throw e;
  } finally {
    clearTimeout(timer);
  }
}

export async function health() {
  return request('/api/health', { timeout: 8000 });
}

// ---------------------------------------------------------------------------
// 사진 → 일정·할 일 후보
// ---------------------------------------------------------------------------
function normalizeResult(r) {
  return {
    type: r.type,
    title: r.title || '',
    date: r.date ?? null,
    time: r.time ?? null,
    end_date: r.end_date ?? null,
    end_time: r.end_time ?? null,
    items: r.items || [],
    source_conf: r.source_conf ?? 1,
    warnings: r.warnings || [],
    photos: r.photos || [],
    needs_check: needsCheck(r),
  };
}

// 사진을 보낼 준비. 계획(줄일지, 무슨 형식으로 저장할지)은 utils.js uploadPlan()이 정한다.
// 서버의 가짜 OCR이 파일 이름으로 결과를 고르기 때문에 원래 이름은 남긴다
async function prepareUpload(asset, i, name) {
  const plan = { ...uploadPlan(asset, i), name }; // name: 겹치지 않게 고친 이름 (#23)
  if (!plan.format) {
    return { uri: asset.uri, name: plan.name, type: plan.type }; // 원본 그대로
  }
  const ctx = ImageManipulator.manipulate(asset.uri);
  if (plan.resize) ctx.resize(plan.resize);
  const image = await ctx.renderAsync();
  const saved = await image.saveAsync(
    plan.format === 'png' ? { format: SaveFormat.PNG } : { compress: JPEG_QUALITY, format: SaveFormat.JPEG },
  );
  return { uri: saved.uri, name: plan.name, type: plan.type };
}

export async function scan(assets) {
  if (await isFakeMode()) return fakeScan(assets);

  const sent = sentPhotos(assets);
  const form = new FormData();
  for (let i = 0; i < assets.length; i++) {
    form.append('photos', await prepareUpload(assets[i], i, sent[i].name));
  }
  const data = await request('/api/scan', { method: 'POST', body: form, timeout: 120000 });
  const photoInfo = data.photos || [];
  return {
    fake: false,
    backend: data.ocr_backend || 'server',
    ocrMs: photoInfo.reduce((s, p) => s + (p.ocr_ms || 0), 0),
    photoCount: photoInfo.length || assets.length,
    photos: sent,
    results: (data.results || []).map(normalizeResult),
  };
}

// #23: 보낸 사진 목록. 확인 화면에서 항목마다 원본 사진을 보여 줄 때 이름으로 찾는다 (utils.photosFor)
function sentPhotos(assets) {
  const names = uniqueNames(assets.map((a, i) => uploadPlan(a, i).name));
  return assets.map((a, i) => ({ name: names[i], uri: a.uri, width: a.width, height: a.height }));
}

// ---------------------------------------------------------------------------
// 저장된 일정·할 일
// ---------------------------------------------------------------------------
const STRIP = ['needs_check', '_key', '_decision', '_editing'];
const clean = (it) => Object.fromEntries(Object.entries(it).filter(([k]) => !STRIP.includes(k)));

export async function listItems() {
  if (await isFakeMode()) return localList();
  const rows = await request('/api/events');
  return rows;
}

export async function saveItems(items) {
  const body = items.map(clean);
  if (await isFakeMode()) return localAdd(body);
  return request('/api/events', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ results: body }),
  });
}

export async function updateItem(id, changes) {
  if (await isFakeMode()) return localUpdate(id, changes);
  return request(`/api/events/${id}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(changes),
  });
}

export async function deleteItem(id) {
  if (await isFakeMode()) return localDelete(id);
  return request(`/api/events/${id}`, { method: 'DELETE' });
}

// ---------------------------------------------------------------------------
// 가짜 데이터 모드 (서버 없이 앱 화면 개발·시연 연습용)
// ---------------------------------------------------------------------------
const FAKE_RESULTS = [
  { type: 'event', title: '현장체험학습', date: '2026-12-08', time: '09:00', end_date: null, end_time: null,
    items: ['도시락', '우비', '물병'], source_conf: 0.88, warnings: [] },
  { type: 'event', title: '성과공유회 전시회', date: '2026-12-10', time: '10:00', end_date: null, end_time: '17:00',
    items: ['작품 설명 카드'], source_conf: 0.91, warnings: [] },
  { type: 'event', title: '학부모 상담주간', date: '2026-12-09', time: '14:30', end_date: null, end_time: null,
    items: [], source_conf: 0.66, warnings: [] },
  { type: 'event', title: '수학여행', date: '2026-12-17', time: null, end_date: '2026-12-18', end_time: null,
    items: ['실내화 가방'], source_conf: 0.9, warnings: ['요일 불일치: 12월 17일은 목요일'] },
  { type: 'todo', title: '참가 동의서 회신', date: '2026-12-07', time: null, end_date: null, end_time: null,
    items: [], source_conf: 0.9, warnings: [] },
  { type: 'todo', title: '성과공유회 전시회 10시~17시', date: null, time: '10:00', end_date: null, end_time: '17:00',
    items: [], source_conf: 0.84, warnings: [] },
];

function fakeScan(assets) {
  const sent = sentPhotos(assets);
  return new Promise((resolve) =>
    setTimeout(
      () =>
        resolve({
          fake: true,
          backend: 'fake (앱 안)',
          ocrMs: 0,
          photoCount: assets.length,
          photos: sent,
          results: FAKE_RESULTS.map((r) => normalizeResult({ ...r, photos: [sent[0]?.name || '가짜 사진'] })),
        }),
      700
    )
  );
}

async function localList() {
  return JSON.parse((await AsyncStorage.getItem(KEY_LOCAL)) || '[]');
}

async function localWrite(list) {
  await AsyncStorage.setItem(KEY_LOCAL, JSON.stringify(list));
}

async function localAdd(items) {
  const list = await localList();
  const base = Date.now();
  const added = items.map((it, i) => ({ ...it, id: base + i }));
  await localWrite([...list, ...added]);
  return added;
}

async function localUpdate(id, changes) {
  const list = await localList();
  const next = list.map((it) => (it.id === id ? { ...it, ...changes } : it));
  await localWrite(next);
  return next.find((it) => it.id === id);
}

async function localDelete(id) {
  await localWrite((await localList()).filter((it) => it.id !== id));
}
