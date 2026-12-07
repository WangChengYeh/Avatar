// 一間用程式建的 3D 健身房（單位：公尺；原點是人站的位置，後牆在 -z）。每一樣東西都是立體的，相機怎麼走都是直的。
// 人，2026-12-08，看全景照貼出來的健身房：「後面的設備是傾斜的，要3D 建模，才不會怪怪」
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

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

export function buildGym(scene, renderer) {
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
  const floor = put(new THREE.PlaneGeometry(2 * ROOM.x, L), new THREE.MeshStandardMaterial({ map: speck, roughness: 0.82 }), 0, 0, mid, gym, false); floor.rotation.x = -Math.PI / 2;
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
  const deck = put(new THREE.PlaneGeometry(4.8, 3.4), new THREE.MeshStandardMaterial({ map: planks, roughness: 0.5 }), 0, 0.002, 0, gym, false); deck.rotation.x = -Math.PI / 2;
  for (const [w, d, x, z] of [[4.92, 0.06, 0, 1.73], [4.92, 0.06, 0, -1.73], [0.06, 3.4, 2.43, 0], [0.06, 3.4, -2.43, 0]]) box(w, 0.006, d, M.dark, x, 0.003, z);

  // ---- 牆、天花板
  const plaster = (a, b) => tex(512, 512, (g, w, h) => { g.fillStyle = a; g.fillRect(0, 0, w, h); for (let i = 0; i < 900; i++) { g.globalAlpha = 0.05; g.fillStyle = b; const s = 8 + 50 * rnd(); g.beginPath(); g.ellipse(rnd() * w, rnd() * h, s, s * 0.6, rnd() * 3, 0, 7); g.fill(); } g.globalAlpha = 1; }, 3, 1);
  const brick = tex(512, 512, (g, w, h) => {
    g.fillStyle = '#b9b1a6'; g.fillRect(0, 0, w, h); const rows = 16, bw = w / 6, bh = h / rows;
    for (let r = 0; r < rows; r++) for (let c = -1; c < 7; c++) { const k = rnd(); g.fillStyle = `hsl(${30 + 6 * k}, ${12 + 8 * k}%, ${76 + 8 * k}%)`; g.fillRect((c + (r % 2) / 2) * bw + 2, r * bh + 2, bw - 4, bh - 4); }
  }, 8, 3.2);
  const wall = (w, h, mat, x, y, z, turn) => { const m = put(new THREE.PlaneGeometry(w, h), mat, x, y, z, gym, false); m.rotation.y = turn; return m; };
  wall(2 * ROOM.x, ROOM.top, new THREE.MeshStandardMaterial({ map: plaster('#cfcac1', '#8f887d'), roughness: 0.95 }), 0, ROOM.top / 2, ROOM.back, 0);
  wall(L, ROOM.top, new THREE.MeshStandardMaterial({ map: brick, roughness: 0.95 }), -ROOM.x, ROOM.top / 2, mid, Math.PI / 2);
  wall(L, ROOM.top, new THREE.MeshStandardMaterial({ map: plaster('#c8c5be', '#938c82'), roughness: 0.95 }), ROOM.x, ROOM.top / 2, mid, -Math.PI / 2);
  wall(2 * ROOM.x, ROOM.top, new THREE.MeshStandardMaterial({ map: brick, roughness: 0.95 }), 0, ROOM.top / 2, ROOM.front, Math.PI);
  box(2 * ROOM.x, 0.95, 0.02, M.teal, 0, 0.475, ROOM.back + 0.01); box(2 * ROOM.x, 0.04, 0.03, M.white, 0, 0.97, ROOM.back + 0.015);
  const ceil = put(new THREE.PlaneGeometry(2 * ROOM.x, L), std(0x3a3d41, 0.95), 0, ROOM.top, mid, gym, false); ceil.rotation.x = Math.PI / 2;
  for (let z = ROOM.back + 1.2; z < ROOM.front; z += 2.2) { box(2 * ROOM.x, 0.22, 0.14, M.steel, 0, ROOM.top - 0.13, z).castShadow = false; }
  const glow = new THREE.MeshBasicMaterial({ color: 0xfff6e6 });
  for (const x of [-2.6, 2.6]) for (let z = ROOM.back + 1.4; z < ROOM.front - 1; z += 2.2) {           // 吊燈
    box(0.3, 0.07, 1.5, M.white, x, 3.62, z).castShadow = false; const l = put(new THREE.PlaneGeometry(0.24, 1.44), glow, x, 3.584, z, gym, false); l.rotation.x = Math.PI / 2;
    for (const dz of [-0.6, 0.6]) rod(0.006, ROOM.top - 3.65, M.steel, x, (ROOM.top + 3.65) / 2, z + dz).castShadow = false;
  }
  const duct = rod(0.21, L, M.chrome, -4.6, 3.75, mid, 'z'); duct.material = std(0x8d9399, 0.45, 0.6); duct.castShadow = false;

  // ---- 後牆：三扇窗，外面是天空和樹
  const view = new THREE.MeshBasicMaterial({ map: tex(512, 400, (g, w, h) => {
    const k = g.createLinearGradient(0, 0, 0, h); k.addColorStop(0, '#9fcaf0'); k.addColorStop(0.65, '#e6f1f7'); k.addColorStop(1, '#f5f3e6'); g.fillStyle = k; g.fillRect(0, 0, w, h);
    g.filter = 'blur(5px)'; for (let i = 0; i < 90; i++) { g.fillStyle = `hsl(${88 + 30 * rnd()}, 32%, ${42 + 22 * rnd()}%)`; g.beginPath(); g.arc(rnd() * w, h - rnd() * 95, 14 + 24 * rnd(), 0, 7); g.fill(); }
  }) });
  for (const x of [-3.5, 0, 3.5]) {
    const w = 2.3, h = 1.5, y = 2.4, z = ROOM.back; put(new THREE.PlaneGeometry(w, h), view, x, y, z + 0.012, gym, false);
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

  // ---- 光：天花板的燈、窗光、四周的反射
  const pm = new THREE.PMREMGenerator(renderer); scene.environment = pm.fromScene(new RoomEnvironment(), 0.04).texture; scene.environmentIntensity = 0.45;
  scene.add(new THREE.HemisphereLight(0xfdf8ee, 0x5a5048, 1.1)); scene.background = new THREE.Color(0x3a3d41);
  for (const x of [-3.5, 0, 3.5]) { const w = new THREE.PointLight(0xd8ebff, 5, 5, 1.6); w.position.set(x, 2.5, ROOM.back + 0.7); scene.add(w); }
  return gym;
}
