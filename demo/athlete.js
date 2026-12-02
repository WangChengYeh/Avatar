// 運動選手 demo：three.js 的國際賽場館裡，rigged GLB 用自己的骨架做 60 秒的地板動作。
// 開啟：athlete.html?avatar=gemini|chatgpt      錄影：頁面上的按鈕，或 window.__sync(a, b)（一格一格算，送到 server.py 存成 JPEG）
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

const W = 1280, H = 720, FPS = 30, SECONDS = 60;
const params = new URLSearchParams(location.search);
const WHO = params.get('avatar') || 'gemini';
const ATHLETE = 'LUNA', EVENT = 'FLOOR EXERCISE FINAL', MEET = 'AVATAR GYMNASTICS CHAMPIONSHIPS 2026', SCORE = ['5.400', '8.933', '14.333'];
const statusEl = document.getElementById('status');

// ---------------------------------------------------------------- 畫面
const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(1); renderer.setSize(W, H, false);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
const out = document.createElement('canvas'); out.width = W; out.height = H;        // 畫面 + 轉播字卡，顯示和錄影都用這一張
document.getElementById('stage').appendChild(out);
const ctx = out.getContext('2d');
const scene = new THREE.Scene();
scene.background = new THREE.Color(0x05070d); scene.fog = new THREE.Fog(0x05070d, 30, 80);
const camera = new THREE.PerspectiveCamera(32, W / H, 0.1, 200);

function rnd(seed) { let s = seed >>> 0; return () => { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; }; }
function canvasTexture(w, h, draw) {
  const c = document.createElement('canvas'); c.width = w; c.height = h; draw(c.getContext('2d'), w, h);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; return t;
}

// ---------------------------------------------------------------- 場館
scene.add(new THREE.HemisphereLight(0xbfd4ff, 0x1a2238, 0.95));
const key = new THREE.SpotLight(0xffffff, 620, 60, 0.30, 0.6, 1.6);                 // 跟著選手的主燈，也是地上影子的來源
key.position.set(5, 17, 9); key.castShadow = true; key.shadow.mapSize.set(2048, 2048);
key.shadow.camera.near = 6; key.shadow.camera.far = 40; key.shadow.bias = -0.0004; key.shadow.radius = 5;
scene.add(key, key.target);
const fill = new THREE.SpotLight(0x9fc0ff, 300, 60, 0.5, 0.8, 1.6); fill.position.set(-9, 14, -6); scene.add(fill, fill.target);

// 地板：14 x 14 的台面，裡面 12 x 12 的比賽區（白線），藍色地毯
const carpet = canvasTexture(1400, 1400, (g, w, h) => {
  g.fillStyle = '#17366e'; g.fillRect(0, 0, w, h);
  g.fillStyle = '#2a63b8'; g.fillRect(100, 100, w - 200, h - 200);
  const r = rnd(7); for (let i = 0; i < 26000; i++) { g.fillStyle = `rgba(255,255,255,${0.015 + 0.03 * r()})`; g.fillRect(r() * w, r() * h, 2, 2); }
  g.strokeStyle = '#f4f7ff'; g.lineWidth = 6; g.strokeRect(100, 100, w - 200, h - 200);
});
const floor = new THREE.Mesh(new THREE.BoxGeometry(14, 0.9, 14), [
  ...Array(2).fill(new THREE.MeshStandardMaterial({ color: 0x0f2244, roughness: 0.8 })),
  new THREE.MeshStandardMaterial({ map: carpet, roughness: 0.95 }), new THREE.MeshStandardMaterial({ color: 0x0b1a36 }),
  ...Array(2).fill(new THREE.MeshStandardMaterial({ color: 0x0f2244, roughness: 0.8 }))]);
floor.position.y = -0.45; floor.receiveShadow = true; scene.add(floor);
const ground = new THREE.Mesh(new THREE.CircleGeometry(60, 64), new THREE.MeshStandardMaterial({ color: 0x1b2333, roughness: 1 }));
ground.rotation.x = -Math.PI / 2; ground.position.y = -0.9; ground.receiveShadow = true; scene.add(ground);

// 台邊的 LED 看板：字會跑
const ribbon = canvasTexture(2048, 96, (g, w, h) => {
  g.fillStyle = '#081226'; g.fillRect(0, 0, w, h); g.font = '700 54px "Helvetica Neue", Arial, sans-serif'; g.textBaseline = 'middle';
  let x = 20; for (let i = 0; i < 3; i++) for (const [txt, col] of [[MEET, '#ffffff'], ['  ★  ', '#ffd166'], [EVENT, '#7fd1ff'], ['  ★  ', '#ffd166']]) {
    g.fillStyle = col; g.fillText(txt, x, h / 2 + 2); x += g.measureText(txt).width; }
});
ribbon.wrapS = THREE.RepeatWrapping;
const ribbons = [];
for (let i = 0; i < 4; i++) {
  const t = ribbon.clone(); t.needsUpdate = true; t.wrapS = THREE.RepeatWrapping; t.repeat.set(0.55, 1);
  const m = new THREE.Mesh(new THREE.PlaneGeometry(14, 0.8), new THREE.MeshBasicMaterial({ map: t, toneMapped: false }));
  const a = i * Math.PI / 2; m.position.set(Math.sin(a) * 9.2, -0.5, Math.cos(a) * 9.2); m.rotation.y = a; scene.add(m); ribbons.push(t);
}

// 看台：三層階梯，一圈；觀眾是幾千個小色塊，另外有閃光燈
const standMat = new THREE.MeshStandardMaterial({ color: 0x141b2b, roughness: 1 });
const TIERS = [];
for (let k = 0; k < 14; k++) {
  const r0 = 19 + k * 1.25, y = -0.6 + k * 0.62;
  const ring = new THREE.Mesh(new THREE.CylinderGeometry(r0 + 1.25, r0 + 1.25, 0.62, 72, 1, true, 0, Math.PI * 2), standMat);
  ring.position.y = y - 0.31; ring.material.side = THREE.DoubleSide; scene.add(ring);
  const step = new THREE.Mesh(new THREE.RingGeometry(r0, r0 + 1.25, 72), standMat); step.rotation.x = -Math.PI / 2; step.position.y = y - 0.62; scene.add(step);
  TIERS.push([r0 + 0.55, y]);
}
const CROWD = 11000, crowd = new THREE.InstancedMesh(new THREE.PlaneGeometry(0.36, 0.5), new THREE.MeshBasicMaterial({ toneMapped: false }), CROWD);
const flashAt = new Float32Array(CROWD * 3);
{
  const r = rnd(42), o = new THREE.Object3D(), c = new THREE.Color();
  const palette = [0xd9534f, 0xf0ad4e, 0xf7f7f7, 0x5bc0de, 0x5cb85c, 0x8e7cc3, 0xe8a7c8, 0x3b5998, 0x222831, 0xc0c5ce];
  for (let i = 0; i < CROWD; i++) {
    const [rad, y] = TIERS[Math.floor(r() * TIERS.length)], a = r() * Math.PI * 2;
    o.position.set(Math.sin(a) * rad, y - 0.25 + r() * 0.08, Math.cos(a) * rad); o.rotation.set(0, a + Math.PI, 0); o.updateMatrix();
    crowd.setMatrixAt(i, o.matrix); c.setHex(palette[Math.floor(r() * palette.length)]).multiplyScalar(0.07 + 0.11 * r()); crowd.setColorAt(i, c);
    flashAt.set([o.position.x, o.position.y + 0.25, o.position.z], i * 3);
  }
  scene.add(crowd);
}
const FLASHES = 26, flashGeo = new THREE.BufferGeometry(); flashGeo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(FLASHES * 3), 3));
const flashes = new THREE.Points(flashGeo, new THREE.PointsMaterial({ color: 0xffffff, size: 0.75, transparent: true, opacity: 0.95, depthWrite: false,
  blending: THREE.AdditiveBlending, map: canvasTexture(64, 64, (g, w, h) => { const k = g.createRadialGradient(32, 32, 0, 32, 32, 32);
    k.addColorStop(0, 'rgba(255,255,255,1)'); k.addColorStop(0.25, 'rgba(255,255,255,0.7)'); k.addColorStop(1, 'rgba(255,255,255,0)'); g.fillStyle = k; g.fillRect(0, 0, w, h); }) }));
flashes.frustumCulled = false; scene.add(flashes);

// 天花板的燈架：一圈桁架，上面的燈和往下的光柱
const truss = new THREE.Mesh(new THREE.TorusGeometry(13, 0.18, 8, 80), new THREE.MeshBasicMaterial({ color: 0x2a3550 })); truss.rotation.x = Math.PI / 2; truss.position.y = 16; scene.add(truss);
const beamMat = (col) => new THREE.MeshBasicMaterial({ color: col, transparent: true, opacity: 0.03, side: THREE.DoubleSide, depthWrite: false, blending: THREE.AdditiveBlending });
const beams = [];
for (let i = 0; i < 16; i++) {
  const a = i * Math.PI / 8, p = new THREE.Vector3(Math.sin(a) * 13, 16, Math.cos(a) * 13);
  const lamp = new THREE.Mesh(new THREE.SphereGeometry(0.28, 12, 8), new THREE.MeshBasicMaterial({ color: i % 2 ? 0xdde9ff : 0xfff0cc, toneMapped: false })); lamp.position.copy(p); scene.add(lamp);
  const cone = new THREE.Mesh(new THREE.CylinderGeometry(0.2, 2.4, 13, 20, 1, true), beamMat(i % 2 ? 0x9fc4ff : 0xffe2a8));
  cone.position.copy(p).multiplyScalar(0.62).setY(9.8); cone.lookAt(p.x * 0.05, -40, p.z * 0.05); cone.rotateX(Math.PI / 2); scene.add(cone); beams.push(cone);
}

// 大螢幕：場館正後方，隨時間更新
const boardCanvas = document.createElement('canvas'); boardCanvas.width = 1024; boardCanvas.height = 420;
const boardTex = new THREE.CanvasTexture(boardCanvas); boardTex.colorSpace = THREE.SRGBColorSpace;
const board = new THREE.Mesh(new THREE.PlaneGeometry(15, 6.15), new THREE.MeshBasicMaterial({ map: boardTex, toneMapped: false }));
board.position.set(0, 9.8, -24); scene.add(board);
const boardFrame = new THREE.Mesh(new THREE.BoxGeometry(15.6, 6.75, 0.4), new THREE.MeshBasicMaterial({ color: 0x0c1220 })); boardFrame.position.set(0, 9.8, -24.25); scene.add(boardFrame);
function drawBoard(t) {
  const g = boardCanvas.getContext('2d'), w = 1024, h = 420;
  g.fillStyle = '#0a1a3a'; g.fillRect(0, 0, w, h); g.fillStyle = '#12306a'; g.fillRect(0, 0, w, 86);
  g.fillStyle = '#ffffff'; g.font = '700 44px "Helvetica Neue", Arial, sans-serif'; g.textBaseline = 'middle'; g.textAlign = 'left'; g.fillText(EVENT, 36, 46);
  g.textAlign = 'right'; g.fillStyle = '#ffd166'; g.fillText(t < 57 ? `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, '0')}` : 'SCORE', w - 36, 46);
  g.textAlign = 'left'; g.fillStyle = '#ffffff'; g.font = '800 120px "Helvetica Neue", Arial, sans-serif'; g.fillText(ATHLETE, 36, 190);
  g.font = '500 40px "Helvetica Neue", Arial, sans-serif'; g.fillStyle = '#9fc4ff'; g.fillText('AVATAR 001', 40, 290);
  if (t >= 57) {
    const u = Math.min(1, (t - 57) / 0.6); g.globalAlpha = u; g.textAlign = 'right';
    g.fillStyle = '#ffd166'; g.font = '800 150px "Helvetica Neue", Arial, sans-serif'; g.fillText(SCORE[2], w - 36, 210);
    g.fillStyle = '#ffffff'; g.font = '500 38px "Helvetica Neue", Arial, sans-serif'; g.fillText(`D ${SCORE[0]}    E ${SCORE[1]}`, w - 40, 330); g.globalAlpha = 1; g.textAlign = 'left';
  } else { g.fillStyle = '#7fd1ff'; g.font = '500 40px "Helvetica Neue", Arial, sans-serif'; g.fillText('ON THE FLOOR', 40, 350); }
  boardTex.needsUpdate = true;
}

// 場邊：裁判席、平衡木、高低槓（遠處的器材，給場館一點樣子）
const dark = new THREE.MeshStandardMaterial({ color: 0x20293b, roughness: 0.9 }), wood = new THREE.MeshStandardMaterial({ color: 0xc9a46a, roughness: 0.7 }), steel = new THREE.MeshStandardMaterial({ color: 0xb8c2d0, roughness: 0.35, metalness: 0.6 });
function box(w, h, d, m, x, y, z) { const b = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), m); b.position.set(x, y, z); b.castShadow = b.receiveShadow = true; scene.add(b); return b; }
box(9, 0.75, 0.9, dark, 0, -0.52, 10.6);                                           // 裁判桌
for (let i = -3; i <= 3; i++) { box(0.5, 0.34, 0.04, new THREE.MeshBasicMaterial({ color: 0x8fd0ff }), i * 1.2, 0.05, 10.45); box(0.45, 0.6, 0.3, dark, i * 1.2, -0.3, 11.5); const head = new THREE.Mesh(new THREE.SphereGeometry(0.16, 12, 8), new THREE.MeshStandardMaterial({ color: 0xd8b49a })); head.position.set(i * 1.2, 0.2, 11.5); scene.add(head); }
box(5, 0.16, 0.1, wood, -12.5, 0.35, -3); box(0.12, 1.25, 0.5, steel, -14.3, -0.28, -3); box(0.12, 1.25, 0.5, steel, -10.7, -0.28, -3); box(6.5, 0.2, 2.2, new THREE.MeshStandardMaterial({ color: 0x2a63b8 }), -12.5, -0.8, -3);
for (const [h, z] of [[1.6, 3], [2.4, 4.6]]) { const bar = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.03, 2.4, 10), wood); bar.rotation.z = Math.PI / 2; bar.position.set(12.5, h, z); scene.add(bar); box(0.06, h + 0.9, 0.06, steel, 11.3, (h - 0.9) / 2, z); box(0.06, h + 0.9, 0.06, steel, 13.7, (h - 0.9) / 2, z); }
box(4, 0.2, 6, new THREE.MeshStandardMaterial({ color: 0x2a63b8 }), 12.5, -0.8, 3.8);

// 彩帶：最後幾秒從上面落下
const CONFETTI = 900, confetti = new THREE.InstancedMesh(new THREE.PlaneGeometry(0.09, 0.16), new THREE.MeshBasicMaterial({ side: THREE.DoubleSide, toneMapped: false }), CONFETTI);
const conf = [];
{ const r = rnd(99), c = new THREE.Color(); const cols = [0xffd166, 0xef476f, 0x06d6a0, 0x118ab2, 0xffffff];
  for (let i = 0; i < CONFETTI; i++) { conf.push([(r() - 0.5) * 16, 9 + r() * 9, (r() - 0.5) * 16, r() * 6.28, 1.6 + r() * 1.4, r() * 6.28, 0.6 + r() * 1.2]); confetti.setColorAt(i, c.setHex(cols[i % cols.length])); } }
confetti.frustumCulled = false; confetti.visible = false; scene.add(confetti);

// ---------------------------------------------------------------- 姿勢：每根骨頭繞房間的軸轉幾度（T 字站姿時的讀法；x 她的左手邊，y 上，z 前）
const X = [1, 0, 0], Y = [0, 1, 0], Z = [0, 0, 1];
const ARMS_DOWN = { LeftArm: [[Z, -75]], RightArm: [[Z, 75]] }, ARMS_UP = { LeftArm: [[Z, 85]], RightArm: [[Z, -85]] };
const ARMS_V = { LeftArm: [[Z, 55]], RightArm: [[Z, -55]] }, ARMS_LOW = { LeftArm: [[Z, -30]], RightArm: [[Z, 30]] };
const POSE = {
  T: { name: '' },
  down: { name: '', ...ARMS_DOWN },
  salute: { name: '向裁判示意', ...ARMS_V, Spine2: [[X, -6]], Neck: [[X, -8]] },
  up: { name: '', ...ARMS_UP },
  sideL: { name: '側彎', Spine: [[Z, -14]], Spine1: [[Z, -14]], Spine2: [[Z, -14]], LeftArm: [[Z, -75]], RightArm: [[Z, -85]] },
  fold: { name: '前彎', Spine: [[X, 35]], Spine1: [[X, 35]], Spine2: [[X, 25]], Neck: [[X, 10]], ...ARMS_UP },
  back: { name: '後彎', Spine: [[X, -15]], Spine1: [[X, -20]], Spine2: [[X, -20]], Neck: [[X, -20]], ...ARMS_UP },
  lungeL: { name: '弓箭步', LeftUpLeg: [[Y, 90], [Z, 60]], LeftLeg: [[X, 60]], RightUpLeg: [[Z, -30]], Neck: [[Y, 45]] },
  passe: { name: '單足旋轉', RightUpLeg: [[Y, -80], [Z, -50]], RightLeg: [[X, 125]], ...ARMS_UP },
  arabesque: { name: '燕式平衡', LeftUpLeg: [[X, 68]], Spine: [[X, 16]], Spine1: [[X, 12]], Neck: [[X, -20]], LeftArm: [[Z, 14]], RightArm: [[Z, -14]] },
  crouch: { name: '', LeftUpLeg: [[X, -48]], RightUpLeg: [[X, -48]], LeftLeg: [[X, 82]], RightLeg: [[X, 82]], Spine: [[X, 16]], LeftArm: [[Z, -62], [X, 25]], RightArm: [[Z, 62], [X, 25]] },
  star: { name: '分腿跳', LeftUpLeg: [[Z, 34]], RightUpLeg: [[Z, -34]], ...ARMS_V },
  leap: { name: '劈腿跳', LeftUpLeg: [[X, -72]], RightUpLeg: [[X, 58]], RightLeg: [[X, 12]], Spine: [[X, -6]], ...ARMS_LOW, Neck: [[X, -8]] },
  tuck: { name: '轉體跳', LeftUpLeg: [[X, -18]], RightUpLeg: [[X, -18]], LeftLeg: [[X, 22]], RightLeg: [[X, 22]], ...ARMS_UP },
  stepL: { name: '', LeftUpLeg: [[X, -30]], LeftLeg: [[X, 22]], RightUpLeg: [[X, 22]], RightLeg: [[X, 30]], LeftArm: [[Z, -70], [X, 18]], RightArm: [[Z, 70], [X, -18]], Spine: [[X, 5]] },
  twistL: { name: '扭轉', Spine: [[Y, 20]], Spine1: [[Y, 20]], Spine2: [[Y, 20]], Neck: [[Y, 20]] },
  finale: { name: '結束動作', ...ARMS_V, Spine1: [[X, -10]], Spine2: [[X, -12]], Neck: [[X, -14]], RightUpLeg: [[Z, -10]], LeftUpLeg: [[Z, 4]] },
};
function mirrored(p) {                              // 左右對調：繞 y、z 的角度變號
  const o = { name: p.name };
  for (const [k, v] of Object.entries(p)) {
    if (k === 'name') continue;
    const k2 = k.startsWith('Left') ? 'Right' + k.slice(4) : k.startsWith('Right') ? 'Left' + k.slice(5) : k;
    o[k2] = v.map(([ax, d]) => [ax, ax === X ? d : -d]);
  }
  return o;
}
for (const k of ['sideL', 'lungeL', 'twistL', 'stepL']) POSE[k.slice(0, -1) + 'R'] = mirrored(POSE[k]);
POSE.leapR = mirrored(POSE.leap);
// 手舉過頭不是只轉上臂：鎖骨（Shoulder）分擔一部分，跟人一樣。全部給上臂，肩膀頂會凹一塊（人，2026-12-02：「手臂舉直，肩膀有凹洞」）
// 上臂往上超過 45° 的部分，鎖骨最多分擔 30°（85° 時 30°）
for (const p of Object.values(POSE)) for (const [side, up] of [['Left', 1], ['Right', -1]]) {
  const t = p[side + 'Arm'];
  if (!t || t.length !== 1 || t[0][0] !== Z || p[side + 'Shoulder']) continue;
  const a = up * t[0][1], share = Math.min(30, Math.max(0, (a - 45) * 0.75));
  if (share > 0) { p[side + 'Shoulder'] = [[Z, up * share]]; p[side + 'Arm'] = [[Z, up * (a - share)]]; }
}

// 時間表：[秒, 姿勢, { lift 離地, x, z 在地板上的位置, yaw 面向（度） }]；沒寫的沿用前一格
const KEYS = [];
let last = { lift: 0, x: 0, z: 2.5, yaw: 0 };
function at(t, pose, o = {}) { last = { ...last, lift: 0, ...o }; KEYS.push([t, pose, { ...last }]); }
function run(t0, t1, x, z) {                        // 小跑到 (x, z)：左右腳交替，身體朝前進的方向
  const yaw = THREE.MathUtils.radToDeg(Math.atan2(x - last.x, z - last.z)), n = Math.max(2, Math.round((t1 - t0) / 0.3)), from = { ...last };
  at(t0, 'down', { yaw });
  for (let i = 1; i <= n; i++) { const u = i / n; at(t0 + (t1 - t0) * u, i % 2 ? 'stepL' : 'stepR', { x: from.x + (x - from.x) * u, z: from.z + (z - from.z) * u, yaw, lift: i < n ? 0.05 : 0 }); }
}
at(0, 'down'); at(1.2, 'salute'); at(2.8, 'salute'); at(3.8, 'down');
at(5, 'up'); at(6.4, 'sideL'); at(7.8, 'up'); at(9.0, 'sideR'); at(10.2, 'up');
run(10.8, 12.6, -4.2, 4.2);                                                       // 到左前角
at(13.1, 'crouch', { yaw: 135 });                                                 // 對角線：兩個劈腿跳
at(13.55, 'leap', { lift: 0.55, x: -2.9, z: 2.9 }); at(14.0, 'crouch', { x: -1.7, z: 1.7 });
at(14.45, 'leapR', { lift: 0.55, x: -0.4, z: 0.4 }); at(14.95, 'crouch', { x: 0.9, z: -0.9 }); at(15.7, 'up', { x: 1.2, z: -1.2 });
at(16.8, 'arabesque', { yaw: 90 }); at(19.6, 'arabesque', { yaw: 90 }); at(20.6, 'up', { yaw: 0 });
at(22.0, 'fold'); at(23.6, 'fold'); at(25.0, 'up'); at(26.2, 'back'); at(27.6, 'back'); at(28.6, 'up');
at(29.6, 'passe'); at(31.8, 'passe', { yaw: 720 }); at(32.6, 'up', { yaw: 720 }); last.yaw = 0; at(32.61, 'up', { yaw: 0 });   // 兩圈
at(33.8, 'lungeL'); at(35.6, 'lungeL'); at(36.6, 'T'); at(37.6, 'lungeR'); at(39.4, 'lungeR'); at(40.2, 'down');
run(40.6, 42.4, 4.2, -4.2);                                                       // 到右後角
at(42.9, 'crouch', { yaw: -45 });                                                 // 回程：分腿跳、劈腿跳
at(43.35, 'star', { lift: 0.5, x: 3.1, z: -3.1 }); at(43.8, 'crouch', { x: 2.0, z: -2.0 });
at(44.25, 'leap', { lift: 0.55, x: 0.8, z: -0.8 }); at(44.75, 'crouch', { x: -0.4, z: 0.4 }); at(45.5, 'up', { x: -0.6, z: 0.6, yaw: 0 });
at(46.6, 'twistL'); at(47.8, 'twistR'); at(48.8, 'T');
run(49.2, 50.4, 0, 1.2);
at(51.0, 'crouch', { yaw: 0 }); at(51.5, 'tuck', { lift: 0.6, yaw: 360 }); at(52.0, 'crouch', { yaw: 360 }); last.yaw = 0; at(52.01, 'crouch', { yaw: 0 });  // 轉體 360 度跳
at(52.9, 'up'); at(53.8, 'star', { lift: 0.4 }); at(54.3, 'crouch'); at(55.2, 'up');
at(56.2, 'finale'); at(58.6, 'finale'); at(59.4, 'salute'); at(60, 'salute');

// ---------------------------------------------------------------- 骨架
const BONES = {}, REST = {}, WORLD = {}, WORLD_INV = {}, POSE_Q = {};
let avatar = null, footRest = {};
const FEET = ['LeftFoot', 'RightFoot', 'LeftToeBase', 'RightToeBase'];
const q1 = new THREE.Quaternion(), q2 = new THREE.Quaternion(), v1 = new THREE.Vector3(), at3 = new THREE.Vector3();
const HEAD = new THREE.Vector3();                     // 頭的位置（臉的中間），頭部的鏡頭看這裡（人，2026-12-02：「我要有頭部特寫」）
function poseQuat(turns) {
  const q = new THREE.Quaternion();
  for (const [ax, deg] of turns || []) q.premultiply(q1.setFromAxisAngle(v1.set(ax[0], ax[1], ax[2]), THREE.MathUtils.degToRad(deg)));
  return q;
}
const ease = (u) => u * u * u * (u * (u * 6 - 15) + 10);
function applyAt(t) {
  let i = 0; while (i < KEYS.length - 2 && t >= KEYS[i + 1][0]) i++;
  const [t0, a, A] = KEYS[i], [t1, b, B] = KEYS[i + 1];
  const lin = Math.min(1, Math.max(0, (t - t0) / Math.max(1e-6, t1 - t0))), u = ease(lin);
  for (const name of Object.keys(BONES)) {
    q2.copy(POSE_Q[a][name]).slerp(POSE_Q[b][name], u);
    BONES[name].quaternion.copy(REST[name]).multiply(q1.copy(WORLD_INV[name]).multiply(q2).multiply(WORLD[name]));
  }
  const mix = (k, w) => A[k] + (B[k] - A[k]) * w;
  const lift = A.lift || B.lift ? Math.sin(Math.PI * (A.lift ? 0.5 + lin / 2 : lin / 2)) * Math.max(A.lift, B.lift) : 0;   // 拋物線：起跳和落地
  avatar.rotation.y = THREE.MathUtils.degToRad(mix('yaw', A.lift || B.lift ? lin : u));
  avatar.position.set(mix('x', lin), 0, mix('z', lin)); avatar.updateMatrixWorld(true);
  let low = Infinity;                                 // 腳踩在地上：最低的那隻腳回到它站著時的高度
  for (const f of FEET) low = Math.min(low, BONES[f].getWorldPosition(v1).y - footRest[f]);
  avatar.position.y = -low + lift; avatar.updateMatrixWorld(true);
  BONES.Hips.getWorldPosition(at3);
  BONES.Head.getWorldPosition(HEAD); HEAD.y += 0.07;
  return (u < 0.5 ? POSE[a].name : POSE[b].name);
}

// ---------------------------------------------------------------- 轉播的鏡頭：每一個是 [開始的秒數, (這個鏡頭開始後幾秒, 選手的位置) → 相機位置、看哪裡、視角]
const SHOTS = [
  [0, (s, p) => ({ pos: [8 - s * 1.0, 8.5 - s * 1.1, 16 - s * 1.5], look: [p.x * 0.5, 1.2, p.z * 0.5], fov: 34 })],         // 高處往下搖：場館全景
  [1.3, (s, p) => ({ pos: [HEAD.x + 0.55 - 0.05 * s, HEAD.y + 0.05, HEAD.z + 1.9 - 0.08 * s], look: [HEAD.x, HEAD.y, HEAD.z], fov: 20 })],   // 頭部的鏡頭：向裁判示意
  [3.9, (s, p) => ({ pos: [4 - s * 0.6, 4.2 - s * 0.5, 10.5 - s * 0.8], look: [p.x * 0.5, 1.2, p.z * 0.5], fov: 34 })],
  [5, (s, p) => ({ pos: [p.x + 1.2 + 0.15 * s, 1.45, p.z + 5.0], look: [p.x, 1.1, p.z], fov: 30 })],                         // 正面中景
  [10.8, (s, p) => ({ pos: [-8.5, 1.9, 9.5], look: [p.x, 1.0, p.z], fov: 20 })],                                             // 角落的長鏡頭，跟著跑
  [13.0, (s, p) => ({ pos: [p.x + 3.6, 0.6, p.z + 3.9], look: [p.x, 1.2, p.z], fov: 36 })],                                   // 低角度側面，跟著跳
  [15.9, (s, p) => ({ pos: [p.x + Math.sin(0.5 + s * 0.28) * 4.6, 1.4, p.z + Math.cos(0.5 + s * 0.28) * 4.6], look: [p.x, 1.05, p.z], fov: 30 })],   // 繞著平衡
  [20.8, (s, p) => ({ pos: [p.x - 2.0, 0.55, p.z + 4.8], look: [p.x, 1.15, p.z], fov: 34 })],                                // 低角度
  [29.2, (s, p) => ({ pos: [p.x + 0.6, 1.45, p.z + 5.2 - 0.2 * s], look: [p.x, 1.2, p.z], fov: 30 })],                       // 旋轉：慢慢推近
  [33.2, (s, p) => ({ pos: [6.0 - 0.25 * s, 3.6, 7.2], look: [p.x, 0.95, p.z], fov: 28 })],                                  // 高處四分之三
  [40.4, (s, p) => ({ pos: [8.5, 1.9, 8.5], look: [p.x, 1.0, p.z], fov: 20 })],                                             // 長鏡頭跟跑
  [42.8, (s, p) => ({ pos: [p.x - 3.9, 0.6, p.z - 3.6], look: [p.x, 1.2, p.z], fov: 36 })],                                 // 從後面的低角度看回程
  [45.4, (s, p) => ({ pos: [p.x + 1.4, 1.5, p.z + 5.0], look: [p.x, 1.1, p.z], fov: 30 })],
  [50.6, (s, p) => ({ pos: [p.x - 1.0, 0.6, p.z + 5.4], look: [p.x, 1.4, p.z], fov: 36 })],                                 // 轉體跳：低角度
  [55.4, (s, p) => ({ pos: [p.x + 0.9 - 0.08 * s, 1.5, p.z + 5.6 - 0.25 * s], look: [p.x, 1.15, p.z], fov: 30 })],           // 結束動作：推近
  [56.5, (s, p) => ({ pos: [HEAD.x - 0.45 + 0.06 * s, HEAD.y + 0.4, HEAD.z + 1.8 - 0.1 * s], look: [HEAD.x, HEAD.y, HEAD.z], fov: 20 })],     // 頭部的鏡頭：結束動作
  [58.0, (s, p) => ({ pos: [2 + s * 1.2, 4.5 + s * 1.8, 13 + s * 2.2], look: [0, 3.6, -5], fov: 40 })],                      // 拉遠：大螢幕上的分數和彩帶
];
function cameraAt(t, p) {
  let i = 0; while (i < SHOTS.length - 1 && t >= SHOTS[i + 1][0]) i++;
  const c = SHOTS[i][1](t - SHOTS[i][0], p);
  camera.position.set(...c.pos); camera.fov = c.fov; camera.updateProjectionMatrix(); camera.lookAt(...c.look);
}

// ---------------------------------------------------------------- 每一格
function rounded(g, x, y, w, h, r) { g.beginPath(); g.moveTo(x + r, y); g.arcTo(x + w, y, x + w, y + h, r); g.arcTo(x + w, y + h, x, y + h, r); g.arcTo(x, y + h, x, y, r); g.arcTo(x, y, x + w, y, r); g.closePath(); }
function overlay(t, name) {
  ctx.textBaseline = 'middle'; ctx.textAlign = 'left';
  // 左上：賽事標
  rounded(ctx, 34, 28, 300, 40, 6); ctx.fillStyle = 'rgba(8,18,38,0.82)'; ctx.fill(); ctx.fillStyle = '#e63946'; ctx.fillRect(34, 28, 62, 40);
  ctx.fillStyle = '#fff'; ctx.font = '700 17px "Helvetica Neue", Arial, sans-serif'; ctx.fillText('LIVE', 46, 49); ctx.font = '600 16px "Helvetica Neue", Arial, sans-serif'; ctx.fillText(EVENT, 108, 49);
  // 右上：計時
  rounded(ctx, W - 134, 28, 100, 40, 6); ctx.fillStyle = 'rgba(8,18,38,0.82)'; ctx.fill(); ctx.fillStyle = '#ffd166'; ctx.font = '700 20px "Helvetica Neue", Arial, sans-serif'; ctx.textAlign = 'center';
  ctx.fillText(`${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, '0')}`, W - 84, 49); ctx.textAlign = 'left';
  // 下方：選手名條（開場和結尾），中間是動作名稱
  const show = t < 6 ? Math.min(1, t / 0.6, (6 - t) / 0.6) : t > 56.6 ? Math.min(1, (t - 56.6) / 0.6) : 0;
  if (show > 0) {
    const x = 48 - (1 - ease(Math.max(0, show))) * 520, y = H - 128;
    ctx.fillStyle = 'rgba(8,18,38,0.88)'; ctx.fillRect(x, y, 470, 84); ctx.fillStyle = '#ffd166'; ctx.fillRect(x, y, 8, 84);
    ctx.fillStyle = '#fff'; ctx.font = '800 38px "Helvetica Neue", Arial, sans-serif'; ctx.fillText(ATHLETE, x + 28, y + 30);
    ctx.fillStyle = '#9fc4ff'; ctx.font = '500 18px "Helvetica Neue", "PingFang TC", sans-serif'; ctx.fillText(`AVATAR 001 · ${WHO} · 地板`, x + 30, y + 64);
    if (t > 57.2) { const u = Math.min(1, (t - 57.2) / 0.5); ctx.globalAlpha = u; ctx.fillStyle = '#ffd166'; ctx.fillRect(x + 470, y, 190, 84);
      ctx.fillStyle = '#081226'; ctx.font = '800 44px "Helvetica Neue", Arial, sans-serif'; ctx.textAlign = 'center'; ctx.fillText(SCORE[2], x + 565, y + 44); ctx.textAlign = 'left'; ctx.globalAlpha = 1; }
  } else if (name) {
    ctx.font = '600 24px "PingFang TC", "Helvetica Neue", sans-serif'; const w = ctx.measureText(name).width + 44;
    rounded(ctx, 48, H - 92, w, 44, 6); ctx.fillStyle = 'rgba(8,18,38,0.78)'; ctx.fill(); ctx.fillStyle = '#ffd166'; ctx.fillRect(48, H - 92, 6, 44);
    ctx.fillStyle = '#fff'; ctx.fillText(name, 70, H - 69);
  }
}
const dummy = new THREE.Object3D();
function draw(t) {
  const f = Math.round(t * FPS), name = applyAt(t);
  key.target.position.set(at3.x, 0.9, at3.z); key.position.set(at3.x + 5, 17, at3.z + 9); fill.target.position.set(at3.x, 0.9, at3.z);
  for (const [i, tx] of ribbons.entries()) tx.offset.x = (t * 0.05 + i * 0.25) % 1;
  const r = rnd(1000 + Math.floor(f / 3)), pos = flashGeo.attributes.position, busy = t > 12.8 && t < 15.5 || t > 42.6 && t < 45.3 || t > 50.8 && t < 52.4 || t > 56;
  for (let i = 0; i < FLASHES; i++) { const k = Math.floor(r() * CROWD), on = r() < (busy ? 0.75 : 0.22); pos.setXYZ(i, flashAt[k * 3], on ? flashAt[k * 3 + 1] : -50, flashAt[k * 3 + 2]); }
  pos.needsUpdate = true;
  for (const [i, b] of beams.entries()) b.material.opacity = 0.022 + 0.012 * Math.sin(t * 0.9 + i);
  confetti.visible = t > 56.4;
  if (confetti.visible) {
    const s = t - 56.4;
    for (let i = 0; i < CONFETTI; i++) { const [x, y, z, ph, sp, rot, wob] = conf[i];
      dummy.position.set(x + Math.sin(ph + s * wob) * 0.6, Math.max(0.02, y - s * sp * 2.6), z + Math.cos(ph * 1.3 + s * wob) * 0.6);
      dummy.rotation.set(rot + s * 5 * wob, ph + s * 3, rot * 0.5 + s * 4); dummy.updateMatrix(); confetti.setMatrixAt(i, dummy.matrix); }
    confetti.instanceMatrix.needsUpdate = true;
  }
  drawBoard(t); cameraAt(t, at3); renderer.render(scene, camera);
  ctx.drawImage(renderer.domElement, 0, 0); overlay(t, name);
}

// ---------------------------------------------------------------- 播放和錄影
let clock0 = performance.now(), playing = false;
function loop() { if (!playing) return; const t = ((performance.now() - clock0) / 1000) % SECONDS; draw(t); statusEl.textContent = `播放中 ${t.toFixed(1)} 秒`; requestAnimationFrame(loop); }
function play() { clock0 = performance.now(); if (!playing) { playing = true; loop(); } }
// 一格一格算、同步送出去：頁面在背景時瀏覽器會把非同步的工作放慢，同步的不會
window.__sync = (a, b, run = WHO + '_athlete') => {
  playing = false; const t0 = performance.now();
  for (let i = a; i < b; i++) {
    draw(i / FPS);
    const d = atob(out.toDataURL('image/jpeg', 0.93).split(',')[1]), u = new Uint8Array(d.length);
    for (let k = 0; k < d.length; k++) u[k] = d.charCodeAt(k);
    const x = new XMLHttpRequest(); x.open('POST', `/frame?i=${i}&run=${encodeURIComponent(run)}`, false); x.send(u);
  }
  return Math.round(performance.now() - t0);
};
function record(i = 0) {
  const n = SECONDS * FPS; if (i >= n) { statusEl.textContent = `錄完了：${n} 格`; window.__done = true; fetch('/done?run=' + encodeURIComponent(params.get('run') || ''), { method: 'POST' }); return; }
  window.__sync(i, Math.min(n, i + 60), params.get('run') || undefined); statusEl.textContent = `錄影中 ${Math.min(n, i + 60)} / ${n} 格`; setTimeout(() => record(i + 60), 0);
}
document.getElementById('play').onclick = play;
document.getElementById('rec').onclick = () => record(0);

new GLTFLoader().load(`assets/${WHO}.glb`, (gltf) => {
  avatar = gltf.scene; scene.add(avatar);
  avatar.traverse((o) => { if (o.isSkinnedMesh) { o.frustumCulled = false; o.castShadow = true; } if (o.isBone) BONES[o.name] = o; });
  avatar.updateMatrixWorld(true);
  for (const [n, b] of Object.entries(BONES)) { REST[n] = b.quaternion.clone(); WORLD[n] = b.getWorldQuaternion(new THREE.Quaternion()); WORLD_INV[n] = WORLD[n].clone().invert(); }
  for (const f of FEET) footRest[f] = BONES[f].getWorldPosition(new THREE.Vector3()).y;
  for (const [k, p] of Object.entries(POSE)) { POSE_Q[k] = {}; for (const b of Object.keys(BONES)) POSE_Q[k][b] = poseQuat(p[b]); }
  window.__ready = true; window.__draw = draw; statusEl.textContent = '載入完成';
  if (params.get('record') === '1') record(0); else play();          // record=1：載入完就開始錄（release.py 用無頭瀏覽器開這個網址）
}, undefined, (e) => { statusEl.textContent = '載入失敗（assets/ 裡要有這個 avatar 的 GLB）：' + e; window.__error = String(e); });
