// 格鬥的表情：嘴閉起來、嘴角放平、眉頭壓低、眼睛瞇；挨打時眼睛閉緊、嘴張開。只在頁面的材質裡動頂點，GLB 沒有改
// 每個 avatar 站好時量的位置（公尺）：嘴（x、上排牙齒下緣 y、半寬 hw、嘴角高 up、牙齒露多高 teeth）、眼睛（離中間 ex、高 ey）、眉毛高 by
import * as THREE from 'three';
export const FACES = {
  gemini: { x: .0014, y: 1.4412, hw: .030, up: .0085, teeth: .0066, ex: .0335, ey: 1.5110, by: 1.5305 },
  chatgpt: { x: .0018, y: 1.4226, hw: .0318, up: .0118, teeth: .0085, ex: .0350, ey: 1.4990, by: 1.5185 },
};
export function faceUniforms(f) { return { fM: { value: new THREE.Vector4(f.x, f.y, f.hw, f.up) }, fE: { value: new THREE.Vector4(f.ex, f.ey, f.by, f.teeth) }, stern: { value: 1 }, pain: { value: 0 } }; }
export function faced(s, u) {                                  // s 是 onBeforeCompile 的 shader
  Object.assign(s.uniforms, u);
  s.vertexShader = 'uniform vec4 fM, fE; uniform float stern, pain; varying float vTeeth;\n' + s.vertexShader.replace('#include <begin_vertex>', `#include <begin_vertex>
    vTeeth = 0.; if (position.z > .02 && position.y > 1.39) { float front = smoothstep(.02, .05, position.z), dx = position.x - fM.x, xn = dx / fM.z, edge = fM.y + fM.w * xn * xn, b = edge - position.y, e = clamp(1. - xn * xn, 0., 1.), T = fE.w * e, ax = abs(dx);
      float lift = clamp((b + T) / max(T, 1e-4), 0., 1.) * T * 1.02 * exp(-max(b, 0.) * max(b, 0.) / .0011);       // 下唇往上貼住上唇，牙齒收起來
      vTeeth = e * smoothstep(-.0004, .0006, b + T) * smoothstep(-.0004, .0006, -b);
      float bx = min(xn * xn, 1.) * exp(-pow(max(abs(xn) - 1., 0.) / .45, 2.)), bend = bx * exp(-pow((position.y - edge) / .016, 2.)), cy = fM.y + fM.w, c = exp(-((ax - fM.z) * (ax - fM.z) + (position.y - cy) * (position.y - cy)) / .00032);      // 嘴角
      transformed.y += front * stern * ((1. - pain) * lift - bend * fM.w * .62);      // 嘴角放平
       transformed.x -= front * stern * sign(dx) * c * .0022;
      transformed.y -= front * pain * .006 * e * smoothstep(-.0004, .0006, b) * exp(-max(b, 0.) * max(b, 0.) / .002);
      float brow = exp(-(position.y - fE.z) * (position.y - fE.z) / .00022), in_ = exp(-(ax - .016) * (ax - .016) / .00025), outB = exp(-(ax - .048) * (ax - .048) / .0003);      // 眉頭往下往中間，眉尾往上
      transformed.y += front * brow * stern * (outB * .0015 - in_ * .0038); transformed.x -= front * brow * stern * in_ * sign(dx) * .0020;
      float ew = exp(-(ax - fE.x) * (ax - fE.x) / .00035) * exp(-pow((position.y - fE.y) / .0105, 4.)); transformed.y -= front * ew * (position.y - fE.y) * clamp(.14 * stern + .72 * pain, 0., .85); }`);
  s.fragmentShader = 'uniform float stern, pain; varying float vTeeth;\n' + s.fragmentShader.replace('#include <color_fragment>', `#include <color_fragment>
    diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.30, .085, .085), clamp(vTeeth, 0., 1.) * stern * (1. - .6 * pain));`)
    .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\ntotalEmissiveRadiance *= 1. - clamp(vTeeth, 0., 1.) * stern * (1. - .6 * pain);'); }
