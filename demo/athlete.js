// 運動選手 demo：three.js 的國際賽場館裡，rigged GLB 用自己的骨架做 60 秒的地板動作。
// 開啟：athlete.html?avatar=gemini|chatgpt      錄影：頁面上的按鈕，或 window.__sync(a, b)（一格一格算，送到 server.py 存成 JPEG）
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

const W = 1280, H = 720, FPS = 30, SECONDS = 60;
const params = new URLSearchParams(location.search);
const WHO = params.get('avatar') || 'gemini';
const ATHLETE = 'LUNA', EVENT = 'FLOOR EXERCISE FINAL', MEET = 'AVATAR GYMNASTICS CHAMPIONSHIPS 2026', SCORE = ['5.800', '8.533', '14.333'];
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

// ---------------------------------------------------------------- 體操服：長袖、長腿的連身衣，照綁骨架時的座標畫在這一頁的材質上（GLB 不動）
function leotard(m) { m = m.clone(); m.onBeforeCompile = (s) => {
  s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vR, vN2, vE;').replace('#include <project_vertex>', '#include <project_vertex>\nvR = position; vE = -mvPosition.xyz; vN2 = normalize(transformedNormal);');
  s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>
    varying vec3 vR, vN2, vE; float h31(vec3 p) { p = fract(p * vec3(.1031, .1030, .0973)); p += dot(p, p.yzx + 33.33); return fract((p.x + p.y) * p.z); }`).replace('#include <opaque_fragment>', `
    vec3 c = diffuseColor.rgb, N = normalize(vN2), E = normalize(vE); N *= sign(dot(N, E)); float ax = abs(vR.x), y = vR.y, nv = clamp(dot(N, E), 0., 1.);
    float li = .5 + .5 * dot(N, normalize((viewMatrix * vec4(.3, .85, .45, 0.)).xyz));
    float top = mix(1.352, 1.292 + 1.05 * ax, smoothstep(-.05, .0, vR.z)); top = max(top, step(.085, ax) * 1.45);
    float on = smoothstep(.0025, -.0025, y - top) * smoothstep(1.405, 1.395, y) * smoothstep(.118, .122, y) * smoothstep(.512, .508, ax);
    float arm = smoothstep(.17, .21, ax) * step(1.1, y), sw = y - 1.03 - .9 * vR.x * (1. - arm);                          // sw：從一邊肩膀斜到另一邊腰的帶子
    vec3 red = vec3(.46, .012, .045), navy = vec3(.012, .02, .075), white = vec3(.86, .88, .93), gold = vec3(.80, .50, .13);
    vec3 cl = mix(navy, red, smoothstep(.62, 1.0, y)); cl = mix(cl, white, smoothstep(.055, .045, abs(sw)) * step(.80, y) * (1. - arm)); cl = mix(cl, gold, smoothstep(.006, .004, abs(abs(sw) - .058)) * step(.80, y) * (1. - arm));
    cl = mix(cl, mix(red, white, smoothstep(.24, .46, ax)), arm); cl = mix(cl, gold, max(smoothstep(.008, .005, top - y) * step(ax, .085), max(smoothstep(.500, .503, ax), smoothstep(.130, .126, y))));
    float leg = step(y, .8), st = smoothstep(.010, .007, abs(vR.z + .03)) * step(.05, ax) * leg; cl = mix(cl, gold * .9, st);       // 腿外側一條金線
    vec3 g = floor(vR * 85.), o = fract(vR * 85.) - .5; float hh = h31(g), dens = mix(.10, .30, smoothstep(.12, .0, abs(sw))) * smoothstep(.35, .95, y) + arm * .08, cr = step(hh, dens) * smoothstep(.34, .22, length(o)), tw = pow(fract(hh * 91.7 + dot(N, E) * 3.1 + dot(E, vec3(2.3, 1.7, .9))), 6.);        // 水鑽
    cl = cl * (.55 + .62 * li) + .10 * pow(1. - nv, 3.) + pow(clamp(li, 0., 1.), 10.) * .07; cl += cr * (.10 + 1.1 * tw) * vec3(1., .96, .88);
    c = mix(c * (.93 + .1 * li), cl, on); outgoingLight = c;
    #include <opaque_fragment>`); }; m.customProgramCacheKey = () => 'leotard'; return m; }

// ---------------------------------------------------------------- 姿勢：每根骨頭繞房間的軸轉幾度（T 字站姿時的讀法；x 她的左手邊，y 上，z 前）
const X = [1, 0, 0], Y = [0, 1, 0], Z = [0, 0, 1];
const both = (bone, f) => ({ ['Left' + bone]: f(1), ['Right' + bone]: f(-1) });       // 左右對稱：f(1) 是左邊，f(-1) 是右邊
const spine = (d) => ({ Spine: [[X, d]], Spine1: [[X, d]], Spine2: [[X, d]] });
const arms = (up, fwd = 0, bend = 0, roll = 0) => ({ ...both('Arm', (g) => [[X, -roll], [Z, g * up], [X, -fwd]]), ...both('ForeArm', (g) => [[Y, -g * bend]]) });   // 手臂：抬高、往前、手肘彎
const over = (u = 60) => ({ ...both('Shoulder', (g) => [[Z, g * 28]]), ...both('Arm', (g) => [[X, -50], [Z, g * u]]) });                         // 手舉過頭：鎖骨分擔，肩膀頂才不會凹
const palms = both('Hand', (g) => [[Z, g * 70]]);                                     // 手撐地：手掌往後翻
const legs = (hip, knee = 0, foot = 30) => ({ ...both('UpLeg', () => [[X, hip]]), ...both('Leg', () => [[X, knee]]), ...both('Foot', () => [[X, foot]]) });   // 腿併攏：髖（負的往前）、膝、腳背
const split = (front, back, kf = 0, kb = 0) => ({ LeftUpLeg: [[X, front]], RightUpLeg: [[X, back]], LeftLeg: [[X, kf]], RightLeg: [[X, kb]], ...both('Foot', () => [[X, 35]]) });
const POSE = {
  down: { ...arms(-75) }, up: { ...over() }, salute: { ...arms(55), Spine2: [[X, -6]], Neck: [[X, -8]] },
  presA: { ...over(), ...spine(-9), Neck: [[X, -10]], RightUpLeg: [[X, 14]], RightFoot: [[X, 35]] },
  presB: { LeftShoulder: [[Z, 28]], LeftArm: [[X, -50], [Z, 60]], RightArm: [[Z, 12]], Spine: [[Z, -8]], Spine1: [[Z, -8]], Neck: [[Z, -8], [Y, 20]], LeftUpLeg: [[Z, 16]], LeftFoot: [[X, 35]] },
  hipL: { ...arms(-45, 0, 95), Spine: [[Z, 8]], Spine1: [[Z, 8]], Neck: [[Y, -20]], RightUpLeg: [[Z, -14]], RightFoot: [[X, 30]] },
  wave1: { ...arms(10, 40, 40), ...spine(16), Neck: [[X, 12]], ...legs(-25, 45, -20) }, wave2: { ...over(50), ...spine(-16), Neck: [[X, -16]], ...legs(-12, 24, -12) },
  runL: { ...split(-62, 24, 70, 34), LeftArm: [[Z, -72], [X, 32]], RightArm: [[Z, 72], [X, -32]], LeftForeArm: [[Y, -85]], RightForeArm: [[Y, 85]], ...spine(4) },
  hurdle: { ...split(-70, 12, 75, 5), ...over(), ...spine(-2) },
  reach: { ...split(-70, 22, 50, 5), ...over(), ...spine(8) },
  cart: { ...split(-35, 62), ...over(), ...palms }, hs: { ...over(64), ...palms, ...legs(6), ...spine(-3) },
  snap: { ...over(), ...spine(14), ...legs(-48, 12, 0) }, sit: { ...over(40), ...spine(-2), ...legs(-38, 52, -14) },
  arch: { ...over(64), ...palms, ...spine(-17), Neck: [[X, -22]], ...legs(24, 8) }, fly: { ...over(), ...spine(-13), Neck: [[X, -12]], ...legs(20, 30) },
  set: { ...over(), ...spine(-3), ...legs(2, 4) },
  tuck: { ...arms(-58, 62, 45), ...spine(20), Neck: [[X, 14]], ...legs(-112, 125) },
  pike: { ...arms(-40, 80, 5), ...spine(22), Neck: [[X, 12]], ...legs(-108, 0) },
  layout: { ...arms(-72, 6, 15), ...spine(-4), ...legs(4) }, wrap: { ...arms(-62, 38, 105), ...spine(0), ...legs(0) },
  open: { ...arms(5, 30), ...spine(6), ...legs(-28, 8, 10) },
  land: { ...arms(-8, 50), ...spine(14), ...legs(-58, 62, -14) }, absorb: { ...arms(8, 50), ...spine(20), Neck: [[X, -14]], ...legs(-82, 92, -26) },
  stick: { ...arms(60), ...spine(-5), Neck: [[X, -8]] },
  plie: { ...arms(-60, -20), ...spine(8), ...legs(-42, 70, -28) },
  leap: { ...split(-96, 82), ...arms(8), ...spine(-6), Neck: [[X, -6]] },
  straddle: { ...both('UpLeg', (g) => [[Z, g * 62], [X, -72]]), ...both('Foot', () => [[X, 35]]), ...arms(18, 10), ...spine(10) },
  passe: { RightUpLeg: [[Y, -80], [Z, -50]], RightLeg: [[X, 125]], RightFoot: [[X, 35]], ...over() },
  wolf: { LeftUpLeg: [[X, -98]], LeftLeg: [[X, 136]], LeftFoot: [[X, -38]], RightUpLeg: [[X, -84]], RightFoot: [[X, 35]], ...spine(10), ...arms(0, 10) },
  kneel: { LeftUpLeg: [[X, -88]], LeftLeg: [[X, 92]], RightUpLeg: [[X, 4]], RightLeg: [[X, 92]], RightFoot: [[X, 60]], ...arms(-20, 30, 30) },
  floorSplit: { ...split(-90, 86), ...arms(45), Neck: [[X, -8]] }, floorSplit2: { ...split(-90, 86), ...over(), ...spine(-15), Neck: [[X, -18]] },
  floorFold: { ...split(-90, 86), ...spine(24), ...over(50), Neck: [[X, 8]] },
  finale: { LeftUpLeg: [[X, -88]], LeftLeg: [[X, 92]], RightUpLeg: [[X, 8]], RightLeg: [[X, 88]], RightFoot: [[X, 60]], ...spine(-12), Neck: [[X, -14]], LeftShoulder: [[Z, 28]], LeftArm: [[X, -50], [Z, 60]], RightArm: [[Z, -20]] },
};
function mirrored(p) {                              // 左右對調：繞 y、z 的角度變號
  const o = {};
  for (const [k, v] of Object.entries(p)) {
    const k2 = k.startsWith('Left') ? 'Right' + k.slice(4) : k.startsWith('Right') ? 'Left' + k.slice(5) : k;
    o[k2] = v.map(([ax, d]) => [ax, ax === X ? d : -d]);
  }
  return o;
}
for (const [a, b] of [['runL', 'runR'], ['presB', 'presC'], ['hipL', 'hipR'], ['leap', 'leapR']]) POSE[b] = mirrored(POSE[a]);

// 時間表。每一格：t 秒、pose 姿勢、x z 髖在地板上的位置、yaw 面向、p 翻了幾度（往前進的方向翻是正的）、tw 繞身體的長軸轉了幾度、
// fly 從前一格到這一格騰空（照重力算高度）。after：從這一格出發時的 yaw、p、tw（落地後歸零）
const KEYS = [], CAPS = [];
let now = { t: 0, pose: 'down', x: -4.5, z: 4.5, yaw: 0, p: 0, tw: 0 };
function put(t, pose, o = {}) { now = { ...now, fly: false, smooth: false, after: null, ...o, t, pose }; KEYS.push(now); }
function at(t, pose, o = {}) {                       // 站著的動作：面向走近的那一邊，spin 另外多轉幾度
  const want = o.yaw ?? now.yaw, d = ((want - now.yaw + 540) % 360 + 360) % 360 - 180;
  put(t, pose, { ...o, yaw: now.yaw + d + (o.spin || 0), smooth: !o.fly });
}
function cap(t0, t1, text) { CAPS.push([t0, t1, text]); }
const rad = Math.PI / 180;
// 一趟翻騰：從現在的位置往 (x, z) 的方向助跑。list 的每一個是 [過了幾秒, 前進幾公尺, 姿勢, 翻到幾度, 轉到幾度, 騰空嗎]
const RUN = (n) => Array.from({ length: n }, (_, i) => [0.2, 0.55 + 0.12 * i, i % 2 ? 'runL' : 'runR', 4, 0, true]);
const HURDLE = [[0.16, 0.6, 'hurdle', 0, 0, true], [0.18, 0.7, 'reach', 22, 0, true]];
const ROUNDOFF = [[0.15, 0.5, 'cart', 115, 50, true], [0.12, 0.45, 'hs', 178, 110, true], [0.08, 0.25, 'hs', 212, 150], [0.19, 0.8, 'snap', 330, 180, true]];
const FLICK = [[0.1, 0.2, 'sit', 380, 180], [0.1, 0.5, 'arch', 450, 180, true], [0.1, 0.5, 'arch', 518, 180, true], [0.1, 0.3, 'hs', 572, 180], [0.18, 0.75, 'snap', 690, 180, true]];
const PUNCH = [[0.09, 0.2, 'set', 712, 180]];
const LAND = (p, tw) => [[0.2, 0.1, 'absorb', p, tw]];
function salto(T, d, p0, p1, tw0, tw1, mid) {        // 空翻：mid 是 [比例, 姿勢] 的清單
  const o = []; let u0 = 0; for (const [u, pose] of mid) { o.push([T * (u - u0), d * (u - u0), pose, p0 + (p1 - p0) * u, tw0 + (tw1 - tw0) * u, true]); u0 = u; } return o;
}
function pass(t0, x, z, list, face) {
  const yaw = Math.atan2(x - now.x, z - now.z) / rad, sx = Math.sin(yaw * rad), sz = Math.cos(yaw * rad);
  at(t0, 'presA', { yaw }); at(t0 + 0.45, 'plie', { yaw }); let t = t0 + 0.45, marks = [];
  for (const [dt, d, pose, p, tw, fly] of list) { t += dt; put(t, pose, { x: now.x + sx * d, z: now.z + sz * d, yaw: now.yaw, p, tw, fly: !!fly }); marks.push(t); }
  const l = KEYS[KEYS.length - 1]; l.after = { yaw: l.yaw + l.tw, p: 0, tw: 0 }; now = { ...l, ...l.after, after: null };
  at(t + 0.75, 'stick', {}); at(t + 1.35, 'stick', {}); return [t, marks];
}
// 0 秒：左前角，向裁判示意、開場的編排（規則：不可以一開始就翻）
at(0, 'down'); at(1.2, 'salute'); at(2.4, 'salute'); at(3.0, 'hipL', { yaw: 30 }); at(3.6, 'hipR', { yaw: -20 }); at(4.2, 'wave1', { yaw: 20 }); at(4.9, 'wave2', { yaw: 40 }); at(5.5, 'presB', { yaw: 60 });
// 第一趟：側手翻內轉、後手翻、直體兩周加轉體 360 度
const P1 = pass(6.0, 5, -5, [...RUN(5), ...HURDLE, ...ROUNDOFF, ...FLICK, ...PUNCH, ...salto(1.12, 2.3, 712, 1425, 180, 540, [[0.14, 'set'], [0.3, 'layout'], [0.45, 'wrap'], [0.72, 'layout'], [0.9, 'open'], [1, 'land']]), ...LAND(1440, 540)]);
const t1 = P1[0]; cap(t1 - 3.2, t1 - 1.3, '側手翻內轉、後手翻'); cap(t1 - 1.3, t1 + 0.9, '直體後空翻兩周，轉體 360°');
// 角落：編排，蹲姿單腳旋轉兩圈
at(t1 + 2.0, 'presC', { yaw: 0 }); at(t1 + 2.6, 'plie', { yaw: -30 }); at(t1 + 3.1, 'wolf', { yaw: 0 }); at(t1 + 5.1, 'wolf', { spin: 720 }); at(t1 + 5.8, 'wave2', {}); cap(t1 + 2.9, t1 + 5.4, '蹲姿單腳旋轉，兩圈');
// 沿後邊跑：大跨跳（劈腿 180 度）接分腿跳
let t2 = t1 + 6.2; at(t2, 'presA', { yaw: -90 });
for (let i = 0; i < 4; i++) at(t2 += 0.22, i % 2 ? 'runL' : 'runR', { x: now.x - 0.8, fly: true });
at(t2 += 0.12, 'plie', { x: now.x - 0.3 }); at(t2 += 0.3, 'leap', { x: now.x - 1.0, fly: true }); at(t2 += 0.3, 'plie', { x: now.x - 1.0, fly: true }); cap(t2 - 0.8, t2 + 0.1, '大跨跳，劈腿 180°');
at(t2 += 0.2, 'runL', { x: now.x - 0.6, fly: true }); at(t2 += 0.2, 'plie', { x: now.x - 0.5, fly: true });
at(t2 += 0.32, 'straddle', { x: now.x - 0.5, fly: true }); at(t2 += 0.32, 'plie', { x: now.x - 0.4, fly: true, yaw: 0 }); cap(t2 - 0.65, t2 + 0.3, '分腿跳');
at(t2 += 0.5, 'up', { yaw: 0 }); at(t2 += 0.7, 'presB', { x: -4.6, z: -4.6 }); at(t2 += 0.5, 'hipR', { yaw: 45 });
// 第二趟：前手翻、直體前空翻轉體 360 度、接團身前空翻
const P2 = pass(t2 + 0.4, 5, 5, [...RUN(5), ...HURDLE, [0.14, 0.5, 'cart', 125, 0, true], [0.11, 0.35, 'hs', 188, 0, true], [0.16, 0.6, 'fly', 275, 0, true], [0.16, 0.6, 'fly', 345, 0, true], [0.09, 0.2, 'set', 372, 0],
  ...salto(0.82, 1.7, 372, 704, 0, 360, [[0.15, 'set'], [0.4, 'wrap'], [0.7, 'layout'], [1, 'fly']]), [0.1, 0.2, 'set', 735, 360], ...salto(0.78, 1.5, 735, 1070, 360, 360, [[0.18, 'set'], [0.4, 'tuck'], [0.68, 'tuck'], [0.88, 'open'], [1, 'land']]), ...LAND(1080, 360)]);
const t3 = P2[0]; cap(t3 - 3.1, t3 - 2.0, '前手翻'); cap(t3 - 2.0, t3 - 1.05, '直體前空翻，轉體 360°'); cap(t3 - 1.05, t3 + 0.9, '接團身前空翻');
// 地板上的動作
at(t3 + 1.9, 'presC', { yaw: 0 }); at(t3 + 2.5, 'kneel', { yaw: -60 }); at(t3 + 3.2, 'floorSplit', { yaw: -70 }); at(t3 + 4.0, 'floorFold', {}); at(t3 + 4.8, 'floorSplit2', {}); at(t3 + 5.5, 'floorSplit', {}); at(t3 + 6.2, 'kneel', { yaw: -40 }); at(t3 + 6.8, 'presA', { yaw: -90 }); cap(t3 + 2.8, t3 + 5.7, '地板劈腿');
// 第三趟：團身兩周加轉體 360 度
const P3 = pass(t3 + 7.1, -5, -5, [...RUN(5), ...HURDLE, ...ROUNDOFF, ...FLICK, ...PUNCH, ...salto(1.02, 2.0, 712, 1425, 180, 540, [[0.14, 'set'], [0.28, 'wrap'], [0.46, 'tuck'], [0.8, 'tuck'], [0.92, 'open'], [1, 'land']]), ...LAND(1440, 540)]);
const t4 = P3[0]; cap(t4 - 1.25, t4 + 0.9, '團身後空翻兩周，轉體 360°');
at(t4 + 1.9, 'plie', { yaw: 0 }); at(t4 + 2.3, 'passe', {}); at(t4 + 3.6, 'passe', { spin: 720 }); at(t4 + 4.1, 'wave2', { yaw: 30 }); cap(t4 + 2.1, t4 + 3.9, '單腳旋轉，兩圈');
// 第四趟：結束技，屈體兩周
const P4 = pass(t4 + 4.5, 5, 5, [...RUN(5), ...HURDLE, ...ROUNDOFF, ...FLICK, ...PUNCH, ...salto(1.04, 2.1, 712, 1425, 180, 180, [[0.15, 'set'], [0.32, 'pike'], [0.78, 'pike'], [0.9, 'open'], [1, 'land']]), ...LAND(1440, 180)]);
const t5 = P4[0]; cap(t5 - 1.25, t5 + 0.9, '屈體後空翻兩周');
at(t5 + 1.8, 'wave1', { yaw: 10 }); at(t5 + 2.5, 'finale', { yaw: 0 }); at(t5 + 3.8, 'finale', {}); const END = t5 + 3.8; at(END + 0.8, 'up', {}); at(END + 1.5, 'salute', {}); at(200, 'salute', {});
// 片子的 60 秒：動作到 END，接第一趟的慢動作重播，再回來看分數
const REPLAY0 = END, SLOW = 0.4, REPLAY1 = Math.min(57.2, END + 1.9 / SLOW);
const routine = (t) => t < REPLAY0 ? t : t < REPLAY1 ? t1 - 1.75 + (t - REPLAY0) * SLOW : END + (t - REPLAY1);
window.__times = { t1, t2, t3, t4, t5, END, REPLAY0, REPLAY1 };

// ---------------------------------------------------------------- 骨架
const BONES = {}, REST = {}, WORLD = {}, WORLD_INV = {}, POSE_Q = {};
let avatar = null; const HIPS0 = new THREE.Vector3();
const FEET = ['LeftFoot', 'RightFoot', 'LeftToeBase', 'RightToeBase'];
const TOUCH = { LeftHand: 0.03, RightHand: 0.03, LeftHandMiddle1: 0.025, RightHandMiddle1: 0.025, LeftLeg: 0.055, RightLeg: 0.055, LeftForeArm: 0.04, RightForeArm: 0.04, Hips: 0.13, Spine2: 0.12, Head: 0.12 };   // 會碰到地板的地方，離骨頭多遠
const q1 = new THREE.Quaternion(), q2 = new THREE.Quaternion(), qy = new THREE.Quaternion(), qp = new THREE.Quaternion(), qt = new THREE.Quaternion(), v1 = new THREE.Vector3(), at3 = new THREE.Vector3();
const HEAD = new THREE.Vector3();                     // 頭的位置（臉的中間），頭部的鏡頭看這裡（人，2026-12-02：「我要有頭部特寫」）
const VX = new THREE.Vector3(1, 0, 0), VY = new THREE.Vector3(0, 1, 0);
function poseQuat(turns) {
  const q = new THREE.Quaternion();
  for (const [ax, deg] of turns || []) q.premultiply(q1.setFromAxisAngle(v1.set(ax[0], ax[1], ax[2]), THREE.MathUtils.degToRad(deg)));
  return q;
}
const ease = (u) => u * u * u * (u * (u * 6 - 15) + 10), soft = (u) => u * u * (3 - 2 * u);
function stand(a, b, u, x, z, yaw, p, tw) {           // 擺好姿勢；回傳髖要多高，最低的地方才剛好碰到地板
  for (const name of Object.keys(BONES)) {
    q2.copy(POSE_Q[a][name]).slerp(POSE_Q[b][name], u);
    BONES[name].quaternion.copy(REST[name]).multiply(q1.copy(WORLD_INV[name]).multiply(q2).multiply(WORLD[name]));
  }
  avatar.quaternion.copy(qy.setFromAxisAngle(VY, yaw * rad)).multiply(qp.setFromAxisAngle(VX, p * rad)).multiply(qt.setFromAxisAngle(VY, tw * rad));
  v1.copy(HIPS0).applyQuaternion(avatar.quaternion); avatar.position.set(x - v1.x, -v1.y, z - v1.z); avatar.updateMatrixWorld(true);
  let low = Infinity;
  for (const f of FEET) low = Math.min(low, BONES[f].getWorldPosition(v1).y - (f.endsWith('Base') ? 0.02 : 0.06));
  for (const [n, r] of Object.entries(TOUCH)) low = Math.min(low, BONES[n].getWorldPosition(v1).y - r);
  return -low;
}
const FLIGHTS = [];
function flights() {                                  // 騰空的段落：起跳和落地的髖高，中間是拋物線（重力 9.81）
  const h = (k) => { const K = KEYS[k]; return stand(K.pose, K.pose, 0, K.x, K.z, K.yaw, K.p, K.tw); };
  for (let i = 1; i < KEYS.length; i++) { if (!KEYS[i].fly) continue; let j = i; const run = KEYS[i].pose.startsWith('run') || KEYS[i].pose === 'hurdle' || KEYS[i].pose === 'reach';
    while (!run && j + 1 < KEYS.length && KEYS[j + 1].fly && !(KEYS[j].pose === 'plie') && !(KEYS[j + 1].pose.startsWith('run'))) j++;
    FLIGHTS.push([KEYS[i - 1].t, KEYS[j].t, h(i - 1), h(j)]); i = j; }
}
function applyAt(t) {
  let i = 0; while (i < KEYS.length - 2 && t >= KEYS[i + 1].t) i++;
  const B = KEYS[i + 1], A = { ...KEYS[i], ...(KEYS[i].after || {}) }, lin = Math.min(1, Math.max(0, (t - A.t) / Math.max(1e-6, B.t - A.t)));
  const u = B.smooth ? ease(lin) : B.t - A.t > 0.16 ? soft(lin) : lin, w = B.smooth ? ease(lin) : lin, mix = (k) => A[k] + (B[k] - A[k]) * w;
  const spin = B.yaw - A.yaw, yaw = A.yaw + spin * (Math.abs(spin) > 300 ? soft(lin) : w);
  let y = stand(A.pose, B.pose, u, mix('x'), mix('z'), yaw, mix('p'), mix('tw'));
  const f = FLIGHTS.find((F) => t >= F[0] && t < F[1]);
  if (f) { const T = f[1] - f[0], s = (t - f[0]) / T; y = Math.max(y, f[2] + (f[3] - f[2]) * s + 4.905 * T * T * s * (1 - s)); }
  avatar.position.y += y; avatar.updateMatrixWorld(true);
  BONES.Hips.getWorldPosition(at3); BONES.Head.getWorldPosition(HEAD); HEAD.y += 0.07;
  const c = CAPS.find((c) => t >= c[0] && t < c[1]); return c ? c[2] : '';
}

// ---------------------------------------------------------------- 轉播的鏡頭：每一個是 [開始的秒數, (這個鏡頭開始後幾秒, 選手的位置) → 相機位置、看哪裡、視角]
const near = (dx, dy, dz, fov = 30) => (s, p) => ({ pos: [p.x + dx - 0.1 * s, dy, p.z + dz], look: [p.x, Math.max(0.75, p.y + 0.1), p.z], fov });
const side = (x, y, z, fov) => (s, p) => ({ pos: [x, y, z], look: [p.x, Math.max(0.9, p.y), p.z], fov });          // 場邊的長鏡頭，跟著轉
const follow = (ox, oz, y, fov) => (s, p) => ({ pos: [p.x * 0.82 + ox, y, p.z * 0.82 + oz], look: [p.x, Math.max(0.95, p.y), p.z], fov });   // 軌道車：跟著平移
const SHOTS = [
  [0, (s, p) => ({ pos: [4 - s * 1.0, 6.5 - s * 1.1, 14 - s * 1.0], look: [p.x * 0.7, 1.2, p.z * 0.7], fov: 34 })],
  [1.3, (s, p) => ({ pos: [HEAD.x + 0.55 - 0.05 * s, HEAD.y + 0.05, HEAD.z + 1.9 - 0.08 * s], look: [HEAD.x, HEAD.y, HEAD.z], fov: 20 })],   // 頭部的鏡頭：向裁判示意
  [2.7, near(1.2, 1.3, 4.6)],
  [5.9, side(6.4, 1.3, 6.4, 18)], [t1 - 1.9, follow(4.4, 4.4, 1.0, 29)], [t1 + 0.7, near(0.8, 1.4, 4.4)],
  [t1 + 2.8, near(1.6, 0.8, 4.2, 32)], [t1 + 6.2, follow(0, 5.2, 0.9, 27)], [t2 - 0.9, near(1.0, 1.4, 4.4)],
  [t2 + 0.5, side(-6.4, 1.3, 6.4, 18)], [t3 - 2.9, follow(-4.4, 4.4, 1.0, 29)], [t3 + 0.7, near(-0.8, 1.4, 4.4)],
  [t3 + 2.3, near(0.6, 0.8, 4.2, 34)], [t3 + 7.0, side(-6.6, 1.8, 6.6, 18)], [t4 - 1.9, follow(-4.4, 4.4, 0.9, 29)], [t4 + 0.7, near(0.8, 1.4, 4.6)],
  [t4 + 4.4, side(6.6, 1.3, -6.6, 18)], [t5 - 1.9, follow(-4.4, 4.4, 0.9, 29)], [t5 + 0.6, near(0.9, 1.4, 4.6)], [t5 + 2.3, near(0.5, 1.0, 4.2, 30)],
  [REPLAY0, (s, p) => ({ pos: [p.x * 0.9 + 3.2, 0.5, p.z * 0.9 + 3.2], look: [p.x, p.y, p.z], fov: 40 })],                          // 慢動作重播：低角度
  [REPLAY1, (s, p) => ({ pos: [HEAD.x - 0.45 + 0.06 * s, HEAD.y + 0.25, HEAD.z + 2.2 - 0.1 * s], look: [HEAD.x, HEAD.y, HEAD.z], fov: 24 })],
  [58.2, (s, p) => ({ pos: [2 + s * 1.2, 4.5 + s * 1.8, 13 + s * 2.2], look: [0, 3.6, -5], fov: 40 })],                      // 拉遠：大螢幕上的分數和彩帶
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
  if (t >= REPLAY0 && t < REPLAY1) { rounded(ctx, 350, 28, 120, 40, 6); ctx.fillStyle = '#ffd166'; ctx.fill(); ctx.fillStyle = '#081226'; ctx.font = '800 18px "Helvetica Neue", Arial, sans-serif'; ctx.fillText('REPLAY', 374, 49); }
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
  const f = Math.round(t * FPS), rt = routine(t), name = applyAt(rt);
  key.target.position.set(at3.x, 0.9, at3.z); key.position.set(at3.x + 5, 17, at3.z + 9); fill.target.position.set(at3.x, 0.9, at3.z);
  for (const [i, tx] of ribbons.entries()) tx.offset.x = (t * 0.05 + i * 0.25) % 1;
  const r = rnd(1000 + Math.floor(f / 3)), pos = flashGeo.attributes.position, busy = [t1, t3, t4, t5].some((k) => t > k - 2.5 && t < k + 1) || t > 56;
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
  avatar.traverse((o) => { if (o.isSkinnedMesh) { o.frustumCulled = false; o.castShadow = true; o.material = leotard(o.material); } if (o.isBone) BONES[o.name] = o; });
  avatar.updateMatrixWorld(true);
  for (const [n, b] of Object.entries(BONES)) { REST[n] = b.quaternion.clone(); WORLD[n] = b.getWorldQuaternion(new THREE.Quaternion()); WORLD_INV[n] = WORLD[n].clone().invert(); }
  BONES.Hips.getWorldPosition(HIPS0);
  for (const [k, p] of Object.entries(POSE)) { POSE_Q[k] = {}; for (const b of Object.keys(BONES)) POSE_Q[k][b] = poseQuat(p[b]); }
  flights();
  window.__ready = true; window.__draw = draw; statusEl.textContent = '載入完成';
  if (params.get('sheet')) {                                       // sheet=秒,秒：那幾格拼成一張，送到 frames/sheet
    const ts = params.get('sheet').split(',').map(Number), n = +(params.get('cols') || 4), w = 480, h = 270, c = document.createElement('canvas'); c.width = n * w; c.height = Math.ceil(ts.length / n) * h;
    ts.forEach((t, i) => { draw(t); c.getContext('2d').drawImage(out, (i % n) * w, Math.floor(i / n) * h, w, h); });
    const d = atob(c.toDataURL('image/jpeg', 0.9).split(',')[1]), u = new Uint8Array(d.length); for (let k = 0; k < d.length; k++) u[k] = d.charCodeAt(k);
    const x = new XMLHttpRequest(); x.open('POST', '/frame?i=0&run=sheet', false); x.send(u); console.log('TIMES ' + JSON.stringify(window.__times)); fetch('/done?run=sheet', { method: 'POST' });
  } else if (params.get('record') === '1') record(0); else play();          // record=1：載入完就開始錄（release.py 用無頭瀏覽器開這個網址）
}, undefined, (e) => { statusEl.textContent = '載入失敗（assets/ 裡要有這個 avatar 的 GLB）：' + e; window.__error = String(e); });
