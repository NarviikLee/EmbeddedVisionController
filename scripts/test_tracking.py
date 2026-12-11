"""Hardware-free tracking regression checks: python3 -m unittest scripts.test_tracking -v."""
import contextlib
import io
import runpy
import unittest
from unittest.mock import Mock, patch

import numpy as np

from scripts.test_input import find_target
from vision.detector import determine_pan_direction, determine_tilt_direction
from communication.serial_comm import send_move, receive_packet


def person(x=320, y=240, score=.9):
    # Degenerate synthetic bbox makes its 35% point exactly y.
    return {"label": "person", "score": score, "center_x": x,
            "center_y": y, "bbox": (x, y, x, y)}


def run_loop(results, times, options=("--headless",), interrupted=False,
             path="scripts/test_input.py", keys=None):
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    camera, port = Mock(), Mock()
    camera.isOpened.return_value = True
    port.is_open = True
    clock = [0.0]
    port.packet_times = []

    def write(packet):
        port.packet_times.append((clock[0], packet))
        return len(packet)

    port.write.side_effect = write
    reads = iter(times)

    def read():
        try:
            clock[0] = next(reads)
        except StopIteration:
            if interrupted:
                raise KeyboardInterrupt
            return False, None
        return True, frame.copy()

    camera.read.side_effect = read
    output = io.StringIO()
    with contextlib.ExitStack() as stack:
        def mocked(name, **kwargs):
            return stack.enter_context(patch(name, **kwargs))
        mocked("sys.argv", new=["scripts.test_input", *options])
        mocked("time.monotonic", side_effect=lambda: clock[0])
        mocked("vision.detector.load_model", return_value=(Mock(), [{"shape": [1, 320, 320, 3]}], []))
        mocked("vision.detector.load_label", return_value=["person"])
        mocked("vision.detector.preprocess_frame", return_value=frame)
        mocked("vision.detector.run_inference", return_value=(None,) * 4)
        mocked("vision.detector.postprocess_detections", side_effect=[(frame.copy(), r) for r in results])
        mocked("communication.serial_comm.connect_serial", return_value=port)
        mocked("cv2.VideoCapture", return_value=camera)
        show = mocked("cv2.imshow")
        mocked("cv2.waitKey", side_effect=keys) if keys is not None else mocked("cv2.waitKey", return_value=-1)
        destroy = mocked("cv2.destroyAllWindows")
        with contextlib.redirect_stdout(output):
            runpy.run_path(path, run_name="__main__")
    return output.getvalue(), port, camera, show, destroy


class TrackingTests(unittest.TestCase):
    def test_target_selection(self):
        low, high = person(score=.5), person(score=.95)
        self.assertIs(find_target([low, {"label": "car", "score": 1}, high]), high)
        self.assertIs(find_target([high, person(score=.95)]), high)
        self.assertIsNone(find_target([]))
        self.assertIsNone(find_target([{"label": "car", "score": 1}]))

    def test_pan_boundaries(self):
        for error, previous, expected in [
            (-86,"CENTER","LEFT"),(-85,"CENTER","CENTER"),
            (85,"CENTER","CENTER"),(86,"CENTER","RIGHT"),
            (-61,"LEFT","LEFT"),(-60,"LEFT","CENTER"),
            (61,"RIGHT","RIGHT"),(60,"RIGHT","CENTER"),
            (200,"LEFT","CENTER"),(-200,"RIGHT","CENTER")]:
            with self.subTest(error=error, previous=previous):
                self.assertEqual(determine_pan_direction(320+error,640,previous,60,85), (expected,error))

    def test_tilt_boundaries(self):
        for error, previous, expected in [
            (-71,"CENTER","UP"),(-70,"CENTER","CENTER"),
            (70,"CENTER","CENTER"),(71,"CENTER","DOWN"),
            (-46,"UP","UP"),(-45,"UP","CENTER"),
            (46,"DOWN","DOWN"),(45,"DOWN","CENTER"),
            (200,"UP","CENTER"),(-200,"DOWN","CENTER")]:
            with self.subTest(error=error, previous=previous):
                self.assertEqual(determine_tilt_direction(240+error,480,previous,45,70), (expected,error))

    def test_move_packets(self):
        for pan in ("LEFT", "CENTER", "RIGHT", "HOLD"):
            for tilt in ("UP", "CENTER", "DOWN", "HOLD"):
                port = Mock()
                packet = f"MOVE:{pan},{tilt}\n".encode()
                port.write.return_value = len(packet)
                result = send_move(port, pan, tilt)
                if pan == tilt == "HOLD":
                    self.assertEqual(result, 0)
                    port.write.assert_not_called()
                else:
                    self.assertEqual(result, len(packet))
                    port.write.assert_called_once_with(packet)
        for pan, tilt in [("UP", "UP"), ("LEFT", "LEFT")]:
            with self.assertRaises(ValueError):
                send_move(Mock(), pan, tilt)

    def test_response_errors(self):
        port = Mock()
        port.readline.return_value = b"ACK:OK\n"
        self.assertEqual(receive_packet(port), ("ACK", "OK"))
        for value, error in [(b"", TimeoutError),(b"INVALID\n", ValueError)]:
            port.readline.return_value = value
            with self.assertRaises(error):
                receive_packet(port)

    def checked_loop(self, *args, **kwargs):
        output, port, camera, show, destroy = run_loop(*args, **kwargs)
        self.assertNotIn("Unexpected error", output)
        camera.release.assert_called_once()
        port.close.assert_called_once()
        port.readline.assert_not_called()
        return output, port, show, destroy

    def test_independent_repeat_intervals(self):
        output, port, _, _ = self.checked_loop([[person(100,100)]]*5, [0,.19,.201,.39,.402])
        self.assertEqual([c.args[0] for c in port.write.call_args_list if c.args[0].startswith(b"MOVE:")],
                         [b"MOVE:LEFT,UP\n", b"MOVE:LEFT,HOLD\n", b"MOVE:LEFT,UP\n"])
        self.assertIn("UART commands sent  : 3", output)

    def test_center_suppressed_and_startup_once(self):
        output, port, show, destroy = self.checked_loop([[person()]]*3, [0,.5,1.5])
        self.assertEqual([c.args[0] for c in port.write.call_args_list if c.args[0].startswith(b"MOVE:")], [b"MOVE:CENTER,CENTER\n"])
        self.assertEqual(output.count("[CONFIG] started_at="), 1)
        for expected in ["camera=640x480", "PAN enter=60 exit=85 alpha=0.4",
                         "TILT enter=45 exit=70 alpha=0.4", "STEP=unknown (firmware-managed)",
                         "(0.2, 0.3, 0.4, 0.5)", "(0.3, 0.4, 0.5, 0.6)",
                         "model=models/efficientdet_lite0.tflite"]:
            self.assertIn(expected, output)
        self.assertLess(output.index("[CONFIG]"), output.index("TX MOVE"))
        show.assert_not_called()
        destroy.assert_not_called()

    def test_loss_resets_ema_directions_and_transmission(self):
        output, port, _, _ = self.checked_loop(
            [[person(100,100)], [], [], [], [person(540,380)]], [0,.5,1,1.1,1.2])
        self.assertEqual(output.count("[INFO] Target lost for 1 second"), 1)
        self.assertEqual([c.args[0] for c in port.write.call_args_list if c.args[0].startswith(b"MOVE:")],
                         [b"MOVE:LEFT,UP\n", b"MOVE:RIGHT,DOWN\n"])
        self.assertIn("Target lost events  : 1", output)

    def test_no_target_never_sends_or_logs_loss(self):
        output, port, _, _ = self.checked_loop([[],[]], [0,3])
        self.assertFalse(any(c.args[0].startswith(b"MOVE:") for c in port.write.call_args_list))
        self.assertNotIn("[INFO] Target lost", output)

    def test_gui_verbose_and_interrupt_cleanup(self):
        output, _, show, destroy = self.checked_loop([[person()]], [0], options=("--verbose",), interrupted=True)
        show.assert_called_once()
        destroy.assert_called_once()
        self.assertIn("Stopped by user", output)
        self.assertIn("'label': 'person'", output)

    def test_sys_packet_formats(self):
        from communication.serial_comm import send_heartbeat, send_system_resume
        for send, expected in [(send_heartbeat, b"SYS:ALIVE\n"),
                               (send_system_resume, b"SYS:RESUME\n")]:
            port = Mock()
            port.write.return_value = len(expected)
            self.assertEqual(send(port), len(expected))
            port.write.assert_called_once_with(expected)

    def test_periodic_sys_without_target(self):
        times = [0, .49, .5, .99, 1.0, 1.49, 1.5, 2.0]
        _, port, _, _ = self.checked_loop([[]]*len(times), times)
        self.assertEqual([t for t,p in port.packet_times if p == b"SYS:ALIVE\n"], [.5,1.0,1.5,2.0])
        self.assertEqual([t for t,p in port.packet_times if p == b"SYS:RESUME\n"], [1.0,2.0])

    def test_pause_keeps_heartbeat_and_blocks_move_resume(self):
        times = [0,.5,1,1.5,2,2.5,3,3.5]
        output, port, camera, _, _ = run_loop(
            [[person()]]*3, times, options=(),
            keys=[ord(" "),-1,-1,-1,-1,ord(" "),-1,ord("q")])
        self.assertNotIn("Unexpected error", output)
        self.assertIn("Tracking PAUSED", output)
        self.assertIn("Tracking RESUMED", output)
        paused = [(t,p) for t,p in port.packet_times if 0 < t <= 2.5]
        self.assertEqual(paused, [(t,b"SYS:ALIVE\n") for t in [.5,1,1.5,2,2.5]])
        self.assertEqual([t for t,p in port.packet_times if p == b"SYS:RESUME\n"], [3])
        self.assertEqual([t for t,p in port.packet_times if p.startswith(b"MOVE:")], [0,0,3])
        camera.release.assert_called_once()
        port.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
