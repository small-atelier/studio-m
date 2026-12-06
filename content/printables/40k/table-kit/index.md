---
title: "40K Table Kit: Tokens & Box"
date: 2026-12-06
draft: false
tags: ["3d-printing", "warhammer", "warhammer-40k", "multi-material"]
---

{{< lead >}}
One box per table for Warhammer 40,000 (11th edition), shared by both players and usable with any army: state tokens, objective control and operation markers, wound trays, a dice well, and a lid that doubles as a dice tray.
{{< /lead >}}

{{< figure src="gallery/box_base_only.png" caption="Box open: square wells on the left, tray wells on the right, two hex wells on each long wall, dice well in the center" >}}

---

The kit covers what a 40K game needs to track on the table but can't be seen from the models: which units advanced or fell back this turn, which are at half-strength or battle-shocked, who controls each objective and whether it's secured, and where the mission's operation markers are. Abilities printed on a datasheet don't get tokens; they're always true and the datasheet already says so.

Every token is two-colour, double-sided, 3mm thick, with the icon inlaid flush on both faces. The icons are [Lucide](https://lucide.dev) line icons, chosen for strokes thick enough to print cleanly at 17mm.

## What's in the kit

**Hex tokens** (33mm, the Spearhead kits' hex): one icon per face. Each goes beside the unit or on the objective it marks.

| Token | Front | Back | Print | Use |
|---|---|---|---|---|
| Movement | Advanced (») | Fell Back (↶) | ×6 | Beside a unit that advanced or fell back - it can't shoot or charge this turn. Clear at the end of the turn. |
| Shock | Half-strength (◐) | Battle-shocked (skull) | ×6 | Mark a unit as it drops to half-strength. In the Command phase it takes a battle-shock test: flip it on a fail, remove it when the unit recovers. |
| Stance | Stationary (anchor) | Hidden (crossed eye) | ×6 | Stationary for Indirect Fire units that didn't move; Hidden for a unit that made no ranged attacks this turn or the last. |
| Control | Attacker (sword) | Defender (shield) | ×6 | On an objective, the controlling player's side up. Flip it when control changes. |

**Square tokens** (30mm):

| Token | Front | Back | Print | Use |
|---|---|---|---|---|
| Secured | Padlock | Padlock | ×4 | Stacked on a control token: the objective stays with that player with no models in range, until the opponent takes it. |
| Operation 1-5 | Sword + number | Shield + number | ×2 of each | The mission deck's operation markers. Each player places theirs with their own side up; the mission card says what a marker means. The number names it: "I'm removing your 3". |

Two of each number means both players can have the same number out at once. Five per player covers the most any mission card places.

**Wound trays:** the arrow-shaped tray from the Spearhead kits, sized for 12mm d6, with a filled heart on the arrowhead. The die shows the damage on the unit's currently wounded model, and the arrow points at the unit.

| Tray | Size | Print | Use |
|---|---|---|---|
| Single | 18×36×6.5mm, one die | ×2 | Characters and small vehicles |
| Double | 33.4×36×6.5mm, two dice | ×1 | Models with more than 6 wounds - read the two dice together, up to 12 |

{{< carousel images="gallery/*" aspectRatio="1-1" interval="3000" >}}

## The box

The box has the same footprint and lid as the Spearhead boxes (165.5×131.2×24.5mm) but its own layout instead of the card slot, mirrored front to back. Every well is 22mm deep; a token well holds a stack of 7.

| Well | Holds | Lift notch |
|---|---|---|
| Back and front wall, 2 hex wells each | Movement, Shock, Stance, Control (6 each) | Back / front wall |
| Left wall, 3 square wells | Secured (4), Operations 1-5 per player (5 + 5) | Left wall |
| Right wall, 3 tray wells | Single, double, single - tips pointing in | Right wall |
| Center, dice well (85×51mm) | Loose dice | None - dice would roll out; tip them out |

The underside carries the Mythos logo, inlaid flush.

{{< figure src="gallery/box_base_underside.png" caption="Underside: Mythos logo" >}}

**Lid:** it slips over the base with a full-height skirt and carries the Mythos logo on top, the same as the underside. The inside face carries a dice icon: flip the lid over and it's a dice tray.

{{< figure src="gallery/box_lid_top_face.png" caption="Lid top: Mythos logo" >}}

{{< figure src="gallery/box_lid_as_dice_tray.png" caption="Lid flipped over as a dice tray" >}}

## Downloads

Each piece comes as a base + inlay STL pair and an `_anycubic.3mf` (Anycubic Slicer Next's own per-part filament metadata); the box parts also have a plain `.3mf`. Everything prints in two colours, black base in slot 1 and white inlay in slot 2 - set `BASE_EXTRUDER_SLOT`/`INLAY_EXTRUDER_SLOT` in the scripts to whatever's loaded, or swap the filaments in the slicer.

**Hex tokens** (×6 each):

- Movement — [base](downloads/movement_base.stl) · [inlay](downloads/movement_inlay.stl) · [Anycubic 3MF](downloads/movement_anycubic.3mf)
- Shock — [base](downloads/shock_base.stl) · [inlay](downloads/shock_inlay.stl) · [Anycubic 3MF](downloads/shock_anycubic.3mf)
- Stance — [base](downloads/stance_base.stl) · [inlay](downloads/stance_inlay.stl) · [Anycubic 3MF](downloads/stance_anycubic.3mf)
- Control — [base](downloads/control_base.stl) · [inlay](downloads/control_inlay.stl) · [Anycubic 3MF](downloads/control_anycubic.3mf)

**Square tokens:**

- Secured (×4) — [base](downloads/secured_base.stl) · [inlay](downloads/secured_inlay.stl) · [Anycubic 3MF](downloads/secured_anycubic.3mf)
- Operation 1 (×2) — [base](downloads/operation_1_base.stl) · [inlay](downloads/operation_1_inlay.stl) · [Anycubic 3MF](downloads/operation_1_anycubic.3mf)
- Operation 2 (×2) — [base](downloads/operation_2_base.stl) · [inlay](downloads/operation_2_inlay.stl) · [Anycubic 3MF](downloads/operation_2_anycubic.3mf)
- Operation 3 (×2) — [base](downloads/operation_3_base.stl) · [inlay](downloads/operation_3_inlay.stl) · [Anycubic 3MF](downloads/operation_3_anycubic.3mf)
- Operation 4 (×2) — [base](downloads/operation_4_base.stl) · [inlay](downloads/operation_4_inlay.stl) · [Anycubic 3MF](downloads/operation_4_anycubic.3mf)
- Operation 5 (×2) — [base](downloads/operation_5_base.stl) · [inlay](downloads/operation_5_inlay.stl) · [Anycubic 3MF](downloads/operation_5_anycubic.3mf)

**Trays:**

- Single (×2) — [base](downloads/wound_tray_base.stl) · [inlay](downloads/wound_tray_inlay.stl) · [Anycubic 3MF](downloads/wound_tray_anycubic.3mf)
- Double (×1) — [base](downloads/wound_tray_double_base.stl) · [inlay](downloads/wound_tray_double_inlay.stl) · [Anycubic 3MF](downloads/wound_tray_double_anycubic.3mf)

**Box:**

- Base — [base](downloads/box_base_base.stl) · [inlay](downloads/box_base_inlay.stl) · [Anycubic 3MF](downloads/box_base_anycubic.3mf) · [plain 3MF](downloads/box_base.3mf)
- Lid — [base](downloads/box_lid_base.stl) · [inlay](downloads/box_lid_inlay.stl) · [Anycubic 3MF](downloads/box_lid_anycubic.3mf) · [plain 3MF](downloads/box_lid.3mf)

**Scripts** (Blender, headless) for adjusting sizes or counts: [build_w40k_table_tokens.py]({{< script "army-tokens/build_w40k_table_tokens.py" >}}) · [build_spearhead_box.py]({{< script "spearhead-box/build_spearhead_box.py" >}}) (`-- --force w40k_table`) · [extract_icon_contours.py]({{< script "icon-trace/extract_icon_contours.py" >}})

**Icon contours** (the scripts read them by relative path, so keep the folder layout from these URLs): [w40k_lc_chevrons-right_contours.json]({{< script "assets/icons/w40k_lc_chevrons-right_contours.json" >}}) · [w40k_lc_undo-2_contours.json]({{< script "assets/icons/w40k_lc_undo-2_contours.json" >}}) · [w40k_lc_half_contours.json]({{< script "assets/icons/w40k_lc_half_contours.json" >}}) · [w40k_lc_skull_contours.json]({{< script "assets/icons/w40k_lc_skull_contours.json" >}}) · [w40k_lc_anchor_contours.json]({{< script "assets/icons/w40k_lc_anchor_contours.json" >}}) · [w40k_lc_eye-off_contours.json]({{< script "assets/icons/w40k_lc_eye-off_contours.json" >}}) · [w40k_lc_sword_contours.json]({{< script "assets/icons/w40k_lc_sword_contours.json" >}}) · [w40k_lc_shield_contours.json]({{< script "assets/icons/w40k_lc_shield_contours.json" >}}) · [w40k_lc_lock_contours.json]({{< script "assets/icons/w40k_lc_lock_contours.json" >}}) · [w40k_lc_heart_contours.json]({{< script "assets/icons/w40k_lc_heart_contours.json" >}}) · [dice_roll_contours.json]({{< script "assets/icons/dice_roll_contours.json" >}}) · [logo_contours_v5.json]({{< script "card-stand/logo_contours_v5.json" >}})

## Rules

- [Core rules, 11th edition (Wahapedia)](https://wahapedia.ru/wh40k11ed/the-rules/core-rules/)
- [Chapter Approved Mission Deck 2026-27 (Wahapedia)](https://wahapedia.ru/wh40k11ed/the-rules/mission-deck-2026-27/)
