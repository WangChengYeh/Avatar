// 腰上的長布（前後兩片），跟著腰甩：每一排照早一點的腰的位置走，腿過來就讓開。每一格自己算得出來，不用從頭模擬
import * as THREE from 'three';
const V = () => new THREE.Vector3();
export function tails(scene, a, { color, trim, panels }) {
  const group = []; const inv = a.BONES.Hips.matrixWorld.clone().invert();
  for (const p of panels) { const rows = 14, cols = 8, g = new THREE.PlaneGeometry(1, 1, cols, rows), tex = document.createElement('canvas'); tex.width = 128; tex.height = 512; const c = tex.getContext('2d');
    c.fillStyle = color; c.fillRect(0, 0, 128, 512); c.strokeStyle = trim; c.lineWidth = 9; c.strokeRect(5, -20, 118, 526); c.lineWidth = 2; c.strokeRect(16, -20, 96, 514);
    const map = new THREE.CanvasTexture(tex); map.colorSpace = THREE.SRGBColorSpace; const m = new THREE.Mesh(g, new THREE.MeshStandardMaterial({ map, side: THREE.DoubleSide, roughness: .55 })); m.castShadow = m.receiveShadow = true; m.frustumCulled = false; scene.add(m);
    const anchors = Array.from({ length: cols + 1 }, (_, j) => { const u = j / cols * 2 - 1; return V().set(p.x + u * p.w, p.y, p.z * (1 - .22 * u * u)).applyMatrix4(inv); });
    group.push({ p, rows, cols, g, anchors }); }
  const hipQ = new THREE.Quaternion(), LEGS = [['LeftUpLeg', 'LeftLeg', .105, .075], ['RightUpLeg', 'RightLeg', .105, .075], ['LeftLeg', 'LeftFoot', .075, .05], ['RightLeg', 'RightFoot', .075, .05]];
  const past = [];
  return {
    remember(t, apply) { past.length = 0; for (let k = 13; k >= 0; k--) { apply(a, t - k * .022); past[k] = a.BONES.Hips.matrixWorld.clone(); } },   // 最後一次就是現在
    drape(t) {
      const now = a.BONES.Hips.matrixWorld, ends = LEGS.map(([p, q, r0, r1]) => [a.BONES[p].getWorldPosition(V()), a.BONES[q].getWorldPosition(V()), r0, r1]), mid = V().setFromMatrixPosition(now); hipQ.setFromRotationMatrix(now);
      for (const { p, rows, cols, g, anchors } of group) { const pos = g.attributes.position, out = V().set(0, 0, Math.sign(p.z)).applyQuaternion(a.root.quaternion);
        for (let i = 0; i <= rows; i++) { const v = i / rows, M = past[Math.min(13, Math.round(v * 13))];
          for (let j = 0; j <= cols; j++) { const u = j / cols * 2 - 1, w0 = anchors[j].clone().applyMatrix4(now), w1 = anchors[j].clone().applyMatrix4(M), q = w0.clone().add(w1.sub(w0).multiplyScalar(1.25 * v));
            const side = anchors[j].clone().setY(0); side.copy(w0).sub(mid).setY(0).normalize();
            q.y -= p.len * v * (1 - .12 * v); q.addScaledVector(out, p.len * .10 * v + .02 * Math.sin(v * 5 - t * 7 + u * 2) * v); q.addScaledVector(side, .05 * v * Math.abs(u));
            const gap = q.clone().sub(w0); if (i && gap.length() > p.len * v * 1.02) q.copy(w0).addScaledVector(gap.normalize(), p.len * v * 1.02);
            for (let n = 0; n < 2; n++) for (const [A, B, r0, r1] of ends) { const ab = B.clone().sub(A), k = Math.min(1, Math.max(0, q.clone().sub(A).dot(ab) / ab.lengthSq())), c = A.clone().addScaledVector(ab, k), d = q.clone().sub(c), r = (r0 + (r1 - r0) * k + .012) * Math.min(1, v * 6); const l = d.length(); if (l < r) { if (d.dot(out) < 0) d.addScaledVector(out, r); q.copy(c).addScaledVector(d.normalize(), r); } }
            q.y = Math.max(.015, q.y); pos.setXYZ(i * (cols + 1) + j, q.x, q.y, q.z); } }
        pos.needsUpdate = true; g.computeVertexNormals(); } } };
}
