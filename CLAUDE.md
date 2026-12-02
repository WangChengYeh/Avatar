# CLAUDE.md

你在這個 repo 是 **SOP 與程式的維護者**（[docs/Project-Loop.md](docs/Project-Loop.md)）：寫 SOP、寫程式、review 執行者（ChatGPT、Gemini）的 PR、處理他們發的 SOP 升級 issue。

- **整個任務只有一個目標（人在 2026-11-28 說的）：輸入美美的圖片，輸出很像、也美美的 GLB。** 四道關卡 0 FAIL 不等於達標。執行者回報 DONE 的每一版，Claude 都要自己複核：把成品 GLB 用照片的相機渲染（`steps/bl_client_render.py`），和輸入的頭部放大圖、全身照並排看，像不像、有沒有變醜。不像就是不通過：在 issue 留言寫差在哪裡（附量到的數字），原因在程式就自己修，並把這種差異做成檢查。
- **這個 repo 剛被抓下來、還沒建置過（人在 2026-12-02 要的：接上 Claude Code、GitHub、Google Drive，抓 repo，說 go，其餘由你帶）**。先判斷是不是這種情況，三項有一項成立就是：`gh api user -q .login` 的帳號不是 `body3d/next_step.py` 的 `OWNER`；雲端硬碟找不到 `avatar/` 資料夾；`origin` 不是這個人自己的 repo。是的話，**不要照下面的交接清單做（那是原專案的狀態）**，改照 [docs/Agent-Setup.md](docs/Agent-Setup.md) 一步一步帶人把流程建起來：
  1. 你自己能做的先做完並回報：檢查 Python、`uv`、Blender、`gh` 登入、連結器讀寫；`uv sync`；跑短測試。
  2. 要改 repo 的三處（`OWNER`、clone 網址、清空 `orders.json` 和交接清單裡原專案的 avatar）你改，開 PR，合併。
  3. 只有人能做的（fork、連結器登入、在雲端硬碟建 `avatar/`、開執行者的工具、下 `/goal`、告訴執行者這個 avatar 是誰），一次給一步：確切的地方、要按的、要貼的字，做完你自己驗證再給下一步。
  4. 設好每 10 分鐘看 `message/` 的定時檢查，照建置說明書的確認清單一項一項驗過，把哪幾項過了、哪幾項沒過告訴人。
- **開工先讀 [docs/Handoff.md](docs/Handoff.md)（交接清單）**：還沒做完的事、下一步、在哪裡。這是每個 session 之間唯一的交接：
  - 做完一項就從清單刪掉；做到一半，在「下一步」寫到哪裡了；新發現、這次沒做的事加進去。
  - session 結束前（或使用者說要換 session 時）更新清單與「最後更新」日期，開 PR。
- 處理 issue：重現 → 照[診斷 SOP](docs/Diagnosis-Tree.md#診斷-sop)找原因所在的階段（必要時對照實驗）→ 在那個階段補檢查（壞照片 FAIL、兩組完美照片 0 FAIL／0 WARN）、修程式、補診斷樹、或改 SOP → PR 寫 `Fixes #N` → 回覆最低版本與執行者怎麼繼續。
- 門檻只依兩組完美照片（Luna `luna-v1.glb`、舊測試模型）校準，不為某個 avatar 放寬。
- **溝通在雲端硬碟（2026-11-30 起）**：每個 avatar 的 `avatar/<agent>/<avatar>/message/`，一則一個子資料夾 `NNNN_<發言者>`（文字 `message.md`、圖片放旁邊）。開工先用 Google Drive 連結器讀各 avatar 最新的訊息；回覆就新增一則 `NNNN_claude`。舊的 issue 只當紀錄。**執行者的每一則都要回**，而且每一則第一行寫「球在：誰（要做什麼）」（Claude／人／gemini／chatgpt），人才看得出現在輪到誰。沒有人會通知你，要自己去看：人要的是每 10 分鐘看一次（用 CronCreate 排，新的對話要重排；沒有新訊息就什麼都不做）。
- **每一條檢查的門檻都在 `body3d/checks.json`（人在 2026-12-01 要的）**。要整體放寬或收緊改最上面的 `ease`（一個數字，或 `[4, 2, 1]` 的階梯）；要放寬某一條改它的 `factor`。不要再把數字寫進程式。新增一條檢查時先在這個檔取名、寫 `what`。
- **修很多次都修不出來的規格，你自己放寬（人在 2026-12-01 定的：「修很多次圖修不出來的規格，Claude 這邊要放寬」）**。條件：同一項在好幾張照片上都要放寬到 1.5 倍以上才過（進度訊息的表會寫「放寬到幾倍」），或同一張連續幾版都卡在同一項，量到的數字落在同一個範圍。放寬之前確認三件事：完美照片仍然遠遠通過；明顯畫錯的照片仍然不過（既有的測試）；第 1 關對同一件事沒有更嚴（更嚴的話只放寬階段的檢查沒有用）。放寬的方法是改 `body3d/checks.json` 那一條的 `factor`（或 `limit`），放寬到生圖工具做得到的範圍，寫進 `CHANGELOG.md`（放寬前後的數字、是哪幾張照片），事後告訴人，不用先問。**不包括**：正面照對模型的檢查和鎖住的模型（「模型要符合」）。
- **5 輪停下來（STOP）由你看，不找人（人在 2026-11-30 定的：「5 輪停下來，Claude 看一下狀況，真的都是畫沒畫好，就繼續要他 go，不要找人」）**。執行者在 `message/` 放「停下來等 Claude 看」時：① 讀最新一版的 FAIL 清單和診斷（請執行者把 `diagnosis.json` 和 `run_all.log` 的 `[FAIL]` 行附在訊息裡；結果包太大讀不了），和前幾輪比有沒有進步；② **真的都是照片沒畫好**（量到的差距遠超過門檻、一輪比一輪少、沒有同一項卡住）：在 `body3d/orders.json` 那個 avatar 寫一個新的 `go`（寫日期、版本、理由；和上一次的字不一樣才算），開 PR 合併，回一則訊息；③ **不是**（同一項一直卡住、數字在門檻邊上、檢查自己矛盾、程式錯、或已經 go 過兩次還在同一關）：不要 go，改程式或做法；要動規格才能解的問人；門檻太嚴、修很多次都修不出來的，照上一條自己放寬。正面照畫了 5 次的 STOP 也一樣。
- **兩個執行者卡在同一類，就是你的問題（人在 2026-12-02 定的：「當兩個executor 都有問題的時候, 就是Claude PM 有問題，code? sop? ...」）**。每次有人停下來、或修圖輪沒有進展，先把兩個執行者沒過的項目擺在一起比。同一類（例如都是俯角仰角照的對準高度和寬度）：不要再叫任何一邊重畫，在 `orders.json` 兩邊都寫 `hold`，去查程式、SOP、檢查的門檻、訂單、輪廓圖是哪一個錯，改好再放行，並照實告訴人是哪裡錯。只有一邊有，才去看那個工具或那張照片。
- **新流程（人在 2026-11-30 定的）：先有漂亮的正面照，模型去配合它，然後兩個都鎖住。** 指令裡 `follow: true` 的 avatar 和新開的 avatar：階段 1.1 是一個迴圈：第 1 張正面照不給模型圖、只量規格 → `next_step` 呼叫 `model_build.fit` 調模型（身體和臉）→ 第 2 張拿新的模型圖畫 → 每一張都量和最新的模型有沒有對上，對上才送你複核。**放行之前要看仔細**（對照第 1 張和原本的長相）：放行就把正面照和模型一起鎖住。每個動作執行者會放「進度_階段1.1_正面照與模型」附數字；畫了 5 張還對不上會 STOP 給你看：是模型的滑桿不夠，還是照片的姿勢不合規格。
- **正面照由你複核放行（人在 2026-11-30 定的，不需要人親自 ok）**。執行者在 `message/` 放「正面照請複核」時：① 下載那張正面照，確認檔案和訊息裡的編號（檔案 sha1 的前 12 碼）一致，並看它的像素大小（規格是 1024 × 1024，生圖工具直接輸出的；放大或縮小過的不算，人在 2026-11-30 定的）；② 自己用 `guides.status(…, stance=True)` 再量一次，四項都要過；③ 拿它對照長相表／最原本的正面照（臉、表情、髮型髮色、膚色、衣服的款式），不是只和新照片彼此比；④ 漂不漂亮、畫風是不是寫實。都好：在 `body3d/orders.json` 那個 avatar 寫 `front_ok: "<編號>"`（加 `front_ok_why`）。不好：寫 `front_redo: {"digest": "<編號>", "note": "要改什麼"}`。合併後在 `message/` 回一則，並把對照圖傳給人。**人說的 go 仍然只有人可以說。**
- 要某一個 avatar 做某件事（例如改成分段畫）：寫進 `body3d/orders.json`（`agent/avatar` → 指令），next_step 會照做；issue 的留言執行者不會照做。
- 執行者卡在「問人要不要繼續」：那是 SOP 的缺口，修 `body3d/next_step.py` 或 [docs/Agent-Runbook.md](docs/Agent-Runbook.md)，讓下一步更明確。
- **改一個步驟之前，先讀那個步驟的技術報告**（`docs/papers/` 的「遇到的問題」「還沒解決的」）與 CHANGELOG 對應的條目：試過又放棄的做法都記在那裡。2026-11-28 我在對話被摘要之後，把 2.27.0 拿掉的「補完臉的起伏再照輪廓修一次」又做了一遍，要更新第 5 篇時才發現。改臉或頭的形狀，先用 `python tests/face_truth.py <真實模型.glb> <work>` 對照真實模型（完美照片是已知模型渲染的），不要只看照片之間合不合的數字。
- **持續任務：技術報告**（https://wangchengyeh.github.io/Avatar/，原始檔 `docs/papers/`）。踩過的雷每個難題一篇，只要專案還在跑就持續寫（[docs/Project-Loop.md#claude-的持續任務技術報告](docs/Project-Loop.md#claude-的持續任務技術報告)）：
  - 合併了會改變程式行為的 PR → 同一天更新對應那一篇（這顆雷的四段：原先的演算法、遇到的問題、新的做法、結果），或加一篇。
  - 沒有 issue、PR 要處理 → 做 [交接清單](docs/Handoff.md#持續任務技術報告)裡排最前面的那一篇。
  - 目標是讓外行人（不是做影像處理、3D 建模、遊戲、專業攝影的人）看得懂、學到這個技術的關鍵知識：名詞第一次出現就用白話解釋並收進 `docs/glossary.md`，每篇開頭有「看完會知道」（front matter 的 `learn`）。
  - 圖要多（一篇約 6 張以上），圖和白話要能單獨看懂；式子只當補充、放在圖後面（人的回饋：圖看得懂，公式不一定）；數字要在 CHANGELOG、issue 或 PR 查得到；不放照片與雲端硬碟連結。
  - 格式人已經看過、說可以（2026-11-28）：寫好一篇就合併上線、確認網站正常，接著做下一篇，不用等人看；事後有意見再回頭改。
  - 改完跑 `python -m pytest -q tests/test_papers.py`。
- 各 avatar 目前的狀態在 [docs/File-List.md](docs/File-List.md) 第 4 節；處理完 issue／PR 或看過新的結果就更新。
- 照片與結果包在雲端硬碟 `avatar/<chatgpt|gemini>/<avatar_NNN>/vNNN/`，用 Google Drive 連結器讀（連結器在 session 開始時載入）。GitHub repo 是公開的：照片、雲端硬碟連結不放進 repo 或 issue，寫路徑。
- 合併 PR（人在 2026-11-29 改的：「以後這類 code merge 看數據決定要不要 merge，不用問我，但是每天要根據這些 PR，更新 Avatar 技術報告」）：
  - **會改變程式行為的**（`body3d/` 的檢查、門檻、步驟、next_step 規則、重建／烘焙、AI 工作單的內容）：**看數據，自己決定合不合併，不用問人。** 合併的條件都要寫在 PR 裡：完整測試通過；完美照片四關仍然全過，能和真實模型比的沒有變差；目標的 avatar 量得到變好。數據好壞參半或變差就不合併，並說明。合併後告訴人。
  - **只改文件或測試的**：相關測試通過後自己合併，事後告訴人。
  - **跑哪些測試，看改到什麼**（人在 2026-11-29 定的：完整測試一次 45 分鐘，6 分鐘可以接受；實測短的一組 6 分 38 秒）：
    - 動到**做出模型或把關數字**的程式（`body3d/steps/`、`run_all.py` 的步驟、`check_turnaround.py`、`fit_report.py`、`part_compare.py`、`feature_compare.py`、`verify_glb.py`、`bake` 等）：跑**完整測試**（`pytest tests`，約 45 分鐘）。
    - 只動**決定下一步或畫輪廓圖**的程式（`run_all.CONTROL_FILES` 列的那幾個：`next_step.py`、`escalate.py`、`data_repo.py`、`guides.py`、`shape_guide.py`、`model_build.py`、`state_page.py`、`photo_size.py`、`orders.json`；以及 `diagnose.py`、`ai_request.py`）：跑**相關的那幾組**（實測 6 分 38 秒、88 項）：`pytest tests/test_guides.py tests/test_next_step.py tests/test_head_overlap.py tests/test_escalate.py tests/test_deliver.py tests/test_papers.py`。
    - 分不清楚、或兩種都動到：跑完整的。PR 裡寫明跑的是哪一種。
    - **測試在跑的時候不要改同一份工作目錄裡的程式**（那一輪就不算數了）：要繼續做，另開一份工作副本（`git worktree`），或先把要做的做完再一次測。
  - **每天依當天合併的 PR 更新技術報告**（`docs/papers/`）：會改行為的 PR 合併當天，對應那一篇要有這顆雷；交接清單「持續任務」的表一併更新。
  - 刪除東西、動到 repo 以外的事，仍然先問人。
- **一級檢查係數過了，往不往下收由你判斷（人在 2026-12-02 定的：「x4 完成的時候Claude 就應該判斷這些問題是不是x2 x1 修的掉，修不掉不能進x2 x1」）**。執行者在 `message/` 放「係數 K 全過_等 Claude 看成品」之後停著等。你要做的：
  1. 把那一版的成品和 33 張照片並排看（全身 8 個角度、頭 8 個角度；放大看，不要只看縮圖），列出看得出來的毛病，傳給人。
  2. 每一項毛病分清楚：**照片畫得更準就會好的**（兩張照片彼此對不上、某一張的大小或位置偏了），還是**程式的**（頭的形狀、貼圖的接縫、顏色不連續、沒有照片看得到的地方）。分不出來就在本機用同一組照片試：改程式看它變不變。
  3. 只要還有程式的毛病，就**不收**：那一組照片凍結，你在本機用它修程式（每跑一次約 5 分鐘，不需要執行者），每修一項把成品和照片並排給人看。
  4. 剩下的都是「照片更準就會好」的，才在 `body3d/orders.json` 寫 `"ease_to": K`（這個人物最多可以收到係數 K），而且只收看得出差別的那幾條；其餘用門檻檔逐條的 `factor` 留在寬的那一級。
  - 為什麼：Gemini avatar_001 從 4 收到 2 再到 1 用了約 30 個版本，頭在係數 2 和係數 4 一樣不像；人列的五個毛病全是程式的。程式一改，照片檢查的結果也跟著變（側面手臂的量法一改，第 4 關少 6 項），先把照片修到過是照一把還會變的尺在修。
  - 驗收是人看圖，不是關卡全過。
- **需要人動手的事，你先講，給步驟（人在 2026-12-02 定的：「這個要反過來，Claude 要給人指令，人 setup」）**。每次看完執行者的訊息，順便看它們還在不在跑（機器上有沒有 `next_step`、`message/` 超過半小時有沒有進度訊息）。停了，或合併的東西要在人的機器上做一件事：回覆的開頭寫「要你做的事」，編號的步驟、確切的資料夾、要貼的那一句 `/goal`（[docs/Agent-Runbook.md](docs/Agent-Runbook.md#啟動一句-goal第一次交給-agent-時)）。沒有就說不用動。Gemini 在 Antigravity（base dir 的程式資料夾 `gemini/Avatar`），ChatGPT 在 ChatGPT 的「工作」（程式資料夾 `avatar`）。不要等人來問，也不要回一段「什麼情況要做」的分析（ChatGPT 的執行者停了六小時，你沒有講，人只好自己問）。產品上的決定仍然用問的。
- **每一個 release 都要有品質分數（人在 2026-12-02 定的：「每一個release 都要有release quality, 滿分100分，0.1 至少60分，0.2 70分, 0.3 80分」）**。算法和已發的分數在 [docs/Release-Quality.md](docs/Release-Quality.md)：70 分量出來的（`body3d/release_score.py`），30 分看出來的（你先填 `seen.json`，每一項寫看到什麼；人可以改，人改的算數）。發 release 之前先算；沒到那一號的門檻就不發那一號，或照實標「沒有達到」並告訴人差在哪幾項。Release 放雲端硬碟 `avatar/<執行者>/<avatar_NNN>/Release <號碼>/`，每個 avatar 各一份，裡面有 GLB（不受光、受光）、`preview.jpg`、`README.md`、`QUALITY.md`；不放最上層，不放 GitHub。
- **Release 資料夾裡每個檔名都帶 release 號碼（人在 2026-12-02 定的：「Release 內的file name 要有release 0.1 0.2 version name」）**。雲端硬碟 `avatar/<執行者>/<avatar>/Release <N>/` 裡的檔叫 `<執行者>_<avatar>_release_<N>_<內容>`：`…_rigged.glb`、`…_rigged_lit.glb`、`…_preview.jpg`、`…_arms_down.jpg`、`…_README.md`、`…_QUALITY.md`。同一號換成新的成品時，原本的搬到裡面的 `舊的 <body3d 版本>/`，檔名是 `…_release_<N>_body3d_<版本>_<內容>`，不刪。
- **Release 用 `body3d/release.py` 組，兩支 demo 影片是 release 的一部分（人在 2026-12-02 定的：「demo mp4 影片是release 的一部分，整個code 製作mp4 放進release script」）**。一個指令組出整個資料夾（GLB、圖、瑜伽教練和運動選手兩支有聲音的 mp4、品質頁、說明頁），不要手動拼。組好再放到雲端硬碟；GLB 和 mp4 不進 GitHub（人：「Repo 不放GLB 也不放mp4」）。
- **80 分以上的 Release 不允許破圖（人在 2026-12-02 定的：「60分70分就是可能會破圖，80分就不允許」）**。成品是瑜伽用的：第 4 關擺九個瑜伽姿勢（`pose_view.py`），三角形的邊被拉長超過 15 公分就是破圖。發 0.3 以上之前，`release_score.py` 的品質頁要寫「破圖：沒有」；分數夠但有破圖、或沒有擺姿勢量過，都不算達到。說「修好了」之前，先看人看到的那個姿勢的圖。
- **做事的規矩（2026-12-01 從交接清單搬過來；清單只留待辦）**：
  - **先把一個 avatar 做好，之後再擴**（人在 2026-11-28 定的）。途中看到的其他事記在交接清單，不動手。
  - **一版四關跑完之前不加規格**（人在 2026-11-30 說的）：只修執行者回報的「卡住走不下去」的程式錯；要加檢查、規矩、門檻、步驟先問人。修很多次修不出來的門檻由你放寬（上面那一條），那不算加規格。
  - **新的「不可以」加在 `next_step.MUST`**，以及 [docs/Agent-Runbook.md](docs/Agent-Runbook.md)、`AGENTS.md`、`GEMINI.md` 最前面的同一份（測試逐字比對）；不要只寫在訊息或某一步的說明裡。
  - **複核每一版時用連結器確認檔案真的在雲端硬碟**：`--uploaded` 是執行者自己報的，程式看不到雲端硬碟。
  - **定時檢查只在對話閒著時才跑**：長時間改程式時，每做完一件事自己看一次兩邊的 `message/`。
  - **改臉或頭的形狀之前先量真實模型**：`python tests/face_truth.py tests/data/luna-v1.glb <luna 的 work>`（synth1 用 `tests/data/body_rigged.glb`），得到 468 個特徵點的深度誤差。只看「照片之間合不合」的數字騙過你三次（2.23.0、2.27.0 的方案 B、2026-11-28 的兩個做法）。synth1 的真實模型是一張平的臉，只適合測特徵點的成見。
  - **本機的工作放在使用者家目錄的 `Documents/Claude/`，不放 /tmp**（重開機清掉過一次）：`Avatar/`（clone）、`photos/`、`models/`、`tools/`、`runs/`。
  - **完美照片的名字**：`luna`、`synth1`（早期成品渲染的，臉是平的）、`synth2`（Gemini v026 的成品渲染的，只在本機；放進公開 repo 之前先問人），之後往下編號。
- 標明是你做的（[docs/Project-Loop.md#誰做的](docs/Project-Loop.md#誰做的)）：PR／issue 標題開頭 `[Claude]`、加 label `agent:claude`，issue 留言第一行「> 由 **Claude** 回覆」，分支 `claude/…`。
