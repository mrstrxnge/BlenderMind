"""Ersetzt den Fluss in ~/Desktop/Creek_Village_V5_Grass_Shadow_Fixed.blend durch eine einfache blaue Fläche.
  blender -b <blend> -P world/simplify_water.py
"""
import bpy

f = bpy.data.filepath
sc = bpy.context.scene

mat = bpy.data.materials.get("m_wasser")
if mat is None:
    mat = bpy.data.materials.new("m_wasser")
mat.use_nodes = True
# alte Nodes/Links weg: nur Principled BSDF → Output
nt = mat.node_tree
for n in list(nt.nodes):
    if n.type not in ("BSDF_PRINCIPLED", "OUTPUT_MATERIAL"):
        nt.nodes.remove(n)
bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
if bsdf is None:
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
if out is None:
    out = nt.nodes.new("ShaderNodeOutputMaterial")
bsdf.inputs["Base Color"].default_value = (0.20, 0.46, 0.62, 1.0)
bsdf.inputs["Roughness"].default_value = 0.35
bsdf.inputs["Metallic"].default_value = 0.0
if "Specular IOR Level" in bsdf.inputs:
    bsdf.inputs["Specular IOR Level"].default_value = 0.3
nt.links.clear()
nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
mat.diffuse_color = (0.20, 0.46, 0.62, 1.0)

changed = []
for o in sc.objects:
    if o.type != "MESH":
        continue
    names = [(m.name if m else "") for m in o.data.materials]
    low = " ".join(n.lower() for n in names)
    nm = o.name.lower()
    is_water = ("flow" in low or "water" in low) and "waterwheel" not in nm and "bridge" not in nm
    if not is_water and ("creek_water" in nm or nm.startswith("living_s_creek_water")):
        is_water = True
    if not is_water:
        continue
    o.data.materials.clear()
    o.data.materials.append(mat)
    for p in o.data.polygons:
        p.material_index = 0
    o.animation_data_clear()
    changed.append((o.name, names, len(o.data.polygons)))

print("SW changed", changed)
bpy.ops.wm.save_mainfile()
print("SW saved", f)
