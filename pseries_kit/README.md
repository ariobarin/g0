# pseries_kit

Verification and presentation engine for mechanical assemblies: robot arm, actuator, drone, mill or printer. The three engines know no product and no machine by name. Machines are data in `profiles.py`; process checks are plug-ins (`_fdm.py` is the one for layered extrusion).

Needs `cadquery` 2.8, `vtk`, `trimesh`, `numpy`, `scipy`, `numba` (comes with CadQuery), `pillow`, and `ffmpeg` / `ffprobe` on PATH.

```
python pseries_kit/test_kit.py                 # full self-test, writes pseries_kit/test_output/
python pseries_kit/test_kit.py step path       # sections: step, dfm, path, pose, video
```

Scripts that use the parallel functions need `if __name__ == "__main__":`. Windows starts workers by importing the main script.

## 1. Nested STEP with colors and mates

```python
from pseries_kit import export_hierarchical_step

groups = {"01_Frame": {"01a_Plates": [("base_plate", shape, (0.7, 0.7, 0.8), {"source": "MAKE", "process": "CNC"})]},
          "02_Drive": [("motor", shape2, (0.1, 0.1, 0.1), {"source": "BUY", "vendor": "...", "price": 14.90})]}
r = export_hierarchical_step("Actuator", groups, "out/actuator.step", mates=[
    {"type": "concentric", "parts": ["motor", "base_plate"]}])
```

- Names must be unique in the whole tree, because mates refer to them.
- The file is read back with `STEPCAFControl_Reader`. Labels, nesting, colors, solid count, volume and position of every part must match, or the call raises.
- `mates_and_joints.json` and `ASSEMBLY_TREE.md` go next to the STEP file (`sidecar_dir` puts them elsewhere; use it when two STEP files share a folder).
- STEP cannot carry mates, so SolidWorks and Fusion do not import them. The JSON is a catalog for people and scripts.
- Mate types: `coincident`, `concentric`, `distance` (`value_mm`), `slider` (`axis`), `revolute` (`axis`), `gear_ratio` (`ratio`), `belt_tangent`. The first three and `revolute` are measured on the solids; see `mates_not_found_in_geometry` in the result.

## 2. Verification

```python
from pseries_kit import parallel_dfm_check, check_insertion_path, check_build_sequence, parallel_pose_clash_check
from pseries_kit.profiles import FDM

parallel_dfm_check("exports/stl", profile=FDM["P1S"], load_reviews=None, out_json="dfm.json")["summary"]

check_insertion_path(gear, housing, axis_vec=(0, 1, 0), travel_mm=60)     # status: clear | trapped | interferes

parallel_pose_clash_check("cad/machine.py", [("home", {"x": 0}), ("far", {"x": 180})],
                          [(r"^pinion", r"^wheel", 1.0)], builder="build_pose", placer="place_pose")
```

- **DFM.** STLs are judged as oriented in the file. `load_reviews` takes hand reviews of load direction, tied to the geometry by a signature. Results of an FEA are not read: put them into the review's `status` first.
- **Insertion.** The part is in its installed position and `axis_vec` points out. Besides the even steps, a ray scan of the whole travel finds thin lips between them; the exact boolean decides. "Trapped" is for that one direction only, so try other axes before you change a design.
- **Build sequence.** `check_build_sequence(steps)` takes the video manifest and checks each step against everything installed before it. `"path_check": False` marks belts and cables as skipped, not as passed. `"allow_overlap_mm3"` is for modelled threads and press fits.
- **Poses.** Without `placer`, `builder(**pose)` rebuilds the model for every pose, and that is usually most of the time. With `placer`, the parts are built once and `placer(**pose)` returns `{name: cq.Location}` for those that move, or a new shape for those that change form.
- An unreadable STL, a pose that cannot be built, a part without volume and a failed boolean all count as failures.

## 3. Assembly video

```python
from pseries_kit import render_piece_by_piece_video

steps = [{"step_num": 1, "group_name": "02 Drive", "part_label": "Motor", "qty": 1, "source_type": "BUY", "vendor": "...", "price": 14.90,
          "callout": "4× M3×8 into the plate", "insertion_vector": (0, -90, 0), "camera_azimuth": -65, "camera_elevation": 20,
          "parts": [(shape, (0.1, 0.1, 0.1))]}]
render_piece_by_piece_video(steps, "out/build.mp4", "Actuator", "Piece by piece", path_results=check_build_sequence(steps))
```

- `MAKE` steps take `process`, `tags` and `dfm` (a verdict, or the part's result from `parallel_dfm_check`). `PRINT` and `ORDER` are accepted and show as `3D PRINT` and `ORDER`. `badge` replaces the composed text.
- The card never claims a check that was not passed in: without `dfm` it reads `DFM NOT CHECKED`.
- `insertion_vector` runs from the installed position to the start of the flight. One step moves as one body, unless it has `moves`.
- `view_radius` (mm) makes a step a close-up on its own parts, for small parts in a big machine.
- `via` bends the way in: `[(0, 0, 8)]` with `insertion_vector` `(120, 0, 8)` lifts a spool 8 mm and then pulls it off its mandrel. The points are offsets from the installed position, in outward order. Every leg is checked, and the film follows the same line.
- `moves` replaces `parts` when a step is several motions, such as a bracket and then its screws from three sides: `[{"insertion_vector": ..., "parts": [...]}, ...]`. They fly one after the other, and `check_build_sequence` checks each one against everything before it. The step's own `insertion_vector` then only frames the camera.
