---
name: solidworks-com-automation
description: "Drive SolidWorks 2026 (SP02.1) from Python with pywin32 COM: attach/early-bind, sketches, features, patterns, saves/exports, screenshots, and the 2026-specific API quirks. Use whenever an agent must build or edit SolidWorks parts/assemblies/drawings from code on this machine."
---

# SolidWorks 2026 COM automation (Python / pywin32)

Verified on **this machine, 2026-10-17** (SolidWorks 2026 SP02.1 34.2.1,
Python 3.11 + pywin32 from the hermes venv). TLB-introspected signatures:
`B:\dsh office\sw_demo\docs\api_scan.md`; verified helper layer:
`B:\dsh office\sw_demo\scripts\swhelpers.py` — reuse it instead of re-deriving
the API.

## 0. What is verified end-to-end here (and what is not)

| workflow | status |
|---|---|
| attach + early binding, part template, mm units | **verified** |
| lines/arcs/circles/closed spline (VARIANT), extrude, cut through-all, fillet, chamfer, revolve | **verified** |
| circular pattern (marks 4/1, cylindrical-face axis), material, equations, `CreateMassProperty`, `SaveAs` SLDPRT/STEP/STL, `SaveBMP` screenshots | **verified** |
| assembly component insert (`AddComponent5`) | **verified** — the file must be pre-loaded with `ISldWorks.OpenDoc6` first; X/Y/Z position the component's **bounding-box centre** |
| mates (`AddMate5`) | **partly verified** — coincident + distance mates created OK; `swMateCONCENTRIC` / `swMateGEAR` returned `None` (errorStatus 0) on 2026-10-17 |
| drawing: 3 standard views + isometric from a part, A3 GB sheet, PDF export | **verified** — `CreateDrawViewFromModelView3(ModelPath, <localised view name>, x, y, z)`: view names must come from `IModelDoc2.GetModelViewNames()` (Chinese install: `*前视`, `*上视`, `*右视`, `*等轴测`) |
| BOM table | not verified |

## 1. Environment

| item | value |
|---|---|
| SolidWorks install | `D:\sw\sw2026\SOLIDWORKS\` (`SLDWORKS.exe` 34.2.1.0002, `sldworks.tlb`, `swconst.tlb`) |
| Python | `C:\Users\31037\AppData\Local\hermes\hermes-agent\venv\Scripts\python.exe` (3.11, pywin32) |
| Templates | `C:\ProgramData\SOLIDWORKS\SOLIDWORKS 2026\templates\` — `gb_part.prtdot`, `gb_assembly.asmdot`, `gb_a0.drwdot`, … |
| Material DB | referenced by name only: `"solidworks materials.sldmat"` |
| Enum constants | `B:\dsh office\sw_demo\docs\swconst.py` (pure ints, no COM) |

Attach only — do **not** launch SolidWorks unless the task explicitly allows it.

## 2. Bootstrap (early binding) — the one step that makes everything work

```python
import sys
sys.coinit_flags = 2                       # STA - required for SolidWorks COM
import win32com.client.gencache as gencache

APP_CLSID = "{666AAEE2-7A21-40FC-B768-2078840A88C3}"   # SldWorks.Application
_mod = gencache.GetClassForCLSID(APP_CLSID)
app = _mod()                               # attaches to the running instance
```

One-off makepy (already done on this machine 2026-10-17):

```
python -m win32com.client.makepy "D:\sw\sw2026\SOLIDWORKS\sldworks.tlb"
python -m win32com.client.makepy "D:\sw\sw2026\SOLIDWORKS\swconst.tlb"
```

* `gencache.EnsureDispatch(...)` / `Dispatch("SldWorks.Application")` fails here
  with *"can not automate the makepy process"* — do not use it.
* **Cast every returned object to its early-bound interface** through the raw
  `_oleobj_`; that is what makes `Extension.SelectByID2`, 0-argument methods
  and `IPartDoc.GetBodies2` behave:

```python
def ole(obj):
    return obj._oleobj_

def as_iface(obj, name):                    # name = "IModelDoc2", "IPartDoc", ...
    return getattr(_mod, name)(ole(obj))
```

Chain: `raw = app.NewDocument(tmpl, 0, 0, 0)` →
`doc = as_iface(raw, "IModelDoc2")` → `part = as_iface(doc, "IPartDoc")`.

## 3. Units

**All API lengths are metres, angles radians**, regardless of display units.
A 20 mm edge is `0.020`. Helpers: `mm(v)=v/1000.0`, `deg(v)=radians(v)`.

```python
doc.Extension.SetUserPreferenceInteger(47, 0, 0)   # swUnitsLinear=47 -> swMM=0
doc.Extension.SetUserPreferenceInteger(int(C.swUnitsLinearDecimalPlaces), 0, 2)
doc.Extension.SetUserPreferenceInteger(int(C.swUnitsAngular), 0, 0)
```

Useful enum values (from `docs/swconst.py`): `swUnitsLinear=47, swMM=0,
swEndCondBlind=0, swEndCondThroughAll=1, swStartSketchPlane=0,
swStartOffset=3, swMateGEAR=10, swSaveAsCurrentVersion=0,
swSaveAsOptions_Silent=1, swIsometricView=7, swDocPART=1, swDocASSEMBLY=2`.

## 4. Sketching

```python
doc.Extension.SelectByID2(plane_name, "PLANE", 0, 0, 0, False, 0, None, 0)
doc.SketchManager.InsertSketch(True)          # enter sketch
sk = doc.SketchManager.ActiveSketch
line   = doc.SketchManager.CreateLine(x1, y1, z1, x2, y2, z2)      # metres
circle = doc.SketchManager.CreateCircleByRadius(cx, cy, 0, radius)
arc    = doc.SketchManager.CreateArc(cx, cy, cz, x1, y1, z1, x2, y2, z2, direction)  # +1 CCW
doc.SketchManager.InsertSketch(True)          # exit sketch (+rebuild)
```

Set `doc.SketchManager.AddToDB = True` for headless batch creation.

### 4.1 CreateSpline2 — closed profile, exact call

`CreateSpline2(PointData, SimulateNaturalEnds)`: the 2nd arg is **not** a
"closed" flag. A closed spline is produced by passing the point list **with the
first point repeated as the last point** (all 47 points of the gear profile,
not 46). The point array must be an explicit SAFEARRAY VARIANT or the call
**silently returns `None`** (plain `list`/`tuple`/`array('d')` all fail):

```python
from win32com.client import VARIANT
import pythoncom

def arr_d(values):
    return VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, tuple(values))

def sketch_spline(sm, pts_mm, z=0.0, natural_ends=True):
    """pts_mm is the CLOSED list (first == last included)."""
    flat = []
    for x, y in pts_mm:
        flat += [x / 1000.0, y / 1000.0, z]
    return sm.CreateSpline2(arr_d(flat), natural_ends)   # must be non-None
```

A spline created this way joins existing sketch lines/arcs fine (build a
closed contour from line + spline + arc segments).

### 4.2 Localized planes — walk the tree, never hard-code names

Chinese UI: `前视基准面` / `上视基准面` / `右视基准面`. Verified approach:

```python
def features(doc):
    feat = doc.FirstFeature()          # or list(doc.FeatureManager.GetFeatures(False))
    out = []
    while feat is not None:
        out.append(feat)
        feat = feat.GetNextFeature()
    return out

def planes(doc):
    ps = [f for f in features(doc) if f.GetTypeName2() == "RefPlane"]
    return {"front": ps[0], "top": ps[1], "right": ps[2]}   # creation order

def select_plane(doc, which):
    doc.ClearSelection2(True)
    return bool(planes(doc)[which].Select2(False, 0))
```

`GetTypeName2()` also gives `"Extrusion"`, `"Cut"`, `"CirPattern"`, `"Fillet"`.

## 5. Selection helper

```python
def sel(doc, name, typ, x=0.0, y=0.0, z=0.0, append=False, mark=0):
    """Extension.SelectByID2 with the 9-arg 2026 signature; coordinates METRES.
    Empty name + 'FACE'/'EDGE' + a point on it = point selection."""
    return bool(doc.Extension.SelectByID2(name, typ, float(x), float(y), float(z),
                                          bool(append), int(mark), None, 0))
```

`doc.ClearSelection2(True)` before each new selection set. Marks are the only
way to tell SolidWorks which selected object plays which role.

## 6. Features (verified 2026 signatures)

### 6.1 Extrude (boss) — `FeatureExtrusion3`, 23 args

```python
def extrude(doc, depth_mm, t1=0, t2=0, sd=True, flip=False, merge=True,
            draft_deg=0.0, start_cond=0):        # t=0 blind; start_cond 0 = sketch plane
    fm = doc.FeatureManager
    return fm.FeatureExtrusion3(
        bool(sd), bool(flip), False,
        int(t1), int(t2),
        depth_mm / 1000.0, 0.0,
        False, False, False, False,
        math.radians(draft_deg), 0.0,
        False, False, False, False,
        bool(merge), True, True,
        int(start_cond), 0.0,
        False)
```

Signature: `(Sd, Flip, Dir, T1, T2, D1, D2, Dchk1, Dchk2, Ddir1, Ddir2,
Dang1, Dang2, OffsetReverse1, OffsetReverse2, TranslateSurface1,
TranslateSurface2, Merge, UseFeatScope, UseAutoSelect, T0, StartOffset,
FlipStartOffset)`. Depths metres, draft angles radians, `T0` = start condition
(`swStartSketchPlane=0`, `swStartOffset=3`). `FeatureExtrusion4` does not exist.

### 6.2 Cut — `FeatureCut4` (27 args), through-all BOTH directions

```python
def cut(doc, depth_mm=0.0, through_all=True, sd=False, merge=True,
        t2_through=None, start_cond=0):
    fm = doc.FeatureManager
    t1 = 1 if through_all else 0                    # swEndCondThroughAll=1
    d1 = 0.0 if through_all else depth_mm / 1000.0
    if t2_through is None:
        t2 = 1 if (through_all and not sd) else 0
    else:
        t2 = 1 if t2_through else 0
    return fm.FeatureCut4(
        bool(sd), False, False, int(t1), int(t2),
        d1, 0.0,
        False, False, False, False,
        0.0, 0.0,
        False, False, False, False,
        False,                       # NormalCut
        bool(merge), True,
        False, False, False,         # AssemblyFeatureScope / AutoSelectComponents / PropagateFeatureToParts
        int(start_cond), 0.0,
        False, False)                # FlipStartOffset, OptimizeGeometry
```

- **Through-all cut from a Front-plane sketch MUST use `Sd=False` (both
  directions)**; a single-direction through-all cut silently produces no
  feature. (`T1=T2=1`.)
- Keyway/notch profiles must **overlap** the bore/edge they cut (start ~1 mm
  inside the hole). A profile only tangent to the hole fails.
- Blind cut: `t1=0`, `d1` = depth, `sd=True`.

### 6.3 Revolve — `FeatureRevolve2` (20 args)

```python
fm.FeatureRevolve2(True, True, False, is_cut, reverse, False,
                   0, 0, math.radians(angle_deg), 0.0,
                   False, False, 0.0, 0.0,
                   0, 0.0, 0.0,
                   merge, True, True)
```

Sketch must contain a centreline (or preselect an axis) used as the revolve
axis. `FeatureRevolve4` does not exist.

### 6.4 Fillet / chamfer (2026 replacements)

```python
import pythoncom
# FeatureFillet3(options, radius, 0, 0, 0, 0, 0, 7 x pythoncom.Empty)
fm.FeatureFillet3(195, radius_m, 0.0, 0.0, 0, 0, 0,
                  pythoncom.Empty, pythoncom.Empty, pythoncom.Empty,
                  pythoncom.Empty, pythoncom.Empty, pythoncom.Empty, pythoncom.Empty)
# InsertFeatureChamfer(options, type=1, width, angle_rad, 0,0,0,0)
fm.InsertFeatureChamfer(195, 1, width_m, math.radians(45.0), 0.0, 0.0, 0.0, 0.0)
```

Preselect the edges first. `FeatureChamfer4` does not exist on this build.

### 6.5 Circular pattern — `FeatureCircularPattern4` (7 args!)

```python
# marks: seed FEATURE mark=4, axis object mark=1
seed_feature.Select2(False, 4)
sel(doc, "", "FACE", mm(hub_r), 0.0, mm(z_on_hub), append=True, mark=1)
pattern = doc.FeatureManager.FeatureCircularPattern4(
    count, math.radians(360.0), False, "NULL",
    geometry_pattern, True, False)      # Number, Spacing, Flip, DName,
                                        # GeometryPattern, EqualSpacing, VaryInstance
```

- **The 7th argument (`VaryInstance=False`) is required** — 6 arguments fail.
- `Spacing` is radians (`math.radians(360)` = full circle).
- Axis: a circular **EDGE** is fragile (consumed by geometry). Use a stable
  **CYLINDRICAL FACE** selected by a point on it with mark=1.
- Seed: select the feature itself (`IFeature.Select2(False, 4)`), not its faces.
- `FeatureLinearPattern4` (21 args) exists for linear patterns.

## 7. Equations / global variables

```python
eq = doc.GetEquationMgr()
eq.Add2(-1, '"m" = 3', True)                       # global variable
eq.Add2(-1, '"b" = 24', True)
eq.Add2(-1, '"D1@Boss-Extrude1" = "b"', True)      # dimension link
```

`Add2(Index=-1, Equation, Solve)` works; **`Add3(...)` returns -1 and adds
nothing** on this build (verified run: 10 equations added with Add2). Global
variable names are case-sensitive; dimension links are `'"D1@<feature name>"'`.

## 8. Save / export / screenshots / mass / material

```python
ok, err, warn = doc.Extension.SaveAs(path, 0, 1, None, 0, 0)
# 0 = swSaveAsCurrentVersion, 1 = swSaveAsOptions_Silent; verified (True, 0, 0)
```

- STEP/STL/DXF/PDF: same `SaveAs` by extension; verified sizes:
  `gear_m3_z24.step` 819,590 B, `gear_m3_z24.stl` 375,784 B.
- **Screenshots: `doc.SaveBMP(path, width, height)` only** (PNG unsupported);
  convert with Pillow afterwards. Frame the view first:
  `doc.ShowNamedView2("", 7)` (7 = isometric, 1 = front), `doc.ViewZoomtofit2()`,
  `doc.GraphicsRedraw2()`. Verified: three 1800×1100 shots from one part.
- Material: `part = as_iface(doc, "IPartDoc")`;
  `part.SetMaterialPropertyName2("", "solidworks materials.sldmat", "普通碳钢")`;
  `doc.EditRebuild3()`.
- Mass: `doc.Extension.CreateMassProperty()` → `.Mass .Volume .SurfaceArea
  .CenterOfMass` (works in-session). **`.Density` can stay 1 kg/m³ until the
  document is saved and reopened** (verified: a 1.185e-4 m³ steel gear printed
  mass 0.0001 kg in-session); compute `mass/volume` or reopen before trusting it.
- Bounding box: no `Extension.GetBoundingBox` on this build; bodies via
  `part.GetBodies2(0, False)`, then `IBody2.GetBodyBox()` → 6 doubles (metres).

## 9. Do-not list (methods absent / silently failing on this build)

| don't call | use instead |
|---|---|
| `FeatureExtrusion4`, `FeatureRevolve4` | `FeatureExtrusion3` (23 args), `FeatureRevolve2` (20 args) |
| `FeatureSweep3/4`, `FeatureChamfer4`, `FeatureMirror*` | `InsertProtrusionSwept4`, `InsertCutSwept5`, `InsertFeatureChamfer` |
| `IAssemblyDoc.Mate2` | `AddMate5` (legacy) or `CreateMate(IMateData)` |
| `Extension.GetBoundingBox` | `IPartDoc.GetBodies2` + `IBody2.GetBodyBox` |
| `SketchManager.AddDimension2` | `IModelDoc2.AddDimension2` |
| `SketchManager.GetSketchSegments` | `ISketch.GetSketchSegments` |
| `gencache.EnsureDispatch` | `gencache.GetClassForCLSID(APP_CLSID)()` |
| PNG via `SaveAs` | `SaveBMP` + Pillow |

## 10. Working skeleton (~40 lines): attach → part → disc → pattern → save

```python
import math, os, sys
sys.coinit_flags = 2
import win32com.client.gencache as gencache
import pythoncom

APP = gencache.GetClassForCLSID("{666AAEE2-7A21-40FC-B768-2078840A88C3}")
app = APP()
raw = app.NewDocument(r"C:\ProgramData\SOLIDWORKS\SOLIDWORKS 2026\templates\gb_part.prtdot", 0, 0, 0)
doc = APP.IModelDoc2(raw._oleobj_)
doc.Extension.SetUserPreferenceInteger(47, 0, 0)          # mm display

def mm(v): return v / 1000.0
def sel(t, x=0, y=0, z=0, append=False, mark=0):
    return doc.Extension.SelectByID2("", t, mm(x), mm(y), mm(z), append, mark, None, 0)

# plane: walk features (never hard-code localised names)
feats, f = [], doc.FirstFeature()
while f is not None:
    feats.append(f); f = f.GetNextFeature()
front = [f for f in feats if f.GetTypeName2() == "RefPlane"][0]
doc.ClearSelection2(True); front.Select2(False, 0)

doc.SketchManager.InsertSketch(True)
doc.SketchManager.CreateCircleByRadius(0, 0, 0, mm(30))
doc.SketchManager.InsertSketch(True)
fm = doc.FeatureManager
boss = fm.FeatureExtrusion3(True, False, False, 0, 0, mm(20), 0.0,
                            False, False, False, False, 0.0, 0.0,
                            False, False, False, False, True, True, True,
                            0, 0.0, False)
doc.ClearSelection2(True)
boss.Select2(False, 4)                                   # seed mark 4
sel("FACE", 30, 0, 10, append=True, mark=1)              # cylinder face = axis
pat = fm.FeatureCircularPattern4(6, math.tau, False, "NULL", True, True, False)
print("boss/pattern:", boss is not None, pat is not None)

doc.ShowNamedView2("", 7); doc.ViewZoomtofit2(); doc.GraphicsRedraw2()
out = r"B:\dsh office\sw_demo\models\demo.SLDPRT"
ok, err, warn = doc.Extension.SaveAs(out, 0, 1, None, 0, 0)
doc.SaveBMP(r"B:\dsh office\sw_demo\renders\demo.bmp", 1600, 1000)
print("saved:", ok, err, warn)
```

This is the verified sequence from `scripts/04_gear_final.py` (blank → tooth →
hub → pattern → cuts → fillet → material → equations → save/export →
screenshots; 23 s, 33 features, 1 body).

## 11. Pitfall checklist

- [ ] `sys.coinit_flags = 2` before importing win32com
- [ ] early-bound cast (`_oleobj_`) on **every** returned object
- [ ] document units mm (47 → 0); geometry in **metres**, angles radians
- [ ] `CreateSpline2`: full closed point list (repeat first point) + explicit
      `VARIANT(VT_ARRAY|VT_R8, ...)`, second arg `True`
- [ ] planes from RefPlane tree order, not localized name literals
- [ ] through-all cuts: `Sd=False`, `T1=T2=1` (both directions)
- [ ] circular pattern: 7 args, seed mark=4, axis mark=1, axis = cylindrical face
- [ ] keyway/profile overlaps the hole it cuts
- [ ] every feature return checked for `None` (silent failure)
- [ ] `.Density`/mass after save+reopen; compute mass/volume in-session
- [ ] `SaveBMP` + Pillow, not `SaveAs *.png`

## 12. Verify steps (before reporting success)

```python
part = APP.IPartDoc(doc._oleobj_)
bodies = part.GetBodies2(0, False)
print("bodies:", 0 if bodies is None else len(bodies))      # expect 1
print("rebuild:", doc.EditRebuild3())
mp = doc.Extension.CreateMassProperty()
print("V m3:", mp.Volume, "m kg:", mp.Mass, "A m2:", mp.SurfaceArea)
box = bodies[0].GetBodyBox(); print("bbox:", [round(v, 5) for v in box])
print("features:", doc.GetFeatureCount())
print(os.path.exists(out), os.path.getsize(out))            # non-empty file
```

If a feature returns `None` and there is no exception: check marks, check the
profile is really closed, enumerate `dir(doc.FeatureManager)` — the API fails
silently by design.

## 13. Assembly + drawing (verified end-to-end, same day)

### 13.1 Insert components — the preload trap

`IAssemblyDoc.AddComponent5` returns `None` (not an error) unless the part file
is **already loaded in memory**:

```python
import os
from win32com.client import VARIANT
import pythoncom

def preload(app, path):
    res = app.OpenDoc6(path, 1, 1, "", 0, 0)      # 1 = swDocPART; returns (doc, err, warn)
    return res[0] if isinstance(res, tuple) else res

def add_comp(asm, path, bx, by, bz):
    # bx/by/bz = desired BOUNDING-BOX CENTRE position in mm (NOT the part origin!)
    return asm.AddComponent5(path, 0, "", False, "",
                             bx / 1000.0, by / 1000.0, bz / 1000.0)
```

* `AddComponent5(CompName, ConfigOption, NewConfigName, UseConfigForPartReferences,
  ExistingConfigName, X, Y, Z) -> IComponent2`.
* X/Y/Z are relative to the component **bounding box** (docs: "use this method to
  approximately position"). In practice the bbox centre lands exactly on X/Y/Z —
  so compute it per part (`IComponent2.GetBox(False, False)` after a probe insert,
  or know the part's extents) and pass the *desired bbox centre*.
* `Component2.Transform2 = MathTransform` is the precise route, but
  `app.GetMathUtility().CreateTransform(array)` raised a server exception here;
  `SetXform(list)` is "obsolete" and **mangled the geometry** when given a raw
  array. The bbox-centre method above was the reliable one.
* `Component2.GetBox(False, False)` returns 6 doubles in metres — use it to
  confirm each insert before mating.

### 13.2 Mates

```python
def nsel(doc):
    return doc.SelectionManager.GetSelectedObjectCount2(-1)

def pair(doc, p1, p2):                    # face points in assembly mm
    for a, b in ((p1, p2), (p2, p1)):
        doc.ClearSelection2(True)
        if not doc.Extension.SelectByID2("", "FACE", a[0]/1000., a[1]/1000., a[2]/1000., False, 0, None, 0):
            continue
        if not doc.Extension.SelectByID2("", "FACE", b[0]/1000., b[1]/1000., b[2]/1000., True, 0, None, 0):
            continue
        if nsel(doc) == 2:
            return True
    return False

pair(doc, (12, 0, 6), (20, 0, 0))
mate = asm.AddMate5(5, 2, False, 0.006, 0, 0, 0, 0, 0, 0, 0, False, False, 0, 0)
#                  ^ swMateDISTANCE=5, ^ swMateAlignCLOSEST=2, distance in metres
# returns (IMate2, errorStatus)
```

* Mate type enum: `swMateCOINCIDENT=0, swMateCONCENTRIC=1, swMatePERPENDICULAR=2,
  swMatePARALLEL=3, swMateDISTANCE=5, swMateGEAR=10`; align:
  `ALIGNED=0, ANTI_ALIGNED=1, CLOSEST=2`.
* **Never click the same face twice in one mate** — the second click toggles it
  off and the call returns `False`; use a different point on the second face.
* Both entities must be pre-selected (marks 0) before `AddMate5`; passing 15 args
  is correct (`...ErrorStatus` is the last argv). Only *planar* face pairs
  (coincident) and planar distance were successfully created here; concentric and
  gear mates returned `(None, 0)` — treat those as **unverified** and fall back
  to exact component placement if they fail.
* `Component2.GetRemainingDOFs` prints a confusing tuple; don't use it as a gate.

### 13.3 Drawing views — localised view names

```python
part_doc = app.OpenDoc6(MODEL, 1, 1, "", 0, 0)[0]
names = list(IModelDoc2(part_doc._oleobj_).GetModelViewNames())
# Chinese install: ('*正视于','*前视','*后视','*左视','*右视','*上视','*下视','*等轴测', ...)
v = IDrawingDoc(dwg._oleobj_).CreateDrawViewFromModelView3(MODEL, "*前视", 0.115, 0.16, 0.0)
```

* `CreateDrawViewFromModelView3(ModelName, ViewName, LocX, LocY, LocZ) -> IView`
  (all lengths in metres; sheet A3 = 0.42 x 0.297 m).
* View name must be the **exact localised** name incl. the leading `*`; read it
  from `GetModelViewNames()` — hard-coded `"*Front"` returns `None` on a Chinese
  install.
* Display mode: `IView.SetDisplayMode3(False, 2, True, False)` = hidden-lines
  removed (standard for orthographic views), `3` = shaded (for the pictorial).
* A3 GB template: `C:\ProgramData\SOLIDWORKS\SOLIDWORKS 2026\templates\gb_a3.drwdot`
  (title block already has 重量/比例 fields; the gear drawing showed weight
  0.924 kg, scale 1:1 automatically).
* Save `.SLDDRW` and export `.PDF` both via `doc.Extension.SaveAs(path, 0, 1,
  None, 0, 0)` — PDF by extension works, no ExportPdfData needed.
* `IDrawingDoc.InsertModelDimensions` exists but is optional; it takes 2 args.

### 13.4 Full pipeline used for the demo

`B:\dsh office\sw_demo\scripts\` — `04_gear_final.py` (gear), `08_make_parts.py`
(pinion/shafts/plate), `09_assembly_final.py` (assembly+mates),
`12_drawing_final.py` (drawing+PDF). Reuse `swhelpers.py`; it already encodes
everything above.
