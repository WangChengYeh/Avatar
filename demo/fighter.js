// 格鬥 demo：老街的夜市，rigged GLB 用自己的骨架打 60 秒的中國功夫腿法（連環踢、氣功、倒立迴旋踢、踩頭、昇天踢），對手是練功的木人樁。
// 開啟：fighter.html?avatar=gemini|chatgpt      錄影：同 athlete.js；?t=12.5 停在那一秒
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

const W = 1280, H = 720, FPS = 30, SECONDS = 60;
const params = new URLSearchParams(location.search), WHO = params.get('avatar') || 'gemini';
const HERO = 'LUNA', FOE = '木人樁', FOE_X = 1.35;
const statusEl = document.getElementById('status');
const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(1); renderer.setSize(W, H, false); renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
const out = document.createElement('canvas'); out.width = W; out.height = H; document.getElementById('stage').appendChild(out);
const ctx = out.getContext('2d');
const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(30, W / H, 0.1, 120);
function rnd(seed) { let s = seed >>> 0; return () => { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; }; }
function tex(w, h, draw) { const c = document.createElement('canvas'); c.width = w; c.height = h; draw(c.getContext('2d'), w, h); const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; return t; }
const std = (o) => new THREE.MeshStandardMaterial({ roughness: 0.85, ...o }), glow = (o) => new THREE.MeshBasicMaterial({ toneMapped: false, ...o });
function box(w, h, d, m, x, y, z, to = scene) { const b = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), m); b.position.set(x, y, z); b.castShadow = b.receiveShadow = true; to.add(b); return b; }

// ---------------------------------------------------------------- 老街
scene.background = tex(16, 512, (g, w, h) => { const k = g.createLinearGradient(0, 0, 0, h); k.addColorStop(0, '#0b1030'); k.addColorStop(0.55, '#3a2a62'); k.addColorStop(1, '#c4566a'); g.fillStyle = k; g.fillRect(0, 0, w, h); });
scene.add(new THREE.HemisphereLight(0xa8a0e0, 0x50321e, 1.5));
const key = new THREE.DirectionalLight(0xffe2b8, 1.9); key.position.set(-3, 7, 6); key.castShadow = true; key.shadow.mapSize.set(2048, 2048);
Object.assign(key.shadow.camera, { left: -6, right: 6, top: 6, bottom: -6, near: 1, far: 22 }); key.shadow.bias = -0.0005; key.shadow.radius = 5; scene.add(key);
const paving = tex(1024, 1024, (g, w, h) => { const r = rnd(3); g.fillStyle = '#4b443f'; g.fillRect(0, 0, w, h);
  for (let j = 0; j < 8; j++) for (let i = -1; i < 5; i++) { const v = 108 + 34 * r(); g.fillStyle = `rgb(${v},${v * 0.92},${v * 0.83})`; g.fillRect(i * 256 + (j % 2) * 128 + 3, j * 128 + 3, 250, 122); }
  for (let i = 0; i < 9000; i++) { g.fillStyle = `rgba(0,0,0,${0.09 * r()})`; g.fillRect(r() * w, r() * h, 3, 3); } });
paving.wrapS = paving.wrapT = THREE.RepeatWrapping; paving.repeat.set(12, 12);
const ground = new THREE.Mesh(new THREE.PlaneGeometry(48, 48), std({ map: paving })); ground.rotation.x = -Math.PI / 2; ground.receiveShadow = true; scene.add(ground);
const moon = new THREE.Mesh(new THREE.CircleGeometry(2.2, 48), glow({ color: 0xfff3d0, fog: false })); moon.position.set(8, 13, -34); scene.add(moon);
const SIGNS = ['茶樓', '麵館', '藥鋪', '武館', '布莊', '酒家', '米行'];
const wood = std({ color: 0x5a3220 }), red = std({ color: 0x9c2a22 }), roof = std({ color: 0x2c4a44 });
for (let k = -3; k <= 3; k++) {                                // 一排店面：門窗亮著、紅柱、瓦簷、招牌
  const x = k * 4.6, hgt = 4.6 + 0.7 * ((k * 5 + 21) % 3), r = rnd(50 + k);
  const face = tex(512, 512, (g, w, h) => { g.fillStyle = '#4a2a1c'; g.fillRect(0, 0, w, h);
    for (const [wx, wy, ww, wh] of [[40, 40, 190, 150], [282, 40, 190, 150], [40, 270, 120, 200], [196, 250, 120, 262], [352, 270, 120, 200]]) {
      const d = g.createLinearGradient(0, wy, 0, wy + wh); d.addColorStop(0, '#ffcf7a'); d.addColorStop(1, '#d9772c'); g.globalAlpha = 0.55 + 0.4 * r(); g.fillStyle = d; g.fillRect(wx, wy, ww, wh); g.globalAlpha = 1;
      g.strokeStyle = '#2c160d'; g.lineWidth = 6; g.strokeRect(wx, wy, ww, wh); g.lineWidth = 3; for (let i = 1; i < 5; i++) { g.beginPath(); g.moveTo(wx + ww * i / 5, wy); g.lineTo(wx + ww * i / 5, wy + wh); g.moveTo(wx, wy + wh * i / 5); g.lineTo(wx + ww, wy + wh * i / 5); g.stroke(); } } });
  const b = new THREE.Mesh(new THREE.BoxGeometry(4.4, hgt, 2), [wood, wood, wood, wood, glow({ map: face, color: 0x75676a }), wood]); b.position.set(x, hgt / 2, -6.5); scene.add(b);
  for (const s of [-1, 1]) { const p = new THREE.Mesh(new THREE.CylinderGeometry(0.14, 0.16, hgt, 12), red); p.position.set(x + s * 2.05, hgt / 2, -5.3); scene.add(p); }
  for (const [y, d] of [[hgt, 1.6], [hgt * 0.52, 1.0]]) { const e = box(4.9, 0.14, d * 1.4, roof, x, y + 0.2, -5.4); e.rotation.x = 0.42; for (const s of [-1, 1]) { const c = box(0.5, 0.1, 0.5, roof, x + s * 2.5, y + 0.05, -4.8); c.rotation.z = s * 0.6; } }
  const sign = new THREE.Mesh(new THREE.PlaneGeometry(2.0, 0.72), glow({ map: tex(400, 144, (g, w, h) => { g.fillStyle = '#1c0f0a'; g.fillRect(0, 0, w, h); g.strokeStyle = '#e0b050'; g.lineWidth = 8; g.strokeRect(6, 6, w - 12, h - 12); g.fillStyle = '#ffd780'; g.font = '700 92px "Songti TC","PingFang TC",serif'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(SIGNS[k + 3], w / 2, h / 2 + 4); }) }));
  sign.position.set(x, hgt * 0.52 + 0.75, -4.95); scene.add(sign);
}
const lanterns = [], halo = tex(128, 128, (g) => { const k = g.createRadialGradient(64, 64, 4, 64, 64, 64); k.addColorStop(0, 'rgba(255,170,90,0.8)'); k.addColorStop(1, 'rgba(255,90,30,0)'); g.fillStyle = k; g.fillRect(0, 0, 128, 128); });
for (let row = 0; row < 2; row++) for (let i = -7; i <= 7; i++) {       // 兩串燈籠
  const o = new THREE.Group(), l = new THREE.Mesh(new THREE.SphereGeometry(0.2, 18, 12), glow({ color: 0xff5a32 })); l.scale.y = 1.15; o.add(l);
  for (const s of [-1, 1]) { const c = new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.1, 0.05, 12), std({ color: 0xd8a540 })); c.position.y = s * 0.23; o.add(c); }
  const h_ = new THREE.Sprite(new THREE.SpriteMaterial({ map: halo, blending: THREE.AdditiveBlending, depthWrite: false })); h_.scale.setScalar(1.3); o.add(h_);
  o.position.set(i * 1.5 + row * 0.7, 3.35 + row * 0.9 + 0.012 * i * i, -3.6 - row * 0.9); scene.add(o); lanterns.push(o);
}
for (const [x, z] of [[-4.6, -3.2], [-4.1, -3.7], [4.6, -3.3], [5.2, -2.9], [4.9, -3.9]]) { const b = new THREE.Mesh(new THREE.CylinderGeometry(0.36, 0.32, 0.95, 18), wood); b.position.set(x, 0.475, z); b.castShadow = true; scene.add(b); for (const y of [0.2, 0.75]) { const h_ = new THREE.Mesh(new THREE.TorusGeometry(0.36, 0.02, 6, 24), std({ color: 0x222222 })); h_.rotation.x = Math.PI / 2; h_.position.set(x, y, z); scene.add(h_); } }

// ---------------------------------------------------------------- 對手：木人樁（打到會晃，最後一腿散開）
const foe = new THREE.Group(); foe.position.x = FOE_X; foe.scale.set(0.92, 0.92, 0.92); scene.add(foe); const parts = [];
{ const m = std({ color: 0xa8713f }), dk = std({ color: 0x6b4426 });
  const add = (geo, mat, x, y, z, rz = 0, rx = 0) => { const o = new THREE.Mesh(geo, mat); o.position.set(x, y, z); o.rotation.set(rx, 0, rz); o.castShadow = true; foe.add(o); parts.push({ o, p: o.position.clone(), r: o.rotation.clone() }); };
  add(new THREE.CylinderGeometry(0.15, 0.17, 0.5, 20), m, 0, 0.35, 0); add(new THREE.CylinderGeometry(0.15, 0.15, 0.5, 20), m, 0, 0.85, 0); add(new THREE.CylinderGeometry(0.15, 0.15, 0.45, 20), m, 0, 1.32, 0);
  add(new THREE.SphereGeometry(0.15, 20, 14), m, 0, 1.62, 0); add(new THREE.CylinderGeometry(0.34, 0.4, 0.1, 24), dk, 0, 0.05, 0);
  for (const [y, z] of [[1.32, 0.13], [1.22, -0.13], [0.95, 0]]) add(new THREE.CylinderGeometry(0.025, 0.045, 0.5, 12), dk, -0.33, y, z, Math.PI / 2);
  add(new THREE.CylinderGeometry(0.035, 0.05, 0.45, 12), dk, -0.24, 0.5, 0, 1.0);
  for (const y of [0.6, 1.08, 1.5]) add(new THREE.CylinderGeometry(0.162, 0.162, 0.05, 20), std({ color: 0xb03028 }), 0, y, 0); }

// ---------------------------------------------------------------- 姿勢（寫法同 athlete.js：x 她的左手邊、y 上、z 前；角度是骨頭在 T 字站姿的軸上轉的）
const X = [1, 0, 0], Y = [0, 1, 0], Z = [0, 0, 1];
const arm = (s, up, fwd, bend, twist = 60) => { const g = s === 'Left' ? 1 : -1; return { [s + 'Arm']: [[X, -twist], [Z, g * up], [Y, -g * fwd]], [s + 'ForeArm']: [[Y, -g * bend]] }; };   // up 抬高、fwd 往前、bend 手肘
const leg = (s, fwd, knee, o = {}) => { const g = s === 'Left' ? 1 : -1; return { [s + 'UpLeg']: [[X, -fwd], [Z, g * (o.out || 0)], [Y, g * (o.turn || 0)]], [s + 'Leg']: [[X, knee]], [s + 'Foot']: [[X, o.foot ?? Math.max(-35, Math.min(35, fwd - knee - (o.lean || 0)))]] }; };
const L = 'Left', R = 'Right';
const STAND = { ...leg(L, 34, 46, { out: 6 }), ...leg(R, -14, 34, { out: 8, foot: -12 }) };
const GUARD = { ...STAND, Spine: [[X, 6]], Spine1: [[Y, 12]], ...arm(L, -28, 72, 55), ...arm(R, -52, 48, 105), Neck: [[Y, -10]] };
const POSE = {
  rest: { ...arm(L, -76, 4, 8, 0), ...arm(R, -76, 4, 8, 0), open: 1 },
  bow: { ...arm(L, -22, 80, 82), ...arm(R, -22, 80, 82), Spine: [[X, 14]], Neck: [[X, 10]] },
  guard: GUARD, guard2: { ...GUARD, ...leg(L, 42, 60, { out: 6 }), ...leg(R, -8, 46, { out: 8, foot: -20 }), ...arm(L, -20, 74, 62), ...arm(R, -48, 50, 112) },
  walk: { ...GUARD, ...leg(L, 18, 20, { out: 4 }), ...leg(R, 14, 34, { out: 4 }) },
  jab: { ...STAND, Spine: [[X, 8]], Spine1: [[Y, -14]], Spine2: [[Y, -14]], ...arm(L, 4, 84, 4), ...arm(R, -55, 40, 115), Neck: [[Y, 20]] },
  cross: { ...STAND, Spine: [[X, 10]], Spine1: [[Y, 22]], Spine2: [[Y, 22]], ...arm(R, 5, 100, 4), ...arm(L, -50, 45, 110), Neck: [[Y, -34]] },
  chamber: { Hips: [[X, -20]], Spine: [[X, -2]], ...leg(L, 82, 110), ...leg(R, -20, 12, { foot: 6 }), ...arm(L, -33, 14, 66), ...arm(R, -10, -16, 50), Neck: [[X, 15]] },
  kickMid: { Hips: [[X, -22]], Spine: [[X, -6]], ...leg(L, 74, 3, { foot: 18 }), ...leg(R, -22, 10, { foot: 4 }), ...arm(L, -35, 10, 60), ...arm(R, -8, -20, 45), Neck: [[X, 18]] },
  kickLow: { Hips: [[X, -14]], Spine: [[X, 0]], ...leg(L, 52, 6, { foot: 18 }), ...leg(R, -14, 14, { foot: 4 }), ...arm(L, -30, 20, 70), ...arm(R, -10, -15, 50), Neck: [[X, 10]] },
  kickHigh: { Hips: [[X, -34]], Spine: [[X, -10]], ...leg(L, 88, 2, { foot: 20 }), ...leg(R, -34, 6, { foot: 0 }), ...arm(L, -45, 0, 40), ...arm(R, -10, -25, 35), Neck: [[X, 26]] },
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
const KEYS = [], HITS = [], CALLS = [];
let last = { x: -1.5, yaw: 72 };
function at(t, pose, o = {}) { last = { ...last, hip: undefined, snap: 0, ...o }; KEYS.push([t, pose, { ...last }]); }
const hit = (t, y, d, size = 1) => HITS.push([t, y, d, size]);
const call = (t, name, d = 2) => CALLS.push([t, name, d]);
at(0, 'rest', { yaw: 10 }); at(1.2, 'rest'); at(1.8, 'bow'); at(2.8, 'bow'); at(3.4, 'guard', { yaw: 72 });
for (let i = 0; i < 4; i++) at(3.8 + i * 0.35, i % 2 ? 'guard' : 'guard2');
at(5.3, 'walk', { x: -0.9 }); at(5.7, 'guard', { x: 0.42 });                          // 近身：拳、拳、踢
call(5.9, '連環拳', 1.6);
at(5.95, 'jab', { snap: 1 }); hit(5.95, 1.35, 2); at(6.15, 'guard'); at(6.3, 'jab', { snap: 1 }); hit(6.3, 1.35, 2); at(6.45, 'guard'); at(6.65, 'cross', { snap: 1 }); hit(6.65, 1.35, 3); at(6.9, 'guard');
at(7.1, 'chamber', { x: 0.32 }); at(7.25, 'kickHigh', { snap: 1 }); hit(7.25, 1.55, 4, 1.5); at(7.5, 'chamber'); at(7.8, 'guard'); at(8.1, 'jump', { x: -0.6, hip: 1.25 }); at(8.5, 'low', { x: -1.5 }); at(8.8, 'guard', { x: -1.7 });
for (const t of [9.2, 11.1]) { at(t, 'charge'); at(t + 0.7, 'charge'); at(t + 0.82, 'palm', { snap: 1 }); at(t + 1.35, 'palm'); at(t + 1.75, 'guard'); hit(t + 1.28, 1.2, 5, 1.6); }   // 氣功
call(9.9, '氣功拳', 1.4); call(11.8, '氣功拳', 1.4);
at(13.3, 'walk', { x: -0.4 }); at(13.7, 'guard', { x: 0.3 }); at(14.0, 'chamber'); call(13.9, '百裂腳', 3.2);              // 百裂腳
for (let i = 0; i < 26; i++) { const t = 14.1 + i * 0.1; at(t, i % 2 ? 'chamber' : ['kickMid', 'kickHigh', 'kickLow'][(i / 2) % 3], { x: 0.3 + i * 0.002, snap: 1 }); if (!(i % 2)) hit(t, [1.15, 1.5, 0.85][(i / 2) % 3], 0.9, 0.8); }
at(16.8, 'chamber'); at(17.1, 'kickHigh', { snap: 1 }); hit(17.1, 1.5, 4, 1.8); at(17.5, 'chamber'); at(17.9, 'guard');
at(18.4, 'low'); at(18.75, 'sweep', { snap: 1 }); hit(18.75, 0.25, 3, 1.1); call(18.6, '掃堂腿', 1.2); at(19.1, 'low'); at(19.5, 'guard');
at(19.9, 'jump', { x: -0.7, hip: 1.3 }); at(20.4, 'low', { x: -1.6 }); at(20.8, 'guard', { x: -1.7 }); at(21.2, 'guard2'); at(21.6, 'guard');
call(22.0, '迴旋鶴腳蹴', 3.6); at(21.9, 'low'); at(22.2, 'jump', { hip: 1.15, x: -1.6 }); at(22.45, 'flip1', { hip: 1.3, x: -1.45 }); at(22.75, 'bird', { hip: 1.28, x: -1.2 });   // 倒立迴旋踢
at(25.0, 'bird', { hip: 1.3, x: 0.35, yaw: 72 + 360 * 5, linear: 1 }); for (let i = 0; i < 7; i++) hit(23.7 + i * 0.19, 1.25, 1.6, 1.0);
at(25.3, 'flip2', { hip: 1.2, x: 0.1, yaw: 72 + 1800 }); at(25.6, 'low', { x: -0.1, yaw: 72 + 1800 }); last.yaw = 72; at(25.61, 'low', { yaw: 72 }); at(26.0, 'guard', { x: -0.2 });
at(26.6, 'guard2'); at(27.0, 'low'); call(27.1, '鷹爪腳', 2.6);                                                  // 踩頭
at(27.4, 'stompUp', { x: 0.6, hip: 2.35 });
for (let i = 0; i < 4; i++) { const t = 27.75 + i * 0.5; at(t, 'stomp', { x: FOE_X - 0.1, hip: 2.32, snap: 1 }); hit(t, 1.75, 2, 1.2); at(t + 0.25, 'stompUp', { x: FOE_X - 0.12, hip: 2.6 }); }
at(30.0, 'jump', { x: 0.2, hip: 1.7 }); at(30.4, 'low', { x: -0.8 }); at(30.8, 'guard'); at(31.4, 'guard2'); at(32.0, 'guard');
at(32.3, 'walk', { x: -0.2 }); at(32.7, 'guard', { x: 0.42 });                                                  // 連段 → 天昇腳
at(32.9, 'jab', { snap: 1 }); hit(32.9, 1.35, 1.5); at(33.05, 'guard'); at(33.25, 'cross', { snap: 1 }); hit(33.25, 1.3, 2); at(33.5, 'chamber', { x: 0.3 }); at(33.65, 'kickMid', { snap: 1 }); hit(33.65, 1.15, 2.5, 1.2); at(33.85, 'chamber');
at(34.0, 'axe', { snap: 1 }); hit(34.0, 1.6, 3, 1.4); at(34.35, 'low', { x: 0.55 }); call(34.4, '天昇腳', 1.8);
at(34.6, 'rise1', { hip: 1.4, x: 0.6, snap: 1 }); hit(34.6, 1.5, 2, 1.2); at(34.85, 'rise2', { hip: 1.85, x: 0.62, snap: 1 }); hit(34.85, 1.7, 2, 1.2); at(35.1, 'rise1', { hip: 2.15, x: 0.62, snap: 1 }); hit(35.1, 1.75, 2, 1.4);
at(35.55, 'jump', { hip: 1.7, x: 0.1 }); at(35.95, 'low', { x: -0.4 }); at(36.4, 'guard'); at(37.0, 'walk', { x: -1.0 }); at(37.5, 'guard', { x: -1.7 });
at(38.2, 'charge'); at(40.2, 'charge'); call(38.6, '奧義・鳳翼扇', 2.2);                                          // 超必殺：閃光停格 → 衝 → 連踢 → 收尾
at(40.35, 'dash', { x: -1.4, snap: 1 }); at(40.65, 'dash', { x: 0.0 }); at(40.75, 'chamber', { x: 0.28 });
for (let i = 0; i < 34; i++) { const t = 40.85 + i * 0.0833; at(t, i % 2 ? 'chamber' : ['kickMid', 'kickLow', 'kickHigh', 'kickMid'][(i / 2) % 4], { x: 0.3, snap: 1 }); if (!(i % 2)) hit(t, [1.15, 0.85, 1.5, 1.2][(i / 2) % 4], 0.8, 0.9); }
at(43.9, 'low', { x: 0.4 }); at(44.1, 'cross', { snap: 1 }); hit(44.1, 1.3, 2, 1.3); at(44.5, 'low', { x: 0.45 });
at(44.8, 'rise1', { hip: 1.35, x: 0.5, snap: 1 }); hit(44.8, 1.5, 2, 1.4); at(45.1, 'low', { x: 0.4 }); at(45.5, 'low', { x: 0.36 });
const KO = 45.9; at(45.7, 'chamber', { x: 0.32 }); at(KO, 'kickHigh', { snap: 1 }); hit(KO, 1.5, 99, 2.6); at(48.6, 'kickHigh'); at(49.4, 'chamber', { x: 0.2 }); at(50.0, 'guard', { x: 0 });
at(50.6, 'rest', { yaw: 20, x: -0.1 }); at(51.0, 'winLow', { yaw: 12 });                                               // 贏了：跳起來
for (let i = 0; i < 3; i++) { at(51.35 + i * 0.75, 'winUp', { hip: 1.28 }); at(51.75 + i * 0.75, 'winLow'); }
at(53.9, 'win'); at(55.4, 'win'); for (let i = 0; i < 6; i++) at(55.9 + i * 0.4, i % 2 ? 'wave2' : 'wave', { yaw: 6 }); at(58.6, 'win'); at(60, 'win');
KEYS.sort((a, b) => a[0] - b[0]);
const BALLS = [9.2, 11.1].map((t) => [t + 0.84, t + 1.28]);
const total = HITS.filter((h) => h[2] < 50).reduce((s, h) => s + h[2], 0), DMG = 88 / total;
const hp = (t) => t >= KO ? 0 : Math.max(0, 100 - DMG * HITS.reduce((s, h) => s + (h[0] <= t && h[2] < 50 ? h[2] : 0), 0));
function combo(t) { let n = 0, lt = -9; for (const h of HITS) { if (h[0] > t) break; n = h[0] - lt < 0.75 ? n + 1 : 1; lt = h[0]; } return t - lt < 0.9 ? [n, t - lt] : [0, 9]; }
// 收尾那一腿放慢：畫面的時間 → 動作的時間
const SLOW = [KO - 0.1, KO + 1.6];
const FREEZE = [38.9, 40.0];

// ---------------------------------------------------------------- 骨架
const BONES = {}, REST = {}, WORLD = {}, WINV = {}, PQ = {}; let avatar = null, floorRest = {};
const FEET = ['LeftFoot', 'RightFoot', 'LeftToeBase', 'RightToeBase'], q1 = new THREE.Quaternion(), q2 = new THREE.Quaternion(), v1 = new THREE.Vector3(), HIP = new THREE.Vector3(), HEAD = new THREE.Vector3();
const quat = (turns) => { const q = new THREE.Quaternion(); for (const [a, d] of turns || []) q.premultiply(q1.setFromAxisAngle(v1.set(...a), THREE.MathUtils.degToRad(d))); return q; };
const ease = (u) => u * u * u * (u * (u * 6 - 15) + 10), fast = (u) => 1 - (1 - u) ** 3;
function applyAt(t) {
  let i = 0; while (i < KEYS.length - 2 && t >= KEYS[i + 1][0]) i++;
  const [t0, a, A] = KEYS[i], [t1, b, B] = KEYS[i + 1], lin = Math.min(1, Math.max(0, (t - t0) / Math.max(1e-6, t1 - t0))), u = B.snap ? fast(lin) : ease(lin), w = B.linear || B.hip || A.hip ? lin : u;
  for (const n of Object.keys(BONES)) { q2.copy(PQ[a][n]).slerp(PQ[b][n], u); BONES[n].quaternion.copy(REST[n]).multiply(q1.copy(WINV[n]).multiply(q2).multiply(WORLD[n])); }
  const breath = Math.sin(t * 4.2) * 0.012;
  avatar.rotation.y = THREE.MathUtils.degToRad(A.yaw + (B.yaw - A.yaw) * (B.linear ? lin : u));
  avatar.position.set(A.x + (B.x - A.x) * w, 0, 0); avatar.updateMatrixWorld(true);
  let low = Infinity; for (const f of FEET) low = Math.min(low, BONES[f].getWorldPosition(v1).y - floorRest[f]);
  const stand = BONES.Hips.getWorldPosition(v1).y - low, from = A.hip ?? stand, to = B.hip ?? stand;      // 站著：最低的腳貼地；離地：屁股的高度，上升減速、下降加速
  const k = A.hip && B.hip ? lin : B.hip ? 1 - (1 - lin) ** 2 : A.hip ? lin * lin : lin;
  avatar.position.y = (from + (to - from) * k) - v1.y + (A.hip || B.hip ? 0 : breath * 0); avatar.position.z = 0; avatar.updateMatrixWorld(true);
  BONES.Hips.getWorldPosition(HIP); BONES.Head.getWorldPosition(HEAD); HEAD.y += 0.07;
}
function bracelets() {                                         // 護腕：黑色的環加釘
  for (const s of [L, R]) {
    const g = new THREE.Group(), band = new THREE.Mesh(new THREE.CylinderGeometry(0.030, 0.034, 0.045, 20), std({ color: 0x20242c, side: THREE.DoubleSide, roughness: 0.5 })); g.add(band);
    for (let i = 0; i < 9; i++) { const a = i * Math.PI * 2 / 9, c = new THREE.Mesh(new THREE.ConeGeometry(0.007, 0.018, 8), std({ color: 0xd8dde4, metalness: 0.7, roughness: 0.3 })); c.position.set(Math.cos(a) * 0.038, 0, Math.sin(a) * 0.038); c.rotation.set(0, -a, -Math.PI / 2); g.add(c); }
    const hand = BONES[s + 'Hand'].position, fore = BONES[s + 'ForeArm']; g.position.copy(hand).multiplyScalar(0.9); g.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), hand.clone().normalize());
    const ws = fore.getWorldScale(new THREE.Vector3()).x; g.scale.setScalar(1 / ws); fore.add(g);
  }
}

// ---------------------------------------------------------------- 特效：打擊的火花、氣功彈、迴旋的風
const spark = tex(256, 256, (g) => { g.translate(128, 128); const r = rnd(5); for (let i = 0; i < 18; i++) { g.rotate(Math.PI / 9); g.fillStyle = i % 2 ? 'rgba(255,255,255,0.95)' : 'rgba(255,200,70,0.95)'; g.beginPath(); const l = 60 + 64 * r(); g.moveTo(0, -10); g.lineTo(l, 0); g.lineTo(0, 10); g.fill(); } const k = g.createRadialGradient(0, 0, 0, 0, 0, 60); k.addColorStop(0, 'rgba(255,255,255,1)'); k.addColorStop(1, 'rgba(255,220,120,0)'); g.fillStyle = k; g.fillRect(-64, -64, 128, 128); });
const soft = tex(128, 128, (g) => { const k = g.createRadialGradient(64, 64, 0, 64, 64, 64); k.addColorStop(0, 'rgba(255,255,255,1)'); k.addColorStop(0.35, 'rgba(140,210,255,0.85)'); k.addColorStop(1, 'rgba(40,110,255,0)'); g.fillStyle = k; g.fillRect(0, 0, 128, 128); });
const sprite = (map) => { const s = new THREE.Sprite(new THREE.SpriteMaterial({ map, transparent: true, depthTest: false, depthWrite: false, blending: THREE.AdditiveBlending })); s.visible = false; scene.add(s); return s; };
const sparks = Array.from({ length: 6 }, () => sprite(spark)), ball = sprite(soft), ballCore = sprite(soft);
const ringMat = new THREE.MeshBasicMaterial({ color: 0x9fd8ff, transparent: true, opacity: 0.3, side: THREE.DoubleSide, depthWrite: false, blending: THREE.AdditiveBlending });
const ring = new THREE.Mesh(new THREE.RingGeometry(0.62, 0.95, 64, 1, 0, Math.PI * 1.5), ringMat); ring.rotation.x = -Math.PI / 2; ring.visible = false; scene.add(ring);
const aura = sprite(soft); aura.material.depthTest = true;
function effects(t) {
  const on = HITS.filter((h) => t >= h[0] && t < h[0] + 0.22).slice(-6);
  sparks.forEach((s, i) => { const h = on[i]; s.visible = !!h; if (!h) return; const u = (t - h[0]) / 0.22, r = rnd(Math.round(h[0] * 1000)); s.position.set(FOE_X - 0.2, h[1] + 0.1 * (r() - 0.5), 0.25); s.scale.setScalar(h[3] * (0.45 + 0.65 * u)); s.material.opacity = 1 - u * u; s.material.rotation = r() * 6; });
  ball.visible = ballCore.visible = false;
  for (const [a, b] of BALLS) { const g = (t - (a - 0.8)) / 0.75;                // 先在手邊聚氣，再飛過去
    const fly = t >= a && t < b; if (!fly && !(g > 0.1 && g < 1.05)) continue; ball.visible = ballCore.visible = true;
    if (fly) { const u = (t - a) / (b - a); ball.position.set(-1.0 + u * (FOE_X + 0.75), 1.22, 0.1); ball.scale.setScalar(0.85 + 0.12 * Math.sin(t * 60)); }
    else { BONES.RightHand.getWorldPosition(ball.position); ball.position.z += 0.12; ball.scale.setScalar(0.15 + 0.4 * g); }
    ballCore.position.copy(ball.position); ballCore.scale.copy(ball.scale).multiplyScalar(0.5); ball.material.rotation = t * 9; }
  const spin = t > 22.75 && t < 25.05; ring.visible = spin; if (spin) { ring.position.set(HIP.x, HIP.y + 0.08, 0); ring.rotation.z = t * 22; ringMat.opacity = 0.34; }
  const sup = t > 38.4 && t < 40.5; aura.visible = sup; if (sup) { aura.position.set(HIP.x, 1.1, -0.9); aura.scale.setScalar(2.6 + 0.3 * Math.sin(t * 25)); aura.material.opacity = Math.min(0.75, (t - 38.4) * 1.2); }
  // 木人樁：每一下把它往後推，彈簧晃回來；收尾散開
  let tilt = 0, sh = 0; for (const h of HITS) { const d = t - h[0]; if (d > 0 && d < 1.4) tilt += Math.min(5, 1.6 + h[2] * 0.6) * Math.exp(-d * 4.2) * Math.cos(d * 13); if (d >= 0 && d < 0.2) sh += h[3] * 0.012 * (1 - d / 0.2); }
  foe.rotation.z = -THREE.MathUtils.degToRad(Math.max(-9, Math.min(13, tilt)));
  const e = t - KO - 0.04, r = rnd(77);
  for (const { o, p, r: rot } of parts) { const vx = 2.2 + 3.4 * r(), vy = 1.4 + 3.2 * r(), vz = (r() - 0.6) * 2.6, w = (r() - 0.5) * 14; if (e <= 0) { o.position.copy(p); o.rotation.copy(rot); continue; }
    const land = (vy + Math.sqrt(vy * vy + 19.6 * Math.max(0.05, p.y - 0.12))) / 9.8, s = Math.min(e, land), roll = Math.min(0.35, Math.max(0, e - land)); o.position.set(p.x + vx * s + vx * roll * 0.5, Math.max(0.12, p.y + vy * s - 4.9 * s * s), p.z + vz * s); o.rotation.set(rot.x + w * s, rot.y, rot.z + w * 0.7 * s); }
  if (e > 0) foe.rotation.z = 0;
  return Math.min(0.05, sh);
}

// ---------------------------------------------------------------- 鏡頭
const SHOTS = [
  [0, (s) => ({ pos: [-4.5 + s * 1.2, 3.4 - s * 0.8, 9.5 - s * 1.2], look: [0, 1.5, -1], fov: 34 })],
  [1.5, (s) => ({ pos: [HEAD.x + 0.5 - 0.1 * s, HEAD.y, HEAD.z + 2.3], look: [HEAD.x, HEAD.y - 0.08, HEAD.z], fov: 24 })],
  [3.1, null],
  [38.5, (s) => ({ pos: [HEAD.x + 1.2, HEAD.y - 0.05, HEAD.z + 1.9 - 0.25 * s], look: [HEAD.x + 0.05, HEAD.y - 0.12, HEAD.z], fov: 24 })],
  [40.25, null],
  [KO - 0.05, (s) => ({ pos: [-1.6 + 0.12 * s, 0.75, 4.1 + 0.15 * s], look: [0.75, 1.25, 0], fov: 36 })],
  [49.6, (s) => ({ pos: [0.3, 1.15, 5.6 - 0.15 * s], look: [HIP.x, 1.28, 0], fov: 32 })],
  [55.3, (s) => ({ pos: [HEAD.x + 0.25, HEAD.y - 0.05, HEAD.z + 2.5 - 0.1 * s], look: [HEAD.x, HEAD.y - 0.15, HEAD.z], fov: 26 })],
  [58.4, (s) => ({ pos: [-1 - s * 0.5, 1.6 + s * 0.6, 5 + s * 1.2], look: [-0.1, 1.2, 0], fov: 32 })],
];
function cameraAt(t, shake) {
  let i = 0; while (i < SHOTS.length - 1 && t >= SHOTS[i + 1][0]) i++;
  const mid = (Math.min(HIP.x, FOE_X - 0.5) + FOE_X) / 2, wide = FOE_X - HIP.x, high = Math.max(0, HIP.y - 1.1);                 // 格鬥遊戲的側面鏡頭：跟著兩個人，遠就拉開
  const c = SHOTS[i][1] ? SHOTS[i][1](t - SHOTS[i][0]) : { pos: [mid - 0.05, 1.15 + 0.3 * high, 4.1 + 0.4 * Math.max(0, wide - 1) + 1.7 * high], look: [mid - 0.05, 0.98 + 0.5 * high, 0], fov: 30 };
  const r = rnd(Math.round(t * 60) + 9); camera.position.set(c.pos[0] + shake * (r() - 0.5) * 2, c.pos[1] + shake * (r() - 0.5) * 2, c.pos[2]); camera.fov = c.fov; camera.updateProjectionMatrix(); camera.lookAt(...c.look);
}

// ---------------------------------------------------------------- 畫面上的字：血條、回合、連擊、招式名
const F = '"Helvetica Neue", "PingFang TC", sans-serif';
function text(s, x, y, size, fill, o = {}) { ctx.font = `${o.w || 900} ${o.it ? 'italic ' : ''}${size}px ${F}`.replace(/^(\d+) italic/, 'italic $1'); ctx.textAlign = o.al || 'center'; ctx.textBaseline = 'middle'; ctx.lineJoin = 'round'; ctx.lineWidth = o.lw ?? size * 0.16; ctx.strokeStyle = o.st || '#160b22'; ctx.strokeText(s, x, y); ctx.fillStyle = fill; ctx.fillText(s, x, y); }
function bar(x, w, f, flip, trail) {
  ctx.fillStyle = '#160b22'; ctx.fillRect(x - 4, 34, w + 8, 34); ctx.fillStyle = '#55202a'; ctx.fillRect(x, 38, w, 26);
  const put = (v, col) => { ctx.fillStyle = col; ctx.fillRect(flip ? x : x + w * (1 - v), 38, w * v, 26); }; put(trail, '#f4f0e0');
  const g = ctx.createLinearGradient(0, 38, 0, 64); g.addColorStop(0, f > 0.3 ? '#ffe66d' : '#ff8a5c'); g.addColorStop(1, f > 0.3 ? '#f2a020' : '#d63030'); put(f, g);
}
function overlay(t) {
  if (t > 3.0 && t < 50.2) {
    bar(60, 500, 1, true, 1); bar(720, 500, hp(t) / 100, true, Math.max(hp(t), hp(t - 0.5)) / 100);
    text(HERO, 62, 88, 24, '#fff', { al: 'left' }); text(FOE, 1218, 88, 24, '#fff', { al: 'right' });
    ctx.fillStyle = '#160b22'; ctx.fillRect(598, 24, 84, 56);
    text(String(Math.max(0, 99 - Math.floor(Math.max(0, t - 4.2)))), 640, 52, 44, '#ffe66d');
    const meter = Math.min(1, t < 40 ? Math.max(0, t - 5) / 32 : 0); ctx.fillStyle = '#160b22'; ctx.fillRect(56, 662, 308, 22); ctx.fillStyle = meter >= 1 && Math.floor(t * 8) % 2 ? '#ffffff' : '#39a0ff'; ctx.fillRect(60, 666, 300 * meter, 14); text('氣', 40, 672, 22, '#8fd0ff');
  }
  const pop = (a, d) => t >= a && t < a + d ? Math.min(1, (t - a) / 0.12) : 0;
  let k; if ((k = pop(3.1, 0.75))) text('ROUND 1', 640, 320, 110 * (1.6 - 0.6 * k), '#ffe66d', { it: 1 }); if ((k = pop(3.95, 0.8))) text('FIGHT!', 640, 320, 140 * (1.6 - 0.6 * k), '#ff5a3c', { it: 1 });
  const [n, age] = combo(t); if (n > 1 && t < KO) { const z = 1 + 0.5 * Math.max(0, 1 - age / 0.12); text(String(n), 130, 220, 84 * z, '#ffe66d', { it: 1 }); text('連擊', 215, 234, 34, '#fff', { it: 1 }); }
  for (const [a, name, d] of CALLS) if ((k = pop(a, d))) { ctx.globalAlpha = Math.min(1, (a + d - t) / 0.2); text(name, 800 - 260 * (1 - k), 660, name.length > 5 ? 60 : 54, '#fff', { it: 1, st: '#a01f3a' }); ctx.globalAlpha = 1; }
  if (t > KO + 1.5 && t < KO + 3.6) { const u = Math.min(1, (t - KO - 1.5) / 0.15); text('K.O.', 640, 200, 190 * (1.8 - 0.8 * u), '#ff4a3c', { it: 1, st: '#fff3d0' }); }
  if (t > 51.2 && t < 55.2) text(`${HERO} WINS`, 640, 600, 92, '#ffe66d', { it: 1 }); if (t > 52.2 && t < 55.2) text('PERFECT', 640, 672, 50, '#fff', { it: 1 });
  if (t > 58.6) { ctx.fillStyle = `rgba(8,4,16,${Math.min(1, (t - 58.9) / 1) * 0.9})`; if (t > 58.9) ctx.fillRect(0, 0, W, H); }
}
function ink(t) {                                               // 氣勢線：超必殺的停格、收尾的閃光
  if (t > FREEZE[0] - 0.4 && t < 40.3) { const r = rnd(Math.floor(t * 15)); ctx.fillStyle = 'rgba(190,225,255,0.5)'; for (let i = 0; i < 70; i++) { const a = r() * 6.283, d = 400 + 140 * r(), w = 0.004 + 0.012 * r(); ctx.beginPath(); ctx.moveTo(640 + Math.cos(a) * d, 360 + Math.sin(a) * d); ctx.lineTo(640 + Math.cos(a - w) * 900, 360 + Math.sin(a - w) * 900); ctx.lineTo(640 + Math.cos(a + w) * 900, 360 + Math.sin(a + w) * 900); ctx.fill(); } }
  for (const [a, d] of [[38.5, 0.25], [KO, 0.3]]) if (t >= a && t < a + d) { ctx.fillStyle = `rgba(255,255,255,${0.85 * (1 - (t - a) / d)})`; ctx.fillRect(0, 0, W, H); }
}
const warp = (t) => t > SLOW[0] && t < SLOW[1] ? SLOW[0] + (t - SLOW[0]) * 0.45 : t >= SLOW[1] && t < 48.6 ? SLOW[0] + (SLOW[1] - SLOW[0]) * 0.45 + (t - SLOW[1]) * (48.6 - SLOW[0] - (SLOW[1] - SLOW[0]) * 0.45) / (48.6 - SLOW[1]) : t;
const BLUR = [[14.0, 17.2], [22.7, 25.1], [40.8, 43.8]];                       // 快的那幾段：一格疊五個時刻，腿的殘影
function draw(t) {
  const n = BLUR.some(([a, b]) => t > a && t < b) ? 5 : 1; let shake = 0;
  for (let i = 0; i < n; i++) {
    const s = warp(t - (i / n) * 0.085); applyAt(s); shake = effects(s);
    for (const [k, l] of lanterns.entries()) l.rotation.z = 0.06 * Math.sin(t * 1.4 + k);
    if (i === 0) cameraAt(t, shake);
    renderer.render(scene, camera); ctx.globalAlpha = 1 / (i + 1); ctx.drawImage(renderer.domElement, 0, 0); ctx.globalAlpha = 1;
  }
  ink(t); overlay(t);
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
window.__sheet = (ts, cols = 4) => { playing = false; const c = document.createElement('canvas'), w = 480, h = 270; c.width = cols * w; c.height = Math.ceil(ts.length / cols) * h; const g = c.getContext('2d'); ts.forEach((t, i) => { draw(t); g.drawImage(out, (i % cols) * w, Math.floor(i / cols) * h, w, h); }); return c.toDataURL('image/jpeg', 0.9); };
new GLTFLoader().load(`assets/${WHO}.glb`, (gltf) => {
  avatar = gltf.scene; scene.add(avatar);
  avatar.traverse((o) => { if (o.isSkinnedMesh) { o.frustumCulled = false; o.castShadow = true; } if (o.isBone) BONES[o.name] = o; }); avatar.updateMatrixWorld(true);
  for (const [n, b] of Object.entries(BONES)) { REST[n] = b.quaternion.clone(); WORLD[n] = b.getWorldQuaternion(new THREE.Quaternion()); WINV[n] = WORLD[n].clone().invert(); }
  for (const f of FEET) floorRest[f] = BONES[f].getWorldPosition(new THREE.Vector3()).y;
  for (const [k, p] of Object.entries(POSE)) { PQ[k] = {}; for (const b of Object.keys(BONES)) PQ[k][b] = quat(p[b]); }
  bracelets(); window.__ready = true; window.__draw = draw; statusEl.textContent = '載入完成';
  if (params.get('sheet')) { const x = new XMLHttpRequest(); x.open('POST', '/frame?i=0&run=sheet', false); const d = atob(window.__sheet(params.get('sheet').split(',').map(Number)).split(',')[1]), u = new Uint8Array(d.length); for (let k = 0; k < d.length; k++) u[k] = d.charCodeAt(k); x.send(u); fetch('/done?run=sheet', { method: 'POST' }); }
  else if (params.get('t')) draw(+params.get('t')); else if (params.get('record') === '1') record(0); else play();
}, undefined, (e) => { statusEl.textContent = '載入失敗（assets/ 裡要有這個 avatar 的 GLB）：' + e; window.__error = String(e); });
