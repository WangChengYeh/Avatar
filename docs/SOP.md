# 標準作業流程（SOP）

[返回 README](../README.md) · [流程與驗收](Workflow-and-Validation.md) · [Loop engineering 的理論基礎](Loop-Engineering-Theory.md)

**一句話：人只準備輸入與 token，其他都交給 AI：AI 生圖、修圖，AI 跑流程、讀診斷、改程式。四個階段，每個階段沒有 FAIL 才進下一個；FAIL 的當下也會交出一包結果；四包都是好的才能交付。**

## 誰做什麼

三個 agent 怎麼分工、各自怎麼操作 GitHub 與雲端硬碟（Claude 維護 SOP 與程式；ChatGPT、Gemini 各自開發一個 avatar；處理不掉就在雲端硬碟的 `message/` 放一則訊息給 Claude）見[專案迴圈：三個角色怎麼操作](Project-Loop.md#三個角色怎麼操作)。

| 誰 | 做什麼 |
| --- | --- |
| **人** | 1. **準備輸入**：人物的參考圖或設定（給 AI 生圖用），以及雲端硬碟的 `avatar/` 資料夾（見[專案迴圈](Project-Loop.md#avatar-放在哪裡)）。<br>2. **提供 token**：AI 生圖、AI 寫程式所需的 API key 與額度；Google Drive 連結器（每個 agent 都要能讀寫 `avatar/`）；每個 agent 都要有 GitHub（`gh auth login` 或 GitHub 連結器），能在 `WangChengYeh/Avatar` 開 PR、留言。<br>其他都不用動手：不改圖、不改程式、不手動修中間檔。 |
| **AI 生圖** | 依[生圖規格](Workflow-and-Validation.md#生圖規格)生 33 張照片：**分七次畫（階段 1.1–1.7）**：階段 1.1 是一個迴圈（第 1 張正面照照模型圖畫：模型有身體、頭髮、衣服；程式讓整個模型配合它；第 2 張起畫在配合過的模型圖上，對上、Claude 複核放行後正面照和模型一起鎖住），之後每一段照 `next_step` 給的輪廓圖畫（[分段畫](Workflow-and-Validation.md#分段畫先給輪廓再畫)）；收到 **AI 修圖單**（`ai_fix_request/`）就照單重畫那幾張。每一張交給生圖工具的只有它那一段英文的話和列的圖（[交給生圖工具的東西](Workflow-and-Validation.md#交給生圖工具的東西)）；有點的 review 圖是給人對照的。 |
| **AI 寫程式**（Claude Code、ChatGPT 的工作、Antigravity 等） | 照[執行者 runbook](Agent-Runbook.md) 反覆跑 `next_step.py`（它會跑 `run_all.py`、自動抓新的 SOP，每一版跑完照它說的用連結器把結果放到雲端硬碟）、讀客戶頁與診斷；照片有問題就把 AI 修圖單交給 AI 生圖；程式有問題就照 **AI 改 code 單**（`ai_code_request/`）補檢查、改程式、驗收、開 PR；逐項看需複核（WARN）並寫進交付的訊息；在 Yoga2 做匯入驗收。 |

## 東西放在哪裡、怎麼交換（GitHub ＋ 雲端硬碟）

SOP、程式、問題、程式改動在 GitHub；照片與結果包在雲端硬碟的 `avatar/`（實際做法，執行者把每一版放在自己的資料夾）。不用 email 或手動傳檔。找檔案先看[重要檔案清單](File-List.md)。

| 東西 | 放在哪裡 | 誰放、什麼時候 | 誰拿、怎麼拿 |
| --- | --- | --- | --- |
| SOP、程式、檢查 | [`WangChengYeh/Avatar`](https://github.com/WangChengYeh/Avatar) 的 main | Claude 合併 PR | 執行者：`next_step.py` 每次自動 `git fetch`，main 有新的就叫你 `git pull`、再跑一次 next_step（重建或檢查的程式有變才需要重跑）；需要時重跑（UPDATE） |
| 照片、結果包 | 雲端硬碟 `avatar/<chatgpt|gemini>/<avatar_NNN>/vNNN/`（一個版本一個資料夾） | 執行者每個版本跑完放上去 | 所有人（Claude、ChatGPT、Gemini）都用 Google Drive 連結器讀寫，依資料夾或檔名找 |
| 同上（備用，預設不用） | [`WangChengYeh/avatar_data`](https://github.com/WangChengYeh/avatar_data) 的 **Release**（公開 repo） | 只在設 `AVATAR_DATA_PUBLISH=1` 時由 next_step 上傳 | `python body3d/data_repo.py fetch <tag> DIR` |
| 處理不掉的問題、回報、回覆 | 雲端硬碟 `avatar/<chatgpt\|gemini>/<avatar_NNN>/message/`：一則一個子資料夾 `NNNN_<發言者>_<短標題>`，文字是 `message.md`，第一行「球在：誰」 | 執行者（next_step 走到 ESCALATE 時內文已寫好，寫這一版在雲端硬碟的路徑） | Claude：用連結器從雲端硬碟拿結果包重現、修好開 PR、放一則回覆；每一則執行者的訊息都回 |
| 程式改動 | `WangChengYeh/Avatar` 的 **PR** | 執行者（照 AI 改 code 單）或 Claude | Claude review、合併；執行者下次跑 next_step 自動更新 |

**雲端硬碟的規則**

- 位置：`avatar/<chatgpt|gemini>/<avatar_NNN>/vNNN/`，對應執行者機器上的 `~/avatar/<agent>/<avatar>/v<NNN>/`；每個執行者的 avatar 各自從 `avatar_001` 編號。
- 每一版放：四個階段的結果包（好或 `_FAIL`）、無光照 GLB（檔名帶版本：`<name>_vNNN_rigged.glb`，在 `output/deliver/`，有跑到第 3 關才有，讓人直接下載模型）、`gates.json`、`next_step.md`、`state_machine.html`（這個人物走過的路：狀態圖與每一站量到的數字，`next_step` 自動產生；裡面有照片小圖，不放 GitHub）（`next_step.md` 最後一段「雲端硬碟」會列出來）。新的一輪一律是新的版本資料夾，不覆蓋舊的。**上一版先放上雲端硬碟、登記了，才開下一輪**：跑完的版本還沒登記時，`next_step` 的答案是 UPLOAD，放好後跑 `next_step.py … --uploaded vNNN`。
- 照片與 GLB 不 commit 進 git、不放在 GitHub 的任何地方（PR、留言）：GitHub repo 是公開的，照片是人物照片。雲端硬碟的連結也不放，只寫路徑。
- GitHub 資料 repo `WangChengYeh/avatar_data` 的 Release 只在設 `AVATAR_DATA_PUBLISH=1` 時上傳（它也是公開的，預設不用）。

**執行者機器上的工作區**

```
~/avatar/
├── chatgpt/avatar_001/
│   ├── v001/photos/  v001/output/      ← 結果放到雲端硬碟 avatar/chatgpt/avatar_001/v001/
│   ├── v002/ …                         ← 重畫或重跑都開下一個版本
│   └── avatar_state.json  next_step.md  issue.md
└── gemini/avatar_001/ …（每個執行者各自從 001 編號）
```

## 流程（AI 跑，人看）

1. **AI 生圖**：33 張照片放進一個新的資料夾；不是一次畫完，是照 `next_step` 的 DRAW 狀態一段一段畫（正面照 → 其他水平照 → 頭部放大圖 → 俯視 → 俯角仰角），每一段有輪廓圖。規格見[輸入照片](Workflow-and-Validation.md#輸入照片)與[生圖規格](Workflow-and-Validation.md#生圖規格)。
2. **AI 執行一行指令**，輸出到一個新的資料夾：

   ```sh
   python body3d/run_all.py ./photos ./output-0601 --name body
   ```

3. **打開 `output-0601/client/index.html`** 看結果（人隨時可以看；跑的時候每 20 秒自動更新）。
4. 看畫面最上面：
   - 綠色「**可以交付**」→ AI 做[可以交付了嗎](#可以交付了嗎)的檢查。
   - 紅色「**不能交付**」→ 紅框「**要修的項目**」附 AI 修圖單或 AI 改 code 單，AI 照[停下來時怎麼辦](#停下來時怎麼辦)處理，修好從頭重跑。

## 你會看到什麼

### 客戶頁（`client/index.html`）

客戶頁由上往下：

1. **進度**：停在哪一步、用了多久。四個方塊是四個階段：灰色未開始、黃色進行中、綠色完成、紅色停止。
2. **可以交付／不能交付**。
3. **要修的項目**（紅框）：每一個未通過項目，「→」後面是怎麼修。只要有 FAIL，這裡就會列出來，需複核（WARN）不放進來。
4. **驗收總表**：每道關卡的未通過、需複核、通過、共計。
5. **各階段**：每個階段的圖、結果包下載連結、未通過與需複核清單（未通過排在前面）。

四個階段都通過時，進度的四個方塊都是綠色，顯示「可以交付」，要修的項目是空的。實際的樣子打開任何一次輸出的 `client/index.html` 就看得到（截圖會跟著程式過時，所以不放在文件裡）。

### 終端機

停下來時（最後幾行）：

```
[ 1/18] check
停在步驟 check: 照片檢查有 FAIL（見 run_all.log / turnaround_report.png）。修正照片，或加 --force 繼續做完供診斷
     階段 1 成果（有未通過，標 _FAIL）：output-0601/deliver/body_stage1_photos_FAIL.zip

驗收總表               FAIL  WARN  PASS  共計
  1 照片檢查              4   126   214   344  ← FAIL
  可交付: 否（有 FAIL）
```

全部通過時：

```
[ 1/18] check
     階段 1 成果（好，可交付）：output-0601/deliver/body_stage1_photos.zip
[ 2/18] cams
   …
[12/18] bake
     階段 2 成果（好，可交付）：output-0601/deliver/body_stage2_reconstruction.zip
   …
[17/18] verify
     階段 3 成果（好，可交付）：output-0601/deliver/body_stage3_models.zip
[18/18] fit

驗收總表               FAIL  WARN  PASS  共計
  1 照片檢查              0     0   344   344
  2 烘焙前檢查            0     0    39    39
  3 GLB 驗證（unlit）     0     0    22    22
  3 GLB 驗證（lit）       0     0    21    21
  4 最終驗收              0     0    25    25
  可交付: 是
     階段 4 成果（好，可交付）：output-0601/deliver/body_stage4_acceptance.zip
```

結束碼：跑到最後、跑過的關卡全部 0 FAIL 為 0；停下或有 FAIL 為 1。

### 結果包（`deliver/` 資料夾）

每個階段結束就多一包。檔名就是結果：

| 你看到 | 意思 |
| --- | --- |
| `body_stage1_photos.zip` | 階段 1 好的結果，可交付 |
| `body_stage1_photos_FAIL.zip` | 階段 1 不好：有 FAIL，或停在這個階段。有多少給多少，可以看、可以留存，不能交付 |

停在照片檢查時，資料夾裡只有 `body_stage1_photos_FAIL.zip`；四個階段都通過時是四包好的：

```
deliver/body_stage1_photos.zip
deliver/body_stage2_reconstruction.zip
deliver/body_stage3_models.zip
deliver/body_stage4_acceptance.zip
```

## 四個階段：每個階段你看到什麼、拿到什麼

| 階段 | 做什麼 | 客戶頁的圖 | 結果包 | 通過 | 未通過（停下） |
| --- | --- | --- | --- | --- | --- |
| 1 照片 | 檢查 33 張照片 | 33 張總覽 | `stage1_photos`：33 張原檔＋照片檢查報告 | 進階段 2 | 重畫照片 |
| 2 重建 | 第 2–11 步：相機、外形、網格、頭部對位、臉部、UV；最後烘焙前檢查 | 全身與頭部放大圖的頭部對照、疊圖 | `stage2_reconstruction`：相機、人體網格、對照圖 | 進階段 3 | 多半是照片（放大圖角度、五官位置），回階段 1 |
| 3 模型 | 第 12–17 步：烘焙貼圖、匯出、骨架、材質；最後驗證 GLB | 正面、3/4、側面、背面 | `stage3_models`：兩個 GLB＋預覽圖 | 進階段 4 | 程式的問題 |
| 4 成品驗收 | 第 18 步：用照片的相機拍模型，和原圖比 | 左原圖、右模型（全身 8 角度、頭部 8 角度） | `stage4_acceptance`：對照圖、數字 | 四包都好 → 交付 | 先看照片檢查第 10 / 10d / 10e 項 |

## 停下來時怎麼辦

照[診斷 SOP](Diagnosis-Tree.md#診斷-sop)處理。看客戶頁紅框「**要修的項目**」：每一項都有**診斷**（診斷樹走到的葉子）：原因所在的階段、原因、誰要修（照片／程式）、信心、怎麼修、一路問過的問題與數字，並且**已經排好修的順序：前面階段的先修，同一個階段信心高的先修**（第一項標「先修這一項」）。同樣的內容在 `OUT/diagnosis.json` 與 `_FAIL.zip` 裡的 `manifest.json`（`diagnosis`、`failures`）。然後照這四步修：

1. **釐清是哪個階段的問題；多個 FAIL 時照順序，一次修一個階段。** 問題在哪個階段出現（它被哪一關抓到）不一定是它發生的階段：例如烘焙前檢查（階段 2）抓到的五官錯位，可能是照片（階段 1）畫錯，也可能是重建（階段 2）算錯。看診斷的路徑。
2. **改那個階段的檢查，讓它抓得到這個問題（檢查要會 FAIL）。** 在那個階段加一項或改一項檢查，用出問題的那組照片驗證它會 FAIL，用兩組完美照片驗證它是 PASS。這樣問題就在它發生的階段被擋下，下次不用等到後面才發現。
3. **在那個階段裡面修。**
   - **照片（階段 1）**：照片是 AI 生的，就叫 AI 修圖。客戶頁與結果包有「**AI 修圖單**」（`ai_fix_request/AI修圖單.md`）：要修哪幾張、問題、怎麼修、量到的數字，附原圖與參考圖（頭部放大圖是「應該的樣子」，俯角／仰角圖是「輪廓上限」：人物在綠線以內、比綠線瘦，不是填滿綠線；斜角照手臂不對時另附「手臂位置」：手臂要畫在橘色裡）。把整個 `ai_fix_request/` 交給 AI 生圖，修好的照片放進新的照片資料夾。照片其實不夠好、照片檢查卻沒抓到時，先由 AI 改程式補上照片檢查（第 2 步），再叫 AI 生圖。 修圖單一次只列最上游沒過的照片（照片是一張生一張的：正面 → 背面 → 左右側面 → 斜角 → 放大圖 → 俯視 → 俯角仰角；前面的不對，後面的修了也要重來），其餘沒過的列在「先不要動的照片」。
   - **程式（階段 2–4）**：交給 AI 改程式。客戶頁與結果包有「**AI 改 code 單**」（`ai_code_request/AI改code單.md`）：原因、數字、要補的檢查、要改的檔、驗收方式（這組照片的檢查由 FAIL 變 PASS、兩組完美照片四道關卡仍全部通過、測試通過），做完開 PR。一次只出一個階段的單：照片有問題時先出 AI 修圖單，程式的單等照片修好、重跑後再出。
4. **用新的輸出資料夾再跑一次。** 照片改了就從頭跑；照片沒改、只是程式改了，程式沒有變的步驟沿用上一版的（見[改了程式之後從哪一步重跑](#改了程式之後從哪一步重跑)）。

**照片的錯只在照片修，程式的錯只在程式修。** 不能手動補（例如手動平移某張放大圖的相機、手動改中間檔）：那樣的結果無法重現，也不能交付。

### 自動修正

照片檢查未通過時，`run_all.py` 先看能不能自動修：每一項都要是**經過證明**的修正（對照實驗裡讓後面的關卡變好，見[診斷樹](Diagnosis-Tree.md#自動修正的條件)），而且修完用同一項檢查驗證通過，才修；修正後的照片另存在 `OUT/photos_fixed_rN/`，原檔不動，記在 `autofix.json`。有任何一項不是，就停下交給 AI 重畫。目前沒有經過證明的修正，所以未通過一律停下。`--no-autofix` 關掉。

### 改了程式之後從哪一步重跑

同一組照片換了程式重跑時，不用 18 步全部重做（body3d 2.38.0 起）。執行者不用自己判斷：`next_step` 給的 RUN 指令已經帶了 `--reuse`。

```sh
python body3d/run_all.py ./photos ./v022/output --name body --reuse ./v021/output
```

- **每一步有自己的指紋**：這組照片、選項、這一步用到的程式檔（連同它 import 或呼叫的），以及前面每一步的指紋。記在 `work/checkpoint.json`。
- **新的版本沿用上一版裡指紋沒變的那幾步**：把上一版的輸出複製到新的資料夾，從第一個指紋有變的步驟開始跑；前面幾關的結果、診斷、紀錄檔照那一步結束時的樣子還原，後面步驟上次留下的成品、結果包、報告先刪掉。
- **只在量過的步驟接續**：`cams`、`headreg`、`face`、`face3d`、`uv`、`bake`、`export`、`verify`、`fit`。量法：完美照片從頭跑兩次，所有檔案逐位元相同；從這九步各接續一次，最後每一個檔（中間檔、GLB、`gates.json`、`fit_report.json`）也都和從頭跑相同。改動落在其他步驟時，退回前一個量過的步驟。只量過 MakeHuman 模板；外殼流程一律從頭跑。
- **沒有任何一步受影響就不重跑**：例如停在第 1 關的版本，改的是烘焙。`next_step` 不會回 RUN。
- **沒有記錄的版本（2.38.0 以前跑的）從頭跑。** 沒有任何一個步驟認領的程式檔（`run_all.py`、報告、診斷）有改，也是從頭跑。

| 改動在哪一步 | 從哪裡接續 | 本機重跑的時間（從頭 4.7 分鐘） |
| --- | --- | --- |
| 最終驗收（`fit_report.py`、`part_compare.py`） | `fit` | 16 秒 |
| 烘焙（`bake33.py`、`whopaints.py`） | `bake` | 2.1 分鐘 |
| 模板貼合（`mh_fit.py`、`silfit.py`） | `uv` | 2.3 分鐘 |
| 頭部輪廓（`headsil33.py`、`facemask.py`） | `headreg` | 3.2 分鐘 |
| 照片檢查（`check_turnaround.py`） | 從頭 | 4.7 分鐘 |

### 想先看到 GLB：`--force`

```sh
python body3d/run_all.py ./photos ./output-0601-force --name body --force
```

有 FAIL 也做完四個階段，拿得到 GLB 和每個階段的結果包，用來看問題在後面怎麼出現。但從第一個 FAIL 起全部是 `_FAIL`，**不能交付**；照片未通過時，重建用較寬的相機搜尋範圍（±10° / ±16°），結果本來就和照片修好後不同。缺少 MediaPipe、Blender 時一律先裝好，`--force` 不能跳過。

### 只想先檢查照片

```sh
python body3d/deliver.py stage1 ./photos ./output-0601
```

只做階段 1：檢查並打包照片（好 → `stage1_photos.zip`，結束碼 0；不好 → `stage1_photos_FAIL.zip`，結束碼 1）。

## 可以交付了嗎

全部打勾才交付：

- [ ] 客戶頁顯示綠色「可以交付」，`gates.json` 的 `deliverable` 為 `true`。
- [ ] `deliver/` 有四包，沒有任何 `_FAIL`；雲端硬碟 `avatar/<agent>/<avatar>/vNNN/` 也放了這四包與 `gates.json`、`next_step.md`。
- [ ] 這次是從頭在新的輸出資料夾跑的：沒有 `--force`，沒有 `--from`／`--only`；照片在新的資料夾、沒有改名或覆蓋；用最新版 main。
- [ ] AI 逐項看過需複核（WARN），寫進交付的那一則訊息。
- [ ] AI 在 Three.js／Yoga2 匯入 GLB，比對 0°／90°／180°（有疑點加 45°／315° 與放大圖），並測站姿與抬手（README 的 Loop engineering 第 1 步）。

交付內容：雲端硬碟上那個版本的資料夾（四個好的結果包）、`client/` 整個資料夾、Yoga2 站姿／抬手截圖。放一則交付的訊息：雲端硬碟的路徑、驗收總表與前後對照圖。**交付要 Claude 複核過才算**：Claude 看結果包、對照圖、WARN，把成品和輸入的照片並排看，放一則回覆；複核不過就寫明要重做什麼（例：Gemini v006 四關 0 FAIL，但頭部側面糊掉，不能交付）。

---

## 附錄

### 規則

1. 這個階段沒有 FAIL，才進下一個階段；有 FAIL 就停。
2. FAIL 的當下也會有一包結果：停下的階段有多少給多少（`_FAIL`），之前通過的階段各有一包好的。程式出錯停下時也一樣。
3. 例外：`--force` 做完四個階段，只供診斷，從第一個 FAIL 起全部 `_FAIL`。
4. 四包都是好的，才能交付。
5. 照片的錯只在階段 1 修，程式的錯只在該階段的程式修；不手動補。

### 每個階段的成果

| 結果包 | 內容 | 好的條件 |
| --- | --- | --- |
| `{name}_stage1_photos` | 33 張照片原檔（1024 × 1024 JPEG，檔名照規格）＋照片檢查報告 | 關卡 1 0 FAIL，33 張齊全 |
| `{name}_stage2_reconstruction` | 相機 `cams33.json`、人體網格（`body33s.ply`，MakeHuman 版 `body_mh.ply`）、頭部對照圖與回投疊圖 | 關卡 1–2 0 FAIL |
| `{name}_stage3_models` | 兩個 GLB（`{name}_rigged.glb` 無光照、`{name}_rigged_lit.glb`）＋預覽圖 | 關卡 1–3 0 FAIL |
| `{name}_stage4_acceptance` | 原圖對模型對照圖、`fit_report.json`、`gates.json` | 關卡 1–4 0 FAIL |

同一個階段同時只會有好或 `_FAIL` 其中一包（每次打包先刪掉舊的）。每包的 `manifest.json`：

| 欄位 | 內容 |
| --- | --- |
| `deliverable` | 好（`true`）或不好（`false`） |
| `gates` | 這個階段和之前每道關卡的 FAIL / WARN / PASS |
| `failures` | 每一個未通過項目的原文 |
| `missing` | 缺少的檔：缺照片，或停在這個階段時還沒做出來的檔 |
| `stopped` | 停在這個階段時：停在哪一步、原因 |
| `sha256` | 包裡每個檔的 SHA-256，用來確認拿到的是同一份 |

### 四道關卡

下表的數字是檢查係數 1（原來的門檻）時的；係數不是 1 時每一條跟著放寬或收緊（見「門檻在哪裡」）。

| 關卡 | 指令（`run_all.py` 自動執行） | 檢查什麼 |
| --- | --- | --- |
| 1 照片檢查 | `check_turnaround.py PHOTOS` | 33 張照片本身：檔名、解析度、構圖、角度、相機距離、對準點、透視、光線、耳朵、臉部比例、頭部朝向、放大圖與全身的臉部位置；24 張全身圖一起雕出的外殼（覆蓋、身體切割、斜角照手臂、斜角照是外殼形狀） |
| 2 烘焙前檢查 | `check_turnaround.py PHOTOS --head-overlap-work WORK` | 重建後的相機與網格：頭部放大圖相機角度與對準點、網格落地、全身與放大圖的五官位置、頭部重疊區與臉頰亮度、相鄰頭部放大圖是否一致 |
| 3 GLB 驗證 | `verify_glb.py OUT/*.glb` | GLB 結構、骨架與蒙皮（含 2.52.0 的「頂點都跟著骨架」：每個頂點的權重都在 Hips 底下的骨頭上）、身高、無光照材質、頭部貼圖條紋（unlit／lit 兩個檔各驗一次） |
| 4 最終驗收 | `fit_report.py WORK --accept --glb … --photos …` | ① 成品網格投影回 24 張全身原圖的剪影不一致：平均 ≤ 8% PASS、> 10% FAIL；單張 > 12% WARN。② 全身差異依關節分區（body3d 2.35.0 起）：成品 GLB 用照片的相機畫出來，和 8 張水平全身圖、8 張頭部放大圖比，先找出整個人物哪裡對不上，再依模型的關節分成頭、軀幹、上臂、前臂、手、大腿、小腿、腳。全身圖每一區對不上的面積佔人物 ≤ 1.5% PASS、> 2.5% FAIL；頭部放大圖的頭 ≤ 6% PASS、> 9% FAIL。差最多的 3 個角度標【這一輪先修】。對照圖 `parts_compare.jpg` ③ 五官逐項比（2.41.0）：正面／左前／右前放大圖的眼、眉、鼻、嘴，位置 ≤ 6 mm PASS、> 9 mm FAIL，形狀 ≤ 2.2 mm PASS、> 3.5 mm FAIL；左右側面放大圖的側臉線每段 ±4.5 mm 內 PASS、超過 ±7 mm FAIL。④ 衣物的邊界（2.41.0）：8 張水平全身圖，每件衣物的邊界離照片裡的邊界平均 ≤ 8 mm PASS、> 12 mm FAIL。⑤ 俯角、仰角 16 張的分區差異（2.41.0）：每一區 ≤ 3% PASS、> 4.5% FAIL。⑥ 手放下來的樣子（2.50.0，`pose_view.py`）：用成品的骨架把兩隻手臂放下，畫一張圖 `arms_down.jpg`；每隻手臂的肩膀、上臂、前臂，T 字站姿朝上的那一條（放下來是手臂外側）和同一段前面後面的平均比，差 ≤ 15／255 PASS、> 25／255 FAIL；手臂下面差 > 35／255 只提醒。⑦ 衣服（2.51.0，`clothes_check.py`，只看成品）：褲腳的邊繞腿一圈最高和最低差 ≤ 1 公分 PASS、> 2 公分 FAIL；大腿內側的亮度超出同一段腿其他地方的範圍 ≤ 12／255 PASS、> 20／255 FAIL。⑧ 姿勢（2.54.0，`pose_view.py`）：九個瑜伽姿勢，三角形的邊最多被拉長 ≤ 10 公分 PASS、> 15 公分 FAIL（破圖），附 `poses.jpg` |

每道關卡最後都印：`總結: N 個 FAIL, N 個 WARN, N 個 PASS，共 N 項`。各項門檻見[流程與驗收](Workflow-and-Validation.md)。

### 門檻在哪裡

每一條檢查的門檻、名字和白話說明都在 `body3d/checks.json`。檔案最上面的 `ease` 是整個流程的係數：1 是原來的門檻，2 是放寬兩倍；寫成 `[4, 2, 1]` 時，一級全過就自己換下一級。要單獨放寬某一條，改它的 `factor`。細節見[流程與驗證](Workflow-and-Validation.md#門檻在哪裡看在哪裡改)和[技術報告第 12 篇](https://wangchengyeh.github.io/Avatar/papers/12-every-check.html)。

### PASS / WARN / FAIL

| 結果 | 客戶頁寫法 | 意思 | 處理 |
| --- | --- | --- | --- |
| PASS | 通過 | 在完美照片 + 小餘裕的門檻內 | 不用處理 |
| WARN | 需複核 | 超出完美照片的範圍，但還不會直接造成模型或貼圖缺陷 | 結果包仍是好的。交付前逐項看過、寫進交付的訊息；同一項反覆出現或變多時，回頭修照片 |
| FAIL | 未通過 | 會直接造成重建缺陷（重影、接縫、錯位、變形），或規格錯誤 | 結果包是 `_FAIL`，一定要清掉。照片的 FAIL 只能重畫照片，不改門檻遷就照片 |

門檻只有一套：照片一律要先經 AI 修正才進來，門檻由完美合成照片（Luna `luna-v1.glb` 與舊測試模型，兩者都必須 0 FAIL／0 WARN）加小餘裕校準。要改門檻，先證明完美照片仍是 0 FAIL／0 WARN。

### 每個階段給客戶看什麼

客戶是內部客戶：每個階段都給圖和結果包，未通過與需複核照實列出，頁面全部中文。`client/index.html` 每一步開始與結束時更新（進行中每 20 秒自動重新整理），全部結束或停下時再完整產生一次（含 Blender 渲染的原圖對模型）。單獨產生：`python body3d/client_report.py PHOTOS OUT`。

| 階段 | 圖 | 客戶看什麼 |
| --- | --- | --- |
| 1 照片 | `01_photos.jpg`：33 張總覽（水平、俯角 30°、仰角 20°、頭部放大圖、俯視） | 人、髮型、服裝、表情對不對 |
| 2 重建 | `02_head_review.png`、`02_head_overlap.png` | 全身照和頭部放大圖的頭部是否一致 |
| 3 模型 | `03_preview.jpg`：正面、3/4、側面、背面渲染 | 整體外觀、比例、貼圖 |
| 4 成品驗收 | `04_body_compare.jpg`、`05_head_compare.jpg`：用照片的規格相機拍模型，左原圖、右模型 | 兩邊應該一樣：臉的朝向、五官、輪廓、顏色；剪影吻合度（平均 ≥ 92% 通過） |

### 已知限制

- 模板：預設是 MakeHuman（body3d 2.36.0）：身體、手指、骨架來自 MakeHuman（52 根骨頭），頭來自外殼。Blender 沒有 MakeHuman 擴充（MPFB）時，`run_all` 會自動從 Blender 官方擴充庫安裝；裝不了（例如沒有網路）才退回外殼流程（22 根骨頭、手是一塊），開頭會印出原因，`next_step.md` 也會寫。執行者不用自己處理，也不用停；看到「退回外殼流程」時照常跑完，並在回報裡提一句。兩種模板四道關卡都 0 FAIL 時都可交付；臉、頭髮、貼圖兩者相同。
- 檢查還沒涵蓋照片之間的中間角度（例如 0° 與 45° 之間）與擺姿勢後的貼圖：R31 的臉部接縫是在 App 裡才看到的，現在靠烘焙前的臉頰亮度、五官投影與相鄰頭部放大圖一致間接抓。
- 檢查還沒涵蓋網格自我穿插；Yoga2 看到斑點或摺痕時，先用 Blender 實際渲染確認（`verify_glb --renders` 的頭部圖用點去畫，會冒出假的小點）。
- Yoga2 的站姿、抬手截圖還沒自動化：由 AI 用瀏覽器開 Yoga2 匯入 GLB 後截圖。
