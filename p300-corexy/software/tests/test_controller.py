import base64
import hashlib
import json
import struct
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from p300_studio.controller import (JobCancelled, MoonrakerClient, MoonrakerTransport,
                                    PrinterController, PrinterError, SerialTransport, VirtualP300)
from p300_studio.sample_models import calibration_cube
from p300_studio.slicer import Slicer

WARM = ["G28", "M109 S210", "G90", "M83", "G1 X100 Y100 Z1 F9000"]


# ------------------------------------------------------------------ simulator

def test_full_print_on_the_simulator(cube, tmp_path):
    """Streams the sliced calibration cube from its file to completion."""
    path = cube.save(tmp_path / "cube.gcode")
    telemetry, progress = [], []
    printer = VirtualP300(on_telemetry=telemetry.append)
    controller = PrinterController(printer)
    controller.stream_file(path, progress.append)

    assert controller.state == "complete" and printer.state == "standby"
    assert progress[-1].fraction == 1.0 and progress[-1].layer == 99
    assert printer.executed_moves == len(cube.analysis.moves)
    assert printer.filament_mm == pytest.approx(cube.analysis.filament_mm)
    # A bounded queue costs nothing here: the job runs exactly as fast as predicted
    assert printer.motion_time == pytest.approx(cube.analysis.motion_time, rel=1e-3)
    assert printer.time > printer.motion_time + 100  # heating and homing take time too
    assert printer.position == pytest.approx((150, 290, 280))
    assert printer.hotend.target == printer.bed.target == 0

    printing = [t for t in telemetry if t.state == "printing" and 5 < t.layer < 95]
    assert len(printing) > 300
    assert all(abs(t.nozzle - 215) < 3 and abs(t.bed - 60) < 1.5 for t in printing)
    assert all(0 <= t.x <= 300 and 0 <= t.y <= 300 for t in telemetry)
    for t in printing[::50]:
        assert t.motor_a == pytest.approx(t.x + t.y) and t.motor_b == pytest.approx(t.x - t.y)
    assert [t.layer for t in printing] == sorted(t.layer for t in printing)


@pytest.mark.parametrize("command, heater, target", [
    ("M109 S215", "hotend", 215), ("M109 S295", "hotend", 295),
    ("M190 S60", "bed", 60), ("M190 S100", "bed", 100)])
def test_heating_settles_without_large_overshoot(command, heater, target):
    samples = []
    printer = VirtualP300(on_telemetry=samples.append)
    assert printer.send(command) == ["ok"]
    readings = [t.nozzle if heater == "hotend" else t.bed for t in samples]
    assert abs(getattr(printer, heater).plant.reading - target) <= 1.0
    assert max(readings) < target + 5
    assert 30 < printer.time < 900
    assert printer.send("G4 S120") == ["ok"]
    assert abs(getattr(printer, heater).plant.reading - target) <= 1.0


def test_replies():
    printer = VirtualP300()
    assert printer.send("M105") == ["ok T:25.0 /0.0 B:25.0 /0.0"]
    for line in WARM:
        assert printer.send(line) == ["ok"]
    assert printer.send("M114") == ["ok X:100.000 Y:100.000 Z:1.000 E:0.000 Count A:16000 B:0 Z:1600"]
    assert printer.send("; comment") == ["ok"]


@pytest.mark.parametrize("line, text", [
    ("G1 X301 F6000", "OUT_OF_BOUNDS"), ("M104 S320", "OVER_TEMP_NOZZLE"),
    ("M140 S150", "OVER_TEMP_BED")])
def test_errors_halt_the_printer_until_restart(line, text):
    printer = VirtualP300()
    for ready in WARM:
        printer.send(ready)
    assert text in printer.send(line)[0]
    assert printer.state == "error" and printer.hotend.target == 0
    assert printer.send("G1 X100")[0].startswith("!!")
    assert printer.send("FIRMWARE_RESTART") == ["ok"]
    assert "UNHOMED_MOVE" in printer.send("G1 X100 F600")[0]


def test_cold_extrusion_uses_the_real_temperature():
    printer = VirtualP300()
    for line in ("G28", "M104 S210", "M83"):  # target set, but nobody waited
        assert printer.send(line) == ["ok"]
    printer.send("G1 X100 E1 F600")
    assert "Extrude below minimum temp" in printer.send("M400")[0]


def test_disconnected_heater_is_detected():
    printer = VirtualP300()
    printer.hotend.broken = True
    assert "not heating" in printer.send("M109 S200")[0]
    assert printer.time < 40


def test_m112_in_a_job():
    controller = PrinterController(VirtualP300())
    with pytest.raises(PrinterError, match="M112"):
        controller.stream([*WARM, "M112", "G1 X10"])
    assert controller.state == "error"


# ------------------------------------------------------------------ job control

def test_pause_and_resume_lose_nothing(cube):
    """Pause in mid-print from another thread; the finished part is unchanged."""
    lines = cube.gcode.splitlines()
    printer = VirtualP300()
    controller = PrinterController(printer)
    paused_at = []

    def progress(p):
        if p.line == 5000:
            controller.pause()

    worker = threading.Thread(target=controller.stream, args=(lines, progress))
    worker.start()
    for _ in range(3000):
        if controller.state == "paused":
            break
        worker.join(0.01)
    assert controller.state == "paused"
    paused_at.append(printer.position[2])
    layer_z = cube.layers[printer.layer].z
    assert paused_at[0] == pytest.approx(layer_z + 5, abs=0.25)  # lifted off the part
    moves = printer.executed_moves
    worker.join(0.1)
    assert printer.executed_moves == moves  # really idle

    controller.resume()
    worker.join(60)
    assert controller.state == "complete"
    assert printer.filament_mm == pytest.approx(cube.analysis.filament_mm)
    assert printer.position == pytest.approx((150, 290, 280))


@pytest.mark.parametrize("prefix, line", [
    ("M82\nG92 E5", "G1 X120 E6 F1200"), ("G91\nM83", "G1 X20 E1"), ("G90\nG92 X0 Y0", "G1 X20 E1")])
def test_pause_restores_modal_state(prefix, line):
    def run(pause):
        printer = VirtualP300()
        controller = PrinterController(printer)
        job = [*WARM, *prefix.splitlines(), line, line.replace("20", "30", 1)]
        if pause:
            original = printer.finish

            def finish_then_resume():
                original()
                controller.resume()
            printer.finish = finish_then_resume
        controller.stream(job, lambda p: controller.pause()
                          if pause and p.line == len(job) - 1 else None)
        return printer.position, printer.filament_mm, printer.interpreter.feedrate

    for paused, uninterrupted in zip(run(True), run(False)):
        assert paused == pytest.approx(uninterrupted)


def test_cancel_turns_heaters_off():
    printer = VirtualP300()
    controller = PrinterController(printer)
    with pytest.raises(JobCancelled):
        controller.stream([*WARM, *["G1 X110 F6000", "G1 X100"] * 50],
                          lambda p: controller.cancel() if p.line == 20 else None)
    assert controller.state == "cancelled"
    assert printer.hotend.target == 0 and not printer.error


def test_emergency_stop_from_another_thread():
    printer = VirtualP300(realtime_factor=1.0)  # paced, so the job is still running
    controller = PrinterController(printer)
    errors = []

    def job():
        try:
            controller.stream(["G28", "G1 X10 F600"])
        except PrinterError as exc:
            errors.append(str(exc))

    worker = threading.Thread(target=job)
    worker.start()
    worker.join(0.3)
    assert worker.is_alive()
    controller.emergency_stop()
    worker.join(5)
    assert not worker.is_alive() and "emergency" in errors[0]
    assert controller.state == "error" and printer.state == "error"


def test_emergency_stop_while_idle():
    printer = VirtualP300()
    printer.send("M104 S200")
    printer.emergency_stop()
    assert printer.state == "error" and printer.hotend.target == 0
    assert printer.send("G28")[0].startswith("!!")


# ------------------------------------------------------------------ serial

class FakePort:
    """Marlin-like firmware behind a serial port; corrupts chosen lines once."""

    def __init__(self, corrupt=()):
        self.accepted, self.replies, self.corrupt = [], [], set(corrupt)
        self.expected = 0

    def write(self, data):
        text = data.decode().strip()
        if text == "M112":
            self.accepted.append(text)
            return
        body, _, checksum = text.partition("*")
        value = 0
        for byte in body.encode():
            value ^= byte
        number, _, command = body.partition(" ")
        number = int(number[1:])
        if number in self.corrupt:
            self.corrupt.discard(number)
            value ^= 1
        if value != int(checksum):
            self.replies += ["Error:checksum mismatch, Last Line: 1", f"Resend: {number}", "ok"]
            return
        assert number == self.expected
        self.expected += 1
        self.accepted.append(command)
        self.replies += ["echo:busy: processing", "ok"]
        if command == "G1 X999":
            self.replies[-2:] = ["Error:Printer halted. kill() called!"]

    def readline(self):
        return (self.replies.pop(0) + "\n").encode() if self.replies else b""

    def flush(self):
        pass

    def close(self):
        pass


def test_serial_streaming_with_resend():
    port = FakePort(corrupt={2})
    controller = PrinterController(SerialTransport("fake", connection=port))
    controller.stream(["; header", "G28 ; home", "G90", "", "G1 X10 F600"])
    assert port.accepted == ["M110 N0", "G28", "G90", "G1 X10 F600", "M400"]


def test_serial_errors_and_emergency_stop():
    port = FakePort()
    controller = PrinterController(SerialTransport("fake", connection=port))
    with pytest.raises(PrinterError, match="halted"):
        controller.stream(["G1 X999"])
    controller.emergency_stop()
    assert port.accepted[-1] == "M112"


def test_serial_without_pyserial(monkeypatch):
    monkeypatch.setitem(__import__("sys").modules, "serial", None)
    with pytest.raises(PrinterError, match="pyserial"):
        SerialTransport("COM_DOES_NOT_EXIST")


# ------------------------------------------------------------------ Moonraker

class FakeMoonraker(BaseHTTPRequestHandler):
    log = []

    def log_message(self, *args):
        pass

    def reply(self, payload, status=200):
        data = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        self.log.append((self.path, body, self.headers.get("X-Api-Key")))
        if "BAD" in self.path:
            self.reply({"error": {"code": 400, "message": "Unknown command: BAD"}}, 400)
        else:
            self.reply({"result": "ok"})

    def do_GET(self):
        if self.path == "/websocket":
            return self.websocket()
        self.log.append((self.path, b"", None))
        self.reply({"result": {"status": {"extruder": {"temperature": 210.5}}}})

    def websocket(self):
        key = self.headers["Sec-WebSocket-Key"] + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
        self.wfile.write(("HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\n"
                          "Connection: Upgrade\r\nSec-WebSocket-Accept: "
                          + base64.b64encode(hashlib.sha1(key.encode()).digest()).decode()
                          + "\r\n\r\n").encode())
        size = struct.unpack("!BB", self.rfile.read(2))[1] & 0x7F
        if size == 126:
            size = struct.unpack("!H", self.rfile.read(2))[0]
        mask = self.rfile.read(4)
        request = json.loads(bytes(b ^ mask[i % 4] for i, b in enumerate(self.rfile.read(size))))
        self.log.append(("ws", request, None))

        def frame(data, first=0x81):
            head = bytes([first, len(data)]) if len(data) < 126 else (
                bytes([first, 126]) + struct.pack("!H", len(data)))
            self.wfile.write(head + data)

        frame(json.dumps({"id": 1, "result": {"status": {"extruder": {"temperature": 20}}}}).encode())
        frame(b"hi", 0x89)  # ping
        assert self.rfile.read(8)[0] == 0x8A  # masked pong with the same payload
        frame(json.dumps({"method": "notify_proc_stat_update", "params": [{}]}).encode())
        update = json.dumps({"method": "notify_status_update",
                             "params": [{"extruder": {"temperature": 21, "pad": "x" * 200}}, 1.0]})
        frame(update[:50].encode(), 0x01)  # split over two frames
        frame(update[50:].encode(), 0x80)
        frame(b"", 0x88)
        self.close_connection = True


@pytest.fixture
def moonraker():
    FakeMoonraker.log = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), FakeMoonraker)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield MoonrakerClient(f"127.0.0.1:{server.server_port}", api_key="k")
    server.shutdown()
    server.server_close()


def test_moonraker_rest(moonraker, tmp_path):
    path = tmp_path / "part.gcode"
    path.write_text("G28\n")
    moonraker.print_file(path)
    url, body, key = FakeMoonraker.log[-1]
    assert url == "/server/files/upload" and key == "k"
    assert b'filename="part.gcode"' in body and b"G28" in body
    assert b'name="print"\r\n\r\ntrue\r\n' in body
    assert moonraker.query("extruder")["extruder"]["temperature"] == 210.5
    moonraker.pause(), moonraker.resume(), moonraker.cancel(), moonraker.emergency_stop()
    assert [entry[0] for entry in FakeMoonraker.log[-4:]] == [
        "/printer/print/pause", "/printer/print/resume", "/printer/print/cancel",
        "/printer/emergency_stop"]
    with pytest.raises(PrinterError, match="Unknown command: BAD"):
        moonraker.gcode("BAD")


def test_moonraker_streaming(moonraker):
    PrinterController(MoonrakerTransport(moonraker)).stream(["G28 ; home", "; note", "G1 X5"])
    assert [entry[0] for entry in FakeMoonraker.log] == [
        f"/printer/gcode/script?script={s}" for s in ("G28", "G1+X5", "M400")]


def test_moonraker_websocket(moonraker):
    updates = list(moonraker.subscribe({"extruder": ["temperature"]}))
    assert [u["extruder"]["temperature"] for u in updates] == [20, 21]
    assert FakeMoonraker.log[-1][1]["method"] == "printer.objects.subscribe"


def test_unreachable_moonraker():
    with pytest.raises(PrinterError, match="cannot talk"):
        MoonrakerClient("http://127.0.0.1:9", timeout=2).info()


def test_reprap_job_runs_on_the_simulator(config):
    config.slicing.gcode_flavor = "reprap"
    result = Slicer(config).slice(calibration_cube(6))
    printer = VirtualP300(config)
    PrinterController(printer, config).stream(result.gcode.splitlines())
    assert printer.filament_mm == pytest.approx(result.analysis.filament_mm)
