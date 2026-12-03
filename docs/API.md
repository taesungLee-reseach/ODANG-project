# Tank Challenge 2.0 연결

서버 하나는 하나의 전차 임무를 관리합니다. 기본 포트는 5000이며 `config/demo.json`의 `server`에서 바꿀 수 있습니다. 아래는 현재 서버가 제공하는 요청·응답 규격입니다.

## 주 실행 API

| 요청 | 입력 | 출력 |
|---|---|---|
| POST `/detect` | multipart의 `image` 파일 | `className`, `bbox`, `confidence`, 표시 옵션을 가진 배열 |
| POST `/get_action` | position, turret JSON | 이동·포탑·발사 명령 및 상태별 debug |
| POST `/update_bullet` | `hit`를 포함한 JSON | `{"status":"OK"}` |
| POST `/reset_mission` | 본문 없이 호출 가능 | 전체 임무 상태 초기화 |
| GET `/status` | 없음 | 임무 상태, 경유지, 현재 위치, 완료 여부 |

`/get_action`의 입력 예시:

```json
{"position":{"x":134.0,"y":8.84,"z":104.0},"turret":{"x":0.0,"y":5.0}}
```

position에는 x·z, turret에는 x·y가 필요합니다. position.y는 없으면 0을 사용합니다. 모든 숫자는 유한해야 합니다. `turret.x`는 수평각, `turret.y`는 수직각으로 사용합니다.

이동 시에는 `moveWS`, `moveAD`, `turretQE`, `turretRF`, `fire`, `debug`를 반환합니다. 사격 중에는 정지·좌우 회전·상하 회전·발사 중 필요한 필드만 반환할 수 있습니다. 예를 들면 `{"fire":true}`입니다.

`hit`가 true이거나 문자열에 `Tank` 또는 `enemy`가 포함되면 명중으로 판단합니다. 그 외에는 미스로 처리합니다. 문자열 비교는 대소문자를 구분합니다.

## 경유지 관리 API

| 요청 | 입력 필드 |
|---|---|
| POST `/set_waypoints` | waypoints 배열, final_destination 중 필요한 항목 |
| POST `/add_waypoint` | waypoint 객체 |
| POST `/set_waypoint_firing` | index, fire, target |
| POST `/remove_waypoint` | index |

경유지 객체는 x·z와 선택적인 y·fire·target을 가집니다. 사격 이벤트가 되려면 fire=true와 target 위치가 모두 필요합니다. 잘못된 값은 400이며 부분 변경을 적용하지 않습니다. 전체 경로 교체나 경유지 삭제는 인덱스·사격 이력이 섞이지 않도록 임무를 처음부터 시작합니다.
