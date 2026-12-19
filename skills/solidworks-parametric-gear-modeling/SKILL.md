---
name: solidworks-parametric-gear-modeling
description: "Model engineering-correct involute spur gears / gear pairs in SolidWorks from Python: involute math, closed tooth contour, single-spline extrude + circular pattern, DIN 6885 keyway, root fillets, gear mates and center distance. Use for gears, gear pairs, gear train assemblies."
---

# Parametric involute spur gears in SolidWorks (Python COM)

Companion to `solidworks-com-automation` (attach/early-bind/units/spline
VARIANT/locale rules live there — read it first). This skill is the **gear
math + build order verified on this machine 2026-10-17** (SolidWorks 2026
SP02.1, model `models/gear_m3_z24.SLDPRT`, script
`scripts/04_gear_final.py`, log `logs/04_gear_final.log`).

Geometry generator (pure Python, no COM, deterministic):

```
B:\dsh office\sw_demo\lib\geom.py          # v1.0.0, math stdlib only
```

```python
import sys
sys.path.insert(0, r"B:\dsh office\sw_demo\lib")
import geom
info = geom.gear_tooth_profile_info(m=3, z=24, alpha_deg=20, fillet_radius=1.2)
pts  = info["points"]        # 47 (x, y) mm points, CLOSED (first == last), CCW
```

## 1. Involute math (all mm / degrees)

| quantity | formula |
|---|---|
| pitch radius | `r = m*z/2` |
| base radius | `rb = r*cos(alpha)` |
| tip radius | `ra = r + m` (addendum 1.0 m) |
| root radius | `rf = r - 1.25*m` (dedendum 1.25 m) |
| circular tooth thickness at pitch circle | `s = pi*m/2 - backlash` |
| half tooth angle at pitch circle | `psi_p = s/(2*r)` |
| half tooth angle at base circle | `psi_b = psi_p + inv(alpha)` |
| at radius `rr >= rb` | `psi(rr) = psi_p + inv(alpha) - inv(alpha_rr)`, `cos(alpha_rr)=rb/rr` |
| involute point (tooth frame, +X axis) | `x = rr*cos(psi(rr))`, `y = rr*sin(psi(rr))` |
| involute function | `inv(a) = tan(a) - a` |
| pitch angle | `tau = 360/z` degrees |
| center distance (pair) | `a = (d1 + d2)/2 = m*(z1 + z2)/2` |
| tip thickness check | `psi_tip > 0` else pointed tooth |

Valid ranges: standard full-depth 20° teeth need `z >= 17` to avoid undercut
(geometry stays valid below that, but the true trochoidal undercut is not
modelled — warn, never use z<17 for strength work). `rf < rb` for
`z < ~42`: the flank below the base circle is a **radial relief line**, which
is G1-tangent to the involute at `rb`; `rf > rb` for larger z and the involute
runs all the way to the root.

## 2. Tooth profile contract (do not change without re-verification)

For `m=3, z=24, alpha=20, fillet_radius=1.2`:

| item | value |
|---|---|
| points | **47** `(x, y)` mm per **one tooth pitch** |
| closed | `pts[0] == pts[-1]` **exactly** — pass the full 47-point list to `CreateSpline2` (repeat the first point; the 2nd API arg is `SimulateNaturalEnds`, NOT a closed flag) |
| winding | **CCW** (`geom.polygon_signed_area(pts) > 0`, +76.912 mm²) |
| one-pitch area | 76.912 mm² (full gear: 889 pts / 4009.085 mm²) |
| bbox | `(26.0254, -4.2095, 39.0000, 4.2095)` mm — verified in the SW sketch as `(26.03, -4.21, 39.0, 4.21)` |
| radii | `d_pitch 72, d_base 67.6579, d_tip 78, d_root 64.5`, `s_pitch 4.7124` |
| seam | starts/ends at the **root-gap centre** on the root circle |
| inner closure arc | radius **26.25 mm** (= `r_root - 6`) — the one-tooth extrusion must OVERLAP the blank/hub, so its inner arc is below the hub radius |
| segments | `info["segments"]` = `root_arc_neg, fillet_neg, relief_neg, flank_neg, tip_arc, flank_pos, relief_pos, fillet_pos, root_arc_pos, radial_in_pos, inner_arc` with point-index ranges (rebuild as separate entities if a single spline kinks) |

Key functions: `gear_params(...)`, `gear_tooth_profile(...)`,
`gear_tooth_profile_info(...)`, `gear_full_outline(...)`,
`gear_involute_points(p)`, `keyway_dims(shaft_d)`,
`keyway_profile(shaft_d, bore_d)`.

## 3. Verified build order (SP02.1, `04_gear_final.py`)

Feature names from the verified run are in brackets; total 33 features,
**1 body**, 23 s.

1. **Equations** (can be added last; verified): global variables
   `m, z, alpha, b, hub_d, hub_len, bore_d, tooth_fillet, backlash` via
   `EquationMgr.Add2(-1, '"m" = 3', True)`; dimension links
   `'"D1@<feature name>" = "b"'`. Global names are case-sensitive.
2. **Blank disc** [`凸台-拉伸1`] — Front plane, circle Ø `2*rf` (64.5), extrude
   blind `b` = 24 mm.
3. **One tooth** [`凸台-拉伸2`] — Front plane, ONE closed spline through the
   47-point profile (explicit `VARIANT(VT_ARRAY|VT_R8, tuple)`), extrude blind
   `b`, **merge ON**. The spline must be non-`None`.
4. **Hub** [`凸台-拉伸3`] — sketch **on the top face of the blank** (point
   `(0, 0, b)` mm, `SelectByID2("", "FACE", ...)`), circle Ø `hub_d`, extrude
   `hub_len - b` (16 mm for hub_len 40) upward, merge ON. Verified values:
   `hub_d = 56, hub_len = 40` → hub protrudes 16 mm above the 24 mm face.
5. **Circular pattern (teeth)** [`阵列(圆周)1`] — clear selection, select the
   **tooth feature with mark=4**, select a point on the **hub's cylindrical
   face** (e.g. `(hub_d/2, 0, b + 5)` mm) with **mark=1**, then
   `FeatureCircularPattern4(z, radians(360), False, "NULL",
   geometry_pattern=False, True, False)` — **7 args**, `VaryInstance` last.
   A circular EDGE as axis is fragile; the hub cylinder face is stable.
6. **Bore** [`切除-拉伸1`] — Front plane, circle Ø `bore_d` (20), `FeatureCut4`
   through-all **both directions** (`sd=False`, `T1=T2=swEndCondThroughAll=1`).
7. **Keyway** [`切除-拉伸2`] — Front plane, closed 4-line rect in the
   bore-centred frame: `(-kw/2, r-1) (kw/2, r-1) (kw/2, r+t2) (-kw/2, r+t2)`
   with `r = bore_d/2`; the `r-1` start makes the profile **overlap the bore**
   (tangent fails). Same both-direction through-all cut.
8. **Lightening holes** (optional but verified, nice look) [`切除-拉伸3`] —
   Front plane, circle Ø `light_hole_d` (8) at `(light_hole_r, 0)` = (19, 0),
   both-direction through-all cut; then **second circular pattern**
   [`阵列(圆周)2`] of that cut, `light_holes` = 6, same hub-face axis (marks 4/1).
9. **Fillet** [`圆角1`] — select the edge at `(hub_d/2, 0, b)`
   (`select_edge_at`) and `FeatureFillet3(195, r, 0,0,0,0,0,
   pythoncom.Empty x7)` with `fillet_hub` = 2.0 mm. This is the hub/disc
   junction fillet; the tooth root fillet is already in the spline.
10. **Material** — `IPartDoc.SetMaterialPropertyName2("", "solidworks materials.sldmat",
    "普通碳钢")`, `EditRebuild3()`.
11. **Save/export/screenshot** — `Extension.SaveAs(path, 0,
    swSaveAsOptions_Silent=1, None, 0, 0)` → verified `(True, 0, 0)`;
    STEP/STL by extension; screenshots via `doc.SaveBMP(..., 1800, 1100)` +
    Pillow.

## 4. Recommended parameter set (verified model)

| parameter | value | note |
|---|---|---|
| `m` | 3.0 | module |
| `z` | 24 | teeth |
| `alpha` | 20° | pressure angle |
| `b` | 24.0 | face width |
| `hub_d` / `hub_len` | 56.0 / 40.0 | hub Ø56, 16 mm above the blank face |
| `bore_d` | 20.0 | bore |
| `key_w` / `key_t2` | 6.0 / 2.8 | DIN 6885 for Ø20 |
| `light_hole_d` / `light_hole_r` / `light_holes` | 8.0 / 19.0 / 6 | lightening holes |
| `fillet_hub` | 2.0 | hub/disc junction fillet |
| `tooth_fillet` | 1.2 | spline root fillet (2.0 is geometrically infeasible) |

(Library `lib/PARAMS.json` lists a variant with `hub_d=60, hub_len=34` and the
hub extruded from the Front plane with a −5 mm offset — both are valid; the
values above are the ones actually built and verified in SW.)

## 5. Keyway DIN 6885 (hub cut)

| shaft d range | b | h | t1 (shaft) | t2 (hub) |
|---|---|---|---|---|
| 12–17 | 5 | 5 | 3.0 | 2.3 |
| **17–22** | **6** | **6** | **3.5** | **2.8** |
| 22–30 | 8 | 7 | 4.0 | 3.3 |
| 30–38 | 10 | 8 | 5.0 | 3.3 |
| 38–44 | 12 | 8 | 5.0 | 3.3 |
| 44–50 | 14 | 9 | 5.5 | 3.8 |

Ø20 → **6 × 6 key, hub depth t2 = 2.8 mm** (keyway bottom at `12.8` from the
bore centre; shaft slot depth t1 = 3.5 → bottom at `6.5`). Hub cut profile must
start inside the bore (e.g. `y = 10 - 1 = 9` mm), not tangent to it.

## 6. Gear pair / center distance

Same module and pressure angle on both gears; second gear = same `geom` call
with the other `z`.

| pair | d1 | d2 | center distance `a = m(z1+z2)/2` | ratio |
|---|---|---|---|---|
| z1=24, z2=18 (pinion, verified model `pinion_m3_z18.SLDPRT`) | 72 | 54 | **63.0 mm** | 4:3 |
| z1=24, z2=48 | 72 | 144 | 108.0 mm | 1:2 |

`geom.gear_params(m, 18, 20)` gives tip 60 / root 46.5 for the pinion. In the
assembly, place each gear on its own shaft axis with the axes **parallel** and
at exactly `a`; face planes at the desired axial offset.

### Gear mate (API-documented — NOT yet verified end-to-end here)

`IAssemblyDoc.AddMate5` (15 args, returns `(mate, ErrorStatus)`):

```
AddMate5(MateTypeFromEnum, AlignFromEnum, Flip,
         Distance, DistanceAbsUpperLimit, DistanceAbsLowerLimit,
         GearRatioNumerator, GearRatioDenominator,
         Angle, AngleAbsUpperLimit, AngleAbsLowerLimit,
         ForPositioningOnly, LockRotation, WidthMateOption, ErrorStatus)
```

Recipe: preselect the **two cylindrical faces** (the two gear bores / pitch
cylinders) in the assembly, then
`AddMate5(swMateGEAR=10, 0, False, 0, 0, 0, z1, z2, 0, 0, 0, False, False, 0, 0)`
— the ratio is the 7th/8th argument (`z1`, `z2`). `Mate2` does not exist in
2026; editing an existing mate uses `EditMate2`, or create with
`CreateMate(IMateData)`.

**Status (updated):** assembly *component insertion is now verified* — the fix is
`ISldWorks.OpenDoc6` each part before `AddComponent5`, and pass the desired
**bounding-box centre** as X/Y/Z (see `solidworks-com-automation` §13). Verified
2026-10-17: 5 components (base plate + 2 shafts + gear z24 + pinion z18) inserted
at exact positions, plate fixed, 4 mates created (2 coincident + 2 distance);
`swMateCONCENTRIC` and `swMateGEAR` returned `(None, 0)` on this build, so the
**gear mate remains unverified** — components were positioned numerically at
`a = 63.0 mm` instead. Do not claim a *verified* gear mate until AddMate5 with
`swMateGEAR=10` returns an `IMate2`.

* Pinion note: **z=18 extrudes fine, z=16 does not** — the single closed spline
  through the tooth contour fails (returns `None`) for z=16 but works for z=18/20/24.
  Use z≥18 for a patterned pinion, or switch to the segmented contour.
* The z=24 gear + z=18 pinion pair at a=63 mm with b=24/18 and mid-face offset is
  exactly what `scripts/08_make_parts.py` + `scripts/09_assembly_final.py` build.

## 7. Verification (never report a gear as done without these)

1. `python "B:\dsh office\sw_demo\lib\test_geom.py"` → exit 0,
   `ALL TESTS PASSED (20/20 checks)` (validates closed/simple/CCW tooth
   profile, area, 24 tip lands, radii ordering, no NaN).
2. Expected verified numbers for m=3 z=24 b=24 hub 56/40 with 6×Ø8 holes:
   **1 body**, **33 features**, volume **1.18518e-4 m³ = 118,518 mm³**.
   Steel (7850 kg/m³) → ≈ **0.93 kg**; in-session `CreateMassProperty().Mass`
   reads `1.18518e-4` (density 1) until save+reopen — check the volume first,
   then mass after reopen.
3. Spline bbox in the SW sketch ≈ `(26.03, -4.21) … (39.0, 4.21)` mm — if it
   is empty or `None`, the VARIANT/closed-point contract was violated.
4. Save tuple `(True, 0, 0)`; STEP ≈ 820 KB, STL ≈ 376 KB for this gear.
5. Screenshot isometric + front: count z teeth, keyway in the hub, lightening
   holes, no gap between tooth roots and disc.
6. Axial sanity: `b` face width, hub protrusion 16 mm above it; tip Ø78 /
   root Ø64.5 / pitch Ø72 / bore Ø20 on the drawing.

## 8. Anti-patterns (each one already bit us)

- **One tooth that only touches the blank** → no merge / pattern failure. The
  tooth contour's inner arc at r = 26.25 must be **inside** the hub r = 28 and
  the blank rf = 32.25 (overlap, not tangency).
- **Tangent keyway/bore profile** → cut silently does nothing. Start ≥1 mm
  inside the bore.
- **Circular edge as pattern axis** → fragile; use the hub's cylindrical FACE
  with mark=1.
- **Single-direction through-all cut from a Front-plane sketch** → returns
  `None`; always cut both directions (`Sd=False`, T1=T2=1).
- **Root fillet 2.0 mm** on m=3/z=24 at x=0: geometrically impossible (overruns
  the tooth gap). The library clamps to max 1.561 mm and warns; use **1.2 mm**.
- **Ignoring the base-circle caveat**: z=24 has root circle below base circle
  (Ø64.5 < Ø67.658); the flank below base is a radial relief line. A single
  spline through the whole profile is a close approximation — if it kinks,
  rebuild from `info["segments"]` (2 flank splines + arcs + lines).
- **z < 17** without noting the undercut warning → do not claim a correct
  involute gear.
- **Trusting in-session mass/density** before save+reopen.
- **mm passed to the API** — `CreateLine(0,0,0, 72,0,0)` draws a 72-metre
  line. Divide mm by 1000 (use the `sh.mm()` helper).
- **More than one tooth per sketch** works (`gear_full_outline`, 889 pts) but
  is slow and defeats the pattern feature — use one tooth + circular pattern.

## 9. Spline call, exactly

```python
from win32com.client import VARIANT
import pythoncom

flat = [c for (x, y) in geom.gear_tooth_profile(
            m=3, z=24, alpha_deg=20, fillet_radius=1.2)   # already closed
        for c in (x / 1000.0, y / 1000.0, 0.0)]
data = VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, tuple(flat))
seg = doc.SketchManager.CreateSpline2(data, True)   # must not be None
```

Then extrude blind `b/1000` m, merge ON, and pattern with
`FeatureCircularPattern4` exactly as in §3.5 (7 args; seed mark=4, hub
cylindrical face mark=1). If `CreateSpline2` returns `None`, the array is not a
real `VARIANT` or the closed point list was altered — it fails silently.
