// 格鬥 demo：老街的夜市，rigged GLB 用自己的骨架打 30 秒的中國功夫腿法（連環拳、百裂腳、後旋踢、掃堂腿、昇天踢），對手是另一個 avatar（assets/rival.glb；沒有就用她自己），穿黑紅的戰鬥服，兩邊有來有回：會擋、會躲、會反擊，兩邊都會被打倒。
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
import { buns } from './buns.js';
import { closeups, closeUp, ramp } from './closeup.js';
import { spacing } from './contact.js';
import { footing } from './footing.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { depthOfField } from './lens.js';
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
const composer = new EffectComposer(renderer, new THREE.WebGLRenderTarget(W * PX, H * PX, { type: THREE.HalfFloatType, samples: 4 })); const ao = occlusion(scene, camera, W * PX, H * PX, { radius: .4 }), dof = depthOfField(ao, camera, W * PX, H * PX), PLAIN = params.get('lens') === '0';      // 背景退焦、亮的地方一圈光暈（?lens=0 關掉）
composer.addPass(new RenderPass(scene, camera)); composer.addPass(ao); if (!PLAIN) { composer.addPass(dof); composer.addPass(new UnrealBloomPass(new THREE.Vector2(W * PX / 2, H * PX / 2), .22, .55, .92)); } composer.addPass(new OutputPass());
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
  win: { ...leg(L, 2, 4, { out: 10 }), ...leg(R, 2, 4, { out: 10 }), ...arm(L, 98, 12, 8, 40), ...arm(R, 98, 12, 8, 40), Spine2: [[X, -8]], Neck: [[X, -4]], open: 1 },
  winUp: { ...leg(L, -6, 70, { foot: 30 }), ...leg(R, -14, 88, { foot: 30 }), ...arm(L, 104, 10, 6, 40), ...arm(R, 104, 10, 6, 40), Spine2: [[X, -10]], Neck: [[X, -8]], open: 1 },
  winLow: { ...leg(L, 46, 82), ...leg(R, 46, 82), Spine: [[X, 14]], ...arm(L, -62, 30, 125), ...arm(R, -62, 30, 125) },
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
const call = (t, name, d = 2, by = 'A') => CALLS.push([t, name, d, by]);
// 兩邊有來有回：A 是她，B 是對手，同一套招兩邊都能用。x 往對方的方向 dir；yaw 面向對方 face；側踢的面向 side
const WHO_ = { A: { go: at, now: () => last, dir: 1, face: 72, side: 12, spin: [-215, -348, -288] }, B: { go: fat, now: () => flast, dir: -1, face: -72, side: -168, spin: [-377, -528, -432] } };
const REEL = { head: ['hurtHi', 'hurtHi2'], chest: ['hurtMid', 'bent'], leg: ['hurtLow', 'hurtLow'] }, reel = { A: { n: 0, t: -9, pose: 'guard' }, B: { n: 0, t: -9, pose: 'guard' } };
function struck(v, t, part, x, o = {}) {                         // v 挨一下：從上一下的樣子接著往後折，被推到 x
  const w = WHO_[v], r = reel[v], was = t - r.t < 0.28 ? r.pose : t - r.t < 0.7 ? 'daze' : o.from || 'guard';
  w.go(t, was, { yaw: w.face, hip: t - r.t < 0.2 ? w.now().hip : undefined }); r.pose = o.pose || REEL[part][r.n++ % 2];
  w.go(t + 0.06, r.pose, { x, snap: 1, yaw: w.face + (o.turn || 0), hip: o.hip }); if (o.hip) w.go(t + 0.24, 'daze2', { yaw: w.face }); r.t = t; }
function land(by, t, limb, part, d, size, x, o) { hit(t, limb, part, d, size, by); struck(by === 'A' ? 'B' : 'A', t, part, x, o); }                // by 打中對方，對方退到 x
function guard(by, t, limb, x) { const v = by === 'A' ? 'B' : 'A', w = WHO_[v]; HITS.push({ t, limb, part: 'guard', d: 0, size: 0.6, by, block: 1 }); w.go(t - 0.1, 'block', { snap: 1 }); w.go(t + 0.07, 'block', { x, snap: 1 }); }      // 對方擋住
function whirl(by, t, x) { const w = WHO_[by], [a, b] = w.spin; w.go(t - 0.3, 'coil', { x: x - 0.1 * w.dir, yaw: w.face }); w.go(t - 0.12, 'sideCh', { yaw: a, linear: 1, x: x - 0.04 * w.dir }); w.go(t, 'side', { yaw: b, snap: 1, x }); w.go(t + 0.12, 'side', { yaw: b }); w.go(t + 0.34, 'guard', { yaw: w.spin[2] }); w.go(t + 0.35, 'guard', { yaw: w.face }); }      // 轉一圈的後旋踢
at(0, 'rest', { yaw: 10 }); at(1.2, 'rest'); at(1.8, 'bow'); at(2.8, 'bow'); at(3.4, 'guard', { yaw: 72 });
fat(0, 'rest', { yaw: -40 }); fat(1.2, 'rest'); fat(1.9, 'bow', { yaw: -60 }); fat(2.8, 'bow'); fat(3.4, 'guard', { yaw: -72 });
for (let i = 0; i < 4; i++) { at(3.8 + i * 0.35, i % 2 ? 'guard' : 'guard2'); fat(3.9 + i * 0.37, i % 2 ? 'guard' : 'guard2'); }
// 一：試探。她的刺拳被擋、直拳打中；對手一勾一直打回來；她一腳側踢
call(5.9, '連環拳', 1.4); at(5.3, 'walk', { x: -0.4 }); at(5.7, 'guard', { x: 0.45 }); fat(5.3, 'guard2'); fat(5.6, 'guard', { x: 1.15 });
at(5.95, 'jab', { snap: 1 }); guard('A', 5.95, 'LeftHand', 1.18); at(6.12, 'guard', { x: 0.52 }); at(6.3, 'cross', { snap: 1, x: 0.58 }); land('A', 6.3, 'RightHand', 'head', 3, 1.1, 1.25);
fat(6.55, 'hookCh', { x: 1.15 }); at(6.5, 'guard', { x: 0.52 }); fat(6.75, 'hook', { snap: 1, x: 1.08 }); land('B', 6.75, 'LeftHand', 'head', 3, 1.1, 0.42); fat(6.95, 'guard', { x: 1.02 }); fat(7.1, 'cross', { snap: 1, x: 0.96 }); land('B', 7.1, 'RightHand', 'chest', 3, 1.2, 0.3); fat(7.35, 'guard', { x: 1.1 });
at(7.4, 'sideCh', { x: 0.3, yaw: 12 }); at(7.58, 'side', { snap: 1, x: 0.34 }); land('A', 7.58, 'LeftFoot', 'chest', 4, 1.5, 1.6); at(7.8, 'side'); at(8.0, 'sideCh'); at(8.2, 'guard', { yaw: 72 }); fat(8.1, 'daze', { x: 1.85 });
// 二：對手的回合。她高踢落空，對手低拳、上勾拳、百裂腳、後旋踢；她蹲過一腳，上勾拳、勾拳、掃堂腿
at(13.4, 'guard', { x: 0.35 }); fat(13.4, 'guard', { x: 1.5 }); at(13.65, 'chamber', { x: 0.45 }); at(13.85, 'kickHigh', { snap: 1, x: 0.5 }); fat(13.6, 'guard2', { x: 1.45 }); fat(13.78, 'low', { snap: 1 }); fat(13.95, 'coil', { x: 1.3 }); at(14.05, 'guard');
fat(14.15, 'lowPunch', { snap: 1, x: 1.15 }); land('B', 14.15, 'RightHand', 'chest', 3, 1.1, 0.42); fat(14.32, 'coil', { x: 1.08 }); fat(14.5, 'upper', { snap: 1, x: 1.0 }); land('B', 14.5, 'RightHand', 'head', 4, 1.4, 0.32, { pose: 'hurtUp', hip: 1.08 });
call(14.6, '百裂腳', 1.6, 'B'); fat(14.75, 'chamber', { x: 1.2 }); at(14.8, 'guard', { x: 0.28 });
['kickMid', 'kickHigh', 'kickMid'].forEach((k, i) => { const t = 14.98 + i * 0.22; fat(t - 0.08, 'chamber', { x: 1.2 - i * 0.06 }); fat(t, k, { snap: 1 }); if (i) land('B', t, 'LeftFoot', i === 1 ? 'head' : 'chest', 2, 0.9, 0.24 - i * 0.05); else guard('B', t, 'LeftFoot', 0.24); fat(t + 0.07, k); });
whirl('B', 15.9, 0.95); at(15.7, 'daze'); land('B', 15.9, 'LeftFoot', 'head', 5, 1.6, -0.12, { pose: 'hurtHi2', turn: -40 }); at(16.25, 'daze2', { x: -0.2, yaw: 72 }); at(16.55, 'daze');
fat(16.45, 'walk', { x: 0.85 }); fat(16.6, 'chamber', { x: 0.75 }); fat(16.8, 'kickHigh', { snap: 1 }); at(16.72, 'low', { snap: 1, x: -0.12 }); at(16.9, 'coil', { x: 0.1 }); fat(16.95, 'guard');       // 蹲過去
at(17.05, 'upper', { snap: 1, x: 0.26 }); land('A', 17.05, 'RightHand', 'head', 4, 1.5, 0.85, { pose: 'hurtUp', hip: 1.1 }); at(17.3, 'hookCh', { x: 0.3 }); at(17.46, 'hook', { snap: 1, x: 0.34 }); land('A', 17.46, 'LeftHand', 'head', 2, 1, 0.95);
at(17.75, 'guard', { x: 0.25 }); fat(17.8, 'guard', { x: 0.92 }); fat(17.98, 'cross', { snap: 1, x: 0.85 }); guard('B', 17.98, 'RightHand', 0.2); fat(18.2, 'guard');       // 對手的直拳被擋
at(18.3, 'low', { x: 0.2 }); call(18.4, '掃堂腿', 1.1); at(18.55, 'sweep', { snap: 1 }); hit(18.55, 'LeftFoot', 'leg', 4, 1.2); at(18.9, 'low'); at(19.3, 'guard');
fat(18.55, 'guard'); fat(18.75, 'trip', { x: 1.2, hip: 0.6, snap: 1 }); fat(19.0, 'lie', { x: 1.35, hip: 0.11 }); FALLS.push([19.0, 1.4]); fat(20, 'lie', { hip: 0.11 }); fat(20.6, 'guard', { x: 2.4 });
// 三：對手衝過來一腿一拳，第三下躲開；她直拳，對手再一腿；她下壓腿接天昇腳
at(30.4, 'low', { x: 0.5 }); at(30.8, 'guard'); at(31.15, 'guard2'); fat(30.3, 'guard'); fat(30.7, 'low'); fat(30.95, 'dash', { x: 1.9 }); fat(31.15, 'chamber', { x: 1.5 }); fat(31.3, 'kickMid', { snap: 1 }); land('B', 31.3, 'LeftFoot', 'chest', 4, 1.3, 0.35);
fat(31.5, 'guard', { x: 1.1 }); fat(31.7, 'cross', { x: 1.02, snap: 1 }); land('B', 31.7, 'RightHand', 'head', 3, 1.2, 0.1); fat(31.95, 'guard'); fat(32.15, 'chamber', { x: 1.05 }); fat(32.35, 'kickHigh', { snap: 1 }); at(32.1, 'daze'); at(32.28, 'low', { snap: 1 }); fat(32.6, 'guard2', { x: 1.0 });
at(32.55, 'low', { x: 0.2 }); at(32.7, 'guard', { x: 0.35 }); at(32.85, 'jab', { snap: 1 }); guard('A', 32.85, 'LeftHand', 1.02); at(33.0, 'guard', { x: 0.4 }); at(33.2, 'cross', { snap: 1, x: 0.45 }); land('A', 33.2, 'RightHand', 'head', 3, 1.1, 1.15); at(33.4, 'guard');
fat(33.42, 'chamber', { x: 1.15 }); fat(33.6, 'kickMid', { snap: 1 }); land('B', 33.6, 'LeftFoot', 'chest', 4, 1.2, 0.25); fat(33.8, 'guard', { x: 1.15 }); at(33.9, 'chamber', { x: 0.32 });
at(34.08, 'axe', { snap: 1, x: 0.42 }); land('A', 34.08, 'LeftFoot', 'head', 4, 1.4, 1.2); at(34.35, 'low', { x: 0.55 }); call(34.4, '天昇腳', 1.4); fat(34.5, 'daze2', { x: 1.25 });
at(34.65, 'rise1', { hip: 1.15, x: 0.62, snap: 1 }); hit(34.65, 'LeftFoot', 'chest', 5, 1.6); at(34.95, 'rise2', { hip: 1.5, x: 0.68, snap: 1 }); at(35.3, 'jump', { hip: 1.3, x: 0.4 }); at(35.75, 'low', { x: 0.1 }); at(36.2, 'guard');
fat(34.65, 'daze2'); fat(34.88, 'fly', { x: 1.6, hip: 1.35, snap: 1 }); fat(35.25, 'fall', { x: 2.0, hip: 1.0 }); fat(35.55, 'lie', { x: 2.2, hip: 0.11 }); FALLS.push([35.55, 2.25]); fat(36.9, 'lie', { hip: 0.11 }); fat(37.4, 'sit', { hip: 0.2 }); fat(37.9, 'low', { x: 2.0 }); fat(38.4, 'guard', { x: 1.8 }); fat(39.6, 'guard2'); fat(40.3, 'guard', { x: 1.75 });
// 四：她的奧義打到一半，對手蹲過高踢，掃倒她；起身，互換一拳；最後對手掃腿，她跳過去
at(37.0, 'walk', { x: -0.8 }); at(37.5, 'guard', { x: -1.2 }); at(38.2, 'charge'); at(40.2, 'charge'); call(38.6, '奧義・鳳翼扇', 2.2); at(40.35, 'dash', { x: -0.9, snap: 1 }); at(40.65, 'dash', { x: 0.5 }); at(40.75, 'chamber', { x: 0.75 });
['kickMid', 'kickLow', 'kickHigh', 'kickMid'].forEach((k, i) => { const t = 40.85 + i * 0.2, x = 0.78 + i * 0.05; if (i) at(t - 0.07, 'chamber', { x }); at(t, k, { x, snap: 1 }); if (i) land('A', t, 'LeftFoot', ['', 'leg', 'head', 'chest'][i], 2, 1, x + 1.0); else guard('A', t, 'LeftFoot', x + 1.0); at(t + 0.07, k, { x }); });
at(41.7, 'chamber', { x: 1.0 }); at(41.9, 'kickHigh', { snap: 1 }); fat(41.65, 'daze', { x: 1.95 }); fat(41.82, 'low', { snap: 1, x: 1.9 }); fat(42.0, 'low', { x: 1.8 }); call(42.0, '掃堂腿', 1.1, 'B'); at(42.02, 'chamber'); at(42.14, 'guard2');
fat(42.15, 'sweep', { snap: 1, x: 1.75 }); hit(42.15, 'LeftFoot', 'leg', 5, 1.5, 'B'); at(42.16, 'guard2'); at(42.35, 'trip', { x: 0.85, hip: 0.6, snap: 1 }); at(42.6, 'lie', { x: 0.75, hip: 0.11 }); FALLS.push([42.6, 0.7]); at(42.85, 'lie', { hip: 0.11 }); at(43.1, 'sit', { hip: 0.2 }); at(43.35, 'low', { x: 0.9 });
fat(42.5, 'low'); fat(42.9, 'guard', { x: 2.1 }); fat(43.25, 'dash', { x: 1.95 }); fat(43.42, 'chamber', { x: 1.85 }); fat(43.58, 'kickMid', { snap: 1 }); guard('B', 43.58, 'LeftFoot', 0.88); fat(43.75, 'hookCh', { x: 1.6 }); fat(43.92, 'hook', { snap: 1, x: 1.5 }); land('B', 43.92, 'LeftHand', 'head', 4, 1.2, 0.85); fat(44.15, 'guard', { x: 1.48 });
at(44.18, 'coil', { x: 0.9 }); fat(44.25, 'hookCh', { x: 1.5 }); at(44.42, 'cross', { snap: 1, x: 0.95 }); fat(44.42, 'cross', { snap: 1, x: 1.45 }); hit(44.42, 'RightHand', 'head', 4, 1.6); hit(44.42, 'RightHand', 'head', 4, 1.6, 'B');      // 同時打中
at(44.5, 'cross'); fat(44.5, 'cross'); at(44.6, 'hurtHi', { x: 0.75, snap: 1 }); fat(44.6, 'hurtHi', { x: 1.75, snap: 1 }); at(45.0, 'daze'); fat(45.0, 'daze', { x: 1.85 }); fat(45.3, 'low', { x: 1.8 });
const KO = 45.9; at(45.28, 'coil', { x: 0.85 }); at(45.5, 'jump', { hip: 1.25, x: 0.85 }); fat(45.5, 'sweep', { snap: 1, x: 1.75 }); fat(45.68, 'low'); fat(45.82, 'guard', { x: 1.9 });
at(45.75, 'sideCh', { hip: 1.4, yaw: -215, linear: 1, x: 0.95 }); at(KO, 'side', { hip: 1.28, yaw: -348, snap: 1, x: 1.05 }); hit(KO, 'LeftFoot', 'head', 99, 2.0);      // 跳過掃腿，轉一圈踢出去，落地蹲住，站起來背對
at(KO + 0.18, 'side', { hip: 1.22, x: 1.12 }); at(KO + 0.42, 'land', { x: 1.25, yaw: -320 }); at(47.5, 'land'); at(48.3, 'low', { yaw: -350 }); at(49.2, 'rest', { yaw: -340 }); last.yaw = 20; at(49.21, 'rest', { yaw: 20 });
fat(KO, 'guard'); fat(KO + 0.06, 'hurtHi', { x: 2.05, snap: 1 }); fat(KO + 0.36, 'fly', { x: 2.55, hip: 1.12, yaw: -100 }); fat(KO + 0.72, 'fall', { x: 3.1, hip: 0.6 }); fat(KO + 0.92, 'lie', { x: 3.4, hip: 0.11 }); FALLS.push([KO + 0.92, 3.45]); fat(KO + 1.08, 'lie', { x: 3.55, hip: 0.28 }); fat(KO + 1.24, 'lie', { x: 3.7, hip: 0.11 }); FALLS.push([KO + 1.24, 3.75]); fat(60, 'lie', { hip: 0.11 });
at(50.6, 'rest', { yaw: 20, x: 1.15 }); at(51.0, 'winLow', { yaw: 12 });                                               // 贏了：跳起來
for (let i = 0; i < 3; i++) { at(51.35 + i * 0.75, 'winUp', { hip: 1.28 }); at(51.75 + i * 0.75, 'winLow'); }
at(53.9, 'win'); at(55.4, 'win'); for (let i = 0; i < 6; i++) at(55.9 + i * 0.4, i % 2 ? 'wave2' : 'wave', { yaw: 6 }); at(58.6, 'win'); at(60, 'win');
// 片子只放時間表的這幾段，接起來 30 秒（make_audio.py 的 FIGHT_CUTS 要一樣）；沒放的那幾段打中的不算
const CUTS = [[3.0, 4.7], [5.3, 8.2], [13.5, 19.5], [30.6, 35.9], [38.4, 49.4], [51.0, 54.1]];
const timeline = (s) => { for (const [a, b] of CUTS) { if (s < b - a) return a + s; s -= b - a; } return CUTS[CUTS.length - 1][1]; };
KEYS.sort((a, b) => a[0] - b[0]); FOEKEYS.sort((a, b) => a[0] - b[0]); HITS.sort((a, b) => a.t - b.t); HITS.splice(0, HITS.length, ...HITS.filter((h) => CUTS.some(([a, b]) => h.t >= a && h.t < b)));
const health = (by, left) => { const hs = HITS.filter((h) => h.by === by && h.d < 50), k = (100 - left) / hs.reduce((s, h) => s + h.d, 0); return (t) => 100 - k * hs.reduce((s, h) => s + (h.t <= t ? h.d : 0), 0); };
const hpB = health('A', 10), hpA = health('B', 14), hp = (t) => t >= KO ? 0 : hpB(t);      // 兩邊都打到快沒血
function combo(t, by) { let n = 0, lt = -9; for (const h of HITS) { if (h.by !== by || h.block) continue; if (h.t > t) break; n = h.t - lt < 0.75 ? n + 1 : 1; lt = h.t; } return t - lt < 0.9 ? [n, t - lt] : [0, 9]; }
// 收尾那一腿放慢：畫面的時間 → 動作的時間
const SLOW = [KO - 0.1, KO + 1.6];
const FREEZE = [38.9, 40.0];

// ---------------------------------------------------------------- 骨架
const FEET = ['LeftFoot', 'RightFoot', 'LeftToeBase', 'RightToeBase'], q1 = new THREE.Quaternion(), q2 = new THREE.Quaternion(), v1 = new THREE.Vector3(); let A_ = null, B_ = null, space = null;      // A_ 她、B_ 對手
const V = () => new THREE.Vector3(), Q = () => new THREE.Quaternion();
const quat = (turns) => { const q = new THREE.Quaternion(); for (const [a, d] of turns || []) q.premultiply(q1.setFromAxisAngle(v1.set(...a), THREE.MathUtils.degToRad(d))); return q; };
const ease = (u) => u * u * u * (u * (u * 6 - 15) + 10), fast = (u) => 1 - (1 - u) ** 3;
// 臉：照片自己的顏色為主，場景的燈只照四成（全照的話，額頭會照出皺紋、臉色發灰，看起來老）；皮膚亮一點、暖一點，臉頰粉一點
const YOUNG = `{ float f = smoothstep(1.37, 1.41, vR.y) * (1. - suitOn) * smoothstep(-.03, .01, vR.z); vec3 ph = texture2D(emissiveMap, vEmissiveMapUv).rgb; float skin = f * smoothstep(.10, .26, ph.r) * smoothstep(.0, .12, ph.r - ph.b + .08);
  diffuseColor.rgb *= 1. - .6 * f; totalEmissiveRadiance = mix(totalEmissiveRadiance, ph * .74, f); totalEmissiveRadiance *= mix(vec3(1.), vec3(1.14, 1.06, 1.03), skin);
  float bl = exp(-(pow(abs(vR.x - fM.x) - .046, 2.) + pow((vR.y - fE.y + .036) * 1.25, 2.)) / .00036) * skin; totalEmissiveRadiance *= mix(vec3(1.), vec3(1.08, .86, .87), bl * .75); }`;
// 照片貼圖換成吃光的材質（場景的燈和影子照到人）；留一點自己的亮，臉才不會黑。對手的戰鬥服照綁骨架時的座標畫（只在這一頁，GLB 不動）
function lit(m, foe, face) {
  const n = new THREE.MeshStandardMaterial({ map: m.map, side: m.side, roughness: 0.72, metalness: 0, emissive: 0xffffff, emissiveMap: m.map, emissiveIntensity: 0.3 });
  n.onBeforeCompile = (s) => { if (face) faced(s, face);
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vR;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvR = position;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vR; float suitOn, legOn;').replace('#include <color_fragment>', `#include <color_fragment>
      suitOn = legOn = 0.; if (vR.y < .405) discard; ${foe ? '' : `{ vec3 c = diffuseColor.rgb; float ax = abs(vR.x), y = vR.y, ny = y - 1.355 - .42 * ax, arm = smoothstep(.168, .172, ax) * step(1.1, y), glove = smoothstep(.40, .403, ax) * smoothstep(.535, .532, ax) * step(1.1, y);
        float on = max(smoothstep(.002, -.002, ny) * (1. - arm), glove); vec3 blue = vec3(.020, .20, .74), gold = vec3(.95, .62, .14), white = vec3(.86, .88, .92), k = blue;
        float sash = .10 * (1.36 - y); k = mix(k, white, smoothstep(.034, .032, abs(vR.x - sash)) * step(.995, y) * step(0., vR.z)); k = mix(k, gold, smoothstep(.006, .004, abs(abs(vR.x - sash) - .035)) * step(.995, y) * step(0., vR.z));
        k = mix(k, gold, smoothstep(.007, .005, abs(ny + .007))); k = mix(k, white, smoothstep(.030, .027, abs(y - .985))); k = mix(k, gold, smoothstep(.006, .004, abs(abs(y - .985) - .030)));
        float fb = smoothstep(-.06, .03, vR.z + .01), hem = mix(.762 + .34 * ax, .772 + .62 * ax + .9 * ax * ax, fb), leg = smoothstep(hem + .002, hem - .002, y) * step(.40, y) * step(ax, .4);
        k = mix(k, gold, smoothstep(.012, .009, y - hem) * step(y, .97)); on = max(on, smoothstep(1.03, 1.02, y) * step(ax, .4)); k = mix(k, vec3(.66, .39, .27), leg); legOn = leg;
        k = mix(k, white, glove); k = mix(k, gold, glove * smoothstep(.007, .005, abs(ax - .41)));
        diffuseColor.rgb = mix(c, k, on); suitOn = on; }`} if (${foe ? 'true' : 'false'}) { vec3 c = diffuseColor.rgb; float ax = abs(vR.x), y = vR.y, ny = y - 1.372 - .42 * ax, arm = smoothstep(.17, .18, ax) * step(1.1, y), hand = smoothstep(.50, .504, ax) * step(1.1, y);
        float cloth = smoothstep(1.47, 1.45, y) * smoothstep(.27, .24, ax) * smoothstep(.74, .66, c.g / max(c.r, .001)) * smoothstep(-.015, .005, c.b - c.g), on = max(max(smoothstep(.002, -.002, ny), arm), cloth) * (1. - hand);
        vec3 red = vec3(.82, .030, .055), white = vec3(.90, .87, .82), gold = vec3(.95, .62, .14), k = red;
        k = mix(k, white, smoothstep(.040, .036, ax) * step(.98, y) * (1. - arm)); k = mix(k, gold, smoothstep(.005, .003, abs(ax - .040)) * step(.98, y) * (1. - arm)); k = mix(k, white, step(.40, ax) * arm);
        k = mix(k, gold, max(smoothstep(.02, .017, abs(y - .985)) * (1. - arm), smoothstep(.006, .004, abs(ny + .006)) * (1. - arm)));
        float fb = smoothstep(-.06, .03, vR.z + .01), hem = mix(.762 + .34 * ax, .772 + .62 * ax + .9 * ax * ax, fb), leg = smoothstep(hem + .002, hem - .002, y) * step(.38, y) * step(ax, .4);
        k = mix(k, white, smoothstep(.012, .009, y - hem) * step(y, .97)); on = max(on, smoothstep(1.03, 1.02, y) * step(ax, .4)); k = mix(k, vec3(.68, .42, .30), leg); legOn = leg;
        diffuseColor.rgb = mix(c, k, on); suitOn = on; }`)
      .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\n{ float cloth = suitOn * (1. - legOn), sweat = .5 + .5 * sin(vR.x * 61. + sin(vR.y * 47.) * 2.) * sin(vR.y * 53. + vR.z * 40.); roughnessFactor = mix(mix(.60, .44, sweat), .70, cloth); }')
      .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\ntotalEmissiveRadiance *= (1. - suitOn) * (1. + .9 * smoothstep(1.36, 1.42, vR.y));\ntotalEmissiveRadiance += diffuseColor.rgb * .22 * legOn;\n{ float cloth = suitOn * (1. - legOn), rim = pow(1. - clamp(dot(normalize(normal), normalize(vViewPosition)), 0., 1.), 3.); totalEmissiveRadiance += rim * mix(vec3(.16, .045, .02), diffuseColor.rgb * .5 + .04, cloth); }\n' + (face ? YOUNG : '')); };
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
const PART = { head: ['Head', 0.04, 0.10], chest: ['Spine1', 0.05, 0.13], leg: ['LeftLeg', 0.02, 0.06], top: ['Head', 0.2, 0.02], guard: ['LeftForeArm', 0.02, 0.06] };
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
  if (!a.face) return; const by = a === A_ ? 'B' : 'A'; let p = 0; for (const h of HITS) { const d = t - h.t; if (h.by === by && !h.block && d >= -0.02 && d < 0.5) p = Math.max(p, Math.min(1, (d + 0.02) / 0.05) * Math.min(1, (0.5 - d) / 0.25)); }
  if (a === B_ && t > KO) p = Math.max(p, Math.min(1, (t - KO) / 0.05) * (t > KO + 2 ? 0.95 : 1)); a.face.pain.value = p; a.face.stern.value = a === A_ && t > 50 ? 0 : 1; }
const SWAY = { head: [['Neck', 9], ['Spine2', 3]], chest: [['Spine1', 5], ['Neck', -5]], leg: [['Spine', 3]], guard: [['Spine2', 2.5]], top: [['Neck', 7]] };
function recoil(t) { for (const h of HITS) { const d = t - h.t; if (d < 0 || d > 0.7) continue; const v = h.by === 'A' ? B_ : A_, k = Math.min(1.6, h.size) * Math.exp(-6 * d) * Math.sin(19 * d) * (h.by === 'A' ? -1 : 1); for (const [n, g] of SWAY[h.part]) spin(v.BONES[n], q2.setFromAxisAngle(v1.set(0, 0, 1), THREE.MathUtils.degToRad(g * k)).clone()); } }      // 挨打之後身體再晃一下才停
let tremble = 0;                                                // 停格的時候，挨打的人抖
function strike(t) { for (const a of [A_, B_]) { const by = a === A_ ? 'A' : 'B', h = HITS.filter((x) => x.by === by && x.limb && t > x.t - 0.08 && t < x.t + 0.12).sort((x, y) => Math.abs(x.t - t) - Math.abs(y.t - t))[0]; if (h) { const u = t < h.t ? (t - h.t + 0.08) / 0.08 : Math.min(1, 1 - (t - h.t - 0.06) / 0.06); reach(a, h, u * u * (3 - 2 * u)); } } }
function fight(t) {
  A_.cloth.remember(t, applyAt); B_.cloth.remember(t, applyAt); mood(A_, t); mood(B_, t); for (const a of [A_, B_]) a.feet?.(t);
  strike(t); recoil(t); if (tremble) { const v = tremble > 0 ? B_ : A_; v.root.position.x += Math.sin(t * 9000) * Math.abs(tremble); v.root.updateMatrixWorld(true); } A_.cloth.drape(t); B_.cloth.drape(t); A_.ribbons(t, Math.abs(xAt(KEYS, t + 0.05) - xAt(KEYS, t - 0.05)) * 10);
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
const sparks = Array.from({ length: 6 }, () => sprite(spark)), puffs = Array.from({ length: 8 }, () => { const s = sprite(puff); s.material.blending = THREE.NormalBlending; s.material.depthTest = true; return s; });
const ringTex = tex(128, 128, (g) => { const k = g.createRadialGradient(64, 64, 34, 64, 64, 63); k.addColorStop(0, 'rgba(255,255,255,0)'); k.addColorStop(0.75, 'rgba(255,240,215,0.9)'); k.addColorStop(1, 'rgba(255,240,215,0)'); g.fillStyle = k; g.fillRect(0, 0, 128, 128); }), airTex = tex(256, 128, (g) => { const r = rnd(21); g.lineCap = 'round'; for (let i = 0; i < 26; i++) { const y = 20 + 88 * r(), x = 10 + 120 * r(), l = 50 + 70 * r(), k = g.createLinearGradient(x, 0, x + l, 0); k.addColorStop(0, 'rgba(255,250,240,0)'); k.addColorStop(0.7, 'rgba(255,250,240,0.35)'); k.addColorStop(1, 'rgba(255,250,240,0)'); g.strokeStyle = k; g.lineWidth = 1 + 3.5 * r(); g.beginPath(); g.moveTo(x, y); g.quadraticCurveTo(x + l / 2, y + (y - 64) * 0.15, x + l, y + (y - 64) * 0.4); g.stroke(); } });
const shock = sprite(ringTex), streak = sprite(airTex); const dropGeo = new THREE.BufferGeometry(); dropGeo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(66 * 3), 3)); const drops = new THREE.Points(dropGeo, new THREE.PointsMaterial({ color: 0xffd8a0, size: 0.018, transparent: true, opacity: 0.85, depthWrite: false })); drops.frustumCulled = false; scene.add(drops);      // 打重時：一圈震波、往後的氣流、飛出去的汗珠
const aura = sprite(soft); aura.material.depthTest = true;
function effects(t) {
  const on = HITS.filter((h) => t >= h.t && t < h.t + 0.16).slice(-6); flash.intensity = 0;
  sparks.forEach((s, i) => { const h = on[i]; s.visible = !!h; if (!h) return; const u = (t - h.t) / 0.16, r = rnd(Math.round(h.t * 1000)); s.position.copy(touch(h)); s.position.z += 0.06; s.scale.setScalar(h.size * (0.22 + 0.4 * u)); s.material.opacity = 1 - u * u; s.material.rotation = r() * 6; flash.position.copy(s.position); flash.position.z += 0.45; flash.intensity = 0.18 * h.size * (1 - u); });
  for (const h of on) if (!h.p) h.p = touch(h);
  const beat = HITS.filter((h) => h.size >= 1.1 && t >= h.t && t < h.t + 0.3).slice(-1)[0]; shock.visible = streak.visible = !!beat; if (beat) { const u = (t - beat.t) / 0.3, dir = beat.by === 'A' ? 1 : -1; shock.position.copy(touch(beat)); shock.position.z += 0.05; shock.scale.setScalar(beat.size * (0.15 + 0.75 * Math.sqrt(u))); shock.material.opacity = 0.22 * (1 - u) ** 2; streak.position.copy(shock.position); streak.position.x += dir * 0.35 * Math.sqrt(u); streak.scale.set(dir * beat.size * (0.5 + 0.5 * u), beat.size * 0.5, 1); streak.material.opacity = 0.65 * (1 - u); }
  { const pa = dropGeo.attributes.position, hs = HITS.filter((h) => h.size > 0.95 && t >= h.t && t < h.t + 0.55).slice(-3); let k = 0; for (const h of hs) { h.p ||= touch(h); const d = t - h.t, r = rnd(Math.round(h.t * 977)), dir = h.by === 'A' ? 1 : -1; for (let i = 0; i < 22; i++, k++) { const vx = dir * (0.6 + 2.2 * r()), vy = 0.2 + 2.2 * r(), vz = (r() - 0.3) * 1.6; pa.setXYZ(k, h.p.x + vx * d, Math.max(0.01, h.p.y + vy * d - 4.9 * d * d), h.p.z + vz * d); } } for (; k < pa.count; k++) pa.setXYZ(k, 0, -9, 0); pa.needsUpdate = true; }
  const dust = [...HITS.filter((h) => h.size > 1.1).map((h) => [h.t, h.p || touch(h), h.size * 0.42]), ...FALLS.map(([a, x]) => [a, new THREE.Vector3(x, 0.15, 0.1), 1.3])].filter(([a]) => t >= a && t < a + 0.7).slice(-8);      // 打重的地方、倒地的地方揚起灰
  puffs.forEach((s, i) => { const d = dust[i]; s.visible = !!d; if (!d) return; const u = (t - d[0]) / 0.7; s.position.copy(d[1]); s.position.y += 0.12 * u; s.scale.setScalar(d[2] * (0.6 + 1.1 * Math.sqrt(u))); s.material.opacity = 0.4 * (1 - u); s.material.rotation = i + u * 0.5; });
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
  [49.6, (s) => ({ pos: [A_.HEAD.x + 0.35, 1.2, 3.9 - 0.22 * s], look: [A_.HEAD.x, 1.32, 0], fov: 32 })],
  [55.3, (s) => ({ pos: [A_.HEAD.x + 0.25, A_.HEAD.y - 0.05, A_.HEAD.z + 2.5 - 0.1 * s], look: [A_.HEAD.x, A_.HEAD.y - 0.15, A_.HEAD.z], fov: 26 })],
  [58.4, (s) => ({ pos: [A_.HIP.x - 1 - s * 0.5, 1.6 + s * 0.6, 5 + s * 1.2], look: [A_.HIP.x, 1.2, 0], fov: 32 })],
];
// 對打的鏡頭：貼近、放低，繞著兩個人慢慢轉，遠就拉開；腳步照 0.35 秒的平均走，不跟著每一下抖
const xAt = (K, t) => { let i = 0; while (i < K.length - 2 && t >= K[i + 1][0]) i++; const u = Math.min(1, Math.max(0, (t - K[i][0]) / (K[i + 1][0] - K[i][0]))); return K[i][2].x + (K[i + 1][2].x - K[i][2].x) * u; };
const calm = (K, t) => { let s = 0; for (let i = -4; i <= 4; i++) s += xAt(K, t + i * 0.09); return s / 9; };
const DUEL = [[3.1, -0.45, 0.05, 0.95, 1], [5.6, 0.15, 0.6, 0.85, 0.95], [8.2, -0.6, -0.35, 1, 1], [13.2, -0.5, -0.1, 0.8, 0.95], [15.15, 0.5, 0.95, 0.7, 0.95], [17.9, -0.75, -0.45, 0.6, 0.95], [19.6, 0.45, 0.1, 1, 1], [22.4, -0.35, 0.3, 0.85, 1], [25.9, 0.65, 0.3, 0.95, 1], [30.5, -0.8, -0.45, 0.8, 0.95], [32.7, 0.3, 0.75, 0.75, 0.95], [35.75, -0.45, -0.1, 1, 1], [40.25, -0.75, -0.35, 0.75, 0.95], [41.95, 0.4, 0.95, 0.65, 0.95], [43.62, -0.85, -0.5, 0.6, 1.08], [45.4, -0.5, -0.5, 0.6, 1]];      // 對打的機位：[從這秒, 開始的角度, 結束的角度（弧度，正的在對手那邊）, 高度, 遠近]
function cameraAt(t, shake) {
  if (!params.get('face') && closeUp(camera, { A: A_.BONES, B: B_.BONES })) return;
  let i = 0; while (i < SHOTS.length - 1 && t >= SHOTS[i + 1][0]) i++;
  const xa = calm(KEYS, t), xb = calm(FOEKEYS, t), mid = (xa + xb) / 2, wide = Math.abs(xb - xa), high = Math.max(0, Math.max(A_.HIP.y, B_.HIP.y) - 1.1), di = Math.max(0, DUEL.findLastIndex((d) => t >= d[0])), [d0, ta, tb, hi, zoom] = DUEL[di], turn = ta + (tb - ta) * Math.min(1, (t - d0) / ((DUEL[di + 1]?.[0] ?? 46) - d0)), far = 3.95 * zoom + 0.6 * Math.max(0, wide - 1) + 2.0 * high;      // 兩個人從頭到腳都在畫面裡
  const c = SHOTS[i][1] ? SHOTS[i][1](t - SHOTS[i][0]) : { pos: [mid + far * Math.sin(turn), hi + 0.3 * high, far * Math.cos(turn)], look: [mid, 0.93 + 0.8 * high, 0], fov: 33 }; const hand = (k, a) => a * (Math.sin(t * 1.7 + k) + 0.6 * Math.sin(t * 3.1 + 2.3 * k)); c.pos[0] += hand(0, .022); c.pos[1] += hand(2, .014); c.look = [c.look[0] + hand(4, .012), c.look[1] + hand(6, .01), c.look[2]];      // 手持的晃動
  if (params.get('face')) { const who = params.get('face') === 'B' ? B_ : A_, f = V().set(Math.sin(+params.get('turn') || 0), 0, Math.cos(+params.get('turn') || 0)).applyQuaternion(who.BONES.Head.getWorldQuaternion(Q()).multiply(who.WINV.Head)); camera.position.copy(who.HEAD).addScaledVector(f, 1.1); camera.fov = 17; camera.updateProjectionMatrix(); camera.lookAt(who.HEAD); return; }      // ?face=A&turn=0.6：看臉
  const r = rnd(Math.round(t * 60) + 9); camera.position.set(c.pos[0] + shake * (r() - 0.5) * 2, c.pos[1] + shake * (r() - 0.5) * 2, c.pos[2]); const punch = HITS.reduce((m, h) => t >= h.t && t < h.t + 0.35 && h.size > 1.2 ? Math.max(m, h.size * (1 - (t - h.t) / 0.35) ** 2) : m, 0); camera.fov = c.fov - 1.6 * punch; camera.updateProjectionMatrix(); camera.lookAt(...c.look); const kick = HITS.reduce((m, h) => { const d = t - h.t; return d >= 0 && d < 0.5 && h.size > 1 ? m + (h.by === 'A' ? 1 : -1) * h.size * Math.exp(-9 * d) * Math.sin(24 * d) : m; }, 0); camera.rotateZ(0.012 * punch + 0.01 * kick); camera.rotateY(-0.008 * kick);      // 打重時鏡頭往前一頓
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
  for (const by of ['A', 'B']) { const [n, age] = combo(t, by); if (n < 2 || t >= KO) continue; const z = 1 + 0.5 * Math.max(0, 1 - age / 0.12), x = by === 'A' ? 0 : W - 320; text(String(n), x + 116, 160, 58 * z, '#fff', { it: 1, al: 'right' }); text('HIT COMBO!', x + 124, 168, 26, '#fff', { it: 1, al: 'left' }); ctx.fillStyle = 'rgba(255,255,255,0.8)'; ctx.fillRect(x + 40, 190, 240, 2); }
  const big = HITS.filter((h) => h.size >= 1.3 && t >= h.t && t < h.t + 0.9).slice(-1)[0]; if (big) { const A = big.by === 'A'; tag('CRITICAL HIT', A ? 0 : W, 214, !A, '#c02038'); if (!A === false && big.size >= 1.4) tag('FATAL STUN', W, 214, true, '#b8860b'); }
  for (const [a, name, d, by] of CALLS) if ((k = pop(a, d))) { ctx.globalAlpha = Math.min(1, (a + d - t) / 0.2); text(name, by === 'B' ? 900 + 260 * (1 - k) : 480 - 260 * (1 - k), 660, name.length > 5 ? 60 : 54, '#fff', { it: 1, st: by === 'B' ? '#a01f3a' : '#1a3f9a' }); ctx.globalAlpha = 1; }
  if (t > KO + 1.5 && t < KO + 3.6) { const u = Math.min(1, (t - KO - 1.5) / 0.15); text('K.O.', 800, 200, 190 * (1.8 - 0.8 * u), '#ff4a3c', { it: 1, st: '#fff3d0' }); }
  if (t > 51.2 && t < 55.2) text(`${HERO} WINS`, 640, 600, 92, '#ffe66d', { it: 1 });
  if (s > SECONDS - 0.5) { ctx.fillStyle = `rgba(8,4,16,${(s - SECONDS + 0.5) * 1.8})`; ctx.fillRect(0, 0, W, H); }
}
function ink(t) {                                               // 氣勢線：超必殺的停格、收尾的閃光
  if (t > FREEZE[0] - 0.4 && t < 40.3) { const r = rnd(Math.floor(t * 15)); ctx.fillStyle = 'rgba(190,225,255,0.5)'; for (let i = 0; i < 70; i++) { const a = r() * 6.283, d = 400 + 140 * r(), w = 0.004 + 0.012 * r(); ctx.beginPath(); ctx.moveTo(640 + Math.cos(a) * d, 360 + Math.sin(a) * d); ctx.lineTo(640 + Math.cos(a - w) * 900, 360 + Math.sin(a - w) * 900); ctx.lineTo(640 + Math.cos(a + w) * 900, 360 + Math.sin(a + w) * 900); ctx.fill(); } }
  for (const [a, d] of [[38.5, 0.25], [KO, 0.3]]) if (t >= a && t < a + d) { ctx.fillStyle = `rgba(255,255,255,${0.85 * (1 - (t - a) / d)})`; ctx.fillRect(0, 0, W, H); }
}
const koWarp = (t) => t > SLOW[0] && t < SLOW[1] ? SLOW[0] + (t - SLOW[0]) * 0.45 : t >= SLOW[1] && t < 48.6 ? SLOW[0] + (SLOW[1] - SLOW[0]) * 0.45 + (t - SLOW[1]) * (48.6 - SLOW[0] - (SLOW[1] - SLOW[0]) * 0.45) / (48.6 - SLOW[1]) : t;
const STOPS = HITS.filter((h) => h.size >= 1.1 && h.d < 50).map((h) => [h.t, 0.11 * Math.min(1.5, h.size), Math.min(0.36 * h.size, (HITS.find((g) => g.t > h.t + 0.01)?.t ?? 99) - h.t - 0.03), h]).filter(([, d, e]) => e > d + 0.08);      // 打中停一下：[秒, 停多久, 到這時趕上]
const warp = (t) => { for (const [a, d, e] of STOPS) if (t > a && t < a + e) { const u = t - a, k = 0.04; return u < d ? a + u * k : a + d * k + (u - d) * (e - d * k) / (e - d); } return koWarp(t); };
const SHUTTER = 1 / 100, quick = (t) => HITS.some((h) => t > h.t - 0.14 && t < h.t + 0.16);      // 有人出招的時候：一格疊八個很近的時刻，是模糊不是殘影
function draw(screen) {
  const t = ramp(timeline(screen)), n = quick(t) ? 8 : 1; let shake = 0;
  for (let i = 0; i < n; i++) {
    const at = t - (i / n) * SHUTTER, s = warp(at), stop = STOPS.find(([a, d]) => at > a && at < a + d); tremble = stop ? (stop[3].by === 'A' ? 1 : -1) * 0.012 * stop[3].size * (1 - (at - stop[0]) / stop[1]) : 0; fight(s); shake = effects(s);
    for (const [k, l] of lanterns.entries()) l.rotation.z = 0.06 * Math.sin(t * 1.4 + k);
    if (i === 0) { cameraAt(t, shake); dof.focus(camera.position.distanceTo(v1.copy(A_.HEAD).lerp(B_.HEAD, .5)), v1.copy(A_.HEAD).sub(B_.HEAD).length()); }
    composer.render(); ctx.globalAlpha = 1 / (i + 1); ctx.drawImage(renderer.domElement, 0, 0, W, H); ctx.globalAlpha = 1;
  }
  ink(t); overlay(t, screen);
  if (params.get('feet')) text(`腳滑（公分／秒） 她 ${A_.feet.report.before}→${A_.feet.report.after}  對手 ${B_.feet.report.before}→${B_.feet.report.after}`, 640, 620, 26, '#fff');      // ?feet=1：腳滑了多少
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
await closeups('fighter');
const load = (f) => new GLTFLoader().loadAsync(f);
Promise.all([load(`assets/${WHO}.glb`), fetch('assets/rival.glb', { method: 'HEAD' }).then((r) => load(r.ok ? 'assets/rival.glb' : `assets/${WHO}.glb`))]).then(([a, b]) => {
  A_ = actor(a.scene, KEYS, false, FACES[WHO]); B_ = actor(b.scene, FOEKEYS, true, FACES[WHO === 'gemini' ? 'chatgpt' : 'gemini']);
  A_.cloth = tails(scene, A_, { color: '#2f86f2', trim: '#ffd45e', panels: [{ x: 0, w: .075, y: .975, z: .115, len: .36 }, { x: 0, w: .095, y: .975, z: -.14, len: .46 }] });
  B_.cloth = tails(scene, B_, { color: '#ee2f45', trim: '#fff3d6', panels: [{ x: -.085, w: .07, y: .975, z: -.135, len: .62 }, { x: .085, w: .07, y: .975, z: -.135, len: .62 }] });
  A_.ribbons = buns(A_, { cloth: 0xf4f4f8, ribbon: 0x2f86f2, gold: 0xffd45e }); boots(A_, { color: 0xffffff, trim: 0xe8a92c, sole: 0x5a6072 }); boots(B_, { color: 0xfff6ea, trim: 0xe02840, sole: 0x7a1826 }); spacing({ use: (m) => { space = m; }, A: A_, B: B_, applyAt, strike, where, HITS, from: CUTS[0][0] - .2, to: CUTS[CUTS.length - 1][1], cuts: CUTS });
  A_.feet = footing(A_, { applyAt, spin, cuts: CUTS, HITS, by: 'A' }); B_.feet = footing(B_, { applyAt, spin, cuts: CUTS, HITS, by: 'B' }); bracelets(A_); bracelets(B_); if (params.get('sheet')) console.log(JSON.stringify(space.report)); window.__ready = true; window.__draw = draw; statusEl.textContent = '載入完成';
  if (params.get('sheet')) { const x = new XMLHttpRequest(); x.open('POST', '/frame?i=0&run=sheet', false); const d = atob(window.__sheet(params.get('sheet').split(',').map(Number)).split(',')[1]), u = new Uint8Array(d.length); for (let k = 0; k < d.length; k++) u[k] = d.charCodeAt(k); x.send(u); fetch('/done?run=sheet', { method: 'POST' }); }
  else if (params.get('t')) draw(+params.get('t')); else if (params.get('record') === '1') record(0); else play();
}).catch((e) => { statusEl.textContent = '載入失敗（assets/ 裡要有這個 avatar 的 GLB）：' + e; window.__error = String(e); console.error(e); });
