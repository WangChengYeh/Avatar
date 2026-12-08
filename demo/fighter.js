// 格鬥 demo：老街的夜市，rigged GLB 用自己的骨架打 30 秒的中國功夫腿法（連環踢、氣功、倒立迴旋踢、踩頭、昇天踢），對手是另一個 avatar（assets/rival.glb；沒有就用她自己），穿黑紅的戰鬥服，被打會後仰、彎腰、倒地，也會還手。
// 開啟：fighter.html?avatar=gemini|chatgpt      錄影：同 athlete.js；?t=12.5 停在那一秒
import * as THREE from 'three';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { mat, occlusion } from './scan.js';
import { buildStreet } from './street.js';
import { FACES, faceUniforms, faced } from './face.js';
import { tails } from './tails.js';
import { boots, SOLE } from './boots.js';
import { spacing } from './contact.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

const W = 1280, H = 720, PX = 1.5, FPS = 60, SECONDS = 30;
const params = new URLSearchParams(location.search), WHO = params.get('avatar') || 'gemini';
const HERO = 'LUNA', FOE = 'NOVA';
const statusEl = document.getElementById('status');
const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(1); renderer.setSize(W * PX, H * PX, false); renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
const out = document.createElement('canvas'); out.width = W * PX; out.height = H * PX; document.getElementById('stage').appendChild(out);
const ctx = out.getContext('2d'); ctx.scale(PX, PX);      // 字照 1280×720 排，畫成 1920×1080
const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(30, W / H, 0.1, 120);
const composer = new EffectComposer(renderer, new THREE.WebGLRenderTarget(W * PX, H * PX, { type: THREE.HalfFloatType, samples: 4 })); composer.addPass(new RenderPass(scene, camera)); composer.addPass(occlusion(scene, camera, W * PX, H * PX, { radius: .4 })); composer.addPass(new OutputPass());
function rnd(seed) { let s = seed >>> 0; return () => { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; }; }
function tex(w, h, draw) { const c = document.createElement('canvas'); c.width = w; c.height = h; draw(c.getContext('2d'), w, h); const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; return t; }
const std = (o) => new THREE.MeshStandardMaterial({ roughness: 0.85, ...o }), glow = (o) => new THREE.MeshBasicMaterial({ toneMapped: false, ...o });
function box(w, h, d, m, x, y, z, to = scene) { const b = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), m); b.position.set(x, y, z); b.castShadow = b.receiveShadow = true; to.add(b); return b; }

// ---------------------------------------------------------------- 老街
scene.background = tex(16, 512, (g, w, h) => { const k = g.createLinearGradient(0, 0, 0, h); k.addColorStop(0, '#0b1030'); k.addColorStop(0.55, '#3a2a62'); k.addColorStop(1, '#c4566a'); g.fillStyle = k; g.fillRect(0, 0, w, h); });
scene.add(new THREE.HemisphereLight(0x9fb4d8, 0x4a3630, 0.9));
const key = new THREE.DirectionalLight(0xffe8cc, 3.8); key.position.set(-3, 7, 6); key.castShadow = true; key.shadow.mapSize.set(2048, 2048);
Object.assign(key.shadow.camera, { left: -6, right: 6, top: 6, bottom: -6, near: 1, far: 22 }); key.shadow.bias = -0.0005; key.shadow.radius = 5; scene.add(key);
const moon = new THREE.Mesh(new THREE.CircleGeometry(2.2, 48), glow({ color: 0xfff3d0, fog: false })); moon.position.set(8, 13, -34); scene.add(moon);
const rimL = new THREE.PointLight(0xff8a44, 26, 6, 1.6), rimR = new THREE.PointLight(0x6a96ff, 26, 6, 1.6), flash = new THREE.PointLight(0xffd080, 0, 3, 1.5); scene.add(rimL, rimR, flash);      // 燈籠的逆光、月光，跟著兩個人；打中時亮一下
const street = new THREE.Group(); scene.add(street); const lanterns = await buildStreet(street, renderer, { tex, glow }); scene.environment = street.environment ?? null; scene.environmentIntensity = street.environmentIntensity ?? 1;
for (const [x, turn] of [[-5.5, Math.PI / 2], [7.5, -Math.PI / 2]]) { const end = street.clone(true), lamps = []; end.traverse((o) => { if (o.isLight) lamps.push(o); if (o.isMesh) o.castShadow = false; }); lamps.forEach((o) => o.removeFromParent()); end.position.set(x, -0.02, -1); end.rotation.y = turn; scene.add(end); }      // 街的兩頭也有房子：斜著拍不會看到空地

scene.fog = new THREE.Fog(0x0c1226, 4.2, 15); scene.traverse((o) => { if (!o.material) return; for (const m of [o.material].flat()) { if (m.dimmed) continue; m.dimmed = true; if (o.isSprite) { m.fog = false; m.opacity *= 0.3; } else if (m.isMeshBasicMaterial && o !== moon) m.color.multiplyScalar(0.55); } });      // 背景退後：藍黑的霧、燈籠暗一點，兩個人才突出

// ---------------------------------------------------------------- 姿勢（寫法同 athlete.js：x 她的左手邊、y 上、z 前；角度是骨頭在 T 字站姿的軸上轉的）
const X = [1, 0, 0], Y = [0, 1, 0], Z = [0, 0, 1];
const arm = (s, up, fwd, bend, twist = 60) => { const g = s === 'Left' ? 1 : -1; return { [s + 'Arm']: [[X, -twist], [Z, g * up], [Y, -g * fwd]], [s + 'ForeArm']: [[Y, -g * bend]] }; };   // up 抬高、fwd 往前、bend 手肘
const leg = (s, fwd, knee, o = {}) => { const g = s === 'Left' ? 1 : -1; return { [s + 'UpLeg']: [[X, -fwd], [Z, g * (o.out || 0)], [Y, g * (o.turn || 0)]], [s + 'Leg']: [[X, knee]], [s + 'Foot']: [[X, o.foot ?? Math.max(-35, Math.min(35, fwd - knee - (o.lean || 0)))]] }; };
const L = 'Left', R = 'Right';
const STAND = { ...leg(L, 46, 60, { out: 7 }), ...leg(R, -26, 14, { out: 10, foot: -12 }) };
const GUARD = { ...STAND, Spine: [[X, 6]], Spine1: [[Y, 12]], ...arm(L, -28, 72, 55), ...arm(R, -52, 48, 105), Neck: [[Y, -10]] };
const POSE = {
  rest: { ...arm(L, -76, 4, 8, 0), ...arm(R, -76, 4, 8, 0), open: 1 },
  bow: { ...arm(L, -22, 80, 82), ...arm(R, -22, 80, 82), Spine: [[X, 14]], Neck: [[X, 10]] },
  guard: GUARD, guard2: { ...GUARD, ...leg(L, 42, 60, { out: 6 }), ...leg(R, -8, 46, { out: 8, foot: -20 }), ...arm(L, -20, 74, 62), ...arm(R, -48, 50, 112) },
  walk: { ...GUARD, ...leg(L, 18, 20, { out: 4 }), ...leg(R, 14, 34, { out: 4 }) },
  jab: { ...STAND, Spine: [[X, 8]], Spine1: [[Y, -14]], Spine2: [[Y, -14]], ...arm(L, 4, 84, 4), ...arm(R, -55, 40, 115), Neck: [[Y, 20]] },
  cross: { ...STAND, Spine: [[X, 10]], Spine1: [[Y, 22]], Spine2: [[Y, 22]], ...arm(R, 5, 100, 4), ...arm(L, -50, 45, 110), Neck: [[Y, -34]] },
  chamber: { Hips: [[X, -20]], Spine: [[X, -2]], ...leg(L, 82, 110), ...leg(R, -20, 12, { foot: 6 }), ...arm(L, -33, 14, 66), ...arm(R, -10, -16, 50), Neck: [[X, 15]] },
  kickMid: { Hips: [[X, -18], [Y, -26]], Spine: [[X, 4]], Spine1: [[Y, 22]], ...leg(L, 74, 3, { foot: 18 }), ...leg(R, -10, 30, { foot: 0 }), ...arm(L, -35, 10, 60), ...arm(R, -8, -20, 45), Neck: [[X, 18]] },
  kickLow: { Hips: [[X, -4], [Y, -20]], Spine: [[X, 16]], Spine1: [[Y, 26]], ...leg(L, 44, 6, { foot: 18 }), ...leg(R, 14, 44, { foot: -20 }), ...arm(L, -30, 20, 70), ...arm(R, -10, -15, 50), Neck: [[X, 10]] },
  kickHigh: { Hips: [[X, -30], [Y, -34]], Spine: [[X, -4]], Spine1: [[Y, 18]], ...leg(L, 88, 2, { foot: 20 }), ...leg(R, -34, 6, { foot: 0 }), ...arm(L, -45, 0, 40), ...arm(R, -10, -25, 35), Neck: [[X, 26]] },
  axe: { Hips: [[X, -24]], ...leg(L, 122, 0, { foot: 20 }), ...leg(R, -24, 4, { foot: 0 }), ...arm(L, -40, 0, 30), ...arm(R, 10, -10, 20), Neck: [[X, 18]] },
  sweep: { Hips: [[X, 10]], Spine: [[X, 25]], ...leg(R, 96, 138, { foot: 30 }), ...leg(L, 74, 6, { out: 22, foot: -10 }), ...arm(R, -60, 40, 20), ...arm(L, -10, 30, 60), Neck: [[X, -20]] },
  low: { Spine: [[X, 22]], ...leg(L, 92, 122, { out: 12 }), ...leg(R, 70, 122, { out: 14, foot: -30 }), ...arm(L, -30, 60, 70), ...arm(R, -45, 40, 100), Neck: [[X, -16]] },
  charge: { Spine: [[X, 8]], Spine1: [[Y, -26]], Spine2: [[Y, -18]], ...leg(L, 28, 52, { out: 10 }), ...leg(R, 4, 50, { out: 12, foot: -30 }), ...arm(R, -48, -20, 95), ...arm(L, -42, 96, 95), Neck: [[Y, 34]], open: 1 },
  palm: { Spine: [[X, 12]], ...leg(L, 56, 72, { out: 6 }), ...leg(R, -34, 18, { out: 6, foot: -10 }), ...arm(L, 2, 84, 8), ...arm(R, 2, 84, 8), LeftHand: [[Z, 62]], RightHand: [[Z, -62]], Neck: [[X, -8]], open: 1 },
  jump: { ...leg(L, 58, 92), ...leg(R, 30, 78), ...arm(L, 20, 30, 50), ...arm(R, 20, 30, 50) },
  flip1: { Hips: [[X, 90]], ...leg(L, 50, 60), ...leg(R, 50, 60), ...arm(L, 50, 20, 20), ...arm(R, 50, 20, 20) },
  bird: { Hips: [[X, 179]], LeftUpLeg: [[Z, 84]], RightUpLeg: [[Z, -84]], LeftFoot: [[X, 30]], RightFoot: [[X, 30]], ...arm(L, 25, 10, 25), ...arm(R, 25, 10, 25), Neck: [[X, -15]], open: 1 },
  flip2: { Hips: [[X, -90]], ...leg(L, 70, 80), ...leg(R, 60, 80), ...arm(L, 30, 30, 40), ...arm(R, 30, 30, 40) },
  stompUp: { ...leg(L, 104, 120), ...leg(R, 12, 24, { foot: 25 }), ...arm(L, 25, 20, 30), ...arm(R, 25, 20, 30), Neck: [[X, 18]] },
  stomp: { Spine: [[X, 8]], ...leg(L, 36, 40, { foot: 12 }), ...leg(R, 40, 110), ...arm(L, 40, 10, 20), ...arm(R, 40, 10, 20), Neck: [[X, 24]] },
  rise1: { Hips: [[X, -38]], ...leg(L, 84, 4, { foot: 20 }), ...leg(R, 20, 80), ...arm(L, -30, 0, 40), ...arm(R, -20, 0, 40), Neck: [[X, 24]] },
  rise2: { Hips: [[X, -44]], ...leg(R, 80, 4, { foot: 20 }), ...leg(L, 20, 80), ...arm(L, -30, 0, 40), ...arm(R, -20, 0, 40), Neck: [[X, 24]] },
  dash: { Hips: [[X, 22]], Spine: [[X, 14]], ...leg(L, 74, 62), ...leg(R, -44, 24, { foot: 20 }), ...arm(L, -50, -50, 30), ...arm(R, -50, -50, 30), Neck: [[X, -26]] },
  side: { Hips: [[Z, 34]], Spine: [[Z, 6]], ...leg(L, 6, 3, { out: 54, foot: 0 }), ...leg(R, 0, 8, { out: 34, foot: 0 }), ...arm(L, -38, 20, 60), ...arm(R, -48, 40, 95), Neck: [[Z, -22], [Y, 60]] },
  sideCh: { Hips: [[Z, 20]], ...leg(L, 62, 118, { out: 38 }), ...leg(R, 4, 18, { out: 20 }), ...arm(L, -40, 50, 80), ...arm(R, -48, 50, 105), Neck: [[Z, -12], [Y, 50]] },
  block: { ...STAND, Spine: [[X, 12]], ...arm(L, -6, 82, 112), ...arm(R, -8, 80, 116), Neck: [[X, 12]] },
  hurtHi: { Hips: [[X, -8]], Spine: [[X, -14]], Spine1: [[X, -10], [Y, 22]], ...leg(L, 22, 18, { out: 6 }), ...leg(R, -22, 34, { out: 8, foot: -14 }), ...arm(L, -38, 40, 40), ...arm(R, -18, 10, 34), Neck: [[X, -22], [Y, 34]], open: 1 },
  hurtHi2: { Hips: [[X, -6]], Spine: [[X, -10]], Spine1: [[X, -8], [Y, -24]], ...leg(L, 16, 24, { out: 6 }), ...leg(R, -18, 40, { out: 8, foot: -18 }), ...arm(L, -22, 10, 30), ...arm(R, -40, 45, 50), Neck: [[X, -16], [Y, -38]], open: 1 },
  hurtMid: { Hips: [[X, 10]], Spine: [[X, 30]], Spine1: [[X, 18]], ...leg(L, 40, 44, { out: 8 }), ...leg(R, 14, 42, { out: 8, foot: -20 }), ...arm(L, -48, 62, 92), ...arm(R, -50, 62, 96), Neck: [[X, 16]] },
  hurtLow: { Hips: [[X, 4]], Spine: [[X, 22], [Y, 14]], ...leg(L, 58, 84, { out: 10 }), ...leg(R, -2, 52, { out: 10, foot: -28 }), ...arm(L, -24, 30, 30), ...arm(R, -30, 10, 30), Neck: [[X, -8]], open: 1 },
  daze: { Spine: [[X, 14]], Spine1: [[Y, 8]], ...leg(L, 28, 44, { out: 8 }), ...leg(R, -8, 40, { out: 10, foot: -18 }), ...arm(L, -58, 30, 50), ...arm(R, -64, 18, 40), Neck: [[X, 18]], open: 1 },
  fly: { Hips: [[X, -52]], Spine: [[X, 20]], ...leg(L, 52, 24), ...leg(R, 34, 34), ...arm(L, -8, 72, 12), ...arm(R, -2, 66, 18), Neck: [[X, 14]], open: 1 },
  fall: { Hips: [[X, -84]], Spine: [[X, 10]], ...leg(L, 58, 40), ...leg(R, 40, 50), ...arm(L, 30, 12, 20), ...arm(R, 24, 18, 26), Neck: [[X, 18]], open: 1 },
  lowPunch: { Hips: [[X, 16]], Spine: [[X, 20]], Spine1: [[Y, 26]], Spine2: [[Y, 16]], ...leg(L, 90, 92, { out: 8 }), ...leg(R, -36, 4, { out: 6, foot: -24 }), ...arm(R, -2, 104, 4), ...arm(L, -50, -20, 90), Neck: [[X, -20], [Y, -34]] },
  coil: { Spine: [[X, 26]], Spine1: [[Y, -28]], Spine2: [[Y, -14]], ...leg(L, 70, 90, { out: 10 }), ...leg(R, 34, 92, { out: 12, foot: -30 }), ...arm(R, -58, -10, 100), ...arm(L, -30, 70, 80), Neck: [[X, -14], [Y, 30]] },
  upper: { Hips: [[X, -8]], Spine: [[X, -14]], Spine1: [[Y, 26]], Spine2: [[Y, 12]], ...leg(L, 18, 12, { out: 4 }), ...leg(R, -14, 8, { foot: 24 }), ...arm(R, 34, 88, 56), ...arm(L, -60, 10, 70), Neck: [[X, -10], [Y, -24]] },
  hook: { ...STAND, Spine: [[X, 12]], Spine1: [[Y, -32]], Spine2: [[Y, -28]], ...arm(L, 2, 96, 46), ...arm(R, -50, 40, 115), Neck: [[Y, 44]] },
  hookCh: { ...STAND, Spine: [[X, 12]], Spine1: [[Y, 30]], Spine2: [[Y, 16]], ...arm(L, -24, 14, 100), ...arm(R, -44, 60, 110), Neck: [[Y, -34]] },
  elbow: { Spine: [[X, 14]], Spine1: [[Y, 34]], Spine2: [[Y, 26]], ...leg(L, 70, 74, { out: 6 }), ...leg(R, -40, 22, { out: 6, foot: -15 }), ...arm(R, 0, 96, 138), ...arm(L, -50, 10, 80), Neck: [[Y, -42]] },
  knee: { Hips: [[X, -14]], Spine: [[X, 12]], ...leg(L, 114, 130), ...leg(R, -14, 8, { foot: 24 }), ...arm(L, -18, 84, 50), ...arm(R, -18, 84, 50), Neck: [[X, 8]] },
  land: { Hips: [[X, 14]], Spine: [[X, 34]], Spine1: [[Y, 14]], ...leg(L, 100, 132, { out: 16 }), ...leg(R, 26, 104, { out: 30, foot: -40 }), ...arm(R, -62, 60, 8), ...arm(L, 0, -46, 16), Neck: [[X, -30], [Y, -10]], open: 1 },
  hurtUp: { Hips: [[X, -18]], Spine: [[X, -18]], Spine1: [[X, -10]], ...leg(L, 14, 22, { out: 6 }), ...leg(R, 4, 34, { out: 8, foot: 20 }), ...arm(L, -46, -24, 20), ...arm(R, -40, -30, 24), Neck: [[X, -34]], open: 1 },
  bent: { Hips: [[X, 20]], Spine: [[X, 42]], Spine1: [[X, 24]], ...leg(L, 56, 56, { out: 10 }), ...leg(R, 34, 56, { out: 10, foot: -20 }), ...arm(L, -46, 66, 90), ...arm(R, -50, 66, 96), Neck: [[X, 6]] },
  daze2: { Hips: [[X, 8]], Spine: [[X, 28], [Z, 6]], Spine1: [[Y, -12]], ...leg(L, 46, 66, { out: 12 }), ...leg(R, 4, 44, { out: 12, foot: -24 }), ...arm(L, -66, 40, 30), ...arm(R, -70, 26, 24), Neck: [[X, 22], [Z, 14]], open: 1 },
  trip: { Hips: [[X, -58]], Spine: [[X, 14]], ...leg(L, 4, 34, { out: 4 }), ...leg(R, -14, 26, { out: 6 }), ...arm(L, -30, -30, 20), ...arm(R, -34, -36, 24), Neck: [[X, 20]], open: 1 },
  lie: { Hips: [[X, -89]], ...leg(L, 34, 66, { out: 6, foot: 20 }), ...leg(R, 2, 6, { out: 12, foot: 25 }), ...arm(L, -30, -4, 24, 0), ...arm(R, 16, -4, 40, 0), Neck: [[Y, 36]], open: 1 },
  sit: { Hips: [[X, -44]], Spine: [[X, 34]], ...leg(L, 92, 106, { out: 8, foot: 0 }), ...leg(R, 70, 60, { out: 10, foot: 0 }), ...arm(L, -50, -40, 10), ...arm(R, -50, -40, 10), Neck: [[X, 12]], open: 1 },
  win: { ...leg(L, 2, 4), ...leg(R, 2, 4), ...arm(L, 62, 14, 12, 40), ...arm(R, 62, 14, 12, 40), Spine2: [[X, -8]], Neck: [[X, -4]], open: 1 },
  winUp: { ...leg(L, -6, 70, { foot: 30 }), ...leg(R, -14, 88, { foot: 30 }), ...arm(L, 68, 10, 6, 40), ...arm(R, 68, 10, 6, 40), Spine2: [[X, -10]], Neck: [[X, -8]], open: 1 },
  winLow: { ...leg(L, 46, 82), ...leg(R, 46, 82), Spine: [[X, 14]], ...arm(L, -50, 30, 70), ...arm(R, -50, 30, 70) },
  wave: { ...leg(L, 2, 4, { out: 3 }), ...leg(R, 6, 14, { out: 3 }), ...arm(L, -62, -14, 78, 20), ...arm(R, 30, 22, 70, 75), Neck: [[Z, -8]], open: 1 },
  wave2: { ...leg(L, 2, 4, { out: 3 }), ...leg(R, 6, 14, { out: 3 }), ...arm(L, -62, -14, 78, 20), ...arm(R, 34, 22, 44, 75), Neck: [[Z, -8]], open: 1 },
};
for (const p of Object.values(POSE)) {                        // 手舉高時鎖骨分擔（同 athlete.js）；拳頭：手指往掌心捲
  for (const [s, g] of [[L, 1], [R, -1]]) {
    const up = p[s + 'Arm'], z = up && up[1] ? g * up[1][1] : 0, share = Math.min(28, Math.max(0, (z - 25) * 0.7));
    if (share > 0) { p[s + 'Shoulder'] = [[Z, g * share]]; up[1] = [Z, g * (z - share)]; }
    for (const f of ['Index', 'Middle', 'Ring', 'Pinky']) for (const k of [1, 2, 3]) p[`${s}Hand${f}${k}`] = [[Z, -g * (p.open ? 6 : [72, 88, 60][k - 1])]];
    if (!p.open) { p[s + 'HandThumb1'] = [[Y, -g * 25]]; p[s + 'HandThumb2'] = [[Y, g * 40]]; }
  }
}

// ---------------------------------------------------------------- 時間表：[秒, 姿勢, { x, hip 屁股的高度（離地時才寫）, yaw 面向, snap 出招要快 }]；HITS：[秒, 高度, 傷害, 大小]；CALLS：[秒, 招式名, 幾秒]
// at 是她，fat 是對手（x 是路上的左右，yaw -72 面向她）。HITS：打中的時刻、打人的手腳 limb、打到對手哪裡 part、傷害、大小、誰打的
const KEYS = [], FOEKEYS = [], HITS = [], CALLS = [], FALLS = [];
let last = { x: -1.3, yaw: 72 }, flast = { x: 1.2, yaw: -72 };
function at(t, pose, o = {}) { last = { ...last, hip: undefined, snap: 0, linear: 0, ...o }; KEYS.push([t, pose, { ...last }]); }
function fat(t, pose, o = {}) { flast = { ...flast, hip: undefined, snap: 0, linear: 0, ...o }; FOEKEYS.push([t, pose, { ...flast }]); }
const hit = (t, limb, part, d, size = 1, by = 'A') => HITS.push({ t, limb, part, d, size, by });
const call = (t, name, d = 2) => CALLS.push([t, name, d]);
const REEL = { head: ['hurtHi', 'hurtHi2'], chest: ['hurtMid', 'bent'], leg: ['hurtLow', 'hurtLow'] }; let reels = 0, reelAt = -9, reelPose = 'guard', beaten = 0;
function struck(t, part, x, o = {}) {                            // 對手挨一下：從上一下的樣子接著往後折，被推到 x；連著挨越多下，站得越低
  beaten = t - reelAt < 0.9 ? beaten + 1 : 0; const was = t - reelAt < 0.28 ? reelPose : t - reelAt < 0.9 ? (beaten > 2 ? 'daze2' : 'daze') : o.from || 'guard';
  fat(t, was, flast.hip && t - reelAt < 0.2 ? { hip: flast.hip } : { yaw: -72 }); reelPose = o.pose || (beaten > 2 && part !== 'head' ? (part === 'leg' ? 'hurtLow' : 'bent') : REEL[part][reels++ % 2]);
  fat(t + 0.06, reelPose, { x, snap: 1, yaw: o.yaw ?? -72, hip: o.hip }); if (o.hip) fat(t + 0.24, 'daze2', { x: x + 0.05 }); reelAt = t; }
function whirl(t, x, o = {}) { at(t - 0.3, 'coil', { x: x - 0.1, yaw: 72 }); at(t - 0.12, 'sideCh', { yaw: -215, linear: 1, x: x - 0.04, ...o }); at(t, 'side', { yaw: -348, snap: 1, x, ...o }); at(t + 0.12, 'side', { yaw: -348, ...o }); last.yaw = 72; }      // 轉一圈的後旋踢；之後 turnBack 把角度接回來
const turnBack = (t, pose, o = {}) => { at(t - 0.01, pose, { yaw: -288, ...o }); at(t, pose, { yaw: 72, ...o }); };
at(0, 'rest', { yaw: 10 }); at(1.2, 'rest'); at(1.8, 'bow'); at(2.8, 'bow'); at(3.4, 'guard', { yaw: 72 });
fat(0, 'rest', { yaw: -40 }); fat(1.2, 'rest'); fat(1.9, 'bow', { yaw: -60 }); fat(2.8, 'bow'); fat(3.4, 'guard', { yaw: -72 });
for (let i = 0; i < 4; i++) { at(3.8 + i * 0.35, i % 2 ? 'guard' : 'guard2'); fat(3.9 + i * 0.37, i % 2 ? 'guard' : 'guard2'); }
at(5.3, 'walk', { x: -0.4 }); at(5.7, 'guard', { x: 0.5 });                           // 近身：拳、拳、踢
call(5.9, '連環拳', 1.6);
at(5.95, 'jab', { snap: 1 }); hit(5.95, 'LeftHand', 'head', 2); at(6.15, 'guard'); at(6.3, 'jab', { snap: 1, x: 0.55 }); hit(6.3, 'LeftHand', 'head', 2); at(6.45, 'guard'); at(6.65, 'cross', { snap: 1, x: 0.6 }); hit(6.65, 'RightHand', 'chest', 3); at(6.9, 'guard', { x: 0.45 });
struck(5.95, 'head', 1.2); struck(6.3, 'head', 1.26); struck(6.65, 'chest', 1.36);
at(7.1, 'sideCh', { x: 0.42, yaw: 12 }); at(7.25, 'side', { snap: 1 }); hit(7.25, 'LeftFoot', 'chest', 4, 1.5); at(7.5, 'side'); at(7.75, 'sideCh'); at(7.95, 'guard', { yaw: 72 }); at(8.25, 'jump', { x: -0.5, hip: 1.2 }); at(8.6, 'low', { x: -1.1 }); at(8.9, 'guard', { x: -1.2 });
struck(7.25, 'chest', 1.7); fat(7.7, 'daze', { x: 1.95 }); fat(8.3, 'daze'); fat(8.8, 'guard', { x: 1.8 }); fat(9.4, 'walk', { x: 1.6 }); fat(9.9, 'guard2', { x: 1.5 }); fat(10.25, 'guard'); fat(10.4, 'block', { snap: 1 });
for (const t of [9.2, 11.1]) { at(t, 'charge'); at(t + 0.7, 'charge'); at(t + 0.82, 'palm', { snap: 1 }); at(t + 1.35, 'palm'); at(t + 1.75, 'guard'); }   // 氣功：第一發擋住，第二發打中
hit(10.48, null, 'chest', 2, 1.4); hit(12.38, null, 'chest', 6, 1.8);
fat(10.48, 'block'); fat(10.56, 'block', { x: 1.75, snap: 1 }); fat(11.0, 'guard'); fat(11.6, 'walk', { x: 1.4 }); fat(12.2, 'guard', { x: 1.3 }); struck(12.38, 'chest', 1.6); fat(12.7, 'hurtMid', { x: 1.85 }); fat(13.2, 'daze', { x: 1.75 }); fat(13.7, 'guard', { x: 1.6 });
call(9.9, '氣功拳', 1.4); call(11.8, '氣功拳', 1.4);
at(13.3, 'walk', { x: -0.2 }); at(13.7, 'guard', { x: 0.55 }); at(14.0, 'chamber', { x: 0.65 }); call(13.9, '百裂腳', 3.2);              // 百裂腳：五腿，接後旋踢、低拳、上勾拳、勾拳、側踢
['kickMid', 'kickHigh', 'kickLow', 'kickHigh', 'kickMid'].forEach((k, i) => { const t = 14.1 + i * 0.2, x = 0.68 + i * 0.05, part = k === 'kickHigh' ? 'head' : k === 'kickLow' ? 'leg' : 'chest'; at(t - 0.07, 'chamber', { x }); at(t, k, { x, snap: 1 }); at(t + 0.07, k, { x }); hit(t, 'LeftFoot', part, 1.4, 0.8); struck(t, part, x + 1.0); });
whirl(15.4, 1.0); hit(15.4, 'LeftFoot', 'head', 2.5, 1.3); struck(15.4, 'head', 2.05, { pose: 'hurtHi2', yaw: -150 });
turnBack(15.7, 'coil', { x: 1.2 }); at(15.85, 'lowPunch', { snap: 1, x: 1.35 }); hit(15.85, 'RightHand', 'chest', 2, 1.1); struck(15.85, 'chest', 2.12, { pose: 'bent' });
at(16.05, 'coil', { x: 1.45 }); at(16.2, 'upper', { snap: 1, x: 1.5 }); hit(16.2, 'RightHand', 'head', 2.5, 1.3); struck(16.2, 'head', 2.2, { pose: 'hurtUp', hip: 1.08 });
at(16.4, 'hookCh', { x: 1.52 }); at(16.55, 'hook', { snap: 1, x: 1.58 }); hit(16.55, 'LeftHand', 'head', 2, 1); struck(16.55, 'head', 2.3, { pose: 'hurtHi', yaw: -20 });
at(16.75, 'coil', { x: 1.4 }); at(16.95, 'sideCh', { x: 1.38, yaw: 12 }); at(17.1, 'side', { snap: 1 }); hit(17.1, 'LeftFoot', 'chest', 4, 1.8); at(17.4, 'side'); at(17.6, 'sideCh'); at(17.85, 'guard', { yaw: 72, x: 1.6 });
struck(17.1, 'chest', 2.75, { pose: 'bent' }); fat(17.5, 'daze2', { x: 2.95 }); fat(18.4, 'daze2');
at(18.4, 'low', { x: 2.12 }); at(18.75, 'sweep', { snap: 1 }); hit(18.75, 'LeftFoot', 'leg', 3, 1.1); call(18.6, '掃堂腿', 1.2); at(19.1, 'low'); at(19.5, 'guard');
fat(18.75, 'daze2'); fat(18.95, 'trip', { x: 3.2, hip: 0.6, snap: 1 }); fat(19.2, 'lie', { x: 3.35, hip: 0.11 }); FALLS.push([19.2, 3.4]); fat(20.3, 'lie', { hip: 0.11 }); fat(20.8, 'sit', { hip: 0.2, x: 3.2 }); fat(21.3, 'low', { x: 2.8 }); fat(21.8, 'guard');
at(19.9, 'jump', { x: 0.8, hip: 1.3 }); at(20.4, 'low', { x: 0.1 }); at(20.8, 'guard', { x: 0 }); at(21.2, 'guard2'); at(21.6, 'guard');
call(22.0, '迴旋鶴腳蹴', 3.6); at(21.9, 'low'); at(22.2, 'jump', { hip: 1.15, x: 0.1 }); at(22.45, 'flip1', { hip: 1.3, x: 0.2 }); at(22.75, 'bird', { hip: 1.28, x: 0.35 });   // 倒立迴旋踢
at(25.0, 'bird', { hip: 1.3, x: 1.7, yaw: 72 + 360 * 5, linear: 1 }); fat(22.6, 'guard2', { x: 2.3 }); fat(23.2, 'walk', { x: 2.0 }); fat(23.6, 'block', { x: 1.9 });
for (let i = 0; i < 7; i++) { const t = 23.7 + i * 0.19, x = 0.35 + 0.6 * (t - 22.75); hit(t, null, i % 2 ? 'chest' : 'head', 1.6, i === 6 ? 1.5 : 0.9); if (i) struck(t, i % 2 ? 'chest' : 'head', x + 0.82); }
fat(25.1, 'fly', { x: 2.9, hip: 1.25, snap: 1 }); fat(25.4, 'fall', { x: 3.2, hip: 0.5 }); fat(25.55, 'lie', { x: 3.3, hip: 0.11 }); FALLS.push([25.55, 3.35]); fat(26.1, 'lie', { hip: 0.11 }); fat(26.5, 'sit', { hip: 0.2, x: 3.2 }); fat(26.9, 'low', { x: 3.0 }); fat(27.3, 'guard', { x: 2.6 }); fat(27.7, 'block', { x: 2.3 });
at(25.3, 'flip2', { hip: 1.2, x: 1.5, yaw: 72 + 1800 }); at(25.6, 'low', { x: 1.3, yaw: 72 + 1800 }); last.yaw = 72; at(25.61, 'low', { yaw: 72 }); at(26.0, 'guard', { x: 1.2 });
at(26.6, 'guard2'); at(27.0, 'low'); call(27.1, '鷹爪腳', 2.6);                                                  // 踩頭
at(27.4, 'stompUp', { x: 1.8, hip: 2.35 });
for (let i = 0; i < 4; i++) { const t = 27.75 + i * 0.5; at(t, 'stomp', { x: 2.18, hip: 2.2, snap: 1 }); hit(t, 'LeftFoot', 'top', 2, 1.0); at(t + 0.25, 'stompUp', { x: 2.16, hip: 2.5 }); fat(t + 0.07, 'low', { snap: 1 }); fat(t + 0.42, 'daze'); }
at(30.0, 'jump', { x: 1.2, hip: 1.7 }); at(30.4, 'low', { x: 0.5 }); at(30.8, 'guard'); at(31.15, 'guard2');           // 對手還手：衝過來一腿一拳，第三下躲開
fat(30.3, 'guard'); fat(30.7, 'low'); fat(30.95, 'dash', { x: 1.9 }); fat(31.15, 'chamber', { x: 1.5 }); fat(31.3, 'kickMid', { snap: 1 }); hit(31.3, 'LeftFoot', 'chest', 8, 1.3, 'B'); at(31.3, 'guard2'); at(31.37, 'hurtMid', { x: 0.35, snap: 1 });
fat(31.5, 'guard', { x: 1.1 }); fat(31.7, 'cross', { x: 1.02, snap: 1 }); hit(31.7, 'RightHand', 'head', 7, 1.2, 'B'); at(31.7, 'daze'); at(31.77, 'hurtHi', { x: 0.1, snap: 1 }); fat(31.95, 'guard'); fat(32.15, 'chamber', { x: 1.05 }); fat(32.35, 'kickHigh', { snap: 1 }); at(32.1, 'daze'); at(32.28, 'low', { snap: 1 }); fat(32.6, 'guard2', { x: 1.0 });
at(32.55, 'low', { x: 0.2 }); at(32.75, 'guard', { x: 0.32 });                                                  // 連段 → 天昇腳
at(32.9, 'jab', { snap: 1 }); hit(32.9, 'LeftHand', 'head', 1.5); struck(32.9, 'head', 1.05); at(33.05, 'guard'); at(33.25, 'cross', { snap: 1, x: 0.4 }); hit(33.25, 'RightHand', 'chest', 2); struck(33.25, 'chest', 1.2); at(33.5, 'chamber', { x: 0.22 }); at(33.65, 'kickMid', { snap: 1 }); hit(33.65, 'LeftFoot', 'chest', 2.5, 1.2); struck(33.65, 'chest', 1.25); at(33.85, 'chamber');
at(34.0, 'axe', { snap: 1, x: 0.4 }); hit(34.0, 'LeftFoot', 'head', 3, 1.4); struck(34.0, 'head', 1.3); at(34.35, 'low', { x: 0.55 }); call(34.4, '天昇腳', 1.8); fat(34.4, 'daze', { x: 1.35 });
at(34.6, 'rise1', { hip: 1.15, x: 0.6, snap: 1 }); hit(34.6, 'LeftFoot', 'chest', 2, 1.2); at(34.85, 'rise2', { hip: 1.55, x: 0.68, snap: 1 }); hit(34.85, 'RightFoot', 'chest', 2, 1.2); at(35.1, 'rise1', { hip: 1.8, x: 0.75, snap: 1 }); hit(35.1, 'LeftFoot', 'chest', 2, 1.4);
fat(34.6, 'daze'); fat(34.84, 'fly', { x: 1.5, hip: 1.75, snap: 1 }); fat(35.1, 'fly', { x: 1.6, hip: 2.1 }); fat(35.5, 'fall', { x: 2.0, hip: 1.8 }); fat(35.9, 'lie', { x: 2.2, hip: 0.11 }); FALLS.push([35.9, 2.25]); fat(36.9, 'lie', { hip: 0.11 }); fat(37.4, 'sit', { hip: 0.2 }); fat(37.9, 'low', { x: 2.0 }); fat(38.4, 'guard', { x: 1.8 }); fat(39.6, 'guard2'); fat(40.5, 'block', { x: 1.75 });
at(35.55, 'jump', { hip: 1.5, x: 0.3 }); at(35.95, 'low', { x: -0.1 }); at(36.4, 'guard'); at(37.0, 'walk', { x: -0.8 }); at(37.5, 'guard', { x: -1.2 });
at(38.2, 'charge'); at(40.2, 'charge'); call(38.6, '奧義・鳳翼扇', 2.2);                                          // 超必殺：閃光停格 → 衝 → 連踢 → 收尾
at(40.35, 'dash', { x: -0.9, snap: 1 }); at(40.65, 'dash', { x: 0.5 }); at(40.75, 'chamber', { x: 0.75 });
['kickMid', 'kickLow', 'kickHigh', 'kickMid', 'kickHigh', 'kickLow'].forEach((k, i) => { const t = 40.85 + i * 0.17, x = 0.78 + i * 0.04, part = k === 'kickHigh' ? 'head' : k === 'kickLow' ? 'leg' : 'chest'; if (i) at(t - 0.06, 'chamber', { x }); at(t, k, { x, snap: 1 }); at(t + 0.06, k, { x }); hit(t, 'LeftFoot', part, 1, 0.9); struck(t, part, x + 1.0); });
whirl(42.08, 1.05); hit(42.08, 'LeftFoot', 'head', 2, 1.3); struck(42.08, 'head', 2.12, { pose: 'hurtHi2', yaw: -150 });                    // 後旋踢、低拳、勾拳、肘、膝、上勾拳、直拳、飛踢
turnBack(42.36, 'coil', { x: 1.25 }); at(42.5, 'lowPunch', { snap: 1, x: 1.42 }); hit(42.5, 'RightHand', 'chest', 1.5, 1); struck(42.5, 'chest', 2.2, { pose: 'bent' });
at(42.66, 'hookCh', { x: 1.5 }); at(42.8, 'hook', { snap: 1, x: 1.55 }); hit(42.8, 'LeftHand', 'head', 1.5, 1); struck(42.8, 'head', 2.28, { pose: 'hurtHi', yaw: -20 });
at(42.95, 'coil', { x: 1.6 }); at(43.1, 'elbow', { snap: 1, x: 1.78 }); hit(43.1, null, 'chest', 1.5, 1.1); struck(43.1, 'chest', 2.36, { pose: 'hurtMid' });
at(43.25, 'guard', { x: 1.8 }); at(43.4, 'knee', { snap: 1, x: 1.9 }); hit(43.4, null, 'chest', 1.5, 1.1); struck(43.4, 'chest', 2.44, { pose: 'bent' });
at(43.56, 'coil', { x: 1.8 }); at(43.72, 'upper', { snap: 1, x: 1.8 }); hit(43.72, 'RightHand', 'head', 2, 1.4); struck(43.72, 'head', 2.5, { pose: 'hurtUp', hip: 1.15 });
at(43.95, 'hookCh', { x: 1.8 }); at(44.1, 'cross', { snap: 1, x: 1.86 }); hit(44.1, 'RightHand', 'chest', 2, 1.3); struck(44.1, 'chest', 2.65, { pose: 'hurtMid' }); at(44.5, 'low', { x: 1.85 });
at(44.8, 'rise1', { hip: 1.1, x: 1.8, snap: 1 }); hit(44.8, 'LeftFoot', 'head', 2, 1.4); struck(44.8, 'head', 2.8, { pose: 'hurtUp', hip: 1.05 }); fat(45.5, 'daze2', { x: 2.9 }); at(45.1, 'low', { x: 1.6 });
const KO = 45.9; at(45.3, 'coil', { x: 1.55 }); at(45.5, 'jump', { hip: 1.1, x: 1.7 }); at(45.75, 'sideCh', { hip: 1.32, yaw: -215, linear: 1, x: 1.9 }); at(KO, 'side', { hip: 1.28, yaw: -348, snap: 1, x: 2.0 }); hit(KO, 'LeftFoot', 'head', 99, 2.0);      // 跳起來轉一圈踢出去，落地蹲住，站起來背對
at(KO + 0.18, 'side', { hip: 1.22, x: 2.08 }); at(KO + 0.42, 'land', { x: 2.2, yaw: -320 }); at(47.5, 'land'); at(48.3, 'low', { yaw: -350 }); at(49.2, 'rest', { yaw: -340 }); last.yaw = 20; at(49.21, 'rest', { yaw: 20 });
fat(KO, 'daze2'); fat(KO + 0.06, 'hurtHi', { x: 3.0, snap: 1 }); fat(KO + 0.36, 'fly', { x: 3.5, hip: 1.12, yaw: -100 }); fat(KO + 0.72, 'fall', { x: 4.1, hip: 0.6 }); fat(KO + 0.92, 'lie', { x: 4.4, hip: 0.11 }); FALLS.push([KO + 0.92, 4.45]); fat(KO + 1.08, 'lie', { x: 4.55, hip: 0.28 }); fat(KO + 1.24, 'lie', { x: 4.7, hip: 0.11 }); FALLS.push([KO + 1.24, 4.75]); fat(60, 'lie', { hip: 0.11 });
at(50.6, 'rest', { yaw: 20, x: 2.1 }); at(51.0, 'winLow', { yaw: 12 });                                               // 贏了：跳起來
for (let i = 0; i < 3; i++) { at(51.35 + i * 0.75, 'winUp', { hip: 1.28 }); at(51.75 + i * 0.75, 'winLow'); }
at(53.9, 'win'); at(55.4, 'win'); for (let i = 0; i < 6; i++) at(55.9 + i * 0.4, i % 2 ? 'wave2' : 'wave', { yaw: 6 }); at(58.6, 'win'); at(60, 'win');
// 片子只放時間表的這幾段，接起來 30 秒（make_audio.py 的 FIGHT_CUTS 要一樣）；沒放的那幾段打中的不算
const CUTS = [[3.0, 4.7], [5.3, 8.2], [13.5, 19.5], [30.6, 35.9], [38.4, 49.4], [51.0, 54.1]];
const timeline = (s) => { for (const [a, b] of CUTS) { if (s < b - a) return a + s; s -= b - a; } return CUTS[CUTS.length - 1][1]; };
KEYS.sort((a, b) => a[0] - b[0]); FOEKEYS.sort((a, b) => a[0] - b[0]); HITS.sort((a, b) => a.t - b.t); HITS.splice(0, HITS.length, ...HITS.filter((h) => CUTS.some(([a, b]) => h.t >= a && h.t < b)));
const BALLS = [9.2, 11.1].map((t) => [t + 0.84, t + 1.28]);
const MINE = HITS.filter((h) => h.by === 'A'), total = MINE.filter((h) => h.d < 50).reduce((s, h) => s + h.d, 0), DMG = 88 / total;
const hp = (t) => t >= KO ? 0 : Math.max(0, 100 - DMG * MINE.reduce((s, h) => s + (h.t <= t && h.d < 50 ? h.d : 0), 0));
const hpA = (t) => 100 - 2 * HITS.reduce((s, h) => s + (h.by === 'B' && h.t <= t ? h.d : 0), 0);
function combo(t) { let n = 0, lt = -9; for (const h of MINE) { if (h.t > t) break; n = h.t - lt < 0.75 ? n + 1 : 1; lt = h.t; } return t - lt < 0.9 ? [n, t - lt] : [0, 9]; }
// 收尾那一腿放慢：畫面的時間 → 動作的時間
const SLOW = [KO - 0.1, KO + 1.6];
const FREEZE = [38.9, 40.0];

// ---------------------------------------------------------------- 骨架
const FEET = ['LeftFoot', 'RightFoot', 'LeftToeBase', 'RightToeBase'], q1 = new THREE.Quaternion(), q2 = new THREE.Quaternion(), v1 = new THREE.Vector3(); let A_ = null, B_ = null, space = null;      // A_ 她、B_ 對手
const V = () => new THREE.Vector3(), Q = () => new THREE.Quaternion();
const quat = (turns) => { const q = new THREE.Quaternion(); for (const [a, d] of turns || []) q.premultiply(q1.setFromAxisAngle(v1.set(...a), THREE.MathUtils.degToRad(d))); return q; };
const ease = (u) => u * u * u * (u * (u * 6 - 15) + 10), fast = (u) => 1 - (1 - u) ** 3;
// 照片貼圖換成吃光的材質（場景的燈和影子照到人）；留一點自己的亮，臉才不會黑。對手的戰鬥服照綁骨架時的座標畫（只在這一頁，GLB 不動）
function lit(m, foe, face) {
  const n = new THREE.MeshStandardMaterial({ map: m.map, side: m.side, roughness: 0.72, metalness: 0, emissive: 0xffffff, emissiveMap: m.map, emissiveIntensity: 0.3 });
  n.onBeforeCompile = (s) => { if (face) faced(s, face);
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vR;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvR = position;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vR; float suitOn;').replace('#include <color_fragment>', `#include <color_fragment>
      suitOn = 0.; if (vR.y < .405) discard; ${foe ? '' : `{ vec3 c = diffuseColor.rgb; float ax = abs(vR.x), y = vR.y, ny = y - 1.355 - .42 * ax, arm = smoothstep(.168, .172, ax) * step(1.1, y), glove = smoothstep(.40, .403, ax) * smoothstep(.535, .532, ax) * step(1.1, y);
        float on = max(smoothstep(.002, -.002, ny) * (1. - arm), glove); vec3 blue = vec3(.010, .055, .21), gold = vec3(.62, .42, .12), white = vec3(.62, .64, .68), navy = vec3(.010, .014, .03), k = blue;
        k = mix(k, navy, step(y, .93)); k = mix(k, white, smoothstep(.032, .030, abs(vR.x - .10 * (1.36 - y))) * step(.995, y) * step(0., vR.z)); k = mix(k, gold, smoothstep(.005, .003, abs(abs(vR.x - .10 * (1.36 - y)) - .033)) * step(.995, y) * step(0., vR.z));
        k = mix(k, white, smoothstep(.42, .417, y)); k = mix(k, gold, smoothstep(.009, .006, abs(y - .42))); k = mix(k, gold, max(smoothstep(.026, .023, abs(y - .985)), smoothstep(.007, .005, abs(ny + .007)))); k = mix(k, blue, glove); k = mix(k, gold, glove * smoothstep(.007, .005, abs(ax - .41)));
        diffuseColor.rgb = mix(c, k, on); suitOn = on; }`} if (${foe ? 'true' : 'false'}) { vec3 c = diffuseColor.rgb; float ax = abs(vR.x), y = vR.y, ny = y - 1.372 - .42 * ax, arm = smoothstep(.17, .18, ax) * step(1.1, y), hand = smoothstep(.50, .504, ax) * step(1.1, y);
        float cloth = smoothstep(1.47, 1.45, y) * smoothstep(.27, .24, ax) * smoothstep(.74, .66, c.g / max(c.r, .001)) * smoothstep(-.015, .005, c.b - c.g), on = max(max(smoothstep(.002, -.002, ny), arm), cloth) * (1. - hand);
        vec3 blk = vec3(.022, .024, .03), red = vec3(.42, .012, .03), k = blk; float side = abs(vR.z + .02);
        k = mix(k, red, smoothstep(.040, .036, ax) * step(.98, y) * (1. - arm)); k = mix(k, red, smoothstep(.016, .013, side) * step(.08, ax) * step(y, .95)); k = mix(k, red, arm * smoothstep(.02, .016, abs(y - 1.40)) * 0.); k = mix(k, red * .8, step(.40, ax) * arm);
        k = mix(k, vec3(.5, .36, .12), max(smoothstep(.02, .017, abs(y - .985)) * (1. - arm), smoothstep(.006, .004, abs(ny + .006)) * (1. - arm))); k = mix(k, blk * 1.6, smoothstep(.40, .395, y)); k = mix(k, red, smoothstep(.009, .006, abs(y - .40)));
        diffuseColor.rgb = mix(c, k, on); suitOn = on; }`)
      .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\nroughnessFactor = mix(roughnessFactor, .36, suitOn);')
      .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\ntotalEmissiveRadiance *= (1. - suitOn) * (1. + .9 * smoothstep(1.36, 1.42, vR.y));'); };
  n.customProgramCacheKey = () => 'lit' + foe + !!face; return n; }
function actor(root, keys, foe, f) {
  const a = { root, keys, BONES: {}, REST: {}, WORLD: {}, WINV: {}, PQ: {}, floorRest: {}, HIP: V(), HEAD: V(), foe, face: f && faceUniforms(f) }; scene.add(root);
  root.traverse((o) => { if (o.isSkinnedMesh) { o.frustumCulled = false; o.castShadow = o.receiveShadow = true; o.material = Array.isArray(o.material) ? o.material.map((m) => lit(m, foe, a.face)) : lit(o.material, foe, a.face); } if (o.isBone) a.BONES[o.name] = o; }); root.updateMatrixWorld(true);
  for (const [n, b] of Object.entries(a.BONES)) { a.REST[n] = b.quaternion.clone(); a.WORLD[n] = b.getWorldQuaternion(Q()); a.WINV[n] = a.WORLD[n].clone().invert(); }
  for (const f of FEET) a.floorRest[f] = a.BONES[f].getWorldPosition(V()).y + SOLE;
  for (const [k, p] of Object.entries(POSE)) { a.PQ[k] = {}; for (const b of Object.keys(a.BONES)) a.PQ[k][b] = quat(p[b]); }
  return a; }
const LAG = (n) => /Head|Neck/.test(n) ? 0.045 : /Hand/.test(n) ? 0.04 : /ForeArm/.test(n) ? 0.03 : /Arm|Shoulder/.test(n) ? 0.018 : /Hips|Spine/.test(n) ? -0.015 : 0;      // 屁股和腰先動，手和頭慢一點跟上，動作才不像一格一格的姿勢
function moment(K, t) { let i = 0; while (i < K.length - 2 && t >= K[i + 1][0]) i++; const A = K[i], B = K[i + 1], lin = Math.min(1, Math.max(0, (t - A[0]) / Math.max(1e-6, B[0] - A[0]))); return [A, B, lin, B[2].snap ? fast(lin) : ease(lin)]; }
function applyAt(a, t) {
  const [[, , A], [, , B], lin, u] = moment(a.keys, t), w = B.linear || B.hip || A.hip ? lin : u, at_ = {};
  for (const n of Object.keys(a.BONES)) { const lag = LAG(n), [[, pa], [, pb], , k] = at_[lag] ||= moment(a.keys, t - lag); q2.copy(a.PQ[pa][n]).slerp(a.PQ[pb][n], k); a.BONES[n].quaternion.copy(a.REST[n]).multiply(q1.copy(a.WINV[n]).multiply(q2).multiply(a.WORLD[n])); }
  a.root.rotation.y = THREE.MathUtils.degToRad(A.yaw + (B.yaw - A.yaw) * (B.linear ? lin : u));
  a.root.position.set(A.x + (B.x - A.x) * w + (a.foe && space ? space.shift(t) : 0), 0, 0); a.root.updateMatrixWorld(true);
  let low = Infinity; for (const f of FEET) low = Math.min(low, a.BONES[f].getWorldPosition(v1).y - a.floorRest[f]);
  const hips = a.BONES.Hips.getWorldPosition(v1).y, stand = hips - low, from = A.hip ?? stand, to = B.hip ?? stand;      // 站著：最低的腳貼地；離地、躺下：屁股的高度，上升減速、下降加速
  const k = A.hip && B.hip ? (A.hip > B.hip ? lin * lin : lin) : B.hip ? (B.hip < stand ? lin * lin : 1 - (1 - lin) ** 2) : A.hip ? lin * lin : lin;
  a.root.position.y = from + (to - from) * k - hips; a.root.updateMatrixWorld(true);
  a.BONES.Hips.getWorldPosition(a.HIP); a.BONES.Head.getWorldPosition(a.HEAD); a.HEAD.y += 0.07;
}
// 打中的地方：對手那一段身體靠攻擊者的那一面
const PART = { head: ['Head', 0.04, 0.10], chest: ['Spine1', 0.05, 0.13], leg: ['LeftLeg', 0.02, 0.06], top: ['Head', 0.2, 0.02] };
function where(h) { const to = h.by === 'A' ? B_ : A_, by = h.by === 'A' ? A_ : B_, [bone, up, out] = PART[h.part], p = to.BONES[bone].getWorldPosition(V()); p.y += up; p.x += out * Math.sign(by.HIP.x - to.HIP.x || -1); return p; }
const touch = (h) => h.spot ? where(h).sub(h.was).multiplyScalar(0.5).add(h.spot) : where(h);      // 打中的點（contact.js 量的）：火花在手腳碰到的地方，跟著身體走一半
const spin = (bone, q) => { const pq = bone.parent.getWorldQuaternion(Q()); bone.quaternion.premultiply(pq.clone().invert().multiply(q).multiply(pq)); bone.updateMatrixWorld(true); };      // 世界座標轉 q
const CHAIN = { LeftHand: ['LeftArm', 'LeftForeArm', 0.07], RightHand: ['RightArm', 'RightForeArm', 0.07], LeftFoot: ['LeftUpLeg', 'LeftLeg', 0.07], RightFoot: ['RightUpLeg', 'RightLeg', 0.07] };
function reach(a, h, w) {                                       // 兩段骨頭的 IK：出招那一刻手腳伸到打中的地方
  const [un, ln, tip] = CHAIN[h.limb], U = a.BONES[un], Lo = a.BONES[ln], E = a.BONES[h.limb], goal = where(h); if (h.part === 'top') goal.y += 0.06; if (h.part === 'head') { const H = V().set(0, 0.07, 0).applyQuaternion((h.by === 'A' ? B_ : A_).BONES.Head.getWorldQuaternion(Q()).multiply((h.by === 'A' ? B_ : A_).WINV.Head)).add((h.by === 'A' ? B_ : A_).BONES.Head.getWorldPosition(V())), d = U.getWorldPosition(V()).sub(H).setLength(0.1); goal.copy(H).add(d); }
  const A = U.getWorldPosition(V()), B = Lo.getWorldPosition(V()), C = E.getWorldPosition(V()); goal.sub(A); goal.setLength(Math.max(0.1, goal.length() - tip)).add(A); goal.lerpVectors(C, goal, w);
  const l1 = A.distanceTo(B), l2 = B.distanceTo(C), d = Math.min(l1 + l2 - 0.004, Math.max(Math.abs(l1 - l2) + 0.02, A.distanceTo(goal)));
  const ang = (x, y, z) => Math.acos(Math.max(-1, Math.min(1, (x * x + y * y - z * z) / (2 * x * y)))), was = ang(l1, l2, A.distanceTo(C)), now = ang(l1, l2, d), ax = V().crossVectors(B.clone().sub(A), C.clone().sub(B));
  if (ax.lengthSq() < 1e-8) ax.set(0, 0, 1).applyQuaternion(Lo.getWorldQuaternion(Q())); ax.normalize(); spin(Lo, Q().setFromAxisAngle(ax, was - now));
  const c2 = E.getWorldPosition(V()).sub(A).normalize(); spin(U, Q().setFromUnitVectors(c2, goal.sub(A).normalize())); }
function mood(a, t) {                                           // 打的時候板著臉；挨打閉眼張嘴；贏了才笑
  if (!a.face) return; const by = a === A_ ? 'B' : 'A'; let p = 0; for (const h of HITS) { const d = t - h.t; if (h.by === by && d >= -0.02 && d < 0.5) p = Math.max(p, Math.min(1, (d + 0.02) / 0.05) * Math.min(1, (0.5 - d) / 0.25)); }
  if (a === B_ && t > KO) p = Math.max(p, Math.min(1, (t - KO) / 0.05) * (t > KO + 2 ? 0.95 : 1)); a.face.pain.value = p; a.face.stern.value = a === A_ && t > 50 ? 0 : 1; }
function strike(t) { for (const a of [A_, B_]) { const by = a === A_ ? 'A' : 'B', h = HITS.filter((x) => x.by === by && x.limb && t > x.t - 0.08 && t < x.t + 0.12).sort((x, y) => Math.abs(x.t - t) - Math.abs(y.t - t))[0]; if (h) { const u = t < h.t ? (t - h.t + 0.08) / 0.08 : Math.min(1, 1 - (t - h.t - 0.06) / 0.06); reach(a, h, u * u * (3 - 2 * u)); } } }
function fight(t) {
  A_.cloth.remember(t, applyAt); B_.cloth.remember(t, applyAt); mood(A_, t); mood(B_, t);
  strike(t); A_.cloth.drape(t); B_.cloth.drape(t);
  const m = (A_.HIP.x + B_.HIP.x) / 2; rimL.position.set(m - 1.6, 2.1, -1.5); rimR.position.set(m + 1.8, 2.2, -1.3); key.position.set(m - 3, 7, 6); key.target.position.set(m, 0, 0); key.target.updateMatrixWorld();
}
function bracelets({ BONES }) {                                         // 護腕：黑色的環加釘
  for (const s of [L, R]) {
    const g = new THREE.Group(), band = new THREE.Mesh(new THREE.CylinderGeometry(0.030, 0.034, 0.045, 20), std({ color: 0x20242c, side: THREE.DoubleSide, roughness: 0.5 })); g.add(band);
    for (let i = 0; i < 9; i++) { const a = i * Math.PI * 2 / 9, c = new THREE.Mesh(new THREE.ConeGeometry(0.007, 0.018, 8), std({ color: 0xd8dde4, metalness: 0.7, roughness: 0.3 })); c.position.set(Math.cos(a) * 0.038, 0, Math.sin(a) * 0.038); c.rotation.set(0, -a, -Math.PI / 2); g.add(c); }
    const hand = BONES[s + 'Hand'].position, fore = BONES[s + 'ForeArm']; g.position.copy(hand).multiplyScalar(0.9); g.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), hand.clone().normalize());
    const ws = fore.getWorldScale(new THREE.Vector3()).x; g.scale.setScalar(1 / ws); fore.add(g);
  }
}

// ---------------------------------------------------------------- 特效：打擊的火花、氣功彈、迴旋的風
const spark = tex(256, 256, (g) => { g.translate(128, 128); const r = rnd(5); for (let i = 0; i < 34; i++) { const l = 40 + 84 * r(), w = 1.5 + 2.5 * r(); g.rotate(0.6 + r()); g.fillStyle = i % 2 ? 'rgba(255,240,210,0.9)' : 'rgba(255,150,50,0.9)'; g.beginPath(); g.moveTo(18, -w); g.lineTo(l, 0); g.lineTo(18, w); g.fill(); } const k = g.createRadialGradient(0, 0, 0, 0, 0, 46); k.addColorStop(0, 'rgba(255,255,255,1)'); k.addColorStop(0.4, 'rgba(255,200,110,0.6)'); k.addColorStop(1, 'rgba(255,150,60,0)'); g.fillStyle = k; g.fillRect(-64, -64, 128, 128); });
const puff = tex(128, 128, (g) => { const r = rnd(8); for (let i = 0; i < 26; i++) { const x = 64 + 34 * (r() - .5) * 2 * r(), y = 64 + 34 * (r() - .5) * 2 * r(), k = g.createRadialGradient(x, y, 0, x, y, 24); k.addColorStop(0, 'rgba(235,225,215,0.13)'); k.addColorStop(1, 'rgba(235,225,215,0)'); g.fillStyle = k; g.fillRect(x - 24, y - 24, 48, 48); } });
const soft = tex(128, 128, (g) => { const k = g.createRadialGradient(64, 64, 0, 64, 64, 64); k.addColorStop(0, 'rgba(255,255,255,1)'); k.addColorStop(0.35, 'rgba(140,210,255,0.85)'); k.addColorStop(1, 'rgba(40,110,255,0)'); g.fillStyle = k; g.fillRect(0, 0, 128, 128); });
const sprite = (map) => { const s = new THREE.Sprite(new THREE.SpriteMaterial({ map, transparent: true, depthTest: false, depthWrite: false, blending: THREE.AdditiveBlending })); s.visible = false; scene.add(s); return s; };
const sparks = Array.from({ length: 6 }, () => sprite(spark)), puffs = Array.from({ length: 8 }, () => { const s = sprite(puff); s.material.blending = THREE.NormalBlending; s.material.depthTest = true; return s; }), ball = sprite(soft), ballCore = sprite(soft);
const ringTex = tex(128, 128, (g) => { const k = g.createRadialGradient(64, 64, 34, 64, 64, 63); k.addColorStop(0, 'rgba(255,255,255,0)'); k.addColorStop(0.75, 'rgba(255,240,215,0.9)'); k.addColorStop(1, 'rgba(255,240,215,0)'); g.fillStyle = k; g.fillRect(0, 0, 128, 128); }), airTex = tex(256, 128, (g) => { const r = rnd(21); g.lineCap = 'round'; for (let i = 0; i < 26; i++) { const y = 20 + 88 * r(), x = 10 + 120 * r(), l = 50 + 70 * r(), k = g.createLinearGradient(x, 0, x + l, 0); k.addColorStop(0, 'rgba(255,250,240,0)'); k.addColorStop(0.7, 'rgba(255,250,240,0.35)'); k.addColorStop(1, 'rgba(255,250,240,0)'); g.strokeStyle = k; g.lineWidth = 1 + 3.5 * r(); g.beginPath(); g.moveTo(x, y); g.quadraticCurveTo(x + l / 2, y + (y - 64) * 0.15, x + l, y + (y - 64) * 0.4); g.stroke(); } });
const shock = sprite(ringTex), streak = sprite(airTex); const dropGeo = new THREE.BufferGeometry(); dropGeo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(66 * 3), 3)); const drops = new THREE.Points(dropGeo, new THREE.PointsMaterial({ color: 0xffd8a0, size: 0.018, transparent: true, opacity: 0.85, depthWrite: false })); drops.frustumCulled = false; scene.add(drops);      // 打重時：一圈震波、往後的氣流、飛出去的汗珠
const ringMat = new THREE.MeshBasicMaterial({ color: 0x9fd8ff, transparent: true, opacity: 0.3, side: THREE.DoubleSide, depthWrite: false, blending: THREE.AdditiveBlending });
const ring = new THREE.Mesh(new THREE.RingGeometry(0.62, 0.95, 64, 1, 0, Math.PI * 1.5), ringMat); ring.rotation.x = -Math.PI / 2; ring.visible = false; scene.add(ring);
const aura = sprite(soft); aura.material.depthTest = true;
function effects(t) {
  const on = HITS.filter((h) => t >= h.t && t < h.t + 0.16).slice(-6); flash.intensity = 0;
  sparks.forEach((s, i) => { const h = on[i]; s.visible = !!h; if (!h) return; const u = (t - h.t) / 0.16, r = rnd(Math.round(h.t * 1000)); s.position.copy(touch(h)); s.position.z += 0.06; s.scale.setScalar(h.size * (0.22 + 0.4 * u)); s.material.opacity = 1 - u * u; s.material.rotation = r() * 6; flash.position.copy(s.position); flash.position.z += 0.45; flash.intensity = 0.18 * h.size * (1 - u); });
  for (const h of on) if (!h.p) h.p = touch(h);
  const beat = HITS.filter((h) => h.size >= 1.1 && t >= h.t && t < h.t + 0.3).slice(-1)[0]; shock.visible = streak.visible = !!beat; if (beat) { const u = (t - beat.t) / 0.3, dir = beat.by === 'A' ? 1 : -1; shock.position.copy(touch(beat)); shock.position.z += 0.05; shock.scale.setScalar(beat.size * (0.15 + 0.75 * Math.sqrt(u))); shock.material.opacity = 0.22 * (1 - u) ** 2; streak.position.copy(shock.position); streak.position.x += dir * 0.35 * Math.sqrt(u); streak.scale.set(dir * beat.size * (0.5 + 0.5 * u), beat.size * 0.5, 1); streak.material.opacity = 0.65 * (1 - u); }
  { const pa = dropGeo.attributes.position, hs = HITS.filter((h) => h.size > 0.95 && t >= h.t && t < h.t + 0.55).slice(-3); let k = 0; for (const h of hs) { h.p ||= touch(h); const d = t - h.t, r = rnd(Math.round(h.t * 977)), dir = h.by === 'A' ? 1 : -1; for (let i = 0; i < 22; i++, k++) { const vx = dir * (0.6 + 2.2 * r()), vy = 0.2 + 2.2 * r(), vz = (r() - 0.3) * 1.6; pa.setXYZ(k, h.p.x + vx * d, Math.max(0.01, h.p.y + vy * d - 4.9 * d * d), h.p.z + vz * d); } } for (; k < pa.count; k++) pa.setXYZ(k, 0, -9, 0); pa.needsUpdate = true; }
  const dust = [...HITS.filter((h) => h.size > 1.1).map((h) => [h.t, h.p || touch(h), h.size * 0.42]), ...FALLS.map(([a, x]) => [a, new THREE.Vector3(x, 0.15, 0.1), 1.3])].filter(([a]) => t >= a && t < a + 0.7).slice(-8);      // 打重的地方、倒地的地方揚起灰
  puffs.forEach((s, i) => { const d = dust[i]; s.visible = !!d; if (!d) return; const u = (t - d[0]) / 0.7; s.position.copy(d[1]); s.position.y += 0.12 * u; s.scale.setScalar(d[2] * (0.6 + 1.1 * Math.sqrt(u))); s.material.opacity = 0.4 * (1 - u); s.material.rotation = i + u * 0.5; });
  ball.visible = ballCore.visible = false;
  for (const [a, b] of BALLS) { const g = (t - (a - 0.8)) / 0.75;                // 先在手邊聚氣，再飛過去
    const fly = t >= a && t < b; if (!fly && !(g > 0.1 && g < 1.05)) continue; ball.visible = ballCore.visible = true;
    if (fly) { const u = (t - a) / (b - a); ball.position.set(-0.75 + u * (B_.HIP.x + 0.6), 1.22, 0.1); ball.scale.setScalar(0.85 + 0.12 * Math.sin(t * 60)); }
    else { A_.BONES.RightHand.getWorldPosition(ball.position); ball.position.z += 0.12; ball.scale.setScalar(0.15 + 0.4 * g); }
    ballCore.position.copy(ball.position); ballCore.scale.copy(ball.scale).multiplyScalar(0.5); ball.material.rotation = t * 9; }
  const spin = t > 22.75 && t < 25.05; ring.visible = spin; if (spin) { ring.position.set(A_.HIP.x, A_.HIP.y + 0.08, 0); ring.rotation.z = t * 22; ringMat.opacity = 0.34; }
  const sup = t > 38.4 && t < 40.5; aura.visible = sup; if (sup) { aura.position.set(A_.HIP.x, 1.1, -0.9); aura.scale.setScalar(2.6 + 0.3 * Math.sin(t * 25)); aura.material.opacity = Math.min(0.75, (t - 38.4) * 1.2); }
  let sh = 0; for (const h of HITS) { const d = t - h.t; if (d >= 0 && d < 0.2) sh += h.size * 0.012 * (1 - d / 0.2); }
  return Math.min(0.05, sh);
}

// ---------------------------------------------------------------- 鏡頭
const SHOTS = [
  [0, (s) => ({ pos: [-4.5 + s * 1.2, 3.4 - s * 0.8, 9.5 - s * 1.2], look: [0, 1.5, -1], fov: 34 })],
  [1.5, (s) => ({ pos: [A_.HEAD.x + 0.5 - 0.1 * s, A_.HEAD.y, A_.HEAD.z + 2.3], look: [A_.HEAD.x, A_.HEAD.y - 0.08, 0], fov: 24 })],
  [2.35, (s) => ({ pos: [B_.HEAD.x - 0.7 + 0.1 * s, B_.HEAD.y - 0.1, 2.2], look: [B_.HEAD.x, B_.HEAD.y - 0.1, 0], fov: 25 })],
  [3.1, null],
  [17.02, (s) => ({ pos: [A_.HIP.x - 0.75 + 0.2 * s, 0.5, 2.7], look: [(A_.HIP.x + B_.HIP.x) / 2 + 0.1, 1.0, 0], fov: 40 })],
  [17.9, null],
  [34.95, (s) => ({ pos: [A_.HIP.x - 0.5, 0.45, 3.0], look: [(A_.HIP.x + B_.HIP.x) / 2, 1.55, 0], fov: 52 })],
  [35.75, null],
  [38.5, (s) => ({ pos: [A_.HEAD.x + 1.2, A_.HEAD.y - 0.05, A_.HEAD.z + 1.9 - 0.25 * s], look: [A_.HEAD.x + 0.05, A_.HEAD.y - 0.12, A_.HEAD.z], fov: 24 })],
  [40.25, null],
  [KO - 0.45, (s) => ({ pos: [B_.HIP.x + 1.25 - 0.1 * s, 0.75, 1.75], look: [(A_.HIP.x + B_.HIP.x) / 2 - 0.1, 1.2, 0], fov: 44 })],
  [KO + 0.95, (s) => ({ pos: [A_.HIP.x - 1.5 + 0.12 * s, 0.42, 1.9], look: [A_.HIP.x + 1.1, 0.8 + 0.4 * Math.min(1, Math.max(0, (s - 1.3) / 1)), 0], fov: 46 + 6 * Math.min(1, Math.max(0, (s - 1.3) / 1)) })],
  [49.6, (s) => ({ pos: [A_.HIP.x + 0.3, 1.15, 5.6 - 0.15 * s], look: [A_.HIP.x, 1.28, 0], fov: 32 })],
  [55.3, (s) => ({ pos: [A_.HEAD.x + 0.25, A_.HEAD.y - 0.05, A_.HEAD.z + 2.5 - 0.1 * s], look: [A_.HEAD.x, A_.HEAD.y - 0.15, A_.HEAD.z], fov: 26 })],
  [58.4, (s) => ({ pos: [A_.HIP.x - 1 - s * 0.5, 1.6 + s * 0.6, 5 + s * 1.2], look: [A_.HIP.x, 1.2, 0], fov: 32 })],
];
// 對打的鏡頭：貼近、放低，繞著兩個人慢慢轉，遠就拉開；腳步照 0.35 秒的平均走，不跟著每一下抖
const xAt = (K, t) => { let i = 0; while (i < K.length - 2 && t >= K[i + 1][0]) i++; const u = Math.min(1, Math.max(0, (t - K[i][0]) / (K[i + 1][0] - K[i][0]))); return K[i][2].x + (K[i + 1][2].x - K[i][2].x) * u; };
const calm = (K, t) => { let s = 0; for (let i = -4; i <= 4; i++) s += xAt(K, t + i * 0.09); return s / 9; };
const DUEL = [[3.1, -0.45, 0.05, 0.95, 1], [5.6, 0.15, 0.6, 0.85, 0.95], [8.2, -0.6, -0.35, 1, 1], [13.2, -0.5, -0.1, 0.8, 0.95], [15.15, 0.5, 0.95, 0.7, 0.95], [17.9, -0.75, -0.45, 0.6, 0.95], [19.6, 0.45, 0.1, 1, 1], [22.4, -0.35, 0.3, 0.85, 1], [25.9, 0.65, 0.3, 0.95, 1], [30.5, -0.8, -0.45, 0.8, 0.95], [32.7, 0.3, 0.75, 0.75, 0.95], [35.75, -0.45, -0.1, 1, 1], [40.25, -0.75, -0.35, 0.75, 0.95], [41.95, 0.4, 0.95, 0.65, 0.95], [43.62, -0.85, -0.5, 0.6, 1.08], [45.4, -0.5, -0.5, 0.6, 1]];      // 對打的機位：[從這秒, 開始的角度, 結束的角度（弧度，正的在對手那邊）, 高度, 遠近]
function cameraAt(t, shake) {
  let i = 0; while (i < SHOTS.length - 1 && t >= SHOTS[i + 1][0]) i++;
  const xa = calm(KEYS, t), xb = calm(FOEKEYS, t), mid = (xa + xb) / 2, wide = Math.abs(xb - xa), high = Math.max(0, Math.max(A_.HIP.y, B_.HIP.y) - 1.1), di = Math.max(0, DUEL.findLastIndex((d) => t >= d[0])), [d0, ta, tb, hi, zoom] = DUEL[di], turn = ta + (tb - ta) * Math.min(1, (t - d0) / ((DUEL[di + 1]?.[0] ?? 46) - d0)), far = 3.95 * zoom + 0.6 * Math.max(0, wide - 1) + 2.0 * high;      // 兩個人從頭到腳都在畫面裡
  const c = SHOTS[i][1] ? SHOTS[i][1](t - SHOTS[i][0]) : { pos: [mid + far * Math.sin(turn), hi + 0.3 * high, far * Math.cos(turn)], look: [mid, 0.93 + 0.8 * high, 0], fov: 33 };
  if (params.get('face')) { const who = params.get('face') === 'B' ? B_ : A_, f = V().set(Math.sin(+params.get('turn') || 0), 0, Math.cos(+params.get('turn') || 0)).applyQuaternion(who.BONES.Head.getWorldQuaternion(Q()).multiply(who.WINV.Head)); camera.position.copy(who.HEAD).addScaledVector(f, 1.1); camera.fov = 17; camera.updateProjectionMatrix(); camera.lookAt(who.HEAD); return; }      // ?face=A&turn=0.6：看臉
  const r = rnd(Math.round(t * 60) + 9); camera.position.set(c.pos[0] + shake * (r() - 0.5) * 2, c.pos[1] + shake * (r() - 0.5) * 2, c.pos[2]); const punch = HITS.reduce((m, h) => t >= h.t && t < h.t + 0.35 && h.size > 1.2 ? Math.max(m, h.size * (1 - (t - h.t) / 0.35) ** 2) : m, 0); camera.fov = c.fov - 1.6 * punch; camera.updateProjectionMatrix(); camera.lookAt(...c.look); camera.rotateZ(0.012 * punch);      // 打重時鏡頭往前一頓
}

// ---------------------------------------------------------------- 畫面上的字：血條、回合、連擊、招式名
const F = '"Helvetica Neue", "PingFang TC", sans-serif';
function text(s, x, y, size, fill, o = {}) { ctx.font = `${o.w || 900} ${o.it ? 'italic ' : ''}${size}px ${F}`.replace(/^(\d+) italic/, 'italic $1'); ctx.textAlign = o.al || 'center'; ctx.textBaseline = 'middle'; ctx.lineJoin = 'round'; ctx.lineWidth = o.lw ?? size * 0.16; ctx.strokeStyle = o.st || '#160b22'; ctx.strokeText(s, x, y); ctx.fillStyle = fill; ctx.fillText(s, x, y); }
function bar(x, w, f, flip, trail) {                              // 細的斜血條
  const H_ = 16, y = 40, k = 10, shape = (a, b) => { ctx.beginPath(); ctx.moveTo(a + k, y); ctx.lineTo(b + k, y); ctx.lineTo(b, y + H_); ctx.lineTo(a, y + H_); ctx.closePath(); ctx.fill(); }, put = (v, col) => { ctx.fillStyle = col; if (v > 0) flip ? shape(x, x + w * v) : shape(x + w * (1 - v), x + w); };
  ctx.save(); if (flip) { ctx.translate(2 * x + w, 0); ctx.scale(-1, 1); flip = false; } ctx.fillStyle = 'rgba(6,8,16,0.75)'; shape(x - 4, x + w + 4); put(trail, '#ff5a4a'); const g = ctx.createLinearGradient(x, 0, x + w, 0); if (f > 0.3) { g.addColorStop(0, '#fff3b0'); g.addColorStop(1, '#f0a818'); } else { g.addColorStop(0, '#ff9a6a'); g.addColorStop(1, '#d82a2a'); } put(f, g); ctx.fillStyle = 'rgba(255,255,255,0.35)'; ctx.fillRect(x, y + H_ + 3, w, 1.5); ctx.restore();
}
function tag(s, x, y, right, col) { ctx.font = `italic 800 19px ${F}`; const w = ctx.measureText(s).width + 44, g = ctx.createLinearGradient(right ? x - w : x, 0, right ? x : x + w, 0); g.addColorStop(right ? 1 : 0, col); g.addColorStop(right ? 0 : 1, 'rgba(0,0,0,0)'); ctx.fillStyle = g; ctx.fillRect(right ? x - w : x, y - 13, w, 26); text(s, right ? x - 14 : x + 14, y, 19, '#fff', { it: 1, al: right ? 'right' : 'left', lw: 3 }); }
function overlay(t, s) {
  if (t > 3.0 && t < 50.2) {
    bar(60, 500, hpA(t) / 100, false, Math.max(hpA(t), hpA(t - 0.5)) / 100); bar(720, 500, hp(t) / 100, true, Math.max(hp(t), hp(t - 0.5)) / 100);
    text(HERO, 62, 76, 20, '#fff', { al: 'left', it: 1 }); text(FOE, 1218, 76, 20, '#fff', { al: 'right', it: 1 });
        text(String(Math.max(0, 99 - Math.floor(Math.max(0, s - 1.2)))), 640, 48, 46, '#fff', { it: 1 });
    const meter = Math.min(1, t < 40 ? Math.max(0, t - 5) / 32 : 0); ctx.fillStyle = '#160b22'; ctx.fillRect(58, 668, 304, 10); ctx.fillStyle = meter >= 1 && Math.floor(t * 8) % 2 ? '#ffffff' : '#39a0ff'; ctx.fillRect(60, 670, 300 * meter, 6); text('氣', 40, 672, 20, '#8fd0ff');
  }
  const pop = (a, d) => t >= a && t < a + d ? Math.min(1, (t - a) / 0.12) : 0;
  let k; if ((k = pop(3.1, 0.75))) text('ROUND 1', 640, 320, 110 * (1.6 - 0.6 * k), '#ffe66d', { it: 1 }); if ((k = pop(3.95, 0.8))) text('FIGHT!', 640, 320, 140 * (1.6 - 0.6 * k), '#ff5a3c', { it: 1 });
  const [n, age] = combo(t); if (n > 1 && t < KO) { const z = 1 + 0.5 * Math.max(0, 1 - age / 0.12); text(String(n), 116, 160, 58 * z, '#fff', { it: 1, al: 'right' }); text('HIT COMBO!', 124, 168, 26, '#fff', { it: 1, al: 'left' }); ctx.fillStyle = 'rgba(255,255,255,0.8)'; ctx.fillRect(40, 190, 240, 2); }
  const big = HITS.filter((h) => h.size >= 1.3 && t >= h.t && t < h.t + 0.9).slice(-1)[0]; if (big) { const A = big.by === 'A'; tag('CRITICAL HIT', A ? 0 : W, 214, !A, '#c02038'); if (!A === false && big.size >= 1.4) tag('FATAL STUN', W, 214, true, '#b8860b'); }
  for (const [a, name, d] of CALLS) if ((k = pop(a, d))) { ctx.globalAlpha = Math.min(1, (a + d - t) / 0.2); text(name, 800 - 260 * (1 - k), 660, name.length > 5 ? 60 : 54, '#fff', { it: 1, st: '#a01f3a' }); ctx.globalAlpha = 1; }
  if (t > KO + 1.5 && t < KO + 3.6) { const u = Math.min(1, (t - KO - 1.5) / 0.15); text('K.O.', 800, 200, 190 * (1.8 - 0.8 * u), '#ff4a3c', { it: 1, st: '#fff3d0' }); }
  if (t > 51.2 && t < 55.2) text(`${HERO} WINS`, 640, 600, 92, '#ffe66d', { it: 1 });
  if (s > SECONDS - 0.5) { ctx.fillStyle = `rgba(8,4,16,${(s - SECONDS + 0.5) * 1.8})`; ctx.fillRect(0, 0, W, H); }
}
function ink(t) {                                               // 氣勢線：超必殺的停格、收尾的閃光
  if (t > FREEZE[0] - 0.4 && t < 40.3) { const r = rnd(Math.floor(t * 15)); ctx.fillStyle = 'rgba(190,225,255,0.5)'; for (let i = 0; i < 70; i++) { const a = r() * 6.283, d = 400 + 140 * r(), w = 0.004 + 0.012 * r(); ctx.beginPath(); ctx.moveTo(640 + Math.cos(a) * d, 360 + Math.sin(a) * d); ctx.lineTo(640 + Math.cos(a - w) * 900, 360 + Math.sin(a - w) * 900); ctx.lineTo(640 + Math.cos(a + w) * 900, 360 + Math.sin(a + w) * 900); ctx.fill(); } }
  for (const [a, d] of [[38.5, 0.25], [KO, 0.3]]) if (t >= a && t < a + d) { ctx.fillStyle = `rgba(255,255,255,${0.85 * (1 - (t - a) / d)})`; ctx.fillRect(0, 0, W, H); }
}
const koWarp = (t) => t > SLOW[0] && t < SLOW[1] ? SLOW[0] + (t - SLOW[0]) * 0.45 : t >= SLOW[1] && t < 48.6 ? SLOW[0] + (SLOW[1] - SLOW[0]) * 0.45 + (t - SLOW[1]) * (48.6 - SLOW[0] - (SLOW[1] - SLOW[0]) * 0.45) / (48.6 - SLOW[1]) : t;
const STOPS = [[5.95, .06, .2], [6.65, .08, .3], [7.25, .16, .5], [12.38, .12, .4], [15.4, .1, .28], [15.85, .06, .18], [16.2, .1, .28], [17.1, .18, .6], [18.75, .1, .3], [24.84, .14, .4], [31.3, .1, .3], [31.7, .13, .4], [33.65, .08, .25], [35.1, .18, .5], [42.08, .1, .26], [43.72, .1, .3], [44.1, .12, .4], [44.8, .16, .5]];      // 打中停一下：[秒, 停多久, 到這時趕上]
const warp = (t) => { for (const [a, d, e] of STOPS) if (t > a && t < a + e) { const u = t - a, k = 0.12; return u < d ? a + u * k : a + d * k + (u - d) * (e - d * k) / (e - d); } return koWarp(t); };
const SHUTTER = 1 / 100, quick = (t) => (t > 22.7 && t < 25.1) || HITS.some((h) => t > h.t - 0.14 && t < h.t + 0.16);      // 有人出招的時候：一格疊八個很近的時刻，是模糊不是殘影
function draw(screen) {
  const t = timeline(screen), n = quick(t) ? 8 : 1; let shake = 0;
  for (let i = 0; i < n; i++) {
    const s = warp(t - (i / n) * SHUTTER); fight(s); shake = effects(s);
    for (const [k, l] of lanterns.entries()) l.rotation.z = 0.06 * Math.sin(t * 1.4 + k);
    if (i === 0) cameraAt(t, shake);
    composer.render(); ctx.globalAlpha = 1 / (i + 1); ctx.drawImage(renderer.domElement, 0, 0, W, H); ctx.globalAlpha = 1;
  }
  ink(t); overlay(t, screen);
}

// ---------------------------------------------------------------- 播放和錄影（同 athlete.js）
let clock0 = 0, playing = false;
function loop() { if (!playing) return; const t = ((performance.now() - clock0) / 1000) % SECONDS; draw(t); statusEl.textContent = `播放中 ${t.toFixed(1)} 秒`; requestAnimationFrame(loop); }
function play() { clock0 = performance.now(); if (!playing) { playing = true; loop(); } }
window.__sync = (a, b, run = WHO + '_fighter') => {
  playing = false; for (let i = a; i < b; i++) { draw(i / FPS); const d = atob(out.toDataURL('image/jpeg', 0.93).split(',')[1]), u = new Uint8Array(d.length); for (let k = 0; k < d.length; k++) u[k] = d.charCodeAt(k);
    const x = new XMLHttpRequest(); x.open('POST', `/frame?i=${i}&run=${encodeURIComponent(run)}`, false); x.send(u); } };
function record(i = 0) {
  const n = SECONDS * FPS; if (i >= n) { statusEl.textContent = `錄完了：${n} 格`; window.__done = true; fetch('/done?run=' + encodeURIComponent(params.get('run') || ''), { method: 'POST' }); return; }
  window.__sync(i, Math.min(n, i + 60), params.get('run') || undefined); statusEl.textContent = `錄影中 ${Math.min(n, i + 60)} / ${n} 格`; setTimeout(() => record(i + 60), 0);
}
document.getElementById('play').onclick = play; document.getElementById('rec').onclick = () => record(0);
// 姿勢檢查表：__sheet([秒...]) 把那幾格拼成一張送到 frames/sheet
window.__sheet = (ts, cols = +params.get('cols') || 4) => { playing = false; const c = document.createElement('canvas'), w = cols < 3 ? 960 : 480, h = w * 9 / 16; c.width = cols * w; c.height = Math.ceil(ts.length / cols) * h; const g = c.getContext('2d'); ts.forEach((t, i) => { draw(t); g.drawImage(out, (i % cols) * w, Math.floor(i / cols) * h, w, h); }); return c.toDataURL('image/jpeg', 0.9); };
const load = (f) => new GLTFLoader().loadAsync(f);
Promise.all([load(`assets/${WHO}.glb`), fetch('assets/rival.glb', { method: 'HEAD' }).then((r) => load(r.ok ? 'assets/rival.glb' : `assets/${WHO}.glb`))]).then(([a, b]) => {
  A_ = actor(a.scene, KEYS, false, FACES[WHO]); B_ = actor(b.scene, FOEKEYS, true, FACES[WHO === 'gemini' ? 'chatgpt' : 'gemini']);
  A_.cloth = tails(scene, A_, { color: '#123a8c', trim: '#d9b04a', panels: [{ x: 0, w: .075, y: .975, z: .115, len: .52 }, { x: 0, w: .095, y: .975, z: -.14, len: .6 }] });
  B_.cloth = tails(scene, B_, { color: '#15161b', trim: '#a01424', panels: [{ x: -.085, w: .07, y: .975, z: -.135, len: .62 }, { x: .085, w: .07, y: .975, z: -.135, len: .62 }] });
  boots(A_, { color: 0xd8dce4, trim: 0xb8862a, sole: 0x3a3f4c }); boots(B_, { color: 0x1a1b21, trim: 0x8a1020, sole: 0x0c0c0f }); spacing({ use: (m) => { space = m; }, A: A_, B: B_, applyAt, strike, where, HITS, from: CUTS[0][0] - .2, to: CUTS[CUTS.length - 1][1], cuts: CUTS });
  bracelets(A_); bracelets(B_); if (params.get('sheet')) console.log(JSON.stringify(space.report)); window.__ready = true; window.__draw = draw; statusEl.textContent = '載入完成';
  if (params.get('sheet')) { const x = new XMLHttpRequest(); x.open('POST', '/frame?i=0&run=sheet', false); const d = atob(window.__sheet(params.get('sheet').split(',').map(Number)).split(',')[1]), u = new Uint8Array(d.length); for (let k = 0; k < d.length; k++) u[k] = d.charCodeAt(k); x.send(u); fetch('/done?run=sheet', { method: 'POST' }); }
  else if (params.get('t')) draw(+params.get('t')); else if (params.get('record') === '1') record(0); else play();
}).catch((e) => { statusEl.textContent = '載入失敗（assets/ 裡要有這個 avatar 的 GLB）：' + e; window.__error = String(e); console.error(e); });
