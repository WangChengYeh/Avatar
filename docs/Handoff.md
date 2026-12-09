# 交接清單（Handoff）

[返回 README](../README.md) · [重要檔案清單](File-List.md) · [專案迴圈](Project-Loop.md)

**每個新的 Claude session 開工前先讀這一頁。** 這裡只有現在的狀態和還沒做完的事。做事的規矩在 [CLAUDE.md](../CLAUDE.md)，做過什麼、每一版的數字在 [CHANGELOG](../CHANGELOG.md)。

- 做完一項就刪掉；沒做完就寫做到哪裡、在哪個檔。
- 新發現、這次沒做的加進來。改這一頁走 PR。

最後更新：2026-12-09。筆記整理：2026-12-07（每天一次，`CLAUDE.md` 第 1 節；12-08、12-09 的在 PR 527，等人說可以）。

## 現在的狀態

環境是 uv 加 Python 3.14；程式的版本看 `python body3d/run_all.py --version`。**avatar_001 在 `avatar_001` 分支，avatar_002 在 `main`**（[一個 avatar 一個環境](Agent-Runbook.md#一個-avatar-一個環境)）。

| avatar | 版本 | 在做什麼 | 最新的發行版 |
| --- | --- | --- | --- |
| ChatGPT avatar_001 | v184，係數 1，四關 0 FAIL | 修頭（不重畫照片）；等它用 2.67.17 重跑，確認 Yoga2 匯得進去。人說先不發行 | Release 1.6 |
| Gemini avatar_001 | v203，係數 1 | 照新的耳朵和下巴重畫 6 張頭部放大圖，畫好 3 張；畫圖額度 2026-12-15 恢復 | Release 1.3 |
| ChatGPT avatar_002 | 還沒開始，`hold` | 等人給造型：成年的角色、不是照真人做的 | — |

人在控制台和對話裡的決定都在控制台（Claude 的 artifact「Avatar 控制台」）。「決定 N」是那一頁的編號。

## 下一步（照這個順序）

1. **ChatGPT avatar_001 修頭**：90° 眉尾 5.1 mm、45° 和 315° 的下半臉、嘴角、225° 的臉頰、60° 的睫毛。
2. **Gemini avatar_001 照新模型重畫**（決定 57 B）：6 張頭部放大圖畫好，Claude 複核、調頭，做下一個發行版。
   - 90° 頭頂多一條辮子：五張齊了複核時用 `heads_redo` 退回。
   - 新的照片要六張一起換：只換 45°、135° 試過，額角有污漬、耳朵變形、側臉的下巴差 7.5–11 mm。
   - 左耳的耳窩從正面看是深棕色，225° 耳朵多一圈：看重畫後的照片。
3. **示範影片**：格鬥和摔角挨打時還在笑；畫上去的眉毛太粗、左右顏色不同；說話唱歌時嘴邊一條黑線。

## 等人決定

- 被模型取代的程式要不要刪：衣服圖（`garment_pictures.py`）、從照片找衣服（`figure_garments.py`）、貼圖底圖（`Shape.pasted`）、外殼綠線的輪廓圖。現在只有沒有模型的人物會走到。
- 上色時用照片真正的相機角度（現在照檔名的角度）。
- 「光線跟著相機轉」現在只提醒，要不要改成不合格。
- 沒有單機的走法（沒有 Claude 和雲端硬碟的人跑不完）：要不要做。
- synth2 要不要放進公開 repo 的 `tests/data`。
- 已關閉的 issue #117、#130 裡有雲端硬碟資料夾的連結，人在 2026-12-04 選了先不處理。有效的做法是人把那幾個資料夾的「知道連結的人都能看」關掉。
- 雲端硬碟上兩份不再用的 `file_list.md` 要人刪（連結器沒有權限）。

## 還沒做的

| 項目 | 下一步 | 在哪裡 |
| --- | --- | --- |
| 本機的工具不在 repo | `lock_sync.py`（同步 `avatars/`）、頭髮和耳朵的配法。要給別的人物用先搬進來 | `~/Documents/Claude/tools/`、`runs/hairfit/`、`runs/facefit/` |
| 鎖模型的把關沒有接上程式 | `face_points.review_gaps` 寫好了，`next_step` 鎖模型時還不會要那張對照圖和 Claude 的 review | `body3d/face_points.py` |
| 英文和中文的話是兩份 | 改其中一份要記得改另一份（`USES_EN`、`FIX_WORDS`、`BASES_EN`、`MARKS_EN`） | `body3d/guides.py` |
| 工作區搬到另一台機器沒有寫進流程 | 要帶四個狀態檔、最新一版的照片和它的 `output/gates.json`；少了最後一個會叫人重畫 | `body3d/next_step.py` |
| 成品離鎖住的模型多遠沒有量 | 量貼合之後的距離，設上限 | `steps/mh_fit.py` |
| synth2 跑第 1 關有 2 個誤判 | 270° 剪影 6.3%（多在腳）、45° 頭部朝向估成 33° | `check_turnaround.py` |
| MPFB 自動安裝在 ChatGPT 的環境失敗過一次 | 再發生時看 `gates.json` 的 `mpfb_install` | `run_all.py` |
| 側面全身照的手臂沒有正對鏡頭 | 烘焙已避開；照片還沒有檢查 | `check_turnaround.py` |
| 雙腳的位置只提醒 | 累積幾組照片再決定要不要擋 | `check_turnaround.py` 的 `FOOT_*_WARN` |
| 外殼覆蓋把斜角的手臂算進去 | 手臂另外量，覆蓋率不算手臂 | `check_turnaround.py` 的 `all_view_hull` |
| `--force` 時頭部相機會對歪 | 只影響診斷用的重跑 | `headreg33.py`、`camera.py` |
| synth1 第 2 關右臉頰 1 個 WARN | 查肩頸在 315° 的遮擋 | `mh_fit.py` |
| 中間角度、擺姿勢後的貼圖沒有檢查 | 目前靠臉頰亮度、五官投影間接抓 | 第 3、4 關 |
| 兩腿內側暗線 | 還沒查 | `bake33.py` |
| `test_synthetic_end_to_end_needs_no_force` 沒過 | 合成假人跑到第 4 關 12 項 FAIL（頭部分區、側彎和後彎破圖）；2.67.17 之前就這樣，還沒查從哪一版開始 | `tests/test_run_all.py` |

理論上還開著的洞另外列在 [Loop-Engineering-Theory](Loop-Engineering-Theory.md#尚未符合本理論的地方)。

## 持續任務：技術報告

https://wangchengyeh.github.io/Avatar/（`docs/papers/`）。怎麼寫見[專案迴圈](Project-Loop.md#claude-的持續任務技術報告)。這一節不刪。15 篇都是新格式。人（2026-12-09）：「不要講太舊&太難的坑，而且不要一篇講太多議題」：一篇一個題目、最多三顆雷，舊做法的雷刪掉。合併了會改行為的 PR，同一天更新對應那一篇和這張表。

範例圖只放完美照片（synth3，ChatGPT avatar_001 Release 1.0 的成品渲染的）做的，在 `docs/assets/papers/`，檔名登記在 `tests/test_papers.py`。做圖的工具在本機 `~/Documents/Claude/tools/`（`paper_examples.py`、`carve_demo.py`、`face_demo.py`、`paper_guides.py`、`insert_figs.py`）。

| 篇 | 題目 | 格式 | 下一步 |
| --- | --- | --- | --- |
| 1 | 33 張圖是不是同一個人：照片檢查 | 新（四段） | 有新的雷時更新 |
| 2 | 33 張合起來看：每張都通過，合起來卻對不上 | 新（四段） | 有新的雷時更新 |
| 3 | 相機在哪裡：不要用猜的 | 新（四段） | 放大圖往後仰有檢查或對齊時補一顆雷 |
| 4 | 八張放大圖，是不是同一顆頭 | 新（四段） | 有新的雷時更新 |
| 5 | 臉是模型的臉：照五張頭部放大圖調 | 新（四段） | 有新的雷時更新 |
| 6 | 重影或接縫：把照片的顏色貼到模型上 | 新（四段） | 補 2.66.107 之後的上色（膚色、手、手臂、臉的光、耳朵）；接縫有自動檢查時再加一顆 |
| 7 | 四關全過，成品仍然不對 | 新（四段） | 中間角度或擺姿勢後的貼圖有檢查時加一顆 |
| 8 | 讓模型會動：骨架與人體模板 | 新（四段） | 有新的雷時更新 |
| 9 | 三個 AI 的迴圈：什麼時候等、什麼時候停 | 新（四段） | `--wait` 在執行者環境實跑後補量到的時限 |
| 10 | 為什麼是這 33 張 | 新（四段） | 有新的雷時更新 |
| 11 | 先給底圖再畫：形狀照模型，長相照照片 | 新（四段） | 補 Gemini 這一輪的結果 |
| 12 | 整個流程有多少項檢查，每一項怎樣才算過 | 新（四段） | 門檻有改動就更新表格；項數由 `tests/test_docs.py` 對著 `acceptance.py` 查 |
| 13 | 人、Claude、執行者怎麼說話 | 新（四段） | 補控制台的「Claude 要做的事」清單（取消、調先後） |
| 14 | 膚色和光：亮度不同的照片貼成同一個人 | 新（四段） | 有新的雷時更新 |
| 15 | 交給生圖工具的東西 | 新（四段） | 有新的雷時更新 |

## 在本機重建（Claude 自己比對用，不動執行者的工作區）

```sh
uv run python body3d/run_all.py <照片> <自己的輸出資料夾> --model <工作區>/model_lock.json --force --ease <係數>
```

- 一定要帶 `--model`，看開頭有沒有印「模型：鎖住的那一個」。
- 只改了貼圖加 `--from bake`；改了模板、脖子、頭的融合加 `--from uv`（輸出資料夾要是先前跑完那一份的複本）。
- 靠眼睛看才知道對不對的規則，改完連沒打算動的地方一起看。
