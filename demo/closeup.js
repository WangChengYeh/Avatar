// 局部慢動作特寫：closeups.json 寫哪幾秒、拍哪裡、多慢。鏡頭跟著骨頭走，換一個 avatar 不用改。做法：docs/Demo-Camera.md
import * as THREE from 'three';
const params = new URLSearchParams(location.search); let list = [], film = 0;
export async function closeups(name) { list = params.get('plain') === '1' ? [] : (await (await fetch('closeups.json')).json())[name] || []; }
// 時間表的秒數 → 動作做到第幾秒：at 這段放慢，到 until 追回來。總長不變，聲音不用改
export function ramp(t) {
  film = t;
  for (const { at: [a, b], slow: k = 1, until: e = b } of list) if (k < 1 && t > a && t < e) return t < b ? a + (t - a) * k : a + (b - a) * k + (t - b) * (e - a - (b - a) * k) / (e - b);
  return t;
}
// 這一刻有特寫就把相機搬過去，回傳 true。roots：一個 avatar（Object3D 或骨頭的表），或 { A, B } 兩個；base：角度從幾度算起
const bone = (r, n) => r.getObjectByName ? r.getObjectByName(n) : r[n], p = new THREE.Vector3(), q = new THREE.Vector3();
export function closeUp(camera, roots, base = 0) {
  const c = list.find(({ at: [a, b] }) => film >= a && film < b); if (!c) return false;
  const r = roots.A && roots.B ? roots[c.who || 'A'] : roots; p.set(0, 0, 0); let n = 0;
  for (const name of c.on) { const o = bone(r, name); if (o) { o.updateWorldMatrix(true, false); p.add(q.setFromMatrixPosition(o.matrixWorld)); n++; } }
  if (!n) return false;
  p.multiplyScalar(1 / n); p.y += c.lift || 0; const u = (film - c.at[0]) / (c.at[1] - c.at[0]), to = c.to || c.from, [az, up, far] = c.from.map((x, i) => x + (to[i] - x) * u), a = (az + base) * Math.PI / 180;
  camera.position.set(p.x + far * Math.sin(a), Math.max(.12, p.y + up), p.z + far * Math.cos(a)); camera.fov = c.fov || 28; camera.near = Math.min(camera.near, .05); camera.updateProjectionMatrix(); camera.lookAt(p); camera.updateMatrixWorld(true); return true;
}
// ?frames=12,90：只畫這幾格（closeup_sheet.py 檢查鏡頭用）
if (params.get('frames')) { const wait = setInterval(() => { if (!window.__ready) return; clearInterval(wait); const run = params.get('run'); for (const i of params.get('frames').split(',').map(Number)) window.__sync(i, i + 1, run); fetch('/done?run=' + encodeURIComponent(run), { method: 'POST' }); }, 200); }
