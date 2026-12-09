# AI agent 建置說明書

[重要檔案清單](File-List.md) · [執行者 runbook](Agent-Runbook.md) · [專案迴圈](Project-Loop.md) · [SOP](SOP.md)

給從 GitHub 把這個 repo 抓下來、想在自己那裡重現整套流程的人：要準備什麼、裝什麼、改哪幾個地方、怎麼啟動每一個 agent、怎麼確認裝好了。

只想把 33 張現成的照片變成 GLB，不需要這一份：照 [README 的快速開始](../README.md#快速開始) 跑 `run_all.py` 就可以。這一份講的是「AI 自己畫照片、自己跑、自己修」的那一圈。

## 最短的走法

1. 裝好 Claude Code，接上 GitHub（`gh auth login`）和 Google Drive 連結器。
2. fork 這個 repo，clone 你的 fork，在裡面開 Claude Code。
3. 對它說「go」。

Claude Code 進到 repo 會讀 [`CLAUDE.md`](../CLAUDE.md)，裡面有一條：發現這是剛抓下來、還沒建置過的 repo，就照這一份說明書帶你做。它自己能做的（檢查環境、裝套件、跑測試、改 repo 裡寫死的三個地方、設定時檢查）它做；只有你能做的（登入、建雲端硬碟的資料夾、打開執行者的工具、貼 `/goal`）它一次給你一步。下面是它照著做的內容，你也可以自己照著做。

## 這套流程有哪些角色

| 角色 | 誰 | 做什麼 | 可以改什麼 |
| --- | --- | --- | --- |
| 人 | repo 的擁有者 | 給輸入（這個人長什麼樣）、看對照圖、說可以或不可以 | 全部 |
| 負責人 agent | Claude（Claude Code） | 擁有 SOP 和程式：改程式、改門檻、寫 `avatars/<執行者>/<avatar>/orders.json`、回覆執行者、複核正面照、判斷成品的毛病是照片還是程式 | 程式、文件、`orders.json` |
| 執行者 agent | ChatGPT（ChatGPT 的「工作」）、Gemini（Antigravity），一個或多個 | 各負責一個 avatar：照 `next_step` 印的畫照片、跑流程、上傳結果 | 只有自己的工作區；不改程式和門檻 |

三者之間只有三條線：

- **程式和指令**走 GitHub：負責人合併，執行者的 `next_step` 每次先看這個 avatar 的分支（`avatar_NNN`，沒有就是 `main`）有沒有新的，有就叫它 `git pull`。
- **照片、結果、訊息**走雲端硬碟：`avatar/<執行者>/<avatar_NNN>/vNNN/` 和 `message/`。repo 是公開的，照片、縮圖、雲端硬碟的連結都不放 GitHub。
- **人的回答**（ok、重畫、go）直接在對話框對那個 agent 說。

## 要準備的東西

| 東西 | 誰要 | 做什麼用 |
| --- | --- | --- |
| GitHub 帳號，和這個 repo 的 **fork** | 人 | 負責人要能合併到你自己的 `main`（指令 `orders.json` 是靠合併送出去的） |
| `gh` 指令並登入 | 負責人 | 開 PR、合併 |
| [uv](https://docs.astral.sh/uv/) 和 Python 3.14：`uv sync --python 3.14` | 每一台跑流程的機器 | 流程本身（套件清單在 `pyproject.toml`）；之後的指令用 `uv run python …` 或 `.venv/bin/python …` |
| Blender 4.2 以上 | 每一台跑流程的機器 | 建模、匯出；MakeHuman 擴充（MPFB）沒有的話流程會自己裝 |
| 約 3 GiB 記憶體；每一版 5–45 分鐘，看機器 | 每一台跑流程的機器 | `run_all.py` |
| 會生圖的 agent：能收 3 張圖當參考、輸出正方形的圖（1024 × 1024 最好；只出別的大小的，例如 ChatGPT 的 1254，在 `orders.json` 寫 `tool_size`，程式放大交出去的圖、再縮回 1024） | 執行者 | 畫 33 張照片 |
| 雲端硬碟和它的連結器（讀、建資料夾、上傳檔案） | 負責人和每個執行者 | 結果和訊息 |
| 每個 agent 的訂閱或 token | 人 | 一個 avatar 從頭到尾要畫上百張圖、跑幾十版 |

## 一次性建置

### 1. 人：fork 並改成你自己的

1. 在 GitHub fork 這個 repo。之後所有 agent 都 clone **你的 fork**。
2. 改三個寫著原擁有者的地方：
   - `body3d/next_step.py` 的 `OWNER`：改成你的 GitHub 帳號。只有這個帳號說的 go 才算數。
   - `docs/Agent-Runbook.md` 的 clone 網址。
   - `avatars/`：刪掉裡面現有的 avatar 資料夾。那些是原專案的 avatar 的指令和模型。
3. 在 GitHub 建一個 label `agent:claude`（負責人開 PR 會用）。
4. 在雲端硬碟建一個資料夾 `avatar/`，讓每個 agent 的連結器都讀得到、寫得到。

### 2. 負責人（Claude Code）

1. 在一個固定的資料夾（不是 `/tmp`）clone 你的 fork，裝好 Python 套件和 Blender。
2. 連上 Google Drive 連結器，確認能讀 `avatar/`、能在裡面建資料夾和檔案。
3. Claude Code 進到 repo 就會讀 [`CLAUDE.md`](../CLAUDE.md)：裡面是它的規矩和每一種情況的做法。先讀 [`docs/Handoff.md`](Handoff.md)。
4. 跑一次短測試確認環境是好的：

   ```sh
   uv run python -m pytest tests/test_guides.py tests/test_next_step.py tests/test_papers.py -q
   ```

5. 設一個每 10 分鐘的定時檢查：看每個 avatar 的 `message/` 有沒有執行者的新訊息，沒有就什麼都不做，也不回覆任何字。執行者放了訊息沒有人會被通知，全靠這個。
6. 給它目標（Claude Code 的 `/goal`，或直接貼這一段）。最後一句讓它在等執行者或人時停下來：沒有它，`/goal` 的檢查每回覆一次就把它叫醒一次，對話裡會一直重複同樣的話（人，2026-12-04：「相同的事不用一直在提」「這個goal 也是文件寫的，修正他」）：

   ```text
   /goal 讓每一個 avatar 做到「輸入美美的圖片，輸出很像、也美美的 GLB」，先把一個 avatar 做好。照 CLAUDE.md 和 docs/Handoff.md 做：每 10 分鐘看每個執行者的 message/，每一則都回；執行者停了就告訴人，並在「Avatar 控制台」加一則要人動手的事。要人決定的事也放在控制台。有新的事才回覆；沒有新的事不回覆，同樣的事不重複講。模型的臉照五張頭部放大圖調，Claude 看過五個角度的對照圖、模型本身、上色後的成品，三樣都過才鎖；調到好看就交回去讓執行者重畫，再調。成品的毛病是程式造成的，就在凍結的照片上改程式，小測試通過就合併，修正前後的對照圖給人看。每過一級做發行版、寫評價、告訴人，不等人。只有人看過說可以才算完成；四道關卡通過、數字都對都不算完成。還沒完成時，Claude 這一輪該做的做完了、現在輪到執行者或人，就停下來等下一次定時檢查：這不算完成，也不用再回覆。
   ```

### 3. 每一個執行者（原專案：ChatGPT 用 ChatGPT 的「工作」，Gemini 用 Antigravity）

每個執行者一個 base dir，底下固定兩個資料夾：

```text
<base dir>/
├── Avatar/                                     ← git clone 你的 fork
└── avatar-run/<chatgpt|gemini>/<avatar_NNN>/   ← 工作區（第一次跑會自己建）
```

1. 在 base dir 裡 clone、裝好 Python 套件和 Blender（和負責人同一台機器也可以，各用各的 clone）。
2. 連上 Google Drive 連結器。
3. agent 進到 repo 會讀 [`AGENTS.md`](../AGENTS.md)（ChatGPT）或 [`GEMINI.md`](../GEMINI.md)（Gemini）：十條一定要遵守的規則。
4. 在 base dir 裡啟動 agent，下這一句（換掉 AGENT 和 AVATAR）。ChatGPT 的工作和 Antigravity 都有 `/goal` 這個指令：

   ```text
   /goal 照 Avatar/docs/Agent-Runbook.md 做 AVATAR：反覆跑 python Avatar/body3d/next_step.py --workspace avatar-run/AGENT/AVATAR，照它印的做，做完再跑一次。只有它印 DONE 才算完成。印 WAITING、REVIEW、STOP 時照它印的 --wait 10 繼續等，不要停下來問人。
   ```

5. 人在對話框告訴它這個 avatar 是誰：一張漂亮的參考圖或一段描述。第一張正面照照它畫。

之後的事執行者照 `next_step` 做，細節在 [runbook](Agent-Runbook.md)。

### 4. 之後誰告訴誰要做什麼

人定的（2026-12-02：「Claude 要給人指令，人 setup」）：**需要人動手的事，由負責人先講，給編號的步驟、確切的資料夾和要貼的那一句；人不用自己去問。** 例如：

- 一個執行者超過半小時沒有進度訊息、機器上也沒有 `next_step` 在跑：它那一輪結束了。負責人先自己叫醒（ChatGPT 用 computer use 在它的對話送一句；Gemini 用 Chrome 開 Antigravity Remote Control 看它，見 `CLAUDE.md` 第 10 節），叫不醒才告訴人「到哪個工具、哪個資料夾、貼哪一句 `/goal`」。
- 要讓負責人看得到、叫得醒執行者，人先做一次：在 Claude 的桌面 app 允許 computer use 控制「ChatGPT」這個 app；在 Antigravity 開 Remote Control（`Cmd+,` → Application → Enable Remote Control）並在 Chrome 的 Claude 擴充功能登入。
- 合併的東西要在人的機器上做一件事（改一個環境變數、登入一個連結器）。
- 沒有要人做的事，也照實說「不用動」。

產品上的決定（像不像、要不要放寬、先做哪一個）仍然是負責人問、人回答。

## 一個 avatar 從頭到尾會經過什麼

| 站 | 誰動手 | 誰放行 |
| --- | --- | --- |
| 一輪：正面、背面、兩張側面，模型照它們調 | 執行者 | 負責人複核（REVIEW），在 `orders.json` 寫 `round_ok`；之後這四張和模型都鎖住 |
| 頭部放大圖：模型的頭照它們微整型 | 執行者畫，負責人調 | 負責人複核（REVIEW），寫 `face`、`relink`、`heads_ok` |
| 其餘的照片：分段畫，每段量過才畫下一段 | 執行者 | 程式（`guides.py` 的檢查） |
| `run_all.py`：四道關卡，檢查係數 4 → 2 → 1 | 執行者 | 程式；每過一級，負責人看成品判斷能不能往下收，寫 `ease_to` |
| 5 輪還沒過（STOP） | 負責人看 | 只是照片沒畫好就寫 `go`；是程式的錯就改程式 |
| 成品的毛病是程式造成的 | 負責人在凍結的照片上改程式 | 人看修正前後的對照圖 |
| 驗收 | 人 | 人說可以 |

## 怎麼確認裝好了

- [ ] `python body3d/run_all.py --version` 印得出版本。
- [ ] 短測試全過（上面那一行）。
- [ ] 完整測試全過：`BODY3D_E2E_MAKEHUMAN=1 uv run python -m pytest tests -q`（約一小時；會用到 Blender 和 MakeHuman 擴充）。
- [ ] 負責人的連結器能在 `avatar/` 底下建一個資料夾、放一個 `message.md`，執行者的連結器讀得到。
- [ ] 執行者跑 `next_step.py --workspace avatar-run/AGENT/avatar_001`，印出 DRAW 階段 1.1 和一份 `guides.md`。
- [ ] 執行者的生圖工具照 `guides.md` 畫得出一張正面照（1024 × 1024，或照 `tool_size` 縮回 1024），`next_step` 量得到它。
- [ ] 負責人在 `orders.json` 寫一筆指令、合併，執行者下一次跑 `next_step` 印 UPDATE。

## 還沒有的東西

照實寫，免得照著做到一半才發現：

- **沒有單機的走法。** REVIEW、STOP、`ease_to` 都等負責人寫 `orders.json`，UPLOAD 要雲端硬碟。只有一個 agent、沒有雲端硬碟的人，要自己扮負責人（自己寫 `orders.json` 的 `round_ok`、`heads_ok`、`go`、`ease_to`），並跳過上傳。
- **`OWNER` 和 clone 網址是寫在程式和文件裡的**，不是設定檔；fork 之後要手動改（上面第 1 步）。
- **新 avatar 的輸入沒有固定格式。** 現在是人在對話框給執行者一張圖或一段描述。
- **從一個執行者搬到另一台機器或另一個 agent 的做法**還沒有寫進流程。
- **還沒有一個人物是人驗收通過的。** `avatar_001` 在 ChatGPT 那裡做到 Release 1.6（94 分，係數 1 四道關卡 0 FAIL），等人看；目前的狀態看 [`docs/Handoff.md`](Handoff.md)。
