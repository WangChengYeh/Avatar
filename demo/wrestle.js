// 女子摔角 demo：坐滿人的場館、四角的擂台，她和對手（assets/rival.glb，沒有就用她自己）打 30 秒：角力、金臂勾、飛身雙腳踢、抱摔、後翻摔、角柱飛身壓制，數三下贏得腰帶
// 開啟：wrestle.html?avatar=chatgpt      錄影：同 athlete.js；?t=12.5 停在那一秒
import * as THREE from 'three';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { occlusion } from './scan.js';
import { buildArena } from './arena.js';
import { boots, SOLE } from './boots.js';
import { clip, closeUp, PX } from './cut.js';

const W = 1280, H = 720, params = new URLSearchParams(location.search), WHO = params.get('avatar') || 'chatgpt', HERO = 'LUNA', FOE = 'NOVA';
const statusEl = document.getElementById('status'), V = (...a) => new THREE.Vector3(...a), Q = () => new THREE.Quaternion(), clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), mix = (a, b, u) => a + (b - a) * u, rad = THREE.MathUtils.degToRad;
const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true }); renderer.setPixelRatio(1); renderer.setSize(W * PX, H * PX, false); renderer.outputColorSpace = THREE.SRGBColorSpace; renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
const out = document.createElement('canvas'); out.width = W * PX; out.height = H * PX; document.getElementById('stage').appendChild(out); const ctx = out.getContext('2d'); ctx.scale(PX, PX);
const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(36, W / H, .05, 120); scene.background = new THREE.Color(0x05070d);
const composer = new EffectComposer(renderer, new THREE.WebGLRenderTarget(W * PX, H * PX, { type: THREE.HalfFloatType, samples: 4 })); composer.addPass(new RenderPass(scene, camera)); composer.addPass(occlusion(scene, camera, W * PX, H * PX, { radius: .35 })); composer.addPass(new OutputPass());
function tex(w, h, draw) { const c = document.createElement('canvas'); c.width = w; c.height = h; draw(c.getContext('2d'), w, h); const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; return t; }
const std = (o) => new THREE.MeshStandardMaterial({ roughness: .7, ...o });

// ---------------------------------------------------------------- 場館和擂台：墊子的面是 y = 0，場館的地在下面
const R0 = 2.75, POST = 3.0, DOWN = 1.1, hall = new THREE.Group(); hall.position.y = -DOWN; scene.add(hall);
const CROWD = { t: { value: 0 }, cheer: { value: 0 } }; await buildArena(hall, renderer, { canvasTexture: tex, time: CROWD }); scene.environment = hall.environment ?? null; scene.environmentIntensity = hall.environmentIntensity ?? .16;
const floor = new THREE.Mesh(new THREE.CircleGeometry(19, 64).rotateX(-Math.PI / 2), std({ color: 0x0d1220, roughness: .5 })); floor.position.y = -DOWN + .004; floor.receiveShadow = true; scene.add(floor);
scene.add(new THREE.HemisphereLight(0xcfd8ff, 0x3a3048, .8));
const key = new THREE.SpotLight(0xfff4e2, 190, 26, .52, .5, 1.6); key.position.set(-2.5, 9, 6); key.castShadow = true; key.shadow.mapSize.set(2048, 2048); key.shadow.bias = -.0004; key.shadow.radius = 4; scene.add(key, key.target);
for (const [x, z, c] of [[5, -5, 0x7a9bff], [-5, -5, 0xff6aa8]]) { const l = new THREE.SpotLight(c, 170, 20, .6, .6, 1.6); l.position.set(x, 6.5, z); scene.add(l, l.target); }
const canvas = tex(1024, 1024, (g) => { g.fillStyle = '#8f99ad'; g.fillRect(0, 0, 1024, 1024); g.strokeStyle = '#c31f5b'; g.lineWidth = 26; g.strokeRect(36, 36, 952, 952); g.translate(512, 512); g.fillStyle = '#1b2a6b'; g.beginPath(); for (let i = 0; i < 10; i++) { const r = i % 2 ? 120 : 280, a = i * Math.PI / 5 - Math.PI / 2; g.lineTo(r * Math.cos(a), r * Math.sin(a)); } g.fill(); g.fillStyle = '#ffd24a'; g.font = '900 76px "Helvetica Neue", Arial'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText('AWA', 0, 6); });
const matM = new THREE.Mesh(new THREE.BoxGeometry(POST * 2 + .3, .12, POST * 2 + .3), [std({ color: 0x1b2a6b }), std({ color: 0x1b2a6b }), std({ map: canvas, roughness: .85 }), std({ color: 0x111 }), std({ color: 0x1b2a6b }), std({ color: 0x1b2a6b })]); matM.position.y = -.06; matM.receiveShadow = true; scene.add(matM);
const apron = tex(1024, 160, (g) => { const k = g.createLinearGradient(0, 0, 1024, 0); k.addColorStop(0, '#5b1fb0'); k.addColorStop(.5, '#c31f7b'); k.addColorStop(1, '#5b1fb0'); g.fillStyle = k; g.fillRect(0, 0, 1024, 160); g.fillStyle = '#fff'; g.font = 'italic 900 84px "Helvetica Neue", Arial'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText("WOMEN'S CHAMPIONSHIP", 512, 84); });
for (let i = 0; i < 4; i++) { const a = i * Math.PI / 2, m = new THREE.Mesh(new THREE.PlaneGeometry(POST * 2 + .3, DOWN - .1), std({ map: apron })); m.position.set(Math.sin(a) * (POST + .15), -.12 - (DOWN - .1) / 2, Math.cos(a) * (POST + .15)); m.rotation.y = a; scene.add(m); }
const TOP = 1.25, HEIGHTS = [.45, .85, TOP], ROPE = [0xffffff, 0xff4f9a, 0x46b4ff], ropes = [];
for (const [x, z] of [[1, 1], [1, -1], [-1, 1], [-1, -1]]) { const p = new THREE.Mesh(new THREE.CylinderGeometry(.06, .06, 1.5 + DOWN, 20), std({ color: 0x20242e, metalness: .6, roughness: .35 })); p.position.set(x * POST, (1.5 - DOWN) / 2, z * POST); p.castShadow = true; scene.add(p);
  HEIGHTS.forEach((y) => { const b = new THREE.Mesh(new THREE.BoxGeometry(.2, .24, .16), std({ color: x * z > 0 ? 0xd02050 : 0x2050d0 })); b.position.set(x * (POST - .16), y, z * (POST - .16)); b.rotation.y = Math.atan2(x, z); scene.add(b); }); }
for (let s = 0; s < 4; s++) HEIGHTS.forEach((y, k) => { const m = new THREE.Mesh(new THREE.BufferGeometry(), std({ color: ROPE[k], roughness: .5 })); m.castShadow = true; scene.add(m); ropes.push({ m, s, y, was: null }); });
function ropeAt(push) { for (const r of ropes) { const p = r.s === 1 ? push : 0; if (r.was === p) continue; r.was = p; const e = POST - .16, pts = [-1, -.5, 0, .5, 1].map((u) => { const o = e + p * (1 - u * u) * (1 - .25 * Math.abs(r.y - 1)); return [V(u * e, r.y, o), V(o, r.y, u * e), V(u * e, r.y, -o), V(-o, r.y, u * e)][r.s]; }); r.m.geometry.dispose(); r.m.geometry = new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 40, .021, 8); } }

// ---------------------------------------------------------------- 姿勢（寫法同 fighter.js）
const X = [1, 0, 0], Y = [0, 1, 0], Z = [0, 0, 1], L = 'Left', R = 'Right';
const arm = (s, up, fwd, bend, twist = 60) => { const g = s === L ? 1 : -1; return { [s + 'Arm']: [[X, -twist], [Z, g * up], [Y, -g * fwd]], [s + 'ForeArm']: [[Y, -g * bend]] }; };
const leg = (s, fwd, knee, o = {}) => { const g = s === L ? 1 : -1; return { [s + 'UpLeg']: [[X, -fwd], [Z, g * (o.out || 0)]], [s + 'Leg']: [[X, knee]], [s + 'Foot']: [[X, o.foot ?? clamp(fwd - knee, -35, 35)]] }; };
const arms = (...a) => ({ ...arm(L, ...a), ...arm(R, ...a) }), legs = (...a) => ({ ...leg(L, ...a), ...leg(R, ...a) }), STAND = { ...leg(L, 40, 52, { out: 9 }), ...leg(R, -20, 18, { out: 12, foot: -12 }) };
const POSE = {
  hype: { ...legs(2, 4, { out: 10 }), ...arms(98, 12, 8, 40), Spine2: [[X, -8]], open: 1 }, hypeB: { ...legs(2, 4, { out: 11 }), ...arms(8, 10, 118, 0), Spine2: [[X, -6]] },
  ready: { ...STAND, Spine: [[X, 20]], ...arms(-22, 62, 60), Neck: [[X, -12]], open: 1 }, ready2: { ...leg(L, 34, 56, { out: 9 }), ...leg(R, -4, 44, { out: 12, foot: -20 }), Spine: [[X, 22]], ...arms(-14, 66, 66), Neck: [[X, -14]], open: 1 },
  lock: { ...leg(L, 52, 58, { out: 8 }), ...leg(R, -36, 14, { out: 10, foot: -14 }), Hips: [[X, 12]], Spine: [[X, 16]], ...arms(10, 82, 42), Neck: [[X, -10]], open: 1 },
  whip: { ...STAND, Spine: [[X, 8]], Spine1: [[Y, -34]], Spine2: [[Y, -20]], ...arm(R, 0, 100, 8), ...arm(L, -30, -10, 60), open: 1 },
  runL: { Hips: [[X, 12]], ...leg(L, 62, 70), ...leg(R, -30, 40, { foot: 20 }), ...arm(L, -62, -40, 80), ...arm(R, -58, 50, 85), Neck: [[X, -10]] }, runR: { Hips: [[X, 12]], ...leg(R, 62, 70), ...leg(L, -30, 40, { foot: 20 }), ...arm(R, -62, -40, 80), ...arm(L, -58, 50, 85), Neck: [[X, -10]] },
  ropes: { Hips: [[X, -14]], Spine: [[X, -14]], ...leg(L, 34, 26, { out: 8 }), ...leg(R, 12, 22, { out: 10 }), ...arms(-6, -24, 14), open: 1 },
  lariat: { Hips: [[X, 10]], Spine1: [[Y, 22]], ...leg(L, 56, 56, { out: 8 }), ...leg(R, -36, 14, { out: 8, foot: -10 }), ...arm(R, 6, 58, 4), ...arm(L, -50, -20, 60) },
  fly: { Hips: [[X, -55]], Spine: [[X, 16]], ...leg(L, 52, 24), ...leg(R, 34, 34), ...arms(-6, 68, 14), open: 1 }, fall: { Hips: [[X, -84]], ...leg(L, 58, 40), ...leg(R, 40, 50), ...arms(26, 14, 22), open: 1 },
  lie: { Hips: [[X, -89]], ...leg(L, 30, 58, { out: 8, foot: 20 }), ...leg(R, 3, 8, { out: 14, foot: 25 }), ...arm(L, -24, -4, 22, 0), ...arm(R, 14, -4, 36, 0), Neck: [[Y, 26]], open: 1 },
  sit: { Hips: [[X, -44]], Spine: [[X, 34]], ...leg(L, 92, 106, { out: 10, foot: 0 }), ...leg(R, 70, 60, { out: 12, foot: 0 }), ...arms(-50, -40, 10), open: 1 },
  low: { Spine: [[X, 24]], ...leg(L, 92, 122, { out: 14 }), ...leg(R, 70, 122, { out: 16, foot: -30 }), ...arms(-36, 50, 70), Neck: [[X, -18]] },
  dropkick: { Hips: [[X, -82]], Spine: [[X, 16]], ...leg(L, 8, 2, { out: 5, foot: 0 }), ...leg(R, 8, 2, { out: 5, foot: 0 }), ...arms(20, 10, 30), Neck: [[X, 30]] }, tuck: { Hips: [[X, -50]], ...legs(96, 110), ...arms(-20, 40, 60) },
  prone: { Hips: [[X, 86]], ...leg(L, 6, 24, { out: 8 }), ...leg(R, 4, 10, { out: 10 }), ...arms(8, 50, 70), Neck: [[X, -26]], open: 1 },
  daze: { Spine: [[X, 18]], Spine1: [[Y, 8]], ...leg(L, 28, 44, { out: 10 }), ...leg(R, -8, 40, { out: 12, foot: -18 }), ...arm(L, -58, 30, 50), ...arm(R, -64, 18, 40), Neck: [[X, 20]], open: 1 },
  scoop: { Hips: [[X, 10]], Spine: [[X, 30]], ...leg(L, 60, 72, { out: 14 }), ...leg(R, 20, 64, { out: 16, foot: -24 }), ...arms(-46, 62, 50), Neck: [[X, -14]], open: 1 },
  carry: { Hips: [[X, -6]], Spine: [[X, -8]], ...leg(L, 22, 28, { out: 14 }), ...leg(R, -2, 22, { out: 16 }), ...arms(-14, 78, 62), Neck: [[X, 4]], open: 1 }, lifted: { Hips: [[X, -86]], Spine: [[X, 10]], ...leg(L, 34, 46), ...leg(R, 18, 30), ...arm(L, 6, 40, 30), ...arm(R, 20, 30, 30), Neck: [[X, 16]], open: 1 },
  slam: { Hips: [[X, 24]], Spine: [[X, 46]], ...leg(L, 76, 78, { out: 14 }), ...leg(R, 18, 66, { out: 18, foot: -30 }), ...arms(-30, 80, 14), Neck: [[X, -20]], open: 1 },
  pin: { Hips: [[X, 76]], Spine: [[X, 8]], ...leg(L, 14, 60, { out: 14 }), ...leg(R, -2, 10, { out: 12 }), ...arm(L, 6, 64, 50), ...arm(R, -6, 70, 62), Neck: [[X, -34]], open: 1 },
  kickout: { Hips: [[X, -70]], Spine: [[X, 22]], ...leg(L, 80, 60, { out: 8 }), ...leg(R, 60, 40, { out: 8 }), ...arms(10, 74, 16), Neck: [[X, 16]], open: 1 },
  kick: { Hips: [[X, -18], [Y, -20]], Spine1: [[Y, 18]], ...leg(L, 74, 6, { foot: 18 }), ...leg(R, -10, 26, { foot: 0 }), ...arm(L, -35, 10, 60), ...arm(R, -8, -20, 45), Neck: [[X, 16]] },
  bent: { Hips: [[X, 26]], Spine: [[X, 44]], Spine1: [[X, 20]], ...leg(L, 56, 56, { out: 10 }), ...leg(R, 34, 56, { out: 10, foot: -20 }), ...arms(-48, 66, 92) },
  hold: { Hips: [[X, 6]], Spine: [[X, 16]], ...leg(L, 34, 48, { out: 14 }), ...leg(R, 4, 40, { out: 14, foot: -14 }), ...arms(-12, 84, 76), Neck: [[X, 10]] }, arch: { Hips: [[X, -14]], Spine: [[X, -20]], ...legs(8, 22, { out: 14 }), ...arms(64, 60, 60, 30), Neck: [[X, -24]] }, back: { Hips: [[X, -52]], Spine: [[X, -14]], ...legs(10, 40, { out: 12 }), ...arms(84, 40, 40, 30), Neck: [[X, -16]] },
  up1: { Hips: [[X, 110]], ...legs(34, 30), ...arms(-40, 40, 60) }, up2: { Hips: [[X, 178]], ...legs(8, 12), ...arms(-30, 30, 60), Neck: [[X, 20]] }, up3: { Hips: [[X, 226]], ...legs(20, 16), ...arms(0, 30, 40), Neck: [[X, 24]] }, lie2: { Hips: [[X, 271]], ...leg(L, 34, 50, { out: 10 }), ...leg(R, 20, 30, { out: 10 }), ...arms(8, 10, 24, 0), open: 1 },
  crouch: { Spine: [[X, 30]], ...legs(84, 112, { out: 12 }), ...arms(-50, -50, 20), Neck: [[X, -24]] }, splash: { Hips: [[X, 82]], Spine: [[X, -10]], ...legs(-8, 30, { out: 16 }), ...arms(44, 20, 14), Neck: [[X, -30]], open: 1 },
};
for (const p of Object.values(POSE)) for (const [s, g] of [[L, 1], [R, -1]]) {
  const up = p[s + 'Arm'], z = up && up[1] ? g * up[1][1] : 0, share = clamp((z - 25) * .7, 0, 28); if (share > 0) { p[s + 'Shoulder'] = [[Z, g * share]]; up[1] = [Z, g * (z - share)]; }
  for (const f of ['Index', 'Middle', 'Ring', 'Pinky']) for (const k of [1, 2, 3]) p[`${s}Hand${f}${k}`] = [[Z, -g * (p.open ? 10 : [72, 88, 60][k - 1])]]; if (!p.open) { p[s + 'HandThumb1'] = [[Y, -g * 25]]; p[s + 'HandThumb2'] = [[Y, g * 40]]; } }

// ---------------------------------------------------------------- 時間表：a 是她、b 是對手。x、z 在擂台上的位置，yaw 面向（90 是 +x），hip 屁股的高度（離地、躺下才寫）
const KA = [], KB = []; let la = { x: -1.6, z: 0, yaw: 25 }, lb = { x: 1.6, z: 0, yaw: -25 };
const a = (t, p, o = {}) => { la = { ...la, hip: undefined, snap: 0, ...o }; KA.push([t, p, la]); }, b = (t, p, o = {}) => { lb = { ...lb, hip: undefined, snap: 0, ...o }; KB.push([t, p, lb]); };
const run = (f, t0, t1, x0, x1, yaw) => { const n = Math.max(2, Math.round((t1 - t0) / .17)); for (let i = 0; i <= n; i++) f(t0 + (t1 - t0) * i / n, i % 2 ? 'runL' : 'runR', { x: mix(x0, x1, i / n), yaw }); };
const E = { lock: 3.0, rope: 5.15, lariat: 5.95, drop: 9.0, slam: 13.3, pin1: [14.2, 14.9], kick: 17.8, plex: 19.6, splash: 23.4, pin2: [24.1, 24.8, 25.5], bell: 25.7, win: 26.3 };
a(0, 'hype'); b(0, 'hypeB'); a(1.5, 'hype'); b(1.5, 'hypeB'); a(2.1, 'ready', { yaw: 80 }); b(2.1, 'ready', { yaw: -80 }); a(2.6, 'ready2', { x: -.9 }); b(2.6, 'ready2', { x: .9 });
a(E.lock, 'lock', { x: -.36, snap: 1, yaw: 90 }); b(E.lock, 'lock', { x: .36, snap: 1, yaw: -90 }); a(3.5, 'lock', { x: -.16 }); b(3.5, 'lock', { x: .56 }); a(3.9, 'lock', { x: -.46 }); b(3.9, 'lock', { x: .26 }); a(4.2, 'lock', { x: -.3 }); b(4.2, 'lock', { x: .42 });      // 角力
a(4.5, 'whip', { snap: 1, yaw: 70 }); a(5.2, 'ready', { x: -.3, yaw: 90 }); run(b, 4.45, 5.0, .5, 2.4, 90); b(E.rope, 'ropes', { x: 2.66, yaw: -90 }); b(5.28, 'ropes', { x: 2.8 }); run(b, 5.38, E.lariat, 2.3, .42, -90);                                  // 甩向繩子彈回來
a(5.7, 'ready2', { x: -.3 }); a(E.lariat, 'lariat', { snap: 1, x: -.12 }); a(6.2, 'lariat', { x: .1, yaw: 60 }); b(E.lariat + .1, 'fly', { x: .5, hip: .98, snap: 1 }); b(6.25, 'fall', { x: .72, hip: .5 }); b(6.42, 'lie', { x: .85, hip: .11 }); b(7.3, 'lie', { hip: .11 });
a(6.7, 'hype', { yaw: 30, x: -.3 }); a(7.4, 'hype'); a(7.9, 'ready', { yaw: 90 }); b(7.6, 'sit', { hip: .2 }); b(7.95, 'low', { x: 1.0 }); b(8.2, 'ready', { x: 1.25 });
run(b, 8.3, 8.65, 1.25, .95, -90); b(8.75, 'crouch', { x: .9 }); a(8.5, 'ready2'); b(E.drop, 'dropkick', { x: .78, hip: 1.12, snap: 1 }); b(9.14, 'dropkick', { x: .8, hip: 1.02 }); b(9.42, 'fall', { x: .95, hip: .12 }); b(9.6, 'lie', { hip: .11 }); b(10.0, 'sit', { hip: .2 }); b(10.35, 'low'); b(10.7, 'ready', { x: .5 });
a(E.drop, 'ready'); a(9.08, 'fly', { x: -.55, hip: .95, snap: 1 }); a(9.35, 'fall', { x: -1.0, hip: .5 }); a(9.55, 'lie', { x: -1.15, hip: .11 }); a(10.5, 'lie', { hip: .11 }); a(10.9, 'sit', { hip: .2 }); a(11.3, 'low', { x: -1.0 }); a(11.6, 'daze', { x: -.9 });
b(11.4, 'ready2', { x: -.2 }); b(11.8, 'scoop', { x: -.35 }); a(11.95, 'daze'); a(12.45, 'lifted', { x: -.78, yaw: 0, hip: 1.22 }); b(12.45, 'carry', { x: -.36 }); a(12.95, 'lifted', { hip: 1.27 }); b(12.95, 'carry'); b(E.slam, 'slam', { snap: 1 }); a(E.slam, 'lie', { x: -1.0, hip: .11 });                        // 抱摔
a(15.2, 'lie', { hip: .11 }); b(13.6, 'slam'); b(13.95, 'pin', { x: -.5, z: -.42, hip: .30 }); b(15.25, 'pin', { hip: .30 }); a(15.35, 'kickout', { hip: .2, snap: 1 }); b(15.45, 'prone', { x: .1, hip: .5, snap: 1 }); b(15.7, 'prone', { x: .55, hip: .13 });                  // 壓制，數到二，掙脫
a(15.8, 'sit', { hip: .2, yaw: 40 }); a(16.1, 'low', { x: -.95, yaw: 90 }); a(16.45, 'ready', { x: -.9 }); b(16.05, 'low', { x: .8, z: 0 }); b(16.4, 'ready', { x: 1.2 }); run(b, 16.5, 16.95, 1.2, .0, -90); b(17.05, 'lariat', { x: -.3, snap: 1 }); a(16.8, 'ready2'); a(16.98, 'low', { x: -.8, z: .45, snap: 1 }); a(17.2, 'low', { x: -.55 });       // 蹲過去
b(17.3, 'runL', { x: -.95 }); b(17.6, 'ready', { x: -1.15, yaw: 90 }); la.yaw = 90; a(17.5, 'ready', { x: -.3, z: 0, yaw: -90 }); b(E.kick, 'ready'); a(E.kick, 'kick', { snap: 1, x: -.36 }); b(17.9, 'bent', { x: -1.2, snap: 1 }); a(18.05, 'ready', { x: -.55 }); a(18.35, 'hold', { x: -.62 }); b(18.35, 'bent', { x: -1.15, z: -.24 });
a(18.6, 'hold'); b(18.6, 'bent'); a(18.95, 'arch', { x: -.6 }); b(18.82, 'up1', { x: -.95, hip: 1.35 }); b(19.08, 'up2', { x: -.55, hip: 2.02 }); a(19.22, 'arch', { x: -.58 }); b(19.28, 'up2', { x: -.42, hip: 2.0 }); a(19.45, 'back', { x: -.45, hip: .55 }); b(19.45, 'up3', { x: .35, hip: 1.2 }); a(E.plex, 'lie', { x: -.35, hip: .11 }); b(E.plex, 'lie2', { x: 1.3, z: -.3, hip: .11 });   // 後翻摔
a(20.1, 'lie', { hip: .11 }); a(20.45, 'sit', { hip: .2 }); a(20.8, 'low', { yaw: -60 }); a(21.15, 'ready', { yaw: -40 }); b(21.19, 'lie2', { hip: .11 });
// 角柱（切鏡頭：她站在角柱上，對手躺在前面）
const C = POST - .2; la = { x: -C, z: -C, yaw: 45 }; a(21.2, 'crouch', { hip: 1.85 }); a(21.7, 'hype', { hip: TOP + .88 }); a(22.3, 'hype', { hip: TOP + .88 }); a(22.6, 'crouch', { hip: 1.8 }); a(22.8, 'splash', { hip: 2.45, x: -2.2, z: -2.2, snap: 1 }); a(23.1, 'splash', { hip: 1.75, x: -1.35, z: -1.35 }); a(E.splash, 'pin', { hip: .31, x: -.75, z: -.75 });
lb = { x: -.75, z: -.75, yaw: 135 }; b(21.2, 'lie', { hip: .11 }); b(E.splash, 'lie', { hip: .11 }); b(E.splash + .08, 'kickout', { hip: .13, snap: 1 }); b(23.8, 'lie', { hip: .11 }); a(26.1, 'pin', { hip: .31 }); b(26.29, 'lie', { hip: .11 });
la = { x: 0, z: .4, yaw: 0 }; a(E.win, 'hype'); a(31, 'hype'); lb = { x: 1.5, z: -1.3, yaw: 110 }; b(E.win, 'lie', { hip: .11 }); b(31, 'lie', { hip: .11 }); KA.sort((p, q) => p[0] - q[0]); KB.sort((p, q) => p[0] - q[0]);
const HITS = [[E.lariat, 1.3], [E.drop, 1.5], [E.kick, 1]], FALLS = [6.42, 9.55, E.slam, E.plex, E.splash], HARD = [E.slam, E.plex, E.splash];
// 手抓住對方：[從, 到, 誰的, 哪隻手, 抓誰的骨頭]
const HOLDS = [[2.95, 4.35, 'A', 'RightHand', 'LeftArm'], [2.95, 4.35, 'A', 'LeftHand', 'RightArm'], [2.95, 4.35, 'B', 'RightHand', 'LeftArm'], [2.95, 4.35, 'B', 'LeftHand', 'RightArm'], [12.1, 13.25, 'B', 'RightHand', 'Spine1'], [12.1, 13.25, 'B', 'LeftHand', 'LeftUpLeg'], [18.3, 19.4, 'A', 'RightHand', 'Spine2'], [18.3, 19.4, 'A', 'LeftHand', 'Spine'], [14.0, 15.2, 'B', 'LeftHand', 'RightUpLeg'], [23.6, 26.1, 'A', 'LeftHand', 'RightUpLeg']];

// ---------------------------------------------------------------- 兩個人
const FEET = ['LeftFoot', 'RightFoot', 'LeftToeBase', 'RightToeBase'], q1 = Q(), q2 = Q(), v1 = V(); let A_ = null, B_ = null;
const quat = (turns) => { const q = Q(); for (const [x, d] of turns || []) q.premultiply(q1.setFromAxisAngle(v1.set(...x), rad(d))); return q; }, ease = (u) => u * u * (3 - 2 * u), fast = (u) => 1 - (1 - u) ** 3;
// 摔角服：有肩帶的連身短褲、護膝、靴子，只畫在這一頁的材質上（GLB 沒有改）
function suit(m, foe) {
  const n = new THREE.MeshStandardMaterial({ map: m.map, side: m.side, roughness: .7, emissive: 0xffffff, emissiveMap: m.map, emissiveIntensity: .3 }), [main, side, edge] = foe ? ['vec3(.03,.03,.05)', 'vec3(.0,.42,.55)', 'vec3(.75,.8,.85)'] : ['vec3(.30,.03,.42)', 'vec3(.75,.05,.30)', 'vec3(.95,.62,.14)'];
  n.onBeforeCompile = (s) => { s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vR;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvR = position;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vR; float on, skinOn;').replace('#include <color_fragment>', `#include <color_fragment>
      if (vR.y < .405) discard; { float ax = abs(vR.x), y = vR.y, ny = y - 1.33 - .55 * max(ax - .02, 0.), armq = smoothstep(.168, .172, ax) * step(1.1, y), hem = .70, thigh = smoothstep(hem + .002, hem - .002, y) * step(ax, .4), pad = smoothstep(.565, .561, y);
      on = max(smoothstep(.002, -.002, ny) * (1. - armq), smoothstep(1.03, 1.02, y) * step(ax, .4)); vec3 k = ${main}; float sd = smoothstep(.095, .100, ax + .04 * sin(y * 14.)); k = mix(k, ${side}, sd); k = mix(k, ${edge}, smoothstep(.007, .005, abs(ax + .04 * sin(y * 14.) - .097)));
      k = mix(k, ${edge}, max(smoothstep(.008, .006, abs(ny + .008)), smoothstep(.010, .008, abs(y - hem - .008)))); k = mix(k, ${edge}, smoothstep(.020, .018, abs(y - 1.0))); skinOn = thigh * (1. - pad); k = mix(k, vec3(.68, .42, .30), skinOn); k = mix(k, vec3(.02), thigh * pad);
      float wrist = smoothstep(.44, .444, ax) * smoothstep(.53, .526, ax) * step(1.1, y); on = max(on, wrist); k = mix(k, vec3(.85), wrist); skinOn *= on; diffuseColor.rgb = mix(diffuseColor.rgb, k, on); }`)
      .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\nroughnessFactor = mix(roughnessFactor, mix(.62, .66, skinOn), on);')
      .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\n{ float f = smoothstep(1.37, 1.41, vR.y) * (1. - on); diffuseColor.rgb *= 1. - .5 * f; totalEmissiveRadiance *= (1. - on) * (1. + 1.1 * f); totalEmissiveRadiance += diffuseColor.rgb * .22 * skinOn; }'); };
  n.customProgramCacheKey = () => 'wrestle' + foe; return n; }
function actor(root, keys, foe) {
  const c = { root, keys, BONES: {}, REST: {}, WORLD: {}, WINV: {}, PQ: {}, floorRest: {}, HIP: V(), HEAD: V() }; scene.add(root);
  root.traverse((o) => { if (o.isSkinnedMesh) { o.frustumCulled = false; o.castShadow = o.receiveShadow = true; o.material = Array.isArray(o.material) ? o.material.map((m) => suit(m, foe)) : suit(o.material, foe); } if (o.isBone) c.BONES[o.name] = o; }); root.updateMatrixWorld(true);
  for (const [n, x] of Object.entries(c.BONES)) { c.REST[n] = x.quaternion.clone(); c.WORLD[n] = x.getWorldQuaternion(Q()); c.WINV[n] = c.WORLD[n].clone().invert(); }
  for (const f of FEET) c.floorRest[f] = c.BONES[f].getWorldPosition(V()).y + SOLE; for (const [k, p] of Object.entries(POSE)) { c.PQ[k] = {}; for (const x of Object.keys(c.BONES)) c.PQ[k][x] = quat(p[x]); }
  return c; }
function moment(K, t) { let i = 0; while (i < K.length - 2 && t >= K[i + 1][0]) i++; const p = K[i], q = K[i + 1], lin = clamp((t - p[0]) / Math.max(1e-6, q[0] - p[0])); return [p, q, lin, q[2].snap ? fast(lin) : /^run/.test(q[1]) ? lin : ease(lin)]; }
const LAG = (n) => /Head|Neck/.test(n) ? .045 : /Hand/.test(n) ? .03 : /ForeArm/.test(n) ? .02 : 0;
function applyAt(c, t) {
  const [[, , P], [, , N], lin, u] = moment(c.keys, t), w = N.hip || P.hip ? lin : u;
  for (const n of Object.keys(c.BONES)) { const [[, pa], [, pb], , k] = moment(c.keys, t - LAG(n)); q2.copy(c.PQ[pa][n]).slerp(c.PQ[pb][n], k); c.BONES[n].quaternion.copy(c.REST[n]).multiply(q1.copy(c.WINV[n]).multiply(q2).multiply(c.WORLD[n])); }
  c.root.rotation.y = rad(mix(P.yaw, N.yaw, u)); c.root.position.set(0, 0, 0); c.root.updateMatrixWorld(true); let low = Infinity; for (const f of FEET) low = Math.min(low, c.BONES[f].getWorldPosition(v1).y - c.floorRest[f]);
  const h = c.BONES.Hips.getWorldPosition(v1), stand = h.y - low, k = P.hip && N.hip ? (P.hip > N.hip ? lin * lin : 1 - (1 - lin) ** 2) : N.hip && N.hip < stand ? lin * lin : lin;
  c.root.position.set(mix(P.x, N.x, w) - h.x, mix(P.hip ?? stand, N.hip ?? stand, k) - h.y, mix(P.z, N.z, w) - h.z); c.root.updateMatrixWorld(true); c.BONES.Hips.getWorldPosition(c.HIP); c.BONES.Head.getWorldPosition(c.HEAD); c.HEAD.y += .05; }
const spin = (x, q) => { const pq = x.parent.getWorldQuaternion(Q()); x.quaternion.premultiply(pq.clone().invert().multiply(q).multiply(pq)); x.updateMatrixWorld(true); };
const CHAIN = { LeftHand: ['LeftArm', 'LeftForeArm'], RightHand: ['RightArm', 'RightForeArm'] };
function grab(c, limb, goal, w) {
  const U = c.BONES[CHAIN[limb][0]], Lo = c.BONES[CHAIN[limb][1]], T = c.BONES[limb], p = U.getWorldPosition(V()), m = Lo.getWorldPosition(V()), e = T.getWorldPosition(V()), g = e.clone().lerp(goal, w); g.add(p.clone().sub(g).setLength(.07 * w));
  const l1 = p.distanceTo(m), l2 = m.distanceTo(e), d = clamp(p.distanceTo(g), Math.abs(l1 - l2) + .02, l1 + l2 - .004), ang = (x, y, z) => Math.acos(clamp((x * x + y * y - z * z) / (2 * x * y), -1, 1)), was = ang(l1, l2, p.distanceTo(e)), ax = V().crossVectors(m.clone().sub(p), e.clone().sub(m));
  if (ax.lengthSq() < 1e-6) ax.set(0, 1, 0); ax.normalize(); spin(Lo, Q().setFromAxisAngle(ax, was - ang(l1, l2, d))); spin(U, Q().setFromUnitVectors(T.getWorldPosition(V()).sub(p).normalize(), g.sub(p).normalize())); }
const belt = new THREE.Group(); { const gold = std({ color: 0xffc83a, metalness: .85, roughness: .28 }), strap = new THREE.Mesh(new THREE.BoxGeometry(.95, .10, .012), std({ color: 0x141414 })), plate = new THREE.Mesh(new THREE.CylinderGeometry(.13, .13, .03, 40).rotateX(Math.PI / 2), gold), star = new THREE.Mesh(new THREE.CylinderGeometry(.07, .07, .04, 5).rotateX(Math.PI / 2), std({ color: 0xc31f5b, metalness: .4, roughness: .3 })); belt.add(strap, plate, star); for (const s of [-1, 1]) { const k = new THREE.Mesh(new THREE.BoxGeometry(.13, .13, .025), gold); k.position.x = s * .24; belt.add(k); } belt.visible = false; scene.add(belt); }
const bits = new THREE.InstancedMesh(new THREE.PlaneGeometry(.06, .04), new THREE.MeshBasicMaterial({ side: 2 }), 420); { const c = new THREE.Color(); for (let i = 0; i < 420; i++) bits.setColorAt(i, c.setHex([0xffd24a, 0xff4f9a, 0x46b4ff, 0xffffff, 0x7be06a][i % 5])); bits.frustumCulled = false; scene.add(bits); }
const hash = (i) => { const x = Math.sin(i * 127.1) * 43758.5453; return x - Math.floor(x); }, ob = new THREE.Object3D();
function poseAt(t) {
  applyAt(A_, t); applyAt(B_, t); const who = { A: A_, B: B_ };
  for (const [t0, t1, by, limb, bone] of HOLDS) if (t > t0 && t < t1) { const w = ease(clamp(Math.min(t - t0, t1 - t) / .2)); grab(who[by], limb, who[by === 'A' ? 'B' : 'A'].BONES[bone].getWorldPosition(V()), w); }
  ropeAt(t > 5 && t < 5.45 ? Math.round(clamp(B_.HIP.x - 2.5, 0, .4) * 100) / 100 : 0);
  belt.visible = t >= E.win; if (belt.visible) { const p = A_.BONES.LeftHand.getWorldPosition(V()), q = A_.BONES.RightHand.getWorldPosition(V()); belt.position.copy(p).add(q).multiplyScalar(.5); belt.position.y += .12; belt.position.z += .06; belt.scale.setScalar(1); belt.rotation.set(0, A_.root.rotation.y, 0); }
  for (let i = 0; i < 420; i++) { const s = t - E.win - hash(i) * 1.5; ob.position.set((hash(i + 9) - .5) * 9, s < 0 ? -50 : 5.5 - ((s * (.8 + .5 * hash(i + 5))) % 5.4), (hash(i + 3) - .5) * 9); ob.rotation.set(t * 3 + i, t * 2 + i, 0); ob.updateMatrix(); bits.setMatrixAt(i, ob.matrix); } bits.instanceMatrix.needsUpdate = true;
  key.target.position.set((A_.HIP.x + B_.HIP.x) / 2, 0, 0); CROWD.t.value = t; CROWD.cheer.value = Math.max(t > E.bell ? 1 : 0, ...[...FALLS, E.drop].map((x) => t > x ? clamp(1 - (t - x) / 1.6) : 0)); }

// ---------------------------------------------------------------- 鏡頭
const near = (az, d, y, look, fov) => () => { const m = A_.HIP.clone().lerp(B_.HIP, .5), k = rad(az); return { pos: [m.x + d * Math.sin(k), y, m.z + d * Math.cos(k)], look: [m.x, look, m.z], fov }; }, sweep = (a0, a1, dur, ...r) => (s) => near(mix(a0, a1, clamp(s / dur)), ...r)();
const SHOTS = [[0, (s) => ({ pos: [-7 + 1.6 * s, 4.6 - .9 * s, 8.5 - .9 * s], look: [0, .9, 0], fov: 42 })], [1.9, sweep(-20, 10, 2.4, 3.6, 1.25, 1.0, 38)], [4.3, (s) => ({ pos: [.6, 1.6, 5.6], look: [.7, .95, 0], fov: 46 })], [5.35, sweep(-25, -5, 1.1, 4.2, .75, .9, 40)], [6.6, (s) => ({ pos: [A_.HEAD.x + .7, 1.35, A_.HEAD.z + 2.2 - .15 * s], look: [A_.HEAD.x, 1.45, A_.HEAD.z], fov: 36 })], [7.7, sweep(25, 5, 1.9, 3.8, 1.0, .85, 40)], [9.7, sweep(-30, 15, 2.4, 3.6, 1.3, .7, 38)], [12.1, sweep(30, 5, 1.6, 3.3, .7, .95, 42)], [13.7, sweep(-40, -15, 1.8, 2.4, .55, .3, 38)], [15.5, sweep(5, -10, 2.2, 4.0, 1.1, .85, 42)], [18.0, sweep(-30, 5, 2.0, 3.6, .8, 1.05, 46)], [20.0, sweep(20, 10, 1.2, 3.4, .8, .4, 38)], [21.2, (s) => ({ pos: [-.6 - .1 * s, .9, -.6 + .4 * s], look: [-C, 2.0, -C], fov: 52 })], [22.55, (s) => ({ pos: [.9, 1.3, -3.4 + 5.2], look: [-1.5, 1.15, -1.5], fov: 56 })], [E.splash + .3, sweep(60, 25, 2.6, 2.5, .6, .3, 38)], [E.win, (s) => ({ pos: [.9 - .25 * s, 1.0 + .06 * s, 3.4 + .25 * s], look: [0, 1.35, .3], fov: 42 })]];
function cameraAt(t) {
  if (!closeUp(camera, { A: A_.BONES, B: B_.BONES })) { let i = 0; while (i < SHOTS.length - 1 && t >= SHOTS[i + 1][0]) i++; const c = SHOTS[i][1](t - SHOTS[i][0]); camera.position.set(...c.pos); camera.fov = c.fov; camera.updateProjectionMatrix(); camera.lookAt(...c.look); }
  let k = 0; for (const x of FALLS) if (t >= x && t < x + .35) k = Math.max(k, (HARD.includes(x) ? .035 : .018) * (1 - (t - x) / .35)); camera.position.y += k * Math.sin(t * 95); camera.position.x += k * .5 * Math.cos(t * 83); }

// ---------------------------------------------------------------- 字
const F = '"Helvetica Neue", "PingFang TC", sans-serif';
function text(s, x, y, size, fill, al = 'center', k = 1) { ctx.globalAlpha = k; ctx.font = `italic 900 ${size}px ${F}`; ctx.textAlign = al; ctx.textBaseline = 'middle'; ctx.lineJoin = 'round'; ctx.lineWidth = size * .16; ctx.strokeStyle = '#160b22'; ctx.strokeText(s, x, y); ctx.fillStyle = fill; ctx.fillText(s, x, y); ctx.globalAlpha = 1; }
const CALLS = [[3.1, '角力'], [E.lariat, '金臂勾'], [E.drop, '飛身雙腳踢'], [E.slam - .6, '抱摔'], [E.plex - .8, '後翻摔'], [22.7, '飛身壓制']];
function overlay(t) {
  if (t < 1.9) { text('女子摔角冠軍賽', W / 2, 330, 78, '#ffd24a', 'center', clamp(t / .4) * clamp((1.9 - t) / .3)); text(`${HERO}  對  ${FOE}`, W / 2, 415, 42, '#fff', 'center', clamp(t / .6) * clamp((1.9 - t) / .3)); return; }
  if (t < E.win) { for (const [n, x, al, c] of [[HERO, 40, 'left', '#d04bff'], [FOE, W - 40, 'right', '#39d4ff']]) text(n, x, 46, 34, c, al); const m = Math.floor(8 * 60 + t); text(`${Math.floor(m / 60)}:${String(m % 60).padStart(2, '0')}`, W / 2, 46, 30, '#fff'); }
  for (const [x, n] of CALLS) if (t > x && t < x + 1.5) text(n, W / 2, 640, 48, '#fff', 'center', clamp((t - x) / .12) * clamp((x + 1.5 - t) / .3));
  for (const [list, c] of [[E.pin1, '#fff'], [E.pin2, '#ffd24a']]) list.forEach((x, i) => { const u = t - x; if (u >= 0 && u < .62) text(String(i + 1), W / 2, 300, 190 + 90 * Math.max(0, 1 - u / .12), c, 'center', clamp((.62 - u) / .2)); });
  if (t > 15.35 && t < 16.4) text('掙脫！', W / 2, 300, 84, '#ffd24a', 'center', clamp((16.4 - t) / .3));
  if (t > E.win + .3) { text('WINNER', W / 2, 560, 40, '#fff', 'center', clamp((t - E.win - .3) / .3)); text(HERO, W / 2, 628, 92, '#ffd24a', 'center', clamp((t - E.win - .3) / .3)); }
  for (const x of [...HITS.map((h) => h[0]), ...HARD]) { const u = t - x; if (u >= 0 && u < .12) { ctx.fillStyle = `rgba(255,255,255,${.16 * (1 - u / .12)})`; ctx.fillRect(0, 0, W, H); } }
  if (t > 29.4) { ctx.fillStyle = `rgba(0,0,0,${clamp((t - 29.4) / .6)})`; ctx.fillRect(0, 0, W, H); } }
function clearView(t) { const p = camera.position, out = [p.z > 1.6, p.x > 1.6, p.z < -1.6, p.x < -1.6]; for (const r of ropes) r.m.visible = t < 1.9 || !out[r.s]; }      // 擋在鏡頭前面的那一邊繩子不畫
function draw(t) { poseAt(t); cameraAt(t); clearView(t); composer.render(); ctx.drawImage(renderer.domElement, 0, 0, W, H); overlay(t); }

// ---------------------------------------------------------------- 播放和錄影（同 athlete.js）
let clock0 = 0, playing = false; const CUT = await clip('wrestle');
function loop() { if (!playing) return; const t = ((performance.now() - clock0) / 1000) % CUT.seconds; CUT.draw(draw, t, ctx); statusEl.textContent = `播放中 ${t.toFixed(1)} 秒`; requestAnimationFrame(loop); }
function play() { clock0 = performance.now(); if (!playing) { playing = true; loop(); } }
window.__sync = (p, q, run = WHO + '_wrestle') => { playing = false; for (let i = p; i < q; i++) { CUT.draw(draw, i / CUT.fps, ctx); const d = atob(out.toDataURL('image/jpeg', .93).split(',')[1]), u = new Uint8Array(d.length); for (let k = 0; k < d.length; k++) u[k] = d.charCodeAt(k); const x = new XMLHttpRequest(); x.open('POST', `/frame?i=${i}&run=${encodeURIComponent(run)}`, false); x.send(u); } };
function record(i = 0) { const n = Math.round(CUT.seconds * CUT.fps); if (i >= n) { statusEl.textContent = `錄完了：${n} 格`; window.__done = true; fetch('/done?run=' + encodeURIComponent(params.get('run') || ''), { method: 'POST' }); return; } window.__sync(i, Math.min(n, i + 60), params.get('run') || undefined); statusEl.textContent = `錄影中 ${i} / ${n} 格`; setTimeout(() => record(i + 60), 0); }
document.getElementById('play').onclick = play; document.getElementById('rec').onclick = () => record(0);
const load = (f) => new GLTFLoader().loadAsync(f);
Promise.all([load(`assets/${WHO}.glb`), fetch('assets/rival.glb', { method: 'HEAD' }).then((r) => load(r.ok ? 'assets/rival.glb' : `assets/${WHO}.glb`))]).then(([p, q]) => {
  A_ = actor(p.scene, KA, false); B_ = actor(q.scene, KB, true); boots(A_, { color: 0xffffff, trim: 0xe8a92c, sole: 0x3a1048 }); boots(B_, { color: 0x15181f, trim: 0x20c0d8, sole: 0x0a0c10 });
  window.__ready = true; window.__draw = draw; statusEl.textContent = '載入完成'; if (params.get('frames')) return; if (params.get('t')) draw(+params.get('t')); else if (params.get('record') === '1') record(0); else play();
}).catch((e) => { statusEl.textContent = '載入失敗（assets/ 裡要有這個 avatar 的 GLB）：' + e; window.__error = String(e); console.error(e); });
