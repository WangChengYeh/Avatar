// KTV demo：夜景和玫瑰的舞台，rigged GLB 拿著麥克風唱一首 60 秒的歌，歌詞逐字變色。歌（譜和詞）在 assets/ktv/song.json，不進 GitHub；聲音是 make_audio.py ktv
// 開啟：ktv.html?avatar=gemini|chatgpt      錄影：同 athlete.js；?t=12.5 停在那一秒
// 換成自己的歌：ktv.html?lrc=assets/ktv/song.lrc&audio=assets/ktv/song.mp3（自己有權利用的檔；assets/ktv/ 不進 GitHub）
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { Reflector } from 'three/addons/objects/Reflector.js';

const W = 1280, H = 720, FPS = 30; let SECONDS = 60;
const params = new URLSearchParams(location.search), WHO = params.get('avatar') || 'gemini', statusEl = document.getElementById('status');
const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true }); renderer.setPixelRatio(1); renderer.setSize(W, H, false);
const out = document.createElement('canvas'); out.width = W; out.height = H; document.getElementById('stage').appendChild(out); const ctx = out.getContext('2d');
const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(30, W / H, 0.05, 100); scene.background = new THREE.Color(0x0a0612);
const composer = new EffectComposer(renderer, new THREE.WebGLRenderTarget(W, H, { type: THREE.HalfFloatType, samples: 4 }));
composer.addPass(new RenderPass(scene, camera)); composer.addPass(new UnrealBloomPass(new THREE.Vector2(W, H), 0.35, 0.6, 1.0)); composer.addPass(new OutputPass());
const V3 = (...a) => new THREE.Vector3(...a), rad = THREE.MathUtils.degToRad, clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), smooth = (a, b, x) => { const u = clamp((x - a) / (b - a)); return u * u * (3 - 2 * u); };
const hash = (n) => { const s = Math.sin(n * 127.1 + 311.7) * 43758.5453; return s - Math.floor(s); }, FONT = '-apple-system, "PingFang TC", sans-serif';

// ---------------------------------------------------------------- 歌：SONG.lines = [{ t0, t1, text, notes: [{ at, dur, ch, v }] }]
const SONG = { title: '', credit: '', beat: 0.79, lines: [] };
function fromJson(s) {
  SONG.title = s.title; SONG.credit = s.credit; SONG.beat = 60 / s.bpm;
  for (const l of s.lines) { let b = l.start; const notes = l.notes.map(([ch, tune, v]) => { const d = tune.reduce((a, x) => a + x[1], 0), n = { ch, at: b * SONG.beat, dur: d * SONG.beat, v }; b += d; return n; }); SONG.lines.push(line(notes)); }
}
const line = (notes) => ({ notes, t0: notes[0].at, t1: notes.at(-1).at + notes.at(-1).dur, text: notes.map((n) => n.ch).join('') });
function fromLrc(s) {                                         // 一行一句 [分:秒]歌詞：一句的字平均分那一句的時間
  const rows = []; for (const r of s.split(/\r?\n/)) { const ti = r.match(/^\[ti:(.*)\]/); if (ti) SONG.title = ti[1].trim(); const m = r.match(/^\[(\d+):([\d.]+)\](.*)$/); if (m) rows.push([+m[1] * 60 + +m[2], m[3].trim()]); }
  rows.forEach(([t, text], i) => { if (!text) return; const cs = [...text], d = Math.min(cs.length * 0.6, ((rows[i + 1]?.[0] ?? t + 5) - t) * 0.92) / cs.length; SONG.lines.push(line(cs.map((ch, k) => ({ ch, at: t + k * d, dur: d, v: 'aeoaie'[(k * 7 + i) % 6] })))); });
}

// ---------------------------------------------------------------- 背景：小城的夜（石橋、河、亮著的窗），畫在大螢幕上
const BW = 1536, BH = 704, bc = document.createElement('canvas'); bc.width = BW; bc.height = BH; const bg = bc.getContext('2d');
const town = document.createElement('canvas'); town.width = BW; town.height = BH;
(() => {
  const g = town.getContext('2d'), sky = g.createLinearGradient(0, 0, 0, 470); sky.addColorStop(0, '#12123a'); sky.addColorStop(.55, '#3a2560'); sky.addColorStop(1, '#b0566a'); g.fillStyle = sky; g.fillRect(0, 0, BW, 470);
  for (let i = 0; i < 130; i++) { g.fillStyle = `rgba(255,245,220,${.2 + .6 * hash(i)})`; g.fillRect(hash(i * 3) * BW, hash(i * 5) * 260, 2, 2); }
  const mo = g.createRadialGradient(1180, 130, 30, 1180, 130, 190); mo.addColorStop(0, 'rgba(255,240,200,.55)'); mo.addColorStop(1, 'rgba(255,240,200,0)'); g.fillStyle = mo; g.fillRect(900, 0, 636, 420); g.fillStyle = '#fff3cf'; g.beginPath(); g.arc(1180, 130, 46, 0, 7); g.fill();
  for (const [y, a, c] of [[330, 70, '#33204f'], [380, 50, '#261740']]) { g.fillStyle = c; g.beginPath(); g.moveTo(0, 470); for (let x = 0; x <= BW; x += 8) g.lineTo(x, y - a * (Math.sin(x * .004 + y) * .6 + Math.sin(x * .011 + y * 2) * .3)); g.lineTo(BW, 470); g.fill(); }
  let x = -20; for (let i = 0; x < BW; i++) { const w = 70 + 60 * hash(i + 4), h = 60 + 70 * hash(i + 9), y = 470 - h; g.fillStyle = `hsl(${262 + 20 * hash(i)},30%,${9 + 5 * hash(i + 2)}%)`; g.fillRect(x, y, w, h);
    g.beginPath(); g.moveTo(x - 14, y + 4); g.quadraticCurveTo(x + w * .2, y - 8, x + w / 2, y - 34); g.quadraticCurveTo(x + w * .8, y - 8, x + w + 14, y + 4); g.fillStyle = '#120a20'; g.fill();
    for (let k = 0; k < 3; k++) for (let m = 0; m < Math.floor(h / 45); m++) if (hash(i * 31 + k * 7 + m) > .35) { g.fillStyle = `hsl(${34 + 10 * hash(k + i)},95%,${58 + 12 * hash(m + i)}%)`; g.fillRect(x + w * (.15 + .27 * k), y + 16 + m * 42, w * .16, 20); }
    x += w + 4; }
  const ref = document.createElement('canvas'); ref.width = BW; ref.height = 234; const rg = ref.getContext('2d'); rg.translate(0, 234); rg.scale(1, -1); rg.drawImage(town, 0, 236, BW, 234, 0, 0, BW, 234); g.drawImage(ref, 0, 470); g.fillStyle = 'rgba(14,10,40,.5)'; g.fillRect(0, 470, BW, 234);
  g.fillStyle = '#4a3a56'; g.beginPath(); g.moveTo(120, 500); g.quadraticCurveTo(350, 350, 580, 500); g.lineTo(580, 520); g.lineTo(490, 520); g.arc(350, 520, 110, 0, Math.PI, true); g.lineTo(120, 520); g.fill();
  g.strokeStyle = '#8a7088'; g.lineWidth = 5; g.beginPath(); g.moveTo(120, 490); g.quadraticCurveTo(350, 340, 580, 490); g.stroke();
})();
const rose = (() => { const c = document.createElement('canvas'); c.width = c.height = 400; const g = c.getContext('2d'); g.translate(200, 200);
  for (let k = 0; k < 3; k++) { g.save(); g.rotate(k * 2.1 + .5); g.fillStyle = '#1f4a2c'; g.beginPath(); g.moveTo(90, 0); g.quadraticCurveTo(150, -52, 196, 0); g.quadraticCurveTo(150, 52, 90, 0); g.fill(); g.restore(); }
  for (let ring = 0; ring < 6; ring++) { const n = [7, 6, 5, 4, 3, 2][ring], R_ = 120 - ring * 19, pr = 62 - ring * 7; for (let k = 0; k < n; k++) { g.save(); g.rotate(k / n * 6.283 + ring * .7); g.translate(R_ * .62, 0); const q = g.createRadialGradient(-pr * .5, 0, 4, 0, 0, pr); q.addColorStop(0, `hsl(348,85%,${14 + ring * 2}%)`); q.addColorStop(1, `hsl(350,80%,${44 + ring * 2}%)`); g.fillStyle = q; g.beginPath(); g.ellipse(0, 0, pr * .85, pr, 0, 0, 7); g.fill(); g.strokeStyle = 'rgba(255,170,180,.25)'; g.lineWidth = 2; g.stroke(); g.restore(); } } return c; })();
const ROSES = []; for (let i = 0; i < 34; i++) { const s = i % 2 ? 1 : -1, u = hash(i * 13 + 3); ROSES.push([768 + s * (170 + 560 * hash(i * 5 + 1)), 690 - 260 * u * Math.pow(hash(i * 9 + 4), .6), 46 + 34 * hash(i * 3)]); } ROSES.sort((a, b) => a[1] - b[1]);
const bTex = new THREE.CanvasTexture(bc); bTex.colorSpace = THREE.SRGBColorSpace;
const screen3 = new THREE.Mesh(new THREE.PlaneGeometry(13.1, 6), new THREE.MeshBasicMaterial({ map: bTex, color: 0x9a9a9a })); screen3.position.set(0, 2.9, -4.6); scene.add(screen3);
function backdrop(t) {
  const far = clamp((30 - camera.fov) / 10); bg.filter = `blur(${(1 + 7 * far).toFixed(1)}px)`; bg.drawImage(town, 0, 0); bg.filter = 'none';
  if (far < .2) for (let y = 520; y < BH; y += 2) { const a = 1 + (y - 500) * .02; bg.drawImage(town, 0, y, BW, 2, Math.sin(y * .25 + t * 1.6) * a, y, BW, 2); }
  ROSES.forEach(([x, y, r], i) => { bg.save(); bg.translate(x, y); bg.rotate(.05 * Math.sin(t * .9 + i)); bg.filter = far > .2 ? `blur(${(6 * far).toFixed(1)}px)` : 'none'; bg.drawImage(rose, -r, -r, 2 * r, 2 * r); bg.restore(); });
  bTex.needsUpdate = true;
}
// 舞台：會反光的地板、紅布幕、燈籠、小燈泡、光束
const mirror = new Reflector(new THREE.PlaneGeometry(16, 12), { textureWidth: 1024, textureHeight: 576, color: 0x6a6270 }); mirror.rotation.x = -Math.PI / 2; mirror.position.set(0, 0, -1); scene.add(mirror);
const veil = new THREE.Mesh(new THREE.PlaneGeometry(40, 30), new THREE.MeshBasicMaterial({ color: 0x140b1e, transparent: true, opacity: 0.72 })); veil.rotation.x = -Math.PI / 2; veil.position.y = 0.004; scene.add(veil);
for (const s of [-1, 1]) { const g = new THREE.PlaneGeometry(3.4, 7, 120, 1), p = g.attributes.position, c = new Float32Array(p.count * 3); for (let i = 0; i < p.count; i++) { const f = Math.sin(p.getX(i) * 17); p.setZ(i, f * 0.12); const k = 0.10 + 0.09 * (f + 1); c.set([k * 1.25, k * 0.10, k * 0.18], i * 3); } g.setAttribute('color', new THREE.BufferAttribute(c, 3)); const m = new THREE.Mesh(g, new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.DoubleSide })); m.position.set(s * 5.6, 3.4, -3.6); scene.add(m); }
const LAMPS = []; for (const s of [-1, 1]) for (let i = 0; i < 5; i++) { const g = new THREE.Group(), b = new THREE.Mesh(new THREE.SphereGeometry(0.2, 24, 16).scale(1, .82, 1), new THREE.MeshBasicMaterial({ color: new THREE.Color(0.95, 0.10, 0.05) })); g.add(b); for (const y of [.16, -.16]) { const c = new THREE.Mesh(new THREE.CylinderGeometry(.08, .08, .04, 16), new THREE.MeshBasicMaterial({ color: 0xb08020 })); c.position.y = y; g.add(c); } const tl = new THREE.Mesh(new THREE.CylinderGeometry(.012, .03, .2, 8), new THREE.MeshBasicMaterial({ color: 0xc89030 })); tl.position.y = -.28; g.add(tl); g.position.set(s * (1.6 + i * .75), 3.0 - .16 * Math.sin(i * 1.4), -3.2 + i * .35); scene.add(g); LAMPS.push(g); }
const bulbs = new THREE.InstancedMesh(new THREE.SphereGeometry(0.035, 8, 8), new THREE.MeshBasicMaterial(), 90); { const m = new THREE.Matrix4(); for (let i = 0; i < 90; i++) { const x = -6 + 12 * i / 89; m.setPosition(x, 0.14, -4.35); bulbs.setMatrixAt(i, m); bulbs.setColorAt(i, new THREE.Color(1, .7, .3)); } } scene.add(bulbs);
const BEAMS = []; for (let i = 0; i < 6; i++) { const g = new THREE.ConeGeometry(0.75, 7, 32, 1, true).translate(0, -3.5, 0), m = new THREE.Mesh(g, new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, uniforms: { c: { value: new THREE.Color([0xff7ab0, 0x7aa8ff, 0xffc070][i % 3]) } }, vertexShader: 'varying float y; varying vec3 n, e; void main(){ y = -position.y / 7.; n = normalMatrix * normal; vec4 q = modelViewMatrix * vec4(position, 1.); e = -q.xyz; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }', fragmentShader: 'varying float y; varying vec3 n, e; uniform vec3 c; void main(){ float f = abs(dot(normalize(n), normalize(e))); gl_FragColor = vec4(c * .09 * f * f * f * (1. - y) * smoothstep(0., .05, y), 1.); }' })); m.position.set(-4 + i * 1.6, 6, -3.4); scene.add(m); BEAMS.push(m); }
const dotTex = (() => { const c = document.createElement('canvas'); c.width = c.height = 128; const g = c.getContext('2d'), r = g.createRadialGradient(64, 64, 4, 64, 64, 64); r.addColorStop(0, 'rgba(255,255,255,1)'); r.addColorStop(1, 'rgba(255,255,255,0)'); g.fillStyle = r; g.fillRect(0, 0, 128, 128); return new THREE.CanvasTexture(c); })();
const blob = new THREE.Mesh(new THREE.PlaneGeometry(1.1, .9), new THREE.MeshBasicMaterial({ map: dotTex, color: 0, transparent: true, opacity: .6, depthWrite: false })); blob.rotation.x = -Math.PI / 2; blob.position.y = .008; scene.add(blob);
const pool = new THREE.Mesh(new THREE.PlaneGeometry(3.6, 3), new THREE.MeshBasicMaterial({ map: dotTex, color: 0xffd9a8, transparent: true, opacity: .22, depthWrite: false, blending: THREE.AdditiveBlending })); pool.rotation.x = -Math.PI / 2; pool.position.y = .006; scene.add(pool);
const motes = []; for (let i = 0; i < 46; i++) { const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: dotTex, color: [0xffc98a, 0xff9ac0, 0x9ab8ff][i % 3], transparent: true, opacity: .3, depthWrite: false, blending: THREE.AdditiveBlending })); s.scale.setScalar(.03 + .06 * hash(i)); scene.add(s); motes.push(s); }
const petalTex = (() => { const c = document.createElement('canvas'); c.width = c.height = 64; const g = c.getContext('2d'), q = g.createRadialGradient(32, 46, 4, 32, 30, 34); q.addColorStop(0, '#7a0a1c'); q.addColorStop(1, '#e8375a'); g.fillStyle = q; g.beginPath(); g.moveTo(32, 62); g.bezierCurveTo(2, 44, 4, 8, 32, 8); g.bezierCurveTo(60, 8, 62, 44, 32, 62); g.fill(); const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t; })();
const PETALS = []; for (let i = 0; i < 90; i++) { const m = new THREE.Mesh(new THREE.PlaneGeometry(.07, .07), new THREE.MeshBasicMaterial({ map: petalTex, transparent: true, side: THREE.DoubleSide, alphaTest: .4 })); scene.add(m); PETALS.push(m); }
// 麥克風
const mic = new THREE.Group(); { const L_ = new THREE.DirectionalLight(0xfff0e0, 2.2); L_.position.set(2, 4, 4); scene.add(L_, new THREE.AmbientLight(0x8890b0, 1.2));
  const body = new THREE.Mesh(new THREE.CylinderGeometry(.0165, .0115, .155, 32), new THREE.MeshStandardMaterial({ color: 0x1a1a20, roughness: .4, metalness: .2 })); body.position.y = -.0775; mic.add(body);
  const ring = new THREE.Mesh(new THREE.CylinderGeometry(.0235, .019, .012, 32), new THREE.MeshStandardMaterial({ color: 0xd9b25c, roughness: .3, metalness: .3 })); mic.add(ring);
  const c = document.createElement('canvas'); c.width = c.height = 128; const g = c.getContext('2d'); g.fillStyle = '#555a64'; g.fillRect(0, 0, 128, 128); g.strokeStyle = '#c8ccd4'; g.lineWidth = 2; for (let i = -128; i < 256; i += 8) { g.beginPath(); g.moveTo(i, 0); g.lineTo(i + 128, 128); g.moveTo(i + 128, 0); g.lineTo(i, 128); g.stroke(); }
  const ball = new THREE.Mesh(new THREE.SphereGeometry(.0255, 32, 24), new THREE.MeshStandardMaterial({ map: new THREE.CanvasTexture(c), roughness: .5, metalness: .2 })); ball.position.y = .022; mic.add(ball); scene.add(mic); }

// ---------------------------------------------------------------- 嘴：下唇和下巴往下，中間露出嘴裡。只在這一頁的材質裡，GLB 沒有改。x、y 是站好時上排牙齒下緣的中間，hw 嘴半寬，up 嘴角高多少（公尺，量自每個 avatar 的成品）
const MOUTH = { chatgpt: { x: .0018, y: 1.4312, hw: .0318, up: .0122 }, gemini: { x: .0014, y: 1.4412, hw: .030, up: .0085 } }[WHO] || { x: .0016, y: 1.436, hw: .031, up: .01 };
const mu = { mo: { value: 0 }, mr: { value: 0 }, mp: { value: new THREE.Vector4(MOUTH.x, MOUTH.y, MOUTH.hw, MOUTH.up) } };
function mouthed(m) {
  m.onBeforeCompile = (s) => { Object.assign(s.uniforms, mu);
    s.vertexShader = 'uniform float mo, mr; uniform vec4 mp; varying vec3 vM;\n' + s.vertexShader.replace('#include <begin_vertex>', `#include <begin_vertex>
      { float dx = position.x - mp.x, xn = dx / mp.z, b = mp.y + mp.w * xn * xn - position.y; float lip = pow(max(0., 1. - xn * xn), .75);
        float k = smoothstep(-.0004, .0004, b) * mix(lip, exp(-dx * dx / .0032), smoothstep(.002, .032, b)) * (1. - smoothstep(.05, .10, b)) * smoothstep(.02, .06, position.z);
        transformed.y -= mo * k; transformed.z -= mo * k * .25; vM = transformed;
        float q = mr * exp(-(dx * dx + b * b) / .0011) * smoothstep(.04, .07, position.z); transformed.x -= dx * q * .34; transformed.z += q * .004; }`);
    s.fragmentShader = 'uniform float mo; uniform vec4 mp; varying vec3 vM;\n' + s.fragmentShader.replace('#include <opaque_fragment>', `#include <opaque_fragment>
      { float xn = (vM.x - mp.x) / mp.z; if (abs(xn) < 1. && vM.z > .05 && mo > .0004) { float top = mp.y + mp.w * xn * xn, h = mo * pow(1. - xn * xn, .75), u = (top - vM.y) / max(h, 1e-4);
        float in_ = smoothstep(-.0003, .0005, top - vM.y) * smoothstep(-.0003, .0005, vM.y - top + h);
        vec3 c = mix(vec3(.055, .008, .010), vec3(.36, .085, .085), smoothstep(.45, 1.05, u) * (1. - .7 * xn * xn) * smoothstep(.003, .010, mo)); gl_FragColor.rgb = mix(gl_FragColor.rgb, c, in_); } }`); };
  return m;
}
const VOWEL = { a: [.0135, 0], e: [.0085, 0], i: [.0042, -.25], o: [.0095, .75], u: [.0058, 1] };
function mouthAt(t) { let o = 0, r = 0; for (const l of SONG.lines) { if (t < l.t0 - .3 || t > l.t1 + .3) continue; for (const n of l.notes) { const k = smooth(n.at - .06, n.at + .10, t) * smooth(n.at + n.dur + .03, n.at + n.dur - Math.min(.13, n.dur * .4), t); if (k > 0) { const [a, b] = VOWEL[n.v] || VOWEL.a; o = Math.max(o, a * k * (1 + .05 * Math.sin(t * 33) * smooth(n.at + .35, n.at + .7, t))); r += b * k; } } } return [o, clamp(r, -.3, 1)]; }

// ---------------------------------------------------------------- 姿勢（寫法同 ice.js）；右手拿麥克風，用算的（hold）
const X = [1, 0, 0], Y = [0, 1, 0], Z = [0, 0, 1], L = 'Left', R = 'Right';
const arm = (s, up, fwd, bend, twist = 40, wrist = 0) => { const g = s === L ? 1 : -1, a = Math.min(60, twist); return { [s + 'Arm']: [[X, -a], [Z, g * up], [Y, -g * fwd]], [s + 'ForeArm']: [[X, -(twist - a) * 0.6], [Y, -g * bend]], [s + 'Hand']: [[X, -(twist - a) * 0.4], [Z, g * wrist]] }; };
const leg = (s, fwd, knee, o = {}) => { const g = s === L ? 1 : -1; return { [s + 'UpLeg']: [[X, -fwd], [Z, g * (o.out || 0)]], [s + 'Leg']: [[X, knee]], [s + 'Foot']: [[X, o.foot ?? Math.max(-35, Math.min(35, fwd - knee))]] }; };
const CONTRA = { ...leg(L, 3, 4, { out: 2 }), ...leg(R, 8, 16, { out: 4 }) }, RDOWN = arm(R, -60, 10, 30);
const POSE = {
  rest: { ...CONTRA, ...RDOWN, ...arm(L, -70, 6, 18, 40) },
  give: { ...CONTRA, ...RDOWN, ...arm(L, -38, 40, 34, 95), Spine1: [[X, -2]] },
  wide: { ...CONTRA, ...RDOWN, ...arm(L, -14, 18, 22, 100), Spine2: [[X, -4], [Y, 4]], Neck: [[X, -3]] },
  high: { ...CONTRA, ...RDOWN, ...arm(L, 24, 34, 22, 105), Spine2: [[X, -6]], Neck: [[X, -5]] },
  near: { ...CONTRA, ...RDOWN, ...arm(L, -56, 30, 70, 75), Spine1: [[X, 3]], Neck: [[X, 2], [Z, 5]] },
  bow: { ...CONTRA, ...RDOWN, ...arm(L, -62, 20, 40, 60), Spine: [[X, 16]], Spine1: [[X, 14]], Neck: [[X, 10]] },
};
for (const p of Object.values(POSE)) { for (const f of ['Index', 'Middle', 'Ring', 'Pinky']) for (const k of [1, 2, 3]) { p[`LeftHand${f}${k}`] = [[Z, -12]]; p[`RightHand${f}${k}`] = [[Z, [62, 74, 48][k - 1]]]; } p.RightHandThumb1 = [[Y, 25]]; p.RightHandThumb2 = [[Y, -30]]; const s = Math.max(0, (p.LeftArm[1][1] - 10) * .7); if (s) { p.LeftShoulder = [[Z, s]]; p.LeftArm[1] = [Z, p.LeftArm[1][1] - s]; } }
const KEYS = [[0, 'rest'], [5, 'rest'], [7.5, 'give'], [11, 'rest'], [13.5, 'near'], [17.5, 'rest'], [19.8, 'give'], [23, 'wide'], [25.5, 'rest'], [27.5, 'near'], [30.5, 'rest'], [32.6, 'wide'], [35, 'high'], [37.4, 'give'], [39, 'rest'], [41, 'give'], [43.2, 'rest'], [45, 'wide'], [47.5, 'near'], [50, 'give'], [52.6, 'high'], [56.9, 'wide'], [58.1, 'bow'], [59, 'bow'], [60, 'rest']];
const BONES = {}, REST = {}, WORLD = {}, WINV = {}, PQ = {}; let avatar = null; const floorRest = {}, headInv = new THREE.Matrix4();
const FEET = ['LeftFoot', 'RightFoot', 'LeftToeBase', 'RightToeBase'], q1 = new THREE.Quaternion(), q2 = new THREE.Quaternion(), v1 = V3(), HEAD = V3(), LIPS = V3();
const quat = (turns) => { const q = new THREE.Quaternion(); for (const [a, d] of turns || []) q.premultiply(q1.setFromAxisAngle(v1.set(...a), rad(d))); return q; };
const ease = (u) => u * u * u * (u * (u * 6 - 15) + 10), pos = (n) => BONES[n].getWorldPosition(V3());
function applyAt(t) {
  let i = 0; while (i < KEYS.length - 2 && t >= KEYS[i + 1][0]) i++; const [t0, a] = KEYS[i], [t1, b] = KEYS[i + 1], u = ease(clamp((t - t0) / (t1 - t0))), w = Math.PI * t / (2 * SONG.beat);
  for (const n of Object.keys(BONES)) { q2.copy(PQ[a][n]).slerp(PQ[b][n], u);
    if (n === 'Spine') q2.premultiply(q1.setFromAxisAngle(v1.set(0, 0, 1), .030 * Math.sin(w)));
    if (n === 'Spine2') q2.premultiply(q1.setFromAxisAngle(v1.set(0, 1, 0), .05 * Math.sin(w * .5)));
    if (n === 'Neck') q2.premultiply(q1.setFromAxisAngle(v1.set(0, 0, 1), -.05 * Math.sin(w + .5))).premultiply(q1.setFromAxisAngle(v1.set(1, 0, 0), .02 * Math.sin(w * 2)));
    if (n === 'LeftForeArm') q2.premultiply(q1.setFromAxisAngle(v1.set(0, 0, 1), .05 * Math.sin(w + 1)));
    BONES[n].quaternion.copy(REST[n]).multiply(q1.copy(WINV[n]).multiply(q2).multiply(WORLD[n])); }
  avatar.position.set(0, 0, 0); avatar.updateMatrixWorld(true); let low = Infinity; for (const f of FEET) low = Math.min(low, BONES[f].getWorldPosition(v1).y - floorRest[f]); avatar.position.y = -low; avatar.updateMatrixWorld(true);
  LIPS.set(MOUTH.x, MOUTH.y, .098).applyMatrix4(headInv).applyMatrix4(BONES.Head.matrixWorld); BONES.Head.getWorldPosition(HEAD); HEAD.y += .07; hold(t);
}
const worldQ = (n, q) => { const b = BONES[n]; b.parent.getWorldQuaternion(q1); b.quaternion.copy(q1.invert().multiply(q)); b.updateMatrixWorld(true); };
function hold() {                                             // 麥克風頭在嘴的前下方；手握在下面；手肘自然垂著
  const hq = BONES.Head.getWorldQuaternion(new THREE.Quaternion()).multiply(WINV.Head), m = V3(.30, .70, -.58).normalize().applyQuaternion(hq), tip = V3(-.012, -.062, .052).applyQuaternion(hq).add(LIPS), grip = tip.clone().addScaledVector(m, -.115);
  const f = V3(.80, .22, .52); f.addScaledVector(m, -f.dot(m)).normalize(); const palm = m.clone().cross(f), wrist = grip.clone().addScaledVector(f, -.088).addScaledVector(palm, -.030);
  const S = pos('RightArm'), l1 = S.distanceTo(pos('RightForeArm')), l2 = pos('RightForeArm').distanceTo(pos('RightHand')), d = wrist.clone().sub(S), D = Math.min(d.length(), l1 + l2 - .002), dir = d.normalize(), k = (l1 * l1 - l2 * l2 + D * D) / (2 * D);
  const pole = V3(-.55, -1, -.15); pole.addScaledVector(dir, -pole.dot(dir)).normalize(); const E = S.clone().addScaledVector(dir, k).addScaledVector(pole, Math.sqrt(Math.max(0, l1 * l1 - k * k))), wr = S.clone().addScaledVector(dir, D);
  const r1 = RESTP.RightForeArm.clone().sub(RESTP.RightArm).normalize(), r2 = RESTP.RightHand.clone().sub(RESTP.RightForeArm).normalize();
  // 上臂先轉成拳頭朝前的樣子再對準，前臂跟著彎；手的扭轉分一半給前臂
  const A = new THREE.Quaternion().setFromUnitVectors(r1, E.clone().sub(S).normalize()); const B = new THREE.Quaternion().setFromUnitVectors(r2.clone().applyQuaternion(A), wr.clone().sub(E).normalize()).multiply(A);
  const xa = f.clone().negate(), ya = m.clone().cross(xa), HQ = new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().makeBasis(xa, ya, m)), ax = wr.clone().sub(E).normalize(), rel = HQ.clone().multiply(B.clone().invert()); if (rel.w < 0) rel.set(-rel.x, -rel.y, -rel.z, -rel.w);
  const tw = 2 * Math.atan2(rel.x * ax.x + rel.y * ax.y + rel.z * ax.z, rel.w);
  const At = new THREE.Quaternion().setFromAxisAngle(E.clone().sub(S).normalize(), tw * .25).multiply(A), Bt = new THREE.Quaternion().setFromAxisAngle(ax, tw * .6).multiply(B);
  worldQ('RightArm', At.multiply(WORLD.RightArm)); worldQ('RightForeArm', Bt.multiply(WORLD.RightForeArm)); worldQ('RightHand', HQ.multiply(WORLD.RightHand));
  mic.position.copy(tip).addScaledVector(m, -.02); mic.quaternion.setFromUnitVectors(v1.set(0, 1, 0), m);
}
const RESTP = {};

// ---------------------------------------------------------------- 鏡頭：[開始, (秒, 這個鏡頭多長) => [相機, 看哪裡, 視角]]
const orbit = (az, d, y, to, fov) => [V3(to.x + Math.sin(rad(az)) * d, y, to.z + Math.cos(rad(az)) * d), to, fov];
const B0 = 60 / 92, SHOTS = [
  [0, (u) => orbit(-8 + 8 * u, 6.2 - 2.0 * u, 1.65 - .2 * u, V3(0, 1.3, 0), 34)],
  [16 * B0 - .2, (u) => orbit(6 - 10 * u, 3.1 - .2 * u, 1.4, V3(0, 1.2, 0), 27)],
  [24 * B0 - .2, (u) => orbit(10 - 6 * u, 1.9 - .15 * u, 1.45, V3(HEAD.x * .6, 1.40, 0), 19)],
  [32 * B0 - .2, (u) => orbit(34 - 10 * u, 3.0, 1.25, V3(0, 1.15, 0), 28)],
  [40 * B0 - .2, (u) => orbit(-24 + 14 * u, 2.0, 1.45, V3(HEAD.x * .6, 1.40, 0), 20)],
  [48 * B0 - .2, (u) => orbit(-14 + 22 * u, 4.4 - .9 * u, 1.2, V3(0, 1.05, 0), 33)],
  [56 * B0 - .2, (u) => orbit(4 - 8 * u, 1.75, 1.45, V3(HEAD.x * .6, 1.41, 0), 18)],
  [64 * B0 - .2, (u) => orbit(26 - 14 * u, 3.0 - .2 * u, 1.3, V3(0, 1.2, 0), 27)],
  [72 * B0 - .2, (u) => orbit(-20 + 14 * u, 2.0, 1.45, V3(HEAD.x * .6, 1.40, 0), 20)],
  [80 * B0 - .2, (u) => orbit(-12 + 12 * u, 2.5 + 2.6 * ease(clamp(u * 1.25)), 1.45 + .2 * u, V3(0, 1.36 - .16 * u, 0), 27 + 7 * u)]];
function cameraAt(t) { const T = params.get('lrc') ? t % (88 * B0) : t; let i = 0; while (i < SHOTS.length - 1 && T >= SHOTS[i + 1][0]) i++; const [p, to, fov] = SHOTS[i][1](clamp((T - SHOTS[i][0]) / ((SHOTS[i + 1]?.[0] ?? 60) - SHOTS[i][0]))); camera.position.copy(p); camera.fov = fov; camera.updateProjectionMatrix(); camera.lookAt(to); }

// ---------------------------------------------------------------- 字幕：兩行輪流，唱到的字由左往右變色
function words(l, x, y, right, t, size) {
  ctx.font = `800 ${size}px ${FONT}`; const gap = size * .14, ws = l.notes.map((n) => ctx.measureText(n.ch).width + gap), tot = ws.reduce((a, b) => a + b, 0); let px = right ? x - tot : x, cx = px; const x0 = px;
  for (let k = 0; k < l.notes.length; k++) { const n = l.notes[k], u = clamp((t - n.at) / n.dur); if (u > 0) cx = px + u * ws[k]; px += ws[k]; }
  const paint = (fill, edge) => { let q = x0; ctx.lineJoin = 'round'; ctx.lineWidth = size * .2; ctx.strokeStyle = edge; for (let k = 0; k < ws.length; k++) { ctx.strokeText(l.notes[k].ch, q, y); q += ws[k]; } q = x0; ctx.fillStyle = fill; for (let k = 0; k < ws.length; k++) { ctx.fillText(l.notes[k].ch, q, y); q += ws[k]; } };
  ctx.save(); ctx.shadowColor = 'rgba(0,0,0,.6)'; ctx.shadowBlur = 8; paint('#ffffff', '#1a2c8c'); ctx.restore();
  if (cx > x0) { ctx.save(); ctx.beginPath(); ctx.rect(x0 - 12, y - size * 1.2, cx - x0 + 12, size * 1.7); ctx.clip(); paint('#ff4f9a', '#ffffff'); ctx.restore(); } return x0;
}
function overlay(t) {
  const g = ctx.createLinearGradient(0, 500, 0, H); g.addColorStop(0, 'rgba(6,2,16,0)'); g.addColorStop(1, 'rgba(6,2,16,.72)'); ctx.fillStyle = g; ctx.fillRect(0, 500, W, 220); ctx.textBaseline = 'alphabetic'; ctx.textAlign = 'left';
  const N = SONG.lines.length; let i = SONG.lines.findIndex((l) => t < l.t1 + .25); const last = SONG.lines.at(-1);
  if (i >= 0 && t > SONG.lines[0].t0 - 3.2) { const size = 56, e = i % 2 === 0 ? i : i - 1, a = SONG.lines[i % 2 ? i + 1 : e], b = SONG.lines[e + 1];          // 單數句在上，雙數句在下；唱到下一句時，上面換成再下一句
    const fit = (l) => Math.min(size, 1080 / l.notes.length / 1.14); let x0 = 0; if (a) x0 = words(a, 96, 604, false, t, fit(a)); if (b) words(b, W - 96, 684, true, t, fit(b));
    const c = SONG.lines[i], wait = c.t0 - t, prev = SONG.lines[i - 1]; if (wait > 0 && wait < 3 * SONG.beat && (!prev || c.t0 - prev.t1 > 2)) for (let k = 0; k < Math.ceil(wait / SONG.beat); k++) { ctx.beginPath(); ctx.arc(110 + k * 34, 526, 11, 0, 7); ctx.fillStyle = '#ff4f9a'; ctx.fill(); ctx.lineWidth = 3; ctx.strokeStyle = '#fff'; ctx.stroke(); } }
  const title = smooth(.4, 1.1, t) * smooth(5.6, 5.0, t), first = SONG.lines[0]?.t0 ?? 6; if (title > 0 && t < first) { ctx.globalAlpha = title; ctx.textAlign = 'left'; ctx.shadowColor = 'rgba(0,0,0,.7)'; ctx.shadowBlur = 14; ctx.font = `800 84px ${FONT}`; ctx.lineWidth = 14; ctx.lineJoin = 'round'; ctx.strokeStyle = '#7a1742'; ctx.strokeText(SONG.title, 90, 250); ctx.fillStyle = '#ffe9b8'; ctx.fillText(SONG.title, 90, 250); ctx.font = `500 26px ${FONT}`; ctx.fillStyle = '#fff'; ctx.fillText(SONG.credit, 96, 304); ctx.shadowBlur = 0; ctx.globalAlpha = 1; }
  ctx.font = `600 18px ${FONT}`; ctx.fillStyle = 'rgba(255,255,255,.75)'; ctx.fillText('KTV · ' + SONG.title, 36, 44);
  if (last && t > last.t1) { ctx.globalAlpha = smooth(last.t1, last.t1 + .6, t); ctx.textAlign = 'center'; ctx.font = `800 52px ${FONT}`; ctx.fillStyle = '#ffe9b8'; ctx.shadowColor = '#000'; ctx.shadowBlur = 14; ctx.fillText('謝謝大家', W / 2, 640); ctx.shadowBlur = 0; ctx.textAlign = 'left'; ctx.globalAlpha = 1; }
  const f = Math.max(smooth(.8, 0, t), smooth(SECONDS - .7, SECONDS, t)); if (f > 0) { ctx.fillStyle = `rgba(0,0,0,${f})`; ctx.fillRect(0, 0, W, H); }
}
function draw(t) {
  applyAt(params.get('lrc') ? (t % 50) + 2 : t); cameraAt(t); backdrop(t); [mu.mo.value, mu.mr.value] = mouthAt(t);
  LAMPS.forEach((g, i) => { g.rotation.z = .06 * Math.sin(t * 1.1 + i); }); BEAMS.forEach((b, i) => { b.rotation.z = .32 * Math.sin(t * .45 + i * 1.3); b.rotation.x = .12 * Math.sin(t * .31 + i); });
  const c = new THREE.Color(); for (let i = 0; i < 90; i++) { const k = .5 + .5 * Math.sin(i * .7 - t * Math.PI / SONG.beat); bulbs.setColorAt(i, c.setRGB(.4 + 1.2 * k, .25 + .75 * k, .1 + .3 * k)); } bulbs.instanceColor.needsUpdate = true;
  PETALS.forEach((m, i) => { const y = 4.2 - (hash(i * 3) * 4.2 + t * (.28 + .2 * hash(i))) % 4.2; m.position.set(-4 + 8 * hash(i * 7 + 1) + .3 * Math.sin(t * .8 + i), y, -3.4 + 2.7 * hash(i * 11 + 2)); m.rotation.set(t * (.6 + hash(i)) + i, t * .7 + i * 2, t * .4 + i); });
  motes.forEach((s, i) => { const y = (hash(i * 3) * 4 + t * (.05 + .07 * hash(i))) % 4; s.position.set(-4 + 8 * hash(i * 7) + .2 * Math.sin(t * .5 + i), y, -3.2 + 2.4 * hash(i * 11)); s.material.opacity = .32 * Math.sin(Math.PI * y / 4); });
  composer.render(); ctx.drawImage(renderer.domElement, 0, 0); overlay(t);
}

// ---------------------------------------------------------------- 播放和錄影（同 athlete.js）
let clock0 = 0, playing = false, audio = null;
function loop() { if (!playing) return; const t = audio ? audio.currentTime : ((performance.now() - clock0) / 1000) % SECONDS; draw(t); statusEl.textContent = `播放中 ${t.toFixed(1)} 秒`; requestAnimationFrame(loop); }
function play() { clock0 = performance.now(); if (audio) { audio.currentTime = 0; audio.play().catch(() => { statusEl.textContent = '按「重播」開始'; }); } if (!playing) { playing = true; loop(); } }
const bytes = (url) => { const d = atob(url.split(',')[1]), u = new Uint8Array(d.length); for (let k = 0; k < d.length; k++) u[k] = d.charCodeAt(k); return u; };
const send = (i, run, url) => { const x = new XMLHttpRequest(); x.open('POST', `/frame?i=${i}&run=${encodeURIComponent(run)}`, false); x.send(bytes(url)); };
window.__sync = (a, b, run = WHO + '_ktv') => { playing = false; for (let i = a; i < b; i++) { draw(i / FPS); send(i, run, out.toDataURL('image/jpeg', 0.93)); } };
function record(i = 0) {
  const n = Math.round(SECONDS * FPS); if (i >= n) { statusEl.textContent = `錄完了：${n} 格`; window.__done = true; fetch('/done?run=' + encodeURIComponent(params.get('run') || ''), { method: 'POST' }); return; }
  window.__sync(i, Math.min(n, i + 60), params.get('run') || undefined); statusEl.textContent = `錄影中 ${Math.min(n, i + 60)} / ${n} 格`; setTimeout(() => record(i + 60), 0);
}
document.getElementById('play').onclick = play; document.getElementById('rec').onclick = () => record(0);
window.__sheet = (ts, cols = +(params.get('cols') || 4)) => { playing = false; const c = document.createElement('canvas'), w = cols < 3 ? 900 : 480, h = w * 9 / 16; c.width = cols * w; c.height = Math.ceil(ts.length / cols) * h; const g = c.getContext('2d'); ts.forEach((t, i) => { draw(t); g.drawImage(out, (i % cols) * w, Math.floor(i / cols) * h, w, h); g.fillStyle = '#fff'; g.font = '16px sans-serif'; g.fillText(t, (i % cols) * w + 6, Math.floor(i / cols) * h + 18); }); return c.toDataURL('image/jpeg', 0.9); };
const lrc = params.get('lrc');
if (lrc) { fromLrc(await (await fetch(lrc)).text()); SECONDS = SONG.lines.at(-1).t1 + 4; } else fromJson(await (await fetch('assets/ktv/song.json')).json());
if (params.get('audio')) { audio = new Audio(params.get('audio')); audio.onloadedmetadata = () => { SECONDS = audio.duration; }; }
new GLTFLoader().load(`assets/${WHO}.glb`, (gltf) => {
  avatar = gltf.scene; scene.add(avatar);
  avatar.traverse((o) => { if (o.isSkinnedMesh) { o.frustumCulled = false; o.material = mouthed(o.material); } if (o.isBone) BONES[o.name] = o; }); avatar.updateMatrixWorld(true);
  for (const [n, b] of Object.entries(BONES)) { REST[n] = b.quaternion.clone(); WORLD[n] = b.getWorldQuaternion(new THREE.Quaternion()); WINV[n] = WORLD[n].clone().invert(); RESTP[n] = b.getWorldPosition(V3()); }
  headInv.copy(BONES.Head.matrixWorld).invert(); for (const f of FEET) floorRest[f] = RESTP[f].y;
  for (const [k, p] of Object.entries(POSE)) { PQ[k] = {}; for (const b of Object.keys(BONES)) PQ[k][b] = quat(p[b]); }
  window.__ready = true; window.__draw = draw; statusEl.textContent = '載入完成';
  if (params.get('sheet')) { send(0, 'sheet', window.__sheet(params.get('sheet').split(',').map(Number))); fetch('/done?run=sheet', { method: 'POST' }); }
  else if (params.get('t')) draw(+params.get('t')); else if (params.get('record') === '1') record(0); else play();
}, undefined, (e) => { statusEl.textContent = '載入失敗（assets/ 裡要有這個 avatar 的 GLB）：' + e; window.__error = String(e); });
