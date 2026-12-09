# 重要檔案清單（file list）

[返回 README](../README.md) · [SOP](SOP.md) · [專案迴圈](Project-Loop.md) · [執行者 runbook](Agent-Runbook.md)

**一句話：要找什麼先看這一頁。** 這份清單由 Claude 維護，每次合併改到這裡列的東西就一起更新。人和三個 agent（Claude、ChatGPT、Gemini）都看同一份。

照片與結果包在雲端硬碟 `avatar/`，所有人都用 **Google Drive 連結器**讀寫，依資料夾或檔名找。這個 repo 是公開的，所以不放雲端硬碟的連結或人物照片。

## 1. 每個人先讀的

| 檔案 | 誰讀 | 內容 |
| --- | --- | --- |
| [docs/Handoff.md](Handoff.md) | Claude（每個新 session 先讀） | 各 avatar 現在的狀態、還沒做完的事 |
| [docs/papers/](papers/)（[網站](https://wangchengyeh.github.io/Avatar/)） | 所有人 | 技術報告：每個難題一篇，理論與量測 |
| [docs/SOP.md](SOP.md) | 所有人 | 四個階段、四道關卡、可以交付了嗎 |
| [docs/Agent-Runbook.md](Agent-Runbook.md) | ChatGPT、Gemini | 反覆跑 next_step、每個狀態怎麼做、什麼時候可以停 |
| [docs/Release-Quality.md](Release-Quality.md) | Claude、人 | release 的品質分數怎麼算、每一號的門檻、已發的分數 |
| [docs/Agent-Setup.md](Agent-Setup.md) | 從 GitHub 抓下來想重現整套流程的人 | 角色、要準備的東西、fork 後要改的三個地方、每個 agent 的 `/goal`、確認清單、還沒有的東西 |
| [AGENTS.md](../AGENTS.md)／[GEMINI.md](../GEMINI.md) | ChatGPT／Gemini | 自動讀到的入口，指向 runbook |
| [docs/Project-Loop.md](Project-Loop.md) | 所有人 | 誰負責什麼、什麼時候放訊息給 Claude（雲端硬碟的 `message/`）、Claude 怎麼處理 |
| [docs/Diagnosis-Tree.md](Diagnosis-Tree.md) | 遇到 FAIL 時 | 先找哪個階段、照片還是程式、修的順序 |
| [docs/Workflow-and-Validation.md](Workflow-and-Validation.md) | 生圖、看門檻時 | 17 張照片規格、生圖提示詞、每一項檢查與門檻 |
| [CHANGELOG.md](../CHANGELOG.md) | 更新後 | 每次改了什麼、為什麼、前後數字 |

## 2. 程式入口

| 檔案 | 什麼時候用 |
| --- | --- |
| `body3d/next_step.py --workspace <avatar 資料夾>` | 執行者每做完一步就跑；它說下一步做什麼，並更新 `next_step.md`、`avatar_state.json`。等 Claude 時加 `--wait`：程式自己等，在沙盒逾時之前回來 |
| `body3d/garment_pictures.py`、`body3d/figure_garments.py` | **不再開發（2026-12-03）。** 從照片找衣服；只有沒有模型的人物會走到 |
| `body3d/model_wear.py`、`body3d/data/wear/<hair\|top\|bottom>/<名稱>/` | 模型戴的頭髮、穿的衣服（2026-12-03）：MakeHuman 的素材用貼合表（`.mhclo`）貼到任何身材的模型上，不用 Blender。人物在模型設定裡用 `hair`、`top`、`bottom` 選；`python body3d/model_wear.py <種類> <名稱> <素材資料夾>` 把這台機器裝的素材複製一款進來。作者與授權：`body3d/data/wear/CREDITS.md` |
| `body3d/run_all.py <photos> <output> --name <名稱>` | 整條流程（照片 → GLB），停或不停都打包各階段結果 |
| `body3d/check_turnaround.py <photos>` | 只跑照片檢查（第 1 關） |
| `body3d/run_all.py <photos> <新的輸出> --reuse <上一版的輸出>` | 同一組照片換了程式重跑：沿用上一版裡程式沒變的步驟（每一步的指紋記在 `work/checkpoint.json`），見 [SOP](SOP.md#改了程式之後從哪一步重跑) |
| `body3d/guides.py <photos> [<out>]` | 分段畫（先給輪廓再畫）：照六段量已有的照片、寫出下一段的輪廓圖與 `guides.md`；`--check` 只量。模型的頭髮、上衣、褲子都有時，輪廓圖是模型圖加點，上面沒有照片（guides 1.14.0，`model_only`、`model_guide`、`model_seen`）。平常由 next_step 的 DRAW 狀態呼叫 |
| `body3d/shape_guide.py`、`body3d/data/mh_template.npz`、`body3d/data/mh_face.npz` | 模型圖與輪廓圖裡的線（guides 1.1.3）：`model_picture` 把人體模板從任一台規格相機畫成灰色人像（正面那張直接拿來生成正面照，其餘墊在輪廓圖底下）；把模板貼合到水平照片的輪廓，正面、背面、側面照貼上去，轉到要畫的角度得到衣服的邊線；`garment_levels` 讀正面照、背面照的衣服高度。由 `guides.py` 呼叫。模板檔是標準的 MakeHuman 網格，T 字姿勢、兩腿筆直（2026-11-29 重擺；原本那份是替 luna 擺的，手臂後斜、身體後仰）；`mh_face.npz` 是模板臉上 468 個特徵點在它表面的位置（`build_face` 跑一次） |
| `body3d/state_page.py` | 走過的路（guides 1.1.7）：`next_step` 每次決定記一筆到 `<avatar>/trace.json`，畫成 `<avatar>/state_machine.html`；`--workspace` 可以只重畫那一頁。只記錄，不產生結果 |
| `body3d/lighting.py` | 模型圖和 MediaPipe 量臉緣的灰圖用的光：四周均勻的柔光，固定在人身上（2.66.31 從 `shape_guide.py` 搬出來，讓臉的程式不用 import 輪廓圖和第 4 關的程式） |
| `body3d/model_face.py`、`body3d/face_points.py` | 模型的臉和脖子照五張頭部放大圖調（2026-12-04）：正面拿完整臉型、嘴唇、具名的點；45°、90°、270°、315° 拿臉對背景的輪廓和輪廓上具名的點（鼻尖、眼凹、下巴尖、下巴底、頸彎…）。輸出滑桿、五個角度的對照圖、每個點的差距表。`face_points.review_gaps`：Claude 的 review 五張都寫「過」才能鎖模型。由 Claude 在頭部放大圖畫好之後手動跑（`CLAUDE.md` 第 5 節） |
| `docs/Compare-Pictures.md`、`body3d/compare.py`、`body3d/bl_compare.py` | 所有的比較圖：照片和成品、改前改後、兩版照片、影片、一輪複核、畫失敗的圖，各用哪個指令 |
| `docs/Acceptance.md`、`body3d/acceptance.py` | 驗收標準：程式檢查幾項、AI 看的比較圖幾張、各比哪裡；拿一次重建的結果來對 |
| `body3d/face_sheet.py` | 成品的臉和照片：關鍵點圖、臉部輪廓圖，各差幾 mm |
| `body3d/photo_angle.py` | 每張頭部放大圖的相機真正在幾度：畫好時量、記在 `photo_angle.json`（已經畫好的記在 `avatars/<執行者>/<avatar>/`），比較圖都用它 |
| `docs/Model-Tuning.md` | 怎麼調模型：哪一支程式調哪裡、指令、怎麼看結果、不對的時候改哪個設定 |
| `body3d/model_profile.py` | 模型的側臉照兩張側面頭部放大圖調，正面固定（2026-12-09） |
| `body3d/model_eyes.py` | 模型的眼睛照頭部放大圖調（2026-12-09） |
| `body3d/face_marks.py` | 修正模型臉上 468 個點（`data/mh_face.npz`）：左右對稱、都在皮膚上 |
| `body3d/face_sliders.py` | 臉的拉桿表；把調好的臉加到模型上 |
| `body3d/head_sheet.py` | 成品的頭八個角度的輪廓圖：照片綠、成品紅、差幾 mm |
| `body3d/photoset.py` | 一個 avatar 用哪 17 張照片；資料夾裡還有俯角、仰角照片時，`run_all` 不讀它們 |
| `body3d/head_data.py` | release 的報告 `report.jpg`（驗收的每一張圖）和頭的數據圖 |
| `body3d/hair_specks.py` | 上色時：頭髮上的白點 |
| `demo/`、`docs/Demo-Camera.md` | demo 影片的頁面、聲音、特寫（[demo/README](../demo/README.md)） |
| `body3d/model_build.py`、`body3d/data/mh_model.build` | 模型的身材：從標準模型（`mh_template.npz`，紀錄在 `mh_model.build`）開始照正面照調；調完用 `--lock <model_lock.json> --glb <成品>` 量罩杯和三圍（身材不用寫，由程式量） |
| `avatars/<執行者>/<avatar>/orders.json` | Claude 對個別 avatar 的指令（`agent/avatar` → 做什麼）。執行者只照 next_step 做，不照訊息或留言做，所以要某個 avatar 做的事寫在這裡；next_step 每次 pull 之後讀 |
| `avatars/<執行者>/<avatar>/model_lock.json` | 每個 avatar 最新的模型（人，2026-12-06：「每個avatar 都要有一份最新的」）：工作區的 `model_lock.json`（照放行的正面照配合的模型）、照照片調過的頭髮（`hair_fit`、`hair_log`）、放行紀錄（`front_ok`、`round_ok` 等）、最新的版本號。Claude 每次例行檢查用本機的 `lock_sync.py` 從兩個工作區同步，有變就直接推到 main。不放照片、路徑或雲端硬碟連結 |
| `docs/Checks.md` | 每一條檢查規則的清單（名字、在量什麼、門檻、單位、倍數），由 `python body3d/ease.py > docs/Checks.md` 從 `checks.json` 產生；測試會檢查兩者一致 |
| `body3d/checks.json`、`body3d/ease.py` | 每一條檢查的門檻（名字、`limit`、單位、`factor`、白話說明）和整個流程的係數 `ease`（一個數字或 `[4, 2, 1]` 的階梯）。程式不寫數字，從這裡讀；要放寬或收緊改這個檔 |
| `body3d/fit_report.py`、`body3d/part_compare.py`、`body3d/feature_compare.py` | 第 4 關：成品用照片的相機再畫一次，和照片比（輪廓、依關節分區的差異、衣服的邊界、五官） |
| `body3d/verify_glb.py <glb>` | 第 3 關：成品檔的格式、骨架、蒙皮、貼圖 |
| `body3d/pose_view.py`、`body3d/brightness_compare.py`、`body3d/clothes_check.py` | 第 4 關的另外三項：手放下來和九個瑜伽姿勢（破圖）、成品和照片一樣亮嗎、褲腳和大腿內側 |
| `body3d/release.py`、`body3d/release_score.py` | 組一個發行版的資料夾；算品質分數（[Release-Quality](Release-Quality.md)） |
| `body3d/hair_tune.py` | 模型的頭髮照畫好的照片微調（一輪的四張；放大圖之後的八張） |
| `body3d/steps/bake33.py`、`body3d/steps/whopaints.py`、`body3d/steps/hems.py` | 上色：17 張照片貼成一張貼圖；哪一張照片可以畫哪裡；褲腳畫成一條線 |
| `body3d/skin_tone.py`、`face_light.py`、`arm_light.py`、`hand_skin.py`、`neck_skin.py`、`armpit_skin.py`、`skin_even.py`、`garment_edges.py`、`steps/facealign.py`、`steps/uv_alone.py` | 上色時的修正：膚色照她的原圖、臉的光、手臂的光、手的皮膚、下巴底下的皮膚、衣服的邊、單張放大圖的對位、貼圖不重疊 |
| `body3d/facemesh.py` | 臉部特徵點只有這裡找（MediaPipe，468 點） |
| `body3d/steps/` 其餘的檔 | 12 步重建的每一步（[流程與驗收](Workflow-and-Validation.md#12-步重建)），每個檔最上面寫它做什麼 |
| `scripts/compare_turnaround.mjs` | 成品和照片的同姿勢對照圖（Three.js） |
| `body3d/ai_request.py`、`body3d/autofix.py` | 第 1 關沒過時的修圖單（`ai_fix_request/`）；能由程式修的小問題（放大圖平移） |
| `body3d/photo_size.py` | 生圖工具出不了 1024 × 1024 時改回 1024：一般是把外圍裁掉；指令有 `tool_size` 的（ChatGPT）用 `--scale` 整張縮回。只有這支程式可以動照片的大小 |
| `body3d/deliver.py`、`body3d/client_report.py` | 把結果包成四個階段的成果（`deliver/`）和給客戶看的頁面（`client/`） |
| `body3d/camera_benchmark.py` | 量相機估計的誤差（技術報告第 6 篇用） |
| `body3d/escalate.py <output> --agent … --avatar …` | 整理求救訊息的內文（給 Claude） |
| `body3d/data_repo.py publish／fetch／list` | GitHub 資料 repo `WangChengYeh/avatar_data` 的 Release（備用，預設不用：repo 是公開的；只在 `AVATAR_DATA_PUBLISH=1` 時上傳） |
| `body3d/diagnose.py photos|prebake …` | 單獨看一次診斷樹 |
| `dashboard/`（Google Apps Script） | 專案總覽網頁：每個 avatar、每一版、四關 FAIL／WARN／PASS、最終結果圖；部署在使用者的 Google 帳號，直接讀雲端硬碟（`dashboard/README.md`） |
| `docs/Communication.md` | 三方怎麼說話：指令檔（Claude → 執行者）、雲端硬碟的訊息（執行者 → Claude）、控制台（人 ↔ Claude），各怎麼用 |
| `dashboard/decisions/index.html` | 「Avatar 控制台」那一頁：人在手機上選答案、送出，Claude 讀得到（做法在 `CLAUDE.md` 第 10 節） |
| `python -m pytest tests` | 全部測試（約 70 分鐘；平常只跑小測試，見 `CLAUDE.md` 第 7 節）；`tests/test_steps.py`、`test_next_step.py`、`test_escalate.py` 幾秒 |
| `python tests/face_truth.py <真實模型.glb> <work>` | 量具，不是測試：完美照片重建出來的臉和渲染它的模型差多少（468 個特徵點的深度誤差）。改臉或頭的形狀之前先跑（`tests/data/luna-v1.glb`、`tests/data/body_rigged.glb`） |

## 3. 每一輪會產生的檔案

執行者的工作區：`avatar/<chatgpt|gemini>/<avatar_NNN>/`（每個 avatar 一個資料夾，每一輪一個版本 `vNNN`）。

| 位置 | 檔案 | 重要在哪 |
| --- | --- | --- |
| `<avatar>/next_step.md` | 下一步 | **人只要看這個**：目前狀態、原因、要做的事；最後一段「雲端硬碟」列出這一版要放到雲端硬碟的檔與位置 |
| `<avatar>/state_machine.html` | 走過的路 | **複核流程看這個**：狀態圖（階段 1.1 → … → 四道關卡，退回哪裡、各幾次）、沒有往前的每一次為什麼與是哪幾張圖、每一站量到的數字與照片小圖。`next_step` 每跑一次更新（`body3d/state_page.py`）。有照片小圖，只放雲端硬碟 |
| `<avatar>/trace.json`、`<avatar>/trace/` | 走過的路的原始記錄 | 每一次決定一筆；`trace/` 是量過的照片與輪廓圖的小圖（重畫蓋掉照片後還在） |
| `<avatar>/avatar_state.json` | next_step 的紀錄 | 每一輪的 FAIL、等待中的訊息／PR、`--wait` 學到的等待時限 |
| `<avatar>/wait_heartbeat.json` | `--wait` 的心跳 | 上一次等待有沒有被沙盒砍掉（沒有「done」＝被砍） |
| `<avatar>/issue.md`、`issue_title.txt` | 求救訊息的內文和標題（存成 `message/` 裡那一則的 `message.md`） | ESCALATE 時才有；執行者放到雲端硬碟 |
| `<avatar>/vNNN/photos/` | 這一輪的 17 張照片 | 重畫只改要改的幾張，其他複製上一版 |
| `<avatar>/vNNN/output/deliver/{name}_stage1_photos(_FAIL).zip` | 階段 1 結果包 | 照片、檢查報告、AI 修圖單（有 FAIL 時） |
| `…/{name}_stage2_reconstruction(_FAIL).zip` | 階段 2 | 相機、網格、頭部對照圖 |
| `…/{name}_stage3_models(_FAIL).zip` | 階段 3 | GLB（unlit／lit）與渲染圖 |
| `<avatar>/vNNN/output/deliver/{name}_vNNN_rigged.glb` | 無光照 GLB（檔名帶版本） | 跑到第 3 關才有；next_step 從 `output/{name}_rigged.glb` 複製出來，和結果包一起放上雲端硬碟，可以直接下載，各版本下載後不會同名 |
| `…/{name}_stage4_acceptance(_FAIL).zip` | 階段 4 | 成品對原圖的比對、`fit_report.json` |
| `<avatar>/vNNN/output/client/index.html` | 客戶頁 | 四個階段的進度、要做的事、結果包連結 |
| `<avatar>/vNNN/output/ai_fix_request/AI修圖單.md` | AI 修圖單 | 照片的問題：哪幾張、怎麼改；最後一節是每一張交給生圖工具的話（英文，附中文翻譯） |
| `<avatar>/vNNN/output/ai_fix_request/reference/` | 修圖單的圖 | 底圖（`_應該的樣子`、`_模型底圖`，沒有點）、放大圖的 `_模型的頭.png`；第 2 張（`_模型的五個方向.png`，或它照的那張照片 `_來源_<照片>.jpg`）；正面、背面的第 3 張（`_長相表.jpg`、`_正面照.jpg`）；標記圖（`_輪廓上限`、`_手臂位置`、`_腳的位置`）只給人看 |
| `<avatar>/vNNN/guides/<照片>_tool.png`、`_guide.png`、`_model_head.png` | 輪廓圖 | `_tool` 交給生圖工具（沒有點）；`_guide` 有點，給人對照、檢查；`_model_head` 是放大圖的模型的頭 |
| `<avatar>/vNNN/fails/<照片>_<指紋>/` | 沒過的圖 | 那一段話、輸入的圖、畫出來的圖、`README.md`（原因）；放上雲端硬碟同名資料夾給人 review |
| `<avatar>/vNNN/output/ai_code_request/AI改code單.md` | AI 改 code 單 | 程式的問題：哪個階段、哪些檔案 |
| `<avatar>/vNNN/output/gates.json`、`diagnosis.json` | 驗收總表、診斷 | 每一關的 FAIL／WARN／PASS、修的順序 |

`_FAIL` 結尾的結果包表示那一包不能交付，但一樣要放、一樣要看。

## 4. 雲端硬碟上的資料夾

各 avatar 現在的狀態在[交接清單](Handoff.md#現在的狀態)。

```
avatar/                       ← 所有人用 Google Drive 連結器讀寫
├── chatgpt/avatar_001/
│   ├── vNNN/            每一版的照片、結果包、gates.json、next_step.md；fails/ 是沒過檢查的照片（話、輸入的圖、畫出來的圖、原因）
│   ├── message/         NNNN_<發言者>_<標題>/message.md：執行者和 Claude 的訊息
│   └── Release N/       發行版（檔名帶 release_<N>，REVIEW.md 是 Claude 的評價）
└── gemini/avatar_001/   同上
```

所有人讀雲端硬碟的方式：Google Drive 連結器（依資料夾或檔名找、讀檔、放檔）。連結器是在 session 開始時載入，剛設定好的要開新的 session 才看得到。

