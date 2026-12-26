# How the P300 is verified

Several specialist agents design the P300 in parallel. Three rules keep their work consistent: every dimension has one home, every agent owns separate files, and scripts decide whether the result is acceptable. This page describes those rules, what the scripts prove and what they cannot prove.

Live status is in [TRACEABILITY_MATRIX.md](TRACEABILITY_MATRIX.md). Numbers on this page describe the method, not the current state.

## 1. One home for every number

| Source | Holds |
|---|---|
| `cad/params.py` | Machine geometry: frame, travel, belt planes, pulleys, clearances |
| `bom/component_specs.json` | Data of bought parts: motor torque, screw heads, wire ratings, hotend flow |

Drift starts when an agent copies a number. The copy is right on the day it is made and wrong after the next change. So CAD, analysis and simulation read these two files. Firmware, slicer profile and wiring tables need their own copies, and the linter compares those with the source.

## 2. Separate work, separate files

| Specialist | Question it answers |
|---|---|
| CAD | Does it fit and move? |
| Orthotropic FEA | Does each printed part hold, along and across its layers, now and after creep? |
| Electrical safety | Can a person touch mains? Does a stuck-on bed shut off? |
| Fasteners | Does every screw clamp before it bottoms out, and is it on the BOM? |
| DFM | Does every part print without material starting in mid-air? |
| Software | Does the G-code respect the limits of this machine? |

Each specialist writes only to its own files. Audits often disagree, so an engineering change order (`docs/REV3_ECO.md`) settles each conflict once, gives the reason and assigns the work.

The verification harness follows the same rule. It reads the whole project, and in `--fast` mode writes only inside `verify/`.

## 3. Gates

| Gate | What it does | Cost |
|---|---|---|
| `lint_hardware.py` | About 570 rules over CAD, STL, STEP, BOM, wiring, firmware and FEA (464 when Rev 3.0 work began) | 7 s |
| `docs/dfm_check.py` | Slices every STL into 0.2 mm layers and measures islands, bridges, cantilevers and thin walls | minutes |
| `cad/assembly.py --verify` | Intersects exact OpenCASCADE solids, every pair of parts, in 12 machine poses | minutes |
| `verify/kinematic_envelope_sim.py` | Belt length, PTFE bend, motor direction, and G-code replayed against motor, board and hotend limits | 7 to 13 s |
| `analysis/*.py` | Structure, motion, heat and tolerance stacks | minutes |
| `software` tests | 193 tests, warnings are errors | 23 s in 6 shards |

`verify_all.py` runs them in parallel and exits 0 only when every gate passes. A reviewer then does not need to measure clearances or count screws. Their time goes to load paths, physics and whether the assumptions are right.

### Rules for evidence

- **Old evidence is not evidence.** If an input is newer than the report, or its hash differs, the requirement is PENDING. The old value is shown but does not count.
- **Missing is not passing.** An absent file, a deleted rule, a skipped test or a crashed script cannot give PASS.
- **Recompute, do not trust.** The matrix compares values with limits itself and ignores a stored `pass: true` that contradicts them.
- **Two methods where it matters.** The PTFE bend comes from the CAD curve and from an elastic rod model. Printability comes from the slicer check and from the linter.

### Checks that are checked

A gate that cannot fail proves nothing.

- `traceability_matrix.py --selftest` damages the evidence in memory, one item at a time (a clash, a weak bolt, a deleted rule, a skipped test), and requires PASS to turn into FAIL. Checks that already fail cannot be tested this way and are listed as skipped.
- The belt simulation moves one pulley by 0.2 mm and requires the length check to notice.
- `lint_hardware.py --selftest` and `dfm_check.py --selftest` measure shapes with known answers.

This does not cover every linter rule. Most of them have no mutation test yet.

## 4. Burn-down, Rev 1 to Rev 3.0

1. **Rev 1** was the first complete design.
2. **Rev 2** fixed what its own checks found. Its results are kept in `analysis/results/metrics_rev2.json`.
3. **Audit Wave 1** looked at Rev 2 with fresh eyes. It reported 16 P0 mechanical defects, 5 P0 fastener defects, 10 P0 electrical defects, and 17 of 45 STL files that would not print properly. Rev 2 had passed its own gates, so the gates were incomplete too.
4. **Rev 3.0** fixes the defects and turns the findings into rules, so the same defect cannot return unseen.
5. **Release gate.** Audit Wave 2 starts only when every gate passes. It must be independent: the auditors did not write the design or the gates.

The loop is: find a defect, fix it, add the rule that would have caught it, run everything again.

## 5. What this does not prove

- **Models are not hardware.** Material strength, creep, friction and torque curves come from datasheets and literature. No P300 has been built or measured.
- **The simulator does not model** belt stretch, resonance, missed steps from collisions, or heat build-up in the motors.
- **Shared inputs share errors.** If `component_specs.json` has a wrong value, every gate agrees on the wrong answer. Only a datasheet check or a calliper finds that.
- **Passing gates do not replace an electrician.** The mains wiring needs an inspection and an earth continuity test before first power.

## Run it

```
python verify/verify_all.py            # fast gates, about 25 s, writes only inside verify/
python verify/verify_all.py --full     # adds DFM, FEA and exact collisions, about 17 min on 8 cores
python verify/traceability_matrix.py --selftest
```

`--full` also rewrites the reports in `cad/exports/` and `analysis/results/`. Run it only when nobody else is editing `cad/`, `docs/` or `analysis/`.
