# EmbeddedVisionController

OpenCV로 카메라 영상의 밝기를 분석하고, 밝기 상태가 바뀌면 시리얼 포트로 외부 장치에 전달하는 Python 프로젝트입니다. 중앙 영역의 평균 밝기에 이동평균과 히스테리시스를 적용해 `BRIGHT` 또는 `DARK` 상태를 판단합니다.

현재는 VMware Ubuntu 20.04에서 UVC 카메라의 사람 검출 결과를 UART로 NUCLEO-F401RE에 전달하고, PCA9685와 SG90 서보를 통해 PAN 좌우·TILT 상하 추적을 수행합니다. 밝기 분석 기능도 별도 실행 경로로 유지합니다.

## 최근 업데이트 (2026-12-07)

사용자 정지 안정성 시험의 원본 Summary는 2,852프레임 / person 선택 2,849프레임, 4.98 FPS, 평균 PAN 34.21px / TILT 8.25px, 소실 0회, UART 77패킷입니다. 전체 TILT 로그는 CENTER 2,773개, UP 45개, DOWN 31개로 전환 7회였습니다. TILT CENTER에도 PAN 명령이 가능하므로 전체 정지 시간으로 해석하지 않습니다.

사용자는 중앙 및 이동 후 정지에서 대부분 안정적인 유지를 관찰했고 심한 떨림을 별도 보고하지 않았습니다. 초반 이동은 시험 순서를 확인하던 사용자 움직임과 관련됩니다. **이번 시험 조건에서 정지 안정성 통과(잠정)**이며 물리 각도·진동량·전체 조건의 안정성을 증명하지 않습니다.

[상세 시험·분석·원본 링크](docs/2026-12-07-stationary-stability-test.md)를 참고하세요. PAN 60/85, TILT 45/70, EMA 0.4 및 기존 가변 송신 간격을 유지했고 Codex는 코드를 변경하거나 실제 장비를 시험하지 않았습니다. 다음은 좌우·상하·대각선 PAN/TILT 통합 추적과 소실·재검출 검증이며 추가 기능·보정은 보류합니다.

## 최근 업데이트 (2026-12-04)

로컬 비교 로그를 분석하고 TILT 45/70을 잠정 기준으로 유지합니다. 현재 호출부와 화면 가이드라인은 같은 45/70 상수를 참조합니다. 코드 변경은 사용자가 이미 적용했으며 이번 문서 작업에서 제어값은 수정하지 않았습니다.

| 지표 | 45/70 로그 | 35/55 로그 |
|---|---:|---:|
| Total / Detected frames | 2841 / 2839 | 2883 / 2835 |
| Average FPS | 4.83 | 4.87 |
| PAN / TILT 평균 절대 오차 (px) | 28.97 / 25.23 | 17.02 / 25.98 |
| 소실 / UART 패킷 수 | 0 / 236 | 4 / 300 |
| TILT 상태 전환 (소실 초기화 제외) | 42 | 73 |

사용자는 45/70에서 자연스러운 추적, 35/55에서 중앙 근처 정지·흔들림을 체감했습니다. 시험 조건이 통제되지 않아 성능 우열은 확정하지 않습니다. 파라미터 헤더가 없는 로그는 상태·오차 정합성으로 식별했으며 세부 방법과 한계는 [오늘 비교 기록](docs/2026-12-04-tilt-comparison.md)에 남겼습니다. df06b41에서 45/70 복원·비교 문서를, cd922aa에서 날짜별 원본 로그 두 개와 검증 근거를 GitHub main에 반영했습니다. Codex는 당시 실제 하드웨어 시험을 수행하지 않았으며 원본을 보존합니다. 비교 문서에서 각 원본으로 이동할 수 있습니다.

이전 [12월 2일 시험](docs/2026-12-02-tilt-hysteresis-test.md), [12월 1일 조건별 시험](docs/2026-12-01-tracking-condition-tests.md), [11월 30일 통계](docs/2026-11-30-tracking-performance.md)는 당시 기록으로 유지합니다. 다음은 정지 안정성, PAN/TILT 통합 추적, 소실·재검출 검증입니다.

## 구현된 기능

- 카메라 프레임 읽기 및 중앙 ROI의 회색조 평균 밝기 계산
- 최근 최대 5개 밝기 값의 이동평균
- 이전 상태와 임계값을 이용한 히스테리시스 상태 판단
- 최초 판단 및 상태 변경 시 `STATE` 메시지 전송
- 시리얼 응답 한 줄 수신, 패킷 형식 검사 및 콘솔 출력
- 카메라 화면 표시, `q` 키 종료 및 자원 정리
- 영상 처리, 시리얼 통신, 패킷 파싱의 모듈별 수동 확인 코드
- EfficientDet Lite0 객체 검출, 결과 시각화, PAN EMA·히스테리시스·가변 전송 주기 및 실제 서보 추적
- TILT 중심값 EMA·히스테리시스 방향 판단, 전용 UART 전송 및 실제 상하 서보 추적
- person 후보 중 최고 confidence score 기반 타깃 선택, class ID 범위 검사
- PAN/TILT 독립 전송 판단과 MOVE 통합 패킷, 대상 소실 상태 초기화 및 실제 동시 추적
- 종료 시 누적 Tracking Summary 출력 (처리 FPS·픽셀 오차·선택 프레임·소실·UART 패킷 수)

## 프로젝트 구조

```text
EmbeddedVisionController/
├── app/
│   └── main.py                 # 영상 처리와 통신을 연결하는 실행 코드
├── vision/
│   ├── camera_test.py          # 밝기 계산, 상태 판단, 카메라 단독 확인
│   └── detector.py             # 객체 검출 처리 및 좌우·중앙 방향 판단
├── communication/
│   ├── protocol.py             # UTF-8 패킷 생성과 파싱
│   └── serial_comm.py          # 시리얼 연결 및 송수신
├── models/
│   ├── efficientdet_lite0.tflite # 객체 검출 모델
│   └── coco_labels.txt          # COCO 클래스 라벨
├── scripts/
│   ├── inspect_model.py         # 모델 입력 텐서 정보 확인
│   ├── test_input.py            # 사람 검출 및 PAN/TILT 시리얼 전송
│   ├── test_tilt.py             # 실제 TILT 서보 UP/DOWN 반복 전송
│   └── test_dual_serial.py      # 기존 TRACK/TILT 연속 송신 하드웨어 시험
├── docs/
│   ├── 2026-11-18-pan-tracking.md # 환경 변경 및 PAN 실동작 기록
│   ├── 2026-11-23-tracking-stability.md # PAN 안정화 및 TILT 방향 판단
│   ├── 2026-11-23-pan-tilt-integration.md # TILT 연동 및 동시 추적
│   ├── 2026-11-24-tracking-stability.md # 최고 score 선택 및 TILT 안정화
│   ├── 2026-11-25-move-tracking-handover.md # MOVE 통합·소실 처리 및 설정 대조
│   ├── 2026-11-27-tracking-validation.md # STEP 축소 및 실제 재추적 시험
│   ├── 2026-11-30-tracking-performance.md # 누적 통계 및 사용자 측정 결과
│   ├── 2026-12-01-tracking-condition-tests.md # 정지·좌우·상하 조건별 시험
│   ├── 2026-12-02-tilt-hysteresis-test.md # 35/55 시험 및 로그 분석
│   ├── 2026-12-04-tilt-comparison.md # 45/70·35/55 로그 비교
│   └── 2026-12-07-stationary-stability-test.md # 정지 안정성 및 원본 근거
├── firmware/                   # 현재 비어 있음
├── .gitignore
├── requirements.txt            # 기본 영상 처리 및 시리얼 통신 의존성
├── requirements-vision.txt     # 기본 의존성 + 객체 검출 의존성
└── README.md
```

빈 `firmware/` 디렉터리와 로컬 전용 `tests/`는 clone한 저장소에 포함되지 않습니다.

## 데이터 흐름

```text
카메라 프레임
    → 중앙 ROI 추출
    → 회색조 변환 및 평균 밝기 계산
    → 최근 최대 5개 값의 이동평균
    → BRIGHT / DARK 상태 판단
    → 최초 판단 또는 상태 변경 시 STATE 패킷 전송
    → 응답 한 줄 수신 및 콘솔 출력
    → 카메라 화면 표시 및 다음 프레임 처리
```

상태가 유지되면 송수신하지 않습니다. 메인 화면은 원본 프레임을 표시하며, 카메라 단독 실행에서는 상태와 필터링된 밝기도 영상 위에 표시합니다.

## Vision 처리

`calculate_brightness()`는 프레임의 가로·세로 각각 `1/4`부터 `3/4`까지의 중앙 영역을 선택합니다. 전체 면적의 약 25%인 ROI를 회색조로 변환하고 픽셀 값의 평균을 구합니다.

이 평균 밝기를 최근 최대 5개 프레임에 걸쳐 평균합니다. 시작 시 값이 5개 미만이면 확보된 값만 사용합니다. `determine_state()`는 필터링된 밝기에 다음 기준을 적용합니다.

| 판단 시점 | 밝기 조건 | 상태 |
|---|---|---|
| 최초 판단 | 100 이상 | `BRIGHT` |
| 최초 판단 | 100 미만 | `DARK` |
| 이후 판단 | 110 이상 | `BRIGHT` |
| 이후 판단 | 90 이하 | `DARK` |
| 이후 판단 | 90 초과, 110 미만 | 이전 상태 유지 |

이동평균과 상태 유지 구간은 작은 밝기 변화로 상태가 반복 전환되는 것을 줄이기 위한 처리입니다. 안정화 효과와 반응 시간에 대한 측정 결과는 포함되어 있지 않습니다.

## 객체 검출 모델

프로젝트에 포함된 `models/efficientdet_lite0.tflite`는 카메라 영상에서 여러 객체의 위치와 클래스를 검출하는 데 사용하는 TensorFlow Lite 모델입니다. 파일 크기는 약 4.4 MiB이며, `vision/detector.py`는 CPU에서 `tflite_runtime.Interpreter`로 실행하며, 해당 모듈 import가 실패하면 `ai_edge_litert.interpreter.Interpreter`를 사용합니다.

로컬 모델 파일에서 확인한 텐서 정보는 다음과 같습니다.

| 구분 | 형태 / 타입 | 현재 코드의 사용 방식 |
|---|---|---|
| 입력 이미지 | `[1, 320, 320, 3]`, `uint8` | RGB 이미지 한 장 |
| 출력 0 | `[1, 25, 4]`, `float32` | 박스 좌표 (`y_min, x_min, y_max, x_max`) |
| 출력 1 | `[1, 25]`, `float32` | 클래스 ID |
| 출력 2 | `[1, 25]`, `float32` | 검출 점수 |
| 출력 3 | `[1]`, `float32` | 검출 개수 |

입력 텐서의 양자화 scale은 `0.0078125`, zero point는 `127`입니다. 현재 코드는 별도 실수 정규화 없이 RGB `uint8` 픽셀을 전달합니다. 출력 배열은 최대 25개 검출을 담으며, 점수 `0.5` 이상인 결과만 후처리하고 프레임에 표시 정보를 그립니다. `--headless` 실행에서는 창을 표시하지 않습니다.

`models/coco_labels.txt`는 클래스 ID를 사람이 읽을 수 있는 이름으로 변환합니다. 사람(`person`), 자전거(`bicycle`), 자동차(`car`) 등의 라벨이 있으며, 90줄 중 일부는 `n/a` 자리 표시자입니다. 코드에서는 클래스 ID를 목록 인덱스로 직접 사용하므로 모델과 라벨 순서가 일치해야 합니다.

모델 다운로드 출처, 학습 설정 및 라이선스 정보는 현재 저장소에 기록되어 있지 않습니다. 이 설명은 포함된 파일과 현재 코드에서 확인한 내용을 기준으로 하며, 모델 정확도나 학습 이력을 의미하지 않습니다.

## 객체 검출 처리

`scripts/test_input.py`는 카메라 인덱스 `0`에서 프레임을 읽고 다음 처리를 반복합니다.

1. 장착 방향을 보정하도록 영상을 `cv2.flip(frame, -1)`로 180도 회전한 뒤 모델 입력 텐서 형태에 맞게 프레임을 리사이즈하고 BGR에서 RGB로 변환 (현재 모델은 `320 × 320`)
2. 배치 차원을 추가해 입력 텐서를 만들고 모델에 전달 (별도 정규화 없음)
3. `interpreter.invoke()`로 모델 추론 실행
4. 출력 텐서를 박스, 클래스, 점수, 검출 개수 순으로 읽기
5. 점수 `0.5` 이상인 검출의 좌표를 원본 프레임 크기로 변환하고 화면 범위로 제한
6. 영상에 박스·라벨·점수를 표시하고 결과에 `label`, `score`, `center_x`, `center_y`, `bbox` 저장
7. `find_target()`으로 최고 score의 `person`을 선택하고, 가로 중심 및 bbox 상단 35% 세로 목표점에 각각 EMA 적용 후 PAN/TILT 방향 판단
8. 각 축의 독립 전송 조건을 합쳐 MOVE 패킷 한 번 전송 (미전송 축은 HOLD, echo 대기 없음)

`postprocess_detections()`의 기본 score threshold는 `DEFAULT_SCORE_THRESHOLD = 0.5`이며 호출 시 변경할 수 있습니다. `0 <= class_id < len(labels)`인 검출만 결과에 포함합니다. `find_target()`은 지정 라벨(기본 person) 후보가 없으면 None, 있으면 score 최댓값을 반환합니다. 동점이면 후보 중 먼저 나온 객체를 선택합니다. confidence 우선 선택은 오검출 위험을 줄이려는 개선이며 오검출 제거나 동일 인물 유지를 보장하지 않습니다.

PAN 필터는 첫 검출의 중심값으로 초기화하며 이후 `filtered_center_x = 0.4 * center_x + 0.6 * filtered_center_x`로 갱신합니다. 사용자 튜닝에서 alpha 0.3은 반응이 느리고 0.5는 일부 좌우 왕복이 있어 0.4를 기준값으로 선택했습니다.

PAN 오차는 `error_x = filtered_center_x - (frame_width // 2)`입니다. 초기 방향은 CENTER이며 실행 루프는 아래 기준을 명시적으로 전달합니다. `vision/detector.py` `determine_pan_direction()` 기본값 50/70과는 구분됩니다.

| 이전 방향 | 조건 | 새 방향 |
|---|---|---|
| CENTER | 오차 < -85 | LEFT |
| CENTER | 오차 > 85 | RIGHT |
| CENTER | -85 ≤ 오차 ≤ 85 | CENTER |
| LEFT | 오차 ≥ -60 | CENTER |
| LEFT | 오차 < -60 | LEFT |
| RIGHT | 오차 ≤ 60 | CENTER |
| RIGHT | 오차 > 60 | RIGHT |

폭 640에서 CENTER는 필터 중심 x=235~405를 유지합니다. LEFT는 x≥260, RIGHT는 x≤380에서 CENTER로 돌아옵니다. 반대편으로 급격히 이동하면 중간 CENTER 상태를 거칠 수 있습니다.

처음 검출하거나 LEFT/RIGHT 전송 방향이 바뀌면 즉시 전송합니다. 같은 LEFT/RIGHT는 다음 간격 이상 경과한 프레임에서 반복 전송하며 CENTER는 진입 시 한 번 전송합니다.

| 가로 절대 오차 | 반복 전송 간격 |
|---|---|
| 150 초과 | 0.20초 |
| 100 초과, 150 이하 | 0.30초 |
| 70 초과, 100 이하 | 0.40초 |
| 70 이하 | 0.50초 |

이는 고정 주기를 보장하는 타이머가 아니며 프레임 처리 속도의 영향을 받습니다. 방향은 검출 프레임마다, 마지막 전송 방향·시각은 `send_move()` 반환 후 실제 전송 대상 축만 갱신합니다. 사용자 최신 STM32 펌웨어는 Echo를 비활성화했으며 현재 루프도 응답을 읽지 않고, 실제 처리 성공이나 ACK 의미를 검사하지 않습니다. 응답 대기 제거는 비동기 UART 구현을 의미하지 않으며 `serial.write()`는 동기 호출입니다.

대상이 1초 이상 소실되면 한 번만 로그를 남기고 양 축 EMA를 None, 이전 방향을 CENTER, 마지막 전송 방향을 None으로 초기화합니다. 이동 명령이나 기계적 중앙 복귀는 보내지 않으며 마지막 물리 위치를 유지하려는 설계입니다. 마지막 이동 시각은 초기화하지 않지만, 재검출 시 전송 방향이 None이므로 첫 명령은 즉시 전송합니다. 최초로 한 번도 검출되지 않은 상태에서는 소실 처리를 하지 않습니다. 1초 미만 소실 또는 검출 중 대상 교체는 EMA를 초기화하지 않으며 동일 인물 추적은 없습니다.

TILT는 `tilt_target_y = int(ymin + (ymax - ymin) * 0.35)`를 필터 입력으로 사용합니다. 첫 값으로 초기화하고 이후 0.4 * tilt_target_y + 0.6 * 이전 필터값을 적용합니다. 35%는 실험값으로 최적값을 확정하지 않았습니다. `determine_tilt_direction()`은 필터 중심과 이전 TILT 방향을 받아 `(tilt_direction, tilt_error)`를 반환합니다. 오차는 `filtered_center_y - (frame_height // 2)`이며 초기 방향은 CENTER입니다.

| 이전 TILT 방향 | 조건 | 새 방향 |
|---|---|---|
| CENTER | 오차 < -70 | UP |
| CENTER | 오차 > 70 | DOWN |
| CENTER | -70 ≤ 오차 ≤ 70 | CENTER |
| UP | 오차 ≥ -45 | CENTER |
| UP | 오차 < -45 | UP |
| DOWN | 오차 ≤ 45 | CENTER |
| DOWN | 오차 > 45 | DOWN |

현재 45/70 기준으로 높이 480의 시작선은 y=170/310, 복귀선은 195/285, 중앙은 240입니다. 화면에는 bbox 중앙(파랑), 상단 35% 목표점(초록), EMA 판단점(자홍) 및 중앙·시작·복귀 기준선을 표시합니다. 12월 2일 35/55 시험 이후 현재 로컬 호출부는 45/70으로 복원되어 있습니다.

TILT 반복 간격은 현재 코드에서 절대 오차 >150이면 0.30초, >100이면 0.40초, >70이면 0.50초, 그 외 0.60초입니다. **2026-11-30 실제 파일도 가변값입니다.** 과거 고정 1초는 시험 기록이며 최신 파일 설정으로 기록하지 않습니다. 0.8초는 제안만 있었고 채택을 확인하지 않았습니다. 방향 변경은 즉시, CENTER는 진입 시 한 번 전송하므로 고정 1초를 적용해도 모든 명령 사이에 1초를 강제하는 구조는 아닙니다.

기본 실행은 GUI 모드이며 `q` 또는 `Ctrl+C`로 종료합니다. GUI 없이 실행하려면 `--headless`를 지정하고 `Ctrl+C`로 종료합니다. 종료 시 카메라와 시리얼 연결을 정리하며, GUI 모드에서는 OpenCV 창도 정리합니다. `--verbose`를 지정하면 검출 결과가 있을 때 첫 번째 결과를 매 프레임 출력합니다. 이 결과는 TRACK 전송 대상으로 선택한 `person`과 다를 수 있습니다. 현재 verbose는 TILT 방향, bbox 중심 y, 35% 목표 y, 필터 y 및 error_y를 출력합니다. TX MOVE는 verbose 없이 실제 전송 시마다 출력하며 UART 쓰기 기록으로서 STM32 수신·실행 ACK는 아닙니다. FPS와 Frame Time은 verbose 여부와 무관하게 약 1초 이상 지난 프레임에서 한 번 출력합니다. 이는 1초간 평균이 아니라 그 출력 시점의 개별 프레임 측정값입니다. 측정 구간은 카메라 읽기부터 추론·후처리·전송까지이며 GUI 표시·waitKey·성능 로그 출력은 포함하지 않습니다. 모델 invoke만의 추론 시간이나 전체 실행 FPS와는 구분해야 합니다. 전처리는 모델 입력 크기를 읽어 사용하지만, RGB `uint8` 입력 및 출력 텐서 순서를 가정하므로 다른 모델로 교체하려면 확인이 필요합니다.

## 시리얼 통신 프로토콜

애플리케이션 메시지는 UTF-8 텍스트이며 다음 형식을 사용합니다. `\n`은 실제 LF 줄바꿈을 의미합니다.

```text
COMMAND:PAYLOAD\n
```

`app/main.py`가 보내는 밝기 상태 메시지는 다음 두 종류입니다.

```text
STATE:BRIGHT\n
STATE:DARK\n
```

현재 추적 루프는 다음 통합 형식을 사용합니다. 각 예시 끝에는 LF가 붙습니다.

```text
MOVE:LEFT,UP\n
MOVE:HOLD,DOWN\n
MOVE:RIGHT,HOLD\n
MOVE:HOLD,CENTER\n
```

PAN 허용값은 LEFT/CENTER/RIGHT/HOLD, TILT는 UP/CENTER/DOWN/HOLD입니다. `send_move()`가 값을 검사하며 두 축 모두 HOLD이면 쓰지 않고 0을 반환합니다. 전송 대상 축의 마지막 방향·시각만 갱신합니다.

UP/DOWN은 객체 위치의 설명이 아니라 **카메라의 물리적 이동 방향**입니다. CENTER는 현재 위치 유지, HOLD는 이번 패킷에서 그 축에 명령을 적용하지 않는 의미입니다. 둘 다 기계적 중앙 복귀 명령이 아닙니다. 기존 TRACK/TILT 송신 함수와 사용자 STM32 호환 처리는 유지하지만 현재 자동 추적은 MOVE를 사용합니다.

`create_packet()`은 문자열 타입, 빈 값, 콜론 및 줄바꿈 포함 여부를 검사합니다. `parse_packet()`은 UTF-8 디코딩, 끝의 줄바꿈, 콜론 하나, 비어 있지 않은 명령과 데이터를 확인합니다.

| 설정 | 값 |
|---|---|
| 포트 | `/dev/ttyS0` |
| 통신 속도 | 115200 baud |
| 읽기 타임아웃 | 1초 |
| 수신 방식 | STATE 경로는 전송 후 readline(); PAN/TILT 추적 루프는 응답 대기 없음 |

데이터 비트, 패리티, 정지 비트는 코드에서 별도로 지정하지 않습니다. 수신 패킷은 형식만 검사하며, 특정 ACK인지 또는 전송 상태와 일치하는지는 확인하지 않습니다. `protocol.py`의 `TRACK:LEFT`는 파싱 예제이며, 현재 자동 추적은 MOVE를 사용합니다.

## STM32 연동 범위

Python 측에는 외부 장치로 상태를 보내고 응답을 읽는 인터페이스가 있습니다. 장치 측에서 위 메시지를 수신·해석해야 합니다. 응답을 읽는 STATE 경로에서는 LF로 끝나는 `COMMAND:PAYLOAD`가 필요하지만, 현재 PAN/TILT 추적 루프는 echo 응답을 기다리지 않습니다.

사용자 확인 구성은 NUCLEO-F401RE → PCA9685 → SG90 PAN/TILT입니다. Windows COM 포트를 VMware Serial Port로 연결해 Ubuntu `/dev/ttyS0`에서 통신하며, UART 송수신 및 PAN/TILT 동시 사람 추적을 실제로 확인했습니다. `TRACK:CENTER`는 현재 PAN 위치 유지이며 중앙 각도로 복귀하는 명령이 아닙니다.

STM32 펌웨어와 상세 핀·배선은 저장소에 포함되어 있지 않습니다. 보정값과 연결 기록은 [작업 기록](docs/2026-11-18-pan-tracking.md)을 참고하세요. 사용자 검증 구성은 PAN 채널 0, TILT 채널 1이며 2026-11-27 사용자 최신 펌웨어 보정값은 PAN RIGHT/CENTER/LEFT=210/320/431, STEP=5 및 TILT MIN/CENTER/MAX=280/380/480, STEP=3입니다. UP은 PWM 감소, DOWN은 증가이며 CENTER/HOLD는 위치 유지입니다. 실제 펌웨어는 로컬 CubeIDE에 있으므로 이 저장소만으로 최신 상태를 추정하지 않습니다. STM32에서 TILT 물리 방향을 보정해 UP은 실제 위쪽, DOWN은 아래쪽으로 이동합니다. 범위 확장 후 움직임 개선을 관찰했으며 안전한 기계적 가동 한계·부하·장시간 안정성은 아직 확인이 필요합니다.

## 설치 및 실행

Python 3와 pip, 카메라가 필요합니다. 밝기 메인 실행, 카메라 단독 확인 및 객체 검출의 기본 실행에는 OpenCV 창을 표시할 수 있는 GUI 환경도 필요합니다. 객체 검출은 `--headless` 옵션으로 GUI 없이 실행할 수 있습니다. 통합 실행에는 `/dev/ttyS0`에 접근할 권한과 프로토콜에 맞게 응답하는 외부 장치도 필요합니다.

프로젝트 루트에서 실행합니다.

```bash
git clone https://github.com/NarviikLee/EmbeddedVisionController.git
cd EmbeddedVisionController
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
```

`requirements.txt`는 작성 당시 로컬에 설치된 OpenCV `4.9.0.80`과 pyserial `3.5`를 기준으로 작성했습니다. 새 가상환경 설치는 별도로 검증하지 않았습니다. 하드웨어 확인 범위는 아래 작업 기록을 참고하세요. NumPy는 OpenCV의 의존성으로 설치됩니다.

통합 실행:

```bash
python3 -m app.main
```

카메라만 확인:

```bash
python3 -m vision.camera_test
```

카메라 창에서 `q`를 누르면 종료합니다.

시리얼 송수신만 확인 (`BRIGHT`를 한 번 전송하고 응답 수신):

```bash
python3 -m communication.serial_comm
```

하드웨어 없이 샘플 패킷 파싱 확인:

```bash
python3 -m communication.protocol
```

샘플에는 정상 패킷 두 개와 비정상 패킷 하나가 포함되어 있습니다. `INVALID`에 대한 프로토콜 오류 출력은 예제의 예상 동작입니다.

포트와 통신 설정은 `communication/serial_comm.py`에 정의되어 있습니다. 카메라 단독 실행 설정은 `vision/camera_test.py`에 있으며, 메인은 카메라 인덱스 `0`과 평균 창 크기 `5`를 직접 사용합니다. 설정 파일은 없습니다. 객체 검출 스크립트에는 `--headless`, `--verbose` CLI 옵션이 있으며, 포트나 카메라 인덱스를 변경하는 CLI 옵션은 없습니다.

### 객체 검출 스크립트 실행

객체 검출에는 `tflite_runtime` 또는 대체 런타임인 `ai_edge_litert` 모듈이 필요합니다. `requirements-vision.txt`는 기존 Python 3.8 환경을 기준으로 `numpy==1.24.4`와 `tflite-runtime==2.14.0`을 지정하며, `ai-edge-litert`는 포함하지 않습니다. 사용 중인 Python 버전과 플랫폼에 맞는 런타임이 필요합니다.

기존에 모델 로드를 확인한 환경은 Python `3.8.10`, NumPy `1.24.4`, OpenCV `4.9.0.80`, `tflite-runtime` `2.14.0`입니다. 해당 Python 버전과 플랫폼에서 사용할 수 있는 설치 예시는 다음과 같습니다.

```bash
# 프로젝트 루트에서 가상환경 생성 및 활성화 (이미 생성했다면 활성화만 실행)
python3 -m venv .venv
source .venv/bin/activate

# 기본 기능 및 객체 검출 의존성 설치
python3 -m pip install -r requirements-vision.txt

# 모델 로드 및 입력 텐서 확인
python3 -m scripts.inspect_model

# 카메라 사람 검출 및 시리얼 방향 전송 실행 (외부 장치 필요)
python3 -m scripts.test_input
```

`tflite-runtime`을 설치할 수 없는 환경에서는 기본 의존성과 대체 런타임을 설치할 수 있습니다. 아래 조합은 현재 로컬 Python `3.10.12`에서 확인한 기준이며, 다른 Python 버전과 플랫폼의 호환성은 별도 확인이 필요합니다.

```bash
python3 -m pip install -r requirements.txt "numpy==1.26.4" "ai-edge-litert==2.3.0"
python3 -m scripts.test_input
```

`scripts/inspect_model.py`는 여전히 `tflite_runtime`을 직접 import하므로 대체 런타임만 설치한 환경에서는 실행되지 않습니다. 런타임 대체 처리는 `vision/detector.py`에만 적용되어 있습니다.

실행 옵션 예시 (프로젝트 루트, 가상환경 활성화 후):

```bash
# CLI 도움말: 모델 로드, 카메라 및 시리얼 연결 없이 옵션 확인
python3 -m scripts.test_input --help

# 기본 GUI 모드: q 또는 Ctrl+C로 종료
python3 -m scripts.test_input

# GUI 없는 모드: Ctrl+C로 종료
python3 -m scripts.test_input --headless

# GUI 없이 첫 검출 결과도 출력
python3 -m scripts.test_input --headless --verbose
```

모델과 라벨 파일은 `models/`에 포함되어 있으므로 별도로 다운로드할 필요는 없습니다.

`No matching distribution found`가 나오면 사용 중인 Python 버전 또는 플랫폼에 맞는 패키지가 없는지 확인해야 합니다. 위 버전 조합은 현재 로컬 환경에서 모델 로드를 확인한 기준이며, 다른 환경에서의 설치 성공은 검증하지 않았습니다. 현재 로컬 `.venv`에는 `pyserial` `3.5`도 설치되어 있으며, 모듈 import를 확인했습니다. 2026-11-18 사용자가 VMware `/dev/ttyS0` 경로의 실제 송수신을 확인했습니다.

모델과 라벨 경로는 현재 작업 디렉터리를 기준으로 하므로 프로젝트 루트에서 실행합니다.

`scripts.inspect_model`은 출력 텐서 정보도 조회하지만 콘솔에는 입력 텐서 정보만 출력합니다. 2026-10-06 로컬 `.venv`에서 모델 로드·텐서 할당 및 합성 이미지 추론을 확인했습니다. Python 소스 문법과 `STATE` 패킷 생성·파싱 왕복 검사도 통과했습니다. 카메라 객체 검출 및 실제 시리얼 통신 실행은 이번 확인에 포함되지 않았습니다.

`scripts/test_input.py --headless` 실행에는 카메라와 `/dev/ttyS0`에 연결된 외부 장치와 포트 접근 권한이 필요합니다. 현재 PAN/TILT 추적 루프는 응답을 기다리지 않습니다. 시리얼 연결·쓰기 오류가 발생하면 예외를 출력하고 종료합니다. 별도의 STATE 실행 경로는 여전히 1초 읽기 타임아웃을 사용합니다. `scripts.inspect_model`은 카메라와 시리얼 장치 없이 실행할 수 있습니다. 모델 로드와 라벨 파일 읽기는 카메라 처리의 `try` 블록 이전에 이루어지므로, 의존성이나 파일 경로 오류는 해당 블록에서 처리되지 않습니다.

## Troubleshooting

- UART 응답 타임아웃 시 약 4.5~5.0 FPS / 200~220ms에서 0.82~0.83 FPS / 약 1200ms로 하락했습니다. 사용자가 추적 루프의 blocking receive를 제거한 후 명령 전송 중에도 약 4~5 FPS 유지를 확인했습니다.
- `/dev/ttyS0`이 열려도 echo가 `b''`라면 VMware VM Settings → Serial Port에서 **Connected**와 **Connect at power on**을 확인합니다. 사용자는 Connected 비활성화를 해결해 통신을 복구했습니다.
- PAN 중앙 부근 왕복은 EMA, 히스테리시스 확대 및 오차 기반 가변 전송 간격을 적용한 뒤 감소했습니다.

자세한 관찰값과 튜닝 내용은 [2026-11-23 작업 기록](docs/2026-11-23-tracking-stability.md)을 참고하세요. 기존 USB 허브 연결로 타임아웃이 줄었던 사례는 2026-10-14 사용자 관찰이며, 이번 VMware Connected 문제와 동일 원인으로 확정하지 않았습니다.

## 검증 범위 및 현재 한계

모듈별 수동 확인 코드와 Git에서 제외한 로컬 `tests/`가 있습니다. 2026-11-18 사용자가 카메라·UART·STM32·PAN 서보 통합 동작을 확인했으며, [작업 기록](docs/2026-11-18-pan-tracking.md)에 결과를 남겼습니다. 사용자 측정 프레임 처리 시간은 약 200~230ms이며, 검출 정확도와 모델 단독 추론 시간의 정량 평가는 아직 없습니다.

- TRACK 루프는 응답 대기를 제거했지만 시리얼 쓰기는 동기식입니다. STATE 경로는 응답 대기 동안 영상 처리가 대기합니다.
- STATE 경로는 수신 타임아웃·패킷 오류 시 종료합니다. TRACK 루프는 수신하지 않으므로 응답 타임아웃으로 대기하지 않습니다.
- 상태 전송 직후 이전 상태를 갱신하며, 상대 장치의 처리 성공을 확인하지 않습니다.
- LEFT/RIGHT의 주기적 반복 전송은 있지만, 통신 실패에 대한 재시도, 상시 수신, 자동 재연결, 체크섬은 구현되어 있지 않습니다.
- 객체 검출과 딥러닝 추론은 별도 스크립트에 구현되어 있으며, 방향 판단 및 시리얼 전송도 연결되어 있습니다. 밝기 메인과의 통합 및 동일 인물 추적은 구현되어 있지 않습니다.
- PAN 튜닝 후 중앙 부근 왕복·과이동 감소와 PAN/TILT 동시 제어를 사용자가 확인했습니다. TILT EMA·히스테리시스 및 35% 목표점 적용 후 움직임을 관찰했고 11월 30일 약 18분 연속 시험에서 뚜렷한 오작동은 보지 못했습니다. 이는 모든 조건의 장시간 안정성이나 통신 오류 부재를 증명하지 않습니다. 근거리 테스트는 bbox 높이가 프레임 대부분을 차지해 중심 y가 중앙 근처에 고정될 수 있으므로, 현재 값을 유지하고 더 먼 거리에서 평가할 예정입니다. 첫 STEP의 움직임이 미미한 현상은 원인을 확정하지 않았습니다.
- 2026-11-27 사용자 관찰 일반 실행은 대체로 약 4.6~5.0 FPS이며 예시는 4.84/206.6ms, 4.99/200.5ms, 5.04/198.5ms, 4.91/203.8ms입니다. 최초 0.97 FPS/1032.5ms의 원인을 워밍업으로 확정하지 않았습니다. 모델 단독 벤치마크나 평균 FPS·정확도 평가는 아닙니다.
- 1초 소실 로그가 세 차례 기록된 사용자 반복 시험에서 MOVE 중단·재개와 반대편 재등장 추적을 확인했습니다. 자동 탐색은 없으므로 현재 시야에 들어온 객체만 재검출할 수 있습니다.
- `app/main.py`는 import 시에도 실행 로직이 시작됩니다.

### 2026-10-13 확인 결과

변경된 Python 소스 문법, 합성 이미지 모델 추론·후처리, 방향 판단 경계값 및 모의 시리얼의 `TRACK:LEFT` 패킷 생성을 확인했습니다. 실제 카메라 검출, 외부 장치 응답 및 장치 제어는 이번 검사에 포함되지 않았습니다.

추가 변경 확인: Python `3.10.12`, NumPy `1.26.4`, OpenCV `4.9.0`, `ai-edge-litert` `2.3.0` 환경에서 변경된 두 Python 파일의 문법과 합성 이미지 추론·후처리를 확인했습니다. 대체 런타임이 실제로 선택되었으며, 카메라·GUI·시리얼 통신 및 `Ctrl+C` 자원 정리는 실행 검증하지 않았습니다.


### 과거 로컬 자동화 테스트 상태 (최신 결과는 후속 유지보수 참고)

2026-11-18에는 로컬 테스트 9개가 통과했습니다. 2026-11-23 실행 결과는 7개 통과, 2개 실패, 테스트 모듈 로드 오류 1개입니다. 실행 흐름 테스트는 모의 결과에 center_y가 없으며 EMA·가변 간격·응답 대기 제거도 반영해야 합니다. test_serial.py는 import 시 실제 /dev/ttyS0을 열어 현재 검사 환경에서 로드에 실패했습니다. 이 수치는 이전 코드 기준입니다. 2026-11-24의 함수명 변경·최고 score 선택·TILT 필터를 반영해 로컬 테스트를 갱신해야 합니다. 이번 문서 작업에서는 테스트 파일을 수정하지 않았습니다.

```bash
python3 -m unittest discover -s tests -v
```

검사 범위는 실제 모델의 합성 이미지 추론, RGB 전처리, 검출 필터·좌표 제한, 방향 히스테리시스 경계, 대상 선택, 반복 전송·CENTER 억제, GUI/headless 및 종료 정리의 모의 실행, 시리얼 패킷·응답 예외, 밝기 판단입니다. 이 자동화 검사는 실제 카메라·STM32를 제어하지 않습니다.

`tests/`는 사용자 요청에 따라 `.gitignore`에 등록하고 기존 파일의 Git 추적도 해제했습니다. 테스트 파일은 로컬에만 존재하므로 clone한 저장소에서는 별도로 준비해야 합니다.

### TILT 단독 하드웨어 확인

```bash
python3 -m scripts.test_tilt
```

이 명령은 실제 서보를 움직입니다. UP을 0.3초 간격으로 4회 보내고 1초 대기 후 DOWN을 0.3초 간격으로 4회 보냅니다. STEP은 2026-11-27 사용자 STM32 설정에서 3이며, 테스트는 응답을 읽지 않습니다. 테스트 후 기계적 중앙으로 복귀시키는 명령은 없습니다.

### 하드웨어 고정 및 후속 검증

2026-11-27 사용자가 테이프로 바닥에 장치를 고정해 추적을 관찰했습니다. 이전 나무판·3M 듀얼락은 계획이며 이번 테이프 고정과 같은 설치로 기록하지 않습니다. PAN/TILT STEP 5/3에서 이동은 느려졌지만 왕복과 정지 안정성 개선이 관찰됐습니다. 각도·오버슈트 크기는 정량 측정하지 않았습니다.

현재 alpha_x/y=0.4, PAN dead zone 60/85, TILT 잠정 기준 dead zone 45/70, TILT 목표점 35% 및 MOVE/Echo 비활성화는 유지합니다. 더 긴 반복 추적, 기구·전원 한계, VMware COM3 오류 재발과 TILT 파일 간격 불일치 확인이 남아 있습니다. 포트폴리오에는 고정 환경 사진, 시연 영상, STEP 전후 비교와 소실·재검출 로그를 추가할 예정입니다.

2026-11-24 문서 대조 과정에서 Python 문법, 최고 score 타깃 선택, PAN/TILT 경계값, 후처리 class ID 범위·score 필터를 하드웨어 없이 확인했습니다. 해당 검사는 통과했으며 전체 GUI·UART 통합 테스트나 실제 장치 재검증은 포함하지 않습니다.

### 2026-11-25 UART 연속 송신과 Echo

사용자는 STM32의 1바이트 폴링 수신 후 블로킹 Echo가 다음 명령 수신을 지연시킬 가능성을 보고 Echo를 비활성화했습니다. 이후 4회 반복 시험에서 이전 누락·불안정이 재현되지 않았습니다. ORE 오류 플래그를 확인하지 않았으므로 Echo를 유일 원인으로 확정하지 않습니다. 현재는 Echo 비활성화와 MOVE를 유지하고, 필요할 때 인터럽트/DMA·링 버퍼·오류 복구·ACK 설계를 별도 검토합니다.

## Tracking Summary와 측정 결과

정상 종료·Ctrl+C 등에서 `finally`의 기존 자원 정리 후 요약을 출력합니다. 총 프레임은 정상 읽기·반전 후 증가하고, detected frames는 person이 선택돼 방향 계산과 시각화 구간까지 진행된 프레임입니다. 평균 오차는 해당 프레임의 `abs(pan_error)` / `abs(tilt_error)` 평균이며 PAN은 bbox 중앙 x의 EMA, TILT는 bbox 상단 35% 목표 y의 EMA를 영상 중심과 비교합니다.

평균 FPS는 `total_frames / total_frame_time`이며 누적 시간은 카메라 읽기부터 판단·전송까지입니다. GUI·waitKey·FPS 출력·정리 시간 등은 제외됩니다. UART 수는 `send_move()` 반환 바이트가 양수일 때 패킷당 1회이며 CENTER/HOLD 조합도 포함할 수 있어 서보 이동 횟수가 아닙니다. 소실은 마지막 검출 후 1초 이상 지난 상태 전환당 1회입니다. 분모가 0이면 평균은 0.0으로 표시하며, 검출이 없을 때 오차 0은 정확한 추적을 뜻하지 않습니다.

| 사용자 정지·이동 혼합 시험 | 측정값 |
|---|---|
| Total frames / Detected frames | 758 / 684 |
| 사람 선택 프레임 비율 | 약 90.2% (정확도 아님) |
| Average FPS | 4.81 (누적 처리 시간 기준) |
| Average PAN / TILT error | 59.24px / 41.73px (평균 절대 영상 오차) |
| Target lost events | 1 |
| UART commands sent | 118 (통합 패킷 수) |

현재 구현은 중간 예외·Ctrl+C로 처리 미완료 프레임이 생기면 프레임 수와 시간 누적 범위가 달라질 수 있습니다. 자원 정리 중 예외가 나면 요약도 생략될 수 있습니다. 코드 변경 없이 검토 사항으로 남깁니다.

11월 30일 계획했던 정지·좌우·상하 조건별 시험은 [12월 1일 별도 기록](docs/2026-12-01-tracking-condition-tests.md)에 추가했습니다. 실제 시험 길이는 서로 다르며 각각 30초로 기록하지 않습니다. 이후 별도 단계로 데이터 준비 → Google Colab 전이학습 → TFLite 변환·양자화 검토 → 기존 모델과 FPS·검출 비교를 진행할 예정입니다. 아직 수행하지 않았고 학습 도구·버전 호환성은 실습 시 확인합니다.

## 향후 터미널 로그 저장

프로젝트 루트에서 가상환경을 활성화한 뒤 실행합니다. 이후 시험의 장시간 출력을 파일로 남기기 위한 안내이며 전체 로그를 자동으로 Git에 추가하지 않습니다.

```bash
python3 -m scripts.test_input --verbose 2>&1 | tee tracking_$(date +%Y%m%d_%H%M%S).log
```

파이프로 연결하면 Python 출력이 버퍼링될 수 있습니다. 즉시 파일 기록이 필요하면 `python3 -u -m scripts.test_input --verbose`로 실행할 수 있습니다. 방향·raw/EMA 목표 좌표와 오차·UART·FPS·소실/재검출·종료 Summary를 확인하고 적용 파라미터는 시험 기록에 별도로 남깁니다. 후속 유지보수에서 첫 정상 프레임에 실행 시작 시각·실제 해상도·모델·두 축 히스테리시스/EMA·가변 간격 정책을 [CONFIG] 헤더로 한 번 기록하도록 추가했습니다. 프레임별 타임스탬프나 모든 PAN 세부 로그를 추가한 것은 아닙니다. STEP은 펌웨어 관리 값으로 unknown을 표시합니다.

## 후속 유지보수 검증

문서의 반영 상태를 df06b41·cd922aa 기준으로 정정하고, 하드웨어 없는 추적 테스트를 scripts/test_tracking.py에 정비했습니다. Python에서 실제 참조하는 값을 [CONFIG] 헤더에 기록하며 기존 설정·MOVE·반복 정책은 유지합니다. 첫 정상 프레임이 없으면 설정 헤더가 나오지 않으며, 1회 로그 비용은 첫 프레임 처리 시간에 포함됩니다. 신규 행을 무시하지 않는 외부 로그 파서는 확인이 필요합니다.

```bash
python3 -m unittest scripts.test_tracking -v
```

추적 테스트 10개 통과, 로컬 전체는 기존 검출 4개+정비한 시리얼 1개+추적 10개로 15개 통과했습니다. tests/는 기존 방침대로 로컬 전용이며 scripts/test_tracking.py는 저장소에 포함할 검토 파일입니다. 기존 tests/test_tracking.py는 최신 테스트를 참조하고 실제 포트를 열던 test_serial.py는 모의 UART로 바꿨습니다. 상세 범위·출력 예시는 [비교 문서 후속 유지보수](docs/2026-12-04-tilt-comparison.md)에 기록했습니다. 실제 카메라·UART·STM32·서보 시험은 수행하지 않았습니다. 이번 변경은 커밋·push 전입니다.
