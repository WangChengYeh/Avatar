# Avatar

**輸入一張美美的圖片，輸出很像、也美美的 3D 人物（GLB）**：有骨架（52 根骨頭，含手指）、有 4K 貼圖，可以放進 three.js 擺姿勢、做動作。

中間的事由 AI 做：畫 33 張環繞照片、建模、檢查、修。**四道關卡都過不等於完成，人看過說可以才算。**

現在做到哪裡看[交接清單](docs/Handoff.md)，每一版發行的分數看[發行版的品質分數](docs/Release-Quality.md#已經發的)。

## 怎麼做出來的

```
一張她的圖片
   ↓  階段 1.1–1.3：AI 畫正面、背面、左右側面，模型（身體、頭髮、衣服）照它們調，兩邊一起鎖住
鎖住的模型
   ↓  階段 1.4–1.7：照模型畫其他角度和 8 張頭部放大圖，共 33 張；放大圖畫完，模型的頭再微調一次
33 張照片     → 第 1 關 照片檢查
   ↓  階段 2 重建：相機、外形、頭和臉
   |             → 第 2 關 烘焙前檢查
   ↓  階段 3 模型：貼圖、骨架、GLB
   |             → 第 3 關 GLB 驗證
   ↓  階段 4 驗收：成品和照片比，擺九個瑜伽姿勢看有沒有破圖
   |             → 第 4 關 最終驗收
GLB → Claude 看成品、寫評價、發行 → 人看
```

檢查的門檻有三級，從鬆到嚴：係數 4、2、1。每過一級，Claude 都看一次成品，再決定往下走，還是先修程式。門檻都在 `body3d/checks.json`。

## 誰做什麼

| 誰 | 做什麼 |
| --- | --- |
| 人 | 給一張圖片，看成品，說可以或不可以 |
| Claude | 維護這個 repo（程式和做法），複核照片和模型，看成品，發行 |
| ChatGPT、Gemini | 執行者，各做一個人物：畫照片、跑程式、回報 |

程式在 GitHub，照片和成品在雲端硬碟。**這個 repo 是公開的：人物照片、GLB、雲端硬碟的連結都不放進來。** 細節見[專案迴圈](docs/Project-Loop.md)和[三方怎麼說話](docs/Communication.md)。

## 快速開始

### 從一張圖片開始（完整的流程）

需要 Claude、會畫圖的執行者和雲端硬碟，照 [AI agent 建置說明書](docs/Agent-Setup.md)做。

### 已經有 33 張照片，只要建模

需要 [uv](https://docs.astral.sh/uv/)、Python 3.14、Blender 4.2 以上。在 repo 根目錄執行：

```sh
uv sync --python 3.14
uv run python body3d/run_all.py ./photos ./output --name body --model ./model_lock.json
```

- `./photos`：33 張 1024 × 1024 的 `.jpg`（2048 × 2048 也收），檔名和角度見[輸入照片](docs/Workflow-and-Validation.md#輸入照片)。
- `--model`：這個人物鎖住的模型。沒有的話拿掉這個參數，程式會用預設的身材，成品會比較不像。
- Blender 裝在別的地方時，加 `--blender /path/to/blender`。
- 建身體用的 MakeHuman 擴充（MPFB），Blender 裡沒有的話程式會自己裝；裝不了就停下來，說明怎麼手動裝。

## 輸出

以 `--name body` 為例，都在 `./output/`：

| 檔案 | 是什麼 |
| --- | --- |
| `body_rigged.glb` | 成品，不受光：照片裡已經有光影，一般用這個 |
| `body_rigged_lit.glb` | 成品，受場景的光影響 |
| `client/index.html` | 結果頁，**先看這個**：進度、各階段的圖、沒過的項目 |
| `arms_down.jpg`、`poses.jpg` | 手放下來、擺瑜伽姿勢的樣子 |
| `gates.json`、`fit_report.json` | 四道關卡的結果、成品和照片差多少 |
| `deliver/` | 每個階段一包 zip；檔名有 `_FAIL` 的不能交付 |
| `run_all.log` | 完整的紀錄 |
| `work/` | 中間檔，重跑某一步時用 |

有關卡沒過，程式就停在那裡，做好的部分一樣打包。想先看到成品，加 `--force`（只供診斷，不能交付）。

## 常用指令

```sh
# 只檢查照片
uv run python body3d/check_turnaround.py ./photos --out report.png

# 從某一步重跑，例如重新上色
uv run python body3d/run_all.py ./photos ./output --name body --model ./model_lock.json --from bake

# 單獨驗證一個 GLB
uv run python body3d/verify_glb.py ./output/body_rigged.glb --expect-unlit

# 測試：改哪裡跑哪幾個；全部跑完約 70 分鐘
uv run python -m pytest -q tests/test_steps.py
```

## 成品有毛病時

1. **先分是照片畫的，還是程式造成的**：把成品和同一個角度的照片並排看。
2. **程式造成的**：照片不動，改程式、重跑，再和修正前並排看。
3. **照片畫的**：只重畫那幾張，從頭畫，不拿上次畫錯的去改。
4. **兩個執行者卡在同一種問題**：是程式或做法錯了，不叫他們重畫。

一項一項怎麼查見[診斷樹](docs/Diagnosis-Tree.md)，道理見 [Loop engineering 的理論基礎](docs/Loop-Engineering-Theory.md)。

## 文件

| 想知道 | 看這裡 |
| --- | --- |
| 現在的狀態、還沒做完的事 | [交接清單](docs/Handoff.md) |
| 檔案在哪裡 | [重要檔案清單](docs/File-List.md) |
| 照片怎麼畫、怎麼重建、怎麼驗收 | [流程與驗收](docs/Workflow-and-Validation.md) |
| 四個階段、四道關卡、交付條件 | [SOP](docs/SOP.md) |
| 每一條檢查和門檻 | [檢查清單](docs/Checks.md) |
| 怎樣算驗收通過 | [驗收標準](docs/Acceptance.md) |
| 模型哪裡不對、怎麼調 | [怎麼調模型](docs/Model-Tuning.md) |
| 執行者怎麼做 | [執行者 runbook](docs/Agent-Runbook.md) |
| 發行版怎麼打分數 | [發行版的品質分數](docs/Release-Quality.md) |
| 瑜伽、體操、格鬥、摔角、KTV 等 9 個 3D demo | [demo](demo/README.md) |
| 每個難題怎麼解（13 篇技術報告） | <https://wangchengyeh.github.io/Avatar/> |
| 每一版改了什麼 | [CHANGELOG](CHANGELOG.md) |
