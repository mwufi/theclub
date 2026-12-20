# SFO Club main room — parallel briefs (one exquisite element each)

Read README.md in this folder first: it has the shared setup, the photo index and the provisional layout.
Output for every piece goes to contrib/<id>/. M0 goes first if a slot allows; every other piece can start at once,
using the provisional layout and its own scale cues. M28 integrates at the end.

## Measurement
**M0 plan-measure** — the measured plan for the whole main room.
- Inputs: all the photos, the video and IMG_4975 (which ties this room to the work-room door already measured in
  /mnt/project-files/sfo_club/contrib/p7-room-measure).
- Method: solve the photo cameras by vanishing points, as P7 did (its tools/ are reusable). Use known sizes: doors
  2.3 m, counters 0.9 m, bar top ~1.07 m, chairs and people, floor tiles (measure the module from the photos).
- Deliver:
  - PLAN.md and plan.json: walls, ellipses (centre, axes, rotation), column grid, coffer module, bar line, buffet line,
    window line, ceiling heights, furniture zones, each with a confidence
  - plan_topview.png
  - cams/*.npy for every photo

## Ceilings and architecture
**M1 star-ceiling** — the two perforated "star" ovals (4975, 4979, 4983, 4985, 4986, video). This is the signature
element.
- Panels: curved-edge metal panels cut to the ellipse, with fine panel joints (seen as thin lines) and holes of 15 to
  60 mm in drifting clusters. Some holes are mirror-finished discs that catch red and green reflections; look closely
  at 4983 and 4986.
- Light comes from a warm plenum behind the holes. Add the speakers, sprinklers and smoke detectors set into the field.
- The rim: the oval edge turns down into a curved white drywall soffit band, with the LED cove hidden in a reveal that
  washes the band. The inner drum of the 2nd oval is also yours.
- Start from lounge_v2.perforated_ceiling and extend it to elliptical boundaries, curved panels and the rim detail.

**M2 coffered-ceiling** — the wood coffered ceiling over the bar zone (4987, 4988, 4989, 4990).
- A grid of deep coffers in figured cherry/fir veneer, each with a stepped inner frame and an amber LED strip in the
  step that lights the coffer lid. The individual LED dots are visible.
- Dark reveal lines (black shadow gaps) between the beams, and a speaker and sprinkler in some coffers.
- The thick wood-wrapped fascia where the coffered field meets the white ceiling.
- Use woodcraft.py veneers. LED colour about 2200 to 2400 K.

**M3 drywall-soffits** — everything else overhead.
- The fireplace oval cove: a two-step reveal with a warm wash (4978).
- The dark venetian-plaster curved soffit over the mural banquette (4987), with its burnished metallic sheen.
- The wood-faced curved bulkhead over the buffet with its cove (4979, 4986).
- Linear slot diffusers, round speakers, downlights, smoke detectors and exit signs (generic, no text other than EXIT).
- White painted ceilings.

**M4 columns** — the dark square columns clad in vertical ribbed glazed tile (4985, 4990, 4991).
- Elongated tile, about 4 x 30 cm, in a stacked bond, with a convex ribbed face, a glossy deep blue-black glaze that
  varies from tile to tile, and grout lines.
- Also: the white plastered columns and pilasters around the buffet and phone rooms, base trims and corner guards.

**M5 floors** — every floor finish and transition.
- Large-format grey porcelain (about 60 x 120 cm) with subtle veining and a satin sheen.
- The white marble elongated-hex tile at the entry and the buffet path (4975, 4986).
- The white penny or hex mosaic with black flower dots and a black border, in front of the bar (4991, 4992).
- The round and oval dark-green rugs under the lounge groups (4975, 4976, 4989).
- Metal transition strips.

**M6 walls** — the vertical surfaces that aren't features.
- The shimmering textured wallcovering behind the buffet (4979, 4985).
- The louvered wood panels and doors (4985).
- The phone-room fronts: dark metal frames with acid-etched glass carrying an ORIGINAL tree-ring line graphic (4985,
  4991).
- The stainless kitchen double swing doors with porthole windows and kick plates (4991).
- Painted walls with dark base, thermostats, outlets, wall-mounted TVs in white frames, and a digital menu totem.

**M26 window-airside** — the floor-to-ceiling window wall and the view.
- Glazing with mullions and the sill line (4987, 4992), and a low-iron glass guard rail at the fireplace overlook (4978).
- Beyond: the terminal concourse below and its roof, then the apron with a parked jet bridge or plane silhouettes and a
  bright overcast sky.
- Physically plausible glass, with reflections of the room.

## Bar
**M7 bar-counter** — the bar die and top (4989, 4991, 4992).
- The front is clad in a 3D "tumbling blocks" hex tile (white, grey and charcoal faces that read as cubes), with a
  recessed LED toe-kick glow and a black stone top with an eased, slightly rounded nose.
- The curved return at the end, the footrest rail, a bag hook rail, and power outlets under the top.

**M8 neon-loops** — the white LED flex-tube pendant loops over the bar (4988, 4989, 4991, 4992).
- About 40 hanging U loops of about 30 mm diffused silicone tube, glowing, overlapping in depth. Each end has a
  brushed metal ferrule and cord.
- They hang from the curved soffit: wood-veneer fascia, black underside, and a cove up-light on its top edge.
- Loop shapes from a hanging-chain (catenary) solve with varied lengths.

**M9 back-bar** — the shelving wall behind the bar.
- Wood and black metal shelves on a dark green vertical tile wall, with an antiqued green stone or mirror backsplash.
- Rows of books with varied spines, a liquor-bottle wall (glass, liquid with absorption, generic ORIGINAL labels),
  wine bottles, glassware, beer taps, wine-dispenser cabinets, a POS screen and jars of olives and cherries.
- Two TVs showing generic sports-graphics content (no real logos or broadcasts).

**M10 bar-stools** — tan leather counter stools (4989, 4991, 4992).
- A curved shell back that wraps into the seat, with a welted edge.
- A slim black steel four-leg frame with a footring, and a back grab-handle loop on some.
- Leather with creases and wear.

## Seating and tables
**M11 olive-tub-chair** — the olive-green swivel lounge chair (4975, 4986, 4983).
- A tall tapered back that flows into the arms, a tight seat, and a boucle or chenille weave in olive.
- A black 4-star swivel base on glides.
- Start from lounge_v2.lounge_chair_v2, but match the real proportions much more closely.

**M12 leather-club-chairs** — the beige/taupe leather club chairs in rows (4987, 4989, 4992) and the tan leather tub
chairs at the mural (4996).
- Square-track arms, piped seams, loose seat cushions and sled bases. Leather with grain, creases, sheen and edge
  darkening.

**M13 dining-set** — the round white marble pedestal dining and bistro tables (4986, 4996) and the green upholstered
dining side chairs with slim black legs (4986).
- The marble has soft grey veins and an eased edge.
- Table bases are black or bronze.
- Include the small table tent cards (blank or original text).

**M14 banquettes** — three upholstered runs:
- the dark green channel-tufted curved banquette under the mural (4996)
- the grey curved banquette ringing the fireplace, with velvet and knit throw pillows (4976, 4978)
- the charcoal modular sofas by the window (4992)

All with real channel stitching, seat-cushion breaks and fabric drape. Build them as parametric builders along a
curve.

**M15 rope-chairs-drums** — the woven-cord armchairs around the fireplace (4976).
- A teak-like frame with a woven rope lattice back and sides, and a seat cushion.
- The round wood drum side tables (also at 4975 and 4986).
- Model the rope as real swept tubes in an over/under weave.

## Features
**M16 hanging-fireplace** — the suspended black cone fireplace (4976).
- A tall flared flue from the ceiling down into an inverted cone hood, a glass cylinder screen, and a bowl hearth with
  logs and embers.
- The flame as an emissive volume that is animated or seed-varied.
- Matte black high-temperature paint with heat discolouration at the hood rim.

**M17 diamond-wood-wall** — the vertical plank wall with scattered diamond-shaped carved recesses (4976, 4978).
- Planks with varied tones (reclaimed oak/walnut).
- Diamond pockets carved at a tilt so each catches light differently, in a falling-leaves scatter that is denser at
  the top.
- Vertical light slots between the panels, and grazing light from above.

**M18 stone-mobile** — the spiral mobile (4976, 4978).
- A black steel ring with a helical rod spiralling down.
- Many cords carrying river stones, pebbles, wooden beads and small leaf-shaped metal pieces.
- Each stone is a unique smooth pebble with speckle and polish.

**M19 mural-wall** — an ORIGINAL large mural in the spirit of 4996: contour-line drawing of pines and peaks in green and
ochre on a warm parchment ground, with a lone bird.
- Generate it procedurally (layered noise contours, tree silhouettes) as an image texture. Do not copy the real
  artwork.
- A subtle matte wallcovering texture and its downlight scallops.

**M20 fern-planters** — every planted trough.
- The long fern trough on the white marble ledge behind the fireplace banquette (4978).
- The fern crown on the bookcase (4990).
- The tall dark planter boxes in the dining room (4979).
- The small potted plants on the buffet.
- Use plants_real.py: Boston fern masses with real pinnae, a few other species, drape over edges, and a soil/moss top.

**M21 cube-bookcase** — the wood box-grid bookcase (4990).
- Open veneered boxes of varied sizes with thick edges and inset backs, stacked into a long wall.
- A veneered plinth wall above, which carries the fern trough.

**M22 shelf-objets** — everything on the bookcase and the back-bar shelves.
- Books: varied sizes, colours, original spines.
- Large wooden letter tiles spelling S F O (original type, our own design), oversized wooden puzzle pieces and a
  stacking-block tower.
- A red wire bridge model, a ribbed black vase, a stone sphere, a small air plant on stone, a snake plant in a stacked
  pot, and amber glass.

**M23 buffet** — the buffet counter run (4979, 4986).
- A white quartz top and a lit vertical-slat wood front with LED underglow.
- Glass sneeze guards on black metal frames, with display trays, chafing dishes and bowls of fruit and salads (real
  modelled food).
- Coffee and espresso machines, cup stacks, juice dispensers, signage holders and small greenery.

**M24 starburst-chandelier** — an ORIGINAL branching cluster chandelier in the spirit of the one at the back (4975,
4985, 4991).
- A dense sphere of fine branching metal stems, each ending in a small leaf-shaped LED diffuser.
- Bright, sparkly, warm.

## Light, life, integration
**M25 lighting** — the light rig for the whole space, calibrated to the photos.
- Sources: the star plenum, coves, coffer LEDs, neon loops, fireplace flame, downlights and buffet underglow.
- Daylight through the window wall.
- Exposure and white balance against the photos (warm interior, cool window).
- Presets: day (4987, 4992) and evening (4975, 4983).
- Build on contrib-q/q2-lighting-physics.

**M27 life-props** — table and floor dressing.
- Cups, saucers, glasses with liquid, plates with food, phones and laptops.
- Luggage, backpacks and coats over chairs.
- Tasteful low-detail people figures in the lounge_v2.figure style. No real people.
- A scatter tool that dresses a zone at a chosen density.

**M28 integrator** — assemble the main room.
- Use M0's plan and every contrib module.
- Cameras matched to 4975, 4976, 4979, 4986, 4987, 4989, 4990, 4991 and 4996.
- Final renders and photo | render comparison sheets.
- A gap list of what still reads wrong.
- Deliver: scene/build_main.py, main_room.blend and renders/.
