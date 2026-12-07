// 唱歌的嘴（KTV、冰雪）和歌：lines = [{ t0, t1, text, notes: [{ at, dur, ch, v }] }]，v 是母音
import * as THREE from 'three';
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), smooth = (a, b, x) => { const u = clamp((x - a) / (b - a)); return u * u * (3 - 2 * u); };
// 嘴：下唇和下巴往下，中間露出嘴裡。只在頁面的材質裡，GLB 沒有改。x、y 是站好時上排牙齒下緣的中間，hw 嘴半寬，up 嘴角高多少（公尺，量自每個 avatar 的成品）
const WHO = new URLSearchParams(location.search).get('avatar') || 'gemini'; export const MOUTH = { chatgpt: { x: .0018, y: 1.4312, hw: .0318, up: .0122 }, gemini: { x: .0014, y: 1.4412, hw: .030, up: .0085 } }[WHO] || { x: .0016, y: 1.436, hw: .031, up: .01 };
export const mu = { mo: { value: 0 }, mr: { value: 0 }, mp: { value: new THREE.Vector4(MOUTH.x, MOUTH.y, MOUTH.hw, MOUTH.up) } };
export function mouthed(m) { const was = Object.hasOwn(m, 'onBeforeCompile') ? m.onBeforeCompile : null;
  m.onBeforeCompile = (s) => { was?.(s); Object.assign(s.uniforms, mu);
    s.vertexShader = 'uniform float mo, mr; uniform vec4 mp; varying vec3 vMo;\n' + s.vertexShader.replace('#include <begin_vertex>', `#include <begin_vertex>
      { float dx = position.x - mp.x, xn = dx / mp.z, b = mp.y + mp.w * xn * xn - position.y; float lip = pow(max(0., 1. - xn * xn), .75);
        float k = smoothstep(-.0004, .0004, b) * mix(lip, exp(-dx * dx / .0032), smoothstep(.002, .032, b)) * (1. - smoothstep(.05, .10, b)) * smoothstep(.02, .06, position.z);
        transformed.y -= mo * k; transformed.z -= mo * k * .25; vMo = transformed;
        float q = mr * exp(-(dx * dx + b * b) / .0011) * smoothstep(.04, .07, position.z); transformed.x -= dx * q * .34; transformed.z += q * .004; }`);
    s.fragmentShader = 'uniform float mo; uniform vec4 mp; varying vec3 vMo;\n' + s.fragmentShader.replace('#include <opaque_fragment>', `#include <opaque_fragment>
      { float xn = (vMo.x - mp.x) / mp.z; if (abs(xn) < 1. && vMo.z > .05 && mo > .0004) { float top = mp.y + mp.w * xn * xn, h = mo * pow(1. - xn * xn, .75), u = (top - vMo.y) / max(h, 1e-4);
        float in_ = smoothstep(-.0003, .0005, top - vMo.y) * smoothstep(-.0003, .0005, vMo.y - top + h);
        vec3 c = mix(vec3(.055, .008, .010), vec3(.36, .085, .085), smoothstep(.45, 1.05, u) * (1. - .7 * xn * xn) * smoothstep(.003, .010, mo)); gl_FragColor.rgb = mix(gl_FragColor.rgb, c, in_); } }`); };
  return m;
}
const VOWEL = { a: [.0135, 0], e: [.0085, 0], i: [.0042, -.25], o: [.0095, .75], u: [.0058, 1] };
export function mouthAt(lines, t) { let o = 0, r = 0; for (const l of lines) { if (t < l.t0 - .3 || t > l.t1 + .3) continue; for (const n of l.notes) { const k = smooth(n.at - .06, n.at + .10, t) * smooth(n.at + n.dur + .03, n.at + n.dur - Math.min(.13, n.dur * .4), t); if (k > 0) { const [a, b] = VOWEL[n.v] || VOWEL.a; o = Math.max(o, a * k * (1 + .05 * Math.sin(t * 33) * smooth(n.at + .35, n.at + .7, t))); r += b * k; } } } return [o, clamp(r, -.3, 1)]; }
export const line = (notes) => ({ notes, t0: notes[0].at, t1: notes.at(-1).at + notes.at(-1).dur, text: notes.map((n) => n.ch).join('') });
export const songLines = (s) => { const beat = 60 / s.bpm; return s.lines.map((l) => { let b = l.start; return line(l.notes.map(([ch, tune, v]) => { const d = tune.reduce((a, x) => a + x[1], 0), n = { ch, at: b * beat, dur: d * beat, v }; b += d; return n; })); }); };
