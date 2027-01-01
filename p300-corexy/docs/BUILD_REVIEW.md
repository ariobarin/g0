# G0-300 build review

**Hold purchase of affected parts, fabrication of the full machine, and power-on.** This branch is a virtual prototype. Use it for review and isolated fit coupons. The linked v1.0 STEP files and public Studio predate these revisions. No printer was assembled, powered, heat-soaked or electrically certified during this review.

## Release decisions

| Decision | Evidence still required |
|---|---|
| Procure | Verify exact drive dimensions, hotend and spring stack, switch pinout, insulation, crimps, PSU, switchgear and protection. The Pro list remains a $787.09 subtotal. No complete wired or safety-qualified price exists. Eco is a separate $301.42 concept before extras and fails its cost cap. |
| Fabricate | Resolve the local tensioner stress result below. Test printed M2 threads, magnet contacts, lever, bed tab and yoke clamp relaxation. Complete the backplate harness installation path, fastened covers, cable anchors and pivoting carrier. |
| Mechanically commission | Demonstrate unloaded full travel, first contact at each stop, bed retention without power, probe pickup and release, and cable retention with real components. Confirm stop repeatability, dock alignment and wire fatigue before powered motion. |
| Energize | **Blocked.** A qualified reviewer must validate mains isolation, touch protection and bonding, fuse coordination, cooling under covers, load margin, and independent heater interruption on the actual hardware. A green software run cannot release this gate. |

## Blocking calculations

The hardware linter reads [metrics](../analysis/results/metrics.json), the BOM, specifications and wiring. Its [report](../lint/lint_report.json) is deliberately separate from software CI. The following findings block release even when the nominal analysis scripts pass.

| Gate | Reproduction | Required evidence |
|---|---|---|
| Bed stuck on | Insulated constant 220 W predicts 123.78 °C. The insulated copper-PTC model predicts 103.61 °C. The latter is 6.39 °C below even the low end of a 115 ±5 °C disc. A shorted switch can leave normal current flowing. | Validate independent interruption against measured cap, plate and hotspot temperatures and thermal lag. A cool plate average cannot bound a local fault. |
| Disc breaking capacity | ELE-08 has an AC listing. W22 interrupts about 0.1 A in a 24 V DC control circuit including an inductive coil. | Verify the exact DC rating, suppression, relay contact rating and welded-contact fault response. Verify socket pinout against the delivered part. |
| Hotend fault | 60 W at 24 V is 2.5 A. A shorted HE output can draw this continuously without reaching the 7.5 A branch rating. | Design and validate independent heater disconnection. Firmware shutdown alone cannot open a shorted switch. |
| Cold demand | If 220 W is the hot bed rating, the copper model gives 286.92 W cold, 356.92 W with nozzle and logic, 386.92 W with motors. The nominal 320 W is conditional. | Measure cold resistance, verify simultaneous demand including PWM overlap and ambient derating, and qualify PSU and wiring. Staging reduces startup overlap only. |
| Front tensioner | Solid, clamped, 45 N per span. At 0.5 mm element size the creep factor is 1.50 over 2.5 mm and 1.28 over 1.5 mm. The latter peak factor is 2.87. Targets are 1.38 and 3.0. | Resolve the notch stress with mesh and material evidence. Verify tight shaft, bearing freedom, hot creep and retention on the actual printed part. Loose-shaft and partial-infill cases fail. |

### Front idler contact

The [contact check](../analysis/check_idler_contact.py) reproduces the tensioner hold above. Each unloaded front stack has a 0.15 mm nearest gap at the upper and lower pad and zero gap at both middle spacer faces. The simplified wheels omit inner-race detail. These are CAD distances, not measured running clearance or a shim prescription. The clamped calculation joins the arms with an idealized shaft and race stack that ends at the pad faces. A previous version incorrectly added plastic outside the lower pad. It does not solve the preload that closes the gaps.

Both shaft nuts now touch the pocket roof. The lower arm ends 0.60 mm short of the nut's forward edge. A 0.01 mm section into the roof gives 29.54 mm² of projected bearing area per nut, compared with 32.52 mm² for a full hex seat around the 5.4 mm hole. Confirm seating, bearing pressure and pull-through resistance on prints before specifying a torque.

On the left block the largest cross-layer compression outside the load and support patches is 5.0816 MPa at XYZ (−184.75, −212.65, 460.75) mm, near the upper pad. The 1.5 mm averaging result governs the hold. Do not increase pad diameter without checking for contact with the rotating flange.

Before revising that joint, measure the actual inner-race projection, contact diameter, flange runout, spacer and printed pad separation. Require a continuous inner-race clamp path, independent free wheel rotation, no flange rub through a full revolution and belt centres at Z 446 and 456 mm. Test retention and creep under sustained load at the intended operating temperature on an isolated fixture. Recheck local creep ≥1.38 and peak ≥3.0 with the measured interface. No torque, service life or shim thickness has been qualified.

## Changes checked against the original PR

The starting revision was `8ca1eb9`. Independent mechanical, manufacturing, assembly, controls, electrical, thermal, harness, systems and visual reviewers and three first-time or skeptical readers examined the work. Findings were checked against the source and geometry before changes. Fresh reviewers caught additional drive, tensioner, probe, motion and load issues. No independent physical sign-off was obtained.

- **Drives and joints.** The nominal 42.3 mm motor was represented as 42.0 mm. The revised belt planes use drive centres at X ±188.6, Y 198.5. Nominal frame gaps are 0.25 and 0.35 mm. Verify manufacturing tolerances. The front motor screws have only 0.3 mm nominal bottom clearance. The X carriage still hits its intended bumper. The backplate has local idler relief.
- **Tensioners.** The original screw could enter the locknut by only 2 mm at the slack end. The installed nuts, nose pockets, sloped recess and travel limits now give at least 1.2 mm beyond the rear of the pocket and 0.2 mm blind-end clearance. Both shaft nuts now seat at the pocket roof, 0.20 mm above their earlier position. Check actual screw length. Leave the loops loose and untrimmed until the clamp and stress checks pass.
- **Z and extrusion.** The former Ø4.7 mm yoke holes could not follow the full ±1.10 mm nut travel with the shanks centred. Ø5.4 mm holes allow 0.1 mm nominal radial reserve. The spring lever previously overlapped the M3 shank by 6.90 mm³ at 8°. The slot now clears the sampled travel. Verify actual spring solid height and pinch force. The 5.6 mm bed tab neck around a 5 mm insert can leave only 0.3 mm per side. Qualify a coupon before relying on it.
- **Probe.** The switch has front clearance holes, rear M2 tap pilots and modeled socket screws. Outer pins enter individual pockets. The design assumes the unused centre pin can be shortened to 0.8 mm. Verify pin preparation, tab contacts, thread retention and actual lever travel before accepting the part. The model has 0.5 mm nominal screw-tip clearance to the dock. See the [Omron D2F drawing, pages 3–4](https://omronfs.omron.com/en_US/ecb/products/pdf/en-d2f.pdf).
- **Homing.** The original cold move could drive the bed against the bottom after motor release. A cold home now requires a one-call measured downward clearance, with a 5 mm reserve above the 15 mm relative move. No slicer may supply the measurement. Y homing seeks X first to avoid the pickup lane. A separate query and check guards XY seeks and purge. Open wiring can mimic a docked probe. Check this physically and verify the actual firmware version against [Klipper homing override](https://github.com/Klipper3d/klipper/blob/master/klippy/extras/homing_override.py) and [macro execution order](https://www.klipper3d.org/Command_Templates.html).
- **Electrical.** W06 polarity and two-pin terminal follow the [SKR Pico drawing](https://github.com/bigtreetech/SKR-Pico/blob/master/Hardware/BTT%20SKR%20Pico%20V1.0-PIN.pdf). Verify actual markings and polarity. W23 shows both coil branches. W24 uses the socket lead. Shared crimps require manufacturer approval. The wired [cut plan](../cad/exports/wired/cut_plan.csv) includes 12 individual W05 earth blanks and 60 mm nominal allowance. Check the real path and voltage drop before cutting. The solid mains sleeve needs documented suitability and at least 10 mm inside each cover. Decorative braid provides no credited insulation. Check the actual selector setting while isolated, fault clearing, fuse curves and interrupt ratings against the [LRS-350 specifications](https://www.meanwell.com/Upload/PDF/LRS-350/LRS-350-SPEC.PDF).
- **Motion.** The [flex report](../cad/exports/wired/flex_travel.json) covers 93,912 integer XY positions through Y311 and 301 bed heights. The minimum estimated tube gap is 23.18 mm and minimum tube radius is 52.98 mm. Sampling a fixed point along the PTFE path previously exposed a roughly 30 mm jump over a 1 mm drag. The revised maximum sampled step is 1.17 mm rounded up. The docked-probe grid and separate attached-probe CAD poses cannot prove continuous physical clearance. Gravity, heat, dynamic cable flex, insulation damage and fatigue remain untested.

## Results on the reviewed exports

- Full assembly 19/19, gantry and toolhead 115/115, frame and Z checks passed. The wired STEP re-imported 624 solids in 42 subassemblies. All 160 mate references resolved.
- The nominal wiring test checked 832 candidate pairs at a 0.02 mm³ threshold. The travel test checked 88 relative-motion candidates. Neither reported a modeled wiring collision.
- The 58 print files gave 23 passes and 35 warnings, with no failed geometry checks or stale load reviews. The wired backplate is a concept in the STEP. The stock STL lacks its lead passages.
- 248 G0-300 and 106 G0-180 software tests passed. Local Edge checks exercised dragging, visibility, cover removal, trace mode, reset, closeups and mobile layout.
- The hardware gate reported **five P0 failures and 27 P1 findings**. The 27 nominal structural and 11 nominal thermal checks do not close the five release blockers. The Eco budget check failed both price targets.

## Reproduce from p300-corexy

Use the repository Python environment with CAD and analysis dependencies. Regenerate exports before reading the checks. The two reviewed variants have 521 and 624 solids. Neither STEP includes manufacturing tolerances by default.

```sh
python cad/assembly.py --export
python cad/assembly.py --wired
python cad/verify_build.py
python cad/verify_frame_z.py
python cad/verify_xy_toolhead.py
python cad/assembly.py --verify
node software/explorer/travel.mjs cad/exports/wired/flex_travel.json
python software/explorer/build_explorer.py
python analysis/thermal_power.py
python analysis/fea_structural.py
python docs/dfm_check.py --strict
python -m pytest software/tests
python bom/verify_bom.py
python bom/verify_budget_300.py
python lint_hardware.py --no-color
python analysis/check_idler_contact.py
```

The budget, hardware and idler contact checks are expected to return nonzero until their findings are resolved. Run each independently. Review the individual [print warnings](dfm_metrics.json) and [hardware findings](../lint/lint_report.json). The automated checks do not replace inspection or qualification.
