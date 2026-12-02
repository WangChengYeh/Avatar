// 瑜伽教練 demo：three.js 的 3D 空間裡，rigged GLB 用自己的骨架做 60 秒的動作，人站在原地。
// 開啟：yoga_coach.html?avatar=gemini|chatgpt      錄影：頁面上的按鈕，或 window.__sync(a, b)（一格一格算，送到 server.py 存成 JPEG）
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

const W = 1280, H = 720, FPS = 30, SECONDS = 60;
const params = new URLSearchParams(location.search);
const WHO = params.get('avatar') || 'gemini';
const statusEl = document.getElementById('status');

// ---------------------------------------------------------------- 場景
const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(1); renderer.setSize(W, H, false);
renderer.outputColorSpace = THREE.SRGBColorSpace;
const out = document.createElement('canvas'); out.width = W; out.height = H;        // 畫面 + 字幕，顯示和錄影都用這一張
document.getElementById('stage').appendChild(out);
const ctx = out.getContext('2d');

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(32, W / H, 0.1, 60);

function canvasTexture(w, h, draw) {
  const c = document.createElement('canvas'); c.width = w; c.height = h; draw(c.getContext('2d'), w, h);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
}
// 背景：上暗下亮的攝影棚
scene.background = canvasTexture(16, 512, (g, w, h) => {
  const k = g.createLinearGradient(0, 0, 0, h);
  k.addColorStop(0, '#0d1220'); k.addColorStop(0.55, '#1c2740'); k.addColorStop(1, '#39507a');
  g.fillStyle = k; g.fillRect(0, 0, w, h);
});
// 地板：一圈光，往外暗下去，上面有細的同心圓和放射線
const floor = new THREE.Mesh(new THREE.CircleGeometry(9, 96), new THREE.MeshBasicMaterial({
  map: canvasTexture(1024, 1024, (g, w, h) => {
    const k = g.createRadialGradient(w / 2, h / 2, 0, w / 2, h / 2, w / 2);
    k.addColorStop(0, '#c9d6ee'); k.addColorStop(0.18, '#8fa5cc'); k.addColorStop(0.5, '#3d5484'); k.addColorStop(1, '#141c30');
    g.fillStyle = k; g.fillRect(0, 0, w, h);
    g.strokeStyle = 'rgba(255,255,255,0.10)'; g.lineWidth = 1.5;
    for (let r = 40; r < w / 2; r += 40) { g.beginPath(); g.arc(w / 2, h / 2, r, 0, Math.PI * 2); g.stroke(); }
    for (let a = 0; a < 24; a++) { g.beginPath(); g.moveTo(w / 2, h / 2); g.lineTo(w / 2 + Math.cos(a * Math.PI / 12) * w, h / 2 + Math.sin(a * Math.PI / 12) * w); g.stroke(); }
  }) }));
floor.rotation.x = -Math.PI / 2; scene.add(floor);
// 瑜伽墊
const mat = new THREE.Mesh(new THREE.PlaneGeometry(1.9, 0.75), new THREE.MeshBasicMaterial({
  map: canvasTexture(512, 200, (g, w, h) => {
    g.fillStyle = '#2f8f83'; g.fillRect(0, 0, w, h);
    g.strokeStyle = 'rgba(255,255,255,0.25)'; g.lineWidth = 6; g.strokeRect(8, 8, w - 16, h - 16);
    g.fillStyle = 'rgba(0,0,0,0.06)'; for (let x = 0; x < w; x += 8) g.fillRect(x, 0, 2, h);
  }) }));
mat.rotation.x = -Math.PI / 2; mat.position.y = 0.004; scene.add(mat);
// 腳下的影子：一塊跟著人走的暗圈
const shadow = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.MeshBasicMaterial({
  transparent: true, depthWrite: false,
  map: canvasTexture(256, 256, (g, w, h) => {
    const k = g.createRadialGradient(w / 2, h / 2, 0, w / 2, h / 2, w / 2);
    k.addColorStop(0, 'rgba(0,0,0,0.55)'); k.addColorStop(0.6, 'rgba(0,0,0,0.18)'); k.addColorStop(1, 'rgba(0,0,0,0)');
    g.fillStyle = k; g.fillRect(0, 0, w, h);
  }) }));
shadow.rotation.x = -Math.PI / 2; shadow.position.y = 0.008; scene.add(shadow);
// 後面幾根光柱，給空間一點深度
for (let i = 0; i < 7; i++) {
  const a = (i - 3) * 0.42, r = 7.5;
  const beam = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.55, 7, 20, 1, true), new THREE.MeshBasicMaterial({
    color: i % 2 ? 0x7fb4ff : 0xffd9a0, transparent: true, opacity: 0.10, side: THREE.DoubleSide, depthWrite: false }));
  beam.position.set(Math.sin(a) * r, 3.5, -Math.cos(a) * r); scene.add(beam);
}

// ---------------------------------------------------------------- 姿勢：每根骨頭繞房間的軸轉幾度（T 字站姿時的讀法；x 她的左手邊，y 上，z 前）
const X = [1, 0, 0], Y = [0, 1, 0], Z = [0, 0, 1];
const ARMS_DOWN = { LeftArm: [[Z, -75]], RightArm: [[Z, 75]] };
const ARMS_UP = { LeftArm: [[Z, 85]], RightArm: [[Z, -85]] };
const POSE = {
  T: { name: 'T 字站姿' },
  down: { name: '預備', ...ARMS_DOWN },
  bow: { name: '敬禮', ...ARMS_DOWN, Spine: [[X, 25]], Spine1: [[X, 20]], Neck: [[X, 15]] },
  up: { name: '手臂上舉', ...ARMS_UP },
  sideL: { name: '側彎', Spine: [[Z, -14]], Spine1: [[Z, -14]], Spine2: [[Z, -14]], LeftArm: [[Z, -75]], RightArm: [[Z, -85]] },
  fold: { name: '前彎', Spine: [[X, 35]], Spine1: [[X, 35]], Spine2: [[X, 25]], Neck: [[X, 10]], ...ARMS_UP },
  back: { name: '後彎', Spine: [[X, -15]], Spine1: [[X, -20]], Spine2: [[X, -20]], Neck: [[X, -20]], ...ARMS_UP },
  warriorL: { name: '戰士二', LeftUpLeg: [[Y, 90], [Z, 60]], LeftLeg: [[X, 60]], RightUpLeg: [[Z, -30]], Neck: [[Y, 45]] },
  treeR: { name: '樹式', RightUpLeg: [[Y, -80], [Z, -50]], RightLeg: [[X, 125]], ...ARMS_UP },
  arabesqueL: { name: '平衡', LeftUpLeg: [[X, 62]], Spine: [[X, 14]], Spine1: [[X, 10]], Neck: [[X, -18]], LeftArm: [[Z, 12]], RightArm: [[Z, -12]] },
  crouch: { name: '跳躍', LeftUpLeg: [[X, -48]], RightUpLeg: [[X, -48]], LeftLeg: [[X, 82]], RightLeg: [[X, 82]], Spine: [[X, 16]],
            LeftArm: [[Z, -62], [X, 25]], RightArm: [[Z, 62], [X, 25]] },
  star: { name: '跳躍', LeftUpLeg: [[Z, 26]], RightUpLeg: [[Z, -26]], LeftArm: [[Z, 48]], RightArm: [[Z, -48]] },
  twistL: { name: '扭轉', Spine: [[Y, 20]], Spine1: [[Y, 20]], Spine2: [[Y, 20]], Neck: [[Y, 20]] },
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
POSE.sideR = mirrored(POSE.sideL); POSE.warriorR = mirrored(POSE.warriorL); POSE.twistR = mirrored(POSE.twistL);
// 手舉過頭不是只轉上臂：鎖骨（Shoulder）分擔一部分，跟人一樣。全部給上臂，肩膀頂會凹一塊（人，2026-12-02：「手臂舉直，肩膀有凹洞」）
// 上臂往上超過 45° 的部分，鎖骨最多分擔 30°（85° 時 30°）
for (const p of Object.values(POSE)) for (const [side, up] of [['Left', 1], ['Right', -1]]) {
  const t = p[side + 'Arm'];
  if (!t || t.length !== 1 || t[0][0] !== Z || p[side + 'Shoulder']) continue;
  const a = up * t[0][1], share = Math.min(30, Math.max(0, (a - 45) * 0.75));
  if (share > 0) { p[side + 'Shoulder'] = [[Z, up * share]]; p[side + 'Arm'] = [[Z, up * (a - share)]]; }
}

// 時間表：[秒, 姿勢, 離地（公尺）]
const KEYS = [
  [0, 'T'], [1.5, 'down'], [3, 'bow'], [4.5, 'down'],
  [6, 'up'], [8, 'sideL'], [10, 'up'], [11.5, 'sideR'], [13.5, 'up'],
  [15.5, 'fold'], [17.5, 'fold'], [19.5, 'up'], [21.5, 'back'], [23, 'back'], [24.5, 'up'],
  [26, 'T'], [27.5, 'twistL'], [29, 'twistR'], [30.5, 'T'],
  [32, 'warriorL'], [34.5, 'warriorL'], [36, 'T'], [37.5, 'warriorR'], [40, 'warriorR'], [41.5, 'up'],
  [43, 'treeR'], [47, 'treeR'], [48.5, 'T'],
  [50, 'arabesqueL'], [52, 'arabesqueL'], [53.2, 'down'],
  [53.8, 'crouch'], [54.25, 'star', 0.24], [54.7, 'crouch'], [55.15, 'star', 0.24], [55.6, 'crouch'], [56.05, 'star', 0.24], [56.6, 'down'],
  [57.3, 'bow'], [58.1, 'down'], [60, 'down'],
];
const ORBIT = [43.0, 47.5];                         // 樹式那一段，相機繞人一圈

// ---------------------------------------------------------------- 骨架
const BONES = {}, REST = {}, WORLD = {}, WORLD_INV = {}, POSE_Q = {};
let avatar = null, footRest = {};
const FEET = ['LeftFoot', 'RightFoot', 'LeftToeBase', 'RightToeBase'];
const q1 = new THREE.Quaternion(), q2 = new THREE.Quaternion(), v1 = new THREE.Vector3();

function poseQuat(turns) {                           // 一根骨頭在這個姿勢的轉動（房間的軸）
  const q = new THREE.Quaternion();
  for (const [ax, deg] of turns || []) q.premultiply(q1.setFromAxisAngle(v1.set(ax[0], ax[1], ax[2]), THREE.MathUtils.degToRad(deg)));
  return q;
}
const ease = (u) => u * u * u * (u * (u * 6 - 15) + 10);
function applyAt(t) {
  let i = 0; while (i < KEYS.length - 2 && t >= KEYS[i + 1][0]) i++;
  const [t0, a, la = 0] = KEYS[i], [t1, b, lb = 0] = KEYS[i + 1];
  const u = ease(Math.min(1, Math.max(0, (t - t0) / Math.max(1e-6, t1 - t0))));
  for (const name of Object.keys(BONES)) {
    q2.copy(POSE_Q[a][name]).slerp(POSE_Q[b][name], u);                               // 房間裡的轉動
    BONES[name].quaternion.copy(REST[name]).multiply(q1.copy(WORLD_INV[name]).multiply(q2).multiply(WORLD[name]));
  }
  // 腳踩在地上：最低的那隻腳回到它站著時的高度；跳的時候再加離地的高度
  avatar.position.y = 0; avatar.updateMatrixWorld(true);
  let low = Infinity;
  for (const f of FEET) low = Math.min(low, BONES[f].getWorldPosition(v1).y - footRest[f]);
  const lift = la + (lb - la) * u;
  avatar.position.y = -low + lift; avatar.updateMatrixWorld(true);
  BONES.Hips.getWorldPosition(v1);
  const s = 0.95 - 1.2 * lift; shadow.position.set(v1.x, 0.008, v1.z); shadow.scale.set(s, s * 0.8, 1);
  return u < 0.5 ? POSE[a].name : POSE[b].name;
}
// 頭部的鏡頭（人，2026-12-02：「我要有頭部特寫」）：鏡頭拉近到頭，再拉回來。[開始, 結束] 秒
const CLOSE = [[-2, 2.5], [27.0, 30.6], [48.0, 50.0], [57.9, 62]];
const head = new THREE.Vector3();
function cameraAt(t) {
  let az = 0.42 * Math.sin(2 * Math.PI * t / 21);
  const o = Math.min(1, Math.max(0, (t - ORBIT[0]) / (ORBIT[1] - ORBIT[0]))); az += 2 * Math.PI * ease(o);
  const dist = 4.25 - 0.15 * Math.sin(2 * Math.PI * t / 30), h = 1.3 + 0.18 * Math.sin(2 * Math.PI * t / 17);
  camera.position.set(Math.sin(az) * dist, h, Math.cos(az) * dist);
  let z = 0; for (const [t0, t1] of CLOSE) z = Math.max(z, ease(Math.min(1, Math.max(0, Math.min(t - t0, t1 - t) / 0.9))));
  BONES.Head.getWorldPosition(head); head.y += 0.07;
  camera.fov = 32 + (10 - 32) * z; camera.updateProjectionMatrix();
  camera.lookAt(head.x * z, 1.06 + (head.y - 1.06) * z, head.z * z);
}
function draw(t) {
  const name = applyAt(t); cameraAt(t); renderer.render(scene, camera);
  ctx.drawImage(renderer.domElement, 0, 0);
  ctx.font = '600 30px -apple-system, "PingFang TC", sans-serif'; ctx.textBaseline = 'alphabetic';
  ctx.fillStyle = 'rgba(0,0,0,0.35)'; ctx.fillText(name, 42, H - 40); ctx.fillStyle = '#ffffff'; ctx.fillText(name, 40, H - 42);
  ctx.font = '16px -apple-system, "PingFang TC", sans-serif'; ctx.fillStyle = 'rgba(255,255,255,0.7)';
  ctx.fillText(`${WHO} avatar_001 · three.js`, 40, 40);
  const m = Math.floor(t / 60), s = Math.floor(t % 60); ctx.textAlign = 'right';
  ctx.fillText(`${m}:${String(s).padStart(2, '0')} / 1:00`, W - 40, 40); ctx.textAlign = 'left';
}

// ---------------------------------------------------------------- 播放和錄影
let clock0 = performance.now(), playing = false;
function loop() { if (!playing) return; const t = ((performance.now() - clock0) / 1000) % SECONDS; draw(t); statusEl.textContent = `播放中 ${t.toFixed(1)} 秒`; requestAnimationFrame(loop); }
function play() { clock0 = performance.now(); if (!playing) { playing = true; loop(); } }
// 一格一格算、同步送出去：頁面在背景時瀏覽器會把非同步的工作放慢，同步的不會
window.__sync = (a, b, run = WHO + '_yoga_coach') => {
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
  avatar.traverse((o) => { if (o.isSkinnedMesh) o.frustumCulled = false; if (o.isBone) BONES[o.name] = o; });
  avatar.updateMatrixWorld(true);
  for (const [n, b] of Object.entries(BONES)) { REST[n] = b.quaternion.clone(); WORLD[n] = b.getWorldQuaternion(new THREE.Quaternion()); WORLD_INV[n] = WORLD[n].clone().invert(); }
  for (const f of FEET) footRest[f] = BONES[f].getWorldPosition(new THREE.Vector3()).y;
  for (const [k, p] of Object.entries(POSE)) { POSE_Q[k] = {}; for (const b of Object.keys(BONES)) POSE_Q[k][b] = poseQuat(p[b]); }
  window.__ready = true; window.__draw = draw; statusEl.textContent = '載入完成';
  if (params.get('record') === '1') record(0); else play();          // record=1：載入完就開始錄（release.py 用無頭瀏覽器開這個網址）
}, undefined, (e) => { statusEl.textContent = '載入失敗（assets/ 裡要有這個 avatar 的 GLB）：' + e; window.__error = String(e); });
