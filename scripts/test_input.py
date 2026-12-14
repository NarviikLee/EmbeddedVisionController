import cv2
import argparse
import time
from datetime import datetime

from vision.detector import (
    load_label,
    load_model,
    preprocess_frame,
    run_inference,
    postprocess_detections,
    determine_pan_direction,
    determine_tilt_direction,
)

from communication.serial_comm import (
    connect_serial,
    send_track,
    send_tilt,
    send_move,
    send_heartbeat,
    send_system_resume,
    receive_available_packets,
)

MODEL_PATH = "models/efficientdet_lite0.tflite"
PAN_ENTER_DEAD_ZONE = 60
PAN_EXIT_DEAD_ZONE = 85
PAN_INTERVALS = (0.20, 0.30, 0.40, 0.50)
TILT_INTERVALS = (0.30, 0.40, 0.50, 0.60)
TILT_ENTER_DEAD_ZONE = 45
TILT_EXIT_DEAD_ZONE = 70

# PAN_ENTER_DEAD_ZONE = 45
# PAN_EXIT_DEAD_ZONE = 70


def find_target(results, target_label="person"):
    candidates = [
        result
        for result in results
        if result["label"] == target_label
    ]

    if not candidates:
        return None

    return max(candidates, key=lambda result: result["score"])


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--headless",
        action="store_true",
        help="Run without OpenCV GUI"
    )

    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Print detection results"
    )

    args = parser.parse_args()
    run_started_at = datetime.now().astimezone().isoformat(timespec="seconds")
    config_logged = False

    interpreter, input_details, output_details = load_model(
        MODEL_PATH
    )

    labels = load_label(
        "models/coco_labels.txt"
    )

    cap = None
    ser = None

    # PAN 상태
    previous_pan_direction = "CENTER"
    last_sent_pan_direction = None
    last_pan_move_time = 0.0

    # TILT 상태
    previous_tilt_direction = "CENTER"
    last_sent_tilt_direction = None
    last_tilt_move_time = 0.0

    # EMA
    alpha_x = 0.4
    alpha_y = 0.4

    filtered_center_x = None
    filtered_center_y = None


    # 객체를 찾지 못했을 때
    TARGET_LOST_TIMEOUT = 1.0

    last_target_seen_time = None
    target_lost = False

    # =========================
    # Tracking Performance Statistics
    # =========================
    total_frames = 0
    detected_frames = 0

    total_pan_error = 0.0
    total_tilt_error = 0.0

    total_frame_time = 0.0

    uart_command_count = 0
    target_lost_count = 0

    tracking_enabled = True
    stm32_state = "UNKNOWN"
    rx_buffer = bytearray()
    last_space_time = -float("inf")
    SPACE_DEBOUNCE = 0.35
    try:
        cap = cv2.VideoCapture(0)
        ser = connect_serial()

        if not cap.isOpened():
            print("Camera Open Failed")
            exit()
        last_fps_log_time = time.monotonic()

        HEARTBEAT_INTERVAL = 0.5
        last_heartbeat_time = time.monotonic()

        RESUME_INTERVAL = 1.0
        last_resume_time = time.monotonic()

        while True:
            for command, payload in receive_available_packets(ser, rx_buffer):
                if command == "SYS" and payload in {"ACTIVE", "SAFE_HOLD", "READY"}:
                    if payload != stm32_state:
                        stm32_state = payload
                        print(f"[STM32] {stm32_state}")
                        if stm32_state in {"SAFE_HOLD", "ACTIVE"}:
                            filtered_center_x = None
                            filtered_center_y = None
                            previous_pan_direction = "CENTER"
                            previous_tilt_direction = "CENTER"
                            last_sent_pan_direction = None
                            last_sent_tilt_direction = None
                            last_pan_move_time = 0.0
                            last_tilt_move_time = 0.0
                            last_target_seen_time = None
                            target_lost = False
            start_time = time.monotonic()

            ret, frame = cap.read()

            if not ret:
                print("Frame read failed")
                break

            # 팬틸트 장착 방향 보정
            frame = cv2.flip(frame, -1)
            if not config_logged:
                print(f"[CONFIG] started_at={run_started_at}")
                print(f"[CONFIG] model={MODEL_PATH} camera={frame.shape[1]}x{frame.shape[0]} (first frame)")
                print(f"[CONFIG] PAN enter={PAN_ENTER_DEAD_ZONE} exit={PAN_EXIT_DEAD_ZONE} alpha={alpha_x}")
                print(f"[CONFIG] TILT enter={TILT_ENTER_DEAD_ZONE} exit={TILT_EXIT_DEAD_ZONE} alpha={alpha_y}")
                print(f"[CONFIG] PAN intervals_s={PAN_INTERVALS} TILT intervals_s={TILT_INTERVALS} abs_error_px=(>150, >100, >70, otherwise)")
                print("[CONFIG] direction change=immediate; CENTER=on entry; STEP=unknown (firmware-managed)")
                config_logged = True
            total_frames += 1
            display_frame = frame
            if tracking_enabled:
                input_tensor = preprocess_frame(
                    frame,
                    input_details[0]["shape"]
                )

                boxes, classes, scores, num_detections = run_inference(
                    interpreter,
                    input_details,
                    output_details,
                    input_tensor,
                )

                res, results = postprocess_detections(
                    frame,
                    labels,
                    boxes,
                    classes,
                    scores,
                    num_detections,
                )

                if args.verbose and results:
                    print(results[0])

                target = find_target(results)

                if target is not None:

                    last_target_seen_time = time.monotonic()
                    target_lost = False
                    raw_center_x = target["center_x"]
                    raw_center_y = target["center_y"]
                    xmin, ymin, xmax, ymax = target["bbox"]

                    # TILT용 상체 기준점 (bbox 상단 35%)
                    tilt_target_y = int(
                        ymin + (ymax - ymin) * 0.35
                    )

                    frame_width = frame.shape[1]
                    frame_height = frame.shape[0]

                    # -------------------------
                    # PAN EMA
                    # -------------------------
                    if filtered_center_x is None:
                        filtered_center_x = float(raw_center_x)
                    else:
                        filtered_center_x = (
                            alpha_x * raw_center_x
                            + (1 - alpha_x) * filtered_center_x
                        )

                    # -------------------------
                    # TILT EMA
                    # -------------------------
                    if filtered_center_y is None:
                        filtered_center_y = float(tilt_target_y)
                    else:
                        # filtered_center_y = (
                        #     alpha_y * raw_center_y
                        #     + (1 - alpha_y) * filtered_center_y
                        # )
                        filtered_center_y = (
                                alpha_y * tilt_target_y
                                + (1 - alpha_y) * filtered_center_y
                            )
                    # -------------------------
                    # PAN 방향 판단
                    # -------------------------
                    bbox_height = ymax - ymin
                    bbox_ratio = bbox_height / frame_height


                    pan_direction, pan_error = determine_pan_direction(
                        filtered_center_x,
                        frame_width,
                        previous_pan_direction,
                        enter_dead_zone=PAN_ENTER_DEAD_ZONE,
                        exit_dead_zone=PAN_EXIT_DEAD_ZONE,
                    )

                    # -------------------------
                    # TILT 방향 판단
                    # -------------------------
                    tilt_direction, tilt_error = determine_tilt_direction(
                        filtered_center_y,
                        frame_height,
                        previous_tilt_direction,
                        # enter_dead_zone=45,
                        # exit_dead_zone=70,
                        enter_dead_zone=TILT_ENTER_DEAD_ZONE,
                        exit_dead_zone=TILT_EXIT_DEAD_ZONE,
                    )

                    previous_pan_direction = pan_direction
                    previous_tilt_direction = tilt_direction

                    if args.verbose:
                        print(
                            f"TILT={tilt_direction}, "
                            f"bbox_center_y={raw_center_y}, "
                            f"target_y={tilt_target_y}, "
                            f"filtered_y={filtered_center_y:.1f}, "
                            f"error_y={tilt_error:.1f}"
                        )

                    now = time.monotonic()
                    # =========================
                    # PAN 전송 주기 계산
                    # =========================
                    abs_pan_error = abs(pan_error)

                    if abs_pan_error > 150:
                        pan_move_interval = PAN_INTERVALS[0]
                    elif abs_pan_error > 100:
                        pan_move_interval = PAN_INTERVALS[1]
                    elif abs_pan_error > 70:
                        pan_move_interval = PAN_INTERVALS[2]
                    else:
                        pan_move_interval = PAN_INTERVALS[3]

                    should_send_pan = False

                    if pan_direction == "CENTER":

                        if last_sent_pan_direction != "CENTER":
                            should_send_pan = True

                    else:

                        if pan_direction != last_sent_pan_direction:
                            should_send_pan = True

                        elif (
                            now - last_pan_move_time
                            >= pan_move_interval
                        ):
                            should_send_pan = True
                    abs_tilt_error = abs(tilt_error)
                    if abs_tilt_error > 150:
                        tilt_move_interval = TILT_INTERVALS[0]
                    elif abs_tilt_error > 100:
                        tilt_move_interval = TILT_INTERVALS[1]
                    elif abs_tilt_error > 70:
                        tilt_move_interval = TILT_INTERVALS[2]
                    else:
                        tilt_move_interval = TILT_INTERVALS[3]

                    # =========================
                    # TILT 전송
                    # =========================
                    should_send_tilt = False

                    if tilt_direction == "CENTER":

                        if last_sent_tilt_direction != "CENTER":
                            should_send_tilt = True

                    else:

                        if tilt_direction != last_sent_tilt_direction:
                            should_send_tilt = True

                        elif (
                            now - last_tilt_move_time
                            >= tilt_move_interval
                        ):
                            should_send_tilt = True
                    # =========================
                    # PAN / TILT 통합 UART 전송
                    # =========================
                    frame_center_y = frame_height // 2

                    # UP/DOWN 시작 기준
                    up_exit_line = frame_center_y - TILT_EXIT_DEAD_ZONE
                    down_exit_line = frame_center_y + TILT_EXIT_DEAD_ZONE

                    # UP/DOWN 종료 기준
                    up_enter_line = frame_center_y - TILT_ENTER_DEAD_ZONE
                    down_enter_line = frame_center_y + TILT_ENTER_DEAD_ZONE

                    # 화면 중앙선
                    cv2.line(res, (0, frame_center_y), (frame_width, frame_center_y),
                             (255, 255, 255), 1)

                    # 시작 기준선 (빨강)
                    cv2.line(res, (0, up_exit_line), (frame_width, up_exit_line),
                             (0, 0, 255), 2)
                    cv2.line(res, (0, down_exit_line), (frame_width, down_exit_line),
                             (0, 0, 255), 2)

                    # 종료 기준선 (노랑)
                    cv2.line(res, (0, up_enter_line), (frame_width, up_enter_line),
                             (0, 255, 255), 1)
                    cv2.line(res, (0, down_enter_line), (frame_width, down_enter_line),
                             (0, 255, 255), 1)

                    # Bounding Box 중앙점 (파랑)
                    cv2.circle(
                        res,
                        (raw_center_x, raw_center_y),
                        6,
                        (255, 0, 0),
                        -1
                    )

                    # TILT 목표점 (초록)
                    cv2.circle(
                        res,
                        (raw_center_x, tilt_target_y),
                        6,
                        (0, 255, 0),
                        -1
                    )

                    # EMA 적용된 실제 판단점 (자홍)
                    cv2.circle(
                        res,
                        (raw_center_x, int(filtered_center_y)),
                        5,
                        (255, 0, 255),
                        -1
                    )
                    detected_frames += 1
                    total_pan_error += abs(pan_error)
                    total_tilt_error += abs(tilt_error)

                    if stm32_state == "ACTIVE" and (should_send_pan or should_send_tilt):

                        pan_command = (
                            pan_direction if should_send_pan else "HOLD"
                        )

                        tilt_command = (
                            tilt_direction if should_send_tilt else "HOLD"
                        )

                        sent_bytes = send_move(
                            ser,
                            pan_command,
                            tilt_command,
                        )
                        if sent_bytes > 0:
                            uart_command_count += 1
                        # if args.verbose:
                        print(
                            f"TX MOVE -> {pan_command},{tilt_command} "
                            f"({sent_bytes} bytes)"
                        )

                        # 실제 전송 대상인 축만 기록 갱신
                        if should_send_pan:
                            last_sent_pan_direction = pan_direction
                            last_pan_move_time = now

                        if should_send_tilt:
                            last_sent_tilt_direction = tilt_direction
                            last_tilt_move_time = now
                elif (not target_lost and last_target_seen_time is not None and time.monotonic() - last_target_seen_time >= TARGET_LOST_TIMEOUT):
                    target_lost = True
                    target_lost_count += 1
                    filtered_center_x = None
                    filtered_center_y = None

                    previous_pan_direction = "CENTER"
                    previous_tilt_direction = "CENTER"

                    last_sent_pan_direction = None
                    last_sent_tilt_direction = None

                    print("[INFO] Target lost for 1 second")

                display_frame = res


            now = time.monotonic()
            if now - last_heartbeat_time >= HEARTBEAT_INTERVAL:
                sent_bytes = send_heartbeat(ser)

                if sent_bytes <= 0:
                    raise RuntimeError("Heartbeat transmission failed")

                last_heartbeat_time = time.monotonic()
                if args.verbose:
                    print(f"[HEARTBEAT] SYS:ALIVE ({sent_bytes} bytes)")
            now = time.monotonic()
            if (tracking_enabled and stm32_state == "READY" and now - last_resume_time >= RESUME_INTERVAL):
                sent_bytes = send_system_resume(ser)

                if sent_bytes <= 0:
                    raise RuntimeError("RESUME transmission failed")

                last_resume_time = time.monotonic()

                if args.verbose:
                    print(f"[RECOVERY] SYS:RESUME ({sent_bytes} bytes)")
            elapsed = time.monotonic() - start_time
            total_frame_time += elapsed
            if elapsed > 0:
                fps = 1.0 / elapsed

                now = time.monotonic()

                if now - last_fps_log_time >= 1.0:
                    print(
                        f"FPS: {fps:.2f}, "
                        f"Frame Time: {elapsed * 1000:.1f} ms"
                    )
                    last_fps_log_time = now

            if not args.headless:
                # 화면 중앙 기준선: 추적 여부와 관계없이 표시
                frame_height, frame_width = display_frame.shape[:2]
                cv2.line(display_frame, (frame_width // 2, 0),
                         (frame_width // 2, frame_height), (255, 255, 255), 1)

                status = "TRACKING" if tracking_enabled else "PAUSED"
                cv2.putText(display_frame, status, (10, 30),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.8,
                            (0, 255, 0) if tracking_enabled else (0, 165, 255), 2)
                cv2.putText(display_frame, f"STM32: {stm32_state}", (10, 60),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.8,
                            (0, 255, 0) if stm32_state == "ACTIVE" else (0, 165, 255), 2)
                cv2.imshow("Camera", display_frame)

                key = cv2.waitKey(1) & 0xFF
                if key == ord("q"):
                    break
                elif key == ord(" "):
                    now = time.monotonic()
                    if now - last_space_time >= SPACE_DEBOUNCE:
                        last_space_time = now
                        if tracking_enabled:
                            if stm32_state == "ACTIVE":
                                sent_bytes = send_move(ser, "CENTER", "CENTER")
                                if sent_bytes <= 0:
                                    raise RuntimeError("Failed to send pause stop command")
                                uart_command_count += 1

                            tracking_enabled = False
                            print("[INFO] Tracking PAUSED")
                        else:
                            # 재개 시 이전 EMA/이동 판단 및 송신 상태 제거
                            filtered_center_x = None
                            filtered_center_y = None
                            previous_pan_direction = "CENTER"
                            previous_tilt_direction = "CENTER"
                            last_sent_pan_direction = None
                            last_sent_tilt_direction = None
                            last_pan_move_time = 0.0
                            last_tilt_move_time = 0.0
                            last_target_seen_time = None
                            target_lost = False
                            tracking_enabled = True
                            print("[INFO] Tracking RESUMED")

    except KeyboardInterrupt:
        print("\n[INFO] Stopped by user.")

    except Exception as e:
        print(
            f"Unexpected error: {e}"
        )

    finally:
        # print("[INFO] Cleaning up...")
        # if ser is not None and ser.is_open:
        #     ser.close()
        #     print("[INFO] Serial port closed")

        # if cap is not None:
        #     cap.release()
        #     print("[INFO] Camera released")

        # if not args.headless:
        #     cv2.destroyAllWindows()
        print("[INFO] Cleaning up...")

        if ser is not None and ser.is_open:
            ser.close()
            print("[INFO] Serial port closed")

        if cap is not None:
            cap.release()
            print("[INFO] Camera released")

        if not args.headless:
            cv2.destroyAllWindows()

        # =========================
        # Tracking Performance Summary
        # =========================
        avg_fps = (
            total_frames / total_frame_time
            if total_frame_time > 0 else 0.0
        )

        avg_pan_error = (
            total_pan_error / detected_frames
            if detected_frames > 0 else 0.0
        )

        avg_tilt_error = (
            total_tilt_error / detected_frames
            if detected_frames > 0 else 0.0
        )

        print("\n========== Tracking Summary ==========")
        print(f"Total frames        : {total_frames}")
        print(f"Detected frames     : {detected_frames}")
        print(f"Average FPS         : {avg_fps:.2f}")
        print(f"Average PAN error   : {avg_pan_error:.2f} px")
        print(f"Average TILT error  : {avg_tilt_error:.2f} px")
        print(f"Target lost events  : {target_lost_count}")
        print(f"UART commands sent  : {uart_command_count}")
        print("======================================")