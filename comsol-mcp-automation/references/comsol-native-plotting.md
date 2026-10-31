# COMSOL Native Plotting and Image Export Guide

Use this guide when you want to generate publication-grade, official-looking postprocessing figures directly through COMSOL's native graphics engine (with the official COMSOL logo watermark, colorbar, axes, orientation triad, and title), configure anisotropic viewport scaling for thin-layer / micro-channel geometries, build 3D and 2D native PlotGroups, or permanently embed PlotGroups into `.mph` models.

---

## 1. Why COMSOL Native Plotting?

1. **Official Authenticity**: Exports include the official COMSOL logo in the top-right corner (`logo3d = on` / `logo2d = on`), native font rendering, coordinate grids, and standardized colorbars, giving simulation results publication credibility.
2. **Zero Distortion**: Avoids Python triangulation/interpolation artifacts when interpolating highly non-uniform meshes or thin boundary layers.
3. **Model Persistence**: PlotGroups created via script or MCP are saved permanently into `.mph` files (`model.save()`), allowing immediate GUI inspection and interactive slicing in COMSOL Desktop.

---

## 2. Core 2D Automation Pipeline with Anisotropic View Scaling

The canonical recipe for 2D field plots with official logo, legend, title, and anisotropic view scaling:

```python
import mph

client = mph.start(cores=2)
model = client.load(r"path\to\model.mph")
j = model.java

# 1. Anisotropic View Scaling (Crucial for Thin-Layer / Micro-Channel Geometries)
# When aspect ratio is huge (e.g. 350 um length vs 22.5 um width = 15.5:1),
# unscaled views render thin channels as unreadable 1-pixel hairlines.
if not j.view().hasTag("view_aniso"):
    view = j.view().create("view_aniso", 2)
else:
    view = j.view("view_aniso")
axis = view.axis()
axis.set("viewscaletype", "manual")
axis.set("xscale", "8")  # Stretch width 8x for clear microchannel flow visualization
axis.set("yscale", "1")

# 2. Create 2D PlotGroup
pg_tag = "pg_velocity_2d"
if j.result().hasTag(pg_tag):
    j.result().remove(pg_tag)
pg = j.result().create(pg_tag, "PlotGroup2D")
pg.set("view", "view_aniso")
pg.set("titletype", "custom")
pg.set("title", "Flow Velocity Magnitude spf.U (m/s) [xscale=8x]")

# 3. Add Surface Feature
surf = pg.create("surf1", "Surface")
surf.set("expr", "spf.U")
surf.set("unit", "m/s")
surf.set("colorlegend", True)
surf.set("colortable", "Plasma")
pg.run()

# 4. Configure Image2D Exporter with Official Logo
exp_tag = "exp_" + pg_tag
if j.result().export().hasTag(exp_tag):
    j.result().export().remove(exp_tag)

out_png = r"path\to\results\velocity_2d_native.png"
exp = j.result().export().create(exp_tag, "Image2D")
exp.set("sourceobject", pg_tag)
exp.set("imagetype", "png")
exp.set("pngfilename", out_png)
exp.set("size", "manualweb")
exp.set("width", "1600")
exp.set("height", "900")

# Enable all official annotations and branding
exp.set("options2d", "on")
exp.set("title2d", "on")
exp.set("legend2d", "on")
exp.set("axes2d", "on")
exp.set("logo2d", "on")         # Activates official COMSOL top-right logo
exp.set("zoomextents", "on")

# Run export
exp.run()
model.save()
```

---

## 3. Core 3D Automation Pipeline (`PlotGroup3D` + `Image3D`)

The canonical recipe for 3D multi-physics volume/surface plots with official branding, orientation triad, colorbar, and spatial annotations:

```python
import jpype
import mph

client = mph.start(cores=2)
model = client.load(r"path\to\model.mph")
j = model.java
res = j.result()
exp = res.export()

# =========================================================================
# A. 3D Temperature Surface Field
# =========================================================================
pg_tag = "pg_temp_3d"
if res.hasTag(pg_tag): res.remove(pg_tag)
pg_temp = res.create(pg_tag, "PlotGroup3D")
pg_temp.set("titletype", "custom")
pg_temp.set("title", "3D Conjugate Temperature Field T (degC)")

surf_t = pg_temp.create("surf_t", "Surface")
# IMPORTANT: Simply omit selection() in 3D. Calling surf_t.selection() throws FlException.
surf_t.set("expr", "T")
surf_t.set("unit", "degC")
surf_t.set("colortable", "Thermal")
surf_t.set("colorlegend", True)
pg_temp.run()

# =========================================================================
# B. 3D Velocity Surface with Overlay 3D Streamlines
# =========================================================================
pg_vel = res.create("pg_vel_3d", "PlotGroup3D")
pg_vel.set("titletype", "custom")
pg_vel.set("title", "3D Velocity Field spf.U (m/s) & Streamlines")

surf_v = pg_vel.create("surf_v", "Surface")
surf_v.set("expr", "spf.U")
surf_v.set("unit", "m/s")
surf_v.set("colortable", "Plasma")
surf_v.set("colorlegend", True)

# Streamlines (Use "color" property: 'cyan', 'magenta', 'yellow', 'black', 'white')
str_v = pg_vel.create("str_v", "Streamline")
str_v.set("expr", ["u", "v", "w"])
str_v.set("color", "cyan")
pg_vel.run()

# =========================================================================
# C. 3D Total Heat Flux with ArrowVolume Vectors
# =========================================================================
pg_flux = res.create("pg_flux_3d", "PlotGroup3D")
pg_flux.set("titletype", "custom")
pg_flux.set("title", "3D Total Heat Flux ht.tfluxMag (W/cm^2)")

surf_q = pg_flux.create("surf_q", "Surface")
surf_q.set("expr", "ht.tfluxMag")
surf_q.set("unit", "W/cm^2")
surf_q.set("colortable", "Inferno")
surf_q.set("colorlegend", True)

arw_q = pg_flux.create("arw_q", "ArrowVolume")
arw_q.set("expr", ["ht.tfluxx", "ht.tfluxy", "ht.tfluxz"])
arw_q.set("color", "magenta")
arw_q.set("scale", 0.8)
pg_flux.run()

# =========================================================================
# D. 3D Isosurface Multi-Level Envelopes
# =========================================================================
pg_iso = res.create("pg_iso_temp", "PlotGroup3D")
pg_iso.set("titletype", "custom")
pg_iso.set("title", "3D 15-Level Isothermal Envelopes T (degC)")

iso = pg_iso.create("iso1", "Isosurface")
iso.set("expr", "T")
iso.set("unit", "degC")
# Use jpype.JInt or string to prevent Java overload ambiguity between int and boolean
iso.set("number", jpype.JInt(15))
iso.set("colortable", "Spectral")
iso.set("colorlegend", True)
pg_iso.run()

# =========================================================================
# E. 3D Multi-Slice Contours
# =========================================================================
pg_slc = res.create("pg_slices", "PlotGroup3D")
pg_slc.set("titletype", "custom")
pg_slc.set("title", "3D Multi-Slice Temperature Contours T (degC)")

slc = pg_slc.create("slc1", "Slice")
slc.set("expr", "T")
slc.set("unit", "degC")
slc.set("quickplane", "zx")
slc.set("quickynumber", jpype.JInt(5))
slc.set("colortable", "Turbo")
slc.set("colorlegend", True)
pg_slc.run()

# =========================================================================
# F. Official Image3D Exporter Pipeline
# =========================================================================
plots_3d = [
    ("exp_3d_temp", "pg_temp_3d", r"results\comsol_native_3D_temperature.png"),
    ("exp_3d_vel", "pg_vel_3d", r"results\comsol_native_3D_velocity.png"),
    ("exp_3d_flux", "pg_flux_3d", r"results\comsol_native_3D_heat_flux.png"),
    ("exp_3d_iso", "pg_iso_temp", r"results\comsol_native_3D_isosurfaces.png"),
    ("exp_3d_slices", "pg_slices", r"results\comsol_native_3D_slices.png"),
]

for tag, pg_tag, out_path in plots_3d:
    if exp.hasTag(tag): exp.remove(tag)
    e3 = exp.create(tag, "Image3D")
    e3.set("sourceobject", pg_tag)
    e3.set("imagetype", "png")
    e3.set("pngfilename", out_path)
    e3.set("size", "manualweb")
    e3.set("width", "1920")
    e3.set("height", "1080")
    e3.set("options3d", "on")
    e3.set("title3d", "on")
    e3.set("legend3d", "on")
    e3.set("axisorientation", "on")  # Renders the 3D xyz triad
    e3.set("logo3d", "on")           # Activates official COMSOL top-right logo
    e3.set("zoomextents", "on")
    e3.run()

model.save()
```

---

## 4. 3D to 2D CutPlane Dataset Workflow

When slicing 3D models into 2D planar datasets for detailed cross-sectional examination:

```python
dset = j.result().dataset()

# 1. Create CutPlane in Channel Mid-Height (XY plane, z=62.5 um)
if dset.hasTag("cpl_mid"): dset.remove("cpl_mid")
cpl = dset.create("cpl_mid", "CutPlane")
cpl.set("quickplane", "xy")
cpl.set("quickz", "62.5[um]")

# 2. Create CutPlane in Cross-Section (ZX plane, y=175 um)
if dset.hasTag("cpl_cs"): dset.remove("cpl_cs")
cpl_cs = dset.create("cpl_cs", "CutPlane")
cpl_cs.set("quickplane", "zx")
cpl_cs.set("quicky", "175[um]")

# 3. Bind Dataset to 2D PlotGroup
pg = j.result().create("pg_mid_cut", "PlotGroup2D")
pg.set("data", "cpl_mid")
surf = pg.create("surf1", "Surface")
surf.set("expr", "spf.U")
surf.set("colortable", "Plasma")
```

---

## 5. COMSOL Unit System Golden Rule (`expr` vs `unit`)

In COMSOL postprocessing, **never perform manual arithmetic unit conversions** inside the expression:

- **Correct**: `surf.set("expr", "T")` and `surf.set("unit", "degC")`. COMSOL internally evaluates $T\,[\mathrm{K}]$ and subtracts 273.15, displaying $20.0\,^\circ\mathrm{C} \sim 53.07\,^\circ\mathrm{C}$.
- **Dangerous Trap**: Setting `surf.set("expr", "T - 273.15")` and `surf.set("unit", "degC")`. COMSOL assumes $(T - 273.15)$ is already in Kelvin, and subtracts 273.15 a second time, displaying $-234\,^\circ\mathrm{C}$!
- **Rule of Thumb**: Always pass the canonical model variable (`T`, `p`, `spf.U`, `ht.tfluxMag`) in `expr`, and declare the target presentation unit (`degC`, `kPa`, `m/s`, `W/cm^2`) in `unit`.

---

## 6. Numerical Data and Table Exports

To export FEA field data and global tables natively from COMSOL:

```python
exp = j.result().export()

# A. Full 3D Finite Element Mesh Node Data (CSV Spreadsheet)
d_node = exp.create("exp_mesh_data", "Data")
d_node.set("expr", ["T", "p", "spf.U", "ht.tfluxMag"])
d_node.set("unit", ["degC", "kPa", "m/s", "W/cm^2"])
d_node.set("descr", ["Temperature", "Pressure", "Velocity", "Total_Heat_Flux"])
d_node.set("struct", "spreadsheet")  # Exports aligned columns with headers
d_node.set("separator", ",")         # Comma-separated CSV format
d_node.set("filename", r"results\full_mesh_data.csv")
d_node.run()
# Note: Data node does NOT support d_node.selection(). To export a slice, set d_node.set("data", "cpl_mid").

# B. Global Quantitative Parameters Evaluation Table
tbl = j.result().table().create("tbl_global", "Table")
gev = j.result().numerical().create("gev1", "EvalGlobal")
gev.set("expr", ["q_heat", "v_in", "T_in", "W_ch", "W_fin", "H_ch"])
gev.set("table", "tbl_global")
gev.setResult()  # CRITICAL: call setResult() to write rows into table

tbl_exp = exp.create("exp_tbl", "Table")
tbl_exp.set("table", "tbl_global")
tbl_exp.set("filename", r"results\global_metrics_table.txt")
tbl_exp.run()
```

---

## 7. Recommended Color Tables by Physics Field

| Physical Variable | COMSOL Color Table | Physical Context |
|---|---|---|
| Velocity Magnitude (`spf.U`) | `Plasma` | High contrast for laminar/turbulent cores |
| Pressure / Pressure Drop (`p`) | `Cividis` | Perceptually uniform gradient for hydraulic loss |
| Total Heat Flux (`ht.tfluxMag`) | `Inferno` / `HeatCamera` | Thermal hotspots and intense flux penetration |
| Temperature (`T`) | `Thermal` | Standard thermal dissipation and junction temperature |
| Reactant Concentration (`fc.xO2`, `fc.xH2`) | `Viridis` | Broad dynamic range for depletion and starvation |
| Water Activity / Over-saturation (`fc.aw`) | `Blues` | Natural intuitive tone for moisture accumulation |
| Isosurface Envelopes (`T`) | `Spectral` | Multi-band discrete contrast for 3D envelopes |
| Multi-Slice Planes (`Slice`) | `Turbo` | Multi-slice cross-channel spatial distribution |

---

## 8. MCP Server Equivalence

When automating through the wjc9011 COMSOL MCP server:

1. **Create 3D / 2D PlotGroup**:
   Use `results_node_create(node_type="PlotGroup3D", tag="pg_custom")`
2. **Configure Plot Settings**:
   Use `results_node_set(node_tag="pg_custom", properties={"titletype": "custom", "title": "3D Temperature"})`
3. **Add Features (Surface, Streamline, ArrowVolume, Isosurface, Slice)**:
   Use `results_node_create(parent_tag="pg_custom", node_type="Surface", tag="surf1")`
   Use `results_node_set(node_tag="surf1", properties={"expr": "T", "unit": "degC", "colortable": "Thermal"})`
4. **Export Image**:
   Use `results_export_image(node_name="exp_3d_temp", file_path="results.png")`

---

## 9. Critical Gotchas Summary

1. **`Image3D` / `Image2D` vs `Plot` Exporter Trap**:
   - `exp.create(tag, "Image3D")` / `Image2D` is the native renderer that creates bitmap images (`.png`) with official logo, colorbar, and axes.
   - `exp.create(tag, "Plot")` is an export feature for polygon geometry / data / audio (STL, PLY, WAV), NOT for rendered graphics, and lacks `size`, `logo`, and `options3d` properties.
2. **3D Surface Selection Trap**:
   - In 3D PlotGroups, `surf.selection()` must NOT be called without an explicitly defined boundary geometry dimension. Calling `surf.selection()` causes `FlException: 实体没有选择`. Simply omit selection to plot on all external physical boundaries.
3. **JPype Overload Ambiguity Trap**:
   - Setting integer properties (e.g. `iso.set("number", 15)`, `slc.set("quickynumber", 5)`) can throw `TypeError: Ambiguous overloads found between (String, boolean) and (String, int)`. Wrap integer literals with `jpype.JInt(15)` or pass as strings `"15"`.
4. **Streamline Color Property**:
   - Streamline plot features do NOT accept `colortable`. Use `str_v.set("color", "cyan")` or add a `Color` sub-feature.
5. **Aspect Ratio Distortion**:
   - In microchannels, thin films, or high-aspect-ratio domains (> 15:1), unscaled 2D views collapse channels into 1-pixel hairlines. Always create an anisotropic view and configure `axis.set("xscale", N)` or `axis.set("yscale", N)`.
