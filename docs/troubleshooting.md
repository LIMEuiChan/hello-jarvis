# 트러블슈팅 기록

이슈를 닫을 때 "배운 점" 한 줄을 여기에 모은다. 발표의 트러블슈팅 슬라이드는 이 표로 만든다.

## 팀 프로젝트 중 해결한 문제

| 이슈 | 날짜 | 증상 | 원인 | 해결 | 배운 점 |
|---|---|---|---|---|---|
| | | | | | |

## 사전 준비 (11/12, 11/19 수업 개인 실습 기록)

팀 프로젝트 전 수업 실습에서 실제로 해결한 문제. 에러 화면 스크린샷이 남아 있다.

| 날짜 | 증상 | 원인 | 해결 |
|---|---|---|---|
| 11/19 | `onnx.load` 실행 시 `FileNotFoundError` | `yolo11n.onnx`를 아직 만들지 않음 | `yolo export ... format=onnx`로 생성 후 재실행 |
| 11/19 | ONNX 확인 코드 에러 가능성 | `inpit`, `fo rd` 오타, 메모장 탭 들여쓰기 | 오타 수정, 공백 4칸으로 통일 |
| 11/19 | `yolo11n.json`이 작업 폴더에 없음 | 슬라이드 순서상 상위 폴더에 생성 | `mv`로 작업 폴더에 옮기기 |
| 11/19 | Ultralytics 설정 폴더 쓰기 경고 | `~/.config`가 root 소유 | `sudo chown -R $USER:$USER ~/.config` |
| 11/19 | `ERROR_ALREADY_EXISTS` | cmd에서 이미 설치됨 | 재설치 없이 `wsl -d Ubuntu-22.04` 실행 |
| 11/19 | "다시 시작하면 적용" 반복, 배포 없음 | WSL 기능은 재부팅 후 활성화 | PC "다시 시작" 후 설치 명령 재실행 |
| 11/19 | `잘못된 명령줄 인수: --web--download` | 하이픈 오타 | `--web-download` |
| 11/19 | SSH 호스트 키 변경 경고 | 보드 재설치(커널 6.1.115 → 6.1.141) | 확인 후 접속, NPU 상태 재점검 |
| 11/12 | `dxrt-cli -s` → `Device not found` | 런타임만 있고 드라이버 미로드 | 드라이버 빌드 후 `modprobe` |
| 11/12 | `modprobedxrt_driver: command not found` | 띄어쓰기 누락 | `sudo modprobe dxrt_driver` |
| 11/12 | `missing 'System.map'` 경고 | 헤더 패키지에 `System.map` 없음 | `sudo depmod -a` 직접 실행 |
| 11/12 | `-bash: [: missing ']'` | `]` 앞 공백 누락 | `[ ! -L "$KBUILD" ]` |
| 11/12 | 여러 줄 명령이 첫 줄에서 끊김 | 줄 끝 `\` 뒤 공백 | 한 줄로 작성 |
| 11/12 | git 등 기본 패키지 `no installation candidate` | 패키지 목록 캐시 깨짐 | `sudo rm -rf /var/lib/apt/lists/*` 후 `sudo apt update` |

> 발표용 묶음 예: "띄어쓰기 한 칸이 명령을 바꾼 사례 3건" (modprobe, `[ ]`, `\` 뒤 공백)
