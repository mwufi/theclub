// JS port of sfo_club/lib/inkprint.py (paint_tree_ring + guides). Same algorithm, steppable so the page can watch it paint.
const INK = {
  PAPER: [0.93, 0.925, 0.905], INK: [0.06, 0.065, 0.15], WASH: [0.46, 0.48, 0.62],
};

function rngFrom(seed) {                       // mulberry32 + helpers
  let a = (seed >>> 0) || 1;
  const r = () => { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
  r.uniform = (lo, hi) => lo + (hi - lo) * r();
  r.normal = (mu = 0, sd = 1) => { let u = 0; while (!u) u = r(); return mu + sd * Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * r()); };
  r.int = (lo, hi) => lo + Math.floor(r() * (hi - lo));
  return r;
}

// separable gaussian (3 box passes), in place on a Float32Array n x n
function blur(src, n, sigma) {
  if (sigma < 0.3) return src.slice();
  const w = Math.sqrt(12 * sigma * sigma / 3 + 1), wl = Math.floor(w) - (Math.floor(w) % 2 === 0 ? 1 : 0);
  const m = Math.round((12 * sigma * sigma - 3 * wl * wl - 12 * wl - 9) / (-4 * wl - 4));
  let a = src.slice(), b = new Float32Array(src.length);
  for (let i = 0; i < 3; i++) { const r = ((i < m ? wl : wl + 2) - 1) / 2; box(a, b, n, r, true); box(b, a, n, r, false); }
  return a;
}
function box(s, d, n, r, horiz) {
  const iarr = 1 / (r + r + 1), st = horiz ? 1 : n, ln = horiz ? n : 1;   // st: step along line, ln: step between lines
  for (let i = 0; i < n; i++) {
    const base = i * ln, fv = s[base], lv = s[base + (n - 1) * st];
    let val = (r + 1) * fv;
    for (let j = 0; j < r; j++) val += s[base + Math.min(j, n - 1) * st];
    for (let j = 0; j < n; j++) {
      const add = j + r < n ? s[base + (j + r) * st] : lv, sub = j - r - 1 >= 0 ? s[base + (j - r - 1) * st] : fv;
      val += add - sub; d[base + j * st] = val * iarr;
    }
  }
}

function sample(img, n, u, v) {
  let x = Math.min(Math.max(u * (n - 1), 0), n - 1.001), y = Math.min(Math.max(v * (n - 1), 0), n - 1.001);
  const x0 = x | 0, y0 = y | 0, fx = x - x0, fy = y - y0, i = y0 * n + x0;
  return img[i] * (1 - fx) * (1 - fy) + img[i + 1] * fx * (1 - fy) + img[i + n] * (1 - fx) * fy + img[i + n + 1] * fx * fy;
}

function noise1d(rng, n, scale) {
  const m = Math.max(2, Math.floor(n / Math.max(scale, 1)) + 3), k = new Float32Array(m), out = new Float32Array(n);
  for (let i = 0; i < m; i++) k[i] = rng.uniform(-1, 1);
  for (let i = 0; i < n; i++) { const x = n > 1 ? i * (m - 3) / (n - 1) : 0, x0 = Math.floor(x), f = x - x0; out[i] = k[x0] * (1 - f) + k[Math.min(x0 + 1, m - 1)] * f; }
  return out;
}

// ------------------------------------------------------------------ guides
function guideDict(d, res) {
  let sx = 0, sy = 0, sw = 0;
  for (let y = 0; y < res; y++) for (let x = 0; x < res; x++) if (d[y * res + x] > 0.22) { sx += x / res; sy += y / res; sw++; }
  sw = Math.max(sw, 1); const cx = sx / sw, cy = sy / sw, nb = 180;
  const bins = Array.from({ length: nb }, () => []);
  for (let y = 0; y < res; y++) for (let x = 0; x < res; x++) if (d[y * res + x] > 0.22) {
    const xx = x / res - cx, yy = y / res - cy, th = Math.atan2(yy, xx);
    bins[((Math.floor((th + Math.PI) / (2 * Math.PI) * nb) % nb) + nb) % nb].push(Math.hypot(xx, yy));
  }
  let R = bins.map(b => { if (b.length <= 20) return NaN; b.sort((p, q) => p - q); return b[Math.min(b.length - 1, Math.floor(0.95 * (b.length - 1)))]; });
  const good = R.map((v, i) => isNaN(v) ? -1 : i).filter(i => i >= 0);
  if (!good.length) R = R.map(() => 0.3);
  else R = R.map((v, i) => {
    if (!isNaN(v)) return v;
    let a = good.filter(g => g < i).pop(), b = good.find(g => g > i);
    if (a === undefined) a = good[good.length - 1] - nb; if (b === undefined) b = good[0] + nb;
    const va = R[(a + nb) % nb], vb = R[b % nb]; return va + (vb - va) * (i - a) / (b - a);
  });
  const ker = []; for (let k = -12; k <= 12; k++) ker.push(Math.exp(-0.5 * (k / 4.5) ** 2));
  const ks = ker.reduce((p, q) => p + q);
  const Rs = R.map((_, i) => ker.reduce((acc, w, j) => acc + w * R[(i + j - 12 + nb) % nb], 0) / ks);
  return { density: d, res, center: [cx, cy], radius: Float32Array.from(Rs) };
}

function guideFromCanvas(cv, { res = 384, paperPct = 75, inkPct = 1.5, blurPx = 1.5 } = {}) {
  const c = document.createElement('canvas'); c.width = c.height = res;
  const g = c.getContext('2d', { willReadFrequently: true });
  const s = Math.min(cv.width, cv.height);
  g.drawImage(cv, (cv.width - s) / 2, (cv.height - s) / 2, s, s, 0, 0, res, res);
  const px = g.getImageData(0, 0, res, res).data, L = new Float32Array(res * res);
  for (let i = 0; i < L.length; i++) L[i] = (0.299 * px[4 * i] + 0.587 * px[4 * i + 1] + 0.114 * px[4 * i + 2]) / 255;
  const sorted = Float32Array.from(L).sort(), pct = p => sorted[Math.floor(p / 100 * (sorted.length - 1))];
  const paper = pct(paperPct), ink = pct(inkPct), d = new Float32Array(res * res);
  for (let i = 0; i < d.length; i++) d[i] = Math.min(Math.max((paper - L[i]) / Math.max(paper - ink, 1e-3), 0), 1);
  return guideDict(blur(d, res, blurPx * res / 512), res);
}

function valueNoise(rng, res, cells) {
  const k = new Float32Array((cells + 1) * (cells + 1)).map(() => rng()), o = new Float32Array(res * res);
  for (let y = 0; y < res; y++) for (let x = 0; x < res; x++) {
    const fx = x / res * cells, fy = y / res * cells, x0 = fx | 0, y0 = fy | 0;
    let tx = fx - x0, ty = fy - y0; tx = tx * tx * (3 - 2 * tx); ty = ty * ty * (3 - 2 * ty);
    const i = y0 * (cells + 1) + x0;
    o[y * res + x] = (k[i] * (1 - tx) + k[i + 1] * tx) * (1 - ty) + (k[i + cells + 1] * (1 - tx) + k[i + cells + 2] * tx) * ty;
  }
  return o;
}
function mottle(d, res, seed, amt) {             // light/dark zones like a real inked log
  const rng = rngFrom(seed * 7 + 1), z = new Float32Array(res * res);
  [[4, 1], [9, 0.5], [20, 0.33]].forEach(([c, w]) => { const v = valueNoise(rng, res, c); for (let i = 0; i < z.length; i++) z[i] += w * v[i]; });
  let lo = Infinity, hi = -Infinity; for (const v of z) { lo = Math.min(lo, v); hi = Math.max(hi, v); }
  for (let i = 0; i < d.length; i++) d[i] *= 1 - amt + amt * (z[i] - lo) / (hi - lo);
  return d;
}

function proceduralGuide(seed, { res = 384, radius = 0.36, cracks = 5, gaps = 2, wobble = 0.1, mott = 0.7 } = {}) {
  const rng = rngFrom(seed), cx = rng.normal(0, 0.02), cy = rng.normal(0, 0.02);
  const amp = [], ph = []; for (let k = 1; k <= 6; k++) { amp.push(rng.normal(0, wobble) / k); ph.push(rng.uniform(0, 2 * Math.PI)); }
  const cr = [], gp = [];
  for (let i = 0; i < cracks; i++) cr.push([rng.uniform(-Math.PI, Math.PI), rng.uniform(0.01, 0.05), rng.uniform(0, 0.6)]);
  for (let i = 0; i < gaps; i++) gp.push([rng.uniform(-Math.PI, Math.PI), rng.uniform(0.2, 0.6), rng.uniform(0.75, 0.95)]);
  const d = new Float32Array(res * res);
  for (let y = 0; y < res; y++) for (let x = 0; x < res; x++) {
    const xx = x / res - 0.5 - cx, yy = y / res - 0.5 - cy, r = Math.hypot(xx, yy), th = Math.atan2(yy, xx);
    let R = 1; for (let k = 0; k < 6; k++) R += amp[k] * Math.cos((k + 1) * th + ph[k]); R *= radius;
    let v = r < R ? 0.75 + 0.25 * rng() : 0;
    const da = a0 => Math.abs(Math.atan2(Math.sin(th - a0), Math.cos(th - a0)));
    for (const [a0, w, r0] of cr) if (da(a0) < w * (r / radius + 0.2) && r > r0 * R) v = 0;
    for (const [a0, w, f] of gp) if (da(a0) < w && r > R * f) v = 0;
    d[y * res + x] = v;
  }
  return guideDict(blur(mottle(d, res, seed, mott), res, 2.0 * res / 512), res);
}

function shapeGuide(kind, seed, res = 384) {
  const c = document.createElement('canvas'); c.width = c.height = res;
  const g = c.getContext('2d', { willReadFrequently: true }); g.fillStyle = '#000'; g.fillRect(0, 0, res, res); g.fillStyle = '#ebebeb'; g.beginPath();
  const m = res / 2;
  if (kind === 'star') for (let i = 0; i < 10; i++) { const r = (i % 2 ? 0.2 : 0.4) * res, a = Math.PI * i / 5 - Math.PI / 2; g.lineTo(m + r * Math.cos(a), m + r * Math.sin(a)); }
  else for (let i = 0; i < 400; i++) { const t = i / 400 * 2 * Math.PI, x = 16 * Math.sin(t) ** 3, y = 13 * Math.cos(t) - 5 * Math.cos(2 * t) - 2 * Math.cos(3 * t) - Math.cos(4 * t); g.lineTo(m + x * res / 42, m - y * res / 42 - res * 0.03); }
  g.fill();
  const px = g.getImageData(0, 0, res, res).data, d = new Float32Array(res * res), rng = rngFrom(seed);
  for (let i = 0; i < d.length; i++) d[i] = px[4 * i] / 255 * (0.8 + 0.2 * rng());
  return guideDict(blur(mottle(d, res, seed, 0.5), res, 2.0 * res / 512), res);
}

// ------------------------------------------------------------------ painter (generator: yields after each stroke)
function* paintTreeRing(guide, S, o, state) {
  const rng = rngFrom(o.seed);
  const n0 = guide.res, G0 = guide.density, G = new Float32Array(G0.length);
  for (let i = 0; i < G.length; i++) { let g = Math.min(Math.max((G0[i] - o.guide_floor) / (o.guide_ceiling - o.guide_floor), 0), 1); G[i] = g * g * (3 - 2 * g); }
  state.G = G;
  const [cx, cy] = guide.center, Rb = guide.radius, nb = Rb.length;
  const acc = state.acc, dark = state.dark;
  let Rmean = 0; for (const r of Rb) Rmean += r / nb;
  const rings = o.rings || Math.floor(Math.min(Math.max(Rmean * 2048 / 9, 40), 140));   // count as at 2048 px, like the real prints
  const Rof = th => { const f = (th + Math.PI) / (2 * Math.PI) * nb, fl = Math.floor(f), i0 = ((fl % nb) + nb) % nb, fr = f - fl; return Rb[i0] * (1 - fr) + Rb[(i0 + 1) % nb] * fr; };
  let layer = state.layers.rings;
  const stamp = (u, v, cov, dk, L) => {
    for (let i = 0; i < L; i++) {
      if (cov[i] <= 0.02) continue;
      const x = Math.floor(u[i] * S), y = Math.floor(v[i] * S);
      if (x < 0 || x >= S || y < 0 || y >= S) continue;
      const k = y * S + x, c = cov[i], d = dk[i] * c;
      if (c > acc[k]) acc[k] = c; if (d > dark[k]) dark[k] = d; if (c > layer[k]) layer[k] = c;
    }
    state.points += L; state.lastU = u; state.lastV = v; state.lastL = L;
  };
  // ring radii, denser toward the bark
  let t = [], cum = 0;
  for (let i = 0; i < rings; i++) { cum += rng.uniform(1 - o.ring_jitter, 1 + o.ring_jitter) * (1.35 + (0.7 - 1.35) * i / Math.max(rings - 1, 1)); t.push(cum); }
  t = t.map(x => 0.02 + 0.96 * x / cum); state.t = t;
  const wa = [0, 1, 2, 3].map(() => rng.normal(0, 0.02)), wp = [0, 1, 2, 3].map(() => rng.uniform(0, 2 * Math.PI));
  const U = new Float32Array(1 << 16), V = new Float32Array(1 << 16), C = new Float32Array(1 << 16), D = new Float32Array(1 << 16);
  state.phase = 'rings';
  for (const ti of t) {
    const circ = 2 * Math.PI * ti * Rmean * S, n = Math.floor(circ * 1.6) + 64, off0 = rng.uniform(0, 2 * Math.PI);
    const th = new Float32Array(n), rr = new Float32Array(n), nz = noise1d(rng, n, n / 18);
    for (let i = 0; i < n; i++) {
      let a = -Math.PI + 2 * Math.PI * i / n + off0; a = Math.atan2(Math.sin(a), Math.cos(a)); th[i] = a;
      let wob = 0.012 * nz[i]; for (let k = 0; k < 4; k++) wob += wa[k] * Math.cos((k + 2) * a + wp[k]);
      rr[i] = ti * Rof(a) * (1 + wob);
    }
    const width = Rmean / rings * rng.uniform(0.55, 0.95);
    let pos = 0;
    while (pos < n) {
      let L = Math.floor(rng.uniform(0.25, 1.2) * n / (2 * Math.PI)); L = Math.min(Math.max(16, L), n - pos);
      const load = rng.uniform(0.75, 1.0), deplete = rng.uniform(0.15, 0.65), press = noise1d(rng, L, L / 3);
      for (let b = 0; b < o.bristles; b++) {
        const bo = (b / Math.max(o.bristles - 1, 1) - 0.5);
        const rs = rng.uniform(0.6, 1.4), nz2 = noise1d(rng, L, rng.uniform(4, 30));
        for (let i = 0; i < L; i++) {
          const s = L > 1 ? i / (L - 1) : 0, p = 0.8 + 0.2 * press[i];
          const bink = Math.min(Math.max(load - deplete * s * rs + 0.35 * nz2[i], 0), 1);
          const r_ = rr[pos + i] + bo * width * (0.9 + 0.2 * p), a = th[pos + i];
          const u = cx + r_ * Math.cos(a), v = cy + r_ * Math.sin(a);
          const g = Math.min(Math.max(sample(G, n0, u, v), 0), 1) ** o.guide_gamma;
          const skip = rng() < 0.25 * (1 - bink) + 0.1;
          C[i] = (skip ? 0 : Math.min(bink * 1.4, 1)) * Math.min(g * 1.6, 1) * o.ring_weight;
          D[i] = Math.min(Math.max((sample(G0, n0, u, v) - 0.25) / 0.6, 0), 1) ** 1.3 * (1 - o.wash * (1 - bink));
          U[i] = u; V[i] = v;
        }
        for (let j = 0; j < 2; j++) {
          const u2 = new Float32Array(L), v2 = new Float32Array(L);
          for (let i = 0; i < L; i++) { u2[i] = U[i] + rng.normal(0, 0.25 / S); v2[i] = V[i] + rng.normal(0, 0.25 / S); }
          stamp(u2, v2, C, D, L);
        }
      }
      yield;
      if (pos + L >= n) break;
      pos += Math.max(8, Math.floor(L * rng.uniform(0.7, 0.95)));
    }
  }
  // radial drag
  state.phase = 'radial'; layer = state.layers.radial;
  for (let k = 0; k < o.radial_strokes; k++) {
    const th0 = rng.uniform(-Math.PI, Math.PI), Rk = Rof(th0);
    const r0 = rng.uniform(0, 0.75) * Rk, r1 = Math.min(Rk * 1.01, r0 + rng.uniform(0.15, 0.6) * Rk);
    const L = Math.min(Math.max(12, Math.floor((r1 - r0) * S * 1.6)), U.length);
    const curve = rng.normal(0, 0.04), wdt = rng.uniform(0.004, 0.02), nbr = rng.int(5, 12);
    const load = rng.uniform(0.6, 1.0), dep = rng.uniform(0.2, 0.8);
    for (let b = 0; b < nbr; b++) {
      const off = (b / Math.max(nbr - 1, 1) - 0.5) * wdt, nz = noise1d(rng, L, rng.uniform(3, 20));
      for (let i = 0; i < L; i++) {
        const s = L > 1 ? i / (L - 1) : 0, rr_ = r0 + (r1 - r0) * s, a = th0 + curve * s * s;
        const bink = Math.min(Math.max(load - dep * s + 0.4 * nz[i], 0), 1);
        const u = cx + rr_ * Math.cos(a) - off * Math.sin(a), v = cy + rr_ * Math.sin(a) + off * Math.cos(a);
        const g = Math.min(Math.max(sample(G, n0, u, v), 0), 1) ** o.guide_gamma;
        const skip = rng() < 0.3 * (1 - bink) + 0.08;
        C[i] = (skip ? 0 : Math.min(bink * 1.3, 1)) * Math.min(g * 1.5, 1) * o.radial_weight;
        D[i] = Math.min(Math.max((sample(G0, n0, u, v) - 0.25) / 0.6, 0), 1) ** 1.3;
        U[i] = u; V[i] = v;
      }
      stamp(U.slice(0, L), V.slice(0, L), C, D, L);
    }
    yield;
  }
  // bark
  state.phase = 'bark'; layer = state.layers.bark;
  const n = Math.floor(2 * Math.PI * Rmean * S * 1.6);
  const BU = new Float32Array(n), BV = new Float32Array(n), BC = new Float32Array(n), BD = new Float32Array(n).fill(1);
  for (let b = 0; b < 14; b++) {
    const off = rng.uniform(-0.012, 0.004), nz = noise1d(rng, n, rng.uniform(20, 120));
    for (let i = 0; i < n; i++) {
      const a = -Math.PI + 2 * Math.PI * i / n, r = Rof(a) + off;
      const bink = Math.min(Math.max(0.9 + 0.5 * nz[i], 0), 1);
      const u = cx + r * Math.cos(a), v = cy + r * Math.sin(a);
      BU[i] = u; BV[i] = v; BC[i] = (bink > 0.45 ? 1 : 0) * Math.min(sample(G, n0, u, v) * 1.3, 1) * o.bark_weight;
    }
    stamp(BU.slice(), BV.slice(), BC, BD, n);
    yield;
  }
  state.phase = 'done';
}

// paper texture, made once per size
function makePaper(S, seed) {
  const rng = rngFrom(seed + 99), h = S >> 1, tooth = new Float32Array(S * S);
  const t0 = new Float32Array(h * h).map(() => Math.min(Math.max(rng.normal(0, 1) * 0.15 + 0.5, 0), 1));
  for (let y = 0; y < S; y++) for (let x = 0; x < S; x++) {
    const fx = Math.min(x / 2, h - 1.001), fy = Math.min(y / 2, h - 1.001), x0 = fx | 0, y0 = fy | 0, ax = fx - x0, ay = fy - y0, i = y0 * h + x0;
    tooth[y * S + x] = (t0[i] * (1 - ax) + t0[i + 1] * ax) * (1 - ay) + (t0[i + h] * (1 - ax) + t0[i + h + 1] * ax) * ay - 0.5;
  }
  const mott = valueNoise(rng, S, Math.max(4, S >> 4));
  return { tooth, mott };
}

// acc/dark -> RGBA pixels
function composite(state, S, o, pal, paper, out, layersOn) {
  let acc = state.acc;
  if (layersOn && !(layersOn.rings && layersOn.radial && layersOn.bark)) {
    acc = new Float32Array(S * S);
    for (const k of ['rings', 'radial', 'bark']) if (layersOn[k]) { const l = state.layers[k]; for (let i = 0; i < acc.length; i++) if (l[i] > acc[i]) acc[i] = l[i]; }
  }
  const cov = blur(acc, S, 1.5 * S / 2048), dk = blur(state.dark, S, 1.2 * S / 2048);
  const [pr, pg, pb] = pal.paper, [ir, ig, ib] = pal.ink, [wr, wg, wb] = pal.wash, tooth = paper.tooth, mott = paper.mott;
  for (let i = 0, j = 0; i < cov.length; i++, j += 4) {
    const c0 = Math.min(cov[i] * o.ink_body, 1), d = Math.min(Math.max(dk[i] / Math.max(c0, 1e-3), 0), 1);
    const pf = 1 + o.paper_tex * tooth[i] + 0.015 * (mott[i] - 0.5), c = Math.min(Math.max(c0 * (1 - 0.25 * tooth[i]), 0), 1);
    out[j] = 255 * Math.min(pr * pf * (1 - c) + (ir * d + wr * (1 - d)) * c, 1);
    out[j + 1] = 255 * Math.min(pg * pf * (1 - c) + (ig * d + wg * (1 - d)) * c, 1);
    out[j + 2] = 255 * Math.min(pb * pf * (1 - c) + (ib * d + wb * (1 - d)) * c, 1);
    out[j + 3] = 255;
  }
}
