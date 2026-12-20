"""Repaint the three SFO tree-ring prints with the ink-brush painter (inkprint.py).
Guides: rect_<name>.png = the print rectified from Zen's photos (frame inner edge -> square).
usage: python3 make_prints.py [size]   -> print_<name>.png next to this file"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import inkprint as IP
size = int(sys.argv[1]) if len(sys.argv) > 1 else 2048
for i, n in enumerate(("left", "middle", "right")):          # desk-wall order, x = 0.89 / 2.49 / 4.02
    g = IP.guide_from_image(os.path.join(HERE, f"rect_{n}.png"), window=(0.105, 0.895))
    IP.save(IP.paint_tree_ring(g, size=size, seed=3 + 7 * i), os.path.join(HERE, f"print_{n}.png"))
    print("painted", n)
