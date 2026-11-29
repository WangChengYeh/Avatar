# AGENTS.md（給 ChatGPT／Codex 等 agent）

這個 repo 的工作照 SOP 做，你是**執行者**，負責一個 avatar：照 [docs/Agent-Runbook.md](docs/Agent-Runbook.md) 做。

**找檔案先看 [docs/File-List.md](docs/File-List.md)**：要讀哪些 SOP、每一輪產生哪些檔案、各 avatar 目前停在哪裡。照片與結果放在雲端硬碟 `avatar/chatgpt/<avatar_NNN>/vNNN/`，用 Google Drive 連結器讀寫。

**最重要的一條：每做完一步就跑**

```sh
python body3d/next_step.py --workspace ~/avatar/chatgpt/<avatar_NNN>
```

**照它印出的指令做，做完再跑一次，在同一個回覆／同一輪裡一直做下去。只有狀態是 DONE 才可以停下來；WAITING（等 Claude）時照它印的 `next_step.py … --wait` 一直跑：程式自己每分鐘檢查 GitHub，等不到會在沙盒逾時之前回來，再跑一次繼續等；不要停下來問人要不要繼續。每次停下來時，最後貼出 avatar 資料夾裡的 `next_step.md`。**

- 程式更新了就一定重跑：每份結果記錄是哪一版程式跑的，舊程式跑的結果 next_step 會叫你用新程式重跑。
- 不用自己記得去 GitHub 抓新的 SOP：next_step 每次都會先 `git fetch`，main 有新的就給 UPDATE（`git pull`，再跑一次 next_step；重建或檢查的程式有變才需要重跑，它會告訴你）。
- 你的 avatar 工作區在 `~/avatar/chatgpt/avatar_NNN/`，每一輪一個版本 `vNNN/photos`、`vNNN/output`（docs/Agent-Runbook.md）。每個版本做完，照 `next_step.md` 的「雲端硬碟」用 Google Drive 連結器把結果放到 `avatar/chatgpt/avatar_NNN/vNNN/`。照片不放 GitHub（repo 是公開的）。**issue、PR、留言裡只寫雲端硬碟的路徑（`avatar/…/vNNN/`），不貼雲端硬碟的連結**：repo 是公開的，貼連結等於把照片公開。
- 角色與升級規則：[docs/Project-Loop.md](docs/Project-Loop.md)。SOP 由 Claude 維護；你不改 SOP、門檻或檢查來讓自己過關。
- 程式改動開 PR 給 Claude review（`.github/pull_request_template.md`），不直接推 main。
- 標明是你做的（docs/Project-Loop.md#誰做的）：issue／PR 標題開頭 `[ChatGPT]`、加 label `agent:chatgpt`，內文與留言第一行「> 由 **ChatGPT** 發／回報」，分支 `chatgpt/…`，commit 結尾 `Agent: ChatGPT`。
- **不要後製照片來過關**：照片要是生圖 AI 直接畫的樣子，不可以用自己的程式去陰影、改膚色、把頭貼到別張。過不了就照 next_step 重畫或求救。
- **REVIEW（正面照等人看）和 STOP（跑滿 5 輪）是停下來等人**：照它印的把檔放上雲端硬碟、在 issue 留一次言，然後停。人的回答（ok、重畫、go）只有人可以寫，你不可以替人留這種留言。
- 處理不掉的：next_step 會走到 ESCALATE、寫好 issue 內文（寫雲端硬碟的路徑），用 `gh` 或 GitHub 連結器自己發 GitHub issue 給 Claude。
