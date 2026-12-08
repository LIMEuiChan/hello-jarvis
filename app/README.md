# app/ — 헬로 자비스 Android 앱 (Expo SDK 58, B 담당)

## 실행

```bash
cd app
npm install            # 처음 한 번
npx expo start         # QR을 폰의 Expo Go로 찍기
```

폰과 노트북이 같은 와이파이여야 한다. 공용 와이파이(카페 등)는 기기끼리 막혀 있어서 안 되니 폰 핫스팟을 쓰거나 `npx expo start --tunnel`.

## 화면

| 탭 | 하는 일 |
|---|---|
| 불러오기 | 사진 찍기 / 갤러리에서 여러 장 고르기 → 분석하기. 고른 사진을 누르면 화면 가득 보기, 오른쪽 위 ✕로 빼기 (#23) |
| (확인) | 분석 결과마다 수락·수정·거절. 확신도 70% 미만이거나 경고가 있으면 주황색 "맞나요?". 위에 분석한 원본 사진, 카드마다 그 항목이 나온 사진이 작게 있고 누르면 크게 (#23) |
| 캘린더 | 월간 달력(일요일 시작), 날짜를 누르면 그날 일정. 길게 눌러 지우기 |
| 할 일 | 눌러서 완료 표시, 길게 눌러 지우기. 마감일·시간·이름순 |
| 설정 | 보드 서버 주소 입력과 연결 확인 |

## 서버 연결

- 설정에서 서버 주소를 **비워 두면 가짜 데이터 모드**: 서버 없이 폰 안에서만 동작 (화면 개발·시연 연습용)
- 보드 서버는 노트북의 SSH 터널을 거쳐 붙는다: 폰 → `http://노트북IP:5050` → SSH 터널 → 보드 `server/app.py`
- 형식은 `docs/interface.md` v0.2.1 (3절 `POST /api/scan`, 3-1절 `/api/health`·`/api/events`)
- 사진은 **500만 화소를 넘을 때만** 비율을 유지해 줄인다 (`expo-image-manipulator`). 500만 화소 이하 JPEG·PNG는 원본 그대로 보낸다 — 긴 변 기준으로 줄이거나 다시 JPEG로 저장하면 폰 캡처의 작은 글씨가 망가지기 때문 (PR #14 리뷰). HEIC 등 보드가 못 읽는 형식은 JPEG로 바꾼다. 원래 파일 이름은 남긴다
- 원본 사진 보기(#23): 서버 결과의 `results[].photos`(사진 이름)로 폰에 있는 원본을 찾는다 (`utils.photosFor`). 같은 이름 사진 두 장은 보낼 때 뒤 것에 `_2`를 붙인다 (`utils.uniqueNames`). 사진은 폰에만 있고 서버에는 이름만 간다
- 사진 업로드는 React Native 원래 `fetch`를 쓴다 (`app/.env`의 `EXPO_PUBLIC_USE_RN_FETCH=1`). Expo SDK 58의 기본 `fetch`는 `{ uri, name, type }` 사진을 못 보내서 `Unsupported FormDataPart implementation`이 난다 (#18). `.env`를 바꾸면 `npx expo start -c`로 캐시를 지우고 다시 시작

## 테스트

```bash
node app/test/utils.test.mjs   # 저장 전 검사·정렬 (Expo 없이, Node 22 이상)
```

저장 전 검사: 일정은 날짜 필수, 날짜는 실제 있는 날짜, 시간은 00:00~23:59, 끝 날짜 ≥ 시작 날짜, 같은 날이면 끝 시간 ≥ 시작 시간

## 코드 구조

```
App.js                 아래 탭과 확인 화면 전환
src/api.js             서버 요청 + 가짜 데이터 모드
src/utils.js           날짜 표시, 정렬, 저장 전 검사 (interface.md v0.2 규칙)
test/utils.test.mjs    utils.js 테스트
src/theme.js           색과 공통 스타일
src/screens/           ScanScreen, ReviewScreen, CalendarScreen, TodoScreen, SettingsScreen
src/components/        PhotoViewer (사진 화면 가득 보기 · 옆으로 넘기기 · 핀치줌 · 두 번 탭 확대, #23)
```

## APK 만들기 (#20)

Expo Go 없이 폰에 "헬로 자비스" 앱을 따로 설치한다. 빌드는 Expo 클라우드(EAS)에서 한다.

> **빌드는 의찬(LIMEuiChan)의 Expo 계정에서 한다.** EAS 프로젝트(`extra.eas.projectId`)가 그 계정에 묶여 있어서, 다른 팀원이 빌드하려면 Expo 프로젝트에 초대를 받아야 한다. 설치만 할 거면 빌드 링크로 받으면 된다.

```bash
npm install -g eas-cli          # 처음 한 번
eas login                       # 브라우저가 열림 (구글로 가입한 계정도 됨)
cd app
npm install                     # expo-build-properties도 package.json에 들어 있다
eas build -p android --profile preview   # 10~20분, 끝나면 설치 링크·QR이 나옴
```

- `eas.json`의 `preview` 프로필이 `.apk`를 만든다. 기본 `production`은 스토어용 `.aab`라 폰에 바로 못 깐다
- `app.json`의 `android.package`(`com.hellojarvis.app`)는 앱의 고유 이름이다. 한 번 정하면 바꾸지 않는다
- 보드 서버가 `http://`라서 Android 9 이상은 기본으로 막는다. `expo-build-properties`의 `usesCleartextTraffic: true`로 연다 (Expo Go는 개발용이라 원래 열려 있어서 몰랐던 차이)
- `app/.env`(`EXPO_PUBLIC_USE_RN_FETCH=1`, #18)는 빌드할 때 앱에 들어간다
- 처음 `eas build` 때 `eas init`이 프로젝트를 만들고 `app.json`에 `extra.eas.projectId`를 넣는다. 이건 커밋한다 (비밀 정보 아님)
