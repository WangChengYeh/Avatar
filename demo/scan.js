// 場景的細節：Poly Haven 的 CC0 掃描（fetch_scene.py 抓到 assets/scene，不進 repo）、環境光、環境遮蔽、程式長的樹和草。
// 沒有抓掃描的時候照樣能開，材質是單色的。
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RGBELoader } from 'three/addons/loaders/RGBELoader.js';
import { GTAOPass } from 'three/addons/postprocessing/GTAOPass.js';
import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

const AT = 'assets/scene/', tl = new THREE.TextureLoader(), gl = new GLTFLoader(), kept = {};
const quiet = (p) => p.catch(() => null), TEX = {}, MODEL = {};
export const rnd = (seed) => { let s = seed * 9301 + 49297; return () => { s = (s * 16807 + 11) % 2147483647; return s / 2147483647; }; };

// 先抓好：await load({ tex: ['snow_02'], models: ['fern_02'] })
export async function load({ tex = [], models = [] }) {
  const jobs = [];
  for (const n of tex) { TEX[n] ||= {}; for (const k of ['diff', 'nor', 'arm']) jobs.push(quiet(tl.loadAsync(`${AT}tex/${n}_${k}.jpg`)).then((t) => { if (!t) return; t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 8; if (k === 'diff') t.colorSpace = THREE.SRGBColorSpace; TEX[n][k] = t; })); }
  for (const n of models) jobs.push(quiet(gl.loadAsync(`${AT}model/${n}/${n}.gltf`)).then((g) => { if (g) { g.scene.updateMatrixWorld(true); MODEL[n] = g.scene; } }));
  await Promise.all(jobs);
}

// 掃描的材質；rep：貼圖重複幾次 [u, v]
export function mat(name, { rep = [1, 1], color = 0xffffff, plain = 0x777777, normal = 1, ...o } = {}) {
  const t = TEX[name] || {}, r = (x) => { if (!x) return null; const c = x.clone(); c.repeat.set(...rep); c.needsUpdate = true; return c; };
  if (!t.diff) return new THREE.MeshStandardMaterial({ color: plain, roughness: .9, ...o });
  const arm = r(t.arm); return new THREE.MeshStandardMaterial({ color, map: r(t.diff), normalMap: r(t.nor), normalScale: new THREE.Vector2(normal, normal), aoMap: arm, roughnessMap: arm, metalnessMap: arm, roughness: 1, metalness: arm ? 1 : 0, ...o });
}

// 把貼圖照公尺鋪在方塊上（每個面都不拉長）；m：一張貼圖幾公尺
export function boxUV(geo, m = 1) { const g = geo.index ? geo.toNonIndexed() : geo, p = g.attributes.position, n = g.attributes.normal, uv = new Float32Array(p.count * 2);
  for (let i = 0; i < p.count; i++) { const ax = Math.abs(n.getX(i)), ay = Math.abs(n.getY(i)), az = Math.abs(n.getZ(i)); const [u, v] = ay >= ax && ay >= az ? [p.getX(i), p.getZ(i)] : ax >= az ? [p.getZ(i), p.getY(i)] : [p.getX(i), p.getY(i)]; uv[2 * i] = u / m; uv[2 * i + 1] = v / m; }
  g.setAttribute('uv', new THREE.BufferAttribute(uv, 2)); return g; }

// 一個掃描的模型裡每一塊的幾何：放在地上、中心對齊；pick：只要第幾個（一組裡有好幾個的時候）
function parts(name, pick) {
  const root = MODEL[name]; if (!root) return []; let tops = root.children.length === 1 && root.children[0].children.length > 1 && !root.children[0].isMesh ? root.children[0].children : root.children;
  const src = pick == null ? [root] : [tops[pick % tops.length]], got = [], box = new THREE.Box3();
  for (const r of src) r.traverse((m) => { if (m.isMesh) { const g = m.geometry.clone().applyMatrix4(m.matrixWorld); g.computeBoundingBox(); box.union(g.boundingBox); got.push([g, m.material]); } });
  const c = box.getCenter(new THREE.Vector3()); for (const [g] of got) g.translate(-c.x, -box.min.y, -c.z); got.size = box.getSize(new THREE.Vector3()); return got;
}
// 散放：at 是 [x, y, z, 大小, 轉幾度, 斜] 的表。height：把模型縮放到這個高度（公尺）
export function scatter(scene, name, at, { pick = null, height = null, shadow = true, tint = null } = {}) {
  const ps = parts(name, pick), out = []; if (!ps.length || !at.length) return out; const k0 = height ? height / ps.size.y : 1, M = new THREE.Matrix4(), q = new THREE.Quaternion(), p = new THREE.Vector3(), s = new THREE.Vector3();
  for (const [g, m0] of ps) { const m = m0.clone(); if (m.transparent) { m.transparent = false; m.alphaTest = .4; m.depthWrite = true; } if (tint) m.color.multiply(new THREE.Color(tint)); const im = new THREE.InstancedMesh(g, m, at.length);
    at.forEach(([x, y, z, k = 1, turn = 0, lean = 0], i) => im.setMatrixAt(i, M.compose(p.set(x, y, z), q.setFromEuler(new THREE.Euler(lean, turn, lean * .6)), s.setScalar(k * k0)))); im.castShadow = shadow; im.receiveShadow = true; scene.add(im); out.push(im); }
  return out;
}
export const put = (scene, name, x, y, z, o = {}) => scatter(scene, name, [[x, y, z, o.k ?? 1, o.turn ?? 0, 0]], o);
export const has = (name) => !!MODEL[name];

// 天空的光（反射和環境光），不當背景
export async function light(renderer, scene, sky, strength = .5) { const t = await quiet(new RGBELoader().loadAsync(`${AT}sky/${sky}.hdr`)); if (!t) return; t.mapping = THREE.EquirectangularReflectionMapping; const g = new THREE.PMREMGenerator(renderer); scene.environment = g.fromEquirectangular(t).texture; scene.environmentIntensity = strength; g.dispose(); return t; }

// 環境遮蔽：東西和地面、東西和東西貼近的地方變暗
// 光暈之前：把算壞的像素（NaN、無限大）清成黑點；不清的話光暈會把一點糊成一大塊黑，一閃一閃
export const clean = () => new ShaderPass({ uniforms: { tDiffuse: { value: null } }, vertexShader: 'varying vec2 u; void main() { u = uv; gl_Position = vec4(position.xy, 0., 1.); }', fragmentShader: 'uniform sampler2D tDiffuse; varying vec2 u; void main() { vec4 c = texture2D(tDiffuse, u); if (any(isnan(c)) || any(isinf(c))) c = vec4(0., 0., 0., 1.); gl_FragColor = clamp(c, 0., 200.); }' });
export function occlusion(scene, camera, W, H, { radius = .5, strength = 1 } = {}) { const p = new GTAOPass(scene, camera, W, H); p.output = GTAOPass.OUTPUT.Default; p.blendIntensity = strength; let sky; const back = p.restoreVisibility.bind(p); p.restoreVisibility = () => { scene.background = sky; back(); }; p.overrideVisibility = function () { sky = scene.background; scene.background = null; scene.traverse((o) => { this._visibilityCache.set(o, o.visible); const m = o.material; if (o.isPoints || o.isLine || o.isSprite || o.userData.noAO || (m && !Array.isArray(m) && (m.transparent || m.alphaTest > 0 || m.blending === THREE.AdditiveBlending))) o.visible = false; }); }; p.updateGtaoMaterial({ radius, distanceExponent: 1.4, thickness: 1, scale: 1, samples: 12, distanceFallOff: 1, screenSpaceRadius: false }); p.updatePdMaterial({ lumaPhi: 10, depthPhi: 2, normalPhi: 3, radius: 6, rings: 2, samples: 12 }); return p; }

// 起伏的雜訊
const n2 = (x, y) => { const f = (i, j) => { const s = Math.sin(i * 127.1 + j * 311.7) * 43758.5453; return s - Math.floor(s); }, i = Math.floor(x), j = Math.floor(y), u = x - i, v = y - j, a = u * u * (3 - 2 * u), b = v * v * (3 - 2 * v); return (f(i, j) * (1 - a) + f(i + 1, j) * a) * (1 - b) + (f(i, j + 1) * (1 - a) + f(i + 1, j + 1) * a) * b; };
export const fbm = (x, y, oct = 4) => { let s = 0, a = .5; for (let i = 0; i < oct; i++) { s += a * n2(x, y); x = x * 2.03 + 17; y = y * 2.03 + 5; a *= .5; } return s; };

// 一片葉子的圖（一叢），透明底。kind：leaf 闊葉、pine 針葉、palm 羽狀
function leafTex(kind, hue) { const key = kind + hue; if (kept[key]) return kept[key]; const c = document.createElement('canvas'); c.width = c.height = 512; const g = c.getContext('2d'), r = rnd(7); g.clearRect(0, 0, 512, 512); g.translate(256, 500); g.lineCap = 'round';
  const leaf = (x, y, a, l, w) => { g.save(); g.translate(x, y); g.rotate(a); const li = 24 + 22 * r(); const gr = g.createLinearGradient(-w, 0, w, 0); gr.addColorStop(0, `hsl(${hue + 14 * r()},45%,${li}%)`); gr.addColorStop(.5, `hsl(${hue},48%,${li + 7}%)`); gr.addColorStop(1, `hsl(${hue + 8},45%,${li - 5}%)`); g.fillStyle = gr; g.beginPath(); g.moveTo(0, 0); g.bezierCurveTo(w, -l * .3, w * .8, -l * .75, 0, -l); g.bezierCurveTo(-w * .8, -l * .75, -w, -l * .3, 0, 0); g.fill(); g.strokeStyle = `hsla(${hue},40%,${li + 22}%,.7)`; g.lineWidth = 1.5; g.beginPath(); g.moveTo(0, 0); g.lineTo(0, -l * .95); for (let k = 1; k < 6; k++) { g.moveTo(0, -l * k * .15); g.lineTo(w * .5, -l * (k * .15 + .1)); g.moveTo(0, -l * k * .15); g.lineTo(-w * .5, -l * (k * .15 + .1)); } g.stroke(); g.restore(); };
  if (kind === 'snow') { for (let b = 0; b < 7; b++) { const a = (b - 3) * .3, L = 440 - 45 * Math.abs(b - 3); g.save(); g.rotate(a); for (let y = 40; y < L; y += 9) { g.fillStyle = `hsl(212,40%,${82 + 14 * r()}%)`; g.beginPath(); g.ellipse((r() - .5) * 26, -y, 13 + 15 * r(), 9 + 8 * r(), r(), 0, 7); g.fill(); } g.restore(); } }
  else if (kind === 'pine') { for (let b = 0; b < 7; b++) { const a = (b - 3) * .3, L = 440 - 45 * Math.abs(b - 3); g.save(); g.rotate(a); g.strokeStyle = 'hsl(28,25%,20%)'; g.lineWidth = 5; g.beginPath(); g.moveTo(0, 0); g.lineTo(0, -L); g.stroke(); for (let y = 20; y < L; y += 4) for (const s of [-1, 1]) { g.strokeStyle = `hsl(${hue + 20 * r()},${30 + 15 * r()}%,${16 + 18 * r()}%)`; g.lineWidth = 2.2; g.beginPath(); g.moveTo(0, -y); g.lineTo(s * (26 + 14 * r()), -y - 22 - 8 * r()); g.stroke(); } g.restore(); } }
  else { g.strokeStyle = 'hsl(30,25%,18%)'; for (let b = 0; b < 9; b++) { const a = (b - 4) * .27, L = 300 + 130 * r(); g.lineWidth = 4; g.beginPath(); g.moveTo(0, 0); g.lineTo(Math.sin(a) * L, -Math.cos(a) * L); g.stroke(); for (let k = 0; k < 11; k++) { const u = .25 + .75 * k / 10; leaf(Math.sin(a) * L * u, -Math.cos(a) * L * u, a + (k % 2 ? 1 : -1) * (.5 + .5 * r()), 58 + 34 * r(), 15 + 8 * r()); } } }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; t.generateMipmaps = true; return kept[key] = t; }

const stick = (a, b, ra, rb, seg = 7) => { const d = new THREE.Vector3().subVectors(b, a), L = d.length(), g = new THREE.CylinderGeometry(rb, ra, L, seg, 3, true); const p = g.attributes.position; for (let i = 0; i < p.count; i++) { const k = 1 + .13 * Math.sin(p.getY(i) * 9 + i * 2.4) + .08 * Math.cos(i * 5.1); p.setX(i, p.getX(i) * k); p.setZ(i, p.getZ(i) * k); } const uv = g.attributes.uv; for (let i = 0; i < uv.count; i++) uv.setXY(i, uv.getX(i) * 2, uv.getY(i) * Math.max(1, L * .8)); g.translate(0, L / 2, 0); g.applyQuaternion(new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), d.normalize())); g.translate(a.x, a.y, a.z); g.computeVertexNormals(); return g; };
// 長一棵闊葉樹：{ wood, leaves }，高約 h 公尺
export function growTree(seed, { h = 8, girth = .38, crown = .45, cards = 420, size = 1.1, depth = 4 } = {}) { const r = rnd(seed), wood = [], tips = [], V = (x, y, z) => new THREE.Vector3(x, y, z);
  const go = (a, dir, len, rad, d) => { let p = a.clone(), dd = dir.clone(); const steps = d === depth ? 7 : 3; for (let i = 0; i < steps; i++) { const nx = p.clone().addScaledVector(dd, len / steps), k = rad * (1 - .55 * i / steps), k2 = rad * (1 - .55 * (i + 1) / steps); wood.push(stick(p, nx, i === 0 && d === depth ? k * 1.6 : k, k2, d > 2 ? 11 : 6)); p = nx; dd.add(V((r() - .5) * .28, .05, (r() - .5) * .28)).normalize(); if (d > 0 && (d < depth || i / steps > crown - .1)) { const a2 = r() * 6.283, out = V(Math.cos(a2), .25 + .5 * r(), Math.sin(a2)); go(p, dd.clone().multiplyScalar(.45).add(out).normalize(), len * (d === depth ? .42 : .62) * (.8 + .4 * r()), k2 * .62, d - 1); } } if (d <= 2) tips.push(p); };
  go(V(0, 0, 0), V(0, 1, 0), h * .72, girth, depth);
  for (let k = 0; k < 6; k++) { const a = k / 6 * 6.283 + r(); wood.push(stick(V(0, girth * 1.5, 0), V(Math.cos(a) * girth * 3.4, -.12, Math.sin(a) * girth * 3.4), girth * .75, girth * .12, 8)); }
  const mid = V(0, h * .72, 0), geos = [], q = new THREE.Quaternion(); for (let i = 0; i < cards; i++) { const t = tips[Math.floor(r() * tips.length)], g = new THREE.PlaneGeometry(size, size).translate(0, size * .38, 0); q.setFromEuler(new THREE.Euler((r() - .3) * 2.2, r() * 6.283, (r() - .5) * 1.6)); g.applyQuaternion(q); const k = .7 + .6 * r(); g.scale(k, k, k); g.translate(t.x + (r() - .5) * .7, t.y + (r() - .5) * .5, t.z + (r() - .5) * .7); const p = g.attributes.position, n = g.attributes.normal, v = V(); for (let j = 0; j < p.count; j++) { v.set(p.getX(j), p.getY(j), p.getZ(j)).sub(mid).normalize(); v.y += .35; v.normalize(); n.setXYZ(j, v.x, v.y, v.z); } geos.push(g); }
  return { wood: mergeGeometries(wood), leaves: mergeGeometries(geos) }; }
// 針葉樹：一層一層的枝
export function growPine(seed, { h = 9, girth = .22, snow = 0 } = {}) { const r = rnd(seed), wood = [stick(new THREE.Vector3(), new THREE.Vector3(0, h, 0), girth, .02, 10)], geos = [], snows = []; for (let y = h * .12; y < h; y += h * .028) { const L = (1 - y / h) * h * .30 + .18, m = Math.max(5, Math.round(L * 5)); for (let k = 0; k < m; k++) { const a = k / m * 6.283 + y * 7 + r() * .4, l = L * (.8 + .4 * r()), droop = -.25 - .25 * r() + .5 * (y / h); for (const roll of [0, 1.1]) { const g = new THREE.PlaneGeometry(l * .72, l, 1, 4).translate(0, l / 2, 0), p = g.attributes.position; for (let j = 0; j < p.count; j++) p.setZ(j, -.12 * l * (p.getY(j) / l) ** 2); g.rotateY(roll); g.rotateX(Math.PI / 2 - droop); g.rotateY(a); g.translate(0, y, 0); const n = g.attributes.normal, v = new THREE.Vector3(); for (let j = 0; j < p.count; j++) { v.set(p.getX(j), L * .5, p.getZ(j)).normalize(); n.setXYZ(j, v.x, v.y, v.z); } geos.push(g); if (snow && roll === 0 && r() < snow) { const s = g.clone(); s.translate(0, .03, 0); snows.push(s); } } } } return { wood: mergeGeometries(wood), leaves: mergeGeometries(geos), snow: snows.length ? mergeGeometries(snows) : null }; }
export const leafMat = (kind, hue, o = {}) => { const m = new THREE.MeshStandardMaterial({ map: leafTex(kind, hue), alphaTest: .45, side: THREE.DoubleSide, roughness: .85, ...o }); m.onBeforeCompile = (s) => { s.fragmentShader = s.fragmentShader.replace('#include <normal_fragment_begin>', '#include <normal_fragment_begin>\nnormal = normalize(vNormal);'); }; return m; };   // 葉子兩面用同一個法線，不會一片黑一片亮
// 種樹：trees 是 growTree／growPine 的結果，at 同 scatter
export function plant(scene, trees, at, wood, leaves, { colour = null, snowMat = null } = {}) { const M = new THREE.Matrix4(), q = new THREE.Quaternion(), p = new THREE.Vector3(), s = new THREE.Vector3(), e = new THREE.Euler(); trees.forEach((t, k) => { const mine = at.filter((_, i) => i % trees.length === k); if (!mine.length) return; for (const [g, m] of [[t.wood, wood], [t.leaves, leaves], [t.snow, snowMat]]) { if (!g || !m) continue; const im = new THREE.InstancedMesh(g, m, mine.length); mine.forEach(([x, y, z, kk = 1, turn = 0], i) => { im.setMatrixAt(i, M.compose(p.set(x, y, z), q.setFromEuler(e.set(0, turn, 0)), s.setScalar(kk))); if (colour && g === t.leaves) im.setColorAt(i, colour(i)); }); im.castShadow = true; im.receiveShadow = true; scene.add(im); } }); }
// 草：一叢七片彎的葉子
export function tuft(seed, h = .3, blades = 9) { const r = rnd(seed), gs = []; for (let b = 0; b < blades; b++) { const g = new THREE.PlaneGeometry(.014 + .008 * r(), h * (.6 + .6 * r()), 1, 5), p = g.attributes.position, H0 = g.parameters.height, bend = .25 + .5 * r(); g.translate(0, H0 / 2, 0); const col = new Float32Array(p.count * 3); for (let i = 0; i < p.count; i++) { const u = p.getY(i) / H0; p.setX(i, p.getX(i) * (1 - u * .95)); p.setZ(i, bend * H0 * u * u); p.setY(i, p.getY(i) * (1 - .25 * u * bend)); col.fill(.35 + .75 * u, i * 3, i * 3 + 3); } g.setAttribute('color', new THREE.BufferAttribute(col, 3)); g.rotateY(r() * 6.283); g.translate((r() - .5) * .09, 0, (r() - .5) * .09); const n = g.attributes.normal; for (let i = 0; i < n.count; i++) n.setXYZ(i, 0, 1, 0); gs.push(g); } return mergeGeometries(gs); }
export function grass(scene, at, { h = .3, color = 0x4c7a34, vary = .12, seed = 3 } = {}) { const im = new THREE.InstancedMesh(tuft(seed, h), new THREE.MeshStandardMaterial({ color: 0xffffff, vertexColors: true, side: THREE.DoubleSide, roughness: .8 }), at.length), M = new THREE.Matrix4(), q = new THREE.Quaternion(), p = new THREE.Vector3(), s = new THREE.Vector3(), c = new THREE.Color(), up = new THREE.Vector3(0, 1, 0), r = rnd(seed + 5); at.forEach(([x, y, z, k = 1], i) => { im.setMatrixAt(i, M.compose(p.set(x, y, z), q.setFromAxisAngle(up, r() * 6.283), s.setScalar(k))); c.set(color).offsetHSL((r() - .5) * vary, 0, (r() - .5) * vary); im.setColorAt(i, c); }); im.receiveShadow = true; scene.add(im); return im; }
// 不用 composer 的頁面（畫面已經調過色）：先照常畫到螢幕，再把環境遮蔽疊上去
export function occludeScreen(renderer, scene, camera, W, H, o) { const p = occlusion(scene, camera, W, H, o), t = new THREE.FramebufferTexture(W, H); p.renderToScreen = true; return () => { renderer.copyFramebufferToTexture(t); p.render(renderer, null, { texture: t }); }; }
