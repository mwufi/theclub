# P3 v2 builders: drop-in replacements for the same functions in lib/materials.py
# (they rely on materials.py helpers: T, _new_material, P, srgb, math)


def m_quartz_white(name):
    """Calacatta-style white quartz: long, meandering soft-grey veins that run roughly along one
    direction (rotate with vein_angle), jagged at small scale, fading in and out along their length,
    with a soft halo, a few hairline branches, faint cloud and fine speckle. Polished + thin coat."""
    m, t, b, out = _new_material(name)
    vec = t.texco().outputs["Object"]
    seed = t.value("seed", 0.0)
    vs = t.value("vein_scale", 1.0)
    ang = t.value("vein_angle", 12.0)          # degrees about object Z; 0 = veins along object X
    rot = t.node("ShaderNodeVectorRotate", rotation_type="Z_AXIS")
    t.set(rot.inputs["Vector"], vec)
    t.set(rot.inputs["Angle"], t.mul(ang, math.pi / 180.0))
    p = t.vmath("SCALE", rot.outputs[0], scale=vs)
    # domain warp: slow meander + small jaggedness
    _, w1 = t.noise(p, scale=0.9, detail=2.0, rough=0.5, w=seed)
    _, w2 = t.noise(p, scale=14.0, detail=3.0, rough=0.6, w=t.add(seed, 3.0))
    q = t.vmath("ADD", p, t.vmath("SCALE", t.vmath("SUBTRACT", w1, (0.5, 0.5, 0.5)), scale=0.28))
    q = t.vmath("ADD", q, t.vmath("SCALE", t.vmath("SUBTRACT", w2, (0.5, 0.5, 0.5)), scale=0.02))
    wscale = t.value("vein_width", 1.0)
    # primary veins: iso-line of a noise stretched ~14x along X -> long straight-ish runs
    n1, _ = t.noise(t.vmath("MULTIPLY", q, (0.16, 1.0, 1.0)), scale=2.0, detail=3.0, rough=0.45, w=seed)
    d1 = t.absv(t.sub(n1, 0.5))
    wn, _ = t.noise(p, scale=1.7, detail=2.0, w=t.add(seed, 5.0))
    wid = t.mul(t.add(0.0015, t.mul(t.smooth(wn, 0.35, 0.8), 0.005)), wscale)
    core = t.sub(1.0, t.smooth(d1, 0.0, wid))
    halo = t.mul(t.sub(1.0, t.smooth(d1, 0.0, t.mul(wid, 7.0))), 0.3)
    gn, _ = t.noise(p, scale=1.1, detail=2.0, w=t.add(seed, 7.0))
    gate = t.add(0.3, t.mul(t.smooth(gn, 0.3, 0.6), 0.7))     # veins fade in/out along their length
    v_main = t.mul(t.mx(core, halo), gate)
    # secondary hairlines (branching, more diagonal)
    rot2 = t.node("ShaderNodeVectorRotate", rotation_type="Z_AXIS")
    t.set(rot2.inputs["Vector"], q); rot2.inputs["Angle"].default_value = math.radians(-28)
    n2, _ = t.noise(t.vmath("MULTIPLY", rot2.outputs[0], (0.3, 1.0, 1.0)), scale=3.2, detail=4.0, rough=0.55,
                    w=t.add(seed, 11.0))
    d2 = t.absv(t.sub(n2, 0.5))
    v2 = t.sub(1.0, t.smooth(d2, 0.0, t.mul(wscale, 0.0016)))
    g2, _ = t.noise(p, scale=2.2, detail=2.0, w=t.add(seed, 13.0))
    v2 = t.mul(v2, t.mul(t.smooth(g2, 0.45, 0.6), 0.7))
    # tertiary: faint wide grey wisps along primary direction
    n3, _ = t.noise(t.vmath("MULTIPLY", q, (0.12, 1.0, 1.0)), scale=4.0, detail=3.0, w=t.add(seed, 17.0))
    wisp = t.mul(t.sub(1.0, t.smooth(t.absv(t.sub(n3, 0.5)), 0.0, 0.03)), 0.1)
    v_amt = t.value("vein_strength", 0.85)
    vk = t.mul(t.clamp01(t.add(t.add(v_main, v2), wisp)), v_amt)
    base = t.rgb("base_color", srgb("f2f0ec"))
    cloud, _ = t.noise(p, scale=5.0, detail=4.0, w=t.add(seed, 2.0))
    col = t.scalec(base, t.add(0.975, t.mul(cloud, 0.035)))
    sp, _ = t.noise(vec, scale=450.0, detail=1.0)
    col = t.scalec(col, t.sub(1.0, t.mul(t.smooth(sp, 0.72, 0.8), 0.05)))
    vc = t.rgb("vein_color", srgb("7b8086"))
    col = t.mixc(vk, col, vc)
    # veins are a touch less polished (resin vs. pigment)
    P(b, Base_Color=col, Roughness=t.add(0.05, t.mul(vk, 0.06)), Specular_IOR_Level=0.55,
      Coat_Weight=0.3, Coat_Roughness=0.03,
      Subsurface_Weight=0.08, Subsurface_Radius=(0.02, 0.02, 0.02), Subsurface_Scale=0.01)
    m.diffuse_color = srgb("f0eeea")
    return m


def m_moss_preserved(name):
    """Preserved reindeer moss sheet: irregular overlapping puffy clumps (1-3 cm, per-clump size),
    built from domain-warped Voronoi domes, finer sub-balls and frizzy tips; near-black crevices,
    deep green body, sparse lighter yellow-green tips and pale fibres.
    Height (0..1 * depth_m metres) drives the material Displacement output (method BUMP by default;
    set m.displacement_method = 'BOTH' + subdivide for real relief). The hairy tips stay on Normal bump."""
    m, t, b, out = _new_material(name)
    vec = t.texco().outputs["Object"]
    seed = t.value("seed", 0.0)
    cs = t.value("clump_scale", 1.0)
    p = t.vmath("ADD", t.vmath("SCALE", vec, scale=cs), t.comb(seed, t.mul(seed, 1.7), t.mul(seed, 0.6)))
    # domain warp so clumps are not cell-regular
    _, wc = t.noise(p, scale=9.0, detail=2.0, rough=0.5)
    pw = t.vmath("ADD", p, t.vmath("SCALE", t.vmath("SUBTRACT", wc, (0.5, 0.5, 0.5)), scale=0.05))

    def domes(v, scale, offs, rmin):
        vo = t.voronoi(t.vmath("ADD", v, offs), scale=scale, feature="F1", rand=1.0)
        r = t.add(rmin, t.mul(t.sep(vo.outputs["Color"])[0], 1.0 - rmin))      # per-clump size
        d = t.div(vo.outputs["Distance"], t.mul(r, 0.8))
        return t.mul(t.sub(1.0, t.powr(t.clamp01(d), 2.0)), t.add(0.6, t.mul(r, 0.4)))

    c1 = t.mx(domes(pw, 42.0, (0.0, 0.0, 0.0), 0.45), t.mul(domes(pw, 31.0, (5.3, 2.1, 0.7), 0.5), 0.9))
    c1 = t.mx(c1, t.mul(domes(pw, 60.0, (1.7, 8.2, 3.3), 0.4), 0.75))
    _, wc2 = t.noise(p, scale=60.0, detail=1.0)
    pw2 = t.vmath("ADD", p, t.vmath("SCALE", t.vmath("SUBTRACT", wc2, (0.5, 0.5, 0.5)), scale=0.006))
    c2 = domes(pw2, 170.0, (3.1, 1.7, 0.4), 0.5)
    tips, _ = t.noise(p, scale=650.0, detail=4.0, rough=0.7)
    big, _ = t.noise(p, scale=4.0, detail=3.0)
    h = t.add(t.add(t.mul(c1, 0.75), t.mul(c2, 0.25)), t.add(t.mul(tips, 0.15), t.mul(big, 0.22)))
    hn = t.clamp01(t.remap(h, 0.22, 1.15, 0.0, 1.0))
    dark = t.rgb("dark_color", srgb("12301a"))
    lightc = t.rgb("tip_color", srgb("355c28"))
    col = t.mixc(t.smooth(hn, 0.12, 0.6), srgb("020502"), dark)
    # lighter tips only on the tops of clumps, patchy
    tipmask = t.smooth(t.add(hn, t.mul(t.sub(tips, 0.5), 0.9)), 0.72, 1.1)
    pn, _ = t.noise(p, scale=18.0, detail=2.0, w=t.add(seed, 4.0))
    col = t.mixc(t.mul(tipmask, t.add(0.25, t.mul(t.smooth(pn, 0.4, 0.7), 0.55))), col, lightc)
    # broad dye variation between batches of moss
    hue, _ = t.noise(p, scale=2.2, detail=2.0, w=t.add(seed, 9.0))
    col = t.mixc(t.mul(t.smooth(hue, 0.5, 0.75), 0.35), col, srgb("1f3a18"))
    col = t.mixc(t.mul(t.sub(1.0, t.smooth(hue, 0.25, 0.45)), 0.3), col, srgb("12301c"))
    # sparse pale fibres
    fib, _ = t.noise(p, scale=900.0, detail=1.0, w=t.add(seed, 21.0))
    col = t.mixc(t.mul(t.smooth(fib, 0.78, 0.84), t.mul(hn, 0.5)), col, srgb("8a9a62"))
    P(b, Base_Color=col, Roughness=0.92, Sheen_Weight=0.18, Sheen_Roughness=0.5, Sheen_Tint=srgb("5a7f3a"),
      Specular_IOR_Level=0.2)
    depth = t.value("depth_m", 0.02)
    disp = t.node("ShaderNodeDisplacement")
    t.set(disp.inputs["Height"], hn)
    disp.inputs["Midlevel"].default_value = 0.0
    t.set(disp.inputs["Scale"], depth)
    t.link(disp.outputs[0], out.inputs["Displacement"])
    m.displacement_method = "BUMP"
    # hairy fine detail on the shading normal only
    P(b, Normal=t.bump(t.mul(tips, t.mul(depth, 0.12))))
    m.diffuse_color = srgb("17331a")
    return m


def m_plant_leaf(name):
    """Fern / foliage leaf. Per-leaflet colour variation (Geometry > Random Per Island, so every
    separate pinna island gets its own tone), lighter yellowish veins, slightly paler/matte underside,
    translucency for back-lit leaves.
    Veins: always a fine reticulate network (object space, ~4 mm cells). If the mesh has a leaf UV map
    (name in param `uv_map`, default "leaf_uv": u 0..1 base->tip, v 0..1 across, midrib at v=0.5) set
    param:use_uv = 1 to add a midrib + angled lateral veins."""
    m, t, b, out = _new_material(name)
    vec = t.texco().outputs["Object"]
    seed = t.value("seed", 0.0)
    geo = t.node("ShaderNodeNewGeometry")
    isl = geo.outputs["Random Per Island"]
    use_uv = t.value("use_uv", 0.0)
    uvn = t.node("ShaderNodeUVMap"); uvn.uv_map = "leaf_uv"
    uu, vv, _ = t.sep(uvn.outputs[0])
    # UV veins: midrib tapering to the tip + lateral veins sweeping toward the tip
    dv = t.absv(t.sub(vv, 0.5))
    midrib = t.sub(1.0, t.smooth(dv, 0.0, t.mul(t.sub(1.0, t.mul(uu, 0.7)), 0.035)))
    lat = t.fract(t.mul(t.sub(uu, t.mul(dv, 0.9)), t.value("lateral_count", 9.0)))
    lat = t.mul(t.sub(1.0, t.smooth(t.absv(t.sub(lat, 0.5)), 0.0, 0.06)), t.smooth(dv, 0.03, 0.06))
    uvveins = t.mul(t.mx(midrib, t.mul(lat, 0.85)), use_uv)
    # reticulate network (works without UVs)
    vor = t.node("ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE")
    t.set(vor.inputs["Vector"], t.vmath("ADD", vec, t.comb(seed, 0.0, 0.0)))
    vor.inputs["Scale"].default_value = 260.0
    net = t.mul(t.sub(1.0, t.smooth(vor.outputs["Distance"], 0.0, 0.05)), 0.3)
    veins = t.mx(net, uvveins)
    base = t.rgb("base_color", srgb("2e4f1e"))
    # per-leaflet tone: value 0.72..1.15 and a yellow-green shift on some
    col = t.scalec(base, t.add(0.72, t.mul(isl, 0.43)))
    r2, _, _ = t.rand3(t.comb(isl, t.add(seed, 3.1), 0.0))
    col = t.mixc(t.mul(t.powr(r2, 2.0), t.value("variation", 0.5)), col, srgb("5c7a26"))
    n, _ = t.noise(vec, scale=40.0, detail=3.0, w=seed)
    col = t.scalec(col, t.add(0.88, t.mul(n, 0.24)))
    # rare dry/brown leaflets
    col = t.mixc(t.mul(t.smooth(isl, 0.95, 0.985), 0.45), col, srgb("6b5a2a"))
    col = t.mixc(t.mul(veins, 0.6), col, srgb("9cb85a"))
    # underside paler and more matte
    back = geo.outputs["Backfacing"]
    col = t.mixc(t.mul(back, 0.35), col, srgb("6f8c4e"))
    P(b, Base_Color=col, Roughness=t.add(0.48, t.mul(back, 0.2)), Specular_IOR_Level=0.4,
      Normal=t.bump(t.mul(veins, -0.0002)))
    tr = t.node("ShaderNodeBsdfTranslucent")
    t.set(tr.inputs["Color"], t.mixc(0.45, t.scalec(col, 1.4), srgb("8cb030")))
    mix = t.node("ShaderNodeMixShader")
    t.set(mix.inputs[0], t.value("translucency", 0.35))
    t.link(b.outputs[0], mix.inputs[1]); t.link(tr.outputs[0], mix.inputs[2])
    t.link(mix.outputs[0], out.inputs["Surface"])
    m.diffuse_color = srgb("3c6e22")
    return m
