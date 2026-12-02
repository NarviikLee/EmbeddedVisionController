# 2026-12-02 TILT 히스테리시스 시험 및 추적 로그 분석

## 목적과 증거 범위

기존 TILT 45/70px와 다른 35/55px 시험의 사용자 관찰·측정값·핵심 로그를 기록합니다. 오늘 Codex는 Python·펌웨어·제어값을 변경하거나 실제 장치를 시험하지 않았습니다. 과거 [12월 1일](2026-12-01-tracking-condition-tests.md)과 [11월 30일](2026-11-30-tracking-performance.md) 기록은 보존합니다.

확인 당시 HEAD는 e35c5fd이고 scripts/test_input.py에는 사용자 미커밋 변경이 있었습니다. TILT_ENTER_DEAD_ZONE=35, TILT_EXIT_DEAD_ZONE=55를 호출부와 화면 기준선에 전달합니다. detector 함수 기본값은 45/70이지만 명시 인자가 우선합니다. 이번에는 문서만 커밋하므로 원격 코드가 35/55로 갱신됐다고 해석하면 안 됩니다.

로컬 tracking_20261202_205609.log는 총 27·검출 27프레임, 4.34 FPS, PAN 7.40px, TILT 51.69px, 소실 0, UART 8의 별도 실행입니다. 아래 1,525프레임 결과의 원본 파일이라고 간주하지 않았으며 원본 로그는 커밋하지 않습니다. 아래 통계·사례는 사용자가 제공한 자료입니다.

## 환경·설정·관찰

VMware Ubuntu, U20CAM, CPU TFLite EfficientDet-Lite0, NUCLEO-F401RE, PCA9685 및 PAN/TILT 서보, UART 115200bps MOVE를 유지합니다. EMA 두 축 0.4, PAN 60/85, TILT 35/55(기존 45/70), TILT 반복 간격은 실제 파일의 오차별 0.30~0.60초입니다. 이전 고정 1초 시험과 혼동하지 않습니다.

높이 480에서 TILT CENTER 기준은 240, 시작선은 185/295, 복귀선은 205/275입니다. CENTER에서 오차 -55 미만 UP, +55 초과 DOWN, UP에서 -35 이상 또는 DOWN에서 +35 이하 CENTER로 복귀합니다. 경계 ±55는 CENTER 상태에서 유지됩니다. 판단점은 bbox 상단 35%의 EMA입니다.

사용자는 스쿼트 등 상하 움직임을 포함해 시험했습니다. 처음에는 이전보다 느리게 느꼈으나 재관찰 시 크게 나쁘지는 않았고 큰 동작 이상은 확인하지 않았습니다. 종료를 위해 카메라 앞으로 접근한 구간이 있으므로 종료 직전 화면을 채운 bbox를 일반 조건의 문제로 단정하지 않습니다.

## 사용자 측정 결과

| 지표 | 값 |
|---|---:|
| Total frames | 1,525 |
| Detected frames | 1,093 |
| Average FPS | 4.88 |
| Average PAN error | 64.63px |
| Average TILT error | 47.97px |
| Target lost events | 8 |
| UART commands sent | 405 |

4.88 FPS는 역수 기준 약 205ms/프레임의 누적 처리 성능이지 전체 제어 응답 지연이 아닙니다. Detected frames는 person 선택 프레임 수로 정확도·mAP가 아닙니다. 오차는 EMA 기준점의 평균 절대 영상 오차이며 물리 각도 오차가 아닙니다. UART 수는 Python 측 쓰기 패킷 수이며 MCU 수신·이동 성공 ACK가 아닙니다. 초기 정렬·접근 구간이 섞일 수 있고 동일 조건의 45/70 대조 시험이 아니므로 개선 여부는 미확정입니다.

## 제공 로그와 상태 기반 분석

### CENTER → UP

```text
TILT=CENTER, filtered_y=186.7, error_y=-53.3
TILT=UP, filtered_y=178.8, error_y=-61.2
TX MOVE -> HOLD,UP (13 bytes)
```

-53.3은 -55를 넘지 않아 CENTER, -61.2는 -55 미만으로 UP입니다. 방향 변경 직후 Python 송신 로그가 있으며 13바이트는 LF 포함 MOVE:HOLD,UP 형식과 일치합니다. 물리 응답 시간은 이 로그로 측정하지 않습니다.

### CENTER → DOWN

```text
TILT=CENTER, filtered_y=277.3, error_y=37.3
TILT=DOWN, filtered_y=296.0, error_y=56.0
TX MOVE -> CENTER,DOWN (17 bytes)
```

+37.3에서 CENTER 유지, +56에서 DOWN 전환은 +55 시작 조건과 일치합니다. 직후 17바이트 송신 역시 LF 포함 형식과 일치합니다.

### 소실 후 초기화와 +47px CENTER

```text
TILT=DOWN, error_y=114.8
TX MOVE -> CENTER,HOLD
[INFO] Target lost for 1 second
TILT=CENTER, error_y=47.0
TX MOVE -> CENTER,CENTER
```

실제 코드는 마지막 검출 후 1초 이상 소실 시 EMA 두 축 None, previous_pan/tilt_direction=CENTER, 마지막 전송 방향 None으로 초기화하고 중복 소실 로그를 억제합니다. 이 과정에 물리적 중앙 복귀 명령은 없고 마지막 서보 위치를 유지합니다.

재검출 시 이전 상태는 DOWN이 아니라 CENTER이므로 +47은 +55 이하로 CENTER를 유지할 수 있습니다. DOWN에서 +47에 바로 복귀했다고 해석하거나 히스테리시스 버그로 기록하지 않습니다. 마지막 송신 방향 None 때문에 CENTER,CENTER 첫 송신이 가능한 흐름과도 일치합니다.

### 종합

제공 사례는 CENTER에서 UP/DOWN 전환 및 직후 송신, 소실 후 상태 초기화와 일치합니다. 동일 방향 반복 송신도 사용자 제공 시험 분석에서 확인됐으나 이 발췌만으로 정확한 반복 간격·MCU 수신·물리 서보 지연을 정량 검증한 것은 아닙니다. 기존보다 우수한 설정인지, 지연의 가장 큰 원인이 무엇인지는 아직 확정하지 않았습니다.

## 향후 로그 수집 및 검증

프로젝트 루트·가상환경에서:

```bash
python3 -m scripts.test_input --verbose 2>&1 | tee tracking_$(date +%Y%m%d_%H%M%S).log
```

실시간 버퍼링 영향을 줄이려면 python3 -u를 사용할 수 있습니다. 이후 방향 전환, EMA 목표점·오차, 적용 히스테리시스, UART, FPS, 소실·재검출 및 종료 Summary를 수집합니다. 현재 코드가 PAN 모든 세부값·적용 상수·타임스탬프를 자동으로 기록하는 것은 아니므로 설정은 시험 기록에 따로 남깁니다. 자동 타임스탬프·파라미터 기록은 향후 제안이며 오늘 구현하지 않았습니다.

다음은 같은 거리·움직임 조건에서 45/70과 35/55 비교, STEP·반복 간격·물리 반응 지연의 영향 분리, 소실 직전·재검출 상태 확인입니다. 원본 전체 로그를 무조건 Git에 올리지 않고 핵심 사례·통계만 문서화합니다. 코드 및 파라미터 최적화 완료로 기록하지 않습니다.
