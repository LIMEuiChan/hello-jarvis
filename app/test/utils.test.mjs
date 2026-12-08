// 앱 저장 전 검사·정렬 테스트 — Expo 없이 `node app/test/utils.test.mjs` 로 실행 (Node 22 이상)
// PR #5 리뷰: 끝 날짜가 시작보다 빠르거나, 없는 날짜(2026-13-45)도 통과하던 버그를 먼저 테스트로 잡는다.
import * as utils from '../src/utils.js';

const { covers, sortEvents, sortTodos, validate } = utils;
// PR #14 리뷰: 아직 없는 함수여도 테스트가 멈추지 않고 '실패'로 나오게
const uploadPlan = utils.uploadPlan || (() => ({}));
// #23: 아직 없는 함수여도 '실패'로 나오게
const uniqueNames = utils.uniqueNames || ((n) => n);
const photosFor = utils.photosFor || (() => []);

let fails = 0;
const check = (name, cond) => {
  console.log(`  ${cond ? '통과' : '[실패]'} ${name}`);
  if (!cond) fails++;
};
const ev = (o) => ({ type: 'event', title: '현장체험학습', date: '2026-12-08', ...o });

// 리뷰 버그 1: 끝 날짜가 시작보다 빠르면 거절 (안 그러면 covers()가 어느 날에도 true가 안 돼서 캘린더에서 사라짐)
check('끝 날짜가 시작보다 빠르면 거절', validate(ev({ date: '2026-12-18', end_date: '2026-12-17' })) !== null);
check('끝 날짜가 같거나 뒤면 통과', validate(ev({ date: '2026-12-17', end_date: '2026-12-18' })) === null);

// 리뷰 버그 2: 없는 날짜·시간 거절
check('없는 날짜 2026-13-45 거절', validate(ev({ date: '2026-13-45' })) !== null);
check('없는 날짜 2026-02-30 거절', validate(ev({ date: '2026-02-30' })) !== null);
check('있는 날짜 2028-02-29(윤년) 통과', validate(ev({ date: '2028-02-29' })) === null);
check('25:00, 10:60 거절', validate(ev({ time: '25:00' })) !== null && validate(ev({ end_time: '10:60' })) !== null);
check('끝 날짜만 있고 시작 날짜 없으면 거절', validate({ type: 'todo', title: 'x', end_date: '2026-12-09' }) !== null);

// 리뷰 제안: 같은 날이면 끝 시간 >= 시작 시간
check('같은 날 끝 시간이 시작보다 빠르면 거절', validate(ev({ time: '17:00', end_time: '10:00' })) !== null);
check('같은 날 10:00~17:00 통과', validate(ev({ time: '10:00', end_time: '17:00' })) === null);
check('여러 날 일정은 끝 시간이 더 일러도 통과', validate(ev({ date: '2026-12-17', end_date: '2026-12-18', time: '18:00', end_time: '09:00' })) === null);

// 기존 규칙
check('일정은 날짜 필수', validate({ type: 'event', title: 'x', date: null }) !== null);
check('할 일은 날짜 없어도 됨', validate({ type: 'todo', title: 'x', date: null }) === null);
check('기간 일정은 끝 날짜까지 캘린더에 표시', covers({ date: '2026-12-17', end_date: '2026-12-18' }, '2026-12-18'));
check('일정 정렬: 날짜 → 시간', sortEvents([
  { title: 'b', date: '2026-12-09', time: '14:30' },
  { title: 'a', date: '2026-12-09', time: null },
  { title: 'c', date: '2026-12-08', time: '09:00' },
]).map((x) => x.title).join() === 'c,b,a');
check('할 일 정렬: 안 끝난 것 → 마감일 → 이름', sortTodos([
  { title: '나', done: false }, { title: '가', done: true }, { title: '다', date: '2026-12-07', done: false },
]).map((x) => x.title).join() === '다,나,가');


// PR #14 리뷰(의람): 긴 변 기준으로 줄이면 세로로 긴 폰 캡처의 작은 글씨가 망가지고,
// 줄일 필요가 없어도 JPEG 0.8로 다시 저장하면 흐려진다 → 500만 화소 넘을 때만 줄이고, JPEG·PNG는 원본 그대로
const px = (p) => (p.resize ? p.resize.width * p.resize.height : 0);
const shot = uploadPlan({ uri: 'file:///a.png', fileName: 'kakao_capture.png', mimeType: 'image/png', width: 1080, height: 2520 }, 0);
check('폰 캡처 1080×2520 PNG는 그대로 (안 줄이고 다시 저장도 안 함)',
  shot.resize === null && shot.format === null && shot.name === 'kakao_capture.png' && shot.type === 'image/png');
const jpgSmall = uploadPlan({ uri: 'file:///b.jpg', fileName: 'notice.jpg', mimeType: 'image/jpeg', width: 1500, height: 2000 }, 0);
check('500만 화소 이하 JPEG도 그대로', jpgSmall.resize === null && jpgSmall.format === null && jpgSmall.type === 'image/jpeg');
const edge = uploadPlan({ uri: 'file:///c.jpg', fileName: 'edge.jpg', mimeType: 'image/jpeg', width: 2500, height: 2000 }, 0);
check('딱 500만 화소는 그대로', edge.resize === null && edge.format === null);
const poster = uploadPlan({ uri: 'file:///d.jpg', fileName: 'poster.jpg', mimeType: 'image/jpeg', width: 2382, height: 3369 }, 0);
check('포스터 2382×3369(800만 화소)는 500만 화소 이하로 줄임',
  !!poster.resize && px(poster) <= 5000000 && px(poster) > 4900000 && poster.format === 'jpeg' && poster.name === 'poster.jpg');
check('줄일 때 가로세로 비율 유지',
  poster.resize && Math.abs(poster.resize.width / poster.resize.height - 2382 / 3369) < 0.01);
const camera = uploadPlan({ uri: 'file:///e.jpg', fileName: 'IMG_0001.JPG', mimeType: 'image/jpeg', width: 4000, height: 3000 }, 0);
check('카메라 4000×3000(1200만 화소)도 줄임', !!camera.resize && px(camera) <= 5000000 && camera.format === 'jpeg');
const pngBig = uploadPlan({ uri: 'file:///f.png', fileName: 'scan.png', mimeType: 'image/png', width: 3000, height: 4000 }, 0);
check('큰 PNG는 줄여도 PNG로 저장 (글자 흐려지지 않게)', !!pngBig.resize && pngBig.format === 'png' && pngBig.type === 'image/png' && pngBig.name === 'scan.png');
const heic = uploadPlan({ uri: 'file:///g.heic', fileName: 'IMG_0002.HEIC', mimeType: 'image/heic', width: 1000, height: 1000 }, 0);
check('HEIC는 작아도 JPEG로 바꿈 (보드가 못 읽어서)', heic.resize === null && heic.format === 'jpeg' && heic.name === 'IMG_0002.jpg' && heic.type === 'image/jpeg');
const heicBig = uploadPlan({ uri: 'file:///h.heic', fileName: 'IMG_0003.heic', mimeType: 'image/heic', width: 3024, height: 4032 }, 0);
check('큰 HEIC는 JPEG로 바꾸면서 줄임', heicBig.format === 'jpeg' && px(heicBig) <= 5000000);
const noName = uploadPlan({ uri: 'file:///cache/abc', mimeType: 'image/jpeg', width: 800, height: 600 }, 2);
check('이름이 없으면 photo_3.jpg', noName.name === 'photo_3.jpg' && noName.format === null);

// #23 원본 사진 보기: 서버 결과의 photos(사진 이름)로 폰에 있는 원본을 찾는다
check('같은 이름 사진 두 장이면 뒤 것에 _2를 붙여 보냄',
  uniqueNames(['notice.jpg', 'notice.jpg', 'a.png']).join() === 'notice.jpg,notice_2.jpg,a.png');
check('대소문자만 다른 이름도 겹친 걸로 봄', uniqueNames(['A.jpg', 'a.jpg']).join() === 'A.jpg,a_2.jpg');
const sent = [
  { name: 'notice.jpg', uri: 'file:///1' },
  { name: 'notice_2.jpg', uri: 'file:///2' },
  { name: 'poster.jpg', uri: 'file:///3' },
];
check('항목의 photos 이름으로 원본 사진을 찾음',
  photosFor({ photos: ['poster.jpg'] }, sent).map((p) => p.uri).join() === 'file:///3');
check('여러 사진에서 나온 항목은 사진 여러 장',
  photosFor({ photos: ['notice_2.jpg', 'notice.jpg'] }, sent).map((p) => p.uri).join() === 'file:///2,file:///1');
check('이름을 못 찾으면 빈 목록 (엉뚱한 사진을 보여 주지 않음)', photosFor({ photos: ['x.jpg'] }, sent).length === 0);
check('사진이 한 장뿐이면 이름이 없어도 그 사진', photosFor({ photos: [] }, [sent[2]]).map((p) => p.uri).join() === 'file:///3');

console.log(`\n앱 검사 테스트 → ${fails === 0 ? '모두 통과 ✅' : `실패 ${fails}개 ❌`}`);
process.exit(fails ? 1 : 0);
