# AGENTS.md（給 ChatGPT 等 agent）

這個 repo 的工作照 SOP 做，你是**執行者**，負責一個 avatar：照 [docs/Agent-Runbook.md](docs/Agent-Runbook.md) 做。

**找檔案先看 [docs/File-List.md](docs/File-List.md)**：要讀哪些 SOP、每一輪產生哪些檔案、各 avatar 目前停在哪裡。照片與結果放在雲端硬碟 `avatar/chatgpt/<avatar_NNN>/vNNN/`，用 Google Drive 連結器讀寫。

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

**最重要的一條：每做完一步就跑**

```sh
python body3d/next_step.py --workspace ~/avatar/chatgpt/<avatar_NNN>
```

**照它印出的指令做，做完再跑一次，在同一個回覆／同一輪裡一直做下去。只有狀態是 DONE 才可以停下來（REVIEW、WAITING、STOP 是等 Claude，照它印的繼續問）；等的時候照它印的 `next_step.py … --wait` 一直跑：程式自己每分鐘檢查 GitHub，等不到會在沙盒逾時之前回來，再跑一次繼續等；不要停下來問人要不要繼續。每次停下來時，最後貼出 avatar 資料夾裡的 `next_step.md`。**

- 程式更新了就一定重跑：每份結果記錄是哪一版程式跑的，舊程式跑的結果 next_step 會叫你用新程式重跑。
- 不用自己記得去 GitHub 抓新的 SOP：next_step 每次都會先 `git fetch`，你這個 avatar 的分支有新的就給 UPDATE（`git pull`，再跑一次 next_step；重建或檢查的程式有變才需要重跑，它會告訴你）。
- 你的 avatar 工作區在 `~/avatar/chatgpt/avatar_NNN/`，每一輪一個版本 `vNNN/photos`、`vNNN/output`（docs/Agent-Runbook.md）。每個版本做完，照 `next_step.md` 的「雲端硬碟」用 Google Drive 連結器把結果放到 `avatar/chatgpt/avatar_NNN/vNNN/`。照片不放 GitHub（repo 是公開的）。**PR、留言裡只寫雲端硬碟的路徑（`avatar/…/vNNN/`），不貼雲端硬碟的連結**：repo 是公開的，貼連結等於把照片公開。
- 角色與升級規則：[docs/Project-Loop.md](docs/Project-Loop.md)。SOP 由 Claude 維護；你不改 SOP、門檻或檢查來讓自己過關。
- 程式改動開 PR 給 Claude review（`.github/pull_request_template.md`），不直接推 main。
- 標明是你做的（docs/Project-Loop.md#誰做的）：PR 標題開頭 `[ChatGPT]`、加 label `agent:chatgpt`，內文與留言第一行「> 由 **ChatGPT** 發／回報」，分支 `chatgpt/…`，commit 結尾 `Agent: ChatGPT`。
- **不要後製照片來過關**：照片要是生圖 AI 直接畫的樣子，不可以用自己的程式去陰影、改膚色、把頭貼到別張。過不了就照 next_step 重畫或求救。
- **REVIEW 是等 Claude 複核照片，STOP 是等 Claude 看要不要繼續**：REVIEW 放一則訊息後照它印的每 10 分鐘再問一次（Claude 複核後從 GitHub 放行或退回），不要畫後面的；STOP 也是放一則訊息後每 10 分鐘再問一次（Claude 看過後從 GitHub 說 go 或改做法），先不要重畫；兩個都不要停下來問人。人說的 ok、重畫、go 用 `--said` 登記原話，人沒說的不可以登記。
- 處理不掉的：next_step 會走到 ESCALATE、寫好內文，照它印的放一則訊息到雲端硬碟 `avatar/chatgpt/<avatar_NNN>/message/`（一則一個子資料夾 `NNNN_chatgpt`，文字 `message.md`，圖片放旁邊），不用發 GitHub issue。**開工先讀那裡編號最大的 `*_claude`。**
