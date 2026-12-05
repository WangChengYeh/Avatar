# 重要檔案清單（file list）

[返回 README](../README.md) · [SOP](SOP.md) · [專案迴圈](Project-Loop.md) · [執行者 runbook](Agent-Runbook.md)

**一句話：要找什麼先看這一頁。** 這份清單由 Claude 維護，每次合併改到這裡列的東西就一起更新。人和三個 agent（Claude、ChatGPT、Gemini）都看同一份。

照片與結果包在雲端硬碟 `avatar/`，所有人都用 **Google Drive 連結器**讀寫，依資料夾或檔名找。這個 repo 是公開的，所以不放雲端硬碟的連結或人物照片。

## 1. 每個人先讀的

| 檔案 | 誰讀 | 內容 |
| --- | --- | --- |
| [docs/Handoff.md](Handoff.md) | Claude（每個新 session 先讀） | 還沒做完的事：下一步、在哪裡 |
| [docs/papers/](papers/)（[網站](https://wangchengyeh.github.io/Avatar/)） | 所有人 | 技術報告：每個難題一篇，理論與量測 |
| [docs/SOP.md](SOP.md) | 所有人 | 四個階段、四道關卡、可以交付了嗎 |
| [docs/Agent-Runbook.md](Agent-Runbook.md) | ChatGPT、Gemini | 反覆跑 next_step、每個狀態怎麼做、什麼時候可以停 |
| [docs/Release-Quality.md](Release-Quality.md) | Claude、人 | release 的品質分數怎麼算（滿分 100，0.1／0.2／0.3 的門檻 60／70／80）、已發的分數 |
| [docs/Agent-Setup.md](Agent-Setup.md) | 從 GitHub 抓下來想重現整套流程的人 | 角色、要準備的東西、fork 後要改的三個地方、每個 agent 的 `/goal`、確認清單、還沒有的東西 |
| [AGENTS.md](../AGENTS.md)／[GEMINI.md](../GEMINI.md) | ChatGPT／Gemini | 自動讀到的入口，指向 runbook |
| [docs/Project-Loop.md](Project-Loop.md) | 所有人 | 誰負責什麼、什麼時候放訊息給 Claude（雲端硬碟的 `message/`）、Claude 怎麼處理 |
| [docs/Diagnosis-Tree.md](Diagnosis-Tree.md) | 遇到 FAIL 時 | 先找哪個階段、照片還是程式、修的順序 |
| [docs/Workflow-and-Validation.md](Workflow-and-Validation.md) | 生圖、看門檻時 | 33 張照片規格、生圖提示詞、每一項檢查與門檻 |
| [CHANGELOG.md](../CHANGELOG.md) | 更新後 | 每次改了什麼、為什麼、前後數字 |

## 2. 程式入口

| 檔案 | 什麼時候用 |
| --- | --- |
| `body3d/next_step.py --workspace <avatar 資料夾>` | 執行者每做完一步就跑；它說下一步做什麼，並更新 `next_step.md`、`avatar_state.json`。等 Claude 時加 `--wait`：程式自己等，在沙盒逾時之前回來 |
| `body3d/garment_pictures.py` | **不再開發（2026-12-03）。** 衣服圖：請影像工具只畫衣服，再從那裡找衣服的邊。模型自己穿衣服之後不需要；程式還在，只有訂單寫 `"garments"` 而且模型沒有穿衣服時才會走到 |
| `body3d/figure_garments.py` | 從照片找衣服的邊。輪廓圖已經不用它（衣服的邊是模型的衣服）。第 4 關的分區也改用模型的衣服（2.66.25）；只有沒有模型的人物，分區時還會用它分上衣、褲子 |
| `body3d/model_wear.py`、`body3d/data/wear/<hair\|top\|bottom>/<名稱>/` | 模型戴的頭髮、穿的衣服（2026-12-03）：MakeHuman 的素材用貼合表（`.mhclo`）貼到任何身材的模型上，不用 Blender。人物在模型設定裡用 `hair`、`top`、`bottom` 選；`python body3d/model_wear.py <種類> <名稱> <素材資料夾>` 把這台機器裝的素材複製一款進來。作者與授權：`body3d/data/wear/CREDITS.md` |
| `body3d/run_all.py <photos> <output> --name <名稱>` | 整條流程（照片 → GLB），停或不停都打包各階段結果 |
| `body3d/check_turnaround.py <photos>` | 只跑照片檢查（第 1 關） |
| `body3d/run_all.py <photos> <新的輸出> --reuse <上一版的輸出>` | 同一組照片換了程式重跑：沿用上一版裡程式沒變的步驟（每一步的指紋記在 `work/checkpoint.json`），見 [SOP](SOP.md#改了程式之後從哪一步重跑) |
| `body3d/guides.py <photos> [<out>]` | 分段畫（先給輪廓再畫）：照七段量已有的照片、寫出下一段的輪廓圖與 `guides.md`；`--check` 只量。模型的頭髮、上衣、褲子都有時，輪廓圖是模型圖加點，上面沒有照片（guides 1.14.0，`model_only`、`model_guide`、`model_seen`）。平常由 next_step 的 DRAW 狀態呼叫 |
| `body3d/shape_guide.py`、`body3d/data/mh_template.npz`、`body3d/data/mh_face.npz` | 模型圖與輪廓圖裡的線（guides 1.1.3）：`model_picture` 把人體模板從任一台規格相機畫成灰色人像（正面那張直接拿來生成正面照，其餘墊在輪廓圖底下）；把模板貼合到水平照片的輪廓，正面、背面、側面照貼上去，轉到要畫的角度得到衣服的邊線；`garment_levels` 讀正面照、背面照的衣服高度。由 `guides.py` 呼叫。模板檔是標準的 MakeHuman 網格，T 字姿勢、兩腿筆直（2026-11-29 重擺；原本那份是替 luna 擺的，手臂後斜、身體後仰）；`mh_face.npz` 是模板臉上 468 個特徵點在它表面的位置（`build_face` 跑一次） |
| `body3d/state_page.py` | 走過的路（guides 1.1.7）：`next_step` 每次決定記一筆到 `<avatar>/trace.json`，畫成 `<avatar>/state_machine.html`；`--workspace` 可以只重畫那一頁。只記錄，不產生結果 |
| `body3d/lighting.py` | 模型圖和 MediaPipe 量臉緣的灰圖用的光：四周均勻的柔光，固定在人身上（2.66.31 從 `shape_guide.py` 搬出來，讓臉的程式不用 import 輪廓圖和第 4 關的程式） |
| `body3d/model_face.py`、`body3d/face_points.py` | 模型的臉和脖子照五張頭部放大圖調（2026-12-04）：正面拿完整臉型、嘴唇、具名的點；45°、90°、270°、315° 拿臉對背景的輪廓和輪廓上具名的點（鼻尖、眼凹、下巴尖、下巴底、頸彎…）。輸出滑桿、五個角度的對照圖、每個點的差距表。`face_points.review_gaps`：Claude 的 review 五張都寫「過」才能鎖模型。試作搬進來的，還沒接上 next_step 的鎖模型步驟 |
| `body3d/model_build.py`、`body3d/data/mh_model.build` | 模型的身材（guides 1.1.5）：把人體模板的拉桿找到量起來是指定的罩杯（胸部體積）、體重、身高；`--measure` 量一個模型。預設 F、45 公斤、165 公分的模型就是 repo 裡的 `mh_template.npz`，它的紀錄在 `mh_model.build`（JSON；不叫 `.json` 是因為 `run_all.code_hash` 會把 `body3d/` 下的 `.json` 都當成會改變結果的程式）。別的身材要 Blender |
| `body3d/orders.json` | Claude 對個別 avatar 的指令（`agent/avatar` → 做什麼）。執行者只照 next_step 做，不照訊息或留言做，所以要某個 avatar 做的事寫在這裡；next_step 每次 pull 之後讀 |
| `docs/Checks.md` | 每一條檢查規則的清單（名字、在量什麼、門檻、單位、倍數），由 `python body3d/ease.py > docs/Checks.md` 從 `checks.json` 產生；測試會檢查兩者一致 |
| `body3d/checks.json`、`body3d/ease.py` | 每一條檢查的門檻（名字、`limit`、單位、`factor`、白話說明）和整個流程的係數 `ease`（一個數字或 `[4, 2, 1]` 的階梯）。程式不寫數字，從這裡讀；要放寬或收緊改這個檔 |
| `body3d/fit_report.py`、`body3d/part_compare.py`、`body3d/feature_compare.py` | 第 4 關：成品用照片的相機再畫一次，和照片比（輪廓、依關節分區的差異、衣服的邊界、五官） |
| `body3d/verify_glb.py <glb>` | 第 3 關：成品檔的格式、骨架、蒙皮、貼圖 |
| `body3d/ai_request.py`、`body3d/autofix.py` | 第 1 關沒過時的修圖單（`ai_fix_request/`）；能由程式修的小問題（放大圖平移） |
| `body3d/photo_size.py` | 生圖工具出不了 1024 × 1024 時，把外圍裁掉（不縮放）；只有這支程式可以動照片的大小 |
| `body3d/deliver.py`、`body3d/client_report.py` | 把結果包成四個階段的成果（`deliver/`）和給客戶看的頁面（`client/`） |
| `body3d/camera_benchmark.py` | 量相機估計的誤差（技術報告第 3 篇用） |
| `body3d/escalate.py <output> --agent … --avatar …` | 整理求救訊息的內文（給 Claude） |
| `body3d/data_repo.py publish／fetch／list` | GitHub 資料 repo `WangChengYeh/avatar_data` 的 Release（備用，預設不用：repo 是公開的；只在 `AVATAR_DATA_PUBLISH=1` 時上傳） |
| `body3d/diagnose.py photos|prebake …` | 單獨看一次診斷樹 |
| `dashboard/`（Google Apps Script） | 專案總覽網頁：每個 avatar、每一版、四關 FAIL／WARN／PASS、最終結果圖；部署在使用者的 Google 帳號，直接讀雲端硬碟（`dashboard/README.md`） |
| `docs/Communication.md` | 三方怎麼說話：指令檔（Claude → 執行者）、雲端硬碟的訊息（執行者 → Claude）、控制台（人 ↔ Claude），各怎麼用 |
| `dashboard/decisions/index.html` | 「Avatar 控制台」那一頁：人在手機上選答案、送出，Claude 讀得到（做法在 `CLAUDE.md` 第 10 節） |
| `python -m pytest tests` | 全部測試（約 35 分鐘）；`tests/test_steps.py`、`test_next_step.py`、`test_escalate.py` 幾秒 |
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
| `<avatar>/issue.md`、`issue_title.txt` | 求救訊息的內文和標題（存成 `message/` 裡那一則的 `message.md`） | ESCALATE 時才有；執行者用 gh 或 GitHub 連結器自己發 |
| `<avatar>/vNNN/photos/` | 這一輪的 33 張照片 | 重畫只改要改的幾張，其他複製上一版 |
| `<avatar>/vNNN/output/deliver/{name}_stage1_photos(_FAIL).zip` | 階段 1 結果包 | 照片、檢查報告、AI 修圖單（有 FAIL 時） |
| `…/{name}_stage2_reconstruction(_FAIL).zip` | 階段 2 | 相機、網格、頭部對照圖 |
| `…/{name}_stage3_models(_FAIL).zip` | 階段 3 | GLB（unlit／lit）與渲染圖 |
| `<avatar>/vNNN/output/deliver/{name}_vNNN_rigged.glb` | 無光照 GLB（檔名帶版本） | 跑到第 3 關才有；next_step 從 `output/{name}_rigged.glb` 複製出來，和結果包一起放上雲端硬碟，可以直接下載，各版本下載後不會同名 |
| `…/{name}_stage4_acceptance(_FAIL).zip` | 階段 4 | 成品對原圖的比對、`fit_report.json` |
| `<avatar>/vNNN/output/client/index.html` | 客戶頁 | 四個階段的進度、要做的事、結果包連結 |
| `<avatar>/vNNN/output/ai_fix_request/AI修圖單.md` | AI 修圖單 | 照片的問題：哪幾張、怎麼改；最後一節是每一張交給生圖工具的話（英文，附中文翻譯） |
| `<avatar>/vNNN/output/ai_fix_request/reference/` | 修圖單的圖 | 底圖（`_應該的樣子`、`_模型底圖`、`_貼圖底圖`，沒有點）、放大圖的 `_模型的頭.png`；第 2 張（`_模型的五個方向.png`，或它照的那張照片 `_來源_<照片>.jpg`）；正面、背面的第 3 張（`_長相表.jpg`、`_正面照.jpg`）；標記圖（`_輪廓上限`、`_手臂位置`、`_腳的位置`）只給人看 |
| `<avatar>/vNNN/guides/<照片>_tool.png`、`_guide.png`、`_model_head.png` | 輪廓圖 | `_tool` 交給生圖工具（沒有點）；`_guide` 有點，給人對照、檢查；`_model_head` 是放大圖的模型的頭 |
| `<avatar>/vNNN/fails/<照片>_<指紋>/` | 沒過的圖 | 那一段話、輸入的圖、畫出來的圖、`README.md`（原因）；放上雲端硬碟同名資料夾給人 review |
| `<avatar>/vNNN/output/ai_code_request/AI改code單.md` | AI 改 code 單 | 程式的問題：哪個階段、哪些檔案 |
| `<avatar>/vNNN/output/gates.json`、`diagnosis.json` | 驗收總表、診斷 | 每一關的 FAIL／WARN／PASS、修的順序 |

`_FAIL` 結尾的結果包表示那一包不能交付，但一樣要放、一樣要看。

## 4. 目前各 avatar 的狀態

由 Claude 在每次處理訊息／PR 時更新（最後更新 2026-12-04，最新的兩列在表的最下面；依雲端硬碟 `avatar/` 實際內容）。每個執行者的 avatar 各自從 `avatar_001` 編號。

| 執行者／Avatar | 雲端硬碟上的版本 | 最新結果 | 主要問題 | 相關 |
| --- | --- | --- | --- | --- |
| ChatGPT／avatar_001（R 系列） | v033 … v062 | v061（`--template makehuman`，body3d 2.21.0）：第 1 關 0 FAIL，停在第 2 關（3 項 FAIL，R58 是 7 項）；v062 是 pull 後用同一組照片重跑。R54 是最後一版跑完四關的：最終剪影 15.4% FAIL | 頭部放大圖彼此不一致（相鄰一致、135／315 鏡像 0.893）；斜角全身照和水平環對不上 | #79、#65 |
| Gemini／avatar_001 | v002 … v015 | v015（body3d 2.24.1）：四關 0 FAIL、DONE，最終剪影 9.05%；頭部四組鏡像 0.956–0.977 | 側臉貼圖仍糊、肩膀有一塊手：四關沒有比成品貼圖與原圖的檢查（見交接清單）；v012 的第 3 關 FAIL（擺姿勢網格連續性）在 v014 沒有再出現，原因未查 | #84 |
| ChatGPT／avatar_001（新流程：模型配合正面照，2026-11-30） | v098 | 階段 1.1 鎖住：正面照 8c8f32ff6470 和照第 1 張（b49f51c74872）調的模型（約 50.5 公斤，起點 45）。對模型：外形 4.4 mm、寬度 +4.3%、五官 7.0 mm。1.2、1.3 畫完，進 1.4。1254 畫布留白、裁成 1024 走得通 | 第一個走新流程的；調過的模型在側面、斜角、頭部重建有沒有問題還沒看到 | PR 198–201 |
| Gemini／avatar_001（舊流程：照預設模型畫的 33 張，2026-11-30） | v041 … v061 | v060：第 1 關 67 FAIL（v041 是 84）。8 張水平全身照、8 張頭部放大圖都沒有 FAIL；剩俯視（97.4%，門檻 99%）和 16 張俯角／仰角照。v061 起剩下的走分段檢查（階段 1.7 的新檢查） | 四個程式的錯拖了十幾輪（修圖單叫它改放行的正面照、大腿寬度量錯、置中的項目沒列照片、一對被拆開）；水平環兩張斜角照各偏一邊，外殼少了指尖 | PR 189–197 |
| Gemini／avatar_001（照模型圖整組重畫） | 等 Gemini 開新版本 | 2026-11-29：流程改成模型圖 → AI 正面照 → 背面輪廓圖 → ……（guides 1.1.3）。`orders.json` 叫它一張都不留、從正面照重畫；身材、站姿、五官的位置對著模型量 | 還沒有結果。v032（與 v031 同一批照片）對端正的模板：外形 7.3、腿 8.6 mm 通過，五官 26.1 mm 不合格（臉比模型低 2.6 cm） |
| Gemini／avatar_001（照模板重畫） | v031 | v031（body3d 2.41.0、guides 1.1.1，2026-11-29）：留正面與背面，其餘 31 張照新的輪廓圖重畫。前三關 0 FAIL；第 4 關 8 FAIL／70 項（同一批檢查下舊照片 v030 是 19 FAIL）；最終剪影 7.66%；斜角的上衣邊界 2.4–5.1 mm（舊 8–21 mm） | 剩下 8 個 FAIL：側面方向 5 個（水平 90°、俯角仰角的 90°／270°，胸前手掌那一塊）、左前放大圖 2 個（臉下半偏寬、左眉 9.9 mm）、背面褲頭 15.2 mm。Gemini 已逐張上傳 33 張原圖。量到：左側面離模板的線 3.5 mm（門檻 8）、右側面翻轉差 0.7%，照著畫了；側面的 FAIL 是手畫在胸前、畫出前臂（`runs/g031/torso_side.jpg`）。這 8 個 FAIL 原本開不出修圖單（只認剪影），2.41.1 補上：會開出「只修 `03_090deg_left`」。背面褲頭查了：量法誤判（髮髻裡幾個像素被當成褲子），2.41.2 改掉後 3.7 mm 通過，v031 第 4 關應為 7 FAIL |
| Gemini／avatar_001（2026-12-02，body3d 2.48.0） | v093 的照片（凍結） | 係數 1：前三關 0 FAIL，第 4 關 4 項（頭髮區域、315° 眼睛位置）；`hold` | 照片不重畫，程式在修：瀏海和髮際線的碎片、耳後、臉偏寬（見 [交接清單](Handoff.md)） |
| ChatGPT／avatar_001（2026-12-02，body3d 2.48.0） | v109（凍結） | 係數 2：前三關 0 FAIL，第 4 關 1 項（`low20_135deg`，還沒查）；`hold` | 同上；它那一輪常常自己結束，要人再下 `/goal` |
| ChatGPT／avatar_001（照穿好衣服的模型整組重畫，2026-12-03，body3d 2.65.1） | 等 ChatGPT 開 v116 | 訂單 `redraw-on-dressed-model-2026-12-03`：暫停解除，33 張從正面照重畫；舊模型的鎖自動解開 | 正面照會停在 REVIEW 等 Claude 複核 |
| Gemini／avatar_001（2026-12-03，body3d 2.55.0） | 凍結的 v097（v109–v113 是重畫的，建出來比較差，不用） | Release 0.2.1：73 分，九個瑜伽姿勢沒有破圖；第 4 關 5 項 FAIL（斜角的軀幹 3、`low20_225deg`、`head_180deg`）；`hold` | 目標 80 分才發 0.3：斜角的內衣邊、瀏海碎片、耳朵、臉的外緣（見 [交接清單](Handoff.md)） | PR 257 |
| ChatGPT／avatar_001（2026-12-03，body3d 2.55.0） | v115（凍結的是 v109） | 69 分（Release 0.2）；v115 第 1 關剩 `low20_135deg`（畫大 5.0%、外殼切割 10.4%）；`hold` | 那一張五輪都沒畫對：Claude 要先看輪廓圖 | PR 257 |
| Gemini／avatar_001（照穿好衣服的模型重畫的新照片，2026-12-04，body3d 2.66.0） | v124 … v128 | Release 0.3（v124）：59 分，沒有達到 80；v128 在係數 4 四關全過，等 Claude | 模型的臉只對過正面：照五張頭部放大圖調臉（第 8 篇第十顆雷），對照圖過了才鎖；v126 重畫的 8 張底圖還是舊的臉（2.66.1 修） | PR 303 |
| ChatGPT／avatar_001（照穿好衣服的模型重畫的新照片，2026-12-04，body3d 2.66.0） | v116 … v119 | Release 0.3（v118）：52 分，沒有達到；v119 是 2.66.0 重跑，停在上傳 | 斜角和側面的臉上有頭髮顏色的條紋、側臉扁、髮髻兩三坨；模型的臉沒調過。09:18 起沒有在跑，要人重貼 `/goal` | — |

模板：預設是 MakeHuman（body3d 2.36.0；身體、手指、骨架來自模板，頭用外殼的）。Blender 沒有 MakeHuman 擴充（MPFB）時 `run_all` 會自動安裝（`blender --online-mode --command extension install -s -e mpfb`），裝不了才退回外殼流程。用了哪一個、Blender 有沒有擴充、安裝做了什麼，印在 `run_all` 開頭，並寫在每一版的 `gates.json` 與結果包 `manifest.json`（`template`、`mpfb`、`mpfb_install`）、`next_step.md` 與總覽網頁。兩組完美照片與 Gemini v015 的照片，兩種模板都是四道關卡 0 FAIL（2.34.0）。

### 雲端硬碟上的資料夾（實際）

```
avatar/                       ← 所有人用 Google Drive 連結器讀寫
├── chatgpt/avatar_001/v033 … v062/    每一版放結果包（例：Avatar-R60_stage2_reconstruction_FAIL.zip）、gates.json、next_step.md
└── gemini/avatar_001/v002 … v015/     同上；body3d 2.22.0 起跑到第 3 關的版本另放無光照 GLB
```

所有人讀雲端硬碟的方式：Google Drive 連結器（依資料夾或檔名找、讀檔、放檔）。連結器是在 session 開始時載入，剛設定好的要開新的 session 才看得到。

還沒做完的事見[交接清單](Handoff.md)。
