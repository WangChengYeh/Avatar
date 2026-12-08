// 人物吃場景的燈：照片貼圖是不受光的材質，這裡換成受光的（燈、影子、輪廓光照到人）。各頁畫衣服、嘴的 onBeforeCompile 照樣跑。只在頁面，GLB 不動
import * as THREE from 'three';

// 頭的法線換成抹平過的（原本的有不到一公厘的凹凸，燈一照就變成皺紋），脖子以下漸漸回到自己的。和 body3d/steps/glb_lit.py 同一個算法
export function smoothHead(root, rounds = 80) {
  const meshes = []; root.traverse((o) => { if (o.isSkinnedMesh && !meshes.some((m) => m.geometry === o.geometry)) meshes.push(o); });
  const at = new Map(), X = [], ids = [], W0 = [];
  for (const o of meshes) { const P = o.geometry.attributes.position, id = new Uint32Array(P.count), head = o.material.name === 'Head';
    for (let i = 0; i < P.count; i++) { const k = `${Math.round(P.getX(i) * 1e5)},${Math.round(P.getY(i) * 1e5)},${Math.round(P.getZ(i) * 1e5)}`; let j = at.get(k); if (j === undefined) { j = at.size; at.set(k, j); X.push(P.getX(i), P.getY(i), P.getZ(i)); W0.push(0); } id[i] = j; if (head) W0[j] = 1; }
    ids.push(id); }
  if (!W0.some((w) => w)) return;
  const n = at.size, T = []; meshes.forEach((o, m) => { const ix = o.geometry.index, c = ix ? ix.count : ids[m].length; for (let i = 0; i < c; i++) T.push(ids[m][ix ? ix.getX(i) : i]); });
  const seen = new Set(), E = []; for (let t = 0; t < T.length; t += 3) for (let k = 0; k < 3; k++) { let a = T[t + k], b = T[t + (k + 1) % 3]; if (a === b) continue; if (a > b) [a, b] = [b, a]; const key = a * n + b; if (!seen.has(key)) { seen.add(key); E.push(a, b); } }
  const deg = new Float32Array(n); for (const a of E) deg[a]++;
  const average = (Y, d) => { const S = new Float64Array(Y.length); for (let e = 0; e < E.length; e += 2) { const a = E[e] * d, b = E[e + 1] * d; for (let k = 0; k < d; k++) { S[a + k] += Y[b + k]; S[b + k] += Y[a + k]; } } for (let i = 0; i < n; i++) if (deg[i]) for (let k = 0; k < d; k++) Y[i * d + k] = .5 * Y[i * d + k] + .5 * S[i * d + k] / deg[i]; };
  const w = Float64Array.from(W0); for (let r = 0; r < 30; r++) average(w, 1);
  const Z = Float64Array.from(X); for (let r = 0; r < rounds; r++) average(Z, 3);
  const N = new Float64Array(n * 3); for (let t = 0; t < T.length; t += 3) { const [a, b, c] = [T[t] * 3, T[t + 1] * 3, T[t + 2] * 3], u = [0, 1, 2].map((k) => Z[b + k] - Z[a + k]), v = [0, 1, 2].map((k) => Z[c + k] - Z[a + k]), f = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]; for (const q of [a, b, c]) for (let k = 0; k < 3; k++) N[q + k] += f[k]; }
  meshes.forEach((o, m) => { const A = o.geometry.attributes.normal, id = ids[m]; for (let i = 0; i < A.count; i++) { const j = id[i], s = w[j] * w[j] * (3 - 2 * w[j]); if (s < 1e-3) continue; const l = Math.hypot(N[j * 3], N[j * 3 + 1], N[j * 3 + 2]) || 1, v = [A.getX(i), A.getY(i), A.getZ(i)].map((c, k) => c * (1 - s) + N[j * 3 + k] / l * s), q = Math.hypot(...v) || 1; A.setXYZ(i, v[0] / q, v[1] / q, v[2] / q); } A.needsUpdate = true; });
}

// glow：自己亮多少（不管燈）；gain：燈照上去乘多少；face：臉吃幾成燈（全吃會顯老）；max：再亮就壓住；rim：輪廓光多強，left、right：畫面左邊、右邊輪廓光的顏色
export function litMaterial(m, { glow = .25, gain = 1.2, face = .6, max = 1.2, rim = .5, left = 0xffffff, right = 0xffffff } = {}) {
  const was = Object.hasOwn(m, 'onBeforeCompile') ? m.onBeforeCompile : null, key = Object.hasOwn(m, 'customProgramCacheKey') ? m.customProgramCacheKey() : '', f = (x) => x.toFixed(4), rgb = (h) => `vec3(${new THREE.Color(h).toArray().map(f).join(',')})`;
  const n = new THREE.MeshLambertMaterial({ name: m.name, map: m.map, color: m.color, side: m.side, transparent: m.transparent, alphaTest: m.alphaTest, toneMapped: m.toneMapped });
  n.onBeforeCompile = (s, r) => {
    was?.call(m, s, r);
    const swap = (src, a, b) => { if (!src.includes(a)) throw new Error('lit.js：材質裡找不到 ' + a); return src.replace(a, () => b); };
    s.vertexShader = 'varying vec3 vLit;\n' + swap(s.vertexShader, '#include <begin_vertex>', '#include <begin_vertex>\nvLit = position;');
    // 燈算在白色上：litE 是照到多少光。頁面的衣服從 diffuseColor／outgoingLight 算顏色（跟不受光時一樣），最後才乘上光
    s.fragmentShader = 'varying vec3 vLit;\n' + swap(s.fragmentShader, '#include <lights_lambert_fragment>', '#include <lights_lambert_fragment>\nmaterial.diffuseColor = vec3(1.);');
    s.fragmentShader = swap(s.fragmentShader, '#include <aomap_fragment>', '#include <aomap_fragment>\nvec3 litE = reflectedLight.directDiffuse + reflectedLight.indirectDiffuse; reflectedLight.directDiffuse = diffuseColor.rgb; reflectedLight.indirectDiffuse = vec3(0.);');
    s.fragmentShader = swap(s.fragmentShader, '#include <opaque_fragment>', `{ vec3 x = ${f(glow)} + ${f(gain)} * litE; float top = max(x.r, max(x.g, x.b)); if (top > .85) x *= (.85 + (${f(max)} - .85) * (1. - exp(-(top - .85) / (${f(max)} - .85)))) / top;
        float on = smoothstep(1.37, 1.42, vLit.y) * smoothstep(-.03, .02, vLit.z) * smoothstep(.12, .10, abs(vLit.x)); x = mix(x, mix(vec3(1.), x / max(dot(x, vec3(.333)), .01), .5) * mix(1., dot(x, vec3(.333)), .4), on * ${f(1 - face)});
        outgoingLight *= x; vec3 no = normalize(vNormal); no *= sign(dot(no, vViewPosition)); float edge = pow(1. - clamp(dot(no, normalize(vViewPosition)), 0., 1.), 2.6) * smoothstep(-.6, .4, no.y); outgoingLight += edge * ${f(rim)} * mix(${rgb(left)}, ${rgb(right)}, smoothstep(-.3, .3, no.x)) * (.05 + .8 * outgoingLight) * (1. - .5 * on); }
      #include <opaque_fragment>`);
  };
  n.customProgramCacheKey = () => ['lit', key, glow, gain, face, max, rim, left, right, was ? was.toString().length : 0].join('|'); return n;
}

// 一個人整個換：root 是 GLB 的場景，各頁的衣服要先換好
export function lightUp(root, o = {}) {
  const p = new URLSearchParams(location.search); if (p.get('lit') === '0') return; smoothHead(root); o = { ...o }; for (const k of ['glow', 'gain', 'face', 'max', 'rim']) if (p.get(k)) o[k] = +p.get(k);     // 調的時候：網址 ?gain=…
  root.traverse((x) => { if (x.isSkinnedMesh) { x.castShadow = x.receiveShadow = true; x.material = litMaterial(x.material, o); } });
}
