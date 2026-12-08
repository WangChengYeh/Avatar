// 靴子：照這個 avatar 自己的小腿和腳量出來做的，靴筒跟小腿走、鞋跟腳走；腳本身在材質裡不畫。只在這一頁，GLB 沒有改
import * as THREE from 'three';
import { ConvexGeometry } from 'three/addons/geometries/ConvexGeometry.js';
import { mergeVertices } from 'three/addons/utils/BufferGeometryUtils.js';
export const SOLE = 0.022;                                       // 鞋底多厚（公尺）
const TOP = .43, ANKLE = .115, N = 28;
function outline(pts) {                                           // 由上往下看的外框（凸的）
  const p = pts.map((q) => [q.x, q.z]).sort((a, b) => a[0] - b[0] || a[1] - b[1]), cross = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
  const half = (l) => { const h = []; for (const q of l) { while (h.length > 1 && cross(h[h.length - 2], h[h.length - 1], q) <= 0) h.pop(); h.push(q); } h.pop(); return h; };
  return [...half(p), ...half([...p].reverse())]; }
export function boots(a, { color, trim, sole }) {
  const all = []; a.root.traverse((o) => { if (!o.isSkinnedMesh) return; const P = o.geometry.attributes.position; for (let i = 0; i < P.count; i++) { const y = P.getY(i); if (y < TOP + .03) all.push(new THREE.Vector3(P.getX(i), y, P.getZ(i))); } });
  const leather = new THREE.MeshStandardMaterial({ color, roughness: .42, side: THREE.DoubleSide }), gold = new THREE.MeshStandardMaterial({ color: trim, roughness: .35, metalness: .6 }), rubber = new THREE.MeshStandardMaterial({ color: sole, roughness: .8 });
  const put = (g, m, bone) => { const k = new THREE.Mesh(g, m); k.castShadow = k.receiveShadow = true; k.frustumCulled = false; g.applyMatrix4(a.BONES[bone].matrixWorld.clone().invert()); a.BONES[bone].add(k); };
  for (const [s, sg] of [['Left', 1], ['Right', -1]]) {
    const P = all.filter((p) => p.x * sg > 0), rows = 22, ring = [];
    // 靴筒：每個高度、每個方向，小腿最外面在哪裡
    for (let i = 0; i <= rows; i++) { const y = ANKLE + (TOP - ANKLE) * i / rows, near = P.filter((p) => Math.abs(p.y - y) < .016); const xs = near.map((p) => p.x), zs = near.map((p) => p.z), cx = (Math.min(...xs) + Math.max(...xs)) / 2, cz = (Math.min(...zs) + Math.max(...zs)) / 2, rx = (Math.max(...xs) - Math.min(...xs)) / 2, rz = (Math.max(...zs) - Math.min(...zs)) / 2; ring.push({ y, cx, cz, rx, rz }); }
    for (let n = 0; n < 6; n++) for (const k of ['cx', 'cz', 'rx', 'rz']) { const v = ring.map((q) => q[k]); ring.forEach((q, i) => { q[k] = (v[Math.max(0, i - 1)] + 2 * v[i] + v[Math.min(rows, i + 1)]) / 4; }); }      // 點少的地方一高一低：抹順
    const tube = (y0, y1, grow, m, rowsN) => { const pos = [], idx = []; for (let i = 0; i <= rowsN; i++) { const y = y0 + (y1 - y0) * i / rowsN, f = Math.min(rows, Math.max(0, (y - ANKLE) / (TOP - ANKLE) * rows)), k = Math.min(rows - 1, Math.floor(f)), u = f - k, q = ring[k], w = ring[k + 1], L = (n) => q[n] + (w[n] - q[n]) * u, g = grow + .002 + .004 * Math.max(0, (y - .34) / .09);
        for (let j = 0; j <= N; j++) { const t = j / N * Math.PI * 2; pos.push(L('cx') + (L('rx') + g) * Math.cos(t), y, L('cz') + (L('rz') + g) * Math.sin(t)); if (i && j) { const c = i * (N + 1) + j; idx.push(c, c - 1, c - N - 1, c - 1, c - N - 2, c - N - 1); } } }
      const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals(); put(g, m, s + 'Leg'); };
    tube(ANKLE - .03, TOP, .009, leather, 24); tube(TOP - .02, TOP + .004, .0135, gold, 2); tube(.135, .15, .0125, gold, 2);
    // 鞋：腳的外殼，腳趾包在裡面
    const F = P.filter((p) => p.y < ANKLE + .012), c = new THREE.Vector3(); F.forEach((p) => c.add(p)); c.divideScalar(F.length); const cut = F.filter((p) => p.y < .05), zs = cut.map((p) => p.z), z0 = Math.min(...zs), z1 = Math.max(...zs), fat = F.map((p) => { const d = p.clone().sub(c).setY((p.y - c.y) * .6).normalize(), q = p.clone().addScaledVector(d, .008); if (p.z > z1 - .05) q.y += .006; q.y = Math.max(0, q.y); return q; });
    let g = new ConvexGeometry(fat); g.deleteAttribute('normal'); g.deleteAttribute('uv'); g = mergeVertices(g, .003); g.computeVertexNormals(); put(g, leather, s + 'Foot');
    const ol = outline(fat.filter((p) => p.y < .05)), mx = ol.reduce((v, p) => v + p[0], 0) / ol.length, mz = (z0 + z1) / 2;
    const slab = (keep, y0, y1, m, k = 1.02) => { const sh = new THREE.Shape(ol.map(([x, z]) => new THREE.Vector2(mx + (x - mx) * k, -(keep(z) ?? (mz + (z - mz) * k))))), e = new THREE.ExtrudeGeometry(sh, { depth: y1 - y0, bevelEnabled: false }); e.rotateX(-Math.PI / 2); e.translate(0, y0, 0); put(e, m, s + 'Foot'); };
    slab(() => undefined, -SOLE * .55, .012, rubber); slab((z) => Math.min(z, z0 + (z1 - z0) * .34), -SOLE, 0, rubber); slab((z) => Math.max(z, z0 + (z1 - z0) * .5), -SOLE, 0, rubber);
  } }
