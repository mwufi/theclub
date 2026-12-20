"""Build lib/blend/sfo_assets.blend: one asset-marked collection per asset (catalogued, with preview images
taken from previews/assets/<name>.png when present).  Usage: /opt/bvenv/bin/python make_assets_blend.py"""
import os
import sys
import uuid

LIB = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, LIB)
import bpy  # noqa: E402

bpy.ops.wm.read_factory_settings(use_empty=True)
import assets as A  # noqa: E402
import chair as _chair  # noqa: E402
import decor as _decor  # noqa: E402
_chair.install(); _decor.install()   # v2 chair (P4) + plants/decor (P5)

BLEND = os.path.join(LIB, "blend", "sfo_assets.blend")
CATS = {
    "SFO Club/Furniture": ["desk_workstation", "office_chair_sling", "credenza_counter", "floating_shelf"],
    "SFO Club/Decor": ["potted_fern", "vase_ceramic", "stacked_stones_decor", "book_stack", "small_framed_art",
                       "framed_print", "glass_votive_smoke", "decor_bowl_amber"],
    "SFO Club/Props": ["laptop_open", "water_glass", "table_tent_sign", "rolling_suitcase", "backpack"],
    "SFO Club/Fixtures/Wall": ["outlet_plate", "data_plate", "thermostat"],
    "SFO Club/Fixtures/Ceiling": ["recessed_downlight", "smoke_detector", "ceiling_diffuser_square",
                                  "ceiling_speaker_round"],
}
cat_ids = {c: str(uuid.uuid5(uuid.NAMESPACE_URL, "sfo_club/" + c)) for c in CATS}
cat_of = {n: c for c, ns in CATS.items() for n in ns}

# catalog definition file (Blender reads it from the .blend's directory)
CATFILE = os.path.join(LIB, "blend", "blender_assets.cats.txt")
lines = open(CATFILE).read().splitlines() if os.path.exists(CATFILE) else \
    ["# This is an Asset Catalog Definition file for Blender.", "VERSION 1", ""]
parents = set()
for c in CATS:
    parts = c.split("/")
    for i in range(1, len(parts)):
        parents.add("/".join(parts[:i]))
for p in sorted(parents):
    cat_ids.setdefault(p, str(uuid.uuid5(uuid.NAMESPACE_URL, "sfo_club/" + p)))
have = {l.split(":")[0] for l in lines if l and not l.startswith(("#", "VERSION"))}
for c in sorted(cat_ids):
    if cat_ids[c] not in have:      # merge: other libraries may share this catalog file
        lines.append(f"{cat_ids[c]}:{c}:{c.replace('/', '-')}")
open(CATFILE, "w").write("\n".join(lines) + "\n")

sc = bpy.context.scene
sc.name = "SFO_Assets"
top = bpy.data.collections.new("SFO_Assets")
sc.collection.children.link(top)


def set_preview(idb, png):
    img = bpy.data.images.load(png)
    img.scale(256, 256)
    pv = idb.preview_ensure()
    pv.image_size = (256, 256)
    pv.image_pixels_float = list(img.pixels[:])
    bpy.data.images.remove(img)


for i, n in enumerate(A.NAMES):
    coll = bpy.data.collections.new(n)
    top.children.link(coll)
    root = A.build(n, collection=coll, cache=False)
    loc = ((i % 6) * 2.0, (i // 6) * 2.0, 0.0)
    root.location = loc
    coll.instance_offset = loc
    coll.asset_mark()
    ad = coll.asset_data
    desc, tags = A.INFO[n]
    ad.description = f"{desc}. Mount: {A.MOUNT[n]} (see README_assets.md). Built by assets.build('{n}')."
    ad.author = "sfo_club procedural library"
    for t in tags + [A.MOUNT[n], "sfo_club"]:
        ad.tags.new(t, skip_if_exists=True)
    ad.catalog_id = cat_ids[cat_of[n]]
    png = os.path.join(LIB, "previews", "assets", n + ".png")
    if os.path.exists(png):
        set_preview(coll, png)
    else:
        try:
            coll.asset_generate_preview()
        except Exception as e:
            print("no preview for", n, e)
    print("marked", n)

bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)
print("saved", BLEND)
