// 冰雪女王的皇冠：銀的冠圈和拱紋、一排往外張的冰晶尖塔、正中央一朵大雪花、藍寶石、額前的水滴，後面一圈會轉的雪花光。
// 人，2026-12-08：「Elsa 的皇冠太弱了」：自己設計的，沒有用電影的模型。原點是冠圈的中心，+z 是臉的方向
import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

const RX = .083, RZ = .090, V = (x, y, z = 0) => new THREE.Vector3(x, y, z);

export function buildCrown(renderer, TIME) {
  const crown = new THREE.Group(), env = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), .03).texture;
  const silver = new THREE.MeshStandardMaterial({ color: 0xb4cde0, roughness: .28, metalness: .95, envMap: env, envMapIntensity: .55, emissive: 0x0a1826 });
  const ice = new THREE.MeshPhysicalMaterial({ color: 0x56a6da, roughness: .10, metalness: .15, envMap: env, envMapIntensity: .55, emissive: 0x0d4f8c, emissiveIntensity: .5, flatShading: true, transparent: true, opacity: .93 });
  const pale = ice.clone(); pale.color.set(0xa9d8f2); pale.emissive.set(0x1d6aa0);
  const sapphire = new THREE.MeshPhysicalMaterial({ color: 0x1540d8, roughness: .05, metalness: .2, envMap: env, envMapIntensity: 1.3, emissive: 0x0b2cc0, emissiveIntensity: .9, flatShading: true });
  const add = (g, m, p = crown) => { const o = new THREE.Mesh(g, m); p.add(o); return o; };
  const at = (a, y = 0, out = 0) => V(Math.sin(a) * (RX + out), y, Math.cos(a) * (RZ + out));
  const tube = (f, r, n = 140, m = silver) => { const p = []; for (let i = 0; i <= n; i++) p.push(f(i / n)); return add(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(p), n * 2, r, 8), m); };
  const dip = (a) => -.010 * Math.exp(-a * a / .06), END = 1.55;                         // 正面往額頭垂一個尖

  // 冠圈：下面一條、上面一條、中間交叉的花邊
  tube((u) => { const a = (u * 2 - 1) * END; return at(a, dip(a), .001); }, .0034);
  tube((u) => { const a = (u * 2 - 1) * END; return at(a, .019 + dip(a) * .5, .003); }, .0026);
  for (const k of [0, 1]) tube((u) => { const a = (u * 2 - 1) * END; return at(a, .0095 + dip(a) * .75 + .0085 * Math.sin(a * 22 + k * Math.PI), .003); }, .0016, 220);

  // 冰晶：六角的柱子，上面長尖、下面短尖
  const crystal = (h, w, mat) => { const g = new THREE.BufferGeometry(), p = [], ix = [], y = [0, .22, .62, 1], r = [.15, 1, .72, 0]; y.forEach((v, j) => { for (let i = 0; i < 6; i++) { const a = i * Math.PI / 3 + .3; p.push(Math.cos(a) * r[j] * w, v * h, Math.sin(a) * r[j] * w * .7); } });
    for (let j = 0; j < 3; j++) for (let i = 0; i < 6; i++) { const a = j * 6 + i, b = j * 6 + (i + 1) % 6; ix.push(a, a + 6, b, b, a + 6, b + 6); } g.setAttribute('position', new THREE.Float32BufferAttribute(p, 3)); g.setIndex(ix); const n = g.toNonIndexed(); n.computeVertexNormals(); return new THREE.Mesh(n, mat); };
  const spire = (a, h, w, mat, y = .018, lean = .16, fan = .35) => { const o = crystal(h, w, mat), q = new THREE.Group(); q.position.copy(at(a, y + dip(a) * .5, .003)); q.rotation.order = 'YXZ'; q.rotation.set(lean, a, -a * fan); q.add(o); crown.add(q); return q; };
  for (let i = -6; i <= 6; i++) {
    const a = i * .215, big = Math.exp(-i * i / 7), h = .026 + .092 * big, w = .0058 + .0052 * big;
    if (i) { spire(a, h, w, i % 2 ? ice : pale); spire(a, h * .55, w * .62, pale, .018, .30, .95); spire(a, h * .55, w * .62, pale, .018, .30, -.35); }
    if (i < 6) spire(a + .1075, h * .50, w * .6, i % 2 ? pale : ice, .018, .10);
    const g = add(new THREE.OctahedronGeometry(i ? .0052 + .002 * big : .001), sapphire); g.position.copy(at(a, .0095 + dip(a) * .75, .006)); g.rotation.y = a; g.scale.set(.8, 1.35, .7);
    // 銀的拱，一個接一個，跟著尖塔變高
    if (i < 6) { const b = a + .215, top = .020 + .020 * Math.exp(-((i + .5) ** 2) / 7); tube((u) => at(a + (b - a) * u, .019 + top * Math.sin(Math.PI * u) ** .7, .004), .0014, 20); }
  }
  // 正中央：最高的塔，前面一朵雪花，雪花心是藍寶石
  spire(0, .155, .0125, ice, .018, .10); spire(.045, .105, .0075, pale, .018, .13, 3.4); spire(-.045, .105, .0075, pale, .018, .13, 3.4);
  const flake = new THREE.Group(); flake.position.copy(at(0, .058, .012)); flake.rotation.x = -.06; crown.add(flake);
  const bar = (x0, y0, x1, y1, r) => { const d = Math.hypot(x1 - x0, y1 - y0), o = add(new THREE.CylinderGeometry(r * .55, r, d, 6), silver, flake); o.position.set((x0 + x1) / 2, (y0 + y1) / 2, 0); o.rotation.z = Math.atan2(y1 - y0, x1 - x0) - Math.PI / 2; };
  for (let k = 0; k < 6; k++) { const A = k * Math.PI / 3 + Math.PI / 2, P = (r, d = 0) => [Math.cos(A) * r - Math.sin(A) * d, Math.sin(A) * r + Math.cos(A) * d], R = .036; bar(0, 0, ...P(R), .0026); for (const [r, d] of [[.013, .009], [.021, .0115], [.028, .007]]) for (const s of [-1, 1]) bar(...P(r), ...P(r + d * .7, s * d), .0016); const t = add(new THREE.OctahedronGeometry(.0042), pale, flake); t.position.set(...P(R + .003), 0); }
  const heart = add(new THREE.OctahedronGeometry(.0092, 1), sapphire, flake); heart.scale.z = .75; heart.position.z = .004;
  const ring = add(new THREE.TorusGeometry(.0105, .0017, 8, 30), silver, flake); ring.position.z = .003;
  // 額前：兩條細鍊、一顆水滴
  for (const s of [-1, 1]) tube((u) => at(s * .34 * (1 - u), -.002 - .020 * u ** 1.6 + dip(s * .34 * (1 - u)) * .4, .004), .0011, 24);
  const drop = add(new THREE.OctahedronGeometry(.0068, 0), sapphire); drop.scale.set(.75, 1.7, .6); drop.position.copy(at(0, -.030, .005));

  // 後面的雪花光：慢慢轉；和一閃一閃的星芒
  const glow = add(new THREE.PlaneGeometry(.46, .46), new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, fog: false, uniforms: { t: TIME }, vertexShader: 'varying vec2 k; void main(){ k = uv * 2. - 1.; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
    fragmentShader: `uniform float t; varying vec2 k; void main(){ float r = length(k), a = atan(k.y, k.x) + t * .12, s = abs(mod(a, 1.0472) - .5236), x = r * cos(s), y = r * sin(s); float f = smoothstep(.016, 0., y); for (int i = 0; i < 4; i++) { float c = .34 + .15 * float(i); f += .8 * smoothstep(.012, 0., abs(y - (x - c) * 1.4)) * step(c, x) * step(x, c + .10); }
      float ray = pow(max(0., .5 + .5 * cos(a * 24. + t * .5)), 10.) * .16; float m = smoothstep(1., .55, r) * smoothstep(.2, .42, r); gl_FragColor = vec4(vec3(.25, .7, 1.2) * (f * .55 + ray + .06) * m, 1.); }` }));
  glow.position.set(0, .075, .0);
  const N = 70, p = [], sd = []; for (let i = 0; i < N; i++) { const h = (q) => { const v = Math.sin(i * 127.1 + q * 311.7) * 43758.5453; return v - Math.floor(v); }, a = (h(1) * 2 - 1) * 1.4, o = at(a, .01 + .13 * h(2) * Math.exp(-a * a * .7), .012 + .03 * h(3)); p.push(o.x, o.y, o.z); sd.push(h(4)); }
  const sg = new THREE.BufferGeometry(); sg.setAttribute('position', new THREE.Float32BufferAttribute(p, 3)); sg.setAttribute('sd', new THREE.Float32BufferAttribute(sd, 1));
  crown.add(new THREE.Points(sg, new THREE.ShaderMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, fog: false, uniforms: { t: TIME }, vertexShader: 'attribute float sd; uniform float t; varying float b; void main(){ b = pow(max(0., sin(t * (1.4 + 2. * sd) + sd * 60.)), 8.); vec4 m = modelViewMatrix * vec4(position, 1.); gl_PointSize = (14. + 22. * sd) * b / max(.3, -m.z) * 1.6; gl_Position = projectionMatrix * m; }',
    fragmentShader: 'varying float b; void main(){ vec2 k = abs(gl_PointCoord * 2. - 1.); float s = max(0., 1. - k.x * 12. * (k.y + .06)) * (1. - k.y) + max(0., 1. - k.y * 12. * (k.x + .06)) * (1. - k.x); gl_FragColor = vec4(vec3(.8, 1.1, 1.5) * s * b, 1.); }' })));
  crown.traverse((o) => { o.frustumCulled = false; });
  return crown;
}
