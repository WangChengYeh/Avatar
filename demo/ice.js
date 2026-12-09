// 冰雪魔法 demo：極光下的雪山，rigged GLB 用自己的骨架施 60 秒的冰雪魔法（掌心的雪花、天上的大雪花、腳下結冰、冰晶、冰宮、冰的禮服）。
// 開啟：ice.html?avatar=gemini|chatgpt      錄影：同 athlete.js；?t=12.5 停在那一秒
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { load, mat, scatter, light, growPine, plant, leafMat, rnd, occlusion, clean } from './scan.js';
import * as THREE from 'three';
import { lightUp } from './lit.js';
import { clip, closeUp, PX } from './cut.js';
import { mu, mouthed, mouthAt, songLines } from './mouth.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { Reflector } from 'three/addons/objects/Reflector.js';
import { buildCrown } from './crown.js';

const W = 1280, H = 720, FPS = 30, SECONDS = 60;
const params = new URLSearchParams(location.search), WHO = params.get('avatar') || 'gemini';
const statusEl = document.getElementById('status');
const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(1); renderer.setSize(W * PX, H * PX, false); renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
const out = document.createElement('canvas'); out.width = W * PX; out.height = H * PX; document.getElementById('stage').appendChild(out);
const ctx = out.getContext('2d'); ctx.scale(PX, PX);
await load({ tex: ['snow_02', 'rock_face_03', 'pine_bark'], models: ['rock_moss_set_01', 'boulder_01', 'rock_face_01'] });
const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(32, W / H, 0.1, 200);
const composer = new EffectComposer(renderer, new THREE.WebGLRenderTarget(W * PX, H * PX, { type: THREE.HalfFloatType, samples: 4 }));
composer.addPass(new RenderPass(scene, camera)); composer.addPass(occlusion(scene, camera, W * PX, H * PX, { radius: .5 })); composer.addPass(clean()); composer.addPass(new UnrealBloomPass(new THREE.Vector2(W * PX, H * PX), 0.42, 0.55, 1.0)); composer.addPass(new OutputPass());
const V3 = (...a) => new THREE.Vector3(...a), rad = THREE.MathUtils.degToRad, clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), smooth = (a, b, x) => { const u = clamp((x - a) / (b - a)); return u * u * (3 - 2 * u); };
const hash = (n) => { const s = Math.sin(n * 127.1 + 311.7) * 43758.5453; return s - Math.floor(s); };
const TIME = { value: 0 }, AURORA = { value: 0.4 }, DRESS = { value: 0 }, FLOOR = { value: 0 };

// ---------------------------------------------------------------- 天空：星星、月亮、極光
const NOISE = `float h21(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float ns(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(h21(i), h21(i + vec2(1, 0)), f.x), mix(h21(i + vec2(0, 1)), h21(i + vec2(1, 1)), f.x), f.y); }
float fbm(vec2 p){ float a = .5, s = 0.; for (int i = 0; i < 4; i++) { s += a * ns(p); p = p * 2.03 + 7.; a *= .5; } return s; }`;
const sky = new THREE.Mesh(new THREE.SphereGeometry(120, 64, 32), new THREE.ShaderMaterial({ side: THREE.BackSide, depthWrite: false, uniforms: { t: TIME, k: AURORA },
  vertexShader: 'varying vec3 d; void main(){ d = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
  fragmentShader: `varying vec3 d; uniform float t, k; ${NOISE}
  void main(){ vec3 n = normalize(d); float y = max(n.y, 0.);
    vec3 c = mix(vec3(.055, .12, .30), vec3(.006, .012, .05), smoothstep(0., .6, y));
    vec2 g = vec2(atan(n.x, n.z) * 60., n.y * 90.); float st = h21(floor(g)); vec2 f = fract(g) - .5; c += step(.975, st) * smoothstep(.22, 0., length(f)) * (.5 + .5 * sin(t * 2. + st * 900.)) * smoothstep(.05, .3, y);
    float m = dot(n, normalize(vec3(-.42, .40, -.85))); c += vec3(.95, .99, 1.05) * smoothstep(.99935, .9996, m) + vec3(.22, .32, .5) * pow(max(m, 0.), 60.) * .7;
    if (n.y > .03) for (int i = 0; i < 14; i++) { float h = .55 + float(i) * .055; vec2 p = n.xz / (n.y + .22) * h; p.x += .25 * sin(p.y * 1.3 + t * .12);
      float q = fbm(vec2(p.x * 1.15 + t * .02, p.y * .7 - t * .03)); float a = smoothstep(.085, 0., abs(q - .47)) * (.6 + .4 * ns(vec2(p.x * 9., t * .3)));
      c += a * k * mix(vec3(.05, .75, .55), vec3(.38, .16, .85), float(i) / 13.) * .22 * smoothstep(.03, .18, n.y) * (1. - float(i) / 18.); }
    gl_FragColor = vec4(c, 1.); }` })); scene.add(sky);
scene.fog = new THREE.FogExp2(0x122650, 0.016);

// ---------------------------------------------------------------- 雪地和雪山、松樹
scene.add(new THREE.HemisphereLight(0x8fb0ff, 0x27407c, 0.62));
const moonL = new THREE.DirectionalLight(0xcfe2ff, 1.35); moonL.position.set(-5, 9, 4.5); moonL.castShadow = true; moonL.shadow.mapSize.set(2048, 2048); Object.assign(moonL.shadow.camera, { left: -9, right: 9, top: 9, bottom: -9, near: 1, far: 30 }); moonL.shadow.bias = -0.0006; moonL.shadow.radius = 4; scene.add(moonL);
const spell = new THREE.PointLight(0x7fd4ff, 0, 9, 1.6); scene.add(spell);
const n2 = (x, y) => { const i = Math.floor(x), j = Math.floor(y), f = x - i, g = y - j, u = f * f * (3 - 2 * f), v = g * g * (3 - 2 * g), h = (a, b) => hash(a * 1.37 + b * 57.3); return (h(i, j) * (1 - u) + h(i + 1, j) * u) * (1 - v) + (h(i, j + 1) * (1 - u) + h(i + 1, j + 1) * u) * v; };
const ridge = (x, y) => { let s = 0, a = 1, f = 1; for (let i = 0; i < 5; i++) { s += a * (1 - Math.abs(2 * n2(x * f + 13, y * f + 5) - 1)); a *= 0.48; f *= 2.1; } return s / 1.9; };
function groundY(x, z) { const r = Math.hypot(x, z), far = smooth(22, 62, r), dune = smooth(7, 16, r); return dune * 0.9 * (n2(x * 0.16, z * 0.16) - 0.35) + far * (3 + 25 * ridge(x * 0.045, z * 0.045) ** 2.2) * (z > 0 ? 0.55 : 1); }
{ const R = 170, A = 560, pos = [], col = [], idx = [];
  for (let i = 0; i <= R; i++) { const r = 92 * (i / R) ** 1.7; for (let j = 0; j <= A; j++) { const a = j / A * Math.PI * 2, x = Math.sin(a) * r, z = Math.cos(a) * r; pos.push(x, groundY(x, z) - (r < 13 ? 0.004 : 0), z); } }
  for (let i = 0; i < R; i++) for (let j = 0; j < A; j++) { const a = i * (A + 1) + j, b = a + A + 1; idx.push(a, b, a + 1, b, b + 1, a + 1); }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals();
  const nn = g.attributes.normal; for (let i = 0; i < nn.count; i++) { const s = smooth(0.62, 0.8, nn.getY(i) + 0.12 * (hash(i) - 0.5)); col.push(0.10 + 0.62 * s, 0.17 + 0.60 * s, 0.33 + 0.55 * s); }
  g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
  const m = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.92 }), tx = (n) => mat(n).map || new THREE.DataTexture(new Uint8Array([200, 205, 215, 255]), 1, 1), sn = tx('snow_02'), rk = tx('rock_face_03'); for (const q of [sn, rk]) q.needsUpdate = true;
  m.onBeforeCompile = (s) => { s.uniforms.sn = { value: sn }; s.uniforms.rk = { value: rk }; s.uniforms.tt = TIME; s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vW;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvW = position;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>\nvarying vec3 vW; uniform float tt; uniform sampler2D sn, rk; ${NOISE}\nfloat hh(vec2 p){ return .55 * fbm(p * 1.7) + .30 * fbm(p * 5.) + .05 * ns(p * 26.); }`).replace('#include <color_fragment>', `#include <color_fragment>
 vec3 nW = normalize(cross(dFdx(vW), dFdy(vW))); vec3 tb = pow(abs(nW), vec3(4.)); tb /= tb.x + tb.y + tb.z; vec3 rc = texture2D(rk, vW.zy * .12).rgb * tb.x + texture2D(rk, vW.xz * .12).rgb * tb.y + texture2D(rk, vW.xy * .12).rgb * tb.z; vec3 sc = texture2D(sn, vW.xz * .45).rgb; float steep = smoothstep(.80, .62, abs(nW.y) + .22 * (fbm(vW.xz * .9) - .5)); diffuseColor.rgb = mix(diffuseColor.rgb * (.55 + .75 * sc), rc * vec3(.36, .46, .68), steep);`).replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
 { float e = .03, fade = exp(-length(vViewPosition) * .05); vec2 q = vW.xz; float h0 = hh(q); vec3 wn = normalize(vec3(-(hh(q + vec2(e, 0.)) - h0) / e * .35 * fade, 1., -(hh(q + vec2(0., e)) - h0) / e * .35 * fade)); normal = normalize(normal + (viewMatrix * vec4(wn - vec3(0., 1., 0.), 0.)).xyz); }`).replace('#include <opaque_fragment>', 'float gl = h21(floor(vW.xz * 45.)); outgoingLight += step(.9965, gl) * pow(.5 + .5 * sin(gl * 4000. + tt * 2. + cameraPosition.x * 9.), 6.) * 1.3 * exp(-length(vW.xz) * .12); outgoingLight *= .93 + .14 * fbm(vW.xz * 3.);\n#include <opaque_fragment>'); };
  const o = new THREE.Mesh(g, m); o.receiveShadow = true; scene.add(o); }
{ const r = rnd(5), at = []; while (at.length < 190) { const a = r() * 6.283, q = 13 + 24 * r(), x = Math.sin(a) * q, z = Math.cos(a) * q - 3; if (Math.abs(x) < 4.5 && z > 0) continue; at.push([x, groundY(x, z) - .15, z, .45 + .75 * r(), r() * 6.3]); }
  plant(scene, [growPine(2, { h: 7, snow: .8 }), growPine(5, { h: 8.5, snow: .7 }), growPine(9, { h: 6, snow: .85 })], at, mat('pine_bark', { rep: [1, 6], color: 0x8fa0c0, plain: 0x24304a }), leafMat('pine', 168, { color: 0x8fb0d0 }), { snowMat: leafMat('snow', 210, { color: 0xeaf2ff }) });
  const rocks = (n, r0, r1, k0, k1) => { const o = []; while (o.length < n) { const a = r() * 6.283, q = r0 + (r1 - r0) * r(), x = Math.sin(a) * q, z = Math.cos(a) * q; if (z > 3 && Math.abs(x) < 4.5) continue; o.push([x, groundY(x, z) - .15, z, k0 + (k1 - k0) * r(), r() * 6.3, .3 * (r() - .5)]); } return o; };
  const snowy = (list) => { for (const im of list) im.material.onBeforeCompile = (s) => { s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vWN;').replace('#include <beginnormal_vertex>', '#include <beginnormal_vertex>\n vec3 wn_ = objectNormal;\n#ifdef USE_INSTANCING\n wn_ = mat3(instanceMatrix) * wn_;\n#endif\n vWN = normalize(wn_);'); s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vWN;').replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\n float sw = smoothstep(.25, .6, vWN.y); diffuseColor.rgb = mix(diffuseColor.rgb * vec3(.5, .6, .85), vec3(.72, .80, .93), sw);'); }; };
  for (let k = 0; k < 6; k++) snowy(scatter(scene, 'rock_moss_set_01', rocks(9, 8.8, 15, .4, 1.1), { pick: k })); snowy(scatter(scene, 'boulder_01', rocks(9, 9.5, 18, .5, 1.1))); }

// ---------------------------------------------------------------- 冰：自己寫的材質（邊緣亮、裡面深藍、照到極光）
const iceMat = (o = {}) => new THREE.ShaderMaterial({ transparent: true, side: o.side ?? THREE.FrontSide, depthWrite: o.depthWrite ?? true, uniforms: { t: TIME, k: AURORA, op: { value: o.opacity ?? 0.8 }, hot: o.hot || { value: 0 } },
  vertexShader: `varying vec3 vp, vw; void main(){ vec4 p = vec4(position, 1.);
    #ifdef USE_INSTANCING
      p = instanceMatrix * p;
    #endif
    vec4 w = modelMatrix * p; vw = w.xyz; vec4 m = viewMatrix * w; vp = m.xyz; gl_Position = projectionMatrix * m; }`,
  fragmentShader: `varying vec3 vp, vw; uniform float t, k, op, hot; ${NOISE}
  void main(){ vec3 n = normalize(cross(dFdx(vp), dFdy(vp))); { vec3 bp = vw * 5.; float e = .05, b0 = fbm(bp.xy + bp.z) , bx = fbm(bp.xy + bp.z + vec2(e, 0.)), by = fbm(bp.xy + bp.z + vec2(0., e)); n = normalize(n + .10 * vec3(b0 - bx, b0 - by, 0.) / e); } vec3 v = normalize(-vp); float nv = abs(dot(n, v)), fr = pow(1. - nv, 2.2);
    vec3 nw = normalize((vec4(n, 0.) * viewMatrix).xyz), r = reflect(normalize(vw - cameraPosition), nw);
    vec3 env = mix(vec3(.10, .22, .5), vec3(.02, .05, .16), smoothstep(-.1, .7, r.y)) + k * vec3(.06, .38, .36) * smoothstep(.1, .5, r.y) * fbm(r.xz * 3. + t * .05);
    float crack = smoothstep(.06, 0., abs(fbm(vw.xy * 2.3 + vw.z * 1.7) - .5)) * .13;
    vec3 c = mix(vec3(.05, .20, .46), vec3(.42, .78, 1.), fr) * .75 + env * .8 + crack * vec3(.5, .8, 1.) + pow(max(dot(nw, normalize(vec3(-5., 9., 4.5))), 0.), 14.) * vec3(1.1, 1.25, 1.35);
    vec3 vd = normalize(vw - cameraPosition); for (int i = 1; i < 4; i++) { vec3 q = vw + vd * float(i) * .09; float k2 = fbm(q.xy * 3.1 + q.zy * 1.3 + float(i) * 5.); c += smoothstep(.035, 0., abs(k2 - .5)) * vec3(.35, .65, .95) * .16 / float(i); c += smoothstep(.72, .9, ns(q.xy * 23. + q.z * 17.)) * vec3(.5, .7, .9) * .07; } c += vec3(.75, .88, 1.) * smoothstep(.55, .75, fbm(vw.xy * 7. + vw.z * 5.)) * .10; c += vec3(.35, .75, 1.) * .18 * smoothstep(1.2, 0., vw.y); float sp = h21(floor(vw.xy * 34. + vw.z * 21.)); c += step(.993, sp) * pow(.5 + .5 * sin(t * 3. + sp * 800.), 8.) * 2.; c += hot * vec3(.5, 1., 1.4);
    gl_FragColor = vec4(c, clamp(op * (.55 + .65 * fr) + crack * .3, 0., 1.)); }` });
const crystal = (r, h, sides = 6) => { const g = new THREE.CylinderGeometry(r * 0.72, r, h * 0.72, sides, 1).translate(0, h * 0.36, 0), tip = new THREE.ConeGeometry(r * 0.72, h * 0.28, sides).translate(0, h * 0.86, 0); return [g, tip]; };
const GROW = [];                                           // [物件, 什麼時候長出來, 長多久]
function grow(o, t0, d) { GROW.push([o, t0, d, o.scale.y]); return o; }
function spike(x, z, h, r, lean, t0, mat, to = scene) { const g = new THREE.Group(); for (const geo of crystal(r, h)) { const m = new THREE.Mesh(geo, mat); m.castShadow = true; g.add(m); } const a = Math.atan2(x, z); g.position.set(x, -0.03, z); g.rotation.set(0, a, 0); g.rotateX(lean); g.rotateY(hash(h * 99) * 6); to.add(g); return grow(g, t0, 0.55); }
const HOT = { value: 0 }, ICE = iceMat({ hot: HOT, opacity: 0.85 }), HOT2 = { value: 0 }, ICE2 = iceMat({ hot: HOT2, opacity: 0.82 });
const T_FLOOR = 16.45, T_SPIKE = 20.6, T_HALL = 24.0, T_DRESS = 36.2;
for (let i = 0; i < 46; i++) { const a = i / 46 * 6.283 + 0.06 * (hash(i) - 0.5), front = Math.cos(a) > 0.35, r = 2.5 + 0.9 * hash(i + 40), h = (front ? 0.18 + 0.2 * hash(i + 7) : 0.55 + 0.95 * hash(i + 7)); if (front && Math.abs(Math.sin(a)) < 0.45) continue; spike(Math.sin(a) * r, Math.cos(a) * r, h, 0.06 + 0.08 * h, 0.35 + 0.3 * hash(i + 3), T_SPIKE + 0.028 * Math.min(i, 46 - i) + 0.1 * hash(i), ICE); }
// 冰宮：一圈柱子、尖拱、上面的環、圓頂的肋、後面三座高塔
const hall = new THREE.Group(); scene.add(hall); const N_COL = 12, R_COL = 6.4, H_COL = 4.6;
const colAng = (i) => (i + 0.5) / N_COL * Math.PI * 2;
for (let i = 0; i < N_COL; i++) {
  const a = colAng(i), x = Math.sin(a) * R_COL, z = Math.cos(a) * R_COL, order = Math.abs(((i + 0.5 + N_COL / 2) % N_COL) - N_COL / 2) / (N_COL / 2), t0 = T_HALL + 2.2 * (1 - order);
  const g = new THREE.Group(); g.position.set(x, 0, z); g.rotation.y = a; hall.add(g); grow(g, t0, 1.3);
  const add = (geo) => { const m = new THREE.Mesh(geo, ICE2); m.castShadow = true; g.add(m); return m; };
  add(new THREE.CylinderGeometry(0.2, 0.27, H_COL, 6).translate(0, H_COL / 2, 0)); add(new THREE.CylinderGeometry(0.46, 0.55, 0.35, 6).translate(0, 0.17, 0)); add(new THREE.CylinderGeometry(0.44, 0.2, 0.5, 6).translate(0, H_COL, 0));
  for (const q of crystal(0.17, 2.0)) add(q.clone().translate(0, H_COL + 0.2, 0));
  for (let k = 0; k < 6; k++) { const b = k / 6 * 6.283 + 0.3, hh = 0.5 + 0.8 * hash(i * 7 + k); for (const q of crystal(0.09, hh)) { const m = add(q); m.position.set(Math.sin(b) * 0.42, 0.05, Math.cos(b) * 0.42); m.rotation.set(0.35 * Math.cos(b), 0, -0.35 * Math.sin(b)); } }
  const b = colAng(i + 1), p0 = V3(x, H_COL + 0.1, z), p1 = V3(Math.sin(b) * R_COL, H_COL + 0.1, Math.cos(b) * R_COL), mid = p0.clone().add(p1).multiplyScalar(0.5), apex = mid.clone().setY(H_COL + 1.75);
  for (const p of [p0, p1]) { const c = new THREE.QuadraticBezierCurve3(p, p.clone().lerp(apex, 0.25).setY(apex.y - 0.25), apex), m = new THREE.Mesh(new THREE.TubeGeometry(c, 14, 0.1, 5), ICE2); hall.add(m); m.userData.fade = 1; grow(m, T_HALL + 3.2 + 1.2 * (1 - order), 0.9); }
  const rib = new THREE.QuadraticBezierCurve3(V3(x, H_COL + 2.0, z), V3(x * 0.95, 9.4, z * 0.95), V3(0, 10.4, 0)), m = new THREE.Mesh(new THREE.TubeGeometry(rib, 30, 0.085, 5), ICE2); hall.add(m); grow(m, T_HALL + 4.4 + 0.12 * i, 1.4);
}
for (const [x, z, h, r, t0] of [[0, -15, 19, 1.5, 0.6], [-5.2, -14, 12.5, 1.05, 1.1], [5.2, -14, 12.5, 1.05, 1.1], [-9.5, -12.5, 8.5, 0.8, 1.6], [9.5, -12.5, 8.5, 0.8, 1.6], [-2.5, -13, 9.5, 0.7, 1.8], [2.5, -13, 9.5, 0.7, 1.8]]) {
  const g = new THREE.Group(); g.position.set(x, 0, z); hall.add(g); grow(g, T_HALL + 1 + t0, 2.2); const add = (geo) => { const m = new THREE.Mesh(geo, ICE2); g.add(m); };
  add(new THREE.CylinderGeometry(r * 0.7, r, h * 0.55, 8, 4).translate(0, h * 0.275, 0)); add(new THREE.CylinderGeometry(r * 1.0, r * 0.68, h * 0.05, 8).translate(0, h * 0.56, 0)); add(new THREE.CylinderGeometry(r * 0.45, r * 0.62, h * 0.16, 8).translate(0, h * 0.66, 0)); add(new THREE.ConeGeometry(r * 0.62, h * 0.3, 8).translate(0, h * 0.89, 0));
  for (let k = 0; k < 8; k++) { const b = k / 8 * 6.283; for (const q of crystal(r * 0.14, h * 0.16)) add(q.clone().translate(Math.sin(b) * r * 0.9, h * 0.57, Math.cos(b) * r * 0.9)); } }

// 冰宮的細節：柱子的凹槽、環、柱頭的葉、冰柱；柱間的雪花花窗；石階、欄杆；吊燈
{ const tracery = (() => { const g = [], bar = (x0, y0, x1, y1, w) => { const L = Math.hypot(x1 - x0, y1 - y0), q = new THREE.CylinderGeometry(w, w, L, 6).rotateZ(Math.atan2(y1 - y0, x1 - x0) - Math.PI / 2).translate((x0 + x1) / 2, (y0 + y1) / 2, 0); g.push(q); }; for (let k = 0; k < 6; k++) { const a = k * Math.PI / 3 + Math.PI / 6, c = Math.cos(a), s = Math.sin(a); bar(0, 0, c * .72, s * .72, .022); for (const b of [.28, .46, .62]) for (const d of [-1, 1]) { const a2 = a + d * Math.PI / 3, l = (.78 - b) * .55; bar(c * b, s * b, c * b + Math.cos(a2) * l, s * b + Math.sin(a2) * l, .014); } } g.push(new THREE.TorusGeometry(.76, .03, 8, 60), new THREE.TorusGeometry(.18, .014, 8, 40)); return mergeGeometries(g.map((x) => x.index ? x.toNonIndexed() : x)); })();
  for (let i = 0; i < N_COL; i++) { const a = colAng(i), x = Math.sin(a) * R_COL, z = Math.cos(a) * R_COL, order = Math.abs(((i + .5 + N_COL / 2) % N_COL) - N_COL / 2) / (N_COL / 2), t0 = T_HALL + 2.2 * (1 - order), g = new THREE.Group(); g.position.set(x, 0, z); g.rotation.y = a; hall.add(g); grow(g, t0 + .3, 1.3); const add = (geo) => { const m = new THREE.Mesh(geo, ICE2); g.add(m); return m; };
    for (let k = 0; k < 12; k++) { const q = k / 12 * 6.283, c = new THREE.CatmullRomCurve3([0, 1, 2, 3, 4, 5, 6].map((j) => { const w = q + j * .22; return V3(Math.sin(w) * (.285 - .012 * j), .4 + j * .63, Math.cos(w) * (.285 - .012 * j)); })); add(new THREE.TubeGeometry(c, 40, .026, 5)); }
    for (const y of [.42, 1.5, 2.6, 3.7, 4.25]) add(new THREE.TorusGeometry(.31 - .012 * y, .035, 6, 28).rotateX(Math.PI / 2).translate(0, y, 0));
    for (let k = 0; k < 10; k++) { const q = k / 10 * 6.283, c = new THREE.QuadraticBezierCurve3(V3(Math.sin(q) * .22, 4.2, Math.cos(q) * .22), V3(Math.sin(q) * .3, 4.75, Math.cos(q) * .3), V3(Math.sin(q) * .62, 4.82, Math.cos(q) * .62)); add(new THREE.TubeGeometry(c, 10, .035, 5)); add(new THREE.ConeGeometry(.03, .22 + .3 * hash(i * 31 + k), 6).rotateX(Math.PI).translate(Math.sin(q) * .58, 4.62, Math.cos(q) * .58)); }
    const b = colAng(i + 1), front = Math.cos((a + b) / 2) > .8, mx = (x + Math.sin(b) * R_COL) / 2, mz = (z + Math.cos(b) * R_COL) / 2, w = new THREE.Group(); w.position.set(mx, 0, mz); w.rotation.y = (a + b) / 2; hall.add(w); grow(w, T_HALL + 3.6 + 1.2 * (1 - order), 1.0); const put = (geo) => { w.add(new THREE.Mesh(geo, ICE2)); }; put(tracery.clone().translate(0, H_COL + .55, 0)); put(tracery.clone().scale(.42, .42, .42).translate(-.95, H_COL - .15, 0)); put(tracery.clone().scale(.42, .42, .42).translate(.95, H_COL - .15, 0)); for (let k = 0; k < 11; k++) put(new THREE.ConeGeometry(.035, .2 + .45 * hash(i * 13 + k), 6).rotateX(Math.PI).translate(-1.3 + .26 * k, H_COL + .45 - .5 * Math.abs(k - 5) / 5 * .6, 0));
    if (!front) { for (const y of [.12, .86]) put(new THREE.BoxGeometry(2.7, .09, .16).translate(0, y, 0)); for (let k = 0; k < 9; k++) put(new THREE.LatheGeometry([[.05, 0], [.07, .06], [.03, .16], [.07, .36], [.035, .52], [.05, .68]].map((q) => new THREE.Vector2(...q)), 10).translate(-1.15 + k * .2875, .16, 0)); } }
  const st = new THREE.Group(); hall.add(st); grow(st, T_HALL + .4, 1.2); for (let k = 0; k < 3; k++) st.add(new THREE.Mesh(new THREE.TorusGeometry(7.2 + .45 * k, .12, 6, 96).rotateX(Math.PI / 2).translate(0, .05 - .04 * k, 0), ICE2));
  for (const [x, y, z, k] of [[0, 6.2, -1, 1.15], [-3.4, 5.2, -2.4, .7], [3.4, 5.2, -2.4, .7]]) { const c = new THREE.Group(); c.position.set(x, y, z); c.scale.setScalar(k); hall.add(c); grow(c, T_HALL + 5.6, 1.2); const add = (geo) => c.add(new THREE.Mesh(geo, ICE2)); add(new THREE.CylinderGeometry(.015, .015, 4, 6).translate(0, 2, 0)); for (const [r, yy, n] of [[1.1, -.2, 24], [.7, .25, 16], [.35, .6, 10]]) { add(new THREE.TorusGeometry(r, .035, 8, 60).rotateX(Math.PI / 2).translate(0, yy, 0)); for (let j = 0; j < n; j++) { const q = j / n * 6.283; add(new THREE.OctahedronGeometry(.055).scale(1, 2.6, 1).translate(Math.sin(q) * r, yy - .2, Math.cos(q) * r)); } for (let j = 0; j < 6; j++) { const q = j / 6 * 6.283; add(new THREE.TubeGeometry(new THREE.QuadraticBezierCurve3(V3(0, .95, 0), V3(Math.sin(q) * r * .8, .7, Math.cos(q) * r * .8), V3(Math.sin(q) * r, yy, Math.cos(q) * r)), 12, .02, 5)); } } add(new THREE.OctahedronGeometry(.16).scale(1, 2.4, 1).translate(0, -.5, 0)); } }

// ---------------------------------------------------------------- 雪花的形狀（六瓣、有分枝）：粒子照它排、掌心和宮頂的大雪花也用它
function flakePoint(i, n) { const arm = i % 6, u = hash(i * 1.7), q = hash(i * 3.1 + 9); let x = u, y = 0; if (q > 0.36) { const b = [0.34, 0.56, 0.76][Math.floor(hash(i * 5.3) * 3)], l = (1.02 - b) * 0.55 * u, s = hash(i * 7.7) > 0.5 ? 1 : -1; x = b + l * 0.5; y = s * l * 0.866; } const a = arm * Math.PI / 3 + Math.PI / 6; return [x * Math.cos(a) - y * Math.sin(a), x * Math.sin(a) + y * Math.cos(a)]; }
const flakeTex = (() => { const c = document.createElement('canvas'); c.width = c.height = 512; const g = c.getContext('2d'); g.translate(256, 256); g.strokeStyle = '#fff'; g.lineCap = 'round'; g.shadowColor = '#8fd8ff'; g.shadowBlur = 14;
  for (let a = 0; a < 6; a++) { g.rotate(Math.PI / 3); g.lineWidth = 13; g.beginPath(); g.moveTo(0, 0); g.lineTo(0, -226); g.stroke(); g.lineWidth = 9; for (const b of [0.34, 0.56, 0.76]) { const l = (1.02 - b) * 125; for (const s of [-1, 1]) { g.beginPath(); g.moveTo(0, -226 * b); g.lineTo(s * l * 0.866, -226 * b - l * 0.5); g.stroke(); } } g.lineWidth = 7; g.beginPath(); g.moveTo(0, -52); g.lineTo(45, -26); g.stroke(); }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; return t; })();
const flakeMat = (o = 1) => new THREE.MeshBasicMaterial({ map: flakeTex, color: new THREE.Color(0.9, 1.5, 2.1), transparent: true, opacity: o, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide });
const palmFlake = new THREE.Mesh(new THREE.PlaneGeometry(0.2, 0.2), flakeMat()); scene.add(palmFlake);
const lamp = new THREE.Mesh(new THREE.PlaneGeometry(3.2, 3.2), flakeMat()), lamp2 = new THREE.Mesh(lamp.geometry, lamp.material); lamp.position.set(0, 7.2, -1); lamp2.position.copy(lamp.position); scene.add(lamp, lamp2);

// ---------------------------------------------------------------- 腳下的冰：一面鏡子，加上六瓣的花紋，從腳下往外結
const floorU = { reach: FLOOR, t: TIME };
const floor = new Reflector(new THREE.CircleGeometry(8.2, 96), { textureWidth: 1024, textureHeight: 576, clipBias: 0.002, shader: { name: 'ice', uniforms: { color: { value: null }, tDiffuse: { value: null }, textureMatrix: { value: null }, reach: { value: 0 }, t: { value: 0 } },
  vertexShader: 'uniform mat4 textureMatrix; varying vec4 vU; varying vec2 p; varying vec3 vw; void main(){ p = position.xy; vU = textureMatrix * vec4(position, 1.); vw = (modelMatrix * vec4(position, 1.)).xyz; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
  fragmentShader: `uniform sampler2D tDiffuse; uniform float reach, t; varying vec4 vU; varying vec2 p; varying vec3 vw; ${NOISE}
  float seg(vec2 q, vec2 a, vec2 b){ vec2 d = b - a; return length(q - a - d * clamp(dot(q - a, d) / dot(d, d), 0., 1.)); }
  void main(){ float r = length(p), a = atan(p.y, p.x), edge = reach + .35 * (fbm(p * 2.2) - .5) + .25 * sin(a * 6.) * smoothstep(0., 3., reach); if (r > edge) discard;
    float s = mod(a + 3.14159 / 6., 3.14159 / 3.) - 3.14159 / 6.; vec2 q = r * vec2(cos(s), abs(sin(s))); float d = q.y * 1.;
    for (int i = 0; i < 7; i++) { float b = .8 + float(i) * .95, l = (i - (i / 2) * 2 == 0) ? 1.25 : .75; d = min(d, seg(q, vec2(b, 0.), vec2(b + l * .5, l * .866))); }
    d = min(d, abs(q.x - .55) * 1.1); d = min(d, abs(q.x - 6.9)); float line = smoothstep(.035, .012, d), halo = exp(-d * 9.) * .35;
    vec2 w = (vec2(fbm(p * 6.), fbm(p * 6. + 9.)) - .5) * .012; vec3 m = texture2D(tDiffuse, vU.xy / vU.w + w).rgb; float fr = pow(1. - clamp(normalize(cameraPosition - vw).y, 0., 1.), 2.);
    vec3 c = mix(vec3(.06, .17, .36), vec3(.30, .52, .78), fbm(p * 1.4) * .7) * .75 + m * (.38 + .4 * fr); float frost = smoothstep(.5, .75, fbm(p * 5. + 3.)); c = mix(c, vec3(.55, .72, .92), frost * .22);
    float front = exp(-max(edge - r, 0.) * 2.6); c += (line * .55 + halo * .3) * vec3(.55, .9, 1.15) * (.75 + .35 * sin(t * 1.5 - r * 1.8)); c += front * vec3(.3, .7, 1.05) * (1. - smoothstep(7.6, 8.1, reach)) * smoothstep(.2, 2.5, reach);
    float sp = h21(floor(p * 38.)); c += step(.995, sp) * pow(.5 + .5 * sin(t * 2.4 + sp * 900.), 8.) * 1.4;
    gl_FragColor = vec4(c, 1.); }` } });
floor.material.uniforms.reach = FLOOR; floor.material.uniforms.t = TIME; floor.rotation.x = -Math.PI / 2; floor.position.y = 0.006; scene.add(floor);
const blob = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.MeshBasicMaterial({ transparent: true, depthWrite: false, opacity: 0.5, map: (() => { const c = document.createElement('canvas'); c.width = c.height = 128; const g = c.getContext('2d'), k = g.createRadialGradient(64, 64, 4, 64, 64, 64); k.addColorStop(0, 'rgba(4,14,44,0.9)'); k.addColorStop(1, 'rgba(4,14,44,0)'); g.fillStyle = k; g.fillRect(0, 0, 128, 128); return new THREE.CanvasTexture(c); })() })); blob.rotation.x = -Math.PI / 2; blob.position.y = 0.012; scene.add(blob);

// ---------------------------------------------------------------- 姿勢（寫法同 fighter.js：x 她的左手邊、y 上、z 前；角度是骨頭在 T 字站姿的軸上轉的）
const X = [1, 0, 0], Y = [0, 1, 0], Z = [0, 0, 1], L = 'Left', R = 'Right';
// up 抬高、fwd 往前、bend 手肘、twist 手心轉（0 朝下、90 朝前、150 朝上：上臂和前臂分著轉）、wrist 手腕往手背翹
const arm = (s, up, fwd, bend, twist = 40, wrist = 0) => { const g = s === L ? 1 : -1, a = Math.min(60, twist); return { [s + 'Arm']: [[X, -a], [Z, g * up], [Y, -g * fwd]], [s + 'ForeArm']: [[X, -(twist - a) * 0.6], [Y, -g * bend]], [s + 'Hand']: [[X, -(twist - a) * 0.4], [Z, g * wrist]] }; };
const leg = (s, fwd, knee, o = {}) => { const g = s === L ? 1 : -1; return { [s + 'UpLeg']: [[X, -fwd], [Z, g * (o.out || 0)], [Y, g * (o.turn || 0)]], [s + 'Leg']: [[X, knee]], [s + 'Foot']: [[X, o.foot ?? Math.max(-35, Math.min(35, fwd - knee))]] }; };
const CONTRA = { ...leg(L, 3, 4, { out: 2 }), ...leg(R, 8, 16, { out: 4 }) };         // 重心在左腳
const POSE = {
  idle: { ...CONTRA, ...arm(L, -70, 4, 12, 10), ...arm(R, -70, 4, 12, 10) },
  walkA: { ...leg(L, 24, 8, { foot: -8 }), ...leg(R, -18, 22, { foot: 14 }), ...arm(L, -70, -14, 10, 10), ...arm(R, -68, 22, 18, 10), Spine1: [[Y, 5]] },
  walkB: { ...leg(R, 24, 8, { foot: -8 }), ...leg(L, -18, 22, { foot: 14 }), ...arm(R, -70, -14, 10, 10), ...arm(L, -68, 22, 18, 10), Spine1: [[Y, -5]] },
  look: { ...CONTRA, ...arm(L, -68, 4, 16, 10), ...arm(R, -52, 48, 62, 150, 8), Neck: [[X, 14], [Y, -12]], Head: [[X, 6], [Y, -8]] },
  look2: { ...CONTRA, ...arm(L, -58, 40, 60, 140, 8), ...arm(R, -46, 52, 56, 150, 8), Neck: [[X, 8], [Y, -6]], Head: [[X, 2]] },
  windR: { ...CONTRA, Spine1: [[Y, 12]], Spine2: [[Y, 12]], ...arm(R, -30, 95, 60, 40), ...arm(L, -55, 10, 20, 20), Neck: [[Y, -14]] },
  castR: { ...leg(R, 22, 24, { out: 8 }), ...leg(L, -14, 8, { out: 6 }), Spine1: [[Y, -10]], Spine2: [[Y, -8], [X, -5]], ...arm(R, 24, 22, 6, 70, 34), ...arm(L, -38, -18, 20, 20, 12), Neck: [[Y, -20], [X, -10]], Head: [[Y, -8], [X, -6]] },
  windL: { ...CONTRA, Spine1: [[Y, -12]], Spine2: [[Y, -12]], ...arm(L, -30, 95, 60, 40), ...arm(R, -55, 10, 20, 20), Neck: [[Y, 14]] },
  castL: { ...leg(L, 22, 24, { out: 8 }), ...leg(R, -14, 8, { out: 6 }), Spine1: [[Y, 10]], Spine2: [[Y, 8], [X, -5]], ...arm(L, 24, 22, 6, 70, 34), ...arm(R, -38, -18, 20, 20, 12), Neck: [[Y, 20], [X, -10]], Head: [[Y, 8], [X, -6]] },
  gather: { ...leg(L, 26, 46, { out: 6 }), ...leg(R, 22, 46, { out: 8 }), Spine: [[X, 14]], Spine1: [[X, 8]], ...arm(L, -58, 44, 40, 30), ...arm(R, -58, 44, 40, 30), Neck: [[X, 6]] },
  castUp: { ...leg(L, 2, 2, { out: 4, foot: 0 }), ...leg(R, 2, 2, { out: 5, foot: 0 }), Spine1: [[X, -6]], Spine2: [[X, -8]], ...arm(L, 48, 14, 10, 70, 22), ...arm(R, 48, 14, 10, 70, 22), Neck: [[X, -14]], Head: [[X, -8]] },
  stompUp: { ...leg(R, 72, 86, { foot: 14 }), ...leg(L, -2, 6), Spine1: [[X, -4]], ...arm(L, 18, 10, 20, 50, 18), ...arm(R, 18, 10, 20, 50, 18), Neck: [[X, 8]] },
  stomp: { ...leg(R, 30, 30, { out: 6, foot: 0 }), ...leg(L, -16, 14, { out: 6 }), Spine: [[X, 8]], ...arm(L, -42, 10, 8, 10, 30), ...arm(R, -42, 10, 8, 10, 30), Neck: [[X, 14]] },
  sweepL: { ...leg(L, 16, 30, { out: 10 }), ...leg(R, -2, 6, { out: 12 }), Spine1: [[Z, -8], [Y, 14]], Spine2: [[Z, -6], [Y, 10]], ...arm(L, 14, 30, 14, 60, 20), ...arm(R, -20, 92, 40, 60, 14), Neck: [[Y, 18]], Head: [[Z, -6]] },
  sweepR: { ...leg(R, 16, 30, { out: 10 }), ...leg(L, -2, 6, { out: 12 }), Spine1: [[Z, 8], [Y, -14]], Spine2: [[Z, 6], [Y, -10]], ...arm(R, 14, 30, 14, 60, 20), ...arm(L, -20, 92, 40, 60, 14), Neck: [[Y, -18]], Head: [[Z, 6]] },
  wide: { ...CONTRA, Spine2: [[X, -6]], ...arm(L, 4, -6, 10, 60, 16), ...arm(R, 4, -6, 10, 60, 16), Neck: [[X, -8]], Head: [[X, -6]] },
  cross: { ...CONTRA, Spine: [[X, 4]], ...arm(L, -42, 78, 96, 40), ...arm(R, -42, 78, 96, 40), Neck: [[X, 16]], Head: [[X, 8]] },
  bloom: { ...CONTRA, Spine2: [[X, -6]], ...arm(L, -30, 10, 14, 60, 18), ...arm(R, -30, 10, 14, 60, 18), Neck: [[X, -4]] },
  proud: { ...CONTRA, Spine1: [[Y, -6]], Spine2: [[X, -5]], ...arm(L, -50, -8, 30, 20, 22), ...arm(R, 30, 12, 34, 60, 24), Neck: [[Y, 8], [X, -4]], Head: [[Z, 4]] },
  spin: { ...leg(L, 0, 0, { foot: 24 }), ...leg(R, 22, 60, { out: 10, foot: 24 }), ...arm(L, 52, 24, 40, 60), ...arm(R, 52, 24, 40, 60), Neck: [[X, -6]] },
  spin2: { ...leg(L, 0, 0, { foot: 24 }), ...leg(R, 22, 60, { out: 10, foot: 24 }), ...arm(L, -14, 46, 40, 50), ...arm(R, -14, 46, 40, 50), Neck: [[X, -2]] },
  kiss: { ...CONTRA, Spine1: [[X, 4]], ...arm(R, -30, 66, 100, 110, 0), ...arm(L, -66, 6, 20, 10), Neck: [[X, 6]] },
  blow: { ...CONTRA, Spine1: [[X, 6]], ...arm(R, -14, 72, 26, 150, 10), ...arm(L, -60, 0, 20, 10), Neck: [[X, 2]] },
  wave: { ...CONTRA, ...arm(L, -62, 4, 30, 20), ...arm(R, 30, 22, 70, 75), Neck: [[Z, -6]] }, wave2: { ...CONTRA, ...arm(L, -62, 4, 30, 20), ...arm(R, 34, 22, 44, 75), Neck: [[Z, -6]] },
};
for (const p of Object.values(POSE)) for (const [s, g] of [[L, 1], [R, -1]]) {           // 手舉高時鎖骨分擔（同 athlete.js）；手指：放鬆地微彎，食指最直
  const up = p[s + 'Arm'], z = up ? g * up[1][1] : 0, share = Math.min(28, Math.max(0, (z - 25) * 0.7)); if (share > 0) { p[s + 'Shoulder'] = [[Z, g * share]]; up[1] = [Z, g * (z - share)]; }
  for (const [f, c] of [['Index', 2], ['Middle', 9], ['Ring', 13], ['Pinky', 8]]) for (const k of [1, 2, 3]) p[`${s}Hand${f}${k}`] = [[Z, -g * c]];
}

// ---------------------------------------------------------------- 時間表：[秒, 姿勢, { x, z, yaw, snap 快, linear 等速 }]
const KEYS = []; let last = { x: 0, z: -5.2, yaw: 0 };
function at(t, pose, o = {}) { last = { ...last, snap: 0, linear: 0, ...o }; KEYS.push([t, pose, { ...last }]); }
for (let i = 0; i < 9; i++) at(i * 0.55, i % 2 ? 'walkA' : 'walkB', { z: -5.2 + i * 0.6, linear: 1 });                 // 走進來
at(5.0, 'idle', { z: 0 }); at(5.8, 'look'); at(7.6, 'look');
at(8.5, 'windR'); at(9.0, 'castR', { snap: 1 }); at(10.4, 'castR'); at(11.0, 'windL'); at(11.5, 'castL', { snap: 1 }); at(12.8, 'castL');      // 左右各一道雪
at(13.5, 'gather'); at(13.95, 'castUp', { snap: 1 }); at(15.3, 'castUp');                                                                    // 天上的大雪花
at(15.95, 'stompUp'); at(16.3, 'stompUp'); at(T_FLOOR, 'stomp', { snap: 1 }); at(17.8, 'stomp'); at(18.6, 'sweepL'); at(19.5, 'sweepR');      // 腳下結冰
at(20.2, 'gather'); at(T_SPIKE, 'castUp', { snap: 1 }); at(22.0, 'castUp'); at(22.7, 'wide'); at(23.4, 'gather');                             // 冰晶
at(24.6, 'castUp'); at(26.4, 'castUp'); at(27.2, 'wide'); at(30.2, 'wide', { yaw: 360 }); at(31.6, 'castUp'); at(33.2, 'castUp'); at(34.2, 'bloom');   // 冰宮
at(35.4, 'cross'); at(36.4, 'cross'); at(37.6, 'bloom'); at(40.2, 'wide', { yaw: 720 }); at(41.2, 'proud'); at(43.2, 'proud');                // 冰的禮服
at(43.9, 'sweepL'); at(44.6, 'spin2', { yaw: 800 }); at(45.1, 'spin', { yaw: 1100, linear: 1 }); at(46.3, 'spin', { yaw: 1700, linear: 1 }); at(47.0, 'sweepR', { yaw: 1800 });
at(47.5, 'castR', { snap: 1 }); at(48.2, 'windL'); at(48.5, 'castL', { snap: 1 }); at(49.2, 'gather'); at(49.6, 'castUp', { snap: 1 }); at(51.4, 'castUp');   // 三朵雪花
at(52.4, 'idle'); at(53.0, 'kiss'); at(53.6, 'kiss'); at(54.0, 'blow', { snap: 1 }); at(55.0, 'blow'); for (let i = 0; i < 4; i++) at(55.6 + i * 0.4, i % 2 ? 'wave2' : 'wave'); at(57.6, 'wide'); at(60, 'wide');
KEYS.sort((a, b) => a[0] - b[0]);

// ---------------------------------------------------------------- 骨架
const BONES = {}, REST = {}, WORLD = {}, WINV = {}, PQ = {}; let avatar = null, floorRest = {}, yawNow = 0;
const FEET = ['LeftFoot', 'RightFoot', 'LeftToeBase', 'RightToeBase'], q1 = new THREE.Quaternion(), q2 = new THREE.Quaternion(), v1 = V3(), HIP = V3(), HEAD = V3(), CHEST = V3(), SHL = V3(), SHR = V3();
const quat = (turns) => { const q = new THREE.Quaternion(); for (const [a, d] of turns || []) q.premultiply(q1.setFromAxisAngle(v1.set(...a), rad(d))); return q; };
const ease = (u) => u * u * u * (u * (u * 6 - 15) + 10), fast = (u) => 1 - (1 - u) ** 3;
function keyAt(t) { let i = 0; while (i < KEYS.length - 2 && t >= KEYS[i + 1][0]) i++; const A = KEYS[i], B = KEYS[i + 1], lin = clamp((t - A[0]) / Math.max(1e-6, B[0] - A[0])); return [A, B, B[2].snap ? fast(lin) : ease(lin), lin]; }
function yawAt(t) { const [A, B, u, lin] = keyAt(t); return A[2].yaw + (B[2].yaw - A[2].yaw) * (B[2].linear ? lin : u); }
function applyAt(t) {
  const [[, a, A], [, b, B], u, lin] = keyAt(t), w = B.linear ? lin : u;
  for (const n of Object.keys(BONES)) { q2.copy(PQ[a][n]).slerp(PQ[b][n], B.linear ? 0.5 - 0.5 * Math.cos(Math.PI * lin) : u);
    if (n === 'Spine1') q2.premultiply(q1.setFromAxisAngle(v1.set(1, 0, 0), 0.02 * Math.sin(t * 1.9)));                  // 呼吸；手臂輕輕地飄
    if (n === 'LeftArm' || n === 'RightArm') q2.premultiply(q1.setFromAxisAngle(v1.set(0, 0, 1), 0.03 * Math.sin(t * 1.6 + (n[0] === 'L' ? 0 : 1))));
    BONES[n].quaternion.copy(REST[n]).multiply(q1.copy(WINV[n]).multiply(q2).multiply(WORLD[n])); }
  yawNow = yawAt(t); avatar.rotation.y = rad(yawNow); avatar.position.set(A.x + (B.x - A.x) * w, 0, A.z + (B.z - A.z) * w); avatar.updateMatrixWorld(true);
  let low = Infinity; for (const f of FEET) low = Math.min(low, BONES[f].getWorldPosition(v1).y - floorRest[f]); avatar.position.y = -low; avatar.updateMatrixWorld(true);
  BONES.Hips.getWorldPosition(HIP); BONES.Head.getWorldPosition(HEAD); HEAD.y += 0.07; BONES.Spine2.getWorldPosition(CHEST); BONES.LeftArm.getWorldPosition(SHL); BONES.RightArm.getWorldPosition(SHR);
}
const PATH = {};                                               // 每一格的手在哪裡（先算好，粒子從那裡出來）
function paths() { for (const s of [L, R]) PATH[s] = []; for (let i = 0; i <= SECONDS * FPS; i++) { applyAt(i / FPS); for (const s of [L, R]) { const p = V3(); BONES[s + 'HandMiddle1'].getWorldPosition(p); PATH[s].push(p); } } }
const handAt = (s, t) => { const f = clamp(t * FPS, 0, SECONDS * FPS - 1), i = Math.floor(f); return v1.copy(PATH[s][i]).lerp(PATH[s][i + 1], f - i); };

// ---------------------------------------------------------------- 粒子：全部是「第 t 秒在哪裡」的算式，停在哪一秒都一樣
const PMAX = 16000, pPos = new Float32Array(PMAX * 3), pCol = new Float32Array(PMAX * 3), pSize = new Float32Array(PMAX), pKind = new Float32Array(PMAX); let pn = 0;
const pGeo = new THREE.BufferGeometry(); for (const [n, a, k] of [['position', pPos, 3], ['color', pCol, 3], ['size', pSize, 1], ['kind', pKind, 1]]) pGeo.setAttribute(n, new THREE.BufferAttribute(a, k));
const points = new THREE.Points(pGeo, new THREE.ShaderMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, uniforms: { map: { value: flakeTex } },
  vertexShader: 'attribute float size, kind; attribute vec3 color; varying vec3 c; varying float k; void main(){ c = color; k = kind; vec4 m = modelViewMatrix * vec4(position, 1.); gl_Position = projectionMatrix * m; float px = size * 720. * projectionMatrix[1][1] * .5 / -m.z; gl_PointSize = 1.5 * clamp(px, 1.2, 90.); c *= clamp(px / 1.2, .25, 1.) * smoothstep(.25, .7, -m.z); }',
  fragmentShader: 'uniform sampler2D map; varying vec3 c; varying float k; void main(){ vec2 q = gl_PointCoord - .5; float r = length(q), a; if (k > .5) { float s = sin(k), o = cos(k); a = texture2D(map, mat2(o, -s, s, o) * q + .5).a; } else a = exp(-r * r * 26.) + .6 * smoothstep(.5, .0, r) * smoothstep(.06, .0, min(abs(q.x), abs(q.y))); gl_FragColor = vec4(c * a, 1.); }' }));
points.frustumCulled = false; scene.add(points);
function put(x, y, z, size, r, g, b, kind = 0) { if (pn >= PMAX) return; pPos[pn * 3] = x; pPos[pn * 3 + 1] = y; pPos[pn * 3 + 2] = z; pCol[pn * 3] = r; pCol[pn * 3 + 1] = g; pCol[pn * 3 + 2] = b; pSize[pn] = size; pKind[pn] = kind; pn++; }
// 從手上出來的雪：[哪隻手, 從, 到, 一秒幾顆, 活多久, 往哪裡, 散開, 大小]
const STREAMS = [[R, 5.9, 8.3, 70, 1.1, [0, 0.35, 0], 0.12, 0.02], [L, 7.6, 8.4, 60, 1.0, [0, 0.35, 0], 0.12, 0.02], [R, 8.3, 9.0, 200, 0.9, [0, 0.1, 0], 0.1, 0.02], [R, 8.95, 10.3, 1300, 1.7, [-3.9, 3.2, 0.3], 0.75, 0.046], [L, 10.8, 11.5, 200, 0.9, [0, 0.1, 0], 0.1, 0.02], [L, 11.45, 12.7, 1300, 1.7, [3.9, 3.2, 0.3], 0.75, 0.046],
  [L, 13.85, 14.6, 1100, 1.2, [0.15, 6.2, -2.2], 0.3, 0.03], [R, 13.85, 14.6, 1100, 1.2, [-0.15, 6.2, -2.2], 0.3, 0.03], [L, 16.3, 17.4, 500, 1.1, [0.8, -0.6, 0.4], 0.8, 0.025], [R, 16.3, 17.4, 500, 1.1, [-0.8, -0.6, 0.4], 0.8, 0.025], [L, 18.0, 23.6, 190, 1.5, [0, -0.1, 0], 0.22, 0.022], [R, 18.0, 23.6, 190, 1.5, [0, -0.1, 0], 0.22, 0.022],
  [L, 24.0, 33.4, 260, 1.8, [0, 0.5, 0], 0.35, 0.024], [R, 24.0, 33.4, 260, 1.8, [0, 0.5, 0], 0.35, 0.024], [L, 37.0, 47.2, 170, 1.6, [0, -0.1, 0], 0.16, 0.022], [R, 37.0, 47.2, 170, 1.6, [0, -0.1, 0], 0.16, 0.022],
  [R, 47.45, 48.1, 1200, 1.3, [-4, 4.2, -2.2], 0.6, 0.045], [L, 48.45, 49.1, 1200, 1.3, [4, 4.2, -2.2], 0.6, 0.045], [L, 49.5, 50.1, 1000, 1.2, [0.1, 6.4, -2.4], 0.3, 0.03], [R, 49.5, 50.1, 1000, 1.2, [-0.1, 6.4, -2.4], 0.3, 0.03], [R, 53.0, 54.0, 90, 0.8, [0, 0.2, 0], 0.1, 0.018], [R, 53.95, 55.2, 420, 1.4, [0.15, 0.35, 2.2], 0.45, 0.02]];
// 天上的大雪花：[什麼時候, 在哪裡, 多大]
const BURSTS = [[9.75, [-3.4, 3.5, -2.5], 1.6], [12.25, [3.4, 3.5, -2.5], 1.6], [14.7, [0, 5.4, -5], 2.9], [33.0, [0, 7.4, -1], 2.2], [48.35, [-4.4, 4.3, -5], 1.7], [49.35, [4.4, 4.3, -5], 1.7], [50.25, [0, 5.9, -5.5], 3.0]];
function particles(t) {
  pn = 0; const c = camera.position;
  for (let i = 0; i < 1500; i++) { const sp = 0.35 + 0.5 * hash(i), y = 7 - ((hash(i + 0.3) * 7 + t * sp) % 7), x = ((hash(i * 1.1 + 5) * 18 + t * 0.25 + 0.4 * Math.sin(t * 0.8 + i)) % 18) - 9, z = hash(i * 1.3 + 8) * 18 - 11; put(x, y, z, 0.018 + 0.022 * hash(i + 0.7), 0.5, 0.6, 0.75, hash(i + 0.9) > 0.75 ? 1 + hash(i) * 6 : 0); }      // 下雪
  STREAMS.forEach(([s, t0, t1, rate, life, dir, spread, size], e) => {
    const k0 = Math.max(0, Math.ceil((t - life - t0) * rate)), k1 = Math.min((t1 - t0) * rate, (t - t0) * rate);
    for (let k = k0; k < k1; k++) { const b = t0 + k / rate, a = t - b, u = a / life, h = e * 977 + k, p = handAt(s, b), th = hash(h) * 6.283, ph = Math.acos(2 * hash(h + 0.3) - 1), sp = spread * Math.cbrt(hash(h + 0.6)), drag = (1 - Math.exp(-1.4 * a)) / 1.4, sw = 0.10 * Math.hypot(dir[0], dir[1], dir[2]) * 0.4 * a;
      const x = p.x + dir[0] * drag + sp * Math.sin(ph) * Math.cos(th) * a * 1.3 + sw * Math.cos(a * 9 + b * 8), y = p.y + dir[1] * drag + sp * Math.cos(ph) * a * 1.3 - 0.18 * a * a + sw * Math.sin(a * 9 + b * 8), z = p.z + dir[2] * drag + sp * Math.sin(ph) * Math.sin(th) * a * 1.3;
      const lv = rate > 400 ? 0.8 : 0.42, f = (1 - u) * Math.min(1, a * 8), w = 0.5 + 0.5 * Math.sin(t * 13 + h * 2.1); put(x, Math.max(0.02, y), z, size * (0.5 + 0.8 * hash(h + 0.8)) * (hash(h + 0.2) > 0.82 ? 2.2 : 1), (0.5 + 0.7 * w) * f * lv, (1.0 + 0.6 * w) * f * lv, (1.5 + 0.6 * w) * f * lv, hash(h + 0.2) > 0.82 ? 1 + hash(h) * 6 : 0); } });
  for (const [t0, p, R_] of BURSTS) { const a = t - t0; if (a < 0 || a > 4.2) continue; const g = 1 - Math.exp(-3.2 * a), f = Math.min(1, a * 10) * smooth(4.2, 1.6, a), n = R_ > 2 ? 2100 : 1200, dr = Math.max(0, a - 1.4); for (let i = 0; i < n; i++) { const [x, y] = flakePoint(i, n), rot = a * 0.12, j = 0.02 * R_, X_ = x * Math.cos(rot) - y * Math.sin(rot), Y_ = x * Math.sin(rot) + y * Math.cos(rot), w = 0.5 + 0.5 * Math.sin(t * 8 + i);
    put(p[0] + R_ * g * X_ + j * (hash(i) - 0.5) + dr * 0.25 * (hash(i + 0.4) - 0.5), p[1] + R_ * g * Y_ + j * (hash(i + 0.1) - 0.5) - 0.16 * dr * dr * (0.4 + hash(i + 0.2)), p[2] + dr * 0.3 * (hash(i + 0.6) - 0.5), 0.03 + 0.03 * hash(i + 0.5), (0.35 + 0.5 * w) * f, (0.7 + 0.45 * w) * f, (1.15 + 0.4 * w) * f); } }
  if (t > T_FLOOR && t < T_FLOOR + 1.6) { const a = t - T_FLOOR; for (let i = 0; i < 1400; i++) { const th = hash(i) * 6.283, sp = 1 + 5 * hash(i + 0.4), r = 0.15 + sp * (1 - Math.exp(-2 * a)) / 2, y = (0.4 + 1.6 * hash(i + 0.2)) * a - 1.9 * a * a; if (y < 0) continue; const f = 1 - a / 1.6; put(Math.sin(th) * r, y, 0.15 + Math.cos(th) * r, 0.022, 0.25 * f, 0.45 * f, 0.6 * f); } }       // 跺腳揚起的雪
  for (const [o, t0, d] of GROW) { const a = t - t0; if (a < 0 || a > d + 0.5 || o.isMesh) continue; for (let i = 0; i < 26; i++) { const th = hash(i + t0 * 7) * 6.283, v = 0.4 + 1.2 * hash(i + 3), y = v * 1.6 * a - 1.6 * a * a; if (y < 0) continue; put(o.position.x + Math.sin(th) * v * a, y, o.position.z + Math.cos(th) * v * a, 0.03, 0.6, 1.0, 1.4); } }      // 冰長出來的碎屑
  if (t > T_DRESS && t < 41.4) { const u = smooth(T_DRESS, T_DRESS + 4.2, t), top = u * 1.5, f = smooth(41.4, 40.0, t); for (let i = 0; i < 1500; i++) { const l = hash(i), y = Math.max(0.03, top - l * l * 0.9 + 0.06 * Math.sin(t * 5 + i)), th = i * 2.399 + t * (3.4 - 1.5 * l) , r = 0.30 + 0.32 * (1 - y / 1.5) + 0.16 * hash(i + 0.5), w = 0.5 + 0.5 * Math.sin(t * 14 + i * 3), k = f * (1 - l * 0.8); put(HIP.x + Math.sin(th) * r, y, HIP.z + Math.cos(th) * r, 0.016 + 0.024 * hash(i + 0.7), (0.6 + w) * k * 0.4, (1.0 + w) * k * 0.4, (1.5 + w) * k * 0.4, hash(i + 0.9) > 0.85 ? 1 + hash(i) * 6 : 0); } }           // 禮服：從腳往上繞
  pGeo.setDrawRange(0, pn); for (const n of ['position', 'color', 'size', 'kind']) pGeo.attributes[n].needsUpdate = true;
}

// ---------------------------------------------------------------- 冰的禮服：衣服在材質裡變成冰藍色（只在這個 demo 裡，GLB 沒有改），加裙子、披風、頭飾
function frostCloth(m) {
  m.onBeforeCompile = (s) => { s.uniforms.dress = DRESS; s.uniforms.tt = TIME;
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vR, vN2, vM;').replace('#include <project_vertex>', '#include <project_vertex>\nvR = position; vM = mvPosition.xyz; vN2 = normalize(transformedNormal);');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>\nvarying vec3 vR, vN2, vM; uniform float dress, tt; ${NOISE}`).replace('#include <opaque_fragment>', `
      vec3 c = diffuseColor.rgb; float lum = min(.42, dot(c, vec3(.3, .6, .1))), fr = pow(1. - abs(dot(normalize(vN2), normalize(vM))), 2.5);
      float mx = max(c.r, max(c.g, c.b)), legs = smoothstep(.06, .1, vR.y) * smoothstep(1.06, 1.0, vR.y) * smoothstep(.20, .13, mx), ax = abs(vR.x);
      float top = smoothstep(.92, .96, vR.y) * smoothstep(1.41, 1.385, vR.y) * smoothstep(.24, .20, ax) * smoothstep(.95, .85, c.g / max(c.r, .001)) * smoothstep(-.03, -.005, c.b - c.g);
      top = max(top, smoothstep(.88, .92, vR.y) * smoothstep(1.16, 1.13, vR.y) * smoothstep(.26, .22, ax) * step(.2, c.r) * dress); float sleeve = smoothstep(.13, .19, ax) * smoothstep(.57, .53, ax) * step(1.1, vR.y) * .62, reach = dress * 1.62, on = smoothstep(reach, reach - .06, vR.y + .02 * sin(vR.x * 60.) * .5) * step(.001, dress), line = exp(-abs(vR.y - reach) * 26.) * step(.02, dress) * step(dress, .985) * smoothstep(1.42, 1.3, vR.y);
      float q = h21(floor(vR.xy * 260.) + floor(vR.z * 260.)), gl = step(.975, q) * pow(.5 + .5 * sin(tt * 3. + q * 700. + vM.x * 6.), 5.) * 1.6, lace = smoothstep(.14, .02, abs(fract(vR.x * 22. + vR.y * 10.) - .5) * abs(fract(vR.x * 22. - vR.y * 10.) - .5) * 8.);
      vec3 ice = mix(vec3(.13, .42, .74), vec3(.62, .88, 1.), clamp(fr * .8 + lum * .9, 0., 1.)); vec3 g = c * vec3(.90, .95, 1.03);
      vec3 d = mix(g, ice * (.62 + .9 * lum) + gl, top * on); d = mix(d, ice * (.5 + 2.2 * lum) + gl, legs * on); d = mix(d, mix(d, vec3(.60, .86, 1.), .45 + .3 * lace) + gl * .8, sleeve * on);
      outgoingLight = d + fr * vec3(.08, .17, .32) * .45 + line * vec3(.5, 1.1, 1.6) * .8;
      #include <opaque_fragment>`); }; m.needsUpdate = true; return m; }
const FABRIC = `${NOISE} vec3 fabric(vec2 uv, vec3 w, float fr, float t, float flakes){ float q = h21(floor(uv * vec2(260., 150.))), gl = step(.97, q) * pow(.5 + .5 * sin(t * 3. + q * 700. + w.x * 7.), 5.) * 2.; vec2 g = fract(uv * vec2(9., 6.)) - .5; float a = atan(g.y, g.x), r = length(g), s = abs(mod(a + .5236, 1.0472) - .5236); float f = smoothstep(.035, .0, r * sin(s)) * smoothstep(.36, .30, r) + smoothstep(.02, .0, abs(r * cos(s) - .2)) * smoothstep(.1, .06, r * sin(s)); return mix(vec3(.16, .46, .80), vec3(.70, .92, 1.), fr) + gl + f * flakes * vec3(.5, .8, 1.); }`;
const skirtU = { t: TIME, grow: { value: 0 }, swirl: { value: 0 }, flare: { value: 0 } };
const skirtGeo = new THREE.CylinderGeometry(1, 1, 1, 144, 40, true);
const skirt = new THREE.Mesh(skirtGeo, new THREE.ShaderMaterial({ transparent: true, side: THREE.DoubleSide, uniforms: { ...skirtU, hip: { value: V3() } },
  vertexShader: `uniform float t, grow, swirl, flare; uniform vec3 hip; varying vec2 vU; varying vec3 vw, vp; void main(){ float k = 1. - uv.y, a = uv.x * 6.28318; vU = vec2(uv.x, k); float y = mix(hip.y + .225, .012, k * mix(.25, 1., grow));
    float th = a - swirl * k * k * .9, r = mix(.112, .60 + .26 * flare, pow(k, 1.35)) + .085 * smoothstep(.0, .22, k) * (1. - k) ; r += k * (.05 * sin(a * 13. + t * .8) + .035 * sin(a * 7. - t * 1.1) + .02 * sin(a * 23.)) * (.4 + k); r *= mix(.8, 1., grow);
    vec3 p = vec3(sin(th) * r * mix(1.14, 1., min(1., k * 2.)), y + k * k * .05 * sin(a * 5. + t * 1.4) * flare, cos(th) * r * mix(.9, 1., k)); p.y += flare * k * .16; vec4 w = modelMatrix * vec4(p + vec3(hip.x, 0., hip.z), 1.); vw = w.xyz; vec4 m = viewMatrix * w; vp = m.xyz; gl_Position = projectionMatrix * m; }`,
  fragmentShader: `varying vec2 vU; varying vec3 vw, vp; uniform float t, grow; ${FABRIC} void main(){ vec3 n = normalize(cross(dFdx(vp), dFdy(vp))); float fr = pow(1. - abs(n.z), 1.4), k = vU.y; vec3 c = fabric(vU * vec2(2., 1.), vw, clamp(.25 + fr * .6 + .25 * n.y, 0., 1.), t, smoothstep(.45, 1., k) * .7); c *= .55 + .45 * abs(n.z) ; c += smoothstep(.985, 1., k) * vec3(.4, .7, 1.); float a = mix(.97, .62, smoothstep(.25, 1., k)) * smoothstep(0., .25, grow); gl_FragColor = vec4(c, a); }` }));
skirt.frustumCulled = false; skirt.renderOrder = 2; scene.add(skirt);
const CU = 28, CV = 34, capeGeo = new THREE.PlaneGeometry(1, 1, CU, CV), capeU = { t: TIME, grow: { value: 0 } };
const cape = new THREE.Mesh(capeGeo, new THREE.ShaderMaterial({ transparent: true, side: THREE.DoubleSide, depthWrite: false, uniforms: capeU, vertexShader: 'varying vec2 vU; varying vec3 vw, vp; void main(){ vU = uv; vec4 w = modelMatrix * vec4(position, 1.); vw = w.xyz; vec4 m = viewMatrix * w; vp = m.xyz; gl_Position = projectionMatrix * m; }',
  fragmentShader: `varying vec2 vU; varying vec3 vw, vp; uniform float t, grow; ${FABRIC} void main(){ float v = 1. - vU.y; vec3 n = normalize(cross(dFdx(vp), dFdy(vp))); float fr = pow(1. - abs(n.z), 1.5), e = min(vU.x, 1. - vU.x); vec3 c = fabric(vU * vec2(.9, 1.2), vw, .35 + .5 * fr, t, 1.) * .8 + smoothstep(.025, .0, min(e, 1. - v)) * vec3(.5, .9, 1.2); if (v > grow) discard; c += exp(-(grow - v) * 30.) * step(grow, .99) * vec3(.6, 1.2, 1.6); gl_FragColor = vec4(c, mix(.62, .30, v) + fr * .25); }` }));
cape.frustumCulled = false; cape.renderOrder = 3; scene.add(cape);
function wear(t) {
  DRESS.value = smooth(T_DRESS, T_DRESS + 4.0, t); const g = smooth(T_DRESS + 0.2, T_DRESS + 2.4, t); skirt.visible = g > 0.001; cape.visible = t > T_DRESS + 2.6; crown.visible = t > T_DRESS + 3.5; { const k = smooth(T_DRESS + 3.5, T_DRESS + 4.1, t) || 0.001; crown.scale.set(k * 1.04, k * 1.28, k * 1.04); };
  const lag = rad(yawNow - yawAt(t - 0.22)), speed = Math.min(1, Math.abs(yawNow - yawAt(t - 0.12)) / 50); skirtU.grow.value = g; skirtU.swirl.value = clamp(lag, -1.2, 1.2); skirtU.flare.value = speed; skirt.material.uniforms.hip.value.copy(HIP); skirt.rotation.y = 0; skirt.material.uniforms.swirl.value = clamp(lag, -1.2, 1.2) - rad(yawNow) * 0;
  if (!cape.visible) return; capeU.grow.value = smooth(T_DRESS + 2.6, T_DRESS + 4.6, t);
  const mid = SHL.clone().add(SHR).multiplyScalar(0.5), p = capeGeo.attributes.position, wind = 0.5 + 0.5 * Math.sin(t * 0.7);
  for (let j = 0; j <= CV; j++) { const v = j / CV, a = rad(yawAt(t - 0.42 * v)), fx = Math.sin(a), fz = Math.cos(a), rx = Math.cos(a), rz = -Math.sin(a), spd = Math.min(1, Math.abs(yawAt(t - 0.42 * v) - yawAt(t - 0.42 * v - 0.1)) / 45);
    for (let i = 0; i <= CU; i++) { const u = i / CU - 0.5, w = 0.155 + 0.50 * v ** 1.2, back = 0.075 + 0.04 * (1 - 4 * u * u) + 0.42 * v ** 1.3 + 0.5 * spd * v + 0.08 * wind * v - 0.05 * Math.abs(u) * (1 - v), fold = (0.05 * Math.sin(u * 22 + 1.3) + 0.045 * Math.sin(u * 13 + t * 1.6 - v * 5)) * v;
      const b = back + fold, y = mid.y + 0.055 - 0.03 * Math.abs(u) * 2 - v * 1.46 + spd * v * 0.35; const yy = Math.max(0.02 + 0.015 * Math.sin(u * 20), y), drag = Math.max(0, 0.02 - y); p.setXYZ(j * (CU + 1) + i, mid.x + rx * u * 2 * w * -1 - fx * (b + drag * 1.2), yy, mid.z + rz * u * 2 * w * -1 - fz * (b + drag * 1.2)); } }
  p.needsUpdate = true;
}
const crown = buildCrown(renderer, TIME); crown.visible = false;
function tiara() { avatar.updateMatrixWorld(true); crown.position.set(0, 1.583, 0.004); crown.rotation.x = -0.22; scene.add(crown); BONES.Head.attach(crown); }

// ---------------------------------------------------------------- 鏡頭
const SHOTS = [
  [0, (s) => ({ pos: [3.2 - 0.35 * s, 1.1 + 0.05 * s, 6.2 - 0.25 * s], look: [0.2, 2.0 - 0.12 * s, -4], fov: 46 })],
  [3.6, (s) => ({ pos: [0.5, 1.35, HEAD.z + 3.1 - 0.2 * s], look: [0, 1.18, HEAD.z], fov: 34 })],
  [5.6, (s) => { const h = handAt(R, Math.min(8.3, TIME.value)); return { pos: [-0.55 + 0.06 * s, 1.5, 1.75 - 0.04 * s], look: [-0.08, 1.34, 0.05], fov: 32 }; }],
  [8.45, (s) => ({ pos: [1.2 - 0.2 * s, 0.9, 5.6 - 0.1 * s], look: [-0.7, 1.75, -0.5], fov: 44 })],
  [10.9, (s) => ({ pos: [-1.2 + 0.2 * s, 0.9, 5.6 - 0.1 * s], look: [0.7, 1.75, -0.5], fov: 44 })],
  [13.4, (s) => ({ pos: [0.6 - 0.2 * s, 0.45, 5.4 + 0.5 * s], look: [0, 2.0 + 0.6 * smooth(0.4, 1.4, s), -1], fov: 48 })],
  [15.7, (s) => ({ pos: [1.7, 0.7, 3.4], look: [0, 0.78, 0], fov: 38 })],
  [17.0, (s) => ({ pos: [0.2, 1.6 + 1.3 * s, 6.2 - 0.2 * s], look: [0, 0.6, 0], fov: 42 })],
  [19.9, (s) => ({ pos: [2.4 - 0.5 * s, 0.75, 4.6 + 0.35 * s], look: [0, 1.05, -0.4], fov: 42 })],
  [23.5, (s) => ({ pos: [-0.6 + 0.2 * s, 0.6 + 0.12 * s, 5.2 + 0.2 * s], look: [0, 2.3 + 0.25 * s, -3], fov: 54 })],
  [27.2, (s) => ({ pos: [Math.sin(-0.7 + 0.42 * s) * 4.6, 1.2 + 0.1 * s, Math.cos(-0.7 + 0.42 * s) * 4.6], look: [0, 1.55, 0], fov: 46 })],
  [31.0, (s) => ({ pos: [0, 0.8 + 0.8 * smooth(0, 4, s), 6.2 + 2.6 * smooth(0, 4, s)], look: [0, 2.7, -2], fov: 60 })],
  [35.0, (s) => ({ pos: [0.35, 1.28, 2.3], look: [0, 1.22, 0], fov: 34 })],
  [36.5, (s) => ({ pos: [0.9 - 0.25 * s, 0.7 + 0.14 * s, 4.3 - 0.1 * s], look: [0, 0.88, 0], fov: 34 })],
  [41.0, (s) => ({ pos: [-0.75 + 0.22 * s, 1.5, 2.4 - 0.12 * s], look: [0, 1.36, 0], fov: 30 })],
  [43.4, (s) => ({ pos: [Math.sin(0.6 - 0.3 * s) * 5.0, 1.1, Math.cos(0.6 - 0.3 * s) * 5.0], look: [0, 1.05, 0], fov: 38 })],
  [47.1, (s) => ({ pos: [0, 0.7, 5.0 + 0.2 * s], look: [0, 1.95 + 0.08 * s, -1.5], fov: 54 })],
  [52.3, (s) => ({ pos: [0.18, 1.48, 1.9 - 0.06 * s], look: [-0.02, 1.47, 0], fov: 30 })],
  [56.6, (s) => ({ pos: [0, 1.2 + 0.3 * s, 5.4 + 1.1 * s], look: [0, 2.3, -3], fov: 58 })],
];
function cameraAt(t) { if (closeUp(camera, BONES)) return; let i = 0; while (i < SHOTS.length - 1 && t >= SHOTS[i + 1][0]) i++; const c = SHOTS[i][1](t - SHOTS[i][0]), k = t > T_FLOOR && t < T_FLOOR + 0.5 ? 0.03 * (1 - (t - T_FLOOR) * 2) : 0; camera.position.set(c.pos[0] + k * Math.sin(t * 90), c.pos[1] + k * Math.cos(t * 77), c.pos[2]); camera.fov = c.fov; camera.updateProjectionMatrix(); camera.lookAt(...c.look); }

// ---------------------------------------------------------------- 畫面邊的霜、片頭片尾
const frost = (() => { const c = document.createElement('canvas'); c.width = W; c.height = H; const g = c.getContext('2d'); g.lineCap = 'round'; let k = 1;
  const fern = (x, y, a, l, d) => { if (d < 0 || l < 5) return; const n = 7; g.lineWidth = 0.5 + d * 0.7; g.strokeStyle = `rgba(225,243,255,${0.22 + 0.12 * d})`; g.beginPath(); g.moveTo(x, y); for (let i = 1; i <= n; i++) { a += (hash(k++) - 0.5) * 0.12; x += Math.cos(a) * l / n; y += Math.sin(a) * l / n; g.lineTo(x, y); if (d) for (const s of [-1, 1]) KIDS.push([x, y, a + s * 1.05, l * 0.42 * (1 - i / (n + 2)), d - 1]); } g.stroke(); }; const KIDS = [];
  for (let i = 0; i < 90; i++) { const e = hash(i * 3.3) * (2 * W + 2 * H); let x, y; if (e < W) [x, y] = [e, 0]; else if (e < 2 * W) [x, y] = [e - W, H]; else if (e < 2 * W + H) [x, y] = [0, e - 2 * W]; else [x, y] = [W, e - 2 * W - H]; KIDS.push([x, y, Math.atan2(H / 2 - y, W / 2 - x) + (hash(i) - 0.5) * 0.9, 110 + 130 * hash(i + 5), 3]); }
  while (KIDS.length) fern(...KIDS.shift()); const v = g.createRadialGradient(W / 2, H / 2, 300, W / 2, H / 2, 740); v.addColorStop(0, 'rgba(215,238,255,0)'); v.addColorStop(1, 'rgba(215,238,255,0.75)'); g.fillStyle = v; g.fillRect(0, 0, W, H); return c; })();
const layer = document.createElement('canvas'); layer.width = W; layer.height = H; const lg = layer.getContext('2d');
// 歌：ice_song.json（詞曲是這個專案自己的）；歌聲 assets/ice/voice.s16 不進 repo
const SONG = songLines(await fetch('ice_song.json').then((r) => r.json()));
function lyrics(t) { const l = SONG.find((q) => t > q.t0 - .5 && t < q.t1 + .35); if (!l) return; ctx.save(); ctx.globalAlpha = smooth(l.t0 - .5, l.t0 - .15, t) * smooth(l.t1 + .35, l.t1 + .05, t); ctx.textAlign = 'left'; ctx.textBaseline = 'alphabetic'; ctx.font = '500 44px "Songti TC","PingFang TC",serif'; const w = 58; let x = W / 2 - l.notes.length * w / 2; ctx.lineJoin = 'round';
  for (const n of l.notes) { const k = clamp((t - n.at) / Math.min(n.dur, .6)); ctx.shadowColor = '#0a2a66'; ctx.shadowBlur = 10; ctx.lineWidth = 5; ctx.strokeStyle = 'rgba(8,28,74,.75)'; ctx.strokeText(n.ch, x, 652); ctx.fillStyle = 'rgba(255,255,255,.82)'; ctx.fillText(n.ch, x, 652); if (k > 0) { ctx.save(); ctx.beginPath(); ctx.rect(x - 4, 590, (w + 4) * k, 90); ctx.clip(); ctx.shadowColor = '#4fc8ff'; ctx.shadowBlur = 18; ctx.fillStyle = '#7fe0ff'; ctx.fillText(n.ch, x, 652); ctx.restore(); } x += w; } ctx.restore(); }
function overlay(t) {
  const v = ctx.createRadialGradient(W / 2, H / 2, 380, W / 2, H / 2, 800); v.addColorStop(0, 'rgba(2,6,24,0)'); v.addColorStop(1, 'rgba(2,6,24,0.45)'); ctx.fillStyle = v; ctx.fillRect(0, 0, W, H);
  const f = t > 54.3 ? smooth(54.3, 55.6, t) * (1 - 0.75 * smooth(56.4, 57.6, t)) : 0;
  if (f > 0) { lg.globalCompositeOperation = 'source-over'; lg.clearRect(0, 0, W, H); lg.drawImage(frost, 0, 0); lg.globalCompositeOperation = 'destination-out'; const r = 760 - 400 * f, m = lg.createRadialGradient(W / 2, H / 2, r * 0.75, W / 2, H / 2, r); m.addColorStop(0, 'rgba(0,0,0,1)'); m.addColorStop(1, 'rgba(0,0,0,0)'); lg.fillStyle = m; lg.fillRect(0, 0, W, H); ctx.drawImage(layer, 0, 0); }
  lyrics(t);
  const title = t > 0.8 && t < 3.5 ? smooth(0.8, 1.5, t) * smooth(3.5, 2.9, t) : t > 57.2 ? smooth(57.2, 58.0, t) * smooth(59.6, 59.1, t) : 0;
  if (title > 0) { ctx.globalAlpha = title; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.shadowColor = '#4fb8ff'; ctx.shadowBlur = 26; ctx.fillStyle = '#eef9ff'; ctx.font = '300 68px "Songti TC","PingFang TC",serif'; const s = '冰 雪 魔 法'; ctx.fillText(s, t < 10 ? 360 : 640, t < 10 ? 230 : 560); ctx.shadowBlur = 0; ctx.globalAlpha = 1; }
  for (const [a, d] of [[T_FLOOR, 0.35], [40.2, 0.6]]) if (t >= a && t < a + d) { ctx.fillStyle = `rgba(225,243,255,${0.4 * (1 - (t - a) / d)})`; ctx.fillRect(0, 0, W, H); }
  const black = Math.max(1 - t / 0.9, (t - 59.0) / 0.9); if (black > 0) { ctx.fillStyle = `rgba(3,8,26,${Math.min(1, black)})`; ctx.fillRect(0, 0, W, H); }
}
const back = (u) => { const s = 1.5, k = u - 1; return 1 + (s + 1) * k * k * k + s * k * k; };
function draw(t) {
  TIME.value = t; [mu.mo.value, mu.mr.value] = mouthAt(SONG, t); applyAt(t); wear(t); cameraAt(t);
  AURORA.value = 0.35 + 0.35 * smooth(13.5, 16, t) + 0.5 * smooth(31, 34, t); FLOOR.value = t < T_FLOOR ? 0 : 9 * (1 - Math.exp(-(t - T_FLOOR) * 0.75)); floor.visible = t > T_FLOOR;
  for (const [o, t0, d, s0] of GROW) { const u = clamp((t - t0) / d); o.visible = u > 0; if (o.isMesh) { const n = o.geometry.index.count; o.geometry.setDrawRange(0, Math.floor(n * ease(u) / 3) * 3); } else { const k = Math.max(0.001, back(u)); o.scale.set(0.4 + 0.6 * k, k * s0, 0.4 + 0.6 * k); } }
  HOT.value = t > T_SPIKE ? 0.5 * Math.exp(-(t - T_SPIKE) * 1.2) : 0; HOT2.value = t > T_HALL ? 0.30 * smooth(T_HALL, T_HALL + 2, t) * smooth(34, 29, t) + 0.10 * smooth(48, 50, t) * smooth(54, 52, t) : 0;
  const p = handAt(R, t), hold = smooth(6.0, 6.8, t) * smooth(7.95, 7.5, t) + smooth(53.0, 53.4, t) * smooth(54.05, 53.9, t); palmFlake.visible = hold > 0; palmFlake.position.set(p.x, p.y + 0.15 + 0.012 * Math.sin(t * 2.6), p.z + 0.02); palmFlake.scale.setScalar(Math.max(0.01, hold * (t > 50 ? 0.5 : 1))); palmFlake.quaternion.copy(camera.quaternion); palmFlake.rotateY(0.9 * Math.sin(t * 1.4)); palmFlake.rotateZ(t * 0.6);
  const lk = smooth(32.4, 33.6, t); lamp.visible = lamp2.visible = lk > 0; lamp.material.opacity = 0.85 * lk; lamp.rotation.y = t * 0.35; lamp2.rotation.y = t * 0.35 + Math.PI / 2; lamp.scale.setScalar(0.2 + 0.8 * lk); lamp2.scale.copy(lamp.scale);
  let li = 1.2 * hold; spell.position.copy(p); for (const [s, t0, t1, rate] of STREAMS) if (t > t0 && t < t1 + 0.4 && rate > 400) { li = 2; spell.position.copy(handAt(s, Math.min(t, t1))); } spell.intensity = li;
  blob.position.set(HIP.x, 0.012, HIP.z); blob.scale.set(1.1, 0.9, 1); particles(t); composer.render(); ctx.drawImage(renderer.domElement, 0, 0, W, H); overlay(t);
}

// ---------------------------------------------------------------- 播放和錄影（同 athlete.js）
let clock0 = 0, playing = false;
function loop() { if (!playing) return; const t = ((performance.now() - clock0) / 1000) % CUT.seconds; CUT.draw(draw, t, ctx); statusEl.textContent = `播放中 ${t.toFixed(1)} 秒`; requestAnimationFrame(loop); }
function play() { clock0 = performance.now(); if (!playing) { playing = true; loop(); } }
const bytes = (url) => { const d = atob(url.split(',')[1]), u = new Uint8Array(d.length); for (let k = 0; k < d.length; k++) u[k] = d.charCodeAt(k); return u; };
const send = (i, run, url) => { const x = new XMLHttpRequest(); x.open('POST', `/frame?i=${i}&run=${encodeURIComponent(run)}`, false); x.send(bytes(url)); };
window.__sync = (a, b, run = WHO + '_ice') => { playing = false; for (let i = a; i < b; i++) { CUT.draw(draw, i / CUT.fps, ctx); send(i, run, out.toDataURL('image/jpeg', 0.93)); } };
function record(i = 0) {
  const n = Math.round(CUT.seconds * CUT.fps); if (i >= n) { statusEl.textContent = `錄完了：${n} 格`; window.__done = true; fetch('/done?run=' + encodeURIComponent(params.get('run') || ''), { method: 'POST' }); return; }
  window.__sync(i, Math.min(n, i + 60), params.get('run') || undefined); statusEl.textContent = `錄影中 ${Math.min(n, i + 60)} / ${n} 格`; setTimeout(() => record(i + 60), 0);
}
document.getElementById('play').onclick = play; document.getElementById('rec').onclick = () => record(0);
window.__sheet = (ts, cols = +(params.get('cols') || 4)) => { playing = false; const c = document.createElement('canvas'), w = cols < 3 ? 900 : 480, h = w * 9 / 16; c.width = cols * w; c.height = Math.ceil(ts.length / cols) * h; const g = c.getContext('2d'); ts.forEach((t, i) => { draw(t); g.drawImage(out, (i % cols) * w, Math.floor(i / cols) * h, w, h); g.fillStyle = '#fff'; g.font = '16px sans-serif'; g.fillText(t, (i % cols) * w + 6, Math.floor(i / cols) * h + 18); }); return c.toDataURL('image/jpeg', 0.9); };
const CUT = await clip('ice');
new GLTFLoader().load(`assets/${WHO}.glb`, (gltf) => {
  avatar = gltf.scene; scene.add(avatar);
  avatar.traverse((o) => { if (o.isSkinnedMesh) { o.frustumCulled = false; o.castShadow = true; o.material = mouthed(frostCloth(o.material)); } if (o.isBone) BONES[o.name] = o; }); lightUp(avatar, { glow: .35, gain: 1.9, rim: 1.1, left: 0x9fd8ff, right: 0xb8a8ff }); avatar.updateMatrixWorld(true);
  for (const [n, b] of Object.entries(BONES)) { REST[n] = b.quaternion.clone(); WORLD[n] = b.getWorldQuaternion(new THREE.Quaternion()); WINV[n] = WORLD[n].clone().invert(); }
  for (const f of FEET) floorRest[f] = BONES[f].getWorldPosition(V3()).y;
  for (const [k, p] of Object.entries(POSE)) { PQ[k] = {}; for (const b of Object.keys(BONES)) PQ[k][b] = quat(p[b]); }
  tiara(); paths(); window.__ready = true; window.__draw = draw; statusEl.textContent = '載入完成';
  if (params.get('sheet')) { send(0, 'sheet', window.__sheet(params.get('sheet').split(',').map(Number))); fetch('/done?run=sheet', { method: 'POST' }); }
  else if (params.get('t')) draw(+params.get('t')); else if (params.get('record') === '1') record(0); else play();
}, undefined, (e) => { statusEl.textContent = '載入失敗（assets/ 裡要有這個 avatar 的 GLB）：' + e; window.__error = String(e); });
