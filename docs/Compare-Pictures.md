# 比較圖

[返回 README](../README.md) · [驗收標準](Acceptance.md) · [怎麼調模型](Model-Tuning.md) · [文件清單](File-List.md)

**所有的比較圖都由 repo 裡的程式產生**（人，2026-12-09：「所有的比較圖都要有程式產生」）。給人看的、自己複核用的都一樣。要的圖下面沒有，先在 `body3d/compare.py` 加一種，不要寫一次性的。

圖是直的：一列一個角度往下排，橫的最多三欄（人用手機直著看）。

## 重建時自動產生

| 圖 | 內容 | 程式 |
| --- | --- | --- |
| `body_compare`、`head_compare` | 照片和成品，全身、頭各 8 個角度 | `client_report.py` |
| `preview` | 成品四個方向 | `release.py` |
| `arms_down`、`poses` | 手放下來；九個瑜伽姿勢 | `pose_view.py` |
| `parts_compare.jpg` | 照片和成品差在哪裡，依身體分區 | `part_compare.py` |
| `turnaround_report…png`、`view_overlays/` | 照片檢查 | `check_turnaround.py` |

## 要看的時候下指令

| 想看什麼 | 指令 |
| --- | --- |
| 照片和成品、成品改前改後，任何部位 | [`compare.py result`](#照片和成品改前改後) |
| 兩版照片 | [`compare.py photos`](#其他五種) |
| 兩支影片的同一秒 | [`compare.py video`](#其他五種) |
| demo 的某幾秒（不用錄影片） | [`compare.py demo`](#其他五種) |
| 一輪的照片和模型（放行之前） | [`compare.py round`](#其他五種) |
| 畫失敗的圖 | [`compare.py fails`](#其他五種) |
| 臉的關鍵點、臉的輪廓，哪裡跑掉幾 mm | `face_sheet.py`（[驗收標準](Acceptance.md)） |
| 頭的輪廓，差幾 mm | `head_sheet.py`（[怎麼調模型](Model-Tuning.md)） |
| 頭的數據一頁看完（每份 release 都有） | `head_data.py <輸出> <照片> <放哪裡>`（[Release 的品質分數](Release-Quality.md#頭的數據用圖呈現)） |
| 調臉前後 | `model_face.py` 的 `…_turns.jpg` |
| 調側臉前後 | `model_profile.py` 的 `.jpg` |

## 照片和成品、改前改後

```sh
python body3d/compare.py result out.jpg 之前=<舊的輸出> 現在=<新的輸出> --photos <照片> --area head,eyes,mouth --angles 0,45,90
```

- `名字=路徑`：路徑是 `run_all.py` 的輸出資料夾，或一個 GLB。名字會寫在圖上，可以給好幾個。
- `--photos`：加一欄照片。成品用照片的相機畫，所以大小和位置對得上。不給就只比成品。
- `--area` 要看哪裡（預設 `head`），可以好幾個。左右是她的左右：

  | 頭 | 身體 |
  | --- | --- |
  | `head` 頭、`face` 臉、`eyes` 眼睛、`eye-l` `eye-r`、`nose` 鼻子、`mouth` 嘴、`chin` 下巴、`ear-l` `ear-r` 耳朵、`bun` 髮髻、`neck` 脖子 | `body` 全身、`chest` 上身、`waist` 腰、`hips` 臀、`armpit-l` `armpit-r` 腋下、`elbow-l` `elbow-r` 手肘、`hand-l` `hand-r` 手、`knee-l` `knee-r` 膝、`foot-l` `foot-r` 腳 |

- `--angles` 角度（預設 `0,45,90,270`；90 是她的左邊）。也可以寫照片的名字，例如 `head_045deg`、`top`。沒有那個角度的照片時，照片那一格寫「缺少」。
- `--pose 手臂上舉`：擺姿勢再看（沒有照片可比）。姿勢的名字在 `pose_view.POSES`，另有 `握拳`。
- `--lit`：打光看，用 `_rigged_lit.glb`。不加是原色，和照片比要用原色。
- 睫毛、眉毛這些透明的也畫得出來。

只給 GLB 時不知道五官的位置：要看臉的部位，至少一個要給輸出資料夾。

## 其他五種

```sh
python body3d/compare.py photos out.jpg 舊=<照片> 新=<照片> --names head_090deg,head_180deg
```

```sh
python body3d/compare.py video out.jpg 之前=<a.mp4> 現在=<b.mp4> --at 2,8
```

```sh
python body3d/compare.py demo out.jpg 現在=<成品.glb> --page ice --at 3,12
```

`--page` 是 `yoga_coach`、`athlete`、`fighter`、`ice`、`archer`、`house`、`beach`、`wrestle`；一個 GLB 約一分鐘。

```sh
python body3d/compare.py round out.jpg <工作區> gemini/avatar_001 --angles 0,180,90,270
```

取工作區裡最新的一版。每個角度三列：全身、頭、衣服；每列三格：照片、模型、疊在一起。只讀工作區，不寫。

```sh
python body3d/compare.py fails out.jpg <失敗的資料夾> <失敗的資料夾>
```

每一張：哪一項沒過和門檻、交出去的三張圖、畫出來的、疊在模型圖上。

頭部放大圖 45°、90°、270°、315° 的比較，相機在照片真正的角度（[照片的角度](SOP.md#照片的角度)），不是檔名的角度。
