// 每支影片 30 秒、每秒 60 格、1920×1080（人 2026-12-08：「改成30 sec 可以放到YouTube」）。
// 頁面的時間表是 60 秒；cuts.json 寫要留哪幾段（秒），接起來就是影片。make_audio.py 用同一份剪聲音，兩邊永遠對得上
import { closeups, ramp } from './closeup.js';
export { closeUp } from './closeup.js';
export const PX = 1.5;                // 字照 1280×720 排，畫成 1920×1080
export async function clip(name, whole = 0) {
  if (!whole) await closeups(name);
           // whole：不剪，整支多少秒（跟練課、自己帶歌的 KTV）
  const segs = whole ? [[0, whole]] : (await (await fetch('cuts.json')).json())[name], seconds = Math.round(segs.reduce((s, [a, b]) => s + b - a, 0) * 100) / 100;
  const at = (s) => { for (const [a, b] of segs) { if (s < b - a) return a + s; s -= b - a; } return segs.at(-1)[1] - 1e-3; };
  return { fps: 60, seconds, at, now: 0,
    draw(f, s, ctx) { this.now = s; f(whole ? at(s) : ramp(at(s))); const k = segs[0][0] > 0 ? Math.max(0, 1 - s / .4) : 0; if (k > 0) { ctx.globalAlpha = 1; ctx.fillStyle = `rgba(0,0,0,${k})`; ctx.fillRect(0, 0, 1280, 720); } } };
}
