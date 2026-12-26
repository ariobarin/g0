"""Printer communication: serial streaming, Moonraker client and a virtual P300.

``PrinterController`` streams G-code to any ``Transport``. Three are provided:

* ``VirtualP300``        - simulator, no hardware needed.
* ``SerialTransport``    - printers that accept G-code on a serial port. Note that an SKR Pico
  running Klipper speaks Klipper's binary protocol on USB, not G-code. Use this transport
  with Marlin firmware or with Klipper's own pseudo-terminal (``~/printer_data/comms/klippy.serial``).
* ``MoonrakerTransport`` - Klipper hosts; ``MoonrakerClient.print_file`` is the normal way to print.
"""

from __future__ import annotations

import base64
import hashlib
import json
import math
import os
import re
import socket
import ssl
import struct
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from collections.abc import Callable, Iterable, Iterator
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Protocol

from .gcode_engine import (CoreXYKinematics, DwellEvent, FanEvent, GCodeInterpreter, HaltEvent,
                           HeatEvent, HomeEvent, Issue, Move, TrapezoidalPlanner, parse_line)
from .machine_config import P300Config


class PrinterError(RuntimeError):
    """The printer reported an error, halted or stopped responding."""


class JobCancelled(RuntimeError):
    """The running job was cancelled."""


@dataclass
class Telemetry:
    time: float  # s since the printer started
    state: str  # standby, heating, homing, printing, error
    x: float
    y: float
    z: float
    motor_a: float  # belt position (mm)
    motor_b: float
    nozzle: float
    nozzle_target: float
    bed: float
    bed_target: float
    fan: float
    filament_mm: float
    speed: float  # toolhead mm/s
    motor_a_rpm: float
    motor_b_rpm: float
    queued_moves: int
    layer: int
    message: str = ""

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


class Transport(Protocol):
    def send(self, line: str) -> list[str]:
        """Send one line, block until it is acknowledged, return the replies."""

    def finish(self) -> None:
        """Block until everything that was sent has been executed."""

    def emergency_stop(self) -> None: ...

    def close(self) -> None: ...


# --------------------------------------------------------------------------- simulator

@dataclass
class ThermalPlant:
    """Lumped RC heater with a first-order sensor lag."""

    power: float  # W at full duty
    capacity: float  # J/K
    resistance: float  # K/W to ambient
    sensor_lag: float  # s
    ambient: float = 25.0
    temperature: float = 25.0
    reading: float = 25.0

    def step(self, duty: float, dt: float, extra_loss: float = 0.0) -> None:
        flow = (self.power * duty - (self.temperature - self.ambient) / self.resistance - extra_loss)
        self.temperature += flow / self.capacity * dt
        self.reading += (self.temperature - self.reading) * (1.0 - math.exp(-dt / self.sensor_lag))


@dataclass
class PID:
    """Positional PID on duty (0..1), derivative on measurement, clamped integral."""

    kp: float
    ki: float
    kd: float
    integral: float = 0.0
    last: float | None = None

    def update(self, target: float, reading: float, dt: float) -> float:
        rate = 0.0 if self.last is None else (reading - self.last) / dt
        self.last = reading
        if target <= 0:
            self.integral = 0.0
            return 0.0
        error = target - reading
        raw = self.kp * error + self.integral - self.kd * rate
        # Integrate only while the output is not saturated in the same direction.
        if 0.0 < raw < 1.0 or (raw >= 1.0 and error < 0) or (raw <= 0.0 and error > 0):
            self.integral = min(max(self.integral + self.ki * error * dt, 0.0), 1.0)
        return min(max(raw, 0.0), 1.0)


class Heater:
    """Plant + PID + the same kind of runaway check as Klipper's [verify_heater]."""

    def __init__(self, name: str, plant: ThermalPlant, pid: PID, limit: float, check_time: float):
        self.name, self.plant, self.pid = name, plant, pid
        self.limit, self.check_time = limit, check_time
        self.target = 0.0
        self.duty = 0.0
        self.broken = False  # fault injection: heater cartridge disconnected
        self._deadline = 0.0
        self._goal = -math.inf

    def set_target(self, target: float, now: float) -> None:
        self.target = target
        self._goal, self._deadline = -math.inf, now

    def step(self, now: float, dt: float, extra_loss: float) -> None:
        self.duty = self.pid.update(self.target, self.plant.reading, dt)
        self.plant.step(0.0 if self.broken else self.duty, dt, extra_loss)
        reading = self.plant.reading
        if reading > self.limit + 15.0:
            raise PrinterError(f"Heater {self.name} above its safe limit: {reading:.0f} C")
        if self.target <= 0 or reading >= self.target - 10.0:
            self._goal, self._deadline = -math.inf, now
        elif reading >= self._goal or self._goal == -math.inf:
            self._goal, self._deadline = reading + 2.0, now + self.check_time
        elif now > self._deadline:
            raise PrinterError(f"Heater {self.name} not heating at expected rate")

    @property
    def settled(self) -> bool:
        return self.target <= 0 or abs(self.plant.reading - self.target) <= 1.0


class VirtualP300:
    """Simulated P300 that accepts G-code line by line and answers like a real printer.

    Runs on simulated time: heating and motion take their physical duration on ``time`` but
    are computed as fast as possible, or paced by ``realtime_factor`` (1.0 = live speed).
    Moves go through the same planner as the analyzer, with a bounded lookahead queue.
    ``send`` blocks while that queue is full, like a real printer withholding its 'ok'.
    """

    QUEUE_HIGH = 128
    QUEUE_LOW = 64
    THERMAL_STEP = 0.1
    HOMING_TIME = {"X": 5.0, "Y": 5.0, "Z": 12.0}

    def __init__(self, config: P300Config | None = None,
                 on_telemetry: Callable[[Telemetry], None] | None = None,
                 telemetry_interval: float = 1.0, realtime_factor: float = 0.0):
        self.config = config or P300Config()
        self.on_telemetry = on_telemetry
        self.telemetry_interval = telemetry_interval
        self.realtime_factor = realtime_factor
        self._stop = threading.Event()
        self._lock = threading.RLock()  # held while a line is being executed
        self._reset()

    def _reset(self) -> None:
        m = self.config.machine
        self.time = 0.0
        self.motion_time = 0.0
        self.error = ""
        self.message = ""
        self.state = "standby"
        self.interpreter = GCodeInterpreter(self.config)
        self.planner = TrapezoidalPlanner(self.config)
        self.kinematics = CoreXYKinematics(self.config)
        # 60 W ceramic hotend and the 220 W, 310 x 310 x 3 mm insulated bed of the BOM
        self.hotend = Heater("extruder", ThermalPlant(60.0, 12.0, 7.5, 0.8),
                             PID(0.05, 0.0035, 0.08), m.nozzle_temp_max, 20.0)
        self.bed = Heater("heater_bed", ThermalPlant(220.0, 1100.0, 0.52, 2.0),
                          PID(0.12, 0.0012, 0.6), m.bed_temp_max, 60.0)
        self.fan = 0.0
        self.position = (0.0, 0.0, 0.0)
        self.filament_mm = 0.0
        self.executed_moves = 0
        self.layer = -1
        self._queue: list[Move | FanEvent | HeatEvent] = []
        self._moves_queued = 0
        self._entry_speed = 0.0
        self._speed = (0.0, 0.0, 0.0)  # toolhead, A, B
        self._flow = 0.0
        self._thermal_debt = 0.0
        self._next_report = 0.0
        self._stop.clear()

    # -- Transport interface

    def send(self, line: str) -> list[str]:
        with self._lock:
            return self._send(line)

    def _send(self, line: str) -> list[str]:
        command = parse_line(line)
        if command is not None and command.name in ("FIRMWARE_RESTART", "M999"):
            self._reset()
            return ["ok"]
        if self.error:
            return [f"!! {self.error}"]
        if command is None:
            return ["ok"]
        try:
            if command.name in ("M105", "M114", "M400"):
                if command.name != "M105":
                    self._drain()
                return [f"ok {self._report(command.name)}".strip()]
            for event in self.interpreter.execute(command):
                self._handle(event)
        except PrinterError as exc:
            self._halt(str(exc))
            return [f"!! {self.error}"]
        return ["ok"]

    def finish(self) -> None:
        with self._lock:
            if self.error:
                raise PrinterError(self.error)
            try:
                self._drain()
            except PrinterError as exc:
                self._halt(str(exc))
                raise
            self.state = "standby"
            self._telemetry(force=True)

    def emergency_stop(self) -> None:
        """Safe to call from any thread; takes effect within one simulation step."""
        self._stop.set()  # makes a line that is being executed fail at its next step
        with self._lock:
            if not self.error:
                self._halt("M112 emergency stop")

    def close(self) -> None:
        pass

    def telemetry(self) -> Telemetry:
        a, b, _, _ = self.kinematics.to_motors(*self.position[:2])
        speed, va, vb = self._speed
        return Telemetry(
            time=self.time, state=self.state, x=self.position[0], y=self.position[1],
            z=self.position[2], motor_a=a, motor_b=b, nozzle=self.hotend.plant.reading,
            nozzle_target=self.hotend.target, bed=self.bed.plant.reading,
            bed_target=self.bed.target, fan=self.fan, filament_mm=self.filament_mm, speed=speed,
            motor_a_rpm=self.kinematics.belt_rpm(va), motor_b_rpm=self.kinematics.belt_rpm(vb),
            queued_moves=self._moves_queued, layer=self.layer, message=self.error or self.message)

    # -- event handling

    def _report(self, name: str) -> str:
        t = self.telemetry()
        if name == "M105":
            return (f"T:{t.nozzle:.1f} /{t.nozzle_target:.1f} B:{t.bed:.1f} /{t.bed_target:.1f}")
        if name == "M114":
            steps = self.kinematics.to_steps(t.motor_a, t.motor_b, t.z)
            return (f"X:{t.x:.3f} Y:{t.y:.3f} Z:{t.z:.3f} E:{self.interpreter.e_position:.3f} "
                    f"Count A:{steps[0]} B:{steps[1]} Z:{steps[2]}")
        return ""

    def _handle(self, event: Any) -> None:
        if isinstance(event, Issue):
            if event.severity == "error":
                raise PrinterError(f"{event.code}: {event.message}")
            self.message = str(event)
        elif isinstance(event, Move):
            self._queue.append(self.planner.prepare(event))
            self._moves_queued += 1
            if self._moves_queued >= self.QUEUE_HIGH:
                self._execute(self._moves_queued - self.QUEUE_LOW)
        elif isinstance(event, FanEvent) or (isinstance(event, HeatEvent) and not event.wait):
            self._queue.append(event)  # takes effect after the moves before it
            if not self._moves_queued:
                self._drain()
        elif isinstance(event, HeatEvent):
            self._drain()
            self._apply(event)
            self._wait_for(self.hotend if event.heater == "extruder" else self.bed)
        elif isinstance(event, DwellEvent):
            self._drain()
            self._advance(event.seconds)
        elif isinstance(event, HomeEvent):
            self._drain()
            self.state = "homing"
            self._advance(sum(self.HOMING_TIME[a] for a in event.axes))
            self.position = event.position
        elif isinstance(event, HaltEvent):
            raise PrinterError(event.reason)

    def _apply(self, event: FanEvent | HeatEvent) -> None:
        if isinstance(event, FanEvent):
            self.fan = event.speed
        else:
            heater = self.hotend if event.heater == "extruder" else self.bed
            heater.set_target(event.target, self.time)

    def _drain(self) -> None:
        self._execute(self._moves_queued)
        self._entry_speed = 0.0
        self._speed = (0.0, 0.0, 0.0)
        self._flow = 0.0

    def _execute(self, count: int) -> None:
        """Plan the whole queue, then run its first ``count`` moves."""
        moves = [item for item in self._queue if isinstance(item, Move)]
        self.planner.plan(moves, self._entry_speed)
        while self._queue and (count or not isinstance(self._queue[0], Move)):
            item = self._queue.pop(0)
            if isinstance(item, Move):
                self._moves_queued -= 1
                count -= 1
                self._run_move(item)
            else:
                self._apply(item)

    def _run_move(self, move: Move) -> None:
        minimum = self.config.machine.min_extrude_temp
        if move.de > 0 and self.hotend.plant.reading < minimum:
            raise PrinterError(f"Extrude below minimum temp ({self.hotend.plant.reading:.0f} C)")
        self.state = "printing"
        self.layer = move.layer
        average = move.distance / move.duration
        rx, ry, _, re_ = move.ratios
        self._speed = ((average, (rx + ry) * average, (rx - ry) * average) if move.kinematic
                       else (0.0, 0.0, 0.0))
        self._flow = max(re_, 0.0) * average * self.config.machine.filament_area
        slices = max(1, math.ceil(move.duration / self.THERMAL_STEP))
        for k in range(1, slices + 1):
            f = self._travelled(move, move.duration * k / slices) / move.distance
            self._advance(move.duration / slices)
            self.position = tuple(s + (e - s) * f for s, e in zip(move.start, move.end))
        self.position = move.end
        self.filament_mm += move.de
        self.motion_time += move.duration
        self.executed_moves += 1
        self._entry_speed = move.v_end

    @staticmethod
    def _travelled(move: Move, t: float) -> float:
        """Distance covered t seconds into a planned move."""
        a = move.a_limit
        t_up, t_down = (move.v_cruise - move.v_start) / a, (move.v_cruise - move.v_end) / a
        if t < t_up:
            return move.v_start * t + 0.5 * a * t * t
        left = max(move.duration - t, 0.0)
        if left < t_down:
            return move.distance - move.v_end * left - 0.5 * a * left * left
        return (move.v_cruise ** 2 - move.v_start ** 2) / (2 * a) + move.v_cruise * (t - t_up)

    def _wait_for(self, heater: Heater) -> None:
        self.state = "heating"
        steady = 0.0
        while steady < 3.0:
            self._advance(self.THERMAL_STEP)
            steady = steady + self.THERMAL_STEP if heater.settled else 0.0

    def _advance(self, dt: float) -> None:
        """Let simulated time pass, stepping the heaters at a fixed rate."""
        self._thermal_debt += dt
        while self._thermal_debt >= self.THERMAL_STEP:
            self._thermal_debt -= self.THERMAL_STEP
            self._thermal_tick(self.THERMAL_STEP)
            if self.realtime_factor > 0:
                self._stop.wait(self.THERMAL_STEP / self.realtime_factor)

    def _thermal_tick(self, dt: float) -> None:
        if self._stop.is_set():
            raise PrinterError("M112 emergency stop")
        self.time += dt
        rise = max(self.hotend.plant.temperature - 25.0, 0.0)
        # Melting filament: mass flow (g/s) x 2 J/(g K); the part fan cools the block a little.
        density = self.config.slicing.filament_density / 1000.0
        loss = self._flow * density * 2.0 * rise + 0.01 * self.fan * rise
        self.hotend.step(self.time, dt, loss)
        self.bed.step(self.time, dt, 0.0)
        self._telemetry()

    def _telemetry(self, force: bool = False) -> None:
        if self.on_telemetry and (force or self.time >= self._next_report):
            self._next_report = self.time + self.telemetry_interval
            self.on_telemetry(self.telemetry())

    def _halt(self, reason: str) -> None:
        """Heaters off, queue dropped, everything refused until FIRMWARE_RESTART."""
        self.error = reason
        self.state = "error"
        self._queue.clear()
        self._moves_queued = 0
        self._speed = (0.0, 0.0, 0.0)
        self._flow = self.fan = 0.0
        for heater in (self.hotend, self.bed):
            heater.target = heater.duty = 0.0
        if self.on_telemetry:
            self.on_telemetry(self.telemetry())


# --------------------------------------------------------------------------- serial

class SerialTransport:
    """Ping-pong G-code streaming over a serial port, with optional checksums and resend."""

    def __init__(self, port: str, baudrate: int = 250000, timeout: float = 600.0,
                 checksums: bool = True, connection: Any = None):
        if connection is None:
            try:
                import serial  # optional dependency
            except ImportError as exc:
                raise PrinterError("Serial streaming needs the optional 'pyserial' package "
                                   "(pip install pyserial).") from exc
            try:
                connection = serial.Serial(port, baudrate, timeout=1.0, write_timeout=10.0)
            except serial.SerialException as exc:
                raise PrinterError(f"cannot open {port}: {exc}") from exc
            time.sleep(2.0)  # many boards reset when the port opens
            connection.reset_input_buffer()
        self.connection = connection
        self.timeout = timeout
        self.checksums = checksums
        self._line = 0
        self._write_lock = threading.Lock()
        if checksums:
            self._exchange("M110 N0", 0)

    @staticmethod
    def frame(line: str, number: int) -> str:
        body = f"N{number} {line}"
        checksum = 0
        for byte in body.encode("ascii", "replace"):
            checksum ^= byte
        return f"{body}*{checksum}"

    def send(self, line: str) -> list[str]:
        line = line.partition(";")[0].strip()
        if not line:
            return []
        self._line += 1
        return self._exchange(line, self._line)

    def _exchange(self, line: str, number: int) -> list[str]:
        text = self.frame(line, number) if self.checksums else line
        replies: list[str] = []
        for _ in range(5):
            self._write(text)
            if not self._await_ok(replies, number):
                return replies
        raise PrinterError(f"line was rejected 5 times: {line}")

    def _await_ok(self, replies: list[str], number: int) -> bool:
        """Read until 'ok'. Returns True when this line has to be sent again."""
        resend = False
        deadline = time.monotonic() + self.timeout
        while time.monotonic() < deadline:
            reply = self.connection.readline().decode("ascii", "replace").strip()
            if not reply:
                continue
            replies.append(reply)
            lower = reply.lower()
            deadline = time.monotonic() + self.timeout  # 'busy' and temperature lines count
            if lower.startswith("ok"):
                return resend
            if lower.startswith(("resend", "rs")):
                match = re.search(r"\d+", lower)
                if match and int(match.group()) != number:
                    raise PrinterError(f"printer lost lines before N{number}: {reply}")
                resend = True
            elif lower.startswith("!!") or (lower.startswith("error")
                                            and not re.search("checksum|line number", lower)):
                raise PrinterError(reply)
        raise PrinterError(f"no reply from the printer within {self.timeout:g} s")

    def _write(self, text: str) -> None:
        with self._write_lock:
            self.connection.write((text + "\n").encode("ascii", "replace"))
            self.connection.flush()

    def finish(self) -> None:
        self.send("M400")

    def emergency_stop(self) -> None:
        self._write("M112")  # sent out of band: no line number, no waiting

    def close(self) -> None:
        self.connection.close()


# --------------------------------------------------------------------------- Moonraker

class MoonrakerClient:
    """Moonraker REST client plus a small WebSocket subscription (standard library only)."""

    def __init__(self, url: str, api_key: str | None = None, timeout: float = 10.0):
        self.url = url.rstrip("/")
        if not self.url.startswith(("http://", "https://")):
            self.url = "http://" + self.url
        self.api_key = api_key
        self.timeout = timeout

    def request(self, method: str, path: str, params: dict[str, Any] | None = None,
                body: bytes | None = None, content_type: str | None = None,
                timeout: float | None = None) -> Any:
        url = self.url + path
        if params:
            url += "?" + urllib.parse.urlencode(params)
        if method == "POST" and body is None:
            body = b""
        request = urllib.request.Request(url, data=body, method=method)
        if content_type:
            request.add_header("Content-Type", content_type)
        if self.api_key:
            request.add_header("X-Api-Key", self.api_key)
        try:
            with urllib.request.urlopen(request, timeout=timeout or self.timeout) as response:
                payload = json.loads(response.read() or b"{}")
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")
            try:
                detail = json.loads(detail)["error"]["message"]
            except (ValueError, KeyError, TypeError):
                pass
            raise PrinterError(f"Moonraker {exc.code}: {detail}") from exc
        except (OSError, ValueError) as exc:
            raise PrinterError(f"cannot talk to Moonraker at {self.url}: {exc}") from exc
        return payload.get("result", payload)

    def info(self) -> dict[str, Any]:
        return self.request("GET", "/printer/info")

    def gcode(self, script: str, timeout: float = 1800.0) -> Any:
        """Run G-code; returns once Klipper has finished it."""
        return self.request("POST", "/printer/gcode/script", {"script": script}, timeout=timeout)

    def query(self, *objects: str) -> dict[str, Any]:
        path = "/printer/objects/query?" + "&".join(urllib.parse.quote(o) for o in objects)
        return self.request("GET", path)["status"]

    def upload(self, path: str | Path, start: bool = False) -> dict[str, Any]:
        path = Path(path)
        filename = re.sub(r'[\r\n"]', "_", path.name)
        boundary = uuid.uuid4().hex
        parts = [f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n{value}\r\n'
                 for key, value in (("root", "gcodes"), ("print", str(start).lower()))]
        head = "".join(parts) + (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; '
                                 f'filename="{filename}"\r\n'
                                 "Content-Type: application/octet-stream\r\n\r\n")
        body = head.encode() + path.read_bytes() + f"\r\n--{boundary}--\r\n".encode()
        return self.request("POST", "/server/files/upload", body=body, timeout=120.0,
                            content_type=f"multipart/form-data; boundary={boundary}")

    def print_file(self, path: str | Path) -> dict[str, Any]:
        """Upload a G-code file and start printing it."""
        return self.upload(path, start=True)

    def pause(self) -> Any:
        return self.request("POST", "/printer/print/pause", timeout=120.0)

    def resume(self) -> Any:
        return self.request("POST", "/printer/print/resume", timeout=120.0)

    def cancel(self) -> Any:
        return self.request("POST", "/printer/print/cancel", timeout=120.0)

    def emergency_stop(self) -> Any:
        return self.request("POST", "/printer/emergency_stop")

    def subscribe(self, objects: dict[str, list[str] | None]) -> Iterator[dict[str, Any]]:
        """Yield status updates for printer objects until the generator is closed."""
        headers = {"X-Api-Key": self.api_key} if self.api_key else {}
        ws = WebSocket(self.url.replace("http", "ws", 1) + "/websocket", headers, self.timeout)
        try:
            ws.send(json.dumps({"jsonrpc": "2.0", "method": "printer.objects.subscribe",
                                "params": {"objects": objects}, "id": 1}))
            while True:
                text = ws.receive()
                if text is None:
                    return
                message = json.loads(text)
                if message.get("id") == 1:
                    if "error" in message:
                        raise PrinterError(message["error"].get("message", "subscription failed"))
                    yield message["result"]["status"]
                elif message.get("method") == "notify_status_update":
                    yield message["params"][0]
        finally:
            ws.close()


class WebSocket:
    """Minimal RFC 6455 text client."""

    def __init__(self, url: str, headers: dict[str, str] | None = None, timeout: float = 10.0):
        parts = urllib.parse.urlsplit(url)
        secure = parts.scheme == "wss"
        port = parts.port or (443 if secure else 80)
        try:
            self._socket = socket.create_connection((parts.hostname, port), timeout)
            if secure:
                self._socket = ssl.create_default_context().wrap_socket(
                    self._socket, server_hostname=parts.hostname)
        except OSError as exc:
            raise PrinterError(f"cannot connect to {url}: {exc}") from exc
        key = base64.b64encode(os.urandom(16)).decode()
        lines = [f"GET {parts.path or '/'} HTTP/1.1", f"Host: {parts.hostname}:{port}",
                 "Upgrade: websocket", "Connection: Upgrade", f"Sec-WebSocket-Key: {key}",
                 "Sec-WebSocket-Version: 13", *(f"{k}: {v}" for k, v in (headers or {}).items())]
        self._socket.sendall(("\r\n".join(lines) + "\r\n\r\n").encode())
        self._stream = self._socket.makefile("rb")
        status = self._stream.readline().decode("latin-1")
        fields = {}
        while (line := self._stream.readline().strip()):
            name, _, value = line.decode("latin-1").partition(":")
            fields[name.lower()] = value.strip()
        digest = hashlib.sha1((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest()
        if " 101 " not in status or fields.get("sec-websocket-accept") != base64.b64encode(
                digest).decode():
            self.close()
            raise PrinterError(f"WebSocket handshake refused: {status.strip()}")
        self._socket.settimeout(None)

    def send(self, text: str) -> None:
        self._frame(0x1, text.encode())

    def _frame(self, opcode: int, data: bytes) -> None:
        size = len(data)
        if size < 126:
            head = struct.pack("!BB", 0x80 | opcode, 0x80 | size)
        elif size < 65536:
            head = struct.pack("!BBH", 0x80 | opcode, 0x80 | 126, size)
        else:
            head = struct.pack("!BBQ", 0x80 | opcode, 0x80 | 127, size)
        mask = os.urandom(4)
        self._socket.sendall(head + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def _read(self, size: int) -> bytes:
        data = self._stream.read(size)
        if len(data) < size:
            raise PrinterError("WebSocket connection was lost")
        return data

    def receive(self) -> str | None:
        """Next text message, or None once the server has closed the connection."""
        message = b""
        while True:
            first, second = self._read(2)
            size = second & 0x7F
            if size == 126:
                size = struct.unpack("!H", self._read(2))[0]
            elif size == 127:
                size = struct.unpack("!Q", self._read(8))[0]
            data = self._read(size)
            opcode = first & 0x0F
            if opcode == 0x8:
                return None
            if opcode == 0x9:
                self._frame(0xA, data)
            elif opcode in (0x0, 0x1, 0x2):
                message += data
                if first & 0x80:
                    return message.decode("utf-8")

    def close(self) -> None:
        self._socket.close()


class MoonrakerTransport:
    """Line-by-line streaming through Moonraker. Fine for console use and short scripts;
    print real jobs with ``MoonrakerClient.print_file``, which Klipper reads locally."""

    def __init__(self, client: MoonrakerClient):
        self.client = client

    def send(self, line: str) -> list[str]:
        line = line.partition(";")[0].strip()
        if line:
            self.client.gcode(line)
        return ["ok"]

    def finish(self) -> None:
        self.client.gcode("M400")

    def emergency_stop(self) -> None:
        self.client.emergency_stop()

    def close(self) -> None:
        pass


# --------------------------------------------------------------------------- job control

@dataclass
class JobProgress:
    line: int
    total: int
    layer: int

    @property
    def fraction(self) -> float:
        return self.line / self.total if self.total else 1.0


class PrinterController:
    """Streams a job to a transport with pause, resume, cancel and emergency stop.

    ``stream`` blocks the calling thread; the other methods may be called from any thread.
    """

    PARK_LIFT = 5.0  # mm

    def __init__(self, transport: Transport, config: P300Config | None = None):
        self.transport = transport
        self.config = config or P300Config()
        self.state = "idle"  # idle, printing, paused, complete, cancelled, error
        self._run = threading.Event()
        self._run.set()
        self._cancel = threading.Event()
        self._estop = threading.Event()

    def stream_file(self, path: str | Path,
                    on_progress: Callable[[JobProgress], None] | None = None) -> None:
        self.stream(Path(path).read_text(encoding="utf-8", errors="replace").splitlines(),
                    on_progress)

    def stream(self, lines: Iterable[str],
               on_progress: Callable[[JobProgress], None] | None = None) -> None:
        """Send every line, waiting for each acknowledgement. Raises on any printer error."""
        lines = list(lines)
        self._run.set()
        self._cancel.clear()
        self._estop.clear()
        # Follows the modal state so that a pause can restore it exactly.
        modal = GCodeInterpreter(self.config, require_homing=False)
        self.state = "printing"
        try:
            for number, line in enumerate(lines, 1):
                if not self._run.is_set():
                    self._hold(modal)
                self._check()
                command = parse_line(line, number)
                if command is not None:
                    self._send(line)
                    for _ in modal.execute(command):
                        pass
                if on_progress:
                    on_progress(JobProgress(number, len(lines), modal.layer))
            self.transport.finish()
            self._check()
        except JobCancelled:
            self.state = "cancelled"
            for line in ("M104 S0", "M140 S0", "M107"):
                self._send(line)
            self.transport.finish()  # the heaters go off after the moves already queued
            raise
        except Exception:
            self.state = "error"
            raise
        self.state = "complete"

    def _check(self) -> None:
        if self._estop.is_set():
            raise PrinterError("emergency stop")
        if self._cancel.is_set():
            raise JobCancelled("job cancelled")

    def _send(self, line: str) -> None:
        for reply in self.transport.send(line):
            if reply.startswith("!!"):
                raise PrinterError(reply[2:].strip())

    def _hold(self, modal: GCodeInterpreter) -> None:
        """Retract and lift, wait for resume, then restore position and modal state."""
        s = self.config.slicing
        z = modal.position[2]
        lift = max(min(self.PARK_LIFT, self.config.machine.bed_z - z), 0.0)
        parked = {"x", "y", "z"} <= modal.homed
        hot = modal.targets["extruder"] >= self.config.machine.min_extrude_temp and modal.waited_hot
        retract = s.retraction_length if hot else 0.0
        # Relative Z, so this is right whatever G92 offset is active.
        if parked:
            for line in ("G21", "G91", "M83"):
                self._send(line)
            if retract:
                self._send(f"G1 E-{retract:g} F{s.retraction_speed * 60:g}")
            self._send(f"G1 Z{lift:.3f} F600")
        self.transport.finish()
        self.state = "paused"
        self._run.wait()
        self._check()
        if parked:
            self._send(f"G1 Z-{lift:.3f} F600")
            if retract:
                self._send(f"G1 E{retract:g} F{s.retraction_speed * 60:g}")
            self._send("G90" if modal.absolute else "G91")
            self._send("G21" if modal.scale == 1.0 else "G20")
            self._send("M82" if modal.e_absolute else "M83")
            self._send(f"G92 E{modal.e_position / modal.scale:.5f}")
            self._send(f"G1 F{modal.feedrate * 60 / modal.scale:.3f}")
        self.state = "printing"

    def pause(self) -> None:
        self._run.clear()

    def resume(self) -> None:
        self._run.set()

    def cancel(self) -> None:
        self._cancel.set()
        self._run.set()

    def emergency_stop(self) -> None:
        self._estop.set()
        self.transport.emergency_stop()
        self._run.set()
