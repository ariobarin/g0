# P180_Mini: assembly tree

`P180_Mini_Full_Assembly.step`: 21 subassemblies, 367 parts, 389 solids, 4405.5 cm³.

```text
P180_Mini
├─ 01_Base_And_Tower/  (27 parts)
│  ├─ 01a_2040_Extrusions/  (9 parts)
│  │  ├─ extrusion_y_beam  [BUY · bom: FRM-01 · cut_mm: 305.0]
│  │  ├─ extrusion_x_spine  [BUY · bom: FRM-01 · cut_mm: 200.0]
│  │  ├─ extrusion_z_tower  [BUY · bom: FRM-01 · cut_mm: 310.0]
│  │  ├─ corner_bracket_front_low  [BUY · bom: FRM-03]
│  │  ├─ corner_bracket_front_high  [BUY · bom: FRM-03]
│  │  ├─ corner_bracket_rear_low  [BUY · bom: FRM-03]
│  │  ├─ corner_bracket_rear_high  [BUY · bom: FRM-03]
│  │  ├─ corner_bracket_tower  [BUY · bom: FRM-03]
│  │  └─ joint_plate_2040  [BUY · bom: FRM-02]
│  ├─ 01b_Printed_Gussets_And_Feet/  (15 parts)
│  │  ├─ foot_beam_front  [PRINT · TPU 95A · printed_part: foot]
│  │  ├─ foot_beam_rear  [PRINT · TPU 95A · printed_part: foot]
│  │  ├─ foot_spine_left  [PRINT · TPU 95A · printed_part: foot]
│  │  ├─ foot_cradle_front  [PRINT · TPU 95A · printed_part: foot]
│  │  ├─ foot_cradle_rear  [PRINT · TPU 95A · printed_part: foot]
│  │  ├─ psu_cradle_front  [PRINT · PETG · printed_part: psu_cradle]
│  │  ├─ psu_cradle_rear  [PRINT · PETG · printed_part: psu_cradle]
│  │  ├─ cable_clip_arm_1  [PRINT · PETG · printed_part: cable_clip]
│  │  ├─ cable_clip_arm_2  [PRINT · PETG · printed_part: cable_clip]
│  │  ├─ cable_clip_tower_1  [PRINT · PETG · printed_part: cable_clip]
│  │  ├─ cable_clip_tower_2  [PRINT · PETG · printed_part: cable_clip]
│  │  ├─ cable_clip_tower_3  [PRINT · PETG · printed_part: cable_clip]
│  │  ├─ cable_clip_spine_1  [PRINT · PETG · printed_part: cable_clip]
│  │  ├─ cable_clip_beam_1  [PRINT · PETG · printed_part: cable_clip]
│  │  └─ cable_clip_beam_2  [PRINT · PETG · printed_part: cable_clip]
│  └─ 01c_Bambu_Spool_Holder/  (3 parts)
│     ├─ spool_arm  [PRINT · PETG · printed_part: spool_arm]
│     ├─ bambu_spool_1kg  [USER · size: 200 x 68 mm]
│     └─ filament_wind  [USER]
├─ 02_Y_Bed_Assembly/  (16 parts)
│  ├─ 02a_Y_Rail_And_Drive/  (10 parts)
│  │  ├─ rail_Y_mgn12_250  [BUY · bom: MOT-01]
│  │  ├─ motor_mount_Y  [PRINT · PETG · printed_part: motor_mount]
│  │  ├─ belt_end_cap_Y  [PRINT · PETG · printed_part: belt_end_cap]
│  │  ├─ motor_Y_stator  [BUY · bom: MOT-10]
│  │  ├─ motor_Y_rear_bell  [BUY · bom: MOT-10]
│  │  ├─ motor_Y_front_bell  [BUY · bom: MOT-10]
│  │  ├─ motor_Y_shaft  [BUY · bom: MOT-10]
│  │  ├─ pulley_Y  [BUY · bom: MOT-04]
│  │  ├─ idler_Y  [BUY · bom: MOT-05]
│  │  └─ belt_Y_gt2  [BUY · bom: MOT-03]
│  └─ 02b_Bed_Carriage_And_Heated_Bed/  (6 parts)
│     ├─ carriage_Y  [BUY · bom: MOT-02]
│     ├─ y_belt_spacer  [PRINT · ASA · printed_part: y_belt_spacer]
│     ├─ y_tray_aluminium  [BUY · bom: BED-02]
│     ├─ heated_bed_186  [BUY · bom: BED-01]
│     ├─ pei_steel_sheet  [BUY · bom: BED-03]
│     └─ thermal_cutoff_117C  [BUY · bom: ELE-06]
├─ 03_Z_Tower_And_X_Cantilever/  (24 parts)
│  ├─ 03a_Z_Rail_And_TR8x2_Drive/  (12 parts)
│  │  ├─ rail_Z_mgn12_300  [BUY · bom: MOT-01]
│  │  ├─ motor_Z_stator  [BUY · bom: MOT-10]
│  │  ├─ motor_Z_rear_bell  [BUY · bom: MOT-10]
│  │  ├─ motor_Z_front_bell  [BUY · bom: MOT-10]
│  │  ├─ motor_Z_shaft  [BUY · bom: MOT-10]
│  │  ├─ z_motor_mount  [PRINT · PETG · printed_part: z_motor_mount]
│  │  ├─ z_top_cap  [PRINT · PETG · printed_part: z_top_cap]
│  │  ├─ coupler_5_8  [BUY · bom: MOT-09]
│  │  ├─ leadscrew_TR8x2_250  [BUY · bom: MOT-06 · thread: TR8x2, modelled at nominal diameter]
│  │  ├─ carriage_Z_low  [BUY · bom: MOT-02]
│  │  ├─ carriage_Z_high  [BUY · bom: MOT-02]
│  │  └─ nut_TR8x2_brass  [BUY · bom: MOT-08]
│  └─ 03b_X_Arm_And_Rail/  (12 parts)
│     ├─ extrusion_x_arm  [BUY · bom: FRM-01 · cut_mm: 305.0]
│     ├─ rail_X_mgn12_250  [BUY · bom: MOT-01]
│     ├─ motor_mount_X  [PRINT · PETG · printed_part: motor_mount]
│     ├─ belt_end_cap_X  [PRINT · PETG · printed_part: belt_end_cap]
│     ├─ motor_X_stator  [BUY · bom: MOT-10]
│     ├─ motor_X_rear_bell  [BUY · bom: MOT-10]
│     ├─ motor_X_front_bell  [BUY · bom: MOT-10]
│     ├─ motor_X_shaft  [BUY · bom: MOT-10]
│     ├─ pulley_X  [BUY · bom: MOT-04]
│     ├─ idler_X  [BUY · bom: MOT-05]
│     ├─ belt_X_gt2  [BUY · bom: MOT-03]
│     └─ z_bracket  [PRINT · ASA · printed_part: z_bracket]
├─ 04_Direct_Drive_Toolhead/  (27 parts)
│  ├─ 04a_Carriage_And_Hotend/  (7 parts)
│  │  ├─ carriage_X  [BUY · bom: MOT-02]
│  │  ├─ toolhead_plate  [PRINT · ASA · printed_part: toolhead_plate]
│  │  ├─ hotend_clamp  [PRINT · ASA · printed_part: hotend_clamp]
│  │  ├─ hotend_nozzle  [BUY · bom: TH-01]
│  │  ├─ hotend_heater  [BUY · bom: TH-01]
│  │  ├─ hotend_heatbreak  [BUY · bom: TH-01]
│  │  └─ hotend_heatsink  [BUY · bom: TH-01]
│  ├─ 04b_HGX_Lite_Extruder/  (11 parts)
│  │  ├─ hgx_housing  [BUY · bom: TH-02]
│  │  ├─ hgx_reduction_gear  [BUY · bom: TH-02]
│  │  ├─ hgx_motor_pinion  [BUY · bom: TH-02]
│  │  ├─ hgx_drive_gear  [BUY · bom: TH-02]
│  │  ├─ hgx_idler_gear  [BUY · bom: TH-02]
│  │  ├─ hgx_drive_shaft  [BUY · bom: TH-02]
│  │  ├─ hgx_idler_shaft  [BUY · bom: TH-02]
│  │  ├─ hgx_front_cover  [BUY · bom: TH-02]
│  │  ├─ hgx_motor_nema14_round  [BUY · bom: TH-02]
│  │  ├─ hgx_tension_knob  [BUY · bom: TH-02]
│  │  └─ ptfe_tube  [BUY · bom: TH-06 · flexible: True]
│  └─ 04c_Cooling_And_Probe/  (9 parts)
│     ├─ hotend_fan_4010  [BUY · bom: TH-03]
│     ├─ part_duct  [PRINT · ASA · printed_part: part_duct]
│     ├─ blower_5015  [BUY · bom: TH-04]
│     ├─ magnet_plate_1  [BUY · bom: NOT IN BOM (ECO-7)]
│     ├─ magnet_cowl_1  [BUY · bom: NOT IN BOM (ECO-7)]
│     ├─ magnet_plate_2  [BUY · bom: NOT IN BOM (ECO-7)]
│     ├─ magnet_cowl_2  [BUY · bom: NOT IN BOM (ECO-7)]
│     ├─ probe_TL_Q5MC2  [BUY · bom: TH-05]
│     └─ toolhead_harness  [BUY · bom: ELE-08 · flexible: True]
├─ 05_Electronics_And_Safety/  (20 parts)
│  ├─ 05a_PSU_And_Mains_Guard/  (9 parts)
│  │  ├─ earth_ring_psu_fg  [BUY · bom: ELE-12]
│  │  ├─ earth_ring_beam  [BUY · bom: ELE-12]
│  │  ├─ earth_ring_spine_a  [BUY · bom: ELE-12]
│  │  ├─ earth_ring_spine_b  [BUY · bom: ELE-12]
│  │  ├─ earth_ring_tower  [BUY · bom: ELE-12]
│  │  ├─ psu_lrs200_case  [BUY · bom: ELE-02]
│  │  ├─ psu_terminal_block  [BUY · bom: ELE-02]
│  │  ├─ psu_terminal_screws  [BUY · bom: ELE-02]
│  │  └─ mains_cover  [PRINT · PETG V-0 · printed_part: mains_cover]
│  └─ 05b_SKR_Pico_And_IEC_Box/  (11 parts)
│     ├─ iec_inlet_body  [BUY · bom: ELE-03]
│     ├─ iec_inlet_pins  [BUY · bom: ELE-03]
│     ├─ iec_inlet_rocker  [BUY · bom: ELE-03]
│     ├─ iec_inlet_blades  [BUY · bom: ELE-03]
│     ├─ mcu_tray  [PRINT · PETG · printed_part: mcu_tray]
│     ├─ mcu_lid  [PRINT · PETG · printed_part: mcu_lid]
│     ├─ skr_pico_pcb  [BUY · bom: ELE-01]
│     ├─ skr_pico_heatsinks  [BUY · bom: ELE-01]
│     ├─ skr_pico_connectors  [BUY · bom: ELE-01]
│     ├─ skr_pico_usb  [BUY · bom: ELE-01]
│     └─ mcu_fan_4010  [BUY · bom: TH-07]
└─ 06_Hardware_Fasteners/  (253 parts)
   ├─ 06a_M5_Screws/  (63 parts)
   │  ├─ M5x8_bracket_front_low_beam  [BUY · joint: J29 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_bracket_front_low_spine  [BUY · joint: J29 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_bracket_front_high_beam  [BUY · joint: J29 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_bracket_front_high_spine  [BUY · joint: J29 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_bracket_rear_low_beam  [BUY · joint: J29 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_bracket_rear_low_spine  [BUY · joint: J29 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_bracket_rear_high_beam  [BUY · joint: J29 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_bracket_rear_high_spine  [BUY · joint: J29 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_bracket_tower_up  [BUY · joint: J29 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_bracket_tower_foot  [BUY · joint: J29 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_backplate_L1  [BUY · joint: J01 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_backplate_L2  [BUY · joint: J01 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_backplate_L3  [BUY · joint: J01 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_backplate_L4  [BUY · joint: J01 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_backplate_R1  [BUY · joint: J01 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_backplate_R2  [BUY · joint: J01 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_backplate_R3  [BUY · joint: J01 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_backplate_R4  [BUY · joint: J01 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x6_earth_psu_fg  [BUY · joint: J12 · size: M5x6 · past_mm: 3.9 · into: slot]
   │  ├─ M5x6_earth_beam  [BUY · joint: J12 · size: M5x6 · past_mm: 3.9 · into: slot]
   │  ├─ M5x6_earth_spine_a  [BUY · joint: J12 · size: M5x6 · past_mm: 3.9 · into: slot]
   │  ├─ M5x6_earth_spine_b  [BUY · joint: J12 · size: M5x6 · past_mm: 3.9 · into: slot]
   │  ├─ M5x6_earth_tower  [BUY · joint: J12 · size: M5x6 · past_mm: 3.9 · into: slot]
   │  ├─ M5x8_foot_beam_front  [BUY · joint: J09 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_foot_beam_rear  [BUY · joint: J09 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_foot_spine_left  [BUY · joint: J09 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x20_foot_cradle_front  [BUY · joint: J10 · size: M5x20 · past_mm: 11.0 · into: nyloc_m5]
   │  ├─ M5x20_foot_cradle_rear  [BUY · joint: J10 · size: M5x20 · past_mm: 11.0 · into: nyloc_m5]
   │  ├─ M5x8_spool_arm_1  [BUY · joint: J07 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_spool_arm_2  [BUY · joint: J07 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_spool_arm_3  [BUY · joint: J07 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_spool_arm_4  [BUY · joint: J07 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_cradle_front_1  [BUY · joint: J05 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_cradle_front_2  [BUY · joint: J05 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_cradle_rear_1  [BUY · joint: J05 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_cradle_rear_2  [BUY · joint: J05 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_mcu_tray_1  [BUY · joint: J06 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_mcu_tray_2  [BUY · joint: J06 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_mount_Y_1  [BUY · joint: J02 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_mount_Y_2  [BUY · joint: J02 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_mount_Y_3  [BUY · joint: J02 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_mount_Y_4  [BUY · joint: J02 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_cap_Y_1  [BUY · joint: J03 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_cap_Y_2  [BUY · joint: J03 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x30_idler_Y  [BUY · joint: J11 · size: M5x30 · past_mm: 11.5 · into: nyloc_m5]
   │  ├─ M5x8_zmount_tower_1  [BUY · joint: J04 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_zmount_tower_2  [BUY · joint: J04 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_zmount_spine_1  [BUY · joint: J04 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_zmount_spine_2  [BUY · joint: J04 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_z_top_cap_1  [BUY · joint: J28 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_z_top_cap_2  [BUY · joint: J28 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_z_top_cap_3  [BUY · joint: J28 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_mount_X_1  [BUY · joint: J02 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_mount_X_2  [BUY · joint: J02 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_mount_X_3  [BUY · joint: J02 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_mount_X_4  [BUY · joint: J02 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_cap_X_1  [BUY · joint: J03 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x8_cap_X_2  [BUY · joint: J03 · size: M5x8 · past_mm: 4.0 · into: slot]
   │  ├─ M5x30_idler_X  [BUY · joint: J11 · size: M5x30 · past_mm: 11.5 · into: nyloc_m5]
   │  ├─ M5x12_arm_1  [BUY · joint: J08 · size: M5x12 · past_mm: 3.5 · into: slot]
   │  ├─ M5x12_arm_2  [BUY · joint: J08 · size: M5x12 · past_mm: 3.5 · into: slot]
   │  ├─ M5x12_arm_3  [BUY · joint: J08 · size: M5x12 · past_mm: 3.5 · into: slot]
   │  └─ M5x12_arm_4  [BUY · joint: J08 · size: M5x12 · past_mm: 3.5 · into: slot]
   ├─ 06b_M3_Screws/  (69 parts)
   │  ├─ M3x8_cover_L  [BUY · joint: J26 · size: M3x8 · past_mm: 5.0 · into: insert]
   │  ├─ M3x8_cover_R  [BUY · joint: J26 · size: M3x8 · past_mm: 5.0 · into: insert]
   │  ├─ M3x8_mcu_lid_1  [BUY · joint: J25 · size: M3x8 · past_mm: 5.0 · into: insert]
   │  ├─ M3x8_mcu_lid_2  [BUY · joint: J25 · size: M3x8 · past_mm: 5.0 · into: insert]
   │  ├─ M3x16_mcu_fan_1  [BUY · joint: J22 · size: M3x16 · past_mm: 6.0 · into: insert]
   │  ├─ M3x16_mcu_fan_2  [BUY · joint: J22 · size: M3x16 · past_mm: 6.0 · into: insert]
   │  ├─ M3x8_rail_Y_1  [BUY · joint: J13 · size: M3x8 · past_mm: 4.5 · into: slot_m3]
   │  ├─ M3x8_rail_Y_2  [BUY · joint: J13 · size: M3x8 · past_mm: 4.5 · into: slot_m3]
   │  ├─ M3x8_rail_Y_3  [BUY · joint: J13 · size: M3x8 · past_mm: 4.5 · into: slot_m3]
   │  ├─ M3x8_rail_Y_4  [BUY · joint: J13 · size: M3x8 · past_mm: 4.5 · into: slot_m3]
   │  ├─ M3x8_rail_Y_5  [BUY · joint: J13 · size: M3x8 · past_mm: 4.5 · into: slot_m3]
   │  ├─ M3x8_motor_Y_1  [BUY · joint: J17 · size: M3x8 · past_mm: 4.0 · into: nema17]
   │  ├─ M3x8_motor_Y_2  [BUY · joint: J17 · size: M3x8 · past_mm: 4.0 · into: nema17]
   │  ├─ M3x8_motor_Y_3  [BUY · joint: J17 · size: M3x8 · past_mm: 4.0 · into: nema17]
   │  ├─ M3x8_motor_Y_4  [BUY · joint: J17 · size: M3x8 · past_mm: 4.0 · into: nema17]
   │  ├─ M3x12_y_carriage_LF  [BUY · joint: J16 · size: M3x12 · past_mm: 2.5 · into: carriage]
   │  ├─ M3x12_y_carriage_LB  [BUY · joint: J16 · size: M3x12 · past_mm: 2.5 · into: carriage]
   │  ├─ M3x12_y_carriage_RF  [BUY · joint: J16 · size: M3x12 · past_mm: 2.5 · into: carriage]
   │  ├─ M3x12_y_carriage_RB  [BUY · joint: J16 · size: M3x12 · past_mm: 2.5 · into: carriage]
   │  ├─ M3x20csk_bed_LF  [BUY · joint: J19 · size: M3x20 countersunk · past_mm: 6.2 · into: nyloc_m3]
   │  ├─ M3x20csk_bed_LB  [BUY · joint: J19 · size: M3x20 countersunk · past_mm: 6.2 · into: nyloc_m3]
   │  ├─ M3x20csk_bed_RF  [BUY · joint: J19 · size: M3x20 countersunk · past_mm: 6.2 · into: nyloc_m3]
   │  ├─ M3x20csk_bed_RB  [BUY · joint: J19 · size: M3x20 countersunk · past_mm: 6.2 · into: nyloc_m3]
   │  ├─ M3x8_rail_Z_1  [BUY · joint: J13 · size: M3x8 · past_mm: 4.5 · into: slot_m3]
   │  ├─ M3x8_rail_Z_2  [BUY · joint: J13 · size: M3x8 · past_mm: 4.5 · into: slot_m3]
   │  ├─ M3x8_rail_Z_3  [BUY · joint: J13 · size: M3x8 · past_mm: 4.5 · into: slot_m3]
   │  ├─ M3x8_rail_Z_4  [BUY · joint: J13 · size: M3x8 · past_mm: 4.5 · into: slot_m3]
   │  ├─ M3x8_rail_Z_5  [BUY · joint: J13 · size: M3x8 · past_mm: 4.5 · into: slot_m3]
   │  ├─ M3x8_rail_Z_6  [BUY · joint: J13 · size: M3x8 · past_mm: 4.5 · into: slot_m3]
   │  ├─ M3x8_motor_Z_1  [BUY · joint: J17 · size: M3x8 · past_mm: 4.0 · into: nema17]
   │  ├─ M3x8_motor_Z_2  [BUY · joint: J17 · size: M3x8 · past_mm: 4.0 · into: nema17]
   │  ├─ M3x8_motor_Z_3  [BUY · joint: J17 · size: M3x8 · past_mm: 4.0 · into: nema17]
   │  ├─ M3x8_motor_Z_4  [BUY · joint: J17 · size: M3x8 · past_mm: 4.0 · into: nema17]
   │  ├─ M3x8_rail_X_1  [BUY · joint: J13 · size: M3x8 · past_mm: 4.5 · into: slot_m3]
   │  ├─ M3x8_rail_X_2  [BUY · joint: J13 · size: M3x8 · past_mm: 4.5 · into: slot_m3]
   │  ├─ M3x8_rail_X_3  [BUY · joint: J13 · size: M3x8 · past_mm: 4.5 · into: slot_m3]
   │  ├─ M3x8_rail_X_4  [BUY · joint: J13 · size: M3x8 · past_mm: 4.5 · into: slot_m3]
   │  ├─ M3x8_rail_X_5  [BUY · joint: J13 · size: M3x8 · past_mm: 4.5 · into: slot_m3]
   │  ├─ M3x8_motor_X_1  [BUY · joint: J17 · size: M3x8 · past_mm: 4.0 · into: nema17]
   │  ├─ M3x8_motor_X_2  [BUY · joint: J17 · size: M3x8 · past_mm: 4.0 · into: nema17]
   │  ├─ M3x8_motor_X_3  [BUY · joint: J17 · size: M3x8 · past_mm: 4.0 · into: nema17]
   │  ├─ M3x8_motor_X_4  [BUY · joint: J17 · size: M3x8 · past_mm: 4.0 · into: nema17]
   │  ├─ M3x8_z_carriage_1  [BUY · joint: J14 · size: M3x8 · past_mm: 3.0 · into: carriage]
   │  ├─ M3x8_z_carriage_2  [BUY · joint: J14 · size: M3x8 · past_mm: 3.0 · into: carriage]
   │  ├─ M3x8_z_carriage_3  [BUY · joint: J14 · size: M3x8 · past_mm: 3.0 · into: carriage]
   │  ├─ M3x8_z_carriage_4  [BUY · joint: J14 · size: M3x8 · past_mm: 3.0 · into: carriage]
   │  ├─ M3x8_z_carriage_5  [BUY · joint: J14 · size: M3x8 · past_mm: 3.0 · into: carriage]
   │  ├─ M3x8_z_carriage_6  [BUY · joint: J14 · size: M3x8 · past_mm: 3.0 · into: carriage]
   │  ├─ M3x8_z_carriage_7  [BUY · joint: J14 · size: M3x8 · past_mm: 3.0 · into: carriage]
   │  ├─ M3x8_z_carriage_8  [BUY · joint: J14 · size: M3x8 · past_mm: 3.0 · into: carriage]
   │  ├─ M3x16_znut_1  [BUY · joint: J18 · size: M3x16 · past_mm: 6.5 · into: nyloc_m3]
   │  ├─ M3x16_znut_2  [BUY · joint: J18 · size: M3x16 · past_mm: 6.5 · into: nyloc_m3]
   │  ├─ M3x16_znut_3  [BUY · joint: J18 · size: M3x16 · past_mm: 6.5 · into: nyloc_m3]
   │  ├─ M3x16_znut_4  [BUY · joint: J18 · size: M3x16 · past_mm: 6.5 · into: nyloc_m3]
   │  ├─ M3x8_x_carriage_1  [BUY · joint: J15 · size: M3x8 · past_mm: 3.0 · into: carriage]
   │  ├─ M3x8_x_carriage_2  [BUY · joint: J15 · size: M3x8 · past_mm: 3.0 · into: carriage]
   │  ├─ M3x8_x_carriage_3  [BUY · joint: J15 · size: M3x8 · past_mm: 3.0 · into: carriage]
   │  ├─ M3x8_x_carriage_4  [BUY · joint: J15 · size: M3x8 · past_mm: 3.0 · into: carriage]
   │  ├─ M3x20_hotend_clamp_L  [BUY · joint: J20 · size: M3x20 · past_mm: 6.0 · into: nyloc_m3]
   │  ├─ M3x12_extruder_L  [BUY · joint: J21 · size: M3x12 · past_mm: 5.5 · into: insert]
   │  ├─ M3x20_hotend_clamp_R  [BUY · joint: J20 · size: M3x20 · past_mm: 6.0 · into: nyloc_m3]
   │  ├─ M3x12_extruder_R  [BUY · joint: J21 · size: M3x12 · past_mm: 5.5 · into: insert]
   │  ├─ M3x16_hotend_fan_1  [BUY · joint: J22 · size: M3x16 · past_mm: 6.0 · into: insert]
   │  ├─ M3x16_hotend_fan_2  [BUY · joint: J22 · size: M3x16 · past_mm: 6.0 · into: insert]
   │  ├─ M3x20_blower_1  [BUY · joint: J23 · size: M3x20 · past_mm: 5.0 · into: insert]
   │  ├─ M3x20_blower_2  [BUY · joint: J23 · size: M3x20 · past_mm: 5.0 · into: insert]
   │  ├─ M3x8_cowl_lock  [BUY · joint: J27 · size: M3x8 · past_mm: 5.0 · into: insert]
   │  ├─ M3x20_probe_1  [BUY · joint: J24 · size: M3x20 · past_mm: 3.0 · into: insert]
   │  └─ M3x20_probe_2  [BUY · joint: J24 · size: M3x20 · past_mm: 3.0 · into: insert]
   └─ 06c_TNuts_Nuts_Inserts/  (121 parts)
      ├─ M5_Tnut_bracket_front_low_beam  [BUY · bom: FAS-01]
      ├─ M5_Tnut_bracket_front_low_spine  [BUY · bom: FAS-01]
      ├─ M5_Tnut_bracket_front_high_beam  [BUY · bom: FAS-01]
      ├─ M5_Tnut_bracket_front_high_spine  [BUY · bom: FAS-01]
      ├─ M5_Tnut_bracket_rear_low_beam  [BUY · bom: FAS-01]
      ├─ M5_Tnut_bracket_rear_low_spine  [BUY · bom: FAS-01]
      ├─ M5_Tnut_bracket_rear_high_beam  [BUY · bom: FAS-01]
      ├─ M5_Tnut_bracket_rear_high_spine  [BUY · bom: FAS-01]
      ├─ M5_Tnut_bracket_tower_up  [BUY · bom: FAS-01]
      ├─ M5_Tnut_bracket_tower_foot  [BUY · bom: FAS-01]
      ├─ M5_Tnut_backplate_L1  [BUY · bom: FAS-01]
      ├─ M5_Tnut_backplate_L2  [BUY · bom: FAS-01]
      ├─ M5_Tnut_backplate_L3  [BUY · bom: FAS-01]
      ├─ M5_Tnut_backplate_L4  [BUY · bom: FAS-01]
      ├─ M5_Tnut_backplate_R1  [BUY · bom: FAS-01]
      ├─ M5_Tnut_backplate_R2  [BUY · bom: FAS-01]
      ├─ M5_Tnut_backplate_R3  [BUY · bom: FAS-01]
      ├─ M5_Tnut_backplate_R4  [BUY · bom: FAS-01]
      ├─ earth_lockwasher_psu_fg  [BUY · bom: FAS-09]
      ├─ M5_Tnut_earth_psu_fg  [BUY · bom: FAS-01]
      ├─ earth_lockwasher_beam  [BUY · bom: FAS-09]
      ├─ M5_Tnut_earth_beam  [BUY · bom: FAS-01]
      ├─ earth_lockwasher_spine_a  [BUY · bom: FAS-09]
      ├─ M5_Tnut_earth_spine_a  [BUY · bom: FAS-01]
      ├─ earth_lockwasher_spine_b  [BUY · bom: FAS-09]
      ├─ M5_Tnut_earth_spine_b  [BUY · bom: FAS-01]
      ├─ earth_lockwasher_tower  [BUY · bom: FAS-09]
      ├─ M5_Tnut_earth_tower  [BUY · bom: FAS-01]
      ├─ M5_Tnut_foot_beam_front  [BUY · bom: FAS-01]
      ├─ M5_Tnut_foot_beam_rear  [BUY · bom: FAS-01]
      ├─ M5_Tnut_foot_spine_left  [BUY · bom: FAS-01]
      ├─ M5_nyloc_foot_cradle_front  [BUY · bom: FAS-08]
      ├─ M5_nyloc_foot_cradle_rear  [BUY · bom: FAS-08]
      ├─ M5_Tnut_spool_arm_1  [BUY · bom: FAS-01]
      ├─ M5_Tnut_spool_arm_2  [BUY · bom: FAS-01]
      ├─ M5_Tnut_spool_arm_3  [BUY · bom: FAS-01]
      ├─ M5_Tnut_spool_arm_4  [BUY · bom: FAS-01]
      ├─ M5_Tnut_cradle_front_1  [BUY · bom: FAS-01]
      ├─ M5_Tnut_cradle_front_2  [BUY · bom: FAS-01]
      ├─ M5_Tnut_cradle_rear_1  [BUY · bom: FAS-01]
      ├─ M5_Tnut_cradle_rear_2  [BUY · bom: FAS-01]
      ├─ insert_m3_cover_L  [BUY · bom: FAS-18]
      ├─ insert_m3_cover_R  [BUY · bom: FAS-18]
      ├─ M5_Tnut_mcu_tray_1  [BUY · bom: FAS-01]
      ├─ M5_Tnut_mcu_tray_2  [BUY · bom: FAS-01]
      ├─ insert_m3_mcu_1  [BUY · bom: FAS-18]
      ├─ insert_m3_mcu_2  [BUY · bom: FAS-18]
      ├─ insert_m3_mcu_fan_1  [BUY · bom: FAS-18]
      ├─ insert_m3_mcu_fan_2  [BUY · bom: FAS-18]
      ├─ M3_Tnut_rail_Y_1  [BUY · bom: FAS-02]
      ├─ M3_Tnut_rail_Y_2  [BUY · bom: FAS-02]
      ├─ M3_Tnut_rail_Y_3  [BUY · bom: FAS-02]
      ├─ M3_Tnut_rail_Y_4  [BUY · bom: FAS-02]
      ├─ M3_Tnut_rail_Y_5  [BUY · bom: FAS-02]
      ├─ M5_Tnut_mount_Y_1  [BUY · bom: FAS-01]
      ├─ M5_Tnut_mount_Y_2  [BUY · bom: FAS-01]
      ├─ M5_Tnut_mount_Y_3  [BUY · bom: FAS-01]
      ├─ M5_Tnut_mount_Y_4  [BUY · bom: FAS-01]
      ├─ M5_Tnut_cap_Y_1  [BUY · bom: FAS-01]
      ├─ M5_Tnut_cap_Y_2  [BUY · bom: FAS-01]
      ├─ M5_nyloc_idler_Y  [BUY · bom: FAS-08]
      ├─ M3_washer_y_carriage_LF  [BUY · bom: FAS-19]
      ├─ M3_washer_y_carriage_LB  [BUY · bom: FAS-19]
      ├─ M3_washer_y_carriage_RF  [BUY · bom: FAS-19]
      ├─ M3_washer_y_carriage_RB  [BUY · bom: FAS-19]
      ├─ M3_nut_spacer_LF_1  [BUY · bom: FAS-17]
      ├─ M3_nut_spacer_LF_2  [BUY · bom: FAS-17]
      ├─ M3_nyloc_bed_LF  [BUY · bom: FAS-16]
      ├─ M3_nut_spacer_LB_1  [BUY · bom: FAS-17]
      ├─ M3_nut_spacer_LB_2  [BUY · bom: FAS-17]
      ├─ M3_nyloc_bed_LB  [BUY · bom: FAS-16]
      ├─ M3_nut_spacer_RF_1  [BUY · bom: FAS-17]
      ├─ M3_nut_spacer_RF_2  [BUY · bom: FAS-17]
      ├─ M3_nyloc_bed_RF  [BUY · bom: FAS-16]
      ├─ M3_nut_spacer_RB_1  [BUY · bom: FAS-17]
      ├─ M3_nut_spacer_RB_2  [BUY · bom: FAS-17]
      ├─ M3_nyloc_bed_RB  [BUY · bom: FAS-16]
      ├─ M3_Tnut_rail_Z_1  [BUY · bom: FAS-02]
      ├─ M3_Tnut_rail_Z_2  [BUY · bom: FAS-02]
      ├─ M3_Tnut_rail_Z_3  [BUY · bom: FAS-02]
      ├─ M3_Tnut_rail_Z_4  [BUY · bom: FAS-02]
      ├─ M3_Tnut_rail_Z_5  [BUY · bom: FAS-02]
      ├─ M3_Tnut_rail_Z_6  [BUY · bom: FAS-02]
      ├─ M5_Tnut_zmount_tower_1  [BUY · bom: FAS-01]
      ├─ M5_Tnut_zmount_tower_2  [BUY · bom: FAS-01]
      ├─ M5_Tnut_zmount_spine_1  [BUY · bom: FAS-01]
      ├─ M5_Tnut_zmount_spine_2  [BUY · bom: FAS-01]
      ├─ M5_Tnut_z_top_cap_1  [BUY · bom: FAS-01]
      ├─ M5_Tnut_z_top_cap_2  [BUY · bom: FAS-01]
      ├─ M5_Tnut_z_top_cap_3  [BUY · bom: FAS-01]
      ├─ M3_Tnut_rail_X_1  [BUY · bom: FAS-02]
      ├─ M3_Tnut_rail_X_2  [BUY · bom: FAS-02]
      ├─ M3_Tnut_rail_X_3  [BUY · bom: FAS-02]
      ├─ M3_Tnut_rail_X_4  [BUY · bom: FAS-02]
      ├─ M3_Tnut_rail_X_5  [BUY · bom: FAS-02]
      ├─ M5_Tnut_mount_X_1  [BUY · bom: FAS-01]
      ├─ M5_Tnut_mount_X_2  [BUY · bom: FAS-01]
      ├─ M5_Tnut_mount_X_3  [BUY · bom: FAS-01]
      ├─ M5_Tnut_mount_X_4  [BUY · bom: FAS-01]
      ├─ M5_Tnut_cap_X_1  [BUY · bom: FAS-01]
      ├─ M5_Tnut_cap_X_2  [BUY · bom: FAS-01]
      ├─ M5_nyloc_idler_X  [BUY · bom: FAS-08]
      ├─ M5_Tnut_arm_1  [BUY · bom: FAS-01]
      ├─ M5_Tnut_arm_2  [BUY · bom: FAS-01]
      ├─ M5_Tnut_arm_3  [BUY · bom: FAS-01]
      ├─ M5_Tnut_arm_4  [BUY · bom: FAS-01]
      ├─ M3_nyloc_znut_1  [BUY · bom: FAS-16]
      ├─ M3_nyloc_znut_2  [BUY · bom: FAS-16]
      ├─ M3_nyloc_znut_3  [BUY · bom: FAS-16]
      ├─ M3_nyloc_znut_4  [BUY · bom: FAS-16]
      ├─ M3_nyloc_hotend_L  [BUY · bom: FAS-16]
      ├─ insert_m3_extruder_L  [BUY · bom: FAS-18]
      ├─ M3_nyloc_hotend_R  [BUY · bom: FAS-16]
      ├─ insert_m3_extruder_R  [BUY · bom: FAS-18]
      ├─ insert_m3_hotend_fan_1  [BUY · bom: FAS-18]
      ├─ insert_m3_hotend_fan_2  [BUY · bom: FAS-18]
      ├─ insert_m3_blower_1  [BUY · bom: FAS-18]
      ├─ insert_m3_blower_2  [BUY · bom: FAS-18]
      ├─ insert_m3_cowl_lock  [BUY · bom: FAS-18]
      ├─ insert_m3_probe_1  [BUY · bom: FAS-18]
      └─ insert_m3_probe_2  [BUY · bom: FAS-18]
```

## Mates and joints

| ID | Type | Parts | Values | Geometry |
|---|---|---|---|---|
| M001 | coincident | `extrusion_x_spine` ↔ `extrusion_y_beam` |  | confirmed |
| M002 | coincident | `extrusion_z_tower` ↔ `extrusion_x_spine` |  | confirmed |
| M003 | coincident | `joint_plate_2040` ↔ `extrusion_z_tower` |  | confirmed |
| M004 | coincident | `joint_plate_2040` ↔ `extrusion_x_spine` |  | confirmed |
| M005 | coincident | `corner_bracket_tower` ↔ `extrusion_z_tower` |  | confirmed |
| M006 | coincident | `corner_bracket_tower` ↔ `extrusion_x_spine` |  | confirmed |
| M007 | coincident | `corner_bracket_front_low` ↔ `extrusion_y_beam` |  | confirmed |
| M008 | coincident | `corner_bracket_front_low` ↔ `extrusion_x_spine` |  | confirmed |
| M009 | coincident | `corner_bracket_front_high` ↔ `extrusion_y_beam` |  | confirmed |
| M010 | coincident | `corner_bracket_front_high` ↔ `extrusion_x_spine` |  | confirmed |
| M011 | coincident | `corner_bracket_rear_low` ↔ `extrusion_y_beam` |  | confirmed |
| M012 | coincident | `corner_bracket_rear_low` ↔ `extrusion_x_spine` |  | confirmed |
| M013 | coincident | `corner_bracket_rear_high` ↔ `extrusion_y_beam` |  | confirmed |
| M014 | coincident | `corner_bracket_rear_high` ↔ `extrusion_x_spine` |  | confirmed |
| M015 | coincident | `foot_beam_front` ↔ `extrusion_y_beam` |  | confirmed |
| M016 | coincident | `foot_beam_rear` ↔ `extrusion_y_beam` |  | confirmed |
| M017 | coincident | `foot_spine_left` ↔ `extrusion_x_spine` |  | confirmed |
| M018 | coincident | `foot_cradle_front` ↔ `psu_cradle_front` |  | confirmed |
| M019 | coincident | `foot_cradle_rear` ↔ `psu_cradle_rear` |  | confirmed |
| M020 | coincident | `spool_arm` ↔ `extrusion_x_spine` |  | confirmed |
| M021 | tangent | `bambu_spool_1kg` ↔ `spool_arm` | name = spool turns about X while its bore hangs on the top line of the spindle, axis = [1, 0, 0], axis_offset_mm = 2.5 | not measurable |
| M022 | concentric | `filament_wind` ↔ `bambu_spool_1kg` |  | confirmed |
| M023 | coincident | `rail_Y_mgn12_250` ↔ `extrusion_y_beam` |  | confirmed |
| M024 | slider | `carriage_Y` ↔ `rail_Y_mgn12_250` | name = Y axis, axis = [0, 1, 0], limits_mm = [-102.3, 102.3] | not measurable |
| M025 | coincident | `rail_Z_mgn12_300` ↔ `extrusion_z_tower` |  | confirmed |
| M026 | slider | `carriage_Z_low` ↔ `rail_Z_mgn12_300` | name = Z axis, axis = [0, 0, 1], limits_mm = [-2.299999999999997, 181.3] | not measurable |
| M027 | coincident | `carriage_Z_low` ↔ `z_bracket` |  | confirmed |
| M028 | slider | `carriage_Z_high` ↔ `rail_Z_mgn12_300` | name = Z axis, axis = [0, 0, 1], limits_mm = [-2.299999999999997, 181.3] | not measurable |
| M029 | coincident | `carriage_Z_high` ↔ `z_bracket` |  | confirmed |
| M030 | coincident | `rail_X_mgn12_250` ↔ `extrusion_x_arm` |  | confirmed |
| M031 | slider | `carriage_X` ↔ `rail_X_mgn12_250` | name = X axis, axis = [1, 0, 0], limits_mm = [-102.3, 102.3] | not measurable |
| M032 | coincident | `z_bracket` ↔ `extrusion_x_arm` |  | confirmed |
| M033 | coincident | `motor_mount_Y` ↔ `extrusion_y_beam` |  | confirmed |
| M034 | coincident | `motor_Y_front_bell` ↔ `motor_mount_Y` |  | confirmed |
| M035 | revolute | `motor_Y_shaft` ↔ `motor_Y_front_bell` | name = Y motor, axis = [1, 0, 0] | confirmed |
| M036 | concentric | `pulley_Y` ↔ `motor_Y_shaft` |  | confirmed |
| M037 | coincident | `belt_end_cap_Y` ↔ `extrusion_y_beam` |  | confirmed |
| M038 | revolute | `idler_Y` ↔ `M5x30_idler_Y` | name = Y idler, axis = [1, 0, 0] | confirmed |
| M039 | belt | `pulley_Y` ↔ `idler_Y` | name = Y belt, 20T to 20T, belt = belt_Y_gt2, ratio = 1.0, mm_per_rev = 40.0, loop_mm = 628.0 | not measurable |
| M040 | concentric | `belt_Y_gt2` ↔ `pulley_Y` |  | confirmed |
| M041 | concentric | `belt_Y_gt2` ↔ `idler_Y` |  | confirmed |
| M042 | belt | `belt_Y_gt2` ↔ `y_belt_spacer` | name = both belt ends held in the toothed clamp, grip_teeth_per_end = 6 | not measurable |
| M043 | coincident | `motor_mount_X` ↔ `extrusion_x_arm` |  | confirmed |
| M044 | coincident | `motor_X_front_bell` ↔ `motor_mount_X` |  | confirmed |
| M045 | revolute | `motor_X_shaft` ↔ `motor_X_front_bell` | name = X motor, axis = [0, 1, 0] | confirmed |
| M046 | concentric | `pulley_X` ↔ `motor_X_shaft` |  | confirmed |
| M047 | coincident | `belt_end_cap_X` ↔ `extrusion_x_arm` |  | confirmed |
| M048 | revolute | `idler_X` ↔ `M5x30_idler_X` | name = X idler, axis = [0, 1, 0] | confirmed |
| M049 | belt | `pulley_X` ↔ `idler_X` | name = X belt, 20T to 20T, belt = belt_X_gt2, ratio = 1.0, mm_per_rev = 40.0, loop_mm = 628.0 | not measurable |
| M050 | concentric | `belt_X_gt2` ↔ `pulley_X` |  | confirmed |
| M051 | concentric | `belt_X_gt2` ↔ `idler_X` |  | confirmed |
| M052 | belt | `belt_X_gt2` ↔ `toolhead_plate` | name = both belt ends held in the toothed clamp, grip_teeth_per_end = 6 | not measurable |
| M053 | coincident | `z_motor_mount` ↔ `extrusion_z_tower` |  | confirmed |
| M054 | coincident | `z_motor_mount` ↔ `extrusion_x_spine` |  | confirmed |
| M055 | coincident | `motor_Z_front_bell` ↔ `z_motor_mount` |  | confirmed |
| M056 | coincident | `z_top_cap` ↔ `extrusion_z_tower` | name = Z end stop | confirmed |
| M057 | revolute | `motor_Z_shaft` ↔ `motor_Z_front_bell` | name = Z motor, axis = [0, 0, 1] | confirmed |
| M058 | concentric | `coupler_5_8` ↔ `motor_Z_shaft` |  | confirmed |
| M059 | concentric | `leadscrew_TR8x2_250` ↔ `coupler_5_8` |  | confirmed |
| M060 | screw | `nut_TR8x2_brass` ↔ `leadscrew_TR8x2_250` | name = Z lead screw, axis = [0, 0, 1], lead_mm = 2.0, starts = 1, hand = right | not measurable |
| M061 | coincident | `nut_TR8x2_brass` ↔ `z_bracket` |  | confirmed |
| M062 | coincident | `carriage_Y` ↔ `y_belt_spacer` |  | confirmed |
| M063 | coincident | `y_belt_spacer` ↔ `y_tray_aluminium` |  | confirmed |
| M064 | coincident | `heated_bed_186` ↔ `pei_steel_sheet` |  | confirmed |
| M065 | distance | `y_tray_aluminium` ↔ `heated_bed_186` | name = two M3 nuts per corner, value_mm = 4.8 | confirmed |
| M066 | coincident | `carriage_X` ↔ `toolhead_plate` |  | confirmed |
| M067 | coincident | `hgx_housing` ↔ `toolhead_plate` |  | confirmed |
| M068 | coincident | `hotend_fan_4010` ↔ `hotend_clamp` |  | confirmed |
| M069 | coincident | `blower_5015` ↔ `part_duct` |  | confirmed |
| M070 | coincident | `probe_TL_Q5MC2` ↔ `toolhead_plate` |  | confirmed |
| M071 | coincident | `hgx_front_cover` ↔ `hgx_housing` |  | confirmed |
| M072 | coincident | `hgx_motor_nema14_round` ↔ `hgx_housing` |  | confirmed |
| M073 | concentric | `hotend_heatsink` ↔ `toolhead_plate` |  | confirmed |
| M074 | concentric | `hotend_heatsink` ↔ `hotend_clamp` |  | confirmed |
| M075 | concentric | `hotend_nozzle` ↔ `hotend_heatsink` |  | confirmed |
| M076 | concentric | `magnet_cowl_1` ↔ `magnet_plate_1` | name = cowl snap | confirmed |
| M077 | concentric | `magnet_cowl_2` ↔ `magnet_plate_2` | name = cowl snap | confirmed |
| M078 | revolute | `hgx_reduction_gear` ↔ `hgx_drive_shaft` | name = extruder, axis = [0, 1, 0] | confirmed |
| M079 | revolute | `hgx_drive_gear` ↔ `hgx_drive_shaft` | name = extruder, axis = [0, 1, 0] | confirmed |
| M080 | revolute | `hgx_idler_gear` ↔ `hgx_idler_shaft` | name = extruder, axis = [0, 1, 0] | confirmed |
| M081 | gear_ratio | `hgx_reduction_gear` ↔ `hgx_motor_pinion` | name = representative gears; set rotation_distance by calibration, ratio = 3.0 | not measurable |
| M082 | coincident | `psu_cradle_front` ↔ `extrusion_y_beam` |  | confirmed |
| M083 | coincident | `psu_cradle_rear` ↔ `extrusion_y_beam` |  | confirmed |
| M084 | coincident | `psu_lrs200_case` ↔ `psu_cradle_front` |  | confirmed |
| M085 | coincident | `psu_lrs200_case` ↔ `psu_cradle_rear` |  | confirmed |
| M086 | coincident | `mains_cover` ↔ `psu_cradle_front` |  | confirmed |
| M087 | coincident | `iec_inlet_body` ↔ `mains_cover` |  | confirmed |
| M088 | coincident | `mcu_tray` ↔ `extrusion_y_beam` |  | confirmed |
| M089 | coincident | `skr_pico_pcb` ↔ `mcu_tray` |  | confirmed |
| M090 | coincident | `mcu_lid` ↔ `skr_pico_pcb` |  | confirmed |
| M091 | coincident | `mcu_fan_4010` ↔ `mcu_lid` |  | confirmed |
| M092 | concentric | `M5x8_bracket_front_low_beam` ↔ `M5_Tnut_bracket_front_low_beam` | name = J29 | confirmed |
| M093 | concentric | `M5x8_bracket_front_low_spine` ↔ `M5_Tnut_bracket_front_low_spine` | name = J29 | confirmed |
| M094 | concentric | `M5x8_bracket_front_high_beam` ↔ `M5_Tnut_bracket_front_high_beam` | name = J29 | confirmed |
| M095 | concentric | `M5x8_bracket_front_high_spine` ↔ `M5_Tnut_bracket_front_high_spine` | name = J29 | confirmed |
| M096 | concentric | `M5x8_bracket_rear_low_beam` ↔ `M5_Tnut_bracket_rear_low_beam` | name = J29 | confirmed |
| M097 | concentric | `M5x8_bracket_rear_low_spine` ↔ `M5_Tnut_bracket_rear_low_spine` | name = J29 | confirmed |
| M098 | concentric | `M5x8_bracket_rear_high_beam` ↔ `M5_Tnut_bracket_rear_high_beam` | name = J29 | confirmed |
| M099 | concentric | `M5x8_bracket_rear_high_spine` ↔ `M5_Tnut_bracket_rear_high_spine` | name = J29 | confirmed |
| M100 | concentric | `M5x8_bracket_tower_up` ↔ `M5_Tnut_bracket_tower_up` | name = J29 | confirmed |
| M101 | concentric | `M5x8_bracket_tower_foot` ↔ `M5_Tnut_bracket_tower_foot` | name = J29 | confirmed |
| M102 | concentric | `M5x8_backplate_L1` ↔ `M5_Tnut_backplate_L1` | name = J01 | confirmed |
| M103 | concentric | `M5x8_backplate_L2` ↔ `M5_Tnut_backplate_L2` | name = J01 | confirmed |
| M104 | concentric | `M5x8_backplate_L3` ↔ `M5_Tnut_backplate_L3` | name = J01 | confirmed |
| M105 | concentric | `M5x8_backplate_L4` ↔ `M5_Tnut_backplate_L4` | name = J01 | confirmed |
| M106 | concentric | `M5x8_backplate_R1` ↔ `M5_Tnut_backplate_R1` | name = J01 | confirmed |
| M107 | concentric | `M5x8_backplate_R2` ↔ `M5_Tnut_backplate_R2` | name = J01 | confirmed |
| M108 | concentric | `M5x8_backplate_R3` ↔ `M5_Tnut_backplate_R3` | name = J01 | confirmed |
| M109 | concentric | `M5x8_backplate_R4` ↔ `M5_Tnut_backplate_R4` | name = J01 | confirmed |
| M110 | concentric | `M5x6_earth_psu_fg` ↔ `M5_Tnut_earth_psu_fg` | name = J12 | confirmed |
| M111 | concentric | `M5x6_earth_beam` ↔ `M5_Tnut_earth_beam` | name = J12 | confirmed |
| M112 | concentric | `M5x6_earth_spine_a` ↔ `M5_Tnut_earth_spine_a` | name = J12 | confirmed |
| M113 | concentric | `M5x6_earth_spine_b` ↔ `M5_Tnut_earth_spine_b` | name = J12 | confirmed |
| M114 | concentric | `M5x6_earth_tower` ↔ `M5_Tnut_earth_tower` | name = J12 | confirmed |
| M115 | concentric | `M5x8_foot_beam_front` ↔ `M5_Tnut_foot_beam_front` | name = J09 | confirmed |
| M116 | concentric | `M5x8_foot_beam_rear` ↔ `M5_Tnut_foot_beam_rear` | name = J09 | confirmed |
| M117 | concentric | `M5x8_foot_spine_left` ↔ `M5_Tnut_foot_spine_left` | name = J09 | confirmed |
| M118 | concentric | `M5x8_spool_arm_1` ↔ `M5_Tnut_spool_arm_1` | name = J07 | confirmed |
| M119 | concentric | `M5x8_spool_arm_2` ↔ `M5_Tnut_spool_arm_2` | name = J07 | confirmed |
| M120 | concentric | `M5x8_spool_arm_3` ↔ `M5_Tnut_spool_arm_3` | name = J07 | confirmed |
| M121 | concentric | `M5x8_spool_arm_4` ↔ `M5_Tnut_spool_arm_4` | name = J07 | confirmed |
| M122 | concentric | `M5x8_cradle_front_1` ↔ `M5_Tnut_cradle_front_1` | name = J05 | confirmed |
| M123 | concentric | `M5x8_cradle_front_2` ↔ `M5_Tnut_cradle_front_2` | name = J05 | confirmed |
| M124 | concentric | `M5x8_cradle_rear_1` ↔ `M5_Tnut_cradle_rear_1` | name = J05 | confirmed |
| M125 | concentric | `M5x8_cradle_rear_2` ↔ `M5_Tnut_cradle_rear_2` | name = J05 | confirmed |
| M126 | concentric | `M3x8_cover_L` ↔ `insert_m3_cover_L` | name = J26 | confirmed |
| M127 | concentric | `M3x8_cover_R` ↔ `insert_m3_cover_R` | name = J26 | confirmed |
| M128 | concentric | `M5x8_mcu_tray_1` ↔ `M5_Tnut_mcu_tray_1` | name = J06 | confirmed |
| M129 | concentric | `M5x8_mcu_tray_2` ↔ `M5_Tnut_mcu_tray_2` | name = J06 | confirmed |
| M130 | concentric | `M3x16_mcu_fan_1` ↔ `insert_m3_mcu_fan_1` | name = J22 | confirmed |
| M131 | concentric | `M3x16_mcu_fan_2` ↔ `insert_m3_mcu_fan_2` | name = J22 | confirmed |
| M132 | concentric | `M3x8_rail_Y_1` ↔ `M3_Tnut_rail_Y_1` | name = J13 | confirmed |
| M133 | concentric | `M3x8_rail_Y_2` ↔ `M3_Tnut_rail_Y_2` | name = J13 | confirmed |
| M134 | concentric | `M3x8_rail_Y_3` ↔ `M3_Tnut_rail_Y_3` | name = J13 | confirmed |
| M135 | concentric | `M3x8_rail_Y_4` ↔ `M3_Tnut_rail_Y_4` | name = J13 | confirmed |
| M136 | concentric | `M3x8_rail_Y_5` ↔ `M3_Tnut_rail_Y_5` | name = J13 | confirmed |
| M137 | concentric | `M3x8_motor_Y_1` ↔ `motor_Y_front_bell` | name = J17 | confirmed |
| M138 | concentric | `M3x8_motor_Y_2` ↔ `motor_Y_front_bell` | name = J17 | confirmed |
| M139 | concentric | `M3x8_motor_Y_3` ↔ `motor_Y_front_bell` | name = J17 | confirmed |
| M140 | concentric | `M3x8_motor_Y_4` ↔ `motor_Y_front_bell` | name = J17 | confirmed |
| M141 | concentric | `M5x8_mount_Y_1` ↔ `M5_Tnut_mount_Y_1` | name = J02 | confirmed |
| M142 | concentric | `M5x8_mount_Y_2` ↔ `M5_Tnut_mount_Y_2` | name = J02 | confirmed |
| M143 | concentric | `M5x8_mount_Y_3` ↔ `M5_Tnut_mount_Y_3` | name = J02 | confirmed |
| M144 | concentric | `M5x8_mount_Y_4` ↔ `M5_Tnut_mount_Y_4` | name = J02 | confirmed |
| M145 | concentric | `M5x8_cap_Y_1` ↔ `M5_Tnut_cap_Y_1` | name = J03 | confirmed |
| M146 | concentric | `M5x8_cap_Y_2` ↔ `M5_Tnut_cap_Y_2` | name = J03 | confirmed |
| M147 | concentric | `M3x8_rail_Z_1` ↔ `M3_Tnut_rail_Z_1` | name = J13 | confirmed |
| M148 | concentric | `M3x8_rail_Z_2` ↔ `M3_Tnut_rail_Z_2` | name = J13 | confirmed |
| M149 | concentric | `M3x8_rail_Z_3` ↔ `M3_Tnut_rail_Z_3` | name = J13 | confirmed |
| M150 | concentric | `M3x8_rail_Z_4` ↔ `M3_Tnut_rail_Z_4` | name = J13 | confirmed |
| M151 | concentric | `M3x8_rail_Z_5` ↔ `M3_Tnut_rail_Z_5` | name = J13 | confirmed |
| M152 | concentric | `M3x8_rail_Z_6` ↔ `M3_Tnut_rail_Z_6` | name = J13 | confirmed |
| M153 | concentric | `M3x8_motor_Z_1` ↔ `motor_Z_front_bell` | name = J17 | confirmed |
| M154 | concentric | `M3x8_motor_Z_2` ↔ `motor_Z_front_bell` | name = J17 | confirmed |
| M155 | concentric | `M3x8_motor_Z_3` ↔ `motor_Z_front_bell` | name = J17 | confirmed |
| M156 | concentric | `M3x8_motor_Z_4` ↔ `motor_Z_front_bell` | name = J17 | confirmed |
| M157 | concentric | `M5x8_zmount_tower_1` ↔ `M5_Tnut_zmount_tower_1` | name = J04 | confirmed |
| M158 | concentric | `M5x8_zmount_tower_2` ↔ `M5_Tnut_zmount_tower_2` | name = J04 | confirmed |
| M159 | concentric | `M5x8_zmount_spine_1` ↔ `M5_Tnut_zmount_spine_1` | name = J04 | confirmed |
| M160 | concentric | `M5x8_zmount_spine_2` ↔ `M5_Tnut_zmount_spine_2` | name = J04 | confirmed |
| M161 | concentric | `M5x8_z_top_cap_1` ↔ `M5_Tnut_z_top_cap_1` | name = J28 | confirmed |
| M162 | concentric | `M5x8_z_top_cap_2` ↔ `M5_Tnut_z_top_cap_2` | name = J28 | confirmed |
| M163 | concentric | `M5x8_z_top_cap_3` ↔ `M5_Tnut_z_top_cap_3` | name = J28 | confirmed |
| M164 | concentric | `M3x8_rail_X_1` ↔ `M3_Tnut_rail_X_1` | name = J13 | confirmed |
| M165 | concentric | `M3x8_rail_X_2` ↔ `M3_Tnut_rail_X_2` | name = J13 | confirmed |
| M166 | concentric | `M3x8_rail_X_3` ↔ `M3_Tnut_rail_X_3` | name = J13 | confirmed |
| M167 | concentric | `M3x8_rail_X_4` ↔ `M3_Tnut_rail_X_4` | name = J13 | confirmed |
| M168 | concentric | `M3x8_rail_X_5` ↔ `M3_Tnut_rail_X_5` | name = J13 | confirmed |
| M169 | concentric | `M3x8_motor_X_1` ↔ `motor_X_front_bell` | name = J17 | confirmed |
| M170 | concentric | `M3x8_motor_X_2` ↔ `motor_X_front_bell` | name = J17 | confirmed |
| M171 | concentric | `M3x8_motor_X_3` ↔ `motor_X_front_bell` | name = J17 | confirmed |
| M172 | concentric | `M3x8_motor_X_4` ↔ `motor_X_front_bell` | name = J17 | confirmed |
| M173 | concentric | `M5x8_mount_X_1` ↔ `M5_Tnut_mount_X_1` | name = J02 | confirmed |
| M174 | concentric | `M5x8_mount_X_2` ↔ `M5_Tnut_mount_X_2` | name = J02 | confirmed |
| M175 | concentric | `M5x8_mount_X_3` ↔ `M5_Tnut_mount_X_3` | name = J02 | confirmed |
| M176 | concentric | `M5x8_mount_X_4` ↔ `M5_Tnut_mount_X_4` | name = J02 | confirmed |
| M177 | concentric | `M5x8_cap_X_1` ↔ `M5_Tnut_cap_X_1` | name = J03 | confirmed |
| M178 | concentric | `M5x8_cap_X_2` ↔ `M5_Tnut_cap_X_2` | name = J03 | confirmed |
| M179 | concentric | `M5x12_arm_1` ↔ `M5_Tnut_arm_1` | name = J08 | confirmed |
| M180 | concentric | `M5x12_arm_2` ↔ `M5_Tnut_arm_2` | name = J08 | confirmed |
| M181 | concentric | `M5x12_arm_3` ↔ `M5_Tnut_arm_3` | name = J08 | confirmed |
| M182 | concentric | `M5x12_arm_4` ↔ `M5_Tnut_arm_4` | name = J08 | confirmed |
| M183 | concentric | `M3x12_extruder_L` ↔ `insert_m3_extruder_L` | name = J21 | confirmed |
| M184 | concentric | `M3x12_extruder_R` ↔ `insert_m3_extruder_R` | name = J21 | confirmed |
| M185 | concentric | `M3x16_hotend_fan_1` ↔ `insert_m3_hotend_fan_1` | name = J22 | confirmed |
| M186 | concentric | `M3x16_hotend_fan_2` ↔ `insert_m3_hotend_fan_2` | name = J22 | confirmed |
| M187 | concentric | `M3x20_blower_1` ↔ `insert_m3_blower_1` | name = J23 | confirmed |
| M188 | concentric | `M3x20_blower_2` ↔ `insert_m3_blower_2` | name = J23 | confirmed |
| M189 | concentric | `M3x8_cowl_lock` ↔ `insert_m3_cowl_lock` | name = J27 | confirmed |
| M190 | concentric | `M3x20_probe_1` ↔ `insert_m3_probe_1` | name = J24 | confirmed |
| M191 | concentric | `M3x20_probe_2` ↔ `insert_m3_probe_2` | name = J24 | confirmed |
| M192 | concentric | `M3x8_z_carriage_1` ↔ `carriage_Z_low` | name = J14 | confirmed |
| M193 | concentric | `M3x8_z_carriage_2` ↔ `carriage_Z_low` | name = J14 | confirmed |
| M194 | concentric | `M3x8_z_carriage_3` ↔ `carriage_Z_low` | name = J14 | confirmed |
| M195 | concentric | `M3x8_z_carriage_4` ↔ `carriage_Z_low` | name = J14 | confirmed |
| M196 | concentric | `M3x8_z_carriage_5` ↔ `carriage_Z_high` | name = J14 | confirmed |
| M197 | concentric | `M3x8_z_carriage_6` ↔ `carriage_Z_high` | name = J14 | confirmed |
| M198 | concentric | `M3x8_z_carriage_7` ↔ `carriage_Z_high` | name = J14 | confirmed |
| M199 | concentric | `M3x8_z_carriage_8` ↔ `carriage_Z_high` | name = J14 | confirmed |
| M200 | concentric | `M3x8_x_carriage_1` ↔ `carriage_X` | name = J15 | confirmed |
| M201 | concentric | `M3x16_znut_1` ↔ `M3_nyloc_znut_1` | name = J18 | confirmed |
| M202 | concentric | `M3x8_x_carriage_2` ↔ `carriage_X` | name = J15 | confirmed |
| M203 | concentric | `M3x16_znut_2` ↔ `M3_nyloc_znut_2` | name = J18 | confirmed |
| M204 | concentric | `M3x8_x_carriage_3` ↔ `carriage_X` | name = J15 | confirmed |
| M205 | concentric | `M3x16_znut_3` ↔ `M3_nyloc_znut_3` | name = J18 | confirmed |
| M206 | concentric | `M3x8_x_carriage_4` ↔ `carriage_X` | name = J15 | confirmed |
| M207 | concentric | `M3x16_znut_4` ↔ `M3_nyloc_znut_4` | name = J18 | confirmed |
| M208 | concentric | `M3x12_y_carriage_LF` ↔ `carriage_Y` | name = J16 | confirmed |
| M209 | concentric | `M3_washer_y_carriage_LF` ↔ `M3x12_y_carriage_LF` | name = J16 | confirmed |
| M210 | concentric | `M3x20csk_bed_LF` ↔ `M3_nyloc_bed_LF` | name = J19 | confirmed |
| M211 | concentric | `M3x12_y_carriage_LB` ↔ `carriage_Y` | name = J16 | confirmed |
| M212 | concentric | `M3_washer_y_carriage_LB` ↔ `M3x12_y_carriage_LB` | name = J16 | confirmed |
| M213 | concentric | `M3x20csk_bed_LB` ↔ `M3_nyloc_bed_LB` | name = J19 | confirmed |
| M214 | concentric | `M3x12_y_carriage_RF` ↔ `carriage_Y` | name = J16 | confirmed |
| M215 | concentric | `M3_washer_y_carriage_RF` ↔ `M3x12_y_carriage_RF` | name = J16 | confirmed |
| M216 | concentric | `M3x20csk_bed_RF` ↔ `M3_nyloc_bed_RF` | name = J19 | confirmed |
| M217 | concentric | `M3x12_y_carriage_RB` ↔ `carriage_Y` | name = J16 | confirmed |
| M218 | concentric | `M3_washer_y_carriage_RB` ↔ `M3x12_y_carriage_RB` | name = J16 | confirmed |
| M219 | concentric | `M3x20csk_bed_RB` ↔ `M3_nyloc_bed_RB` | name = J19 | confirmed |
| M220 | concentric | `M3x20_hotend_clamp_L` ↔ `M3_nyloc_hotend_L` | name = J20 | confirmed |
| M221 | concentric | `M3x20_hotend_clamp_R` ↔ `M3_nyloc_hotend_R` | name = J20 | confirmed |
| M222 | concentric | `M5x20_foot_cradle_front` ↔ `M5_nyloc_foot_cradle_front` | name = J10 | confirmed |
| M223 | concentric | `M5x20_foot_cradle_rear` ↔ `M5_nyloc_foot_cradle_rear` | name = J10 | confirmed |
| M224 | concentric | `M5x30_idler_X` ↔ `M5_nyloc_idler_X` | name = J11 | confirmed |
| M225 | concentric | `M5x30_idler_Y` ↔ `M5_nyloc_idler_Y` | name = J11 | confirmed |

*confirmed*: matching faces or axes were measured on the solids. *not measurable*: motion or ratio, taken as given.
