// 앱 저장 전 검사·정렬 테스트 — Expo 없이 `node app/test/utils.test.mjs` 로 실행 (Node 22 이상)
// PR #5 리뷰: 끝 날짜가 시작보다 빠르거나, 없는 날짜(2026-13-45)도 통과하던 버그를 먼저 테스트로 잡는다.
import { covers, sortEvents, sortTodos, validate } from '../src/utils.js';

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

console.log(`\n앱 검사 테스트 → ${fails === 0 ? '모두 통과 ✅' : `실패 ${fails}개 ❌`}`);
process.exit(fails ? 1 : 0);
