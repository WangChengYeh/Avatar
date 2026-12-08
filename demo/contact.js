// 兩個人的距離：身體不穿過對方，打中的那一下手腳碰得到。載入時把整段走一遍，算出對手每一刻要多站開（或靠近）幾公尺
import * as THREE from 'three';
const V = () => new THREE.Vector3(), STEP = 1 / 60;
// 身體當成膠囊：[骨頭, 到哪根骨頭, 粗細, 哪一段]。arm 是手（手碰手不算）
const CAPS = [['Hips', 'Spine2', .115], ['Spine2', 'Neck', .105], ['Head', '+head', .095],
  ...['Left', 'Right'].flatMap((s) => [[s + 'Arm', s + 'ForeArm', .042, 'arm'], [s + 'ForeArm', s + 'Hand', .035, 'arm'], [s + 'UpLeg', s + 'Leg', .075], [s + 'Leg', s + 'Foot', .055]])];
const TIP = { LeftHand: ['LeftForeArm', .07], RightHand: ['RightForeArm', .07], LeftFoot: ['LeftLeg', .07], RightFoot: ['RightLeg', .07] };
const LIMB = { LeftHand: ['LeftArm', 'LeftForeArm'], RightHand: ['RightArm', 'RightForeArm'], LeftFoot: ['LeftUpLeg', 'LeftLeg'], RightFoot: ['RightUpLeg', 'RightLeg'] };
function caps(a) { return CAPS.map(([p, q, r, kind]) => { const A = a.BONES[p].getWorldPosition(V()), B = q === '+head' ? A.clone().add(V().set(0, .13, 0).applyQuaternion(a.BONES.Head.getWorldQuaternion(new THREE.Quaternion()).multiply(a.WINV.Head))) : a.BONES[q].getWorldPosition(V()); if (q === '+head') A.lerp(B, .35); return { p, A, B, r, kind }; }); }
// 兩條線段最近的兩點
function nearest(a, b, c, d) {
  const u = b.clone().sub(a), v = d.clone().sub(c), w = a.clone().sub(c), A = u.dot(u), B = u.dot(v), C = v.dot(v), D = u.dot(w), E = v.dot(w), den = A * C - B * B, cl = (x) => Math.min(1, Math.max(0, x));
  let s = den > 1e-8 ? cl((B * E - C * D) / den) : 0, t = C > 1e-8 ? cl((B * s + E) / C) : 0; s = A > 1e-8 ? cl((B * t - D) / A) : 0;
  return [a.clone().addScaledVector(u, s), c.clone().addScaledVector(v, t)]; }
// 對手要往右（+x）退多少，這一對才剛好碰到
function push(p, q) { let x = 0; const A = q.A.clone(), B = q.B.clone(), r = p.r + q.r;
  for (let i = 0; i < 6; i++) { const [m, n] = nearest(p.A, p.B, A, B), d = n.sub(m), off = Math.hypot(d.y, d.z); if (off >= r) break; const want = Math.sqrt(r * r - off * off) - d.x; if (want < .002 || want > .6) break; x += want; A.x += want; B.x += want; }
  return Math.min(.6, x); }
export function spacing({ A, B, applyAt, strike, where, HITS, from, to, cuts, use }) {
  const n = Math.ceil((to - from) / STEP) + 1, off = new Float32Array(n), me = {};
  me.shift = (t) => { const x = Math.min(n - 1.001, Math.max(0, (t - from) / STEP)), i = Math.floor(x), f = x - i; return off[i] + (off[i + 1] - off[i]) * f; };
  use(me);
  const pose = (t) => { applyAt(A, t); applyAt(B, t); };
  const blur = (w) => { const o = Float32Array.from(off); for (let i = 0; i < n; i++) { let s = 0, k = 0; for (let j = -w; j <= w; j++) { const g = Math.exp(-4 * (j / w) ** 2), q = Math.min(n - 1, Math.max(0, i + j)); s += g * o[q]; k += g; } off[i] = s / k; } };
  const bump = (i0, v, before, after) => { for (let j = -before; j <= after; j++) { const q = i0 + j; if (q < 0 || q >= n) continue; const u = j < 0 ? 1 + j / before : 1 - j / after; off[q] += v * u * u * (3 - 2 * u); } };
  const need = () => { const o = new Float32Array(n); for (let i = 0; i < n; i++) { const t = from + i * STEP; if (!cuts.some(([a, b]) => t > a - .2 && t < b + .2)) continue; pose(t); strike(t); const busy = { A: [], B: [] }; for (const h of HITS) if (h.limb && Math.abs(t - h.t) < .16) busy[h.by].push(...LIMB[h.limb]);
    const ca = caps(A), cb = caps(B); let m = 0; for (const p of ca) for (const q of cb) { if (p.kind && q.kind) continue; if (busy.A.includes(p.p) || busy.B.includes(q.p)) continue; m = Math.max(m, push(p, q)); } o[i] = m; } return o; };
  const gapOf = (h) => { pose(h.t); strike(h.t); const by = h.by === 'A' ? A : B, vic = h.by === 'A' ? B : A, [lo, tip] = TIP[h.limb], J = by.BONES[lo].getWorldPosition(V()), E = by.BONES[h.limb].getWorldPosition(V()), end = E.clone().add(E.clone().sub(J).setLength(tip));
    let best = 9, spot = null; for (const c of caps(vic)) { if (h.part === 'guard' ? !/ForeArm/.test(c.p) : c.kind || (h.part === 'head' || h.part === 'top') !== (c.p === 'Head')) continue; if (h.part !== 'guard' && (h.part === 'leg') !== /Leg/.test(c.p)) continue; const [m, k] = nearest(end, end, c.A, c.B), d = m.distanceTo(k) - c.r; if (d < best) { best = d; spot = k.clone().add(m.sub(k).setLength(Math.min(c.r, m.length() || c.r))); const dir = end.clone().sub(k); if (dir.lengthSq() > 1e-6) spot = k.clone().add(dir.setLength(c.r)); } }
    return [best, spot, vic, end]; };
  const log = [];
  for (let k = 0; k < 7; k++) {
    const o = need(); let worst = 0, when = 0; for (let i = 0; i < n; i++) if (o[i] > worst) { worst = o[i]; when = from + i * STEP; }
    const wide = Float32Array.from(o, (_, i) => { let m = 0; for (let j = -5; j <= 5; j++) m = Math.max(m, o[i + j] || 0); return m; }); for (let i = 0; i < n; i++) off[i] += wide[i]; blur(6);
    if (k < 6) for (const h of HITS) if (h.limb) { const [g] = gapOf(h); if (g > .02) bump(Math.round((h.t - from) / STEP), -Math.min(.5, g), 10, 10); }
    log.push([worst.toFixed(3), when.toFixed(2)]); }
  const gaps = []; for (const h of HITS) if (h.limb) { const [g, spot, vic] = gapOf(h); gaps.push([h.t, h.limb, h.part, +g.toFixed(3)]); h.spot = spot; h.was = where(h); }
  const rest = need(); me.report = { log, gaps, left: [...rest].map((v, i) => [+(from + i * STEP).toFixed(2), +v.toFixed(3)]).filter(([, v]) => v > .04), maxShift: Math.max(...off), minShift: Math.min(...off) };
  return me; }
