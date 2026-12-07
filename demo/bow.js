// 精靈弓手的弓：金色雕花的弓身、纏上去的藍色藤、兩端的金葉和會飄的光翼。x 箭的方向、y 往上；弦綁在 TIP。
// 人，2026-12-08：「特爾手裏拿的是這麼絢麗的弓」：照那個華麗的感覺自己設計，沒有用遊戲的模型
import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

export const TIP = [-.13, .70];
const V = (x, y, z = 0) => new THREE.Vector3(x, y, z);

export function buildBow(renderer, TIME) {
  const bow = new THREE.Group(), power = { value: 0 };
  const env = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), .03).texture;
  const metal = (color, rough, more = {}) => new THREE.MeshStandardMaterial({ color, roughness: rough, metalness: .9, envMap: env, envMapIntensity: .7, side: THREE.DoubleSide, ...more });
  const gold = metal(0xdaa648, .34, { emissive: 0x2a1804 }), pale = metal(0xf0cf8a, .32, { emissive: 0x30200a }), bronze = metal(0x8a5f26, .42), enamel = metal(0x3a49d8, .25, { metalness: .5, emissive: 0x10145a });
  const add = (geo, mat, p = bow) => { const m = new THREE.Mesh(geo, mat); p.add(m); return m; };

  // 一條兩頭粗細不同、壓扁的管子：r(u) 是粗細，flat 是 z 方向的厚薄
  function tube(points, r, mat, flat = 1, n = 90, p = bow) {
    const c = points.isCurve ? points : new THREE.CatmullRomCurve3(points), S = 14, g = new THREE.TubeGeometry(c, n, 1, S), a = g.attributes.position;
    for (let i = 0; i < a.count; i++) { const u = Math.floor(i / (S + 1)) / n, q = c.getPointAt(u), k = r(u); a.setXYZ(i, q.x + (a.getX(i) - q.x) * k, q.y + (a.getY(i) - q.y) * k, q.z + (a.getZ(i) - q.z) * k * flat); }
    g.computeVertexNormals(); add(g, mat, p); return c;
  }
  // 一片有中脈、會彎的葉子：從原點往 +y 長
  function leafGeo(len, wide, bend, cup = .45) {
    const g = new THREE.PlaneGeometry(1, 1, 8, 18), a = g.attributes.position;
    for (let i = 0; i < a.count; i++) { const u = a.getX(i) * 2, v = a.getY(i) + .5, w = .0012 + wide * Math.max(0, Math.sin(Math.PI * Math.pow(Math.max(0, v), .72))); a.setXYZ(i, u * w + bend * len * v * v, v * len, -cup * Math.abs(u) * w); }
    g.computeVertexNormals(); return g;
  }
  const leaf = (x, y, ang, len, wide, bend = 0, mat = gold, tilt = 0, z = 0) => { const m = add(leafGeo(len, wide, bend), mat); m.position.set(x, y, z); m.rotation.set(0, tilt, ang, 'ZYX'); const back = add(leafGeo(len, wide * .98, bend, -.45), mat, m); back.position.z = -.004; return m; };
  const scroll = (x, y, r0, turns, a0, dir, r, mat = gold) => { const p = []; for (let i = 0; i <= 40; i++) { const u = i / 40, a = a0 + dir * u * turns * 2 * Math.PI, k = r0 * Math.pow(1 - u, .8) + .006; p.push(V(x + Math.cos(a) * k - Math.cos(a0) * r0, y + Math.sin(a) * k - Math.sin(a0) * r0)); } tube(p, (u) => r * (1 - .55 * u), mat, 1.5, 70); const b = p.at(-1), e = add(new THREE.SphereGeometry(r * 1.15, 16, 12), pale); e.position.copy(b); };

  // 光翼：透明的花瓣，邊亮、有葉脈，慢慢飄；拉弓時更亮更大
  const wingMat = (seed) => new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, fog: false, uniforms: { t: TIME, pw: power, sd: { value: seed } },
    vertexShader: `uniform float t, pw, sd; varying vec2 k; void main(){ k = uv; vec3 p = position; float v = uv.y; p.z += v * v * (.05 + .05 * pw) * sin(t * 2.3 + sd * 4. - v * 3.); p.x += v * v * .025 * sin(t * 1.7 + sd * 7.); p *= 1. + .22 * pw; gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 1.); }`,
    fragmentShader: `uniform float t, pw, sd; varying vec2 k; void main(){ float e = abs(k.x * 2. - 1.); float rim = smoothstep(.80, 1., e) + .5 * smoothstep(.05, 0., e); float vein = smoothstep(.86, 1., sin((k.y * 9. - e * 3.5) * 3.1416)) * .16; float flow = .5 + .5 * sin(k.y * 9. - t * 3.5 + sd * 5.);
      vec3 c = mix(vec3(.04, .62, .95), vec3(.35, 1.0, 1.0), k.y); float a = (.17 + .45 * rim + vein + .12 * flow * (1. - e)) * smoothstep(0., .12, k.y) * (1. - .55 * k.y); gl_FragColor = vec4(c * a * (1.15 + .8 * pw), 1.); }` });
  const wing = (x, y, ang, len, wide, bend, seed, tilt) => { const m = add(leafGeo(len, wide, bend, .25), wingMat(seed)); m.position.set(x, y, -.01); m.rotation.set(0, tilt, ang, 'ZYX'); m.userData.wing = true; };

  // 沿著弓身外側流動的光帶
  const flowMat = new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, fog: false, uniforms: { t: TIME, pw: power },
    vertexShader: 'varying vec2 k; void main(){ k = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
    fragmentShader: 'uniform float t, pw; varying vec2 k; void main(){ float s = pow(max(0., .5 + .5 * sin(k.x * 11. - t * 5. + 3. * sin(k.y * 5.))), 3.); float a = sin(3.1416 * k.x) * pow(max(0., 1. - k.y), 1.6) * (.14 + .55 * s); gl_FragColor = vec4(vec3(.06, .75, 1.05) * a * (1.5 + 1.2 * pw), 1.); }' });

  for (const s of [-1, 1]) {
    const P = (x, y, z = 0) => V(x, s * y, z), up = (a) => (s > 0 ? a : Math.PI - a);               // up：朝上那一半的角度，下面那一半上下對稱
    // 弓身：握把往外鼓，凹回來，再一個大弧到弦綁的地方，尾巴往前翹
    const c = tube([P(0, 0), P(.035, .07), P(.115, .13), P(.125, .20), P(.06, .255), P(.055, .33), P(.065, .42), P(.02, .54), P(-.06, .635), P(TIP[0], TIP[1]), P(-.165, .77), P(-.13, .845), P(-.045, .88)], (u) => .0235 * (1.1 - .78 * u) + .006 * Math.sin(Math.PI * Math.min(1, u * 2.2)), gold, 1.35, 140);
    // 弓身前後兩條細的亮邊、纏著的藍藤
    for (const z of [-1, 1]) { const p = []; for (let i = 0; i <= 60; i++) { const u = .04 + .86 * i / 60, q = c.getPointAt(u); p.push(V(q.x, q.y, z * .021 * (1.15 - .75 * u))); } tube(p, (u) => .0062 * (1 - .5 * u), pale, 1, 120); }
    { const p = []; for (let i = 0; i <= 80; i++) { const u = .22 + .56 * i / 80, q = c.getPointAt(u), T = c.getTangentAt(u), N = V(-T.y, T.x), a = i * .42, r = .030 * (1.1 - .7 * u) + .006; p.push(q.clone().addScaledVector(N, Math.cos(a) * r).add(V(0, 0, Math.sin(a) * r * 1.2))); } tube(p, (u) => .0068 * (1 - .4 * u), enamel, 1, 200); }
    // 捲草
    scroll(.135, s * .175, .055, 1.35, s > 0 ? Math.PI * 1.1 : -Math.PI * 1.1, s, .0105); scroll(.03, s * .262, .042, 1.3, 0, s, .0085, bronze); scroll(.085, s * .40, .048, 1.3, s > 0 ? Math.PI : -Math.PI, -s, .0085); scroll(-.03, s * .885, .042, 1.4, s > 0 ? -Math.PI / 2 : Math.PI / 2, -s, .008);
    // 沿著外側的金葉
    [[.16, -.95, .12, .022], [.24, -1.15, .15, .026], [.36, -.75, .13, .022], [.44, -.95, .16, .026], [.52, -.7, .18, .027], [.60, -.9, .17, .026]].forEach(([u, a, len, w], i) => { const q = c.getPointAt(u); leaf(q.x + .008, q.y, up(a), len, w, s * -.12, i % 2 ? pale : gold, .25 * (i % 2 ? 1 : -1)); });
    // 尾端：一把往前張開的金葉，後面是光翼
    const E = c.getPointAt(.86); [[-.05, .25, .036, .16], [-.42, .27, .036, .06], [-.80, .25, .034, -.04], [-1.18, .22, .031, -.12], [-1.55, .18, .027, -.18], [.35, .19, .028, .2]].forEach(([a, len, w, b], i) => leaf(E.x, E.y, up(a), len, w, s * b, i % 2 ? pale : gold, (i % 2 ? .35 : -.3), i % 2 ? .012 : -.012));
    [[.28, .50, .082, .18], [-.04, .62, .092, .10], [-.36, .66, .096, .02], [-.68, .62, .09, -.06], [-1.0, .52, .08, -.14], [-1.34, .40, .066, -.2]].forEach(([a, len, w, b], i) => wing(E.x + .01, E.y - s * .02, up(a), len, w, s * b, i * 1.7 + s, i % 2 ? .28 : -.24));
    // 光帶：弓身的外側往外散開的一片
    { const N = 60, pos = [], uv = [], idx = []; for (let i = 0; i <= N; i++) { const u = .16 + .7 * i / N, q = c.getPointAt(u), w = .07 + .2 * Math.sin(Math.PI * i / N); for (let j = 0; j <= 6; j++) { pos.push(q.x + w * j / 6, q.y - s * w * .45 * j / 6, 0); uv.push(i / N, j / 6); if (i && j) { const a = i * 7 + j; idx.push(a, a - 1, a - 8, a, a - 8, a - 7); } } }
      const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2)); g.setIndex(idx); add(g, flowMat); }
    // 弓身上的小藍寶石
    for (const u of [.2, .34, .50]) { const q = c.getPointAt(u), m = add(new THREE.OctahedronGeometry(.0125), new THREE.MeshBasicMaterial({ color: new THREE.Color(.15, 1.1, 1.5) })); m.position.set(q.x, q.y, .026); const n = m.clone(); n.position.z = -.026; bow.add(n); }
    // 握把旁邊的藍色水晶翼
    [[.07, -1.0, .13, .03], [.10, -.65, .11, .026]].forEach(([y, a, len, w], i) => leaf(.04, s * y, up(a), len, w, 0, enamel, i ? .5 : -.5));
  }
  // 握把和正中間的大藍寶石
  const grip = add(new THREE.CylinderGeometry(.0195, .0195, .13, 16), metal(0x2a2f66, .5, { metalness: .3 })); grip.scale.z = 1.15;
  for (const y of [-.066, .066]) { const r = add(new THREE.TorusGeometry(.0225, .0055, 10, 28), pale); r.rotation.x = Math.PI / 2; r.position.y = y; }
  const gem = add(new THREE.OctahedronGeometry(.03), new THREE.MeshPhysicalMaterial({ color: 0x2ad4ff, emissive: 0x12b5e0, emissiveIntensity: 1.3, roughness: .05, metalness: .1, envMap: env, flatShading: true })); gem.scale.set(.9, 1.7, .8); gem.position.x = .125;
  for (const s of [-1, 1]) tube([V(.12, s * .115), V(.155, s * .08), V(.15, s * .03), V(.135, s * .045)], () => .006, gold, 1.2, 40);

  // 繞著弓飄的光點
  const n = 90, pos = [], sd = []; for (let i = 0; i < n; i++) { const h = (k) => { const x = Math.sin(i * 12.9 + k * 78.2) * 43758.5; return x - Math.floor(x); }; const y = (h(1) - .5) * 2; pos.push(.02 + .5 * h(2) * Math.abs(y), y * 1.05, (h(3) - .5) * .3); sd.push(h(4)); }
  const pg = new THREE.BufferGeometry(); pg.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); pg.setAttribute('sd', new THREE.Float32BufferAttribute(sd, 1));
  const pts = new THREE.Points(pg, new THREE.ShaderMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, fog: false, uniforms: { t: TIME, pw: power },
    vertexShader: 'attribute float sd; uniform float t, pw; varying float a; void main(){ float u = fract(sd + t * (.25 + .2 * sd)); vec3 p = position; p.x += .28 * u; p.y += .08 * sin(t * 1.5 + sd * 30.); a = sin(3.1416 * u); vec4 m = modelViewMatrix * vec4(p, 1.); gl_Position = projectionMatrix * m; gl_PointSize = (10. + 12. * sd + 10. * pw) / -m.z; }',
    fragmentShader: 'varying float a; void main(){ float d = length(gl_PointCoord - .5); gl_FragColor = vec4(vec3(.25, .9, 1.1) * a * smoothstep(.5, 0., d), 1.); }' })); bow.add(pts);

  bow.traverse((o) => { o.frustumCulled = false; if (o.isMesh && !o.material.isShaderMaterial) o.castShadow = true; });
  return { bow, power };
}
