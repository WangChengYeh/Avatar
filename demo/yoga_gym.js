// 瑜伽教練 demo：一間 3D 建的健身房（gym3d.js）裡，rigged GLB 用自己的骨架做 60 秒的動作，人站在原地。
// 開啟：yoga_gym.html?avatar=gemini|chatgpt      錄影：頁面上的按鈕，或 window.__sync(a, b)（一格一格算，送到 server.py 存成 JPEG）
import * as THREE from 'three';
import { lightUp } from './lit.js';
import { clip, closeUp, PX } from './cut.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { occludeScreen } from './scan.js';
import { buildGym } from './gym3d.js';

const W = 1280, H = 720, FPS = 30, SECONDS = 60;
const params = new URLSearchParams(location.search);
const WHO = params.get('avatar') || 'gemini';
const statusEl = document.getElementById('status');
const num = (k, d) => (params.get(k) === null ? d : parseFloat(params.get(k)));
const EXPOSURE = num('exposure', 0.95), TINT = num('tint', 1), PLACE = [0, 0], DIST = num('dist', 4.0), SWAY = num('sway', 0.5), FACE = 0;   // 調場景用的參數

// ---------------------------------------------------------------- 場景：3D 建的健身房（gym3d.js）；人物由 lit.js 打光
const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(1); renderer.setSize(W * PX, H * PX, false);
renderer.outputColorSpace = THREE.SRGBColorSpace; renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = EXPOSURE;
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
const out = document.createElement('canvas'); out.width = W * PX; out.height = H * PX;        // 畫面 + 字幕，顯示和錄影都用這一張
document.getElementById('stage').appendChild(out);
const ctx = out.getContext('2d'); ctx.scale(PX, PX);

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(38, W / H, 0.1, 200);
const world = new THREE.Group(); scene.add(world);                                  // 人、墊子、影子：整組放在健身房裡的一個位置

function canvasTexture(w, h, draw) {
  const c = document.createElement('canvas'); c.width = w; c.height = h; draw(c.getContext('2d'), w, h);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
}
// 瑜伽墊
const mat = new THREE.Mesh(new THREE.BoxGeometry(1.9, 0.012, 0.75), new THREE.MeshStandardMaterial({ roughness: 0.9,
  map: canvasTexture(512, 200, (g, w, h) => {
    g.fillStyle = '#7b4fa0'; g.fillRect(0, 0, w, h);
    g.fillStyle = 'rgba(0,0,0,0.07)'; for (let x = 0; x < w; x += 8) g.fillRect(x, 0, 2, h);
  }) }));
mat.position.y = 0.006; mat.receiveShadow = true; world.add(mat);
// 腳下一塊柔的暗圈
const shadow = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.MeshBasicMaterial({ transparent: true, depthWrite: false,
  map: canvasTexture(256, 256, (g, w, h) => {
    const k = g.createRadialGradient(w / 2, h / 2, 0, w / 2, h / 2, w / 2);
    k.addColorStop(0, 'rgba(0,0,0,0.42)'); k.addColorStop(0.6, 'rgba(0,0,0,0.14)'); k.addColorStop(1, 'rgba(0,0,0,0)');
    g.fillStyle = k; g.fillRect(0, 0, w, h);
  }) }));
shadow.rotation.x = -Math.PI / 2; shadow.position.y = 0.016; world.add(shadow);
const sun = new THREE.DirectionalLight(0xffffff, 1.6); sun.position.set(2.2, 7, 3.4); sun.castShadow = true;        // 頭頂的燈
sun.shadow.mapSize.set(4096, 4096); sun.shadow.camera.left = sun.shadow.camera.bottom = -7.5; sun.shadow.camera.right = sun.shadow.camera.top = 7.5;
sun.shadow.camera.near = 1; sun.shadow.camera.far = 20; sun.shadow.radius = 5; sun.shadow.bias = -0.0005; sun.shadow.normalBias = 0.02; world.add(sun, sun.target);
await buildGym(scene, renderer); const ao = occludeScreen(renderer, scene, camera, W * PX, H * PX, { radius: .35, strength: .7 });

// ---------------------------------------------------------------- 姿勢：每根骨頭繞房間的軸轉幾度（T 字站姿時的讀法；x 她的左手邊，y 上，z 前）
const X = [1, 0, 0], Y = [0, 1, 0], Z = [0, 0, 1];
const ARMS_DOWN = { LeftArm: [[Z, -75]], RightArm: [[Z, 75]] };
const ARMS_UP = { LeftArm: [[Z, 85]], RightArm: [[Z, -85]] };
const POSE = {
  T: { name: 'T 字站姿' },
  down: { name: '預備', ...ARMS_DOWN },
  bow: { name: '敬禮', ...ARMS_DOWN, Spine: [[X, 25]], Spine1: [[X, 20]], Neck: [[X, 15]] },
  up: { name: '手臂上舉', ...ARMS_UP },
  sideL: { name: '側彎', Spine: [[Z, -14]], Spine1: [[Z, -14]], Spine2: [[Z, -14]], LeftArm: [[Z, -38]], RightArm: [[Z, -85]] },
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
  world.worldToLocal(v1); const s = 0.95 - 1.2 * lift; shadow.position.set(v1.x, 0.016, v1.z); shadow.scale.set(s, s * 0.8, 1);
  return u < 0.5 ? POSE[a].name : POSE[b].name;
}
// 頭部的鏡頭（人，2026-12-02：「我要有頭部特寫」）：相機不動，鏡頭拉近到頭，再拉回來。[開始, 結束] 秒
const CLOSE = [[-2, 2.5], [27.0, 30.6], [43.6, 47.2], [57.9, 62]];
const head = new THREE.Vector3();
function level(x, y, z) {
  const p = camera.position; camera.lookAt(x, p.y, z); const e = camera.projectionMatrix.elements;
  e[9] = e[5] * (y - p.y) / Math.hypot(x - p.x, z - p.z); camera.projectionMatrixInverse.copy(camera.projectionMatrix).invert();
}
function cameraAt(t) {
  if (closeUp(camera, BONES, FACE)) return;
  // 場景是立體的：相機慢慢繞到左右兩邊
  const az = THREE.MathUtils.degToRad(FACE) + SWAY * Math.sin(2 * Math.PI * t / 24);
  const dist = DIST - 0.15 * Math.sin(2 * Math.PI * t / 30), h = 1.4 + 0.08 * Math.sin(2 * Math.PI * t / 17);
  camera.position.set(PLACE[0] + Math.sin(az) * dist, h, PLACE[1] + Math.cos(az) * dist);
  let z = 0; for (const [t0, t1] of CLOSE) z = Math.max(z, ease(Math.min(1, Math.max(0, Math.min(t - t0, t1 - t) / 0.9))));
  BONES.Head.getWorldPosition(head); head.y += 0.07;                                  // 頭骨在脖子上面：往上一點是臉的中間
  camera.fov = 38 + (11.5 - 38) * z; camera.updateProjectionMatrix();
  // 鏡頭永遠水平，用移軸對準要看的高度：往下看的鏡頭會讓柱子往外斜（人：「後面的設備是傾斜的」）
  level(PLACE[0] + (head.x - PLACE[0]) * z, 1.0 + (head.y - 1.0) * z, PLACE[1] + (head.z - PLACE[1]) * z);
  if (params.get('zoom')) { camera.fov = num('zoom', 12); camera.updateProjectionMatrix(); level(PLACE[0], num('aimy', 1.4), PLACE[1]); }   // 看細部用：?zoom=視角&aimy=高度
}
// 跟練課（?class=1，頁面 yoga_class.html）：畫面上多三樣東西——教練的口令、呼吸的圈（4 秒吸、4 秒吐）、整堂課的進度
const CLASS = params.get('class') === '1' || document.body.dataset.class === '1';
const CUES = [[0, '歡迎，我們開始'], [5.3, '吸氣，手臂上舉'], [7.6, '側彎，肋骨打開'], [11.1, '換邊'], [14.8, '吐氣，前彎'], [20.9, '吸氣，後彎'],
  [26.8, '扭轉，肩膀放鬆'], [31.4, '戰士二，膝蓋對腳尖'], [36.9, '換邊'], [42.4, '樹式，保持平衡'], [49.4, '單腳平衡，看前方'], [53.0, '輕輕跳躍'], [57.4, '很好，謝謝大家']];
const PARTS = [[0, '暖身'], [5.3, '伸展'], [26.8, '扭轉'], [31.4, '站姿'], [42.4, '平衡'], [53.0, '跳躍'], [57.4, '結束']];
function classOverlay(t) {
  let cue = CUES[0][1], since = 0; for (const [at, text] of CUES) if (t >= at) { cue = text; since = at; }
  ctx.font = '500 22px -apple-system, "PingFang TC", sans-serif'; ctx.fillStyle = 'rgba(0,0,0,0.35)'; ctx.fillText(cue, 42, H - 78); ctx.fillStyle = '#ffe9a8'; ctx.fillText(cue, 40, H - 80);
  // 呼吸的圈：吸氣變大，吐氣變小
  const ph = (((t - since) + (cue.startsWith('吐氣') ? 4 : 0)) % 8) / 8,                 // 每句口令重新起一口氣：口令說吐氣就從吐氣開始
  inhale = ph < 0.5, k = inhale ? ph * 2 : 2 - ph * 2, r = 26 + 22 * ease(k), cx = W - 96, cy = H - 96;
  ctx.beginPath(); ctx.arc(cx, cy, 50, 0, 2 * Math.PI); ctx.fillStyle = 'rgba(0,0,0,0.28)'; ctx.fill();
  ctx.beginPath(); ctx.arc(cx, cy, r, 0, 2 * Math.PI); ctx.fillStyle = inhale ? 'rgba(150,215,255,0.85)' : 'rgba(255,255,255,0.6)'; ctx.fill();
  ctx.font = '600 17px -apple-system, "PingFang TC", sans-serif'; ctx.textAlign = 'center'; ctx.fillStyle = '#10202c'; ctx.fillText(inhale ? '吸氣' : '吐氣', cx, cy + 6); ctx.textAlign = 'left';
  // 進度：一條線，分成幾段，現在這一段亮
  const x0 = 40, x1 = W - 40, y = H - 18;
  ctx.fillStyle = 'rgba(255,255,255,0.25)'; ctx.fillRect(x0, y, x1 - x0, 3); ctx.fillStyle = '#ffffff'; ctx.fillRect(x0, y, (x1 - x0) * t / SECONDS, 3);
  ctx.font = '13px -apple-system, "PingFang TC", sans-serif';
  PARTS.forEach(([at, text], i) => { const end = i + 1 < PARTS.length ? PARTS[i + 1][0] : SECONDS, on = t >= at && t < end;
    ctx.fillStyle = on ? '#ffffff' : 'rgba(255,255,255,0.5)'; ctx.fillRect(x0 + (x1 - x0) * at / SECONDS, y - 4, 1, 11); if (end - at > 3 || on) ctx.fillText(text, x0 + (x1 - x0) * at / SECONDS + 5, y - 6); });
}
function draw(t) {
  const name = applyAt(t); cameraAt(t); renderer.render(scene, camera); ao();
  ctx.drawImage(renderer.domElement, 0, 0, W, H);
  if (CLASS) classOverlay(t);
  ctx.font = '600 30px -apple-system, "PingFang TC", sans-serif'; ctx.textBaseline = 'alphabetic';
  const by = CLASS ? 68 : 0;
  ctx.fillStyle = 'rgba(0,0,0,0.35)'; ctx.fillText(name, 42, H - 40 - by); ctx.fillStyle = '#ffffff'; ctx.fillText(name, 40, H - 42 - by);
  ctx.font = '16px -apple-system, "PingFang TC", sans-serif'; ctx.fillStyle = 'rgba(255,255,255,0.95)'; ctx.shadowColor = 'rgba(0,0,0,0.75)'; ctx.shadowBlur = 5;
  ctx.fillText(`${WHO} avatar_001 · three.js`, 40, 40);
  const at = CUT.now || t, m = Math.floor(at / 60), s = Math.floor(at % 60); ctx.textAlign = 'right';
  ctx.fillText(`${m}:${String(s).padStart(2, '0')} / ${CUT.seconds >= 60 ? '1:00' : '0:' + CUT.seconds}`, W - 40, 40); ctx.textAlign = 'left'; ctx.shadowBlur = 0;
}

// ---------------------------------------------------------------- 播放和錄影
let clock0 = performance.now(), playing = false;
function loop() { if (!playing) return; const t = ((performance.now() - clock0) / 1000) % CUT.seconds; CUT.draw(draw, t, ctx); statusEl.textContent = `播放中 ${t.toFixed(1)} 秒`; requestAnimationFrame(loop); }
function play() { clock0 = performance.now(); if (!playing) { playing = true; loop(); } }
// 一格一格算、同步送出去：頁面在背景時瀏覽器會把非同步的工作放慢，同步的不會
window.__sync = (a, b, run = WHO + '_yoga_coach') => {
  playing = false; const t0 = performance.now();
  for (let i = a; i < b; i++) {
    CUT.draw(draw, i / CUT.fps, ctx);
    const d = atob(out.toDataURL('image/jpeg', 0.93).split(',')[1]), u = new Uint8Array(d.length);
    for (let k = 0; k < d.length; k++) u[k] = d.charCodeAt(k);
    const x = new XMLHttpRequest(); x.open('POST', `/frame?i=${i}&run=${encodeURIComponent(run)}`, false); x.send(u);
  }
  return Math.round(performance.now() - t0);
};
function record(i = 0) {
  const n = Math.round(CUT.seconds * CUT.fps); if (i >= n) { statusEl.textContent = `錄完了：${n} 格`; window.__done = true; fetch('/done?run=' + encodeURIComponent(params.get('run') || ''), { method: 'POST' }); return; }
  window.__sync(i, Math.min(n, i + 60), params.get('run') || undefined); statusEl.textContent = `錄影中 ${Math.min(n, i + 60)} / ${n} 格`; setTimeout(() => record(i + 60), 0);
}
document.getElementById('play').onclick = play;
document.getElementById('rec').onclick = () => record(0);

world.position.set(PLACE[0], 0, PLACE[1]); world.rotation.y = THREE.MathUtils.degToRad(FACE);
  // 人物用不受光的 GLB，lit.js 換成吃場景的光（頭的法線抹平過，臉上不會有暗帶）
const CUT = await clip('yoga', params.get('class') === '1' || document.body.dataset.class === '1' ? SECONDS : 0);
  new GLTFLoader().load(`assets/${WHO}.glb`, (gltf) => {
    avatar = gltf.scene; world.add(avatar);
    avatar.traverse((o) => { if (o.isSkinnedMesh) { o.frustumCulled = false; o.castShadow = true; o.material.toneMapped = false; o.material.color.setScalar(TINT); } if (o.isBone) BONES[o.name] = o; }); lightUp(avatar, { gain: 1.5, rim: .5 });
    world.updateMatrixWorld(true);
    const base = world.getWorldQuaternion(new THREE.Quaternion()).invert();          // 姿勢是用人自己的軸寫的：把整組在房間裡的轉向拿掉
    for (const [n, b] of Object.entries(BONES)) { REST[n] = b.quaternion.clone(); WORLD[n] = base.clone().multiply(b.getWorldQuaternion(new THREE.Quaternion())); WORLD_INV[n] = WORLD[n].clone().invert(); }
    for (const f of FEET) footRest[f] = BONES[f].getWorldPosition(new THREE.Vector3()).y;
    for (const [k, p] of Object.entries(POSE)) { POSE_Q[k] = {}; for (const b of Object.keys(BONES)) POSE_Q[k][b] = poseQuat(p[b]); }
    window.__ready = true; window.__draw = draw; statusEl.textContent = '載入完成';
    if (params.get('sheet')) {                                       // sheet=秒,秒：那幾格拼成一張，送到 frames/sheet
      const ts = params.get('sheet').split(',').map(Number), n = +(params.get('cols') || 4), w = 640, h = 360, c = document.createElement('canvas'); c.width = n * w; c.height = Math.ceil(ts.length / n) * h;
      ts.forEach((t, i) => { draw(t); c.getContext('2d').drawImage(out, (i % n) * w, Math.floor(i / n) * h, w, h); });
      const d = atob(c.toDataURL('image/jpeg', 0.92).split(',')[1]), u = new Uint8Array(d.length); for (let k = 0; k < d.length; k++) u[k] = d.charCodeAt(k);
      const x = new XMLHttpRequest(); x.open('POST', '/frame?i=0&run=sheet', false); x.send(u); fetch('/done?run=sheet', { method: 'POST' });
    } else if (params.get('record') === '1') record(0); else play();
  }, undefined, (e) => { statusEl.textContent = '載入失敗（assets/ 裡要有這個 avatar 的 GLB：' + WHO + '.glb）：' + e; window.__error = String(e); });
