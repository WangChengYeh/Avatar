// 兩顆包著布的小髮髻，綁緞帶：跟著頭走，緞帶甩在後面。只在這一頁，GLB 沒有改
import * as THREE from 'three';
export function buns(a, { cloth, ribbon, gold, y = 1.612, x = .082, z = -.02, r = .035 }) {
  const M = (color, o = {}) => new THREE.MeshStandardMaterial({ color, roughness: .6, side: THREE.DoubleSide, ...o }), white = M(cloth), band = M(ribbon), trim = M(gold, { metalness: .6, roughness: .35 }), inv = a.BONES.Head.matrixWorld.clone().invert(), sways = [];
  const put = (g, m, to) => { const k = new THREE.Mesh(g, m); k.castShadow = true; k.frustumCulled = false; to.add(k); return k; };
  for (const s of [1, -1]) {
    const g = new THREE.Group(), up = new THREE.Vector3(s * .75, .62, -.15).normalize();
    const ball = new THREE.SphereGeometry(r, 32, 24), p = ball.attributes.position;      // 布包著：一摺一摺
    for (let i = 0; i < p.count; i++) { const t = Math.atan2(p.getZ(i), p.getX(i)), k = 1 + .035 * Math.sin(t * 9) * Math.max(0, 1 - Math.abs(p.getY(i)) / r); p.setXYZ(i, p.getX(i) * k, p.getY(i) * .92, p.getZ(i) * k); } ball.computeVertexNormals(); put(ball, white, g);
    const ring = new THREE.TorusGeometry(r * .86, .0055, 10, 36); ring.rotateX(Math.PI / 2); ring.translate(0, -r * .5, 0); put(ring, band, g);
    const rim = new THREE.TorusGeometry(r * .93, .0022, 8, 36); rim.rotateX(Math.PI / 2); rim.translate(0, -r * .32, 0); put(rim, trim, g);
    g.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), up); g.position.set(s * x, y, z); const hold = new THREE.Group(); hold.add(g); hold.applyMatrix4(inv); a.BONES.Head.add(hold);
    for (const [lean, len] of [[.25, .17], [-.2, .13]]) {                                 // 兩條緞帶，從髮髻底下垂到後面
      const t = new THREE.PlaneGeometry(.016, len, 1, 14), q = t.attributes.position; for (let i = 0; i < q.count; i++) { const u = .5 - q.getY(i) / len; q.setXYZ(i, q.getX(i) * (1 + .25 * u), -u * len, .010 * Math.sin(u * 5)); } t.computeVertexNormals();
      const piv = new THREE.Group(); put(t, band, piv); piv.position.set(s * (x + .012), y - r * .45, z - .02); piv.rotation.set(.45, s * .9, s * lean * .9); piv.base = piv.rotation.clone(); piv.seed = lean * 9 + s; hold.add(piv); sways.push(piv); } }
  return (t, speed = 0) => { const w = Math.min(1, .15 + speed * .5); for (const p of sways) { p.rotation.x = p.base.x + w * (.35 + .3 * Math.sin(t * 11 + p.seed)); p.rotation.z = p.base.z + w * .22 * Math.sin(t * 8 + p.seed * 2); } };
}
