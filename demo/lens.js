// 鏡頭的景深：焦點在兩個人身上，後面越遠越模糊。深度用環境光遮蔽（GTAOPass）已經畫好的那一張，不多畫一次場景
import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js';
export function depthOfField(ao, camera, w, h, { most = 7 } = {}) {
  const p = new ShaderPass({ uniforms: { tDiffuse: { value: null }, tDepth: { value: null }, near: { value: .1 }, far: { value: 120 }, at: { value: 4 }, deep: { value: 1 }, px: { value: [1 / w, 1 / h] }, most: { value: most } },
    vertexShader: 'varying vec2 u; void main() { u = uv; gl_Position = vec4(position.xy, 0., 1.); }',
    fragmentShader: `varying vec2 u; uniform sampler2D tDiffuse, tDepth; uniform float near, far, at, deep, most; uniform vec2 px;
      float dist(vec2 q) { float z = texture2D(tDepth, q).x; return near * far / (far - z * (far - near)); }
      float blur(float d) { return smoothstep(at + deep, at + deep + 5., d); }
      void main() { float c = blur(dist(u)); vec4 sum = texture2D(tDiffuse, u); float k = 1.;
        if (c > .01) for (int i = 1; i < 33; i++) { float a = float(i) * 2.39996, r = sqrt(float(i) / 32.) * most * c; vec2 q = u + vec2(cos(a), sin(a)) * r * px; float s = blur(dist(q)); sum += texture2D(tDiffuse, q) * s; k += s; }      // 只收後面的：人的顏色不會暈到背景上
        gl_FragColor = sum / k; }` });
  p.focus = (d, wide) => { p.uniforms.tDepth.value = ao.normalRenderTarget.depthTexture; p.uniforms.near.value = camera.near; p.uniforms.far.value = camera.far; p.uniforms.at.value = d; p.uniforms.deep.value = .6 + .5 * wide; };
  return p; }
