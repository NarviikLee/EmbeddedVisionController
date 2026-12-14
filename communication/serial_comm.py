import serial
from communication.protocol import create_packet, parse_packet

PORT = "/dev/ttyS0"
# PORT = "/dev/ttyACM0"
BAUDRATE = 115200
TIMEOUT = 1
MAX_RX_LINE = 64


def connect_serial():
    return serial.Serial(port=PORT, baudrate=BAUDRATE, timeout=TIMEOUT)


def send_state(ser, state):
    return ser.write(create_packet("STATE", state))


def receive_packet(ser):
    response = ser.readline()
    if not response:
        raise TimeoutError("Receive Time Over")
    return parse_packet(response)


def receive_available_packets(ser, rx_buffer):
    """Read available bytes without blocking the camera loop.

    Keep rx_buffer (a bytearray) between calls so split UART lines survive.
    Returns only validated (command, payload) pairs.
    """
    packets = []
    waiting = ser.in_waiting
    if waiting:
        rx_buffer.extend(ser.read(waiting))

    while b"\n" in rx_buffer:
        end = rx_buffer.index(b"\n")
        line = bytes(rx_buffer[:end + 1])
        del rx_buffer[:end + 1]
        if len(line) > MAX_RX_LINE:
            continue
        try:
            packets.append(parse_packet(line))
        except (ValueError, UnicodeError):
            continue

    if len(rx_buffer) > MAX_RX_LINE:
        rx_buffer.clear()
    return packets


def send_track(ser, direction):
    return ser.write(create_packet("TRACK", direction))


def send_tilt(ser, direction):
    return ser.write(create_packet("TILT", direction))


def send_move(ser, pan_direction, tilt_direction):
    valid_pan = {"LEFT", "CENTER", "RIGHT", "HOLD"}
    valid_tilt = {"UP", "CENTER", "DOWN", "HOLD"}
    if pan_direction not in valid_pan:
        raise ValueError(f"Invalid PAN direction: {pan_direction}")
    if tilt_direction not in valid_tilt:
        raise ValueError(f"Invalid TILT direction: {tilt_direction}")
    if pan_direction == "HOLD" and tilt_direction == "HOLD":
        return 0
    return ser.write(create_packet("MOVE", f"{pan_direction},{tilt_direction}"))


def send_heartbeat(ser):
    return ser.write(create_packet("SYS", "ALIVE"))


def send_system_resume(ser):
    return ser.write(create_packet("SYS", "RESUME"))


if __name__ == "__main__":
    ser = None
    try:
        ser = connect_serial()
        print("Serial connected")
    except Exception as exc:
        print(f"{exc} 에러가 발생했습니다.")
    finally:
        if ser is not None:
            ser.close()
