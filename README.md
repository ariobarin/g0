# G0: Open Parametric 3D Printers

> **G0-300 build hold. Keep the machine unpowered.** The heater fault analysis, mains protection and mechanical fit checks still have open findings. See the [build review](p300-corexy/docs/BUILD_REVIEW.md) before buying, printing or assembling. Published v1.0 files predate this revision.

**Two open-source 3D printers (`G0-300` and `G0-180`). Every bracket, gear bay, wiring schematic, and Klipper config is generated deterministically from Python.**

![G0-300 and G0-180 rendered in one scene at the same scale](docs/media/p-series-same-scale.webp)

<p align="center"><sub>G0-300 (300 × 300 × 300 mm CoreXY) and G0-180 (180 × 180 × 180 mm cantilever), rendered in one orthographic scene at true relative scale from the CAD in this repository.</sub></p>

<p align="center">
  <b><a href="https://g0.ariobarin.com">Interactive 3D Studio (g0.ariobarin.com)</a></b> ·
  <b><a href="https://github.com/ariobarin/g0/releases/tag/v1.0">STEP Assemblies &amp; Build Films (v1.0)</a></b> ·
  <b><a href="https://github.com/ariobarin/agentic-mechatronics">Verification Toolchain (mechkit)</a></b>
</p>

**G0** is a two-printer open hardware family engineered from scratch in CadQuery Python. **G0-300** (`p300-corexy/`) is a 300 × 300 × 300 mm open-frame CoreXY with a belted triple-leadscrew Z stage and 9.576:1 geared direct drive. **G0-180** (`p180-mini/`) is a 180 × 180 × 180 mm desktop Klipper machine built from four aluminum extrusions and 16 printed designs for $321 in components. Zero external STLs or STEPs were imported; every solid, fastener, earth bond, and motion envelope is verified in code across FEA, orthotropic FDM manufacturability, 12-pose collision sweeps, and 3D insertion-path checks.

> **Prototype status.** G0-300 procurement, fabrication and power-on remain on hold. Both machines require physical validation. See the [incoming caliper check](#measure-before-you-print).

---

## Overview

| | **G0-300** (`p300-corexy`) | **G0-180** (`p180-mini`) |
|---|---|---|
| **Build volume** | 300 × 300 × 300 mm | 180 × 180 × 180 mm |
| **Architecture** | CoreXY, 2020 frame, MGN12H linear rails | Cantilever bed-slinger, four 2040 extrusions, MGN12H rails |
| **Z axis** | 3 × TR8×2 self-locking leadscrews, single motor + closed belt | Single TR8×2 self-locking leadscrew, soft Z top stop |
| **Extruder & hotend** | Open-bay HGX-Lite (9.576:1) + TZ-V6 60 W (290 °C) | HGX-Lite direct drive + TZ-V6 60 W (285 °C) |
| **Heated bed** | 100 °C textured PEI on 120 °C magnetic base (220 W) | 100 °C textured PEI (90 °C sustained), direct 24 V |
| **Firmware limits** | Klipper · 300 mm/s · 4,300 mm/s² (modeled) | Klipper · 300 mm/s · 3,300 mm/s² (modeled) |
| **Printed parts** | 58 designs (including 2 alignment jigs) | 16 designs |
| **Modeled parts (solids)** | 521 (521), 624 with wiring | 367 (389) |
| **Component BOM** | **$787.09** (open frame) | **$320.94** ($338.19 with Pi Zero 2 W) |
| **Full documentation** | [p300-corexy/README.md](p300-corexy/README.md) | [p180-mini/README.md](p180-mini/README.md) |

*Component pricing recorded December 25–26, 2026, excluding shipping, tax, filament, and G0-300 enclosure panels/Klipper host. A low-cost parts-only BOM variant (`G0-300 Eco`, $301.42, concept BOM) is documented in [BUDGET_OPTIONS.md](p300-corexy/bom/BUDGET_OPTIONS.md).*

---

## Inside the Machines

| **G0-300** | **G0-180** |
|:---:|:---:|
| [![G0-300 exploded into five subsystems](p300-corexy/docs/images/full_exploded.webp)](p300-corexy/README.md) | [![G0-180 exploded](p180-mini/docs/images/p180_exploded.webp)](p180-mini/README.md) |
| 521 mechanical parts on this branch. The v1.0 preview shows 517 | 367 modeled parts on four square-cut 2040 aluminum extrusions |
| [![G0-300 toolhead cutaway](p300-corexy/docs/images/toolhead_cutaway_side.webp)](p300-corexy/cad/toolhead.py) | [![G0-180 toolhead](p180-mini/docs/images/p180_toolhead_detail.webp)](p180-mini/cad/toolhead.py) |
| Sectioned 9.576:1 open-bay HGX-Lite gear drive & TZ-V6 hotend | Compact direct-drive carriage with 3 printed parts |
| [![G0-300 wiring diagram](docs/media/p300_wiring.webp)](p300-corexy/electronics/WIRING_AND_ELECTRONICS.md) | [![G0-180 wiring diagram](docs/media/p180_wiring.webp)](p180-mini/electronics/WIRING_AND_ELECTRONICS.md) |
| Code-generated schematic ([Python](p300-corexy/electronics/generate_wiring_diagram.py) · [SVG](p300-corexy/electronics/wiring_diagram.svg)) | Code-generated schematic ([Python](p180-mini/electronics/generate_wiring_diagram.py) · [SVG](p180-mini/electronics/wiring_diagram.svg)) |

### Piece-by-Piece Assembly & Films

Every rigid component enters along its true physical installation vector, swept against all previously installed parts to verify zero insertion collisions. Flexible parts (belts, PTFE tubing, wiring) are explicitly excluded from rigid path sweeps.

| **G0-300: Live Assembly Preview** | **G0-180: Live Assembly Preview** |
|:---:|:---:|
| [![G0-300 animated assembly preview](docs/media/readme_p300_assembly.webp)](https://github.com/ariobarin/g0/releases/download/v1.0/P300_Assembly_PieceByPiece.mp4) | [![G0-180 animated assembly preview](docs/media/readme_p180_assembly.webp)](https://github.com/ariobarin/g0/releases/download/v1.0/P180_Assembly_PieceByPiece.mp4) |
| [Full 32-step build film (2:21 · 1080p MP4)](https://github.com/ariobarin/g0/releases/download/v1.0/P300_Assembly_PieceByPiece.mp4) | [Full 23-step build film (1:45 · 1080p MP4)](https://github.com/ariobarin/g0/releases/download/v1.0/P180_Assembly_PieceByPiece.mp4) |

- **[G0 Launch Film (32 s · 1080p 60 fps)](https://github.com/ariobarin/g0/releases/download/v1.0/G0_X_Launch_Film.mp4)**: Beat-synced 128 BPM launch trailer for G0-300 and G0-180.
- **[Studio Product Reel (37 s · 1080p 60 fps)](https://github.com/ariobarin/g0/releases/download/v1.0/PSeries_Launch_Trailer.mp4)**: Clean daylight studio overview of both machines.
- **[One-Shot Mechanical Fly-Through (66 s · 1080p)](https://github.com/ariobarin/g0/releases/download/v1.0/G0_Engineering_Flythrough.mp4)**: Continuous single-camera flight inside G0-300 covering free leadscrew tops, CoreXY belt planes, 90° capstan clamp, thermal bed expansion, and shielded mains barrier.

---

## Reproducible From Python

![Toolhead backplate rendered next to the Python CadQuery lines that generate its 45-degree diamond louvers, teardrop bolt pockets, and 90-degree GT2 belt teeth](docs/media/readme_p300_backplate_hero.png)

![Four printed parts on the build plate: toolhead backplate, extruder body, bed yoke cap, belt tensioner](docs/media/printed-parts-from-python.webp)

Every geometry feature (45° support-free diamond louvers, teardrop horizontal bores, 90° capstan belt labyrinths, floating nut pockets, and mains terminal barriers) is generated deterministically in Python ([`frame.py`](p300-corexy/cad/frame.py), [`z_stage.py`](p300-corexy/cad/z_stage.py), [`xy_gantry.py`](p300-corexy/cad/xy_gantry.py), [`toolhead.py`](p300-corexy/cad/toolhead.py), and [`p180-mini/cad/`](p180-mini/cad)). For example, the support-free diamond exhaust vents on `toolhead_backplate` come straight from [`toolhead.py`](p300-corexy/cad/toolhead.py):

```python
for z in (466.8, 473.6, 480.4):  # exhaust louvers: 45 deg roofs require zero support
    d = 2.9
    cuts += [PY([(u - d, z), (u, z - d), (u + d, z), (u, z + d)], 5, 30) for u in (-6.4, 0, 6.4)]
    cuts += [PX([(w - d, z), (w, z - d), (w + d, z), (w, z + d)], -30, 30) for w in (-0.6, 5.8)]
```

Reproduce every STL from scratch and confirm zero external geometry imports:

```bash
python tools/rebuild_stls.py
```

```text
Part modules that read a geometry file: 0
p300-corexy: 58 parts built from Python, 58 STL files in the repository, largest volume difference 0.000000%, 0 mismatches
p180-mini: 16 parts built from Python, 16 STL files in the repository, largest volume difference 0.000000%, 0 mismatches
PASS
```

---

## Mechanical Engineering Details & Revision History

Both printers went through multi-wave mechanical, electrical, fastener, and DFM reviews. Every real defect caught along the way was fixed in CAD and regression-checked in `pseries_kit/` (the internal verification modules also extracted into the standalone [`mechkit`](https://github.com/ariobarin/agentic-mechatronics) CLI):

| Subsystem | Engineering decision & audit fix |
|---|---|
| **Open-bay extruder (`toolhead_extruder_body`)** | An early enclosed housing passed 584 static checks with zero blocking failures yet physically trapped the 37T gear with no assembly path. Redesigned with an open rear gear bay and low-profile button-head fasteners; gears, pins, and bearings now clear with `0.0000 mm³` swept interference. |
| **Triple-screw Z plane (`z_stage.py`)** | Three `TR8×2` self-locking screws provide three-point vertical bed support with **free top ends**, `±1.10 mm` radial nut float, and slotted upper rod clamps so rolled-screw runout never fights the three hardened Ø8 mm smooth rods. |
| **Compression bed yoke (`bed_yoke_cap`)** | An initial split-clamp LM8LUU holder pulled FDM plastic across layer lines (modeled FoS `0.73`). Replaced with a 4-screw solid compression V-block loading along the strong XY plane (modeled FoS **`3.74`**). |
| **Clamped belt tensioner (`front_tensioner_block`)** | Thickened from a thin 1.4 mm nut pocket to a 4 mm housing where the tightened M5×40 idler bolt acts as a structural compression strut tying top and bottom clevis arms together (creep FoS **`1.45`** clamped vs. `0.81` loose. Local sensitivity drops below target even when clamped). |
| **Braced spool mount** | Side-mounting a 1.25 kg spool to one vertical 2020 column resonated at `14.5 Hz`; adding a diagonal brace into the bottom beam raised first structural resonance to **`24.3 Hz`** on firm feet (`24.5 Hz` empty; `12.0 Hz` rigid-body rock on soft TPU feet). |
| **Shielded mains & DC thermal safety** | Corrected PSU terminal pitch (`10.8 mm → 9.5 mm`), left terminal #4 empty beside the UL 94 V-0 filament barrier wall, fixed a reversed controller `POWER` schematic polarity, and replaced direct AC-rated thermal discs with a 115 °C disc driving a 24 V DC relay coil (G0-300) and a DC-rated 5 A cut-off (G0-180). |

*Attribution: [ProtoXtruder](https://github.com/nhchiu/VoronMods/tree/main/Extruders/ProtoXtruder) (GPLv3) served as a dimension reference for the HGX-Lite gear kit; G0's extruder parts are modeled independently in CadQuery Python and no ProtoXtruder files or code are included.*

<details>
<summary><b>Full revision trail &amp; raw independent engineering audit reports</b></summary>

- **G0-300 Wave 1:** [Mechanical](p300-corexy/docs/PRINCIPAL_ME_AUDIT.md) · [Electrical](p300-corexy/docs/ELECTRICAL_SAFETY_AUDIT.md) · [Fasteners](p300-corexy/docs/FASTENER_AND_ASSEMBLY_AUDIT.md) · [DFM](p300-corexy/docs/DFM_AUDIT.md)
- **G0-300 Change Order:** [REV3_ECO.md](p300-corexy/docs/REV3_ECO.md)
- **G0-300 Wave 2:** [Mechanical](p300-corexy/docs/AUDIT_WAVE2_MECH.md) · [Mechatronics](p300-corexy/docs/AUDIT_WAVE2_MECHATRONICS.md)
- **G0-300 Wave 3:** [Mechanical](p300-corexy/docs/AUDIT_WAVE3_MECHANICAL.md) · [Electrical](p300-corexy/docs/AUDIT_WAVE3_ELECTRICAL.md) · [Toolhead](p300-corexy/docs/AUDIT_WAVE3_TOOLHEAD.md) · [Software](p300-corexy/docs/AUDIT_WAVE3_SOFTWARE.md)
- **G0-180:** [Audit Wave 1](p180-mini/docs/P180_INDEPENDENT_AUDIT.md) · [Audit Wave 2](p180-mini/docs/P180_AUDIT_WAVE2.md)

</details>

### Coupled Thermal FEM & Part-Cooling CFD

Two coupled physics studies solved directly on the G0-300 CAD geometry in this repository.

![G0-300 heated bed: plate temperature map, heat-up curves, and thermal bow with locked and sliding corners](p300-corexy/analysis/results/g0_300_thermo_bed.webp)

**Heated bed** ([`thermo_bed_fem.py`](p300-corexy/analysis/thermo_bed_fem.py) · [metrics](p300-corexy/analysis/results/bed_thermo_metrics.json)): 3D transient finite-volume conduction coupled to a von Kármán plate finite-element model of the 310 × 310 × 3 mm 6061-T6 plate at 220 W (supersedes the earlier 1D lumped estimate in `ENGINEERING_ANALYSIS.md`).

- **Heat-up:** The plate center reaches 100 °C (within 0.5 K) in `6:43 min` starting from a 45 °C enclosure, or `8:29 min` from 22 °C with the same enclosure losses. In an open 22 °C room it reaches `93.6 °C` after 10 minutes.
- **Hold power:** `131 W` enclosed, `179 W` open. With the center at 100 °C in the open room, the corners run `8.2 K` cooler.
- **Mounting:** The Ø4.0 mm corner holes let the plate slide `0.30 mm` of their `0.50 mm` radial clearance. Thermal bow is `0.73 µm` at steady hold and `3.9 µm` worst case. M3 screws without that clearance would reach `873 MPa` elastic bending stress, above the `640 MPa` yield of class 8.8.
- **Model scope:** Isolates thermal bow (gravity adds `53 µm` sag, zeroed by bed mesh) under standard `h = 10 W/m²K` free-convection boundary conditions; peak energy balance error is `0.20%`.

![G0-300 part-cooling duct: air speed for the Rev 3.1 3 degree baseline exit and a 60 degree lip, with a lip angle sweep](p300-corexy/analysis/results/g0_300_duct_cfd.webp)

**Part-cooling duct** ([`duct_cfd_lbm.py`](p300-corexy/analysis/duct_cfd_lbm.py) · [metrics](p300-corexy/analysis/results/duct_cfd_metrics.json)): 2D Navier-Stokes by lattice Boltzmann on the Rev 3.1 CAD section through the nozzle axis (25 runs, Mach ≤ `0.148`, `0.6%` RMS error against the Ghia lid-driven cavity benchmark at Re 1,000), which motivated the CAD v2 duct redesign.

- **Rev 3.1 baseline duct:** The 3° exit turns `44%` of the jet up along the heater sock.
- **60° lip study & CAD v2 redesign:** A steeper exit eliminates single-jet sock updraft (`0%`) while raising print-zone air speed `+10%` at equal blower pressure and `+27%` at equal flow. In CAD v2 (`toolhead_part_duct.stl`), the dual mouths were relocated to `18.8 mm` at `45°` with `14–23°` downward aim (`100%` direct print-zone ray-cast, `2.03 mm` sock clearance).
- **Model scope:** Single-jet 2D slice at `10 m/s` nominal exit velocity; because dual ducts converge at 65° in 3D, validate physical PLA bridging before adopting the 60° lip.

Run the solver scripts first to generate local field files before re-plotting the figures.

---

## Engineering Trade-Offs & Commissioning Notes

- **G0-300 part cooling duct:** The baseline 3° exit handles ASA/PETG cleanly; 2D CFD characterizes a 60° lip candidate for steep PLA bridging, queued for physical print testing.
- **G0-300 belt lock:** Each belt end wraps 90° through five printed GT2 teeth, combining positive tooth engagement with wrap friction; pull-test on printed ASA during first-article build.
- **G0-300 bed clamp creep:** Modeled creep factor is `0.94` at full bolt preload; re-torque after the first 10 print hours.
- **G0-180 dynamics & thermal balance:** Input shaper is tuned to `3,300 mm/s²` for the 34 Hz Y bed (cantilever sway sits near `17.6–11.1 Hz` over Z travel); open-air convection self-limits the 86 W heater under a stuck-on fault while the 117 °C DC cut-off trips on covered faults. Never operate unattended.
- **Safety & materials:** Structural FEA uses published orthotropic ASA/ABS material properties. DIY FDM parts printed in UL 94 V-0 filament are not UL-listed assemblies; use a branded UL-listed IEC inlet and inspect all mains wiring before power-on.

---

## Measure Before You Print

Clone hardware varies across vendors. Measure purchased parts with calipers before slicing:

**G0-300** ([complete QC table](p300-corexy/docs/ASSEMBLY_MANUAL.md#caliper-qc-gate))
- [ ] HGX-Lite gears meshed over both 3 mm pins: `21.66 mm ± 0.10 mm` (verify before printing extruder housing, motor plate, or lever)
- [ ] TZ-V6 hotend top mounting bores: M2.5, `3.5 mm` deep, `15.0 mm` center-to-center
- [ ] MGN12**H** carriages: `20 × 20 mm` hole pattern, `13.0 mm` height, matched across all three rails
- [ ] 2020 extrusions (`20.0 mm` width, `6.0 mm` slot), heated bed (`240 × 240 mm` holes, Ø8 mm copper keepout), and MOSFET hole pattern (`54 × 43` or `62.8 × 37.8 mm`)

**G0-180** ([complete arrival check](p180-mini/docs/ASSEMBLY_MANUAL.md#step-0-check-what-arrived))
- [ ] HGX-Lite body mounting hole spacing (unpublished by vendors; `toolhead_plate` depends on it)
- [ ] Lead screw pitch: 10 turns must move the nut exactly **`20 mm`** (`TR8×2`; an `80 mm` `TR8×8` screw will back-drive when unpowered)
- [ ] 2040 aluminum bars (`305 / 305 / 310 / 200 mm`, square within `0.05 mm`), bed (`170 × 170 mm` holes, `5.0 mm` thick, `6–7 Ω`), and blind-hole screw stickout
- [ ] Mains inlet: fully insulated spade receptacles verified inside `mains_cover` **unplugged**

---

## Run & Verify Locally

Requires Python 3.12+ (tested on Windows 11 and Raspberry Pi 5 ARM64 Linux / Python 3.13). Run commands from the repository root:

```bash
git clone https://github.com/ariobarin/g0
cd g0
python3 -m venv .venv
source .venv/bin/activate         # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

| Verification | Command |
|---|---|
| Shift-left firmware, wiring, BOM & link preflight | `python tools/preflight_check.py` |
| Rebuild & diff all 74 STLs from Python | `python tools/rebuild_stls.py` (or `python build.py`) |
| Firmware & slicer test suites (247 + 106 tests) | `python -m pytest p300-corexy/software/tests` · `python -m pytest p180-mini/software/tests` |
| BOM & cost checks | `python p300-corexy/bom/verify_bom.py` · `python p180-mini/bom/verify_bom.py` |
| Export full CAD & hierarchical STEP | `python p300-corexy/cad/assembly.py` · `python p180-mini/cad/assembly.py --all` |
| Structural FEA | `python p300-corexy/analysis/fea_structural.py` · `python p180-mini/analysis/fea_p180.py` |
| G0-300 bed thermal FEM (about 35 min) & duct CFD | `python p300-corexy/analysis/thermo_bed_fem.py` · `python p300-corexy/analysis/duct_cfd_lbm.py` |
| Strict DFM & hardware linter | `python p300-corexy/docs/dfm_check.py --strict` · `python p300-corexy/lint_hardware.py` |
| G0-180 geometry & mate verification | `python p180-mini/cad/verify_p180.py` |

*Full STEP assemblies live on the [v1.0 GitHub Release](https://github.com/ariobarin/g0/releases/tag/v1.0) to keep git clones fast. Export them with `assembly.py` or download them into each printer's `cad/exports/` directory before running STEP-dependent checks.*

## Repository Layout

```text
p300-corexy/     G0-300 (CAD, 58 STLs, BOM, FEA, wiring, Klipper, p300_studio slicer, docs)
p180-mini/       G0-180 (CAD, 16 STLs, BOM, FEA, wiring, Klipper, docs)
pseries_kit/     Shared geometric verification modules (DFM, clashes, build-order sweeps, STEP)
tools/           Deterministic STL rebuilder and family renderer
```

**Review only.** [G0-300 build holds](p300-corexy/docs/BUILD_REVIEW.md) · **[G0-300 Assembly Manual](p300-corexy/docs/ASSEMBLY_MANUAL.md)** · **[G0-180 Assembly Manual](p180-mini/docs/ASSEMBLY_MANUAL.md)**

## Credits & License

Built on [Klipper](https://github.com/Klipper3d/klipper), [CadQuery](https://github.com/CadQuery/cadquery), the Voron Klicky probe concept, and [ProtoXtruder](https://github.com/nhchiu/VoronMods/tree/main/Extruders/ProtoXtruder) HGX-Lite geometry documentation.

Released under the **[MIT License](LICENSE)** (no warranty, including mains electrical safety).
