import base64
import json
import re

import numpy as np
import pytest

from p300_studio.cli import main
from p300_studio.gcode_engine import GCodeAnalyzer
from p300_studio.machine_config import P300Config
from p300_studio.sample_models import write_samples
from p300_studio.web_preview import KINDS, build_html, classify, write_preview


def payload(html):
    text = re.search(r'<script id="data" type="application/json">(.*?)</script>', html, re.S)[1]
    return json.loads(text)


def test_preview_contains_the_whole_toolpath(cube, tmp_path):
    gcode = cube.save(tmp_path / "cube.gcode")
    html = write_preview(gcode).read_text(encoding="utf-8")
    assert not re.search(r"(src|href)=|https?://|@import", html)  # self-contained
    data = payload(html)
    assert data["name"] == "cube.gcode" and data["ok"] is True
    assert len(data["layers"]) == 100
    x = np.frombuffer(base64.b64decode(data["x"]), "<f4")
    t = np.frombuffer(base64.b64decode(data["t"]), "<f4")
    kind = np.frombuffer(base64.b64decode(data["kind"]), "u1")
    assert len(x) == len(t) == len(kind) == data["layers"][-1]["end"]
    assert np.count_nonzero(kind != 255) == len(cube.analysis.moves)
    assert t.sum() == pytest.approx(cube.analysis.motion_time, rel=1e-4)
    assert set(kind) == {0, 1, 2, 3, 4, 5, 6, 255}  # every move type occurs in the cube
    ends = [layer["end"] for layer in data["layers"]]
    assert ends == sorted(ends) and data["layers"][0]["start"] == 0
    assert dict(data["stats"])["Part size"] == "20.0 × 20.0 × 20.0 mm"


@pytest.mark.parametrize("role, kind", [
    ("Outer wall", 0), ("External perimeter", 0), ("WALL-OUTER", 0), ("Inner wall", 1),
    ("Perimeter", 1), ("WALL-INNER", 1), ("Sparse infill", 2), ("FILL", 2), ("Internal infill", 2),
    ("Internal solid infill", 3), ("Solid infill", 3), ("Top surface", 4), ("Top solid infill", 4),
    ("Bottom surface", 4), ("SKIN", 4), ("Skirt", 5), ("Purge", 5), ("Travel", 6), ("", 1)])
def test_roles_of_common_slicers(role, kind):
    assert classify(role) == kind, KINDS[kind][0]


def test_preview_of_foreign_gcode_escapes_text():
    gcode = "G28\nM109 S200\nM83\nG1 Z0.2 F600\nG1 X100 Y100\nG1 X120 E1\nG1 Z0.4\nG1 X100 E1\nBAD_</script>\n"
    analysis = GCodeAnalyzer().analyze(gcode)
    html = build_html(analysis, P300Config(), "</script><b>x")
    data = payload(html)
    assert data["name"] == "</script><b>x" and len(data["layers"]) == 2
    assert html.count("</script>") == 2


def test_preview_needs_printed_layers():
    with pytest.raises(ValueError, match="no printed layers"):
        build_html(GCodeAnalyzer().analyze("G28\n"), P300Config())


def test_cli_round_trip(tmp_path, capsys):
    stl = write_samples(tmp_path)["calibration_cube"]
    config = tmp_path / "fast.yaml"
    assert main(["config", str(config), "--layer-height", "0.3", "--infill", "20"]) == 0
    assert main(["slice", str(stl), "-c", str(config), "--infill-pattern", "grid", "--walls", "2",
                 "--scale", "0.5", "--preview"]) == 0
    gcode = stl.with_suffix(".gcode")
    text = gcode.read_text()
    assert "; sparse_infill = grid 20%" in text and "; wall_loops = 2" in text
    assert "; layer_height = 0.3" in text
    assert (tmp_path / "calibration_cube_preview.html").stat().st_size > 20000
    assert main(["analyze", str(gcode)]) == 0
    assert "PASS" in capsys.readouterr().out
    assert main(["simulate", str(gcode)]) == 0
    assert "Simulated print finished" in capsys.readouterr().out
    assert main(["preview", str(gcode), "-o", str(tmp_path / "x.html")]) == 0
    assert (tmp_path / "x.html").exists()


def test_cli_reports_problems(tmp_path, capsys):
    bad = tmp_path / "bad.gcode"
    bad.write_text("G28\nG1 X400 F600\n")
    assert main(["analyze", str(bad)]) == 1
    assert "OUT_OF_BOUNDS" in capsys.readouterr().out
    assert main(["send", str(bad), "--moonraker", "http://127.0.0.1:9"]) == 1  # never contacted
    assert "Not sent" in capsys.readouterr().out
    assert main(["simulate", str(bad)]) == 2
    assert main(["slice", str(tmp_path / "missing.stl")]) == 2
    assert main(["demo", "-o", str(tmp_path), "--nozzle-temp", "400"]) == 2
    assert "exceeds" in capsys.readouterr().err
