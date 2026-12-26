# P300 CoreXY — Rev 3.0 Master Engineering Change Order (ECO)

Consolidated & justified action plan reconciling all 4 Wave 1 Specialist Audits:
- `PRINCIPAL_ME_AUDIT.md` (16 P0s)
- `DFM_AUDIT.md` (17/45 STL FAILs + 4 metal-machining eliminations)
- `FASTENER_AND_ASSEMBLY_AUDIT.md` (5 P0s)
- `ELECTRICAL_SAFETY_AUDIT.md` (10 P0s)

## 1. Reconciled Engineering Decisions (Resolving All Cross-Audit Conflicts)

| Conflict | Decision for Rev 3.0 | Justification |
|---|---|---|
| X-beam: `399 mm` notched (Principal ME) vs `359 mm` square-cut (DFM §6) | **Square-cut `359 mm` X-beam + off-the-shelf `350 mm` MGN12H rail** | Eliminates BOTH milling the aluminum extrusion core AND abrasive-wheel cutting a hardened steel rail. Fill empty `xy_joint` pocket behind beam end; verify stiffness & modal frequencies in `fea_structural.py`. |
| Heated bed screws: `Ø7×1.7 mm` spot-face (Principal ME) vs no PCB machining (DFM §6) | **Straight `Ø4.0 mm` holes + ultra-low-head `M3×25` (≤ 0.9 mm head, ISO 14580 / low-profile) + `Ø8 mm` punch-outs in magnetic sheet** | Zero drill-press risk on a live 3 mm heater PCB (`1.3 mm` remaining aluminum is unsafe near heater traces), preserves `+0.19 mm` thermal expansion clearance at 100 °C, zero PEI sheet bulge. |
| Front tensioner nut: `4.0 mm` DIN 934 (Fastener) vs `5.2 mm` nyloc pocket (Principal ME) vs through-bolt (DFM) | **Flat-printing R3 C-clevis (`-X/+X` down) with `5.2 mm` DIN 985 nyloc pocket AND ≥ `4.0 mm` solid wall carrying belt load in compression/shear along continuous XY loops** | Continuous XY loops carry 90 N belt load (zero Z-layer peel), real `5.0 mm` nyloc fits cleanly, `≥ 0.6 mm` tension-screw-to-idler-shaft clearance at full travel, zero supports. |
| MOSFET mount location: rear-right (Electrical) vs crossmember front `X=41..149` (Principal ME) | **Use Principal ME `mosfet_mount` at `(95, 52)` on crossmember front + cable-tie slots** | Clears bed frame by `21.2 mm` and SKR Pico by `18.2 mm`; sync `electronics/harness.py` to `(95, 47, 52)`. |
| Earth bonding screws: `M5×10` vs `M5×6` | **`22× M5×6` SHCS + `22× M5` serrated star washers on bare-metal scraped slots** | `M5×10` reaches `8.6 mm` into a `6.0 mm` slot and bottoms out without clamping; `M5×6` clamps solidly. |
| 3010 heatsink fan screws: `M3×16` vs `M2.5×16` self-tapping | **`M2.5×16` self-tapping into `Ø2.1 mm` pilot** | Clean single spec synced across CAD, BOM, and Manual. |
| Bed thermal cut-off rating: `130 °C` vs `115 °C` | **`115 °C` KSD301/thermal fuse clamped to bed underside** | Stuck 220 W bed asymptotes at `92–124 °C`, so `130 °C` would never trip; `115 °C` trips reliably while staying safely above `100 °C` ABS target. |

## 2. Work Package Split (Disjoint Ownership for Parallel Rev 3.0 Execution)

### Package A — `cad/params.py`, `cad/frame.py`, `cad/z_stage.py`
1. **Spool holder (`P0-8`):** Move Bambu spool holder to `Y=100, Z=115`, braced to both right-rear column (`Z=65, 173`) and right bottom beam (`Y=4, 60`) → raises first sway mode `14.5 → 24.3 Hz`, ends at `Z=181` (11 mm clear below bed cable anchor).
2. **Electrical safety CAD parts (`Electrical P0-1,2,3,5,6,7,9`):**
   - `psu_terminal_cover.stl`: touch-safe shroud over LRS-350-24 terminals 1–3 with internal mains-vs-24V barrier wall.
   - `iec_inlet_mount.stl`: fully enclosed touch-safe rear/front box over live C14 spade lugs with cable exit slot.
   - `mosfet_mount.stl`: crossmember-front mount (`X=41..149`, slotted for `54×43` & `62.8×37.8` boards, cable-tie slots).
   - `mcu_fan_bracket.stl`: relocated/reshaped with `0.0 mm³` overlap against real BTT SKR Pico motor sockets + 45° fan flare.
   - `bed_cable_clamp.stl` (on rear-right column `Z=192..228` + bed spine anchor) & `umbilical_mast_clamp.stl` (rear frame top strain relief).
3. **Frame & Z-stage DFM + Mechanical fixes (`DFM §4.5,4.6`, `P0-10,11,14`, `Fastener P0-1`):**
   - `corner_bracket_lower/upper`: 45° gusset underside cuts (eliminates `18.6 mm` mid-air whisker).
   - `electronics_tray`: move/stop vent-blocking rib; PSU `M4×8` + `0.8 mm` washer (`2.2 mm` entry ≤ `3.0 mm`).
   - `foot_tpu`: 45° cone on counterbore + `M5×10` seat (`7.0 mm` deep).
   - `z_stage.py`: **stacked dual `608ZZ`** per leadscrew (`Z=24..38`, pocket top `Z=40`) + `8×12×0.5 mm` inner-race shims (respecting SKF `Ø12 mm` max abutment) + collar at `Z=38.5..45.5`.
   - `bed_yoke_front` (L/R) & `bed_yoke_rear`: **bolted LM8LUU bearing cap** (eliminates `11 MPa` across-layer clamp failure!), flat-roofed nut slot (zero mid-air starts!), rear 45° bar-flange web + 3 mm window rib, `Ø4.7 mm` Z-nut float holes (`±1.10 mm`, WC `1.05`) + 3× printed `nut_float_ring.stl`.
   - `bed_corner_tab`: widen insert neck from `5.6 → 8.0 mm` (`≥ 1.8 mm` wall around M3 insert).
   - Heated bed: straight `Ø4.0 mm` holes with ultra-low-head `M3×25` (≤ 0.9 mm head) — zero PCB spot-facing.

### Package B — `cad/hw_lib.py`, `cad/xy_gantry.py`, `cad/toolhead.py`, `cad/assembly.py`
1. **Real fastener heads (`P0-14`):** `8.5×5.0 mm` M5 SHCS & `5.7×1.65 mm` M3 BHCS modeled everywhere.
2. **Zero-mill X-axis (`DFM §6`):** Square-cut `359 mm` X-beam (`X_BEAM_LEN = 359.0`) + stock `350 mm` MGN12H rail (`X_RAIL_LEN = 350.0`), zero end-notching!
3. **Split `xy_joint` L/R (`P0-15`, `DFM §4.1`):** Split at `Z=441.0` into `xy_joint` + `xy_joint_plate` (bolted via 2× M3×12 + 2× M5×40 + 2× Ø4 dowels, washers grown cleanly from lower plate, zero mid-air starts, solid pocket end-fill for 359 mm beam!).
4. **CoreXY belt tension path (`P0-2,3`, `DFM §4.3,4.4`):**
   - `front_tensioner_block` L/R: flat-printing (`-X/+X` down) R3 clevis, continuous XY filament loops, `5.2 mm` nyloc pocket + ≥ `4.0 mm` thick solid load wall, `0.6 mm` tension-screw clearance to idler shaft.
   - `front_idler_mount` L/R: widened inboard ear `≥ 16 mm` + 45° root gusset (`FoS > 3.0` peak, `> 1.6` creep across layers!) + `M5×8` frame bolts + mating groove key.
   - Model all **6× idler spacers** (`4× 10.0 mm`, `2× 1.5 mm`, Ø8×Ø5.1).
5. **4-bolt A/B NEMA 17 motor mounts (`P0-4,5`, `DFM §4.2`):** Motor A at `Z=393.8..433.8`, tongue under X beam (`0.70 mm` clear), 4× `M3×8` button heads, flat top-down print face or 45° sloped cradle wall minimizing overhang, creep FoS `≥ 1.85`.
6. **Toolhead & Authentic HGX-Lite (`P0-1,7`, `DFM §4.7–4.10`, `Fastener P0-4`, `Electrical P0-6`):**
   - Redraw HGX-Lite gearbox around published `17.0 mm` drive gear pitch diameter + `Ø3 mm` shafts / `MR63ZZ` bearings, keeping filament `(0,0)`, deck `Z=494.3`, `EXTR_SCREWS`, cowl magnets, blower mount.
   - Rotate NEMA 14 ears to `64°` (both ears clear of gear bay with Ø8.4 M3 insert bosses); thumbscrew pilot wall `≥ 1.6 mm`; `+X` down pose for `toolhead_extruder_body`, `-X` down pose for `toolhead_tension_lever` (`≥ 2.0 mm` ear).
   - Hotend: `2× M3×8` button heads (eliminates `14 mm³` clash); 3010 fan: `Ø2.1` pilot for `M2.5×16` self-tapping.
   - `toolhead_backplate`: 45° wedges under belt blocks, 45° blower arm chamfer, 45° diamond louvres, remove `Z=36` mid-air starts, add umbilical strain-relief tie post.
   - `toolhead_part_duct`: 45° peaked roof + wall-rooted splitter; `klicky_dock`: 45° fork flares; `klicky_probe_body`: 45° wing chamfers; `klicky_toolhead_mount`: `≥ 0.8 mm` magnet skin.
7. **Master export & verification:** Re-export all STEPs + STLs + renders; verify `0 clashes` in all 12 poses with real heads, `0 FAIL` in `dfm_check.py --strict`!

### Package C — `analysis/`, `bom/`, `electronics/`, `software/`, `docs/ASSEMBLY_MANUAL.md`
1. **Orthotropic FDM FEA (`analysis/`):** Add explicit orthotropic (`σ_XY` vs `σ_Z` interlayer tension vs compression + sustained creep for ASA/PETG @ 4 walls / 0.20 mm) checks for all structural printed parts; re-solve `359 mm` square-cut X-beam + `350 mm` rail + bottom-braced spool (`24.3 Hz`); separate normal print-load deflection (`≤ 0.05 mm` PASS) from 15 N crash-load survival FoS (PASS).
2. **BOM & component specs (`bom/`):** Add all P0/P1 items (15 packs M5 T-nuts, 22× M5×6 + serrated washers, M4×8 + 0.8 mm washers, M3×8 BHCS, ultra-low-head M3×25, M3×45, M2.5×5, M2.5×16, M2×10, 6× `8×12×0.5` shims, 6× idler spacers, `2× 400 + 1× 350 mm` MGN12H, `115 °C` bed cut-off, longer 14 AWG bed wire).
3. **Firmware & Slicer (`software/`):** `screw_thread: CCW-M3`, `[verify_heater heater_bed] check_gain_time: 120`, `max_accel: 4300` across all 5 files, re-run all `192+` `pytest` tests!
4. **Electronics & Manual (`electronics/`, `docs/`):** Sync `harness.py` / `WIRE_SCHEDULE.csv` / `wiring_diagram.svg/png` (`115 °C` cut-off, MOSFET `(95, 47, 52)`, 22× M5×6 bare-metal earth points, strain-relief routed bed wire), fix assembly order in `ASSEMBLY_MANUAL.md` & update per-part print/support table.

## 3. Hard Release Gate (Must Pass Before Audit Wave 2)
- `dfm_check.py --strict`: **0 FAIL, 0 STALE**
- `lint_hardware.py`: **100% PASS (exit 0)**
- `verify_frame_z.py`, `verify_xy_toolhead.py`, `assembly.py --verify`: **0 clashes across all 12 poses with real fastener heads**
- `analysis/*.py`: **0 failing checks in `metrics.json`**
- `bom/verify_bom.py` & `bom/verify_budget_300.py` & `pytest`: **100% PASS**
