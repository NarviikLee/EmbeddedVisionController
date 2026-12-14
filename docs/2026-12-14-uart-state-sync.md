# 2026-12-14 UART 상태 동기화 변경 대조

## 작업 범위

사용자 작업 트리를 먼저 확인하고 누락된 Python 상태 초기화와 화면 표시만 보완했습니다. 사전 적용된 코드를 중복 구현하지 않았고 PAN/TILT 알고리즘·PWM·히스테리시스·EMA·송신 간격은 바꾸지 않았습니다.

## 기존 작업 트리에 반영돼 있던 항목

- receive_available_packets(ser, rx_buffer): in_waiting만큼 현재 바이트를 읽고 LF 단위로 parse_packet 호출, 분할 꼬리는 bytearray에 보관
- 최대 수신 행 64바이트 제한, 잘못된 형식·디코딩 실패 행 제외
- SYS:ACTIVE/SAFE_HOLD/READY를 stm32_state에 반영
- READY + tracking_enabled일 때만 1초 주기 조건으로 RESUME 요청
- ACTIVE일 때만 추적 MOVE 송신
- PAUSED에서도 0.5초 주기 조건 Heartbeat 유지, 추적 MOVE와 RESUME 요청 중단
- SPACE 정지 명령은 ACTIVE에서만 CENTER,CENTER 송신
- SYS:ALIVE, SYS:RESUME 및 MOVE 패킷 형식 유지

주기는 영상 루프의 지연 영향을 받으며 실시간 주기를 보장하지 않습니다. 수신도 단일 소비자가 in_waiting 스냅샷을 읽는 구조로, 카메라·추론과 독립적인 수신 스레드를 추가하지 않았습니다.

## 이번 보완

SAFE_HOLD 또는 ACTIVE로 상태가 실제 바뀌는 경우 EMA x/y, 이전 PAN/TILT 방향, 마지막 송신 방향·시간, 마지막 대상 시각·소실 플래그를 초기화합니다. 같은 상태의 반복 수신은 재초기화하지 않으며 Python의 tracking_enabled는 유지합니다. 따라서 PAUSED에서 ACTIVE 통지가 와도 임의로 추적이 켜지지 않습니다.

화면은 기존 TRACKING/PAUSED와 별도 행의 STM32: UNKNOWN/READY/ACTIVE/SAFE_HOLD를 표시합니다. Python 화면의 TRACKING은 로컬 추적 의도이고 실제 MOVE 허용은 MCU ACTIVE 조건을 따릅니다. 새 상태 통지가 없으면 마지막 수신 상태를 유지하며 명령별 실행 ACK로 해석하지 않습니다.

## STM32 확인 대기

현재 프로젝트에 main.c나 CubeIDE 펌웨어 소스가 없습니다. SendCommState() 선행 선언, RESUME 후 SYS:ACTIVE LF 송신, SAFE_HOLD 진입 시 SYS:SAFE_HOLD LF 1회 송신은 실제 파일을 확인하지 못했습니다. 임의로 펌웨어를 생성하거나 반영 완료로 기록하지 않습니다. 해당 main.c 경로가 필요합니다.

## 사용자 실기 확인 범위

사용자는 READY→ACTIVE, PAN/TILT 추적 및 리턴을 포함한 기본 동작을 확인했다고 제공했습니다. 오늘 변경에 대해 Heartbeat 중단 후 안전 정지·복구를 별도로 확인했다고 단정하지 않습니다. Codex는 실제 카메라·UART·STM32·서보를 실행하지 않았습니다.

## 정적 검사 및 남은 한계

Python AST 구문, 상태별 송신 조건·초기화 할당·화면 표시 참조를 정적으로 확인합니다. 기존 동적 모의 테스트나 장비 시험은 이번 요청에 따라 실행하지 않습니다. 현재 테스트의 모의 시리얼은 in_waiting/read 및 READY/ACTIVE 입력을 추가해야 새로운 상태 게이트의 동적 검증이 가능합니다.

기존 수신 행 길이 제한은 너무 긴 무개행 데이터에서 버퍼를 비우는 방식입니다. 이후 조각이 새 행으로 해석될 가능성, 장치 연결 유지 상태에서 오래된 ACTIVE 통지가 남는 경우, 부분 쓰기를 양수로만 판정하는 한계는 이번에 구조 변경하지 않았습니다. UART 재접속·명령별 ACK·추가 알고리즘은 작업 범위 밖입니다.

권장 커밋 메시지: fix: 팬틸트 추적의 UART 상태 동기화 및 하트비트 복구 처리
