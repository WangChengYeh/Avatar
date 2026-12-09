// 腳不滑：踩在地上的那隻腳釘在原地，身體走遠了才抬起來跨一步。載入時把整段走一遍算好，畫的時候用兩段骨頭的 IK 把腳放過去
import * as THREE from 'three';
const V = () => new THREE.Vector3(), Q = () => new THREE.Quaternion(), STEP = 1 / 60, FAR = .13, LAST = 11, HIGH = .055;      // FAR：身體離開釘住的腳幾公尺要跨步；LAST：一步幾格；HIGH：抬多高
const smooth = (u) => u * u * (3 - 2 * u);
export function footing(a, { applyAt, spin, cuts, HITS, by }) {
  const from = cuts[0][0] - .2, to = cuts.at(-1)[1], n = Math.ceil((to - from) / STEP) + 1, out = {}; const SIDES = ['Left', 'Right'];
  const at = { Left: [], Right: [] }, down = { Left: [], Right: [] }, yaw = [];
  for (let i = 0; i < n; i++) { const t = from + i * STEP; applyAt(a, t); yaw.push(a.root.rotation.y); const K = a.keys; let k = 0; while (k < K.length - 2 && t >= K[k + 1][0]) k++; const free = K[k][2].hip !== undefined || K[k + 1][2].hip !== undefined;
    for (const s of SIDES) { const f = a.BONES[s + 'Foot'].getWorldPosition(V()), toe = a.BONES[s + 'ToeBase'].getWorldPosition(V()); at[s].push(f); const low = Math.min(f.y - a.floorRest[s + 'Foot'], toe.y - a.floorRest[s + 'ToeBase']);
      down[s].push(!free && low < .035 && !HITS.some((h) => h.by === by && h.limb === s + 'Foot' && t > h.t - .3 && t < h.t + .25)); } }
  for (const s of SIDES) { out[s] = Array.from({ length: n }, () => V()); }
  const pin = { Left: null, Right: null }, go = { Left: null, Right: null };
  for (let i = 0; i < n; i++) { const turning = i && Math.abs(yaw[i] - yaw[i - 1]) > .06;
    for (const s of SIDES) { const o = s === 'Left' ? 'Right' : 'Left', P = at[s][i];
      if (!down[s][i] || turning) { pin[s] = null; go[s] = null; if (i) out[s][i].copy(out[s][i - 1]).multiplyScalar(.72); continue; }
      if (!pin[s]) pin[s] = P.clone().add(i ? out[s][i - 1].clone().setY(0).multiplyScalar(.72) : V());
      if (!go[s]) { const d = Math.hypot(P.x - pin[s].x, P.z - pin[s].z); if (d > (go[o] ? FAR * 1.8 : FAR)) { const j = Math.min(n - 1, i + LAST + 5); go[s] = { i, a: pin[s].clone(), b: at[s][down[s][j] ? j : i].clone() }; } }
      if (go[s]) { const u = (i - go[s].i) / LAST; if (u >= 1) { pin[s] = go[s].b; go[s] = null; } else { pin[s] = go[s].a.clone().lerp(go[s].b, smooth(u)); } }
      const u = go[s] ? (i - go[s].i) / LAST : 0, d = out[s][i].set(pin[s].x - P.x, go[s] ? HIGH * Math.sin(Math.PI * u) : 0, pin[s].z - P.z), far = Math.hypot(d.x, d.z); if (far > .3) { d.x *= .3 / far; d.z *= .3 / far; } } }
  const slide = (fix) => { let m = 0, c = 0; for (const s of SIDES) for (let i = 1; i < n; i++) if (down[s][i] && down[s][i - 1] && cuts.some(([x, y]) => from + i * STEP > x && from + i * STEP < y) && !(fix && out[s][i].y > .004)) { const p = at[s][i].clone(), q = at[s][i - 1].clone(); if (fix) { p.add(out[s][i]); q.add(out[s][i - 1]); } m += Math.hypot(p.x - q.x, p.z - q.z); c++; } return +(m / Math.max(1, c) / STEP * 100).toFixed(1); };
  const me = (t) => { const x = Math.min(n - 1.001, Math.max(0, (t - from) / STEP)), i = Math.floor(x), f = x - i;
    for (const s of SIDES) { const d = out[s][i].clone().lerp(out[s][i + 1], f); if (d.lengthSq() < 1e-6) continue;
      const U = a.BONES[s + 'UpLeg'], Lo = a.BONES[s + 'Leg'], E = a.BONES[s + 'Foot'], keep = E.getWorldQuaternion(Q()), A = U.getWorldPosition(V()), B = Lo.getWorldPosition(V()), C = E.getWorldPosition(V()), goal = C.clone().add(d);
      const l1 = A.distanceTo(B), l2 = B.distanceTo(C), r = Math.min(l1 + l2 - .004, Math.max(Math.abs(l1 - l2) + .02, A.distanceTo(goal))), ang = (p, q, z) => Math.acos(Math.max(-1, Math.min(1, (p * p + q * q - z * z) / (2 * p * q)))), ax = V().crossVectors(B.clone().sub(A), C.clone().sub(B));
      if (ax.lengthSq() < 1e-7) continue; ax.normalize(); spin(Lo, Q().setFromAxisAngle(ax, ang(l1, l2, A.distanceTo(C)) - ang(l1, l2, r)));
      spin(U, Q().setFromUnitVectors(E.getWorldPosition(V()).sub(A).normalize(), goal.sub(A).normalize())); spin(E, keep.multiply(E.getWorldQuaternion(Q()).invert())); } };
  me.report = { before: slide(false), after: slide(true) };      // 踩在地上的腳平均每秒滑幾公分
  return me; }
