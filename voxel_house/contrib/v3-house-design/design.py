"""V3 house-design: generates layout/house.json (SPEC layout format) for the two-storey block house.
Run: python3 design.py [out_dir]   (pure python, no Blender needed)
Grid: block (i,j,k) spans x[i,i+1] y[j,j+1] z[k,k+1]; ground floor top z=1, loft floor top z=6, ceiling z=9.
"""
import json, math, os, sys

X, Y, Z = 14, 10, 10
PALETTE = {".": "air", "P": "oak_planks", "D": "dark_planks", "L": "oak_log", "R": "stone_rough",
           "S": "stone_smooth", "C": "stone_carved", "B": "brick", "T": "clay_tile", "Q": "quartz",
           "W": "wool_white", "G": "wool_grey", "g": "glass", "M": "moss_block", "F": "leaves",
           "E": "packed_earth", "I": "iron", "N": "lantern", "H": "hearth"}
grid = [[["." for _ in range(X)] for _ in range(Y)] for _ in range(Z)]


def put(i, j, k, ch):
    grid[k][j][i] = ch


def box(i0, i1, j0, j1, k0, k1, ch):          # inclusive ranges
    for k in range(k0, k1 + 1):
        for j in range(j0, j1 + 1):
            for i in range(i0, i1 + 1):
                put(i, j, k, ch)


def facing_rot(fx, fy):
    """rot_z so an asset whose front faces -Y (assets.py convention) faces (fx, fy)."""
    return round(math.atan2(fx, -fy), 4)


def face_toward(at, target):
    return facing_rot(target[0] - at[0], target[1] - at[1])


# ---------------------------------------------------------------- k=0 foundation + floors
box(0, 13, 0, 9, 0, 0, "R")                   # foundation ring (outside walls)
box(1, 12, 1, 8, 0, 0, "P")                   # oak floor everywhere inside...
box(10, 12, 5, 8, 0, 0, "T")                  # ...terracotta tile in the kitchen
box(1, 2, 3, 5, 0, 0, "S")                    # dressed-stone hearth apron in front of the fire

# ---------------------------------------------------------------- exterior walls k=1..8
for k in range(1, 9):
    lower = "R" if k == 1 else ("S" if k <= 4 else ("L" if k == 5 else "P"))
    for i in range(X):
        put(i, 0, k, lower); put(i, 9, k, lower)
    for j in range(Y):
        put(0, j, k, lower); put(13, j, k, lower)
    for (i, j) in ((0, 0), (13, 0), (0, 9), (13, 9)):
        put(i, j, k, "L")                     # log corner posts full height
box(13, 13, 5, 8, 2, 4, "B")                  # brick kitchen walls (east + north)
box(10, 12, 9, 9, 2, 4, "B")

# South window wall: two-storey glass between log posts x=1 and x=8, log transom at the storey line
for k in range(1, 9):
    put(1, 0, k, "L"); put(8, 0, k, "L"); put(9, 0, k, "L")
box(2, 7, 0, 0, 2, 4, "g")
box(2, 7, 0, 0, 6, 7, "g")
box(2, 7, 0, 0, 8, 8, "L")                    # lintel beam
box(10, 11, 0, 0, 2, 3, "g")                  # nook window over the window seat
box(10, 11, 0, 0, 6, 7, "g")                  # loft bedroom south window
box(0, 0, 7, 7, 2, 3, "g")                    # west window by the dining table
box(0, 0, 7, 7, 6, 7, "g")                    # loft west window
box(2, 3, 9, 9, 6, 7, "g")                    # loft desk window (north)
box(11, 11, 9, 9, 6, 7, "g")                  # bedroom north window, above the bed head
box(11, 11, 9, 9, 3, 3, "g")                  # kitchen north window over the counter
box(13, 13, 6, 7, 3, 3, "g")                  # kitchen east window over the range
box(13, 13, 2, 3, 6, 7, "g")                  # loft east window
box(13, 13, 4, 4, 1, 2, ".")                  # front door opening (east), door leaf is a pane sub-block

# ---------------------------------------------------------------- hearth + chimney (west wall)
box(0, 1, 3, 5, 1, 9, "R")                    # chimney breast, rubble stone, through the roof
put(1, 4, 1, "H")                             # firebox
put(1, 4, 2, "C")                             # carved-stone panel above the firebox
put(1, 4, 3, "C")

# ---------------------------------------------------------------- loft floor k=5 (top z=6)
box(9, 12, 1, 8, 5, 5, "P")                   # over nook + kitchen
box(1, 8, 5, 8, 5, 5, "P")                    # back strip over dining/stair
box(1, 8, 5, 5, 5, 5, "L")                    # exposed edge beam along the void (y=5)
box(9, 9, 1, 5, 5, 5, "L")                    # exposed edge beam along the void (x=9)
box(1, 1, 5, 5, 5, 5, "R")                    # chimney wins
box(5, 8, 8, 8, 5, 5, ".")                    # stairwell opening
box(2, 8, 2, 2, 8, 8, "L")                    # tie beam across the double-height room

# ---------------------------------------------------------------- roof/ceiling k=9
box(0, 13, 0, 9, 9, 9, "D")
for j in (2, 5, 8):
    box(1, 12, j, j, 9, 9, "L")               # exposed ceiling beams
box(0, 1, 3, 5, 9, 9, "R")

# ---------------------------------------------------------------- stair (y=8, rising +x, x=4..8, k=1..5)
subblocks = []
for n in range(5):
    i, k = 4 + n, 1 + n
    subblocks.append({"type": "stair", "at": [i, 8, k], "facing": "+x", "block": "oak_planks"})
    for kk in range(1, k):
        put(i, 8, kk, "D")                    # closed stringer/storage under the stair
# timber posts (0.25 m square sub-block posts, 4 m tall) carrying the loft edge beams
for (i, j) in ((5, 5), (9, 5)):
    subblocks.append({"type": "post", "at": [i, j, 1], "axis": "z", "length": 4, "block": "oak_log"})
# kitchen counters: cabinet blocks + 62.5 mm quartz worktop panes lying flat on top
for (i, j) in [(12, 5), (12, 7), (12, 8), (11, 8), (10, 8)]:
    put(i, j, 1, "D")
    subblocks.append({"type": "pane", "at": [i, j, 2], "facing": "+z", "align": "-z", "block": "quartz"})
put(12, 6, 1, "I")                            # blackened-iron cooking range
subblocks.append({"type": "pane", "at": [12, 6, 2], "facing": "+z", "align": "-z", "block": "iron"})
for i in (10, 11):
    subblocks.append({"type": "slab", "at": [i, 8, 3], "half": "top", "block": "dark_planks"})   # open shelf
# nook: window seat + built-in shelf column on x=12
for i in (10, 11):
    subblocks.append({"type": "slab", "at": [i, 1, 1], "half": "bottom", "block": "wool_grey"})
# hearth: raised stone apron and an oak beam mantel (post laid along y; V1 extension: axis/align/length)
for j in (3, 4, 5):
    subblocks.append({"type": "slab", "at": [2, j, 1], "half": "bottom", "block": "stone_smooth"})
subblocks.append({"type": "post", "at": [2, 3, 2], "axis": "y", "length": 3, "align": "-x,-z",
                  "block": "oak_log", "note": "mantel beam 0.25 x 0.25 x 3 m, top at z=2.25"})
# front door: plank leaf in the east opening
for k in (1, 2):
    subblocks.append({"type": "pane", "at": [13, 4, k], "facing": "-x", "align": "+x", "block": "dark_planks"})
# railings
for i in range(2, 9):
    subblocks.append({"type": "fence", "at": [i, 5, 6], "axis": "x", "block": "oak_planks"})
for j in range(1, 5):
    subblocks.append({"type": "fence", "at": [9, j, 6], "axis": "y", "block": "oak_planks"})
for i in range(5, 8):
    subblocks.append({"type": "fence", "at": [i, 7, 6], "axis": "x", "block": "oak_planks", "align": "-y"})
subblocks.append({"type": "fence", "at": [4, 8, 6], "axis": "y", "block": "oak_planks"})

# ---------------------------------------------------------------- props
# rot_z: assets.py convention, rot 0 = front faces -Y. "block_*" are V4 voxel-furniture builders (furniture.build).
HEARTH = (2.2, 4.5)
props = []


def P(asset, at, rot=0.0, **params):
    props.append({"asset": asset, "at": [round(v, 3) for v in at], "rot_z": round(rot, 4), "params": params})


Z0, Z1 = 1.0, 6.0
# great room: hearth seating
P("block_rug", (4.3, 4.5, Z0), 0.0, w=2.0, d=3.0)
P("block_chair", (4.0, 2.6, Z0), face_toward((4.0, 2.6), HEARTH))
P("block_chair", (4.0, 6.4, Z0), face_toward((4.0, 6.4), HEARTH))
P("block_bench", (5.6, 4.5, Z0), facing_rot(-1, 0), w=2.0)
P("block_table", (3.9, 4.5, Z0), 0.0, w=1.0, d=0.6, h=0.42, top="dark_planks")      # low table
P("book_stack", (3.75, 4.35, Z0 + 0.42), 0.3, count=3, seed=4)
P("decor_bowl_amber", (4.05, 4.7, Z0 + 0.42), 0.0)
P("potted_fern", (2.4, 1.45, Z0), 0.6, seed=21, pot_height=0.32, habit="boston")
P("potted_fern", (7.5, 1.45, Z0), 2.1, seed=5, pot_height=0.28)
P("block_planter", (7.5, 4.0, Z0), 0.0, size=1.0, seed=9)
P("block_chest", (2.4, 6.4, Z0), facing_rot(1, 0))                                   # log basket/wood chest by the fire
# mantel dressing (mantel top z=2.25, front x=2.25)
P("vase_ceramic", (2.12, 3.45, 2.25), 0.0, style="pedestal", height=0.26)
P("glass_votive_smoke", (2.12, 3.85, 2.25), 0.0)
P("glass_votive_smoke", (2.12, 5.15, 2.25), 0.0)
P("stacked_stones_decor", (2.12, 5.5, 2.25), 0.0, count=4, seed=8)
P("small_framed_art", (2.06, 4.05, 2.25), facing_rot(1, 0), lean_deg=8)
P("framed_print", (2.0, 4.5, 2.75), facing_rot(1, 0), size=0.75, art="print_tree_ring")  # inkprint art on the breast
# dining under the loft
P("block_table", (7.0, 6.65, Z0), 0.0, w=2.0, d=0.9, h=0.75, top="oak_planks")
P("block_chair", (6.5, 5.85, Z0), facing_rot(0, 1))
P("block_chair", (7.5, 5.85, Z0), facing_rot(0, 1))
P("block_bench", (7.0, 7.45, Z0), facing_rot(0, -1), w=1.75)
P("water_glass", (6.6, 6.5, Z0 + 0.75), 0.0)
P("water_glass", (7.45, 6.55, Z0 + 0.75), 0.0, fill=0.3)
P("vase_ceramic", (7.0, 6.8, Z0 + 0.75), 0.0, style="bud", height=0.18)
P("framed_print", (0.99 + 0.0, 6.0, 2.3), facing_rot(1, 0), size=0.6)            # on the west wall (x=1 face)
# kitchen (worktop top z = 2.0625)
WT = 2.0625
P("decor_bowl_amber", (12.5, 5.4, WT), 0.0)
P("vase_ceramic", (12.55, 7.7, WT), 0.0, style="cylinder", height=0.22)
P("potted_fern", (10.4, 8.55, WT), 0.0, seed=33, pot_height=0.14, fronds=36)
P("water_glass", (11.3, 8.5, WT), 0.0, fill=0.0)
P("book_stack", (10.5, 8.7, 3.5), facing_rot(0, -1), count=4, seed=12)          # cookbooks on the open shelf
P("vase_ceramic", (11.5, 8.7, 3.5), 0.0, style="bowl", height=0.1)
P("block_workbench", (10.55, 6.5, Z0), facing_rot(1, 0), w=1.5, note="kitchen island / prep table")
# reading nook
for j in (1, 2, 3):
    P("block_bookshelf", (13 - 0.1875, j + 0.5, Z0), facing_rot(-1, 0), seed=j * 10)   # built-in run, backs on x=13
P("book_stack", (10.3, 1.5, 1.5), 0.2, count=2, seed=3)
P("stacked_stones_decor", (11.75, 1.35, 1.5), 0.0, count=5, seed=2)
P("block_chair", (10.6, 3.2, Z0), face_toward((10.6, 3.2), (12.5, 2.0)), style="reading")
P("potted_fern", (9.5, 1.4, Z0), 0.0, seed=44, pot_height=0.36, habit="upright")
# loft bedroom
P("block_bed", (11.5, 8.0, Z1), 0.0, w=2.0)                              # double, headboard against north wall
P("block_chest", (11.5, 6.6, Z1), facing_rot(0, -1))
P("block_rug", (11.0, 3.9, Z1), 0.0, w=2.0, d=3.0)
P("block_bookshelf", (13 - 0.1875, 1.5, Z1), facing_rot(-1, 0), seed=61)
P("block_bookshelf", (13 - 0.1875, 2.5, Z1), facing_rot(-1, 0), seed=62)
P("block_chair", (10.3, 2.2, Z1), face_toward((10.3, 2.2), (11.0, 0.5)), style="reading")
P("potted_fern", (9.6, 8.5, Z1), 0.0, seed=71, pot_height=0.3)
P("small_framed_art", (12.98, 7.6, Z1 + 1.15), facing_rot(-1, 0), w=0.3, h=0.4, lean_deg=0)
# loft writing desk (north strip)
P("block_table", (2.6, 8.35, Z1), 0.0, w=1.4, d=0.6, h=0.75, top="dark_planks")
P("block_chair", (2.6, 7.6, Z1), facing_rot(0, 1))
P("book_stack", (2.05, 8.45, Z1 + 0.75), 0.0, count=3, seed=19)
P("block_bookshelf", (1 + 0.1875, 6.5, Z1), facing_rot(1, 0), seed=71)
P("block_bookshelf", (1 + 0.1875, 7.5, Z1), facing_rot(1, 0), seed=72)
P("potted_fern", (7.6, 6.4, Z1), 0.0, seed=88, pot_height=0.3)

# ---------------------------------------------------------------- lights (V5 builds them)
lights = [
    {"kind": "hearth", "at": [1.5, 4.5, 1.1], "kelvin": 1900},
    {"kind": "lantern", "at": [3.5, 2.5, 6.2], "hang_from_z": 8.0, "note": "chain from tie beam"},
    {"kind": "lantern", "at": [6.0, 2.5, 6.2], "hang_from_z": 8.0},
    {"kind": "lantern", "at": [7.0, 6.65, 3.9], "hang_from_z": 5.0, "note": "over the dining table"},
    {"kind": "lantern", "at": [10.8, 2.3, 4.3], "hang_from_z": 5.0, "note": "nook reading light"},
    {"kind": "lantern", "at": [11.8, 8.55, WT], "note": "counter lantern"},
    {"kind": "lantern", "at": [3.25, 8.45, Z1 + 0.75], "note": "desk lantern"},
    {"kind": "lantern", "at": [9.7, 7.0, 8.0], "hang_from_z": 9.0, "note": "bedside"},
]

# ---------------------------------------------------------------- cameras (lens mm, 36 mm sensor width)
cameras = [
    {"name": "cam_great_wide", "loc": [8.6, 1.35, 2.7], "look_at": [1.8, 5.2, 3.3], "lens_mm": 18},
    {"name": "cam_hearth", "loc": [6.4, 4.5, 2.25], "look_at": [1.8, 4.5, 2.55], "lens_mm": 28},
    {"name": "cam_kitchen", "loc": [9.7, 3.5, 2.6], "look_at": [12.3, 7.2, 2.0], "lens_mm": 20},
    {"name": "cam_nook", "loc": [7.6, 4.4, 2.5], "look_at": [12.2, 2.2, 2.1], "lens_mm": 24},
    {"name": "cam_loft_down", "loc": [10.05, 4.0, 7.75], "look_at": [2.4, 4.0, 2.5], "lens_mm": 20,
     "note": "standing at the loft rail over the nook, looking down across the void to the hearth"},
    {"name": "cam_detail_mantel", "loc": [2.95, 3.15, 2.62], "look_at": [2.12, 3.6, 2.38], "lens_mm": 50,
     "note": "~0.6 m frame on the mantel vase and votive; f/2.8 focus on look_at"},
]

layout = {
    "size": [X, Y, Z],
    "palette": PALETTE,
    "layers": [["".join(grid[k][j]) for j in range(Y)] for k in range(Z)],
    "subblocks": subblocks,
    "props": props,
    "lights": lights,
    "cameras": cameras,
    "meta": {"name": "hearth_house", "version": 1, "units": "m, 1 block = 1 m, Z up",
             "floors_z": {"ground": 1.0, "loft": 6.0, "ceiling": 9.0},
             "window_wall": "south (y=0), two-storey glass x=2..7; sun should come from -Y",
             "rot_convention": "rot_z radians; 0 = asset front faces -Y (assets.py)",
             "rooms": {"great_room": "x1-8 y1-4 double height + y5-8 under loft (dining, stair)",
                       "hearth": "west wall x0-1 y3-5, firebox (1,4,1)",
                       "kitchen": "x10-12 y5-8 under loft, terracotta floor, brick walls",
                       "nook": "x10-12 y1-4 under loft, window seat + built-in shelves on x=12",
                       "loft": "k=6-8 over x9-12 y1-8 (bedroom) and x1-8 y5-8 (desk gallery)",
                       "stair": "y=8, x4->8 rising +x, arrive at (9,8) on the loft"}},
}

if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "layout")
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "house.json"), "w") as f:
        json.dump(layout, f, indent=1)
    solid = sum(c != "." for L in layout["layers"] for r in L for c in r)
    print("wrote", out, "solid blocks", solid, "subblocks", len(subblocks), "props", len(props))
