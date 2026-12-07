// 一間用程式建的 3D 健身房（單位：公尺；原點是人站的位置，後牆在 -z）。每一樣東西都是立體的，相機怎麼走都是直的。
// 人，2026-12-08，看全景照貼出來的健身房：「後面的設備是傾斜的，要3D 建模，才不會怪怪」
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

import { Reflector } from 'three/addons/objects/Reflector.js';
import { load, mat, boxUV, scatter, put as place, growTree, plant, leafMat } from './scan.js';

export const ROOM = { x: 6.4, back: -5.2, front: 7.2, top: 4.3 };
let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;      // 每次都一樣的亂數：每一格畫面的場景都相同

function tex(w, h, draw, rx = 1, ry = 1) {
  const c = document.createElement('canvas'); c.width = w; c.height = h; draw(c.getContext('2d'), w, h);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(rx, ry); t.anisotropy = 8; return t;
}
const std = (color, roughness = 0.6, metalness = 0, more = {}) => new THREE.MeshStandardMaterial({ color, roughness, metalness, ...more });
const M = {
  steel: std(0x24272b, 0.42, 0.55), chrome: std(0xc4c9ce, 0.22, 0.95), rubber: std(0x1b1c1e, 0.85), pad: std(0x17181b, 0.55), yellow: std(0xe0a526, 0.5, 0.1),
  red: std(0xb5322e, 0.6), teal: std(0x1f7a78, 0.6), blue: std(0x2d5a9c, 0.6), wood: std(0xb98a58, 0.6), white: std(0xe9e6df, 0.8), dark: std(0x2c3034, 0.75),
};

// 窗外：真的種幾棵樹，拍一張當窗景
async function outside(renderer) { const s = new THREE.Scene(), W = 2048, H = 330, c = new THREE.PerspectiveCamera(20, W / H, .1, 200); s.background = new THREE.Color(0xbfe0f5); s.add(new THREE.HemisphereLight(0xdcefff, 0x6a7a4a, 2.2)); const sun = new THREE.DirectionalLight(0xfff0d0, 3.4); sun.position.set(6, 10, 8); s.add(sun);
  const trees = [1, 2, 3].map((k) => growTree(k, { h: 7, girth: .2, cards: 900, size: .8, depth: 3, crown: .3 })), at = []; for (let i = 0; i < 16; i++) at.push([-27 + i * 3.6 + rnd(), -3.6, -20 - 9 * rnd(), .8 + .4 * rnd(), rnd() * 6]); plant(s, trees, at, mat('bark_brown_02', { rep: [1, 2], plain: 0x5a4532 }), leafMat('leaf', 95), {});
  const b = new THREE.Mesh(boxUV(new THREE.BoxGeometry(80, 14, 4), 3), mat('red_brick_03', { plain: 0x9a5a48, color: new THREE.Color(1.2, 1.1, 1.05) })); b.position.set(0, -5, -48); s.add(b); for (let i = 0; i < 26; i++) { const w = new THREE.Mesh(new THREE.BoxGeometry(1.2, 1.9, .1), new THREE.MeshStandardMaterial({ color: 0x44586a, roughness: .2 })); w.position.set(-38 + i * 3, -.2, -45.9); s.add(w); }
  c.position.set(0, .4, 6); const rt = new THREE.WebGLRenderTarget(W, H, { samples: 4, colorSpace: THREE.SRGBColorSpace }), tm = renderer.toneMapping; renderer.toneMapping = THREE.NoToneMapping; renderer.setRenderTarget(rt); renderer.render(s, c); renderer.setRenderTarget(null); renderer.toneMapping = tm; return rt.texture; }

export async function buildGym(scene, renderer) {
  await load({ tex: ['rubber_tiles', 'wood_floor', 'factory_brick', 'white_plaster_02', 'brushed_concrete', 'bark_brown_02', 'red_brick_03'], models: ['hanging_industrial_lamp', 'ceiling_fan', 'metal_trash_can', 'potted_plant_01', 'potted_plant_02', 'potted_plant_04', 'calathea_orbifolia_01', 'boombox', 'wall_clock'] });
  const gym = new THREE.Group(); scene.add(gym);
  const put = (geo, mat, x, y, z, parent = gym, shadow = true) => { const m = new THREE.Mesh(geo, mat); m.position.set(x, y, z); m.castShadow = shadow; m.receiveShadow = true; parent.add(m); return m; };
  const box = (w, h, d, mat, x, y, z, p, r = 0) => put(r ? new RoundedBoxGeometry(w, h, d, 3, r) : new THREE.BoxGeometry(w, h, d), mat, x, y, z, p);
  const rod = (r, len, mat, x, y, z, axis = 'y', p) => { const m = put(new THREE.CylinderGeometry(r, r, len, 20), mat, x, y, z, p); if (axis === 'x') m.rotation.z = Math.PI / 2; if (axis === 'z') m.rotation.x = Math.PI / 2; return m; };
  const group = (x, z, turn = 0) => { const g = new THREE.Group(); g.position.set(x, 0, z); g.rotation.y = turn; gym.add(g); return g; };
  const L = ROOM.front - ROOM.back, mid = (ROOM.front + ROOM.back) / 2;

  // ---- 地板：深色橡膠地墊，中間一塊木地板
  const speck = tex(512, 512, (g, w, h) => {
    g.fillStyle = '#3c4148'; g.fillRect(0, 0, w, h);
    for (let i = 0; i < 2600; i++) { g.fillStyle = ['#555d66', '#31363c', '#6b7680', '#2f6f9c'][i % 4]; g.globalAlpha = 0.55; g.fillRect(rnd() * w, rnd() * h, 1 + rnd() * 2, 1 + rnd() * 2); }
    g.globalAlpha = 1; g.strokeStyle = 'rgba(0,0,0,0.5)'; g.lineWidth = 3; g.strokeRect(0, 0, w, h);
  }, 2 * ROOM.x, L);
  const floor = put(new THREE.PlaneGeometry(2 * ROOM.x, L), mat('rubber_tiles', { rep: [ROOM.x, L / 2], plain: 0x3c4148, color: new THREE.Color(1.5, 1.55, 1.65) }), 0, 0, mid, gym, false); floor.rotation.x = -Math.PI / 2;
  const planks = tex(1024, 1024, (g, w, h) => {
    const n = 10; for (let i = 0; i < n; i++) {
      let x = -rnd() * 500; while (x < w) {
        const len = 420 + rnd() * 320, k = rnd(); g.fillStyle = `hsl(${29 + 5 * k}, ${38 + 8 * k}%, ${56 + 9 * k}%)`; g.fillRect(x, i * h / n, len, h / n);
        for (let j = 0; j < 14; j++) { g.strokeStyle = `rgba(90,55,25,${0.05 + 0.08 * rnd()})`; g.lineWidth = 1; const y = i * h / n + rnd() * h / n; g.beginPath(); g.moveTo(x, y); g.bezierCurveTo(x + len * 0.3, y + 5 * rnd(), x + len * 0.6, y - 5 * rnd(), x + len, y); g.stroke(); }
        g.fillStyle = 'rgba(50,28,10,0.5)'; g.fillRect(x, i * h / n, 2, h / n); x += len;
      }
      g.fillStyle = 'rgba(50,28,10,0.45)'; g.fillRect(0, i * h / n, w, 2);
    }
  }, 2.4, 1.6);
  const deck = put(new THREE.PlaneGeometry(4.8, 3.4), mat('wood_floor', { rep: [2.4, 1.7], plain: 0xb98a58, color: new THREE.Color(1.5, 1.4, 1.3) }), 0, 0.002, 0, gym, false); deck.rotation.x = -Math.PI / 2;
  for (const [w, d, x, z] of [[4.92, 0.06, 0, 1.73], [4.92, 0.06, 0, -1.73], [0.06, 3.4, 2.43, 0], [0.06, 3.4, -2.43, 0]]) box(w, 0.006, d, M.dark, x, 0.003, z);

  // ---- 牆、天花板
  const plaster = (a, b) => tex(512, 512, (g, w, h) => { g.fillStyle = a; g.fillRect(0, 0, w, h); for (let i = 0; i < 900; i++) { g.globalAlpha = 0.05; g.fillStyle = b; const s = 8 + 50 * rnd(); g.beginPath(); g.ellipse(rnd() * w, rnd() * h, s, s * 0.6, rnd() * 3, 0, 7); g.fill(); } g.globalAlpha = 1; }, 3, 1);
  const brick = tex(512, 512, (g, w, h) => {
    g.fillStyle = '#b9b1a6'; g.fillRect(0, 0, w, h); const rows = 16, bw = w / 6, bh = h / rows;
    for (let r = 0; r < rows; r++) for (let c = -1; c < 7; c++) { const k = rnd(); g.fillStyle = `hsl(${30 + 6 * k}, ${12 + 8 * k}%, ${76 + 8 * k}%)`; g.fillRect((c + (r % 2) / 2) * bw + 2, r * bh + 2, bw - 4, bh - 4); }
  }, 8, 3.2);
  const wall = (w, h, mat, x, y, z, turn) => { const m = put(new THREE.PlaneGeometry(w, h), mat, x, y, z, gym, false); m.rotation.y = turn; return m; };
  wall(2 * ROOM.x, ROOM.top, mat('factory_brick', { rep: [8.5, 2.9], plain: 0x9a6a52, color: new THREE.Color(1.5, 1.45, 1.4), normal: 1.5 }), 0, ROOM.top / 2, ROOM.back, 0);
  wall(L, ROOM.top, mat('factory_brick', { rep: [8.5, 2.9], plain: 0x9a6a52, color: new THREE.Color(1.4, 1.35, 1.3) }), -ROOM.x, ROOM.top / 2, mid, Math.PI / 2);
  wall(L, ROOM.top, new THREE.MeshStandardMaterial({ map: plaster('#c8c5be', '#938c82'), roughness: 0.95 }), ROOM.x, ROOM.top / 2, mid, -Math.PI / 2);
  wall(2 * ROOM.x, ROOM.top, mat('factory_brick', { rep: [8.5, 2.9], plain: 0x9a6a52, color: new THREE.Color(1.4, 1.35, 1.3) }), 0, ROOM.top / 2, ROOM.front, Math.PI);
  box(2 * ROOM.x, 0.95, 0.02, M.teal, 0, 0.475, ROOM.back + 0.01); box(2 * ROOM.x, 0.04, 0.03, M.white, 0, 0.97, ROOM.back + 0.015);
  const ceil = put(new THREE.PlaneGeometry(2 * ROOM.x, L), mat('brushed_concrete', { rep: [4, 4], plain: 0x3a3d41 }), 0, ROOM.top, mid, gym, false); ceil.rotation.x = Math.PI / 2;
  for (let z = ROOM.back + 1.2; z < ROOM.front; z += 2.2) { box(2 * ROOM.x, 0.22, 0.14, M.steel, 0, ROOM.top - 0.13, z).castShadow = false; }
  const glow = new THREE.MeshBasicMaterial({ color: 0xfff6e6 });
  for (const x of [-2.6, 2.6]) for (let z = ROOM.back + 1.4; z < ROOM.front - 1; z += 2.2) {           // 吊燈
    box(0.3, 0.07, 1.5, M.white, x, 3.62, z).castShadow = false; const l = put(new THREE.PlaneGeometry(0.24, 1.44), glow, x, 3.584, z, gym, false); l.rotation.x = Math.PI / 2;
    for (const dz of [-0.6, 0.6]) rod(0.006, ROOM.top - 3.65, M.steel, x, (ROOM.top + 3.65) / 2, z + dz).castShadow = false;
  }
  const duct = rod(0.21, L, M.chrome, -4.6, 3.75, mid, 'z'); duct.material = std(0x8d9399, 0.45, 0.6); duct.castShadow = false;

  // ---- 後牆：三扇窗，外面是天空和樹
  const view = new THREE.MeshBasicMaterial({ toneMapped: false, map: await outside(renderer) });
  for (const x of [-3.5, 0, 3.5]) {
    const w = 2.3, h = 1.5, y = 2.4, z = ROOM.back; { const g = new THREE.PlaneGeometry(w, h), uv = g.attributes.uv; for (let i = 0; i < 4; i++) uv.setX(i, ((x + 3.5 + 1.15) + (uv.getX(i) - .5) * w + .2) / 9.7); put(g, view, x, y, z + 0.012, gym, false); }
    for (const [a, b, dx, dy] of [[w + 0.12, 0.07, 0, h / 2], [w + 0.12, 0.07, 0, -h / 2], [0.07, h, w / 2, 0], [0.07, h, -w / 2, 0], [0.035, h, 0, 0], [w, 0.035, 0, 0.12]]) box(a, b, 0.07, M.steel, x + dx, y + dy, z + 0.035);
    box(w + 0.25, 0.04, 0.17, M.white, x, y - h / 2 - 0.05, z + 0.085);
  }
  { const c = put(new THREE.CylinderGeometry(0.19, 0.19, 0.04, 40), M.steel, 1.75, 2.85, ROOM.back + 0.03); c.rotation.x = Math.PI / 2;
    const f = put(new THREE.CircleGeometry(0.17, 40), M.white, 1.75, 2.85, ROOM.back + 0.052, gym, false); for (let i = 0; i < 12; i++) { const a = i * Math.PI / 6; box(0.012, 0.03, 0.004, M.steel, 1.75 + 0.145 * Math.sin(a), 2.85 + 0.145 * Math.cos(a), ROOM.back + 0.055).rotation.z = -a; }
    const hand = (len, a, w) => { const m = box(w, len, 0.004, M.steel, 1.75 + Math.sin(a) * len / 2, 2.85 + Math.cos(a) * len / 2, ROOM.back + 0.058); m.rotation.z = -a; }; hand(0.08, -1.05, 0.013); hand(0.12, 1.05, 0.009); }

  // ---- 器材
  const plate = (r, t, mat, x, y, z, p) => { const m = rod(r, t, mat, x, y, z, 'x', p); rod(r * 0.72, t + 0.006, M.rubber, x, y, z, 'x', p); rod(0.045, t + 0.014, M.chrome, x, y, z, 'x', p); return m; };
  const barbell = (y, z, p, set = [[0.225, 0.055, M.rubber], [0.225, 0.05, M.red], [0.16, 0.03, M.yellow]]) => {
    rod(0.014, 1.5, M.chrome, 0, y, z, 'x', p); for (const s of [-1, 1]) { rod(0.025, 0.42, M.chrome, s * 0.89, y, z, 'x', p); let x = 0.70; for (const [r, t, m] of set) { plate(r, t, m, s * (x + t / 2), y, z, p); x += t + 0.006; } rod(0.035, 0.03, M.chrome, s * (x + 0.02), y, z, 'x', p); }
  };
  // 單槓架：靠後牆，四根直柱、兩條橫槓、吊環
  { const g = group(0, ROOM.back + 0.55), xs = [-1.75, -0.6, 0.6, 1.75];
    for (const x of xs) for (const z of [0, 0.95]) { box(0.075, 2.75, 0.075, M.steel, x, 1.375, z, g); box(0.2, 0.012, 0.2, M.steel, x, 0.006, z, g); for (let y = 0.4; y < 2.6; y += 0.12) rod(0.011, 0.004, M.chrome, x, y, z + 0.039, 'z', g).castShadow = false; }
    for (const z of [0, 0.95]) box(3.6, 0.075, 0.075, M.steel, 0, 2.72, z, g); for (const x of xs) box(0.075, 0.075, 0.95, M.steel, x, 2.72, 0.475, g);
    for (const i of [0, 1, 2]) rod(0.017, xs[i + 1] - xs[i], M.chrome, (xs[i] + xs[i + 1]) / 2, 2.4, 0.95, 'x', g);
    for (const x of [-0.25, 0.25]) { box(0.028, 1.12, 0.004, M.yellow, x, 2.14, 0.475, g); const r = put(new THREE.TorusGeometry(0.105, 0.015, 14, 36), M.wood, x, 1.47, 0.475, g); r.rotation.y = 0.25; }
    box(1.15, 0.075, 0.075, M.steel, 0, 2.72, 0.475, g); }
  // 深蹲架、槓鈴、臥推椅：右後
  { const g = group(3.75, -3.2, -0.32);
    for (const x of [-0.56, 0.56]) { box(0.075, 2.3, 0.075, M.red, x, 1.15, 0, g); box(0.075, 2.3, 0.075, M.red, x, 1.15, -0.9, g); box(0.075, 0.075, 1.35, M.red, x, 0.037, -0.3, g); box(0.075, 0.075, 0.9, M.red, x, 2.28, -0.45, g); box(0.07, 0.05, 0.16, M.steel, x, 1.02, 0.1, g); box(0.07, 0.11, 0.02, M.steel, x, 1.08, 0.175, g); box(0.05, 0.05, 0.9, M.chrome, x, 0.62, -0.45, g); }
    box(1.15, 0.075, 0.075, M.red, 0, 2.28, 0, g); box(1.15, 0.075, 0.075, M.red, 0, 2.28, -0.9, g); barbell(1.08, 0.1, g); }
  { const g = group(2.95, -1.75, 0.5); box(0.28, 0.08, 1.15, M.pad, 0, 0.43, 0, g, 0.03); box(0.06, 0.06, 1.0, M.steel, 0, 0.34, 0, g); for (const z of [-0.48, 0.48]) { box(0.06, 0.32, 0.06, M.steel, 0, 0.18, z, g); box(0.45, 0.05, 0.06, M.steel, 0, 0.025, z, g); } }
  // 啞鈴架：左牆
  { const g = group(-ROOM.x + 0.42, -2.3, Math.PI / 2), w = 2.6;
    for (const x of [-w / 2, w / 2]) { box(0.06, 1.05, 0.06, M.steel, x, 0.52, -0.16, g); box(0.06, 0.06, 0.6, M.steel, x, 0.03, 0.05, g); }
    [[0.28, 0.16, 0.075], [0.62, 0.02, 0.066], [0.96, -0.12, 0.055]].forEach(([y, z, r]) => { const t = new THREE.Group(); t.position.set(0, y, z); t.rotation.x = 0.28; g.add(t); box(w, 0.025, 0.06, M.steel, 0, 0, 0.1, t); box(w, 0.025, 0.06, M.steel, 0, 0, -0.1, t); box(w, 0.05, 0.02, M.yellow, 0, 0, 0.14, t);
      const step = r * 2 + 0.055; for (let x = -w / 2 + 0.14; x < w / 2 - 0.1; x += step) { rod(0.015, 0.2, M.chrome, x, r, 0, 'z', t); for (const dz of [-0.11, 0.11]) { const h = put(new THREE.CylinderGeometry(r, r, 0.1, 6), M.rubber, x, r, dz, t); h.rotation.set(Math.PI / 2, Math.PI / 6, 0); } } }); }
  // 藥球架：後牆右邊
  { const g = group(5.3, ROOM.back + 0.45); for (const x of [-0.75, 0.75]) box(0.05, 1.65, 0.36, M.steel, x, 0.825, 0, g);
    [0.22, 0.7, 1.18].forEach((y, r) => { box(1.5, 0.03, 0.03, M.steel, 0, y, 0.13, g); box(1.5, 0.03, 0.03, M.steel, 0, y, -0.13, g); for (let i = 0; i < 4; i++) { const b = put(new THREE.SphereGeometry(0.155 - 0.008 * r, 32, 24), [M.red, M.blue, M.rubber, M.teal][(i + r * 2) % 4], -0.54 + i * 0.36, y + 0.15, 0, g); b.rotation.set(rnd() * 3, rnd() * 3, 0); const s = put(new THREE.TorusGeometry(0.1555 - 0.008 * r, 0.004, 8, 40), M.dark, 0, 0, 0, b, false); s.rotation.x = 1; } }); }
  // 壺鈴一排：後牆左邊
  for (let i = 0; i < 5; i++) { const r = 0.085 + 0.012 * i, g = group(-2.55 - 0.4 * i, ROOM.back + 0.5, 0.2 * i); put(new THREE.SphereGeometry(r, 28, 20), M.rubber, 0, r * 0.95, 0, g); rod(r * 0.97, 0.03, [M.yellow, M.blue, M.red, M.teal, M.yellow][i], 0, r * 0.95, 0, 'z', g).scale.set(1.03, 1, 1.03); const h = put(new THREE.TorusGeometry(r * 0.62, 0.016, 12, 28, Math.PI * 1.15), M.steel, 0, r * 1.85, 0, g); h.rotation.z = -0.24; }
  // 跳箱、瑜伽球、捲起來的墊子
  { const g = group(-4.75, -0.1, 0.35); box(0.75, 0.5, 0.6, M.wood, 0, 0.25, 0, g, 0.01); box(0.6, 0.4, 0.5, M.wood, 0.02, 0.7, 0, g, 0.01).rotation.y = 0.15; }
  put(new THREE.SphereGeometry(0.325, 48, 36), std(0x5fa8a0, 0.4), -3.55, 0.325, -3.5); put(new THREE.SphereGeometry(0.275, 48, 36), std(0xc99bb0, 0.4), -4.2, 0.275, -2.95);
  [[0x7b4fa0, 0], [0x3f8f7f, 1], [0x3a6ea5, 2]].forEach(([c, i]) => { rod(0.065, 0.62, std(c, 0.9), 4.6 + 0.16 * i, 0.31, -4.55); });
  // 飛輪車：左後
  { const g = group(-4.9, -3.95, 0.9); box(0.5, 0.05, 0.09, M.steel, 0, 0.03, -0.5, g); box(0.5, 0.05, 0.09, M.steel, 0, 0.03, 0.5, g); box(0.07, 0.07, 1.0, M.steel, 0, 0.1, 0, g);
    rod(0.25, 0.035, M.steel, 0, 0.36, 0.33, 'x', g); rod(0.2, 0.04, M.red, 0, 0.36, 0.33, 'x', g); rod(0.1, 0.05, M.dark, 0, 0.4, -0.08, 'x', g);
    const tube = (a, b, r, m) => { const A = new THREE.Vector3(...a), B = new THREE.Vector3(...b), t = put(new THREE.CylinderGeometry(r, r, A.distanceTo(B), 16), m, 0, 0, 0, g); t.position.copy(A).add(B).multiplyScalar(0.5); t.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), B.clone().sub(A).normalize()); };
    tube([0, 0.1, -0.1], [0, 0.95, -0.32], 0.035, M.steel); tube([0, 0.36, 0.33], [0, 1.02, 0.28], 0.035, M.steel); tube([0, 0.42, -0.1], [0, 0.72, 0.3], 0.04, M.red); tube([-0.22, 1.05, 0.34], [0.22, 1.05, 0.34], 0.016, M.rubber); for (const x of [-0.2, 0.2]) tube([x, 1.05, 0.34], [x, 1.12, 0.52], 0.016, M.rubber);
    box(0.2, 0.06, 0.28, M.pad, 0, 0.98, -0.33, g, 0.028); box(0.18, 0.12, 0.02, M.dark, 0, 1.16, 0.33, g).rotation.x = 0.4; for (const s of [-1, 1]) { tube([s * 0.07, 0.4, -0.08], [s * 0.09, 0.4 - s * 0.15, -0.02], 0.014, M.chrome); box(0.1, 0.03, 0.1, M.rubber, s * 0.14, 0.4 - s * 0.16, -0.02, g); } }
  // 右牆：一面鏡子的框（淺色玻璃）和把桿
  { const z = -0.4, len = 4.4; box(0.03, 2.2, len, std(0xaebcc4, 0.12, 0.75), ROOM.x - 0.02, 1.35, z); for (const dz of [-len / 2, -len / 6, len / 6, len / 2]) box(0.04, 2.24, 0.03, M.steel, ROOM.x - 0.03, 1.35, z + dz); rod(0.022, len, M.wood, ROOM.x - 0.2, 1.0, z, 'z'); }
  // 盆栽
  for (const [x, z, k] of [[-5.75, -4.6, 1.15], [2.45, -4.75, 0.85]]) { const g = group(x, z); g.scale.setScalar(k); put(new THREE.CylinderGeometry(0.2, 0.15, 0.38, 32), M.white, 0, 0.19, 0, g); const leaf = std(0x3f7a45, 0.7, 0, { side: THREE.DoubleSide });
    for (let i = 0; i < 26; i++) { const a = i * 2.4, up = 0.45 + 0.75 * rnd(), q = put(new THREE.SphereGeometry(0.5, 12, 8), leaf, 0, 0.36, 0, g); q.scale.set(0.1, up, 0.03); q.geometry.translate(0, 0.5, 0); q.rotation.set(0, a, 0); q.rotateX(0.2 + 0.75 * rnd()); } }

  // ---- 這一段是細節：牆板、管線、牆上的東西、左右兩邊的器材
  const zb = ROOM.back, panel = boxUV(new THREE.BoxGeometry(1.24, .93, .03), 1);
  for (let i = 0; i < 10; i++) { put(panel, M.teal, -5.67 + i * 1.26, .475, zb + .035); for (const [a, b] of [[-.56, .4], [.56, .4], [-.56, -.4], [.56, -.4]]) { const s = rod(.011, .006, M.chrome, -5.67 + i * 1.26 + a, .475 + b, zb + .053, 'z'); s.castShadow = false; } }
  box(2 * ROOM.x, .1, .05, M.dark, 0, .05, zb + .06);
  const pipe = (pts, r, m) => { for (let i = 0; i < pts.length - 1; i++) { const A = new THREE.Vector3(...pts[i]), B = new THREE.Vector3(...pts[i + 1]), t = put(new THREE.CylinderGeometry(r, r, A.distanceTo(B), 16), m, 0, 0, 0); t.position.copy(A).add(B).multiplyScalar(.5); t.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), B.clone().sub(A).normalize()); put(new THREE.SphereGeometry(r * 1.25, 14, 10), m, ...pts[i + 1]); } };
  pipe([[-6.2, 3.55, zb + .12], [1.95, 3.55, zb + .12], [1.95, 1.0, zb + .12]], .03, std(0xa8aaae, .4, .7)); pipe([[-6.2, 3.7, zb + .12], [5.0, 3.7, zb + .12], [5.0, 4.3, zb + .12]], .045, std(0xb0392f, .5, .2)); for (let x = -6; x < 5; x += 1.1) { box(.03, .28, .05, M.steel, x, 3.62, zb + .05); }
  box(.16, .24, .06, std(0xd0d2d4, .5, .3), 1.95, 1.12, zb + .05); box(.08, .05, .02, M.dark, 1.95, 1.14, zb + .085);
  for (let z = zb + .4; z < ROOM.front; z += .55) { const r = put(new THREE.TorusGeometry(.215, .014, 8, 36), std(0x9aa0a6, .4, .7), -4.6, 3.75, z); r.castShadow = false; } for (let z = zb + 1; z < ROOM.front; z += 1.9) { box(.5, .3, .03, M.steel, -4.2, 3.75, z).castShadow = false; box(.26, .16, .012, M.dark, -4.36, 3.6, z + .4).castShadow = false; }
  // 黑板條上的字：有氧、伸展課表；海報；滅火器；插座
  const board = (w, h, x, y, z, turn, draw, res = 512) => { const m = put(new THREE.PlaneGeometry(w, h), new THREE.MeshStandardMaterial({ map: tex(res, Math.round(res * h / w), draw), roughness: .8 }), x, y, z, gym, false); m.rotation.y = turn; return m; };
  const frame = (w, h, x, y, z) => { for (const [a, b, dx, dy] of [[w + .06, .03, 0, h / 2 + .015], [w + .06, .03, 0, -h / 2 - .015], [.03, h, w / 2 + .015, 0], [.03, h, -w / 2 - .015, 0]]) box(a, b, .03, M.wood, x + dx, y + dy, z); };
  board(.74, 1.02, -1.75, 2.3, zb + .03, 0, (g, w, h) => { g.fillStyle = '#23302e'; g.fillRect(0, 0, w, h); g.fillStyle = '#f4efe2'; g.font = '600 58px "PingFang TC"'; g.textAlign = 'center'; g.fillText('今日課表', w / 2, 86); g.font = '400 36px "PingFang TC"'; g.textAlign = 'left'; ['07:00  晨間瑜伽', '09:30  核心訓練', '12:15  午間伸展', '17:30  壺鈴', '19:00  流動瑜伽', '20:30  放鬆修復'].forEach((x, i) => { g.fillStyle = i === 4 ? '#ffd166' : '#e8e4d8'; g.fillText(x, 60, 190 + i * 78); g.fillStyle = 'rgba(255,255,255,.18)'; g.fillRect(56, 210 + i * 78, w - 112, 2); }); }); frame(.74, 1.02, -1.75, 2.3, zb + .03);
  board(.7, 1.0, 1.72, 2.12, zb + .06, 0, (g, w, h) => { const k = g.createLinearGradient(0, 0, 0, h); k.addColorStop(0, '#e9b48c'); k.addColorStop(1, '#8c4a52'); g.fillStyle = k; g.fillRect(0, 0, w, h); g.fillStyle = '#f8e4c8'; g.beginPath(); g.arc(w / 2, 270, 150, 0, 7); g.fill(); g.fillStyle = '#43243a'; g.beginPath(); g.arc(w / 2, 250, 40, 0, 7); g.fill(); g.lineCap = 'round'; g.strokeStyle = '#43243a'; g.lineWidth = 46; g.beginPath(); g.moveTo(w / 2, 310); g.lineTo(w / 2, 430); g.stroke(); g.lineWidth = 28; g.beginPath(); g.moveTo(w / 2, 320); g.lineTo(w / 2 - 90, 250); g.lineTo(w / 2, 130); g.lineTo(w / 2 + 90, 250); g.lineTo(w / 2, 320); g.stroke(); g.beginPath(); g.moveTo(w / 2 - 150, 490); g.quadraticCurveTo(w / 2, 420, w / 2 + 150, 490); g.quadraticCurveTo(w / 2, 520, w / 2 - 150, 490); g.stroke(); g.fillStyle = '#fff'; g.font = '700 70px "PingFang TC"'; g.textAlign = 'center'; g.fillText('呼吸．伸展', w / 2, h - 80); }); frame(.7, 1.0, 1.72, 2.12, zb + .06);
  rod(.075, .42, M.red, -2.05, .62, zb + .16); rod(.03, .1, M.steel, -2.05, .87, zb + .16); box(.11, .03, .05, M.steel, -2.05, .93, zb + .18); for (const x of [-1.3, 2.3, 4.2]) { box(.12, .08, .012, M.white, x, .32, zb + .056); }
  // 肋木：後牆左、右各一面；彈力帶、跳繩掛在上面
  for (const x of [-5.5, 3.05]) { for (const dx of [-.45, .45]) box(.05, 2.5, .16, M.wood, x + dx, 1.25, zb + .16); for (let y = .2; y < 2.45; y += .17) rod(.018, .88, std(0xd2aa74, .5), x, y, zb + .2, 'x'); [0xc2413b, 0x3b6fc2, 0xe0a526].forEach((c, i) => { const t = put(new THREE.TorusGeometry(.2, .012, 8, 40), std(c, .6), x - .25 + i * .24, 1.95 - .2, zb + .23); t.scale.set(.35, 1.2, 1); }); }
  // 沙袋、戰繩、泡棉滾筒、瑜伽磚、毛巾架、水壺
  { const g = group(4.95, -1.0); rod(.17, 1.05, M.pad, 0, 1.3, 0, 'y', g); for (const y of [.79, 1.3, 1.8]) rod(.173, .05, M.red, 0, y, 0, 'y', g); for (let i = 0; i < 4; i++) { const a = i * 1.571, c = rod(.006, 2.5, M.chrome, Math.cos(a) * .07, 3.05, Math.sin(a) * .07, 'y', g); c.rotation.set(Math.sin(a) * .05, 0, -Math.cos(a) * -.05); } }
  { const pts = []; for (let i = 0; i < 60; i++) pts.push(new THREE.Vector3(-5.6 + .55 * Math.cos(i * .62) * (1 - i / 130), .035 + .05 * Math.floor(i / 10.1), .6 + 1.2 + .55 * Math.sin(i * .62) * (1 - i / 130))); put(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 400, .028, 8), std(0x2a2622, .95), 0, 0, 0); }
  { const g = group(-1.15, zb + .42); box(1.0, .035, .34, M.wood, 0, .5, 0, g); box(1.0, .035, .34, M.wood, 0, .1, 0, g); for (const x of [-.48, .48]) box(.035, .62, .34, M.wood, x, .31, 0, g); [[0x5a7fb8], [0xd77a6a], [0x6fa88c], [0xe2c15c]].forEach(([c], i) => box(.2, .09, .13, std(c, .9), -.34 + (i % 2) * .23, .17 + .09 * Math.floor(i / 2), 0, g, .012)); [0x4a4f8f, 0x2f8a86, 0x9a4f7c].forEach((c, i) => { const r = rod(.07, .33, std(c, .85), .06 + i * .15, .19, 0, 'z', g); }); [[0xf3efe6], [0xd8c6b0], [0x9fb8b0]].forEach(([c], i) => box(.3, .055, .24, std(c, 1), -.28, .548 + i * .057, 0, g, .02)); [[.1, 0x3b8fc2], [.22, 0xd9534f], [.34, 0x4d4f55]].forEach(([x, c]) => { rod(.033, .2, std(c, .3, .1), x, .62, 0, 'y', g); rod(.022, .05, M.dark, x, .745, 0, 'y', g); }); }
  // 跑步機：右後；飲水機、置物櫃：左前牆邊
  { const g = group(4.2, zb + 1.15, .0); box(.8, .16, 1.75, M.steel, 0, .12, .2, g, .03); box(.56, .02, 1.6, M.rubber, 0, .21, .22, g); for (const x of [-.36, .36]) { box(.05, 1.15, .07, M.steel, x, .78, -.5, g); box(.045, .045, .7, M.rubber, x, 1.05, -.2, g, .02); } box(.78, .28, .06, M.dark, 0, 1.36, -.5, g, .02); const sc = put(new THREE.PlaneGeometry(.4, .2), new THREE.MeshBasicMaterial({ map: tex(256, 128, (q, w, h) => { q.fillStyle = '#06151d'; q.fillRect(0, 0, w, h); q.fillStyle = '#4fd0ff'; q.font = '700 46px Arial'; q.fillText('5.2 km', 22, 58); q.fillStyle = '#9df07a'; q.fillRect(22, 80, 160, 14); }) }), 0, 1.37, -.465, g, false); }
  { const g = group(-ROOM.x + .3, 1.2, Math.PI / 2); for (let i = 0; i < 6; i++) { box(.38, 1.8, .45, std([0x2f6f72, 0x35797c][i % 2], .5, .2), -1 + i * .4, .95, 0, g, .01); for (let k = 0; k < 4; k++) box(.2, .012, .01, M.dark, -1 + i * .4, 1.6 + k * .05, .228, g); rod(.016, .03, M.chrome, -.87 + i * .4, 1, .24, 'z', g); } }
  
  // 鏡子：右牆，真的照得到
  { const m = new Reflector(new THREE.PlaneGeometry(4.3, 2.1), { textureWidth: 1024, textureHeight: 512, color: 0xb8c2c6 }); m.position.set(ROOM.x - .045, 1.35, -.4); m.rotation.y = -Math.PI / 2; gym.add(m); }
  // 掃描的東西：吊扇、工業燈、垃圾桶、音響、植物
  scatter(gym, 'ceiling_fan', [[0, ROOM.top - .75, -2.6]], { height: .7, shadow: false }); scatter(gym, 'hanging_industrial_lamp', [[-1.2, 3.0, -4.1], [1.2, 3.0, -4.1], [-3.6, 3.0, -4.1], [3.6, 3.0, -4.1]], { height: 1.3, shadow: false });
  place(gym, 'metal_trash_can', 2.35, 0, zb + .4, { height: .7 }); place(gym, 'boombox', -1.15, .0, zb + .4, { height: .24 }).forEach((m) => m.position.set(0, .715, 0));
  place(gym, 'potted_plant_01', -2.75, 0, zb + 1.2, { height: 1.2 }); place(gym, 'potted_plant_04', 5.75, 0, zb + .5, { height: .6 }); place(gym, 'potted_plant_02', -5.9, 0, -.9, { height: 1.1 }); place(gym, 'calathea_orbifolia_01', 2.45, 0, zb + .95, { height: .8, pick: 0 });
  // 窗光照在地上的格子
  for (const x of [-3.5, 0, 3.5]) { const s = put(new THREE.PlaneGeometry(2.1, 1.9), new THREE.MeshBasicMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, map: tex(256, 256, (g, w, h) => { g.fillStyle = '#000'; g.fillRect(0, 0, w, h); g.filter = 'blur(7px)'; g.fillStyle = '#2c2820'; for (const a of [18, 134]) for (const [b, c] of [[18, 80], [110, 126]]) g.fillRect(a, b, 104, c); }) }), x + .5, .004, zb + 2.4, gym, false); s.rotation.x = -Math.PI / 2; s.receiveShadow = false; }

  // ---- 光：天花板的燈、窗光、四周的反射
  const pm = new THREE.PMREMGenerator(renderer); scene.environment = pm.fromScene(new RoomEnvironment(), 0.04).texture; scene.environmentIntensity = 0.45;
  scene.add(new THREE.HemisphereLight(0xfdf8ee, 0x5a5048, 1.1)); scene.background = new THREE.Color(0x3a3d41);
  for (const x of [-3.5, 0, 3.5]) { const w = new THREE.PointLight(0xd8ebff, 5, 5, 1.6); w.position.set(x, 2.5, ROOM.back + 0.7); scene.add(w); }
  return gym;
}
