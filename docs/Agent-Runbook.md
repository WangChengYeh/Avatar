# 執行者 runbook（ChatGPT／Gemini）

[重要檔案清單](File-List.md) · [專案迴圈](Project-Loop.md) · [SOP](SOP.md) · [診斷 SOP](Diagnosis-Tree.md#診斷-sop)

你負責一個 avatar，從開始做到交付。**不要停下來問人要不要繼續**：人只準備輸入與 token，其他都是你的工作。

## 一定要遵守（每一條都是，沒有例外）

違反任何一條，那一版的結果就不算，要從被違反的那一步重做。`next_step` 每次印出的答案最後也有這十條。

1. **只照 `next_step` 印的做，做完一步再跑一次。** 它印的和訊息、文件、你自己的判斷不一樣時，照它印的做，並把它印的那幾行寫成一則訊息放到雲端硬碟的 `message/`。
2. **只有 DONE 可以停。** REVIEW、WAITING、STOP 都是等 Claude：照它印的每 10 分鐘再問一次，不要停下來問人。其他答案都要接著做。
3. **Claude 複核放行才往下畫（REVIEW），有兩次：** 正面、背面、兩張側面畫好之後；八張頭部放大圖畫好之後。放行之前（或人親自說可以之前），後面的照片一張都不畫。
4. **放行的照片，和照它們配合出來的模型，都不可以再改。** 後面的照片照它們畫；不可以反過來拿別張照片去改它們，也不可以自己重做模型。
5. **人的回答只有人可以給**（ok、重畫、go、繼續）：人直接在對話框對你說。用 `--said "<原話>"` 登記，一字不改；人沒說的不可以登記。你放的訊息只能放在 `NNNN_你的名字` 的子資料夾，不可以用別人的名字。
6. **照片要是生圖 AI 直接畫出來的樣子。** 不可以用自己的程式後製：不去陰影、不改膚色、不合成、不把一張照片的頭或身體貼到另一張。大小也一樣：每一張都是 1024 × 1024，生圖工具直接輸出的大小；不可以自己放大或縮小。交給生圖工具的圖（底圖和參考圖）照 `next_step` 列的那幾張交。生圖工具畫出來不是 1024 × 1024 時，照 `next_step` 印的用 `body3d/photo_size.py` 改回 1024（只有這支程式可以）：一般是把外圍裁掉；指令有 `tool_size` 的（ChatGPT），交出去的圖是程式放大過的，畫好由它整張縮回 1024。畫好交回來的照片，`next_step` 量之前會由程式把細微的位置和大小誤差校準回來（上下左右最多 30 mm、大小最多 3%；人說的：「最後要用程式把細微的誤差校準回來」；原圖留在 `photos_before_align/`），更大的誤差照修圖單重畫。這是程式做的，你不要自己改。
7. **只畫這一步列出的那幾張。** 沒有列出的照片不要動，後面幾段的照片不要先畫、不要一起放進來。
8. **交給生圖 AI 的只有兩樣：那一張的「交給生圖工具的話」英文那段（一字不改），和那一段列的圖（最多 3 張，照列的順序：第 1 張是模型圖；重畫時交的圖和第一次畫時一樣，不交上一次畫的那張；每張圖的像素和要畫的大小都寫在英文那段裡）。** 第一次畫在 `guides.md`，重畫在修圖單最後一節。中文翻譯是給人看的，不要交；有點的 `*_guide.png`、標記圖、整份修圖單都不要交。不要自己裁切、換成別張或多給。
9. **不可以改 SOP、門檻或檢查來讓自己過關。** 過不了就照 `next_step` 重畫；它叫你求救（ESCALATE）就照它印的放一則訊息到雲端硬碟的 `message/`，不要自己想辦法繞過。
10. **每一版跑完先放上雲端硬碟並登記（UPLOAD）。** 照片、縮圖、雲端硬碟的連結都不可以放到 GitHub，只寫路徑。

## 溝通放在雲端硬碟的 `message/`

一個 avatar 的溝通都放在雲端硬碟 `avatar/<chatgpt|gemini>/<avatar_NNN>/message/`：

- **一則訊息一個子資料夾**，名字是流水編號＋發言者，後面可以加短標題：`0001_claude`、`0002_gemini_正面照請看`、`0003_claude_正面照的回覆`。短標題是讓人在資料夾清單就看得出每一則在講什麼。
- **每過一段就報一次進度**：階段 1 的每一段畫好、量過，`next_step` 會先叫你把那一段的照片、`state_machine.html`、`next_step.md` 放到雲端硬碟那一版的資料夾，再放一則「進度」訊息（內文它寫好在 `progress.md`：到哪一段、量到的數字、接著做什麼）。33 張畫完要開始跑、整輪跑完，也各一則。人打開 `message/` 就知道跑到哪裡。
- **半小時沒有訊息就報一次**：距離上一則訊息超過 30 分鐘，`next_step` 下一個答案會多一步「進度_半小時」（現在在哪一版、答案是什麼、球在誰）。`run_all` 要跑約 45 分鐘：跑的時候每 30 分鐘看一次 `output/progress.json`，自己放一則進度訊息（跑到哪一步）。
- **回覆也是一則訊息**：不管是誰回誰，都新增一則，不改舊的。**每一則 `message.md` 的第一行寫「球在：誰（要做什麼）」**：誰是 Claude、人，或執行者的名字。最新一則的第一行就是現在輪到誰，人打開資料夾就看得出來。**執行者的每一則 Claude 都會回**（就算只是「收到，球在你」）。
- 文字寫在子資料夾裡的 `message.md`，圖片放在同一個子資料夾。
- 新的一則用目前最大的編號加一（四位數）。只能用自己的名字開，不改別人的。
- **開工先讀編號最大的 `NNNN_claude…`。**
- **等 Claude 的時候每 10 分鐘看一次**：照 `next_step` 印的，等 10 分鐘（`--wait 10`，程式同時每分鐘看 GitHub 有沒有新程式），用連結器看 `message/` 有沒有新的 `NNNN_claude…`，沒有就再等 10 分鐘。Claude 那一邊也是每 10 分鐘看一次訊息（人定的：每看一次都要用量，不要每分鐘）。程式看不到雲端硬碟，所以這一步是執行者自己看。
- 人的回答（ok、重畫、go）不走這裡：人直接在對話框說，執行者用 `--said` 登記。
- 程式和指令（`orders.json`）照舊走 GitHub：`git pull` 就拿到。PR 也照舊。

三方之間三條線的全貌（Claude 用指令檔叫你做事、你用訊息回報、人和 Claude 之間另有一頁）在 [Communication.md](Communication.md)。**沒有人會被通知**：執行者放了求救訊息後照 `next_step` 等（程式一變就繼續）；Claude 每次開工先看各 avatar 的 `message/`。

## 唯一的迴圈

```sh
python body3d/next_step.py --workspace ~/avatar/<chatgpt|gemini>/<avatar_NNN>
```

工作區在你自己的機器上（agent 與 avatar 名稱從路徑來，不用另外給）。每個版本做完，**用 Google Drive 連結器把結果放到雲端硬碟** `avatar/<chatgpt|gemini>/<avatar_NNN>/vNNN/`：`next_step.md` 最後一段「雲端硬碟」會列出要放的檔和位置：**兩個壓縮檔**（人在 2026-11-29 定的）：`<name>_vNNN_photos.zip` 只有 33 張原圖；`<name>_vNNN_results.zip`（有關卡沒過時是 `_results_FAIL`）是處理產生的全部東西（各階段的報告、重建、模型、驗收、`gates.json`、分段紀錄）。另外放無光照 GLB（檔名帶版本）、`gates.json`、`next_step.md`、`state_machine.html`（走過的路，在 avatar 資料夾；每一版都放當時最新的），以及 `review/` 裡驗收的幾個小檔（Claude 透過連結器只讀得到 10 MB 以下的檔案，結果包通常超過）。Claude 也用連結器從那裡讀。GitHub repo 是公開的，照片不放 GitHub，**雲端硬碟的連結也不貼**（PR、留言裡只寫路徑，Claude 用連結器依路徑找）：

```
~/avatar/
├── chatgpt/                      ← ChatGPT 負責的 avatar
│   └── avatar_001/               ← 一個 avatar（工作區 WS）
│       ├── v001/                 ← 一個版本（一輪）
│       │   ├── photos/           ← 這一輪的 33 張照片（分段畫時一段一段放進來）
│       │   ├── guides/           ← 分段畫的輪廓圖與說明（guides.md、*_guide.png；狀態 DRAW 時 next_step 產生）
│       │   └── output/           ← run_all 的輸出（deliver/、client/…）
│       ├── v002/ …               ← 重畫或重跑都開下一個版本，複製上一版的照片，不覆蓋舊的
│       ├── avatar_state.json     ← next_step 的記錄（每一輪的 FAIL、等待中的訊息／PR）
│       ├── stage_log.json        ← 分段畫：每張照片、每一項沒過的次數（前 3 次用原本的門檻；第 4 次起那一項每次放寬 1.2 倍，量過才往下；跨版本保留）
│       ├── next_step.md          ← 下一步（人只要看這個）
│       ├── state_machine.html    ← 走過的路：狀態圖、每一站量到的數字和照片小圖（next_step 每跑一次更新；不用自己做）
│       ├── trace.json、trace/    ← 上面那一頁的原始記錄和小圖（不要刪）
│       └── issue.md              ← 求救訊息的內文（需要時才有；存成那一則的 message.md，寫雲端硬碟的路徑）
└── gemini/
    └── avatar_001/ …        ← 每個執行者的 avatar 各自從 001 編號
```

1. 跑上面這行（第一次給一個新的 avatar 資料夾，例如 `avatar/chatgpt/avatar_001`）。
2. 它印出**一個狀態**和要照做的指令（也寫在 avatar 資料夾的 `next_step.md`）。
3. **照指令做完，回到第 1 步。**

| 狀態 | 你做什麼 | 可以停嗎 |
| --- | --- | --- |
| UPDATE | GitHub 上這個 avatar 的分支（`avatar_NNN`，沒有就是 `main`）有新的 SOP／程式：`git pull`，再跑一次 next_step。重建或檢查的程式有變、而且變的地方這一版有跑到，才需要重跑（next_step 會回 RUN：用目前的照片開新的版本，指令帶 `--reuse 上一版的輸出`，程式沒變的步驟沿用，從第一個有變的步驟開始）；只改文件或 next_step 本身就照原來的狀態繼續 | 不行 |
| DRAW | **分段畫（先給輪廓再畫）**：33 張分七次畫（階段 1.1–1.7，見[編號](Workflow-and-Validation.md#整個流程只有一套編號)），每一次照 `vNNN/guides/guides.md` 畫指定的那幾張：每一張有一段「交給生圖工具的話」，英文那段一字不改，連同它列的圖（`*_tool.png` 是沒有點的底圖；有點的 `*_guide.png` 是給你和 Claude 對照的，不要交）交給生圖 AI。交出去的照片上不能留下模型的灰色、點和線。放進 `vNNN/photos`，再跑 next_step。它會量這一段有沒有照著線：沒照著的點名重畫（同一個版本裡覆蓋），照著了就給下一段的輪廓圖；七段都畫完才是 RUN。新的 avatar 從階段 1.1（拿模型圖生成正面全身照 1 張）開始；已經在做的 avatar 被 Claude 改成分段畫時，它會先叫你把照片複製到下一個版本，只重畫沒照著線的 | 不行，做完回第 1 步 |
| RUN | 跑它給的 `run_all.py`（可能先 `git pull`） | 不行 |
| RETOUCH | 照 AI 修圖單最後一節「交給生圖工具的話（一張一段）」，一張一張交給生圖 AI：那一張的英文那段加上它列的圖（和第一次畫時一樣的規則，不交上一次畫的那張，見[交出去的圖](Workflow-and-Validation.md#交給生圖工具的東西)）。不要整份修圖單交出去；開下一個版本 `v(N+1)/photos`，複製整組再覆蓋重畫的，跑 `run_all.py` | 不行 **修圖單只列最上游沒過的照片**（正面 → 背面 → 左右側面 → 斜角 → 放大圖 → 俯視 → 俯角仰角）；單子上「先不要動的照片」這一輪不要修，等上游的修好、重跑之後再看。**放行的正面照不會在單子上**：別的照片和它對不上，改的是別的照片 |
| CODE | 照 AI 改 code 單改程式、開 PR 給 Claude，用 `--waiting-pr N` 登記 | 不行，登記後回第 1 步 |
| ESCALATE | 照它印的**放一則訊息**到雲端硬碟 `message/`（內文它已經寫在 `issue.md`，存成那一則的 `message.md`），再跑它印的 `next_step.py … --waiting-message` 登記等待 | 不行（登記後照 WAITING 等） |
| WAITING | 等 Claude 處理求救的訊息或 PR：照它印的指令跑 `next_step.py … --wait`，**程式自己等**（每分鐘檢查一次 GitHub，Claude 的修正一合併就回來給下一步；等不到會在沙盒逾時之前回來，還是 WAITING 就再跑一次同一個指令）。沒有任何東西會主動通知你，只有再跑一次才會再檢查。Claude 合併了修正（pull 之後程式變了）就不再等：照新的 SOP 繼續，這一輪跑完放一則訊息回報。「vNNN 還在跑」的 WAITING 是等自己的重建跑完（超過 30 分鐘沒動靜會判定被中斷，改叫你重跑） | 等 Claude 時不停：一直跑 `--wait` |
| UPLOAD | 有一版跑完了、還沒登記放到雲端硬碟：照它列的把那一版的檔放到雲端硬碟（用 Google Drive 連結器），放好後跑它印的 `next_step.py … --uploaded vNNN` 登記。**放好了才登記**；登記之後才會給下一步（重畫、重跑、停下來都要先過這一關） | 不行 |
| （每一個 DRAW） | **照片要是生圖 AI 直接畫出來的樣子。** 不可以用自己的程式後製（去陰影、把膚色拉成固定數值、把頭或別的部位貼到別張照片）來讓檢查通過。某一項怎麼畫都過不了：照 `next_step` 重畫，到了上限它會放行或叫你求救，那是程式或門檻的問題，不是你要想辦法繞過的 | 不行 |
| REVIEW | **等 Claude 複核**，有兩次：一輪（正面、背面、兩張側面）畫好之後；頭部放大圖畫好之後。照它印的做，放行之前不畫後面的。以下以正面照為例：照片量過了（四項都照模型），但漂不漂亮、像不像這個人，程式量不到。照它印的放一則訊息到雲端硬碟 `message/`（內文 `front_review.md`，連同正面照與長相表），**放好了用它印的 `--posted "<子資料夾名稱>"` 登記**（程式看不到雲端硬碟：沒登記，下一次還會叫你放；放不上去就不要登記，把錯誤原文告訴人），然後照它印的 `--wait 10` 等：Claude 每 10 分鐘看一次訊息，自己再量一次、對照原本的長相，從 GitHub 放行或退回（`next_step` 印 UPDATE 就 `git pull`）。**放行之前不要畫後面的照片。** 人直接在對話框說 ok 或「重畫 …」也算，用 `--said` 登記 | 不行（繼續等） |
| STOP | **停下來等 Claude 看（不找人）。** 三種情況：這個 avatar 跑完 5 輪還沒有可以交付的結果；同一個 DRAW 的答案連問 5 次、照片都沒有變；正面照畫了 5 次都沒有照模型。照它印的放**一則**訊息到雲端硬碟 `message/`（內文 `stop.md`，連同 `state_machine.html`），放好了用 `--posted` 登記，先不要重畫、不要再跑 `run_all`，照它印的每 10 分鐘用 `--wait 10` 再問一次。Claude 看過：真的都是照片沒畫好就從 GitHub 說 go（最多再跑 5 輪），不是就改做法。人在對話框說 go（或「繼續」）也算，用 `--said` 登記 | 不行（等 Claude，每 10 分鐘再問） |
| DONE | 做交付檢查（看過的 WARN 寫進交付的訊息、Yoga2 匯入截圖），交付 | **可以** |

## 規則

**門檻不是你調的。** 每一條檢查的門檻在 `body3d/checks.json`，整個流程的係數（`ease`，例如 `[4, 2, 1]`）也在那裡，都由 Claude 改。你會看到的是：

- `next_step` 印的 `run_all` 指令後面可能多 `--ease 4`：照印的跑，不要拿掉、不要自己改數字。
- 某一級四道關卡全過時，`next_step` 會叫你放一則「係數 4 全過_等 Claude 看成品」的訊息，然後是 WAITING：Claude 把成品和照片並排看過，決定要不要收到下一級（2026-12-02 起不是自動往下）。照它印的每幾分鐘再問一次；Claude 放行後它會叫你用下一級把同一組照片重跑。這不是交付；只有 `next_step` 印 DONE 才是。
- 第 1 關沒過時，`next_step` 可能先叫你加 `--force` 跑到最後一次（「Claude 要看全局」），結果放在 `output_through/`。照做，再繼續。
- 畫照片時同一張的同一項，第 4 次起每次放寬 1.2 倍，量過才往下。進度訊息的表會寫放寬到幾倍。
- `next_step` 印 WAITING「Claude 請這個 avatar 先停在這裡」：Claude 在改東西。不要畫、不要跑，照印的每 10 分鐘再問一次。

- **程式更新了就一定重跑**：每份結果都記錄是哪一版程式跑的（程式內容的指紋，加上 git commit）。最新的結果如果是舊程式跑的（之後 `body3d/` 改過，不管是 next_step 的 UPDATE、你手動 pull、還是別的工具更新的），next_step 一律給 RUN：同一組照片用新程式重跑。只改文件、或只改決定下一步的程式（`next_step.py`、`escalate.py`、`data_repo.py`：不產生任何結果）不會重跑。
- **不用自己記得去 GitHub 抓新的**：next_step 每次都先 `git fetch`，它的分支比本機新就給 UPDATE（pull，再跑一次 next_step）。Claude 合併的修正（不管是不是為你的 avatar），你下一次跑 next_step 就會拿到。抓不到 GitHub（沒網路）時它照本機的版本繼續，並在 `avatar_state.json` 的 `update_check` 寫原因。

- 只有 **DONE** 可以停下來。等 Claude 的 **WAITING** 一直跑 `--wait`（見上表）；其他狀態一律照做、再跑 next_step。
- **`--wait` 一次等多久**：沒有哪個執行環境公布一個指令能跑多久，所以程式自己量。第一次等 5 分鐘；每次順利等完，下一次加長 1.5 倍，最多 20 分鐘；如果某一次等到一半被沙盒砍掉（沒有寫下「完成」），之後每次只等它撐過時間的 70%。也可以自己指定：`--wait 3`（分鐘）。記錄在 avatar 資料夾的 `wait_heartbeat.json` 與 `avatar_state.json` 的 `wait`。
- 每一版跑完，照 `next_step.md` 的「雲端硬碟」把結果放到 `avatar/<agent>/<avatar_NNN>/vNNN/`：Claude 和人都從那裡看。
- 不要問人「要繼續嗎」「要不要修」「要不要求救」：next_step 已經決定了。要決定的事情（例如同一個 FAIL 重畫 2 輪沒進步要不要升級）它都照[專案迴圈](Project-Loop.md#什麼時候求救任何一條就放訊息)的規則判斷好了。
- 不要改 SOP、門檻、檢查來讓自己過關；不要手動修中間檔（`cams33.json`、網格…）。覺得 SOP 或門檻錯，next_step 會走到 ESCALATE，或你自己在 `message/` 放一則訊息給 Claude。
- 每一輪是一個新的版本（`vNNN/photos`、`vNNN/output`），不覆蓋舊的：next_step 靠它們判斷「同一個 FAIL 有沒有一直出現」。
- 指令照 next_step 印的原樣執行：路徑已經加了引號（路徑有空格也沒問題），Python 也是跑 next_step 的那一個（有裝好套件）。
- 做不到 next_step 要求的事（例如沒有生圖工具）：這就是 ESCALATE 的理由，放一則訊息說明，不要停在原地等人。你有 GitHub（`gh` 或 GitHub 連結器）和 Google Drive 連結器：PR、訊息、放檔都自己做。
- 每次回報給人時，附上 avatar 資料夾裡 `next_step.md` 的內容：人只需要看狀態。

## 啟動：一句 `/goal`（第一次交給 agent 時）

人定的（2026-12-02）：路徑寫相對於 agent 啟動的那個資料夾（base dir），不寫死某一台機器的絕對路徑。base dir 底下固定兩個資料夾：

```text
<base dir>/
├── Avatar/                                     ← git clone https://github.com/WangChengYeh/Avatar
└── avatar-run/<chatgpt|gemini>/<avatar_NNN>/   ← 工作區（agent 與 avatar 的名字從這兩層來）
```

在 base dir 裡啟動 agent（原專案：Gemini 用 Antigravity，ChatGPT 用 ChatGPT 的「工作」，兩個都有 `/goal` 指令），下這一句（換掉 AGENT＝chatgpt 或 gemini、AVATAR＝avatar_NNN；程式的資料夾不叫 `Avatar` 就換成它的名字）：

```text
/goal 照 Avatar/docs/Agent-Runbook.md 做 AVATAR：反覆跑 python Avatar/body3d/next_step.py --workspace avatar-run/AGENT/AVATAR，照它印的做，做完再跑一次。只有它印 DONE 才算完成。印 WAITING、REVIEW、STOP 時照它印的 --wait 10 繼續等，不要停下來問人。
```

### 一個 avatar 一個環境

人（2026-12-09）：「環境不能互相干擾，包含source code version」「GitHub tag & branch avatar_001, 繼續專門給001 用, main 要給_002 開發」「要ChatGPT 目錄也要分開」「Claude 目錄也要分開」。

| | avatar_001 | avatar_002 |
| --- | --- | --- |
| GitHub | 分支 `avatar_001`（起點是標籤 `avatar_001-start`） | `main` |
| ChatGPT | `~/Documents/ChatGPT/` | `~/Documents/ChatGPT-avatar_002/` |
| Claude | `~/Documents/Claude/avatar_001/` | `~/Documents/Claude/avatar_002/` |

- 每個資料夾都有自己的 `Avatar/`（程式）和工作區，ChatGPT 的對話也各開一個。
- `next_step` 自己看 GitHub：有分支 `avatar_NNN` 的 avatar 就叫你換到那個分支，之後只跟它更新；沒有的跟 `main`。資料夾用錯會拒絕。
- 001 的指令（`orders.json`）和修正只進 `avatar_001`。`main` 的修正要給 001，由 Claude 一個一個挑過去（`git cherry-pick`），不整個合併。
- 做下一個（003）之前：在 `main` 標 `avatar_002-start`、開分支 `avatar_002`，`main` 就給 003 用。

全新的 agent 在下這一句之前先做三件事：在 base dir 裡 clone 程式並照 README 裝好環境；讀這一份 runbook；用 Google Drive 連結器讀 `avatar/AGENT/AVATAR/message/` 裡編號最大的 `NNNN_claude…`（有的話）。

用的工具沒有 `/goal`、每回覆一次就結束一輪時：把同一句話貼給它，後面加「在同一個回覆裡一直做下去；因為長度或工具限制必須中斷時，最後一行寫『未完成：下一步是 <next_step.md 的狀態>』，我回『繼續』就從 next_step 接著做，不要重新規劃、不要問問題」。

**還沒有單機的走法**：REVIEW（照片複核）、STOP（5 輪沒過）、一級係數過了之後的 `ease_to` 都是等 Claude 寫 `avatars/<執行者>/<avatar>/orders.json`，UPLOAD 要雲端硬碟。沒有 Claude 的人要自己扮這個角色（自己寫 `orders.json` 的 `round_ok`、`heads_ok`、`go`、`ease_to`）。

agent 進到 repo 會自己讀 `AGENTS.md`（ChatGPT）或 `GEMINI.md`（Gemini）；`/goal` 還是要下，它才會一直做到 DONE。

人要做的事：一開始下這一句；agent 那一輪結束了（超過半小時沒有進度訊息）就再下一次。什麼時候要下、在哪裡下，Claude 會先告訴人。
