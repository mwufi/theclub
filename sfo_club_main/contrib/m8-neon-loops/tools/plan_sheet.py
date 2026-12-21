"""Elevation + plan drawing of the solved loop field (seed 8) -> loop_field_sheet.png.
Run with the bpy venv python (needs mathutils); draws with numpy only (writes a PPM-free PNG via bpy image)."""
import sys, os, json
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), os.environ.get("SFO_LIB", "/home/claude/m8/lib")]
import numpy as np
import main_neon_loops as NL
loops = NL.plan_loops(int(sys.argv[1]) if len(sys.argv) > 1 else 8)
out = dict(loops=[dict(P=lp["P"].tolist(), span=lp["span"], length=lp["length"], ell=lp["ell"],
                       cords=lp["cords"], residual=lp["residual"]) for lp in loops],
           outline=NL.soffit_outline(NL.SOFFIT["length"], NL.SOFFIT["depth"], NL.SOFFIT["r_start"],
                                     NL.SOFFIT["r_end"]).tolist(), z_under=NL.SOFFIT["z_under"])
json.dump(out, open(sys.argv[2] if len(sys.argv) > 2 else "loop_field.json", "w"))
print(len(loops), "loops; tube total %.1f m" % sum(l["length"] for l in loops))
