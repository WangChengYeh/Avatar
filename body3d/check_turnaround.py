#!/usr/bin/env python3
"""
check_turnaround.py — 檢查一組人物旋轉圖（turnaround）是否適合做 3D 重建
版本 1.52.0（2026-11-30）

版本紀錄:
  1.53.0 第 10f 項（同一表面亮度）：每張照片整張的亮度由程式調（steps/bake33.py），判的是調回之後剩下的差；
         新項目「<照片> 整張亮度」（比正面照亮或暗超過 25／255 就不調、退回）、「光線跟著相機轉」（相鄰水平照共同表面的
         亮度差裡整圈都一樣的那一部分，Gemini avatar_001 是 13，完美照片 0；> 6 提醒）。
  1.52.0 規格是 1024 × 1024（生圖工具直接輸出的大小，33 張一樣大；不放大也不縮小），2048 × 2048 也收。
         規則本來多半是公尺或畫面的比例，跟著大小走；「解析度 ≥ 2000」改成認這兩種大小，
         「全身／頭部一致性」的五官偏移門檻改用那張照片自己的邊長（烘焙前檢查原本固定用 2048）。
  1.51.0 第 10j 項「雙腳的位置」多量一個方向：「缺」（別張有腳、這張沒畫到；這張削掉的腳佔水平環的腳的 %，> 2% 提醒，
         完美照片 ≤ 1.2%）。原本只量「超出」，腳畫短、畫窄的照片量不到：ChatGPT R77（#117）的 el30_090deg 超出 1.5% 通過，
         卻削掉 5.0% 的腳。「斜角照手臂」改和重建的手臂比（正面照定高度、俯視照定前後，也就是修圖單的橘色區域）：
         原本和水平環外殼的手臂比，兩者不一致，R77 的 el30_315deg 照橘色區域修了反而更差（45 → 48%）；改了之後它是 15%
         （通過），真正差最多的是 el30_135deg（49%）。沒有俯視照時仍用原本的量。外殼覆蓋不足、少的是腳時，點名的照片改依「缺」與「超出」排序。
  1.50.0 「正面／斜面一致性」判 FAIL 時多印一行「→」：要重畫的是那張斜面放大圖，以及照什麼畫（五官的高度與彼此的距離、
         臉相對頭髮的大小和正面放大圖一致）。這一項原本沒有建議，診斷也沒有規則（列為未分類）。門檻不變。
  1.49.0 第 10i 項「全視角外殼覆蓋」寫出少在哪個部位（頭、手臂的高度、軀幹、腿、腳，佔人物面積的 %），少的主要是腳時改叫
         人修腳並點名照片；新增第 10j 項「雙腳的位置」（只報 WARN）：正面、背面、左右側面四張水平照決定的腳，每張全身照的腳
         超出它多少（完美照片 ≤ 2.6%，> 4% 提醒）。ChatGPT R63–R72 十輪停在覆蓋率 94%：訊息叫它修斜角照的相機距離與對準，
         少掉的其實是腳（1.3–3.8%）與手臂的上下緣（1.7–3.0%）；只把斜角照的腳修到參考位置，覆蓋率回到 95.4–97.5%。
  1.48.1 「頭部放大圖相鄰一致」8 組裡有 5 組以上不一致時，要重畫的清單是整圈 8 張（原本只列出現在兩組裡的放大圖：R55 6 組
         FAIL 只點名 4 張，修了三輪仍有 3–7 組 FAIL）。
  1.48.0 第 11e 項擴大到四組相對的頭部放大圖（0/180、45/225、90/270、135/315：正交投影下相差 180° 的輪廓互為鏡像，完美照片
         四組 0.999–1.000）；項目名稱改為「頭部放大圖鏡像」。ChatGPT R54 135/315 0.893、45/225 0.932，只查 90/270 時放過。
  1.47.0 新增第 11e 項「頭部側面放大圖鏡像」：head_090 和左右鏡像的 head_270 輪廓重合度（頭頂下 22 cm，先對齊左右位置），
         ≥ 0.95 通過、< 0.92 FAIL（完美照片 ≥ 0.999）。Gemini avatar_001 v010 0.891、ChatGPT R54 0.921：兩張側面放大圖不是
         同一顆頭，側臉貼圖貼歪，其他頭部項目都通過。
  1.46.0 三項形狀檢查收緊（Gemini v009、ChatGPT R54 逐張比對第 4 關剪影）：全視角外殼覆蓋 < 97% WARN、< 95% FAIL
         （原 96 / 93）；外殼切割 > 4.5% FAIL（原 6%）；斜角照手臂 > 45% FAIL（原 50%）。外殼覆蓋不足時列出該角度
         與對面角度的俯角／仰角照，修圖單直接指名。
  1.45.0 「頭部放大圖相鄰一致」門檻收緊為 > 6 WARN、> 8 FAIL（完美照片 1–5）：ChatGPT R54 每一組 8–13，側面臉仍糊，
         舊門檻只給 WARN。整圈都對不上時（5 張以上）改叫整組 8 張一次重畫，不再一張張補。
  1.44.0 烘焙前新增「頭部放大圖相鄰一致」：相鄰 45° 的兩張頭部放大圖在同一塊皮膚上的亮度差中位數，> 8 WARN、> 12 FAIL，
         並列出要重畫的放大圖（Gemini v003、ChatGPT R52 側面臉糊成一塊：相鄰放大圖的臉頰、下巴畫得不一樣）。
  1.43.0 第 10i 項分開身體與手臂：手臂只用正面與俯視照重建（arms33），斜角照不切手臂；外殼切割只算身體（≤ 3% 通過、> 6% FAIL，
         完美照片 ≤ 2.1%）；新增「斜角照手臂」（≤ 40% 通過、> 50% FAIL，完美照片 8–36%）；「斜角照是外殼形狀」改看手臂。
         R33–R41 8 輪覆蓋率 85–89% 沒進步：被切的幾乎全是 3 張斜對角的手臂，修圖單卻只說「重畫切最多的幾張」。
  1.42.1 臉頰亮度（烘焙前）在頭部表面均勻取樣，不再用網格頂點：MakeHuman 模板臉頰頂點稀疏，同一臉頰只有 2–43 點，一律「取樣不足」WARN、量不到接縫。
  1.42.0 第 10i 項新增「斜角照是外殼形狀」：俯角／仰角全身圖幾乎不切水平環外殼（< 1% FAIL，< 1.5% WARN；完美照片每張 ≥ 2.2%）
         表示照片是照水平環外殼（AI 修圖單的「輪廓上限」綠線）填滿或渲染出來的，不是畫出來的人（R31：15 張 0.0–0.2%，手臂成扁平厚板）。
  1.41.1 烘焙前檢查新增「網格落地」：重建網格最低點 ±1.5 cm 內通過、超過 ±3 cm FAIL（R17 MakeHuman −5.2 cm）。
  1.41.0 新增第 10i 項全視角外殼覆蓋：24 張全身圖用規格相機一起雕出外殼，量它蓋住每張水平全身圖的比例（≥ 96% 通過、
         < 93% FAIL；完美照片 ≥ 97.2%）。R17 各項都只到 WARN，一起雕卻把身體切瘦（側面 73%，成品比照片小 25–32%）。
  1.40.0 烘焙前檢查新增「頭部放大圖環對準點」：重建的放大圖相機對準點離旋轉軸 ≤ 3 mm 通過、> 5 mm FAIL（完美照片 ≤ 1 mm；
         R14 21.5 mm，3/4 放大圖左右貼錯位置）。headreg 同時修正：照片通過時對準點固定在旋轉軸上。
  1.54.0 第 11c 項放大圖臉部位置改成對模型的頭量：放大圖的臉對它的底圖（模型的頭）上模型自己的五官，不再對全身照（決定 42 A）；
         找不到這個人物的模型時照舊對全身照。
  1.39.0 新增第 11c 項放大圖臉部位置：規格相機下，45° / 315° 放大圖的臉放回同角度全身圖，和全身圖的臉比（以 0° 為準）。
         ≤ 3 mm 通過、> 6 mm FAIL；完美照片 ≤ 0.6 mm。R13 照片檢查 0 FAIL 卻在烘焙前檢查 FAIL 11 項，原因就是這個（8–9 mm）。
  1.38.0 移除 --mode ai / photo：照片一律要先經 AI 修正才能進來，只有一套門檻（原 ai 模式：完美照片 + 小餘裕，
         翻轉複製、光線翻轉、解析度、地面陰影等判 FAIL）。--mode photo 的較寬門檻刪除。
         臉部檢查改為必要：沒裝 mediapipe 時第 11 / 11b 項判 FAIL（原 WARN）。移除 --camera-check 與結束碼 3：
         0 FAIL 就回傳 0，臉部 WARN 不再讓流程放寬相機角度。
  1.37.0 會直接造成重建缺陷、完美照片又遠在門檻內的 WARN 改判 FAIL：第 10f 項同一表面亮度中位數（含避開邊界）> 6 / 255；
         第 10h 項耳朵 > 5 mm（原 8）；放大圖的倍率 > 3%（原 4%）；俯角 / 仰角距離 > 2%（原 2.5%）；俯仰角 > 4°（原 5°）。
  1.36.0 新增第 11b 項頭部朝向：0° / 45° / 315° 用 MediaPipe 3D 特徵點量臉的轉向，要等於檔名角度（≤ 8° 通過、> 12° FAIL），
         放大圖和同角度全身圖一致（≤ 4° 通過、> 8° FAIL）。完美照片 40–47°、兩者差 ≤ 1°。
  1.35.0 角度門檻依完美照片收緊：水平環 ≤ 3° 通過、> 5° FAIL（原 5° / 8°）；俯角 / 仰角環 ≤ 5°、> 7° FAIL（原 6° / 9°）。
  1.34.0 完美照片改用 Yoga2 教練 luna-v1.glb（T-pose），以新舊兩個模型都 0 FAIL / 0 WARN 校準：去背改用整張畫面的
         背景（手臂伸到畫面邊緣時不再被當背景）；外殼的旋轉軸改用鏡像對；第 10c 項只提醒（手 > 6%、頭 > 12%）；
         俯角 / 仰角環大小一致 < 6%、≥ 8% FAIL；側面不量對準高度；預期高度與水平相差 < 2% 的視角不換算俯仰角；
         臉部 3/4 偏差改為兩個模型的中間值，±4.5% 通過、> 7% FAIL；9b 放大圖只比頭髮與皮膚。
         新增構圖佔比（第 2 項）、放大圖頭頂位置與輪廓清晰度（第 8b 項）。
  1.33.0 規格身高集中為 SPEC_HEIGHT，可用 --height 指定（預設 1.65 m），身體中心 = 半個身高。
         第 10d 項頭部放大圖 90° / 270° 也比放大倍率（只量頭頂下 12 cm）。新增第 10g 項放大圖亮度、第 10h 項耳朵位置（#25）。
         主環側面藍色 ≤ 3.5%、> 4.5% FAIL（完美照片 3.0%）。烘焙前檢查依完美照片校準（#28）：對位複核 1.35%、
         失敗 2% 圖高；臉頰 P90 ≤ 20；全身／放大圖 P90 ≤ 35；五官尺寸只列 INFO。
  1.32.0 依完美照片重新校準（完美照片 0 WARN）。第 10e 項左右置中改用鏡像對的旋轉軸對畫面中央（取代逐張
         水平：逐張的左右邊界是指尖，手臂畫斜會被當成對準偏差）；逐張只量上下對準，≤ 15 mm 通過、> 30 mm FAIL
         （完美照片最多 11.3 mm）。第 9b 項只報 WARN，俯角／仰角對同角度水平圖、頭部放大圖對其他放大圖、俯視只比頭髮
         與皮膚（完美照片原有 11 個 WARN：看到的是不同表面）。
  1.31.0 第 10e 項逐張檢查全身 3D 對準點距畫面中央的絕對偏差。
  1.30.0 全身視角共用身體幾何中心，規格身高 1.65 m 時離地 0.825 m。
  1.29.0 亮度 FAIL 改由第 9b 項逐區判定，量測區和主環參考區至少 500 像素，中位亮差 ≥ 30 / 255。
  1.28.0 第 10f 項在共同可見表面及其低反差區均有同方向的中位亮差 ≥ 12 / 255 時判 FAIL。
  1.27.0 新增 OpenCV 分區亮度粗篩，各部位超標只列 WARN。
  1.26.0 AI 模式稍放寬俯角／仰角的幾何 FAIL 門檻，保留原 PASS 目標。
  1.25.0 第 10f 項放寬 AI 亮度門檻，明列取樣不足，提供避開高反差邊界的複核數值。
         亮度超標一律提醒複核，包含照片初篩與烘焙前的頭部回投。
  1.24.0 畫面左右亮差與膚色曝光只作粗篩，同一表面回投仍用原門檻驗收。
  1.23.0 曝光粗篩 ±3% → 7%、臉頰粗篩 5 → 12 / 255：依完美照片重新校準（原門檻低於完美照片）。
         光線規格改為固定在人身上的全方位均勻柔光：第 6c 項畫面左右亮度差 > 8% FAIL；第 10f 項相鄰角度同一表面亮度。
         第 10c 項在 AI 模式 ≥ 5% 判 FAIL（#23）。
         第 10e 項：對準點與俯仰角（左右置中、俯仰角、上下對準點）。
         第 10d 項：相機距離固定。全身圖（水平、俯角、仰角、俯視）同一構圖，同角度人物寬度要相同；頭部放大圖
         固定放大 HEAD_ZOOM = 4 倍（畫面寬 1.95 / 0.4875 m）。
  1.22.0 烘焙前比對全身照與同角度的頭部放大圖，並檢查頭部相機及臉部深度修正。
  1.21.0 --mode ai（預設）/ photo：AI 生成的圖可以重來，門檻改成「完美照片 + 小餘裕」，翻轉複製、光線翻轉、
         解析度、背景 / 陰影等 WARN 在 ai 模式判 FAIL；俯角 / 仰角環大小一致改比相差 180° 的兩張；
         第 11 項：臉部一致性（頭部放大圖 0° / 45° / 315° 都要找得到臉；五官比例、頭髮高度 / 臉高要和正面一致，
         扣掉偵測偏差後 ±2%，> 4% 判 FAIL；1.34.0 起 ±4.5%，> 7% FAIL）
  1.20.0 疊圖及 CSV 加入亮度一致率、五官對位誤差與獨立的覆蓋率判定。
  1.19.0 新增各視角照片回投到正面及背面的疊圖、差異圖與覆蓋率。
  1.18.0 收緊曝光、臉頰亮度與五官門檻，關鍵尺寸或位置嚴重偏差會擋下烘焙。
  1.17.0 五官投影檢查加入眼距、鼻寬、口寬、臉型等尺寸及縮放後比例差。
  1.16.0 烘焙前比對正面與左右斜面的五官投影，列出整體縮放和平移試算前後的偏移。
  1.15.0 收緊生圖曝光規格，新增照片臉頰亮度粗篩及烘焙前亮度門檻。
  1.14.0 新增重建輸入格式、角度檔名與重複照片檢查，並輸出頭部局部複核圖。
  1.13.0 新增頭部投影重疊區的烘焙前亮度差檢查（--head-overlap-work）。
  1.12.0 第 10c 項的寬度比差異改為 WARN，由人工比對輪廓、角度與姿勢；差達 5% 標示優先複核。
  1.11.0 依完美（正交渲染）照片校正、收緊門檻：第 10 項藍色 ≤ 1%（> 2% FAIL；主環側面 ≤ 3%）、
         第 10b 項 < 2%（≥ 4% FAIL）、第 10c 項 ±3%（≥ 5% FAIL）；紅色不設門檻（說明見五）
  1.10.0 第 10c 項：俯角 / 仰角環的手寬比、頭寬比要和同角度主環一致（差 ≥ 8% 判 FAIL，1.11.0 改為 5%）；九、重新生成俯角環的提示詞
  1.9.0  第 10 項：剪影一致性（主環重建形狀投影到每張身體圖，輸出紅藍對照圖 *_silhouette_check.png，
         藍色 = 照片有、形狀沒有，照片 ≥ 96% 要落在形狀內）；第 10b 項：透視強度（斜角兩手指尖中點偏移）
  1.8.0  第 1b 項：灰白雜點（AI 留在身體邊緣的無色色塊）；第 9 項：曝光 / 膚色亮度一致性
  1.7.0  第 8 項：俯視圖與主環一致性（主環重建形狀從正上方投影，身體中段覆蓋率 ≥ 97%），輸出 *_top_check.png 對照圖
  1.6.0  第 7c 項：腳踝一致性（相差 180° 的兩張，差 > 8% 判 FAIL）；第 7 項身材比例改判 FAIL
  1.5.0  33 張全部必要（四個環各 8 張 + 俯視）；九、AI 生成注意事項；俯角 / 仰角 / 頭部環檢查角度、翻轉、光線
  1.4.0  第 0 項完整性清單；第 7b 項腳間距；第 8 項額外圖片（俯視、俯角、頭部放大圖、仰角）
  1.3.0  斜角鏡像比對只比手臂以下（排除透視造成的手臂長短差）
  1.2.0  第 6c 項：由光線方向偵測左右翻轉的圖
  1.1.0  第 6b 項：偵測同組內的左右翻轉複製
  1.0.0  主環 8 張：解析度 / 背景 / 構圖 / 姿勢 / 角度 / 真側面 / 鏡像 / 比例

用法:
    python3 check_turnaround.py <圖片資料夾> [--pose tpose|apose] [--out report.png]

所有圖放在同一個資料夾，檔名規則見下方「八、檔名」。
角度定義：0 = 正面，90 = 她的左側朝相機（臉朝畫面左），180 = 背面，270 = 右側。

單檔使用（Python 3）:
    python -m pip install numpy opencv-python
    python check_turnaround.py 照片資料夾
    加 --region-luma-dir 資料夾 可輸出分區疊圖與亮度 CSV。

有重建中間檔時，可另外檢查頭部投影重疊區:
    python check_turnaround.py 照片資料夾 --head-overlap-work 工作資料夾
    工作資料夾需有 cams33.json、uvmesh.npz、face_lm33.npy 和頭部照片遮罩。
    全身／頭部比對依 8 個水平角度配對，並使用全身照的遮罩。
    共同覆蓋 < 60% 判 FAIL，< 80% 提醒複核。共同可見區的亮度差 P90 > 35/255 判 WARN（臉頰 > 20/255）。
    有 MediaPipe 與放大圖特徵點時，0° / 45° / 315° 另比對眼、鼻、嘴投影。
    五官對位另讀取 face_lm33_045.npy 與 face_lm33_315.npy。臉部修正前後量測使用
    body33s_noface.ply、body33s.ply 與 cams33.json 的 pre_face 相機。
    加 --view-overlay-dir 報告資料夾 可輸出正背面疊圖與 body_head_overlap.png / .csv。


結束碼: 有 FAIL 回傳 1，否則 0。報告圖預設存成 turnaround_report.png（每張圖畫出去背輪廓）。

======================================================================
圖像規範（生成或拍攝旋轉圖時請照這份做）
======================================================================

一、需要哪些圖（一次補齊；全部用 AI 生成，所以全部都是必要）
  A. 主環 8 張【必要】相機水平、在身高一半的高度，人轉 8 個角度
       000deg 正面      045deg 左前      090deg 左側（純側面）  135deg 左後
       180deg 背面      225deg 右後      270deg 右側（純側面）  315deg 右前
     → 決定身體、腿、頭的輪廓與大部分貼圖。

  B. 俯視 1 張【必要】相機在頭頂正上方、鏡頭垂直朝下（俯角 90°）
       同一個 T-pose；她的正面朝畫面下方、頭頂在畫面中央附近；
       雙手完整入鏡（左右留白）；同樣的光線與背景（可以是白色地面）。
       本腳本第 8 項會把主環重建的形狀從正上方投影，和這張比對（身體需 ≥ 97% 落在形狀內）；
       相機太近（透視太強、頭特別大）或身體 / 姿勢和主環不一致都會被判 FAIL。
     → 主環的相機全是水平的，看不到水平手臂的「上下厚度」，也看不到肩膀頂部、
       頭頂與髮髻的形狀。缺這張時手臂會被做成扁平的板子、肩膀頂部變成平台。

  C. 俯角環 8 張【必要】相機往下俯 30°，和主環同樣 8 個角度、同樣距離，對準同一個身體中心
     → 補肩膀與手臂上方、頭頂、髮髻、腳背的形狀與貼圖。

  D. 頭部放大圖環 8 張【必要】000/045/090/135/180/225/270/315（同主環角度）
       相機水平、放大為全身圖的 4 倍（畫面寬 0.4875 m），對準頭部中心（旋轉軸上、頭頂下半個頭高，約 12.8 cm），
       頭頂離畫面上緣約 24%；頭頂到畫面下緣（頭到肩）≥ 畫面高 60%；8 張構圖相同；
       同樣的髮型、表情、光線。
     → 全身圖裡臉只有約 200 像素高，放大圖讓臉、眼睛、髮絲、髮髻清楚。

  E. 仰角環 8 張【必要】相機往上仰 20°，和主環同樣 8 個角度、同樣距離，對準同一個身體中心
     → 補下巴下方、手臂下方（腋下）、髮髻下緣。

  共 8 + 1 + 8 + 8 + 8 = 33 張（四個環都是 8 張，加 1 張俯視），缺任何一張本腳本第 0 項都會判 FAIL。

  F. 腳的位置與形狀【必要條件，不是額外的圖】
       所有圖裡雙腳要站在完全相同的位置，腳間距、腳尖方向、腳踝粗細一致。
     → 不一致時，重建會把腳踝削細或少一隻腳。本腳本第 7b 項（腳間距）、
       第 7c 項（相差 180° 的兩張腳踝寬度差 < 8%）會檢查，不合格判 FAIL。

二、角度要求（本腳本第 4、5、6 項會檢查）
  - 角度必須「真的」是標示的角度：水平環誤差 ≤ 3° 通過、> 5° FAIL；俯角 / 仰角環 ≤ 5° 通過、> 7° FAIL
    （由雙手展開寬度推算；完美照片最多 2° / 4°。照片檢查通過時重建直接用檔名角度，畫偏 5° 指尖就偏約 7 cm）。
      45° 要看得到一半側面；只轉 15–20° 的圖等於又一張正面，沒有用。
  - 90° / 270° 必須是純側面：
      兩條腿完全重疊、只看得到一條腿；臉是純側臉，只看得到一隻眼睛。
      看得到兩條腿並排，代表角度不到 90°，無法當側面深度使用。
  - 相差 180° 的兩張（0/180、90/270、45/225、135/315）輪廓必須互為鏡像，
    代表是同一個身體、同一個姿勢從正反兩面看（斜角只比對手臂以下：
    透視會讓靠近相機的手臂看起來較長，屬正常）。

三、姿勢（所有圖都必須完全相同）
  - 預設 T-pose：雙臂水平伸直、掌心朝下，手指併攏伸直。
      從正面看，手尖高度約在身高由上往下 20–30% 處（肩膀高度），
      雙手展開寬度 > 身高的 85%。
      （T-pose 的手臂在 90° 側面時朝向鏡頭，不會擋住身體側面輪廓；
        A-pose 的手臂在側面會疊在身體上，身體側面的形狀就無法判斷。）
  - 若用 A-pose（--pose apose）：手臂約 45° 往下張開，所有角度張開程度一致。
  - 雙腳與肩同寬、平行站立，腳尖朝前，重心平均，站直。
  - 頭朝正前方，不轉頭、不歪頭、不低頭；表情自然固定。第 11b 項量 0° / 45° / 315° 臉的轉向：要等於檔名角度
    （≤ 8° 通過、> 12° FAIL），放大圖和同角度全身圖一致（≤ 4° 通過、> 8° FAIL）。AI 常把斜角的臉轉向鏡頭。
  - 左右兩手高度對稱（差 < 身高 3%）。
  - 每一張都是同一個姿勢：只有「相機換了位置」，手、腳、頭的相對位置不能變。
  - 不要用左右翻轉來產生另一側（例如把 45° 翻成 315°）：臉、髮線、衣服的不對稱
    細節會被鏡像。本腳本第 6b 項偵測同組內的翻轉複製，
    光線均勻時翻轉圖無法由明暗判斷；第 10f 項在不對稱細節（髮線、衣服）上的表面亮度差也會報出。

四、人物一致性
  - 同一個人、同樣的身材比例（胸 / 腰 / 臀 / 大腿 / 小腿的寬度與厚度差 < 8%，
    本腳本第 7 項；腳踝見第 7c 項；不合格判 FAIL）。
  - 同一套衣服，衣服的邊界（褲腰、上衣下緣、肩帶）在每張圖的高度要一致。
  - 同樣的髮型；髮髻、馬尾等的位置在每張圖必須一致（例如背面看到的髮髻
    高度要和側面看到的一樣）。
  - 不要配件晃動（長耳環、飄動的頭髮、披巾）。

五、相機與構圖（本腳本第 2 項會檢查）
  - 座標與單位：規格身高 1.65 m（--height 可改）；尺度由水平環人物高度換算，所有 mm 數值都以規格身高為單位。
    身體中心 = 垂直旋轉軸上、離地半個身高（1.65 m 時 0.825 m）。正交投影下相機高度不影響構圖，
    「對準身體中心」的意思是身體中心投影在畫面正中央 (1024, 1024)。
  - 主環：相機水平、對準身體中心。俯角環、仰角環、俯視也對準同一個身體中心。
  - 相機距離固定（第 10d 項）：全身圖（水平、俯角、仰角、俯視）同一構圖，同角度人物左右寬度相同，
    俯視圖與正面同寬。差 ≤ 1% 通過，> 2% FAIL。
    頭部放大圖固定放大為全身圖的 4 倍（頭寬差 ≤ 2%，> 3% FAIL；8 個角度都比，側面只量頭頂下 12 cm）。
    放大圖和同角度全身圖要是同一張畫的放大：第 10h 項比耳朵位置（頭部對齊後耳朵帶位移 ≤ 3 mm，> 5 mm FAIL）。
    構圖數字與提示詞見第九節。
  - 對準點與俯仰角（第 10e 項）：相差 180° 的兩張剪影左右對稱，由此求出旋轉軸，所有全身圖與俯視圖的旋轉軸要在
    畫面正中央（差 ≤ 5 mm 通過，俯角／仰角差 > 12 mm FAIL，其餘 > 10 mm FAIL），頭部放大圖另成一組。
    25 張全身圖逐張估算身體中心（離地半個身高）的上下位置，距畫面中央 ≤ 15 mm 通過，> 30 mm FAIL。
    俯角 / 仰角環的人物高度要符合 +30° / −20° 正交投影的縮短
    （換算俯仰角差 ≤ 2°，> 4° FAIL；預期高度和水平相差 < 2% 的角度量不出來，不判），
    對準高度在同一環內一致（差 ≤ 10 mm，> 25 mm FAIL；側面 90° / 270° 不量）。
  - 要用長焦距（或正交投影），重建程式假設正交投影。
    本腳本第 10b 項量透視強度：斜角 4 張的兩手指尖中點要在身體中軸上（偏向近手 < 2% 半臂展，
    ≥ 4% 判 FAIL，約等於相機距離不到 14 m）；第 10 項把主環重建形狀投影到每張身體圖，
    輸出紅藍對照圖：藍色 = 照片有、形狀沒有，要 ≤ 1%（> 2% FAIL；主環 90° / 270° 側面 ≤ 3.5%，> 4.5% FAIL）；
    紅色 = 形狀超出照片，不設門檻（形狀由剪影雕出，凹處雕不掉，一定比真實身體大，
    完美照片也有 3–75%）。第 10c 項比較俯角 / 仰角環和同角度主環的「手寬 / 臀寬」「頭寬 / 臀寬」，
    只提醒複核（手 > 6%、頭 > 12%）：髮髻等立體造型在俯仰角下寬度本來就會變。
    以上門檻都用「完美照片」校正：Yoga2 教練 luna-v1.glb（tests/data，T-pose）與舊測試模型依本規格正交渲染的
    33 張（tests/render_synth.py），兩組都要 0 FAIL / 0 WARN。
  - 全身完整入鏡，頭頂與腳底上下都留白，手尖不要碰到畫面左右邊緣
    （頭部放大圖只要求頭頂不被切到）。
  - 每張的人物高度差 < 2%；頭頂與腳底在畫面中的位置差 < 圖高 2%。
  - 構圖佔比（第 2 項）：水平環人物高佔畫面 84.6%（身高 / 畫面寬 1.95 m），差 ≤ 2 個百分點通過，> 8 判 FAIL。
  - 放大圖頭頂位置（第 8b 項）：頭頂離上緣 23.7%，差 ≤ 3 個百分點通過，否則提醒（重建會自己估放大圖對準點）。
  - 人物置中；旋轉軸（身體中心）在每張圖同一個水平位置（第 10e 項）。

六、背景與光線（本腳本第 1 項會檢查）
  - 純白、均勻的背景（無漸層、無紋理、無地板線）。
  - 不要地面陰影或倒影：腳下的陰影會讓去背把兩腳連在一起。
  - 光線固定在人身上、全方位均勻柔光（像環形柔光箱或陰天），沒有方向性的明暗面與高光，
    盡量接近皮膚 / 衣服本身的顏色：成品是無光照 GLB，明暗應由 3D 軟體的燈光產生，不要畫進照片。
    光源不可跟著相機轉：否則同一塊皮膚在不同角度亮度不同，烘焙後有色差接縫。
    第 6c 項粗篩畫面左右亮度差（> 6% 判 WARN）。第 10f 項比較共同表面的亮度
    （中位數絕對差 > 3 或 P90 > 18 / 255 報 WARN；中位數與避開邊界的中位數都 > 6 / 255 判 FAIL：
    光線跟著相機轉，烘焙後會有色差接縫）。
    第 9b 項粗篩各區 Lab L 中位數（俯角／仰角對同角度水平圖，水平主環與頭部放大圖對同組其他張，
    俯視只比頭髮與皮膚），亮差 > 18 / 255 只報 WARN。
    第 10g 項把頭部放大圖縮回全身尺度，和同角度全身圖的頭部比亮度（中位數差 > 3 / 255 報 WARN）。
  - 人物與背景顏色要有對比（白衣服配白背景會去背失敗）。
  - 不要有 AI 留下的灰白雜點（黏在身體邊緣的無色色塊，本腳本第 1b 項）。
  - 33 張圖鎖定同一組曝光、白平衡、光源方向與強度，各視角不使用自動曝光。
  - 臉部用均勻柔光，正面和左右斜面的臉頰要保持同一膚色亮度。避免深色帶、局部高光及分區補光。
  - 第 9 項曝光粗篩：全圖平均膚色亮度相對主環偏差應 ≤ 7%；頭部臉頰取樣亮度差應 ≤ 12 / 255
    （完美照片 6%、11 / 255：每個角度看到的皮膚不同；同一表面的亮度由第 10f 項直接比較）。
  - 烘焙前投影重疊檢查：共同可見臉頰亮度絕對差的第 90 百分位應 ≤ 20 / 255；
    超出目標判 WARN。

七、畫質
  - 重建輸入全部使用 1024 × 1024 的 JPEG（生圖工具直接輸出的大小；2048 × 2048 也收），副檔名為小寫 .jpg。
  - 對焦清楚、無動態模糊、無明顯壓縮色塊。第 8b 項量人物輪廓的邊緣過渡寬度：≤ 4.5 px 通過，> 8 px 判 FAIL
    （完美照片 1.6–3.2 px；貼圖本身的清晰度隨角度變化太大，不拿來判斷）。
  - 沒有自動檢查的：掌心朝下、手指併攏、歪頭 / 低頭、腳尖朝前、表情固定、衣服邊界高度（衣服邊緣不是水平線，
    完美照片各角度也差 2.4%）、浮水印與文字。請人工確認。
  - 不要加浮水印、文字、邊框。

八、檔名（全部放在同一個資料夾）
  A 主環     NN_AAAdeg_說明.jpg   例: 01_000deg_front.jpg … 08_315deg_front_right.jpg
  B 俯視     top.jpg
  C 俯角環   el30_AAAdeg.jpg      例: el30_000deg.jpg、el30_045deg.jpg … el30_315deg.jpg
  D 頭部放大圖 head_AAAdeg.jpg      例: head_000deg.jpg … head_315deg.jpg
  E 仰角環   low20_AAAdeg.jpg     例: low20_000deg.jpg、low20_045deg.jpg … low20_315deg.jpg
  - 每組每個角度只放一張，主環正面以 01_000deg 開頭。
  - AAA 是三位數角度；角度方向：數字增加 = 相機往她的左側繞（從上往下看是逆時針）。

九、用 AI 生成時的注意事項
  - 33 張要是「同一個角色」：用同一張參考圖 / 角色設定 / 固定種子（seed），
    每張只改相機位置，不要每張重新描述人物（會造成臉、身材、髮髻位置不一致）。
  - 在提示詞寫明相機位置，例如
      "camera at half the figure height, horizontal, orbiting 45 degrees to her left"
      "camera directly overhead, looking straight down"
      "camera tilted down 30 degrees, aimed at the body centre"     "camera tilted up 20 degrees, aimed at the body centre"
    生成後一律用本腳本檢查：AI 常把 45° 畫成 15–20°、把 90° 畫成 60–75°（第 4、5 項）。
  - 相機距離固定（第 10d 項）：相機繞著人物轉，只改角度，距離和對準點不變。
    全身圖（水平、俯角 30°、仰角 20°、俯視）共享同一個正交構圖，畫面寬 1.95 m。
      將旋轉軸上、離地半個身高的身體中心放在畫面正中央。身高 1.65 m 時，中心離地 82.5 cm。
      水平環：人物高約佔畫面高 85%（1.65 / 1.95 = 84.6%），頭頂和腳底各留約 7.7%，人物左右置中。
      同一角度的水平、俯角、仰角圖，人物左右寬度（指尖到指尖）要相同；俯視圖和正面一樣寬。
    頭部放大圖全部同一個構圖：放大為全身圖的 4 倍（畫面寬 0.4875 m），頭寬約佔畫面寬三分之一。
      對準頭部中心：旋轉軸上、頭頂下半個頭高（約 12.8 cm），頭頂離上緣約 24%；8 張相同，頭頂在每張的同一高度。
    全身圖每張加上：
      same camera distance and framing in every full-body view, only the camera angle changes,
      aim at the same 3D body centre in every full-body view, halfway up the figure on the vertical
      rotation axis, and place it at the image centre; the level views fill about 85 % of the height
    頭部放大圖每張加上：
      head close-up at 4x the full-body zoom, same camera distance in every close-up, camera aimed at the
      centre of the head, head width about one third of the image width, head top at the same height in
      every close-up
  - 不要用左右翻轉產生另一側（第 6b、6c 項會抓出來）。
  - 光線、背景、衣服、髮型、表情、手指姿勢、腳的位置在 33 張都要相同。
  - 每張沿用同一段亮度提示詞（第 6c、9、10f 項）：
      even all-round soft light fixed to the subject, no directional shading, flat albedo-like colours,
      fixed exposure and white balance across all views, the same skin and clothing brightness from every angle,
      no hard shadows or highlights
  - 透視越小越好：提示詞用長焦距（例如 200mm）或 orthographic / turnaround sheet 風格（第 10、10b 項會檢查；第 10c 項提供寬度比複核提示）。
    俯角 30° 環最容易出問題（AI 會把相機放得很近、從上往下拍，頭大腳小）。重新生成時每張都加上：
      orthographic projection, 200mm telephoto lens, camera very far away, no perspective distortion,
      head and feet drawn at the same scale, technical character turnaround sheet
    並寫明：camera elevated 30 degrees looking down, same distance and framing as the eye-level views,
    same T-pose, arms horizontal。
"""
import argparse, csv, hashlib, json, os, re, sys
from itertools import combinations
from pathlib import Path

__version__ = '1.56.0'
import numpy as np
import cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ease
import facemesh

# limits that used to be written in the line that uses them (2026-12-01: every rule has a name and is in checks.json)
SPECK_WARN, SPECK_FAIL = ease.rule('gate1.SPECK_WARN', 0.008), ease.rule('gate1.SPECK_FAIL', 0.02)
SHADOW_FAIL = ease.rule('gate1.SHADOW_FAIL', 0.01)
HEIGHT_PASS, HEIGHT_FAIL = ease.rule('gate1.HEIGHT_PASS', 0.01), ease.rule('gate1.HEIGHT_FAIL', 0.02)
ROWS_PASS, ROWS_FAIL = ease.rule('gate1.ROWS_PASS', 0.01), ease.rule('gate1.ROWS_FAIL', 0.02)
HANDS_PASS, HANDS_FAIL = ease.rule('gate1.HANDS_PASS', 0.015), ease.rule('gate1.HANDS_FAIL', 0.03)
SIDE_SPAN_FAIL = ease.rule('gate1.SIDE_SPAN_FAIL', 0.4)
SIDE_LEGS_FAIL = ease.rule('gate1.SIDE_LEGS_FAIL', 0.4)
MIRROR_PASS, MIRROR_SYM_PASS = ease.rule('gate1.MIRROR_PASS', 0.95, kind='ge'), ease.rule('gate1.MIRROR_SYM_PASS', 0.85, kind='ge')
MIRROR_BAND = ease.rule('gate1.MIRROR_BAND', 0.05)
BUILD_PASS, BUILD_FAIL = ease.rule('gate1.BUILD_PASS', 0.03), ease.rule('gate1.BUILD_FAIL', 0.05)
FEET_GAP_PASS, FEET_GAP_FAIL = ease.rule('gate1.FEET_GAP_PASS', 0.012), ease.rule('gate1.FEET_GAP_FAIL', 0.025)
FEET_GAP_DIAG_FAIL = ease.rule('gate1.FEET_GAP_DIAG_FAIL', 0.015)
ANKLE_FAIL = ease.rule('gate1.ANKLE_FAIL', 0.05)
TOP_COVER_PASS, TOP_COVER_FAIL = ease.rule('gate1.TOP_COVER_PASS', 0.99, kind='ge'), ease.rule('gate1.TOP_COVER_FAIL', 0.98, kind='ge')
RING_SIZE_PASS, RING_SIZE_FAIL = ease.rule('gate1.RING_SIZE_PASS', 0.06), ease.rule('gate1.RING_SIZE_FAIL', 0.08)
HEAD_SIZE_PASS, HEAD_SIZE_FAIL = ease.rule('gate1.HEAD_SIZE_PASS', 0.015), ease.rule('gate1.HEAD_SIZE_FAIL', 0.03)

PASS, WARN, FAIL, INFO = 'PASS', 'WARN', 'FAIL', 'INFO'
results = []


# The sections the program measures while each photo is drawn (guides.py, stage by stage), not here again (the person,
# 2026-12-06: 「我們圖生出來就跟模型比對，過了才收」「第一項裡不需要的部分就不要，或者合併進每張圖的檢查」). DROPPED: what
# holding each photo to the model already says (its size, place, angle, pose, build, the camera's aim and tilt);
# STAGED: what one photo is held to an earlier one for, now measured on the later photo as it is handed in. What stays
# here needs the whole set at once: the completeness, the hull carved from the main ring (10), the brightness of one
# surface across all the photos (10f), the hull of every view (10i) and the feet (10j). Only for photos drawn stage by
# stage (--staged: run_all passes it for a version next_step drew); a set handed in whole is checked in full
DROPPED = {'2', '3', '4', '5', '6', '6c', '7', '7b', '8', '9', '9b', '10b', '10c', '10d', '10e'}
STAGED = {'1', '6b', '7c', '8b', '10g', '10h', '11', '11e', '11b', '11c', '11f'}
STAGED_RUN = [False]
SECTION = ['']


def skipped(sec=None):
    """True when section `sec` (the current one when None) is measured by the stages, not by this run"""
    return STAGED_RUN[0] and (SECTION[0] if sec is None else sec) in DROPPED | STAGED


def begin(sec, title):
    """print the heading of section `sec`; its items then count or not (skipped)"""
    SECTION[0] = sec
    print(f'\n{sec}. {title}' + ('（畫每張照片時已經量過，這裡只列出、不計）' if skipped() else ''))


def report(level, item, msg):
    if skipped():
        level = INFO
    results.append((level, item, msg))
    print(f'  [{level}] {item}: {msg}')


def summary_line(nf, nw, np_, label='總結'):
    """the one summary format every gate prints (run_all collects it into its table)"""
    return f'{label}: {nf} 個 FAIL, {nw} 個 WARN, {np_} 個 PASS，共 {nf + nw + np_} 項'


class TagCounter:
    """counts the [PASS] / [WARN] / [FAIL] lines written to stdout (the pre-bake check prints them directly)"""
    def __init__(self, out):
        self.out, self.n, self.buf = out, {PASS: 0, WARN: 0, FAIL: 0}, ''

    def write(self, s):
        self.buf += s
        *lines, self.buf = self.buf.split('\n')
        for l in lines:
            t = l.strip()
            for k in self.n:
                if t.startswith(f'[{k}]'):
                    self.n[k] += 1
        return self.out.write(s)

    def flush(self):
        self.out.flush()


# ---------------------------------------------------------------- segmentation
def segment(im):
    """foreground mask against a light, near-uniform background (per-row border model)"""
    H, W = im.shape[:2]
    lab = cv2.cvtColor(im, cv2.COLOR_BGR2LAB).astype(np.float32)
    k = max(10, W // 25)
    border = np.concatenate([lab[:, :k], lab[:, -k:]], 1)
    # rows where the figure reaches the frame edge (T-pose arms in a close-up) must not take the arm as background:
    # per row, only border pixels close to the frame's overall background count; too few -> the overall background
    glob_bg = np.median(border.reshape(-1, 3), 0)
    like = np.sqrt(((border - glob_bg) ** 2).sum(2)) < 14
    bg = np.empty((H, 3), np.float32)
    for y in range(H):
        sel = border[y][like[y]]
        bg[y] = np.median(sel, 0) if len(sel) >= 0.2 * border.shape[1] else glob_bg
    bg = bg[:, None, :]
    d = np.sqrt(((lab - bg) ** 2).sum(2))
    m = (d > 14).astype(np.uint8)
    # floor shadow: light, colourless pixels in the lowest part of the frame are not the person
    a_, b_ = lab[..., 1] - 128, lab[..., 2] - 128
    shadow = (np.sqrt(a_ * a_ + b_ * b_) < 6) & (lab[..., 0] > 140) & (np.arange(H)[:, None] > 0.8 * H)
    m[shadow] = 0
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    n, lb, st, _ = cv2.connectedComponentsWithStats(m)
    if n < 2:
        return None, lab, bg
    m = (lb == 1 + np.argmax(st[1:, 4])).astype(np.uint8)
    # fill only small holes (keep the gap between the legs / arms and body open)
    inv = (1 - m).astype(np.uint8)
    n2, lb2, st2, _ = cv2.connectedComponentsWithStats(inv)
    for i in range(1, n2):
        x, y, w, h, area = st2[i]
        if area < 0.0015 * H * W and x > 0 and y > 0 and x + w < W and y + h < H:
            m[lb2 == i] = 1
    return m > 0, lab, bg


def runs(row):
    xs = np.nonzero(row)[0]
    if len(xs) == 0:
        return []
    return [(r[0], r[-1]) for r in np.split(xs, np.nonzero(np.diff(xs) > 1)[0] + 1)]


def ankles(m, r0=0.88, r1=0.94):
    """7c. the width of the image-left ankle, the image-right one and both, as fractions of the figure's height (None
    where it cannot be read)"""
    t, b, _, _ = bbox(m)
    L_, R_, S_ = [], [], []
    for r in range(int(t + r0 * (b - t)), int(t + r1 * (b - t))):
        rr = [q for q in runs(m[r]) if q[1] - q[0] > 3]
        if len(rr) >= 2:
            rr = sorted(sorted(rr, key=lambda q: q[1] - q[0])[-2:])
            L_.append(rr[0][1] - rr[0][0]); R_.append(rr[1][1] - rr[1][0])
        S_.append(sum(q[1] - q[0] for q in rr))
    h_ = b - t
    md = lambda v_: float(np.median(v_)) / h_ if len(v_) else None
    return md(L_), md(R_), md(S_)


def build_widths(m, fracs=(0.30, 0.38, 0.47, 0.55, 0.75)):   # ankles: section 7c (per leg, robust)
    """the width of the figure at the chest, waist, hip, thigh and calf, as a share of its height (section 7). Also
    measured on the back photo while it is drawn (guides.check_level, stage 1.2), with the same rule"""
    t, b, _, _ = bbox(m)
    out = []
    cx = np.nonzero(m[int(t + 0.6 * (b - t))])[0].mean()
    for fr in fracs:
        rr = runs(m[int(t + fr * (b - t))])
        if fr >= 0.5:
            # the legs: from the outside of one to the outside of the other. A slit between the thighs that is
            # open in one photo and closed in the other made this "one thigh against two", 53% (Gemini avatar_001
            # v044-v048, 1024 px: both photos had the same narrow slit; no redraw could mend it). How far the legs
            # are apart is section 7b
            legs = [q for q in rr if q[1] - q[0] > 3 and abs((q[0] + q[1]) / 2 - cx) < 0.2 * (b - t)]
            if legs:
                out.append((max(q[1] for q in legs) - min(q[0] for q in legs)) / (b - t))
                continue
        body = [q for q in rr if q[0] - 3 <= cx <= q[1] + 3] or rr
        q = max(body, key=lambda q: q[1] - q[0])
        out.append((q[1] - q[0]) / (b - t))
    return np.array(out)


BUILD_LEVELS = ('胸', '腰', '臀', '大腿', '小腿')


def bbox(m):
    ys, xs = np.nonzero(m)
    return ys.min(), ys.max(), xs.min(), xs.max()


def normalise(m, h=600):
    """crop to the figure, scale to a common height, centre on the column centroid of the legs+torso"""
    t, b, l, r = bbox(m)
    crop = m[t:b + 1, l:r + 1].astype(np.uint8)
    s = h / crop.shape[0]
    crop = cv2.resize(crop, (max(1, int(crop.shape[1] * s)), h), interpolation=cv2.INTER_NEAREST)
    lower = crop[int(h * 0.45):]
    cx = np.nonzero(lower)[1].mean()
    W = 900
    out = np.zeros((h, W), np.uint8)
    off = int(W / 2 - cx)
    x0, x1 = max(0, off), min(W, off + crop.shape[1])
    out[:, x0:x1] = crop[:, x0 - off:x1 - off]
    return out > 0


def iou(a, b):
    return (a & b).sum() / max(1, (a | b).sum())


def best_iou_shift(a, b, max_shift=20):
    best = 0
    for dx in range(-max_shift, max_shift + 1, 2):
        best = max(best, iou(a, np.roll(b, dx, axis=1)))
    return best


# sections 4 / 8, azimuth from the hand-to-hand span (arccos of the span relative to the front view). Perfect photos:
# level ring up to 2°, +30° / −20° rings up to 4° (the shoulders' depth adds to the span). With the photo check passed
# the reconstruction uses the file-name angle exactly (camera.MAX_DPHI = 0), so an angle drawn 5° off puts the
# fingertips about 7 cm off: pass band = perfect photos + 1°.
ANGLE_PASS, ANGLE_FAIL = ease.rule('gate1.ANGLE_PASS', 3), ease.rule('gate1.ANGLE_FAIL', 5)
ANGLE_RING_PASS, ANGLE_RING_FAIL = ease.rule('gate1.ANGLE_RING_PASS', 5), ease.rule('gate1.ANGLE_RING_FAIL', 7)


def hand_span(m):
    """widest extent of the silhouette (hand tip to hand tip)"""
    t, b, l, r = bbox(m)
    return r - l, (b - t)


def leg_runs(m, fr0=0.78, fr1=0.92):
    t, b, _, _ = bbox(m)
    counts, widths = [], []
    for r in range(int(t + fr0 * (b - t)), int(t + fr1 * (b - t))):
        rr = runs(m[r])
        rr = [q for q in rr if q[1] - q[0] > 3]
        counts.append(len(rr))
        widths.append(sum(q[1] - q[0] for q in rr))
    return np.array(counts), np.array(widths) / (b - t)


# spec figure height (metres): every view's px-per-metre comes from the level-ring figure height divided by it, so
# all mm readings and thresholds are in metres of this figure; the body centre (aim point) is half of it. The full-
# body frame is BODY_FRAME / 1.65 times it wide (figure fills 1.65 / 1.95 = 84.6 % of the frame height).
SPEC_HEIGHT = 1.65


def set_spec_height(h):
    global SPEC_HEIGHT, C0
    SPEC_HEIGHT = float(h)
    C0 = np.array([0.0, SPEC_HEIGHT / 2, 0.0])


def axis_column(good, a):
    """image column of the rotation axis in level view `a`: views 180° apart are mirror images, so the midpoint of
    their outer edges is the axis, exactly, whatever the body shape (the calf centre is off the axis when the figure
    leans or the legs are not under the axis). Without the opposite view: the calf-level centre."""
    v, w = good.get(a), good.get((a + 180) % 360)
    if v is not None and w is not None and v.get('m') is not None and w.get('m') is not None:
        e1, e2 = edge_mid(v['m']), edge_mid(w['m'])
        if e1 is not None and e2 is not None:
            return (e1 + e2) / 2
    t, b, _, _ = bbox(v['m'])
    xr = np.nonzero(v['m'][int(t + 0.75 * (b - t))])[0]
    return (xr.min() + xr.max()) / 2


def quick_hull(good, vs=0.01, height=None):
    """coarse orthographic visual hull from the main ring (7-of-8 vote); returns voxel centres (N, 3).
    Scale from the figure height, rotation axis from the mirror pairs (axis_column), angles from the file names."""
    height = SPEC_HEIGHT if height is None else height
    k = height / 1.65                                   # the box was sized for a 1.65 m figure
    xs = np.arange(-0.95 * k, 0.95 * k, vs) + vs / 2; ys = np.arange(0.0, 1.72 * k, vs) + vs / 2
    zs = np.arange(-0.42 * k, 0.42 * k, vs) + vs / 2
    X, Y, Z = np.meshgrid(xs, ys, zs, indexing='ij')
    P = np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1)
    votes = np.zeros(len(P), np.uint8); n = 0
    for a, v in good.items():
        m = cv2.dilate(v['m'].astype(np.uint8), np.ones((5, 5), np.uint8)); H_, W_ = m.shape
        t, b, _, _ = bbox(v['m']); s = (b - t) / height
        cu = axis_column(good, a)
        ph = np.radians(a)
        col = np.round(cu + s * (P[:, 0] * np.cos(ph) - P[:, 2] * np.sin(ph))).astype(int)
        row = np.round(b - s * P[:, 1]).astype(int)
        ok = (col >= 0) & (col < W_) & (row >= 0) & (row < H_)
        votes += ok & (m[np.clip(row, 0, H_ - 1), np.clip(col, 0, W_ - 1)] > 0); n += 1
    return P[votes >= max(1, n - 1)]


# section 10i, all-view hull coverage. Every other item checks one photo (or one pair); this one checks what the
# full-body photos make together. The reconstruction carves the body from all of them, so it is never bigger than
# any one silhouette: when the +30° / -20° views are each a little off (aim 14-19 mm, distance 1-2 %, all just
# under their own FAIL), together they cut the body thin. Carve a hull from the 24 full-body views with the spec
# cameras (orthographic, body centre at the image centre, one scale from the figure height, file-name angles) and
# measure how much of each level-ring photo it still covers. Perfect photos (old test model, luna-v1): 97.2 % or
# more in every view. R17 (= R14 full-body photos): 73 % at 90° / 270°, final acceptance 24.7 % (hull template)
# and 31.6 % (MakeHuman); R13 65.6 %; polished 84.8 %.
# 1.46: tightened from 0.96 / 0.93. Per view, the coverage at an angle is the best photo-check predictor of the final
# silhouette (gate 4): Gemini v009 90° / 270° 93.7-93.9 % (WARN) -> the 6 worst final views, all at 90° / 270°
# (12.1-15.4 %, mean 9.9 %); ChatGPT R54 every angle 93.2-95.2 % (WARN) -> final 15.4 % FAIL. Both passed gate 1.
HULL_COVER_PASS, HULL_COVER_FAIL = ease.rule('gate1.HULL_COVER_PASS', 0.97, kind='ge'), ease.rule('gate1.HULL_COVER_FAIL', 0.95, kind='ge')
# per tilted view: share of the level-ring hull it cuts away. The all-view hull tolerates two misses, so one or two
# bad views hardly lower the coverage; their own cut shows them (perfect photos <= 6.6 %, R17 culprits 23-26 %,
# a +30° side view drawn 60 px forward 25 %)
# 1.46: FAIL tightened from 0.06: R54 el30_315 / el30_270 / el30_090 cut 5.2-5.9 % (WARN), final 16-21 % each
HULL_CUT_PASS, HULL_CUT_FAIL = ease.rule('gate1.HULL_CUT_PASS', 0.03), ease.rule('gate1.HULL_CUT_FAIL', 0.045)
# 1.43: the cut counts the body only (the arms past ARM_X are rebuilt from the front and top views and a tilted view
# does not carve them). Perfect photos: body cut <= 2.1 % per view (luna-v1 0.7-2.1, synth 0.4-1.2); R41 1.4-6.3 %.
# The arms on their own: the level-ring hull is fat around them (it cannot see their thickness), so even a perfect
# tilted view cuts 8-36 % of it; R33-R41 drew the arms at another height or angle in a few diagonal views (52-71 %)
# and 8 rounds of "redraw the views that cut most" never named the arms.
# 1.46: FAIL tightened from 0.50: R54's worst final views cut 44-48 % of the arms (WARN; arm cut vs final 0.72)
ARM_CUT_PASS, ARM_CUT_FAIL = ease.rule('gate1.ARM_CUT_PASS', 0.40), ease.rule('gate1.ARM_CUT_FAIL', 0.45)
# 1.51: measured against the arms the rebuild makes (arms33: height from the front photo, depth from the top photo),
# the same arms the retouch sheet draws in orange, when there is a top photo. The level-ring hull's arms are bent
# by the level ring's own diagonal photos, so the two disagreed: ChatGPT R77 (#117) el30_315deg cut 45 % of the hull's
# arms (FAIL), moved its arms onto the orange picture and got 48 %. Against the rebuilt arms it misses 15 %, and
# el30_135deg, a WARN at 43 %, misses 49 %. Share of the rebuilt arms the photo does not show: perfect photos
# 0-22 % (the model's ellipse is rounder than an arm seen from above), Gemini v015 0-9 %, R77 0-49 %.
ARM_MISS_PASS, ARM_MISS_FAIL = ease.rule('gate1.ARM_MISS_PASS', 0.30), ease.rule('gate1.ARM_MISS_FAIL', 0.40)
# ... and a floor: a real body seen from +30° / -20° is always thinner than the level-ring hull somewhere (arms are
# round, not the slabs the level ring carves; the torso corners), so every tilted view cuts a little (perfect photos
# synth 2.2-6.4 %, luna-v1 2.6-6.6 %). A view that cuts almost nothing has the hull's own outline: it was drawn by
# filling the level-ring hull (the green "should-be outline" of the AI retouch request) or rendered from it, not
# drawn as the person. R31: 15 of 16 tilted views 0.0-0.2 %, arms as flat slabs, final acceptance 18.8 %.
HULL_CUT_MIN_PASS, HULL_CUT_MIN_FAIL = 0.04, 0.02   # 1.43: on the arm cut (perfect >= 7.7 %, R31 fakes 0-1 %)
HULL_CUT_CULPRIT = HULL_CUT_PASS
RING_TILT = {'el30': 30.0, 'low20': -20.0}
ARM_X = 0.20                     # m from the axis (1.65 m figure): the arms, measured on their own, are past here
# 1.49: where the all-view hull falls short of a level photo, by height (m above the floor on a 1.65 m figure), and
# the most each band loses on the perfect sets (% of the figure). ChatGPT avatar_001 R63-R72: ten rounds at 94 %
# coverage redrawing the tilted views' framing, as the message said; the loss was the feet (1.3-3.8 %) and the
# upper / lower edge of the arms (1.7-3.0 %)
LOST_BANDS = ((1.40, '頭'), (1.20, '手臂的高度'), (0.80, '軀幹'), (0.10, '腿'), (-1.0, '腳'))
LOST_PERFECT = {'頭': 0.4, '手臂的高度': 0.8, '軀幹': 0.4, '腿': 1.0, '腳': 0.2}
LOST_NAMED = 1.0                 # a band this many points over its perfect value is named as the place to fix
FOOT_ZONE = 0.12                 # m above the floor: toes, heel and the base of the ankle
FOOT_MARGIN = 0.015              # m: a foot drawn this far outside the reference feet still counts as inside
FOOT_OUT_WARN = ease.rule('gate1.FOOT_OUT_WARN', 0.04)             # share of the reference feet's area (perfect: luna <= 2.6 %, synth <= 1.6 %)
# 1.51: the other half. A foot drawn outside the reference is one way to lose the feet; a foot drawn shorter or
# narrower than the others' is the other, and the "outside" number does not see it (ChatGPT R77, #117: el30_090deg
# 1.5 % outside, a PASS, yet it removes 5.0 % of the feet). So each photo is also given its share of the feet the
# level ring agrees on and the all-view hull loses: a lost piece is shared between the photos that do not show it.
# Perfect photos: at most 1.2 % per photo (8.8-11 % lost in all, the rounding of the toes); R77 51 % lost, ten
# photos at 2.0-5.5 %; R72 64 %; Gemini v015 45 %.
FOOT_CUT_WARN = ease.rule('gate1.FOOT_CUT_WARN', 0.02)             # share of the level ring's feet this photo removes
FOOT_BAND = 0.10                 # m above the floor (1.65 m figure): the feet


def _spec_axes(phi, th):
    p, t = np.radians(phi), np.radians(th)
    r = np.array([np.cos(p), 0.0, -np.sin(p)])
    u = np.array([-np.sin(t) * np.sin(p), np.cos(t), -np.sin(t) * np.cos(p)])
    return r, u


def all_view_hull(good, extra, vs=0.01, miss=2, feet=None):
    """(coverage {angle: fraction of the level-ring silhouette the all-view hull covers}, cut {photo name: share of
    the level-ring hull this tilted photo removes}, arm_cut, lost {angle: {'bands': {part: % of the figure the hull
    does not cover there}, 'mask': those pixels at 1/4 size}}) with the spec cameras.
    feet: a dict to fill with {(ring, angle): (share of the level ring's feet this photo removes, mask of the feet
    it does not show, in its own image)}: who carves the feet away"""
    k = SPEC_HEIGHT / 1.65
    hs = []
    for v in good.values():
        r = np.flatnonzero(v['m'].any(1))
        hs.append(r[-1] - r[0])
    s = float(np.median(hs)) / SPEC_HEIGHT
    xs = np.arange(-0.95 * k, 0.95 * k, vs) + vs / 2; ys = np.arange(0.0, 1.72 * k, vs) + vs / 2
    zs = np.arange(-0.42 * k, 0.42 * k, vs) + vs / 2
    X, Y, Z = np.meshgrid(xs, ys, zs, indexing='ij')
    Q = np.stack([X.ravel(), Y.ravel() - SPEC_HEIGHT / 2, Z.ravel()], 1)      # relative to the body centre
    views = [('main', a, 0.0, v) for a, v in good.items()]
    views += [(ring, a, th, v) for ring, th in RING_TILT.items() for a, v in extra.get(ring, {}).items()]
    # the arms (past ARM_X from the axis) are taken from the front and top views only: a tilted view
    # does not carve them, so it does not cut them here either; how far its arms are off is measured on its own
    arm = np.abs(Q[:, 0]) > ARM_X * k
    inside, proj, seen_arm = {}, {}, {}
    for ring, a, th, v in views:
        m = cv2.dilate(v['m'].astype(np.uint8), np.ones((5, 5), np.uint8)); H_, W_ = m.shape
        r, u = _spec_axes(a, th)
        col = np.round(W_ / 2 + s * (Q @ r)).astype(int); row = np.round(H_ / 2 - s * (Q @ u)).astype(int)
        ok = (col >= 0) & (col < W_) & (row >= 0) & (row < H_)
        inside[(ring, a)] = ok & (m[np.clip(row, 0, H_ - 1), np.clip(col, 0, W_ - 1)] > 0)
        proj[(ring, a)] = (col, row, ok)
        if ring != 'main':
            seen_arm[(ring, a)] = inside[(ring, a)] & arm
            inside[(ring, a)] = inside[(ring, a)] | arm
    votes = sum(v.astype(np.uint8) for v in inside.values())
    keep = votes >= len(views) - miss
    main_votes = sum(inside[('main', a)].astype(np.uint8) for a in good)
    main_hull = main_votes >= len(good) - 1
    cut, arm_cut = {}, {}
    body_hull, arm_hull = main_hull & ~arm, main_hull & arm
    for ring, a, th, v in views:
        if ring != 'main' and body_hull.any():
            nm = v.get('name', f'{ring}_{a:03d}deg')
            cut[nm] = float((body_hull & ~inside[(ring, a)]).sum() / body_hull.sum())
            if arm_hull.any():
                arm_cut[nm] = float((arm_hull & ~seen_arm[(ring, a)]).sum() / arm_hull.sum())
    if feet is not None:
        zone = main_hull & (Q[:, 1] + SPEC_HEIGHT / 2 < FOOT_BAND * k)
        gone_ = zone & ~keep
        if zone.any():
            keys = list(inside)
            rej = np.stack([~inside[q][gone_] for q in keys], 0)            # which photo does not show which lost piece
            share = (rej / np.maximum(1, rej.sum(0))[None]).sum(1) / zone.sum()
            idx = np.flatnonzero(gone_)
            for i, (ring, a) in enumerate(keys):
                col, row, ok = proj[(ring, a)]; sel = idx[rej[i]]; sel = sel[ok[sel]]
                H_, W_ = (good[a] if ring == 'main' else extra[ring][a])['m'].shape
                img = np.zeros((H_, W_), np.uint8); img[row[sel], col[sel]] = 1
                n = 2 * int(np.ceil(s * vs)) + 1
                feet[(ring, a)] = (float(share[i]), cv2.morphologyEx(img, cv2.MORPH_CLOSE, np.ones((n, n), np.uint8)))
    coverage, lost = {}, {}
    for a, v in good.items():
        col, row, ok = proj[('main', a)]; H_, W_ = v['m'].shape
        img = np.zeros((H_ // 4, W_ // 4), np.uint8); kk = keep & ok
        img[np.clip(row[kk] // 4, 0, H_ // 4 - 1), np.clip(col[kk] // 4, 0, W_ // 4 - 1)] = 1
        n = 2 * int(np.ceil(s * vs / 4)) + 1
        img = cv2.morphologyEx(img, cv2.MORPH_CLOSE, np.ones((n, n), np.uint8))
        ms = cv2.resize(v['m'].astype(np.uint8), (W_ // 4, H_ // 4), interpolation=cv2.INTER_AREA) > 0
        gone = ms & (img == 0)
        coverage[a] = float(1 - gone.sum() / max(1, ms.sum()))
        up = (H_ / 2 - 4 * np.nonzero(gone)[0]) / s + SPEC_HEIGHT / 2             # height above the floor of each lost pixel
        band = np.digitize(-up, [-b * k for b, _ in LOST_BANDS[:-1]])
        share = 100 * np.bincount(band, minlength=len(LOST_BANDS)) / max(1, ms.sum())
        lost[a] = dict(bands={n: float(share[i]) for i, (_, n) in enumerate(LOST_BANDS)}, mask=gone)
    return coverage, cut, arm_cut, lost


def hull_short_advice(bands, feet_bad, here='', culprits=''):
    """what to say when the all-view hull falls short of a level photo: where (bands: part -> % of the figure) and,
    from that, what to redraw. The feet or the arms' edges alone: those, and the framing is left alone (R63-R72: ten
    rounds redrawing the tilted views' framing; the feet were off). Anything else: the tilted views' framing.
    feet_bad: [(photo, share of the level ring's feet it removes, share of its feet outside the reference feet)],
    worst first"""
    over = {n: bands[n] - LOST_PERFECT[n] for n in bands}
    msg = ('。少掉的部分（佔人物面積的 %）：' + '、'.join(f'{n} {bands[n]:.1f}' for _, n in LOST_BANDS if bands[n] >= 0.1)
           + '（完美照片最多：' + '、'.join(f'{n} {LOST_PERFECT[n]:g}' for _, n in LOST_BANDS) + '）')
    arms = (f'手臂的上下緣也少了 {bands["手臂的高度"]:.1f}%：水平環斜角的那幾張（45°、135°、225°、315°），手臂的高度與粗細要和'
            '正面照一致。' if over['手臂的高度'] >= LOST_NAMED else '')
    rest = max(over['頭'], over['軀幹'], over['腿'])                  # the whole figure off: the framing, not the feet
    if over['腳'] >= LOST_NAMED and rest < LOST_NAMED and feet_bad:
        # only the photos named here are in the line: the diagnosis hands exactly these to the AI
        return msg + (' → 少掉的主要是腳：各張全身照的腳畫得不一樣（腳尖的朝向、腳底的高度），一起雕會把前腳掌削掉。'
                      '削掉最多的照片：' + '、'.join(f'{n}（缺 {100 * c:.1f}%、超出 {100 * f:.0f}%）' for n, c, f in feet_bad)
                      + '。「缺」是別張有腳、這張沒畫到的地方（腳畫短了、窄了或位置不同），「超出」是這張畫到別張沒有的地方。'
                        '只修這幾張的腳，照修圖單的「腳的位置」參考圖：藍色補上、紅色收掉；相機距離與構圖不要動。' + arms)
    if over['手臂的高度'] >= LOST_NAMED and rest < LOST_NAMED:
        return msg + ' → 少掉的主要在手臂的上下緣：各張水平照的手臂高度或粗細差了 1–2 cm。' + arms + '相機距離與構圖不要動'
    return msg + (' → 俯角／仰角的照片和水平環對不上（對準高度、距離、俯仰角各差一點），一起雕會把身體切瘦，成品會比照片小。'
                  + (f'這個角度和對面角度的俯角／仰角照：{here}。' if here else '')
                  + (f'切最多的（身體部分，完美照片每張最多切 2.1%）：{culprits}。' if culprits else '')
                  + '重新生成這些照片：同一個相機距離與構圖、身體中心在畫面正中央、正交投影')


def rebuilt_arms(front, top, step=0.004):
    """the arms as the front and the top photo give them: past ARM_X from the axis, their height from the front photo and their depth
    from the top photo, elliptical in cross-section. Masks in, (points (N, 3) relative to the body centre, px per m)
    out, or None. The retouch sheet draws them in orange (ai_request.arm_mask)"""
    mf, mt = np.asarray(front) > 0, np.asarray(top) > 0
    H, W = mf.shape
    rows = np.flatnonzero(mf.any(1)); tc, fc = np.flatnonzero(mt.any(0)), np.flatnonzero(mf.any(0))
    if not len(rows) or not len(tc) or not len(fc):
        return None
    s = (rows[-1] - rows[0]) / SPEC_HEIGHT                         # px per m, front view
    st = (tc[-1] - tc[0]) / ((fc[-1] - fc[0]) / s)                  # px per m, top view (same arm span)
    tcx = (tc[-1] + tc[0]) / 2
    tr = np.flatnonzero(mt[:, int(tcx - 0.10 * st):int(tcx + 0.10 * st)].any(1))
    if not len(tr):
        return None
    trc = (tr[0] + tr[-1]) / 2                                     # the torso's depth centre (front toward the bottom)
    arm_x = ARM_X * SPEC_HEIGHT / 1.65
    P = []
    for x in np.arange(-1.0, 1.0, step):
        if abs(x) < arm_x:
            continue
        c, ctp = int(round(W / 2 + s * x)), int(round(tcx + st * x))
        if not (0 <= c < W and 0 <= ctp < mt.shape[1]) or not mf[:, c].any() or not mt[:, ctp].any():
            continue
        r = np.flatnonzero(mf[:, c])
        y0, y1 = (H / 2 - r[-1]) / s, (H / 2 - r[0]) / s           # relative to the body centre
        if y1 - y0 > 0.25:                                         # a body column, not an arm
            continue
        zr = np.flatnonzero(mt[:, ctp])
        zc, zh = ((zr[0] + zr[-1]) / 2 - trc) / st, (zr[-1] - zr[0]) / 2 / st
        for t in np.linspace(0, 2 * np.pi, 48, endpoint=False):
            P.append((x, (y0 + y1) / 2 + (y1 - y0) / 2 * np.sin(t), zc + zh * np.cos(t)))
    return (np.array(P), float(s)) if P else None


def arms_seen(P, s, a, th, shape):
    """the rebuilt arms (rebuilt_arms) seen by the spec camera (azimuth a, tilt th), as a mask"""
    H, W = shape
    r_, u_ = _spec_axes(a, th)
    col = np.round(W / 2 + s * (P @ r_)).astype(int); row = np.round(H / 2 - s * (P @ u_)).astype(int)
    ok = (col >= 0) & (col < W) & (row >= 0) & (row < H)
    arm = np.zeros((H, W), np.uint8); arm[row[ok], col[ok]] = 1
    return cv2.morphologyEx(arm, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8)) > 0


def arm_missing(m, P, s, a, th):
    """share of the rebuilt arms this photo does not show (its outline grown by 4 px)"""
    arm = arms_seen(P, s, a, th, m.shape)
    seen = cv2.dilate((np.asarray(m) > 0).astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
    return float((arm & ~seen).sum() / max(1, arm.sum()))


def feet_reference(good, vs=0.005):
    """the feet the level front, back and side photos agree on (every one of them sees them inside its outline):
    (points (N, 3) relative to the body centre, px per m), or None. It is an upper bound, like the hull: boxy seen
    from a diagonal, but a foot of the same person in the same stance lies inside it from every angle"""
    k = SPEC_HEIGHT / 1.65
    axis = [a for a in (0, 90, 180, 270) if a in good]
    if not ({0, 180} & set(axis)) or not ({90, 270} & set(axis)):
        return None
    hs = [np.ptp(np.flatnonzero(v['m'].any(1))) for v in good.values()]
    s = float(np.median(hs)) / SPEC_HEIGHT
    xs = np.arange(-0.40 * k, 0.40 * k, vs) + vs / 2; ys = np.arange(0.0, FOOT_ZONE * k, vs) + vs / 2
    X, Y, Z = np.meshgrid(xs, ys, xs, indexing='ij')
    Q = np.stack([X.ravel(), Y.ravel() - SPEC_HEIGHT / 2, Z.ravel()], 1)
    keep = np.ones(len(Q), bool)
    for a in axis:
        m = cv2.dilate(good[a]['m'].astype(np.uint8), np.ones((5, 5), np.uint8)); H_, W_ = m.shape
        r, u = _spec_axes(a, 0.0)
        col = np.round(W_ / 2 + s * (Q @ r)).astype(int); row = np.round(H_ / 2 - s * (Q @ u)).astype(int)
        ok = (col >= 0) & (col < W_) & (row >= 0) & (row < H_)
        keep &= ok & (m[np.clip(row, 0, H_ - 1), np.clip(col, 0, W_ - 1)] > 0)
    return (Q[keep], s) if keep.sum() > 500 else None


def _splat(P, a, th, s, shape, vs):
    """the outline of the points P seen by the spec camera (azimuth a, tilt th), as a mask"""
    H_, W_ = shape; r, u = _spec_axes(a, th)
    col = np.round(W_ / 2 + s * (P @ r)).astype(int); row = np.round(H_ / 2 - s * (P @ u)).astype(int)
    ok = (col >= 0) & (col < W_) & (row >= 0) & (row < H_)
    img = np.zeros(shape, np.uint8); img[row[ok], col[ok]] = 1
    n = 2 * int(np.ceil(s * vs)) + 1
    return cv2.morphologyEx(img, cv2.MORPH_CLOSE, np.ones((n, n), np.uint8))


def feet_outside(m, P, s, a, th, vs=0.005):
    """how much of this photo's feet lies outside the reference feet (feet_reference): (that area / the area of
    the reference in this view, the reference's mask, the mask of what lies outside). Counted near the reference,
    from 6 cm under the floor to 10 cm above it; the legs above the feet are not counted"""
    k = SPEC_HEIGHT / 1.65
    T = _splat(P, a, th, s, m.shape, vs)
    foot = np.unique(np.round(P[:, [0, 2]] / vs).astype(int), axis=0) * vs           # the footprint on the floor
    up = np.arange(FOOT_ZONE * k, 0.50 * k, 2 * vs) - SPEC_HEIGHT / 2
    legs = _splat(np.c_[np.repeat(foot[:, 0], len(up)), np.tile(up, len(foot)), np.repeat(foot[:, 1], len(up))],
                  a, th, s, m.shape, 2 * vs)
    g = np.arange(-0.15, 0.151, 0.03)                                               # where a foot could be drawn
    near = (foot[:, None, None, :] + np.stack(np.meshgrid(g, g, indexing='ij'), -1)[None]).reshape(-1, 2)
    near = np.unique(np.round(near / 0.01).astype(int), axis=0) * 0.01
    lo = np.arange(-0.06 * k, 0.10 * k, 0.01) + 0.005 - SPEC_HEIGHT / 2         # a sole drawn below the floor counts too
    roi = _splat(np.c_[np.repeat(near[:, 0], len(lo)), np.tile(lo, len(near)), np.repeat(near[:, 1], len(lo))],
                 a, th, s, m.shape, 0.01)
    d = 2 * int(round(FOOT_MARGIN * s)) + 1
    allowed = cv2.dilate(T | legs, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (d, d)))
    out = (m > 0) & (roi > 0) & (allowed == 0)
    return float(out.sum() / max(1, T.sum())), T, out


def top_consistency(hull, mt, core=0.22):
    """project the hull straight down (front toward image bottom) and fit scale / offset to the top silhouette.
    Returns (IoU of the body core |x|<core, IoU of everything, fitted scale ratio vs. arm span)."""
    H_, W_ = mt.shape
    ys_, xs_ = np.nonzero(mt)
    span_m = hull[:, 0].max() - hull[:, 0].min()
    s0 = (xs_.max() - xs_.min()) / span_m
    cu0 = (xs_.max() + xs_.min()) / 2 - s0 * (hull[:, 0].max() + hull[:, 0].min()) / 2
    corem = np.abs(hull[:, 0]) < core

    def render(s, cu, cv, sel):
        img = np.zeros((H_ // 4, W_ // 4), np.uint8)
        c = ((cu + s * hull[sel, 0]) / 4).astype(int); r = ((cv + s * hull[sel, 2]) / 4).astype(int)
        ok = (c >= 0) & (c < img.shape[1]) & (r >= 0) & (r < img.shape[0])
        img[r[ok], c[ok]] = 1
        k_ = 2 * int(np.ceil(s * 0.01 / 4)) + 1            # close gaps between projected 1 cm voxels
        img = cv2.morphologyEx(img, cv2.MORPH_CLOSE, np.ones((k_, k_), np.uint8))
        ff = img.copy() * 255; mk = np.zeros((img.shape[0] + 2, img.shape[1] + 2), np.uint8)
        cv2.floodFill(ff, mk, (0, 0), 128)
        return ff != 128
    ms = cv2.resize(mt.astype(np.uint8), (W_ // 4, H_ // 4), interpolation=cv2.INTER_AREA) > 0

    def score(s, cu, cv):
        img = render(s, cu, cv, corem)
        x0 = int((cu - s * core) / 4); x1 = int((cu + s * core) / 4) + 1
        a = img[:, max(0, x0):x1]; b = ms[:, max(0, x0):x1]
        return (a & b).sum() / max(1, (a | b).sum())
    # vertical offset: align the core centroid, then local search on scale / offsets
    zc = hull[corem, 2].mean()
    xc0 = int((cu0 - s0 * core)); xc1 = int((cu0 + s0 * core))
    ry = np.nonzero(mt[:, max(0, xc0):xc1].any(1))[0]
    cv0 = (ry.min() + ry.max()) / 2 - s0 * zc
    best = (score(s0, cu0, cv0), s0, cu0, cv0)
    for step in (16, 6, 2):
        improved = True
        while improved:
            improved = False
            sc, s, cu, cv = best
            # scale stays fixed at the arm-span value (a fat hull would otherwise pull it down to raise IoU)
            for ds, dc, dv in ((0, step, 0), (0, -step, 0), (0, 0, step), (0, 0, -step)):
                v2 = score(s + ds, cu + dc, cv + dv)
                if v2 > best[0] + 1e-4:
                    best = (v2, s + ds, cu + dc, cv + dv); improved = True
    sc, s, cu, cv = best
    full = render(s, cu, cv, np.ones(len(hull), bool))
    full_iou = (full & ms).sum() / max(1, (full | ms).sum())
    # coverage: share of the top view's body core that lies inside the hull's projection. The hull is an
    # outer bound of the true body, so a consistent top view is (almost) fully covered; perspective (head drawn
    # too big) or a different body / pose sticks out.
    img = render(s, cu, cv, corem)
    x0 = int((cu - s * core) / 4); x1 = int((cu + s * core) / 4) + 1
    a = cv2.dilate(img[:, max(0, x0):x1].astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    bm = ms[:, max(0, x0):x1]
    cover = (a & bm).sum() / max(1, bm.sum())
    # where does the top view stick out? head = near the core centroid (perspective makes it too big)
    out_ = bm & ~a
    yy, xx = np.nonzero(bm); cy, cx = yy.mean(), xx.mean()
    oy, ox = np.nonzero(out_)
    rad = 0.11 * s / 4
    head_share = float(((oy - cy) ** 2 + (ox - cx) ** 2 < rad ** 2).mean()) if len(oy) else 0.0
    # rough location of the excess (image bottom = her front): back of head / bun, feet / toes, sides
    where = {}
    if len(oy):
        mpx = s / 4                                          # px per metre at this resolution
        back = oy < cy - 0.06 * mpx; front = oy > cy + 0.06 * mpx; side = ~back & ~front
        for k_, sel_ in (('頭後 / 髮髻', back), ('腳尖 / 身體前方', front), ('肩膀 / 身體兩側', side)):
            if sel_.mean() > 0.15:
                where[k_] = float(sel_.mean())
    # diagnostic overlay (full resolution / 4): grey = both, red = only in the top photo, green = only in the hull
    ov = np.zeros(ms.shape + (3,), np.uint8)
    ov[full & ms] = (180, 180, 180); ov[ms & ~full] = (0, 0, 255); ov[full & ~ms] = (0, 200, 0)
    return sc, full_iou, s / s0, cover, head_share, ov, where


RING_EL = {'main': 0.0, 'el30': 30.0, 'low20': -20.0}
# AI images can be regenerated at no cost, and every photo set must be corrected by AI before it is checked, so
# there is one set of thresholds: perfect photos + a small margin; policy items (flipped copies, lighting flips,
# resolution, ground shadow) FAIL.
# section 10, blue = share of the photo outside the main-ring shape. Calibrated on perfect (orthographic, rendered)
# photos: 0–0.6 % blue, so > 1 % is a real inconsistency. Level-ring side views (90° / 270°) are tested against a
# hull built without them, which cannot reproduce a profile: perfect photos give 1.8–2.9 % there.
BLUE_PASS, BLUE_WARN = ease.rule('gate1.BLUE_PASS', 0.01), ease.rule('gate1.BLUE_WARN', 0.02)
BLUE_SIDE_PASS, BLUE_SIDE_WARN = ease.rule('gate1.BLUE_SIDE_PASS', 0.035), ease.rule('gate1.BLUE_SIDE_WARN', 0.045)   # perfect photos: 270° up to 3.0 %
BLUE_TILTED_WARN = ease.rule('gate1.BLUE_TILTED_WARN', 0.025)
PERSP_PASS, PERSP_WARN = ease.rule('gate1.PERSP_PASS', 0.02), ease.rule('gate1.PERSP_WARN', 0.04)      # near-hand shift of the fingertip midpoint (section 10b); perfect photos: 0–0.2 %


def near_hand_shift(m):
    """fingertip midpoint minus the vertical body axis (legs centroid column), in half arm spans.
    Orthographic + symmetric T-pose: 0 in every view (also elevated). Perspective: shifted toward the near hand."""
    ys, xs = np.nonzero(m); t, b = ys.min(), ys.max(); l, r = xs.min(), xs.max()
    band = m[int(t + 0.70 * (b - t)):int(t + 0.93 * (b - t))]
    if not band.any():
        return None
    return ((l + r) / 2 - np.nonzero(band)[1].mean()) / max(1, (r - l) / 2)


# section 10c: |ring ratio / level ratio - 1|. A head with a bun changes width with the elevation: perfect photos of
# the Yoga2 model (luna-v1) reach 4 % on the hand ratio and 10 % on the head ratio, AI photos stay within 4 %, so
# the check cannot separate good from bad and only asks for review.
RATIO_HAND_WARN, RATIO_HEAD_WARN = ease.rule('gate1.RATIO_HAND_WARN', 0.06), ease.rule('gate1.RATIO_HEAD_WARN', 0.12)
PROMPT_ORTHO = ('orthographic projection, 200mm telephoto lens, camera very far away, no perspective distortion, '
                'head and feet drawn at the same scale, technical character turnaround sheet')


def width_ratios(m):
    """Estimate hand-span and head-width ratios relative to hip width in the image.

    Hips use the widest row at 42–62% of figure height. Head width uses the run around the body
    axis in the top 9%. These image bands can sample different contours as elevation changes.
    """
    ys, xs = np.nonzero(m); t, b = ys.min(), ys.max(); H = b - t; l, r = xs.min(), xs.max()
    band = m[int(t + 0.70 * H):int(t + 0.93 * H)]
    if not band.any():
        return None
    ax = int(round(np.nonzero(band)[1].mean()))
    hip = max(np.count_nonzero(m[y]) for y in range(int(t + 0.42 * H), int(t + 0.62 * H)))
    colhit = np.nonzero(m[:, max(0, ax - 3):ax + 4].any(1))[0]
    if not len(colhit) or hip == 0:
        return None
    top = colhit.min(); hw = 0
    for y in range(top, int(top + 0.09 * H)):
        xs_ = np.nonzero(m[y])[0]
        if not len(xs_):
            continue
        rr = np.split(xs_, np.nonzero(np.diff(xs_) > 1)[0] + 1)
        q = min(rr, key=lambda q: 0 if q[0] <= ax <= q[-1] else min(abs(q[0] - ax), abs(q[-1] - ax)))
        hw = max(hw, q[-1] - q[0] + 1)
    return (r - l) / hip, hw / hip


def ring_ratio_check(good, extra):
    """10c. el30 / low20 views vs the level view of the same angle (side views 90° / 270° skipped: the hand span
    is tiny there and the head outline seen from above differs). Returns {(ring, angle): (dev_hand, dev_head)}."""
    out = {}
    for cat in ('el30', 'low20'):
        for a, v in sorted(extra.get(cat, {}).items()):
            if a in (90, 270) or a not in good or v.get('m') is None:
                continue
            r0, r1 = width_ratios(good[a]['m']), width_ratios(v['m'])
            if r0 and r1:
                out[(cat, a)] = (r1[0] / r0[0] - 1, r1[1] / r0[1] - 1)
    return out


# section 10d, fixed camera distance (input spec): every full-body view (level, +30°, -20°, top) is framed the
# same, BODY_FRAME wide; the head close-ups are one fixed zoom, HEAD_FRAME wide. Orthographic image columns do not
# depend on the tilt (col = cu + s P·r, r has no tilt term), so at the same azimuth the full-body silhouette must be
# exactly as wide in every ring, and the top view as wide as the 0° view. The close-ups must show the head
# HEAD_ZOOM times as wide as the 0°-ring view of the same angle. Perfect photos: width 0.0–0.1 %, zoom −0.7–−0.4 %.
BODY_FRAME, HEAD_ZOOM = 1.95, 4.0              # metres across a full-body image; close-up zoom (same in steps/camera.py)
HEAD_FRAME = BODY_FRAME / HEAD_ZOOM            # 0.4875 m across a close-up
WIDTH_PASS, WIDTH_FAIL = ease.rule('gate1.WIDTH_PASS', 0.01), ease.rule('gate1.WIDTH_FAIL', 0.02)            # |ring width / level width - 1|
WIDTH_TILTED_FAIL = ease.rule('gate1.WIDTH_TILTED_FAIL', 0.02)                       # perfect photos <= 0.1 % (was 2.5 %, tuned to AI photos)
ZOOM_PASS, ZOOM_FAIL = ease.rule('gate1.ZOOM_PASS', 0.05), ease.rule('gate1.ZOOM_FAIL', 0.06)            # perfect photos -0.2 to -0.6 %
SHADE_REVIEW = ease.rule('gate1.SHADE_WARN', 0.06)                            # section 6c: image-side lighting heuristic


def silhouette_width(m):
    cols = np.flatnonzero(m.any(0))
    return int(cols[-1] - cols[0] + 1) if cols.size else 0


def lower_width(m, frac=0.5):
    """width of the lower half of the silhouette (hips and legs, no arms): the view's own scale, posture-free"""
    r = np.flatnonzero(m.any(1))
    if not r.size:
        return 0
    c = np.flatnonzero(m[int(r[-1] - frac * (r[-1] - r[0])):r[-1] + 1].any(0))
    return int(c[-1] - c[0] + 1) if c.size else 0


def head_width(m, span):
    """widest row of the silhouette within `span` px below its top (head and hair, above the shoulders)"""
    rows = np.flatnonzero(m.any(1))
    if not rows.size:
        return 0
    best = 0
    for y in range(rows[0], min(m.shape[0], rows[0] + int(span))):
        x = np.flatnonzero(m[y])
        if x.size and x[0] > 0 and x[-1] < m.shape[1] - 1:
            best = max(best, int(x[-1] - x[0] + 1))
    return best


def distance_check(good, extra):
    """10d. {(cat, angle): deviation}: full-body width vs the level view; head zoom vs HEAD_ZOOM"""
    out = {}
    for cat in ('el30', 'low20', 'top'):
        for a, v in sorted(extra.get(cat, {}).items()):
            ref = good.get(0 if cat == 'top' else a)
            if ref is None or v.get('m') is None or ref.get('m') is None:
                continue
            w0, l0 = silhouette_width(ref['m']), lower_width(ref['m'])
            if w0 and l0:
                out[(cat, a)] = (silhouette_width(v['m']) / w0 - 1, lower_width(v['m']) / l0 - 1)
    for a, v in sorted(extra.get('head', {}).items()):
        ref = good.get(a)
        if ref is None or v.get('m') is None or ref.get('m') is None:
            continue
        rows = np.flatnonzero(ref['m'].any(1))
        s = (rows[-1] - rows[0]) / SPEC_HEIGHT  # px per metre of the level view (figure height SPEC_HEIGHT)
        # side views: the arms point at the camera and reach into the frame near the shoulders, so only the top
        # 12 cm (head and hair) are used there; perfect photos: −0.2 to −0.6 % at every angle
        span = 0.12 if a in (90, 270) else 0.18
        w0, w1 = head_width(ref['m'], span * s), head_width(v['m'], span * s * HEAD_ZOOM)
        if w0 and w1:
            out[('head', a)] = (w1 / w0 / HEAD_ZOOM - 1, None)
    return out


# section 11e, opposite close-ups are one head. Two orthographic views 180° apart see the same outline, mirrored:
# head_090 / head_270, and just as much 0 / 180, 45 / 225, 135 / 315 (perfect photos 0.999-1.000 in all four).
# Each close-up is drawn on its own by the image AI: Gemini avatar_001 v010 90/270 0.891 (head_270's head 9.4 % larger
# in area, 14-17 mm deeper front to back, its bun about 2 cm larger, the nose about 1 cm lower), the other pairs
# 0.956-0.976;
# ChatGPT R54 90/270 0.921, 135/315 0.893, 45/225 0.932. The reconstruction has one head: trimmed to one outline,
# 7-9.5 % of it stays outside the other, and the side of the face is baked in the wrong place (smeared cheek, jaw
# pushed out). Every other head item passed on Gemini's set. The best shift is searched first: framing has its
# own items.
PROFILE_MIRROR_PASS, PROFILE_MIRROR_FAIL = ease.rule('gate1.PROFILE_MIRROR_PASS', 0.95, kind='ge'), ease.rule('gate1.PROFILE_MIRROR_FAIL', 0.92, kind='ge')
PROFILE_SPAN = 0.22              # m below the head top: the head and the chin, not the shoulders


def head_profile_mirror(m90, m270):
    """(IoU of head_090 and the mirrored head_270 after the best shift, area of 270 / area of 90 - 1) or None"""
    a = (m90 > 0).astype(np.uint8); b = (m270 > 0).astype(np.uint8)[:, ::-1]
    if a.shape != b.shape or not a.any() or not b.any():
        return None
    s = a.shape[1] / HEAD_FRAME                                   # close-up pixels per metre
    span = int(PROFILE_SPAN * s)
    ta, tb = np.flatnonzero(a.any(1))[0], np.flatnonzero(b.any(1))[0]
    a = a[ta:ta + span]; b = b[tb:tb + span]                      # both from their own head top
    h = min(len(a), len(b)); a, b = a[:h], b[:h]
    q = 4
    a4 = cv2.resize(a, None, fx=1 / q, fy=1 / q, interpolation=cv2.INTER_AREA) > 0
    b4 = cv2.resize(b, None, fx=1 / q, fy=1 / q, interpolation=cv2.INTER_AREA) > 0
    best = 0.0
    r = int(0.012 * s / q)                                        # up to 12 mm sideways
    for dx in range(-r, r + 1):
        sh = np.zeros_like(b4)
        if dx >= 0:
            sh[:, dx:] = b4[:, :b4.shape[1] - dx]
        else:
            sh[:, :dx] = b4[:, -dx:]
        best = max(best, float((a4 & sh).sum()) / max(1, int((a4 | sh).sum())))
    return best, float(b.sum()) / max(1, int(a.sum())) - 1

# section 2, absolute framing: level-ring figure height over the image height, and the head top of the close-ups
FILL_PASS, FILL_FAIL = ease.rule('gate1.FILL_PASS', 0.02), ease.rule('gate1.FILL_FAIL', 0.08)
HEAD_TOP, HEAD_TOP_PASS = 0.5 - 0.128 / (1.95 / 4.0), 0.03


# section 1c, outline sharpness: pixels between 10 % and 90 % of the figure / background contrast per pixel of
# outline. Independent of the texture (the texture's own sharpness differs 3x between views even on perfect photos).
# Perfect photos 1.6–3.2 px; a Gaussian blur of sigma 3 px adds about 1.7 px; v1240 2.5–6.3 px.
EDGE_PASS, EDGE_FAIL = ease.rule('gate1.EDGE_PASS', 4.5), ease.rule('gate1.EDGE_FAIL', 8.0)


def outline_width(im):
    m, lab, bg = segment(im)
    if m is None:
        return None
    d = np.sqrt(((lab - bg) ** 2).sum(2))
    m8 = m.astype(np.uint8)
    inner = cv2.erode(m8, np.ones((9, 9), np.uint8)) > 0
    ring = (cv2.dilate(m8, np.ones((9, 9), np.uint8)) > 0) & ~inner
    band = inner & ~(cv2.erode(m8, np.ones((21, 21), np.uint8)) > 0)
    full = float(np.median(d[band])) if band.any() else 0.0
    if full <= 1:
        return None
    a = np.clip(d / full, 0, 1)
    cnt, _ = cv2.findContours(m8, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    return float((ring & (a > 0.1) & (a < 0.9)).sum() / max(1, sum(len(c) for c in cnt)))


# section 10e, the camera aims at one point and the rings have their nominal tilt.
#   centring: orthographic views 180° apart see mirrored silhouettes, so the midpoint of their left / right edges is
#     the column of the rotation axis, exactly, whatever the body shape. The spec puts the body centre Q at the image
#     centre, so for every pair of every full-body ring (and the top view, centred like the front view) that column
#     is compared with the image centre; the head close-ups have their own column (median of the close-ups).
#     Perfect photos: 0–1 mm. A single view's horizontal position is not used: its left / right bounds are the
#     fingertips, so an arm drawn slanted would read as an aim error (v1240 main ring: ±50 mm per view while the
#     mirror pairs agree to 8 mm).
#   absolute vertical aim: per view, the head-top / foot bounds against the main-ring hull projected at the nominal
#     angle give the row of the body centre (half the figure height); perfect photos: up to 11.3 mm.
#   tilt: with the view's own scale divided out (lower-body width vs the level view), the figure height of a +30° / −20° view
#     fixes its tilt; the main-ring hull gives the height for each tilt. Side views 90° / 270° skipped (the arms
#     point at the camera, the hull is too deep there). Perfect photos: within 0.75°.
#   aim height: the foot row of a tilted view, corrected by the hull, is the row of the aim point; it must be the same
#     in every view of the ring. Perfect photos: within 5.4 mm.
CENTRE_PASS, CENTRE_FAIL = ease.rule('gate1.CENTRE_PASS', 0.005), ease.rule('gate1.CENTRE_FAIL', 0.010)        # metres off the median axis column
CENTRE_TILTED_FAIL = ease.rule('gate1.CENTRE_TILTED_FAIL', 0.012)
TILT_PASS, TILT_FAIL = ease.rule('gate1.TILT_PASS', 2.0), ease.rule('gate1.TILT_FAIL', 4.0)                # degrees off the nominal +30° / −20°; perfect photos <= 0.75°
# 2.55.0: the tilt is read from the person's height, and under -20° one degree is 0.18 % of it (3 mm, 1.5 px): Gemini
# avatar_001 v110 low20 45° was failed for 4.5° on a height 0.8 % (13 mm, 7 px) off, less than hair and feet differ from
# one drawing to the next. A tilt is only failed when the height itself is off by more than this
TILT_HEIGHT_FAIL = ease.rule('gate1.TILT_HEIGHT_FAIL', 0.015)                 # of the level photo's height
AIMROW_PASS, AIMROW_FAIL = ease.rule('gate1.AIMROW_PASS', 0.010), ease.rule('gate1.AIMROW_FAIL', 0.025)        # metres off the median aim row of the ring
# vertical offset of the body centre from the image centre, per view; perfect photos: up to 11.3 mm (the hull and
# the head-top / foot bounds), so the pass band is that plus a small margin
ABS_AIM_PASS, ABS_AIM_FAIL = ease.rule('gate1.ABS_AIM_PASS', 0.015), ease.rule('gate1.ABS_AIM_FAIL', 0.030)


def edge_mid(m, rows=None):
    sel = m if rows is None else m[rows[0]:rows[1]]
    cols = np.flatnonzero(sel.any(0))
    return (cols[0] + cols[-1]) / 2 if cols.size else None


def absolute_aim_offset(hull, mask, scale, angle, elevation):
    """Recover the image position of the body centre from projected silhouette bounds."""
    p, t = np.radians([angle, elevation])
    right = np.array([np.cos(p), 0, -np.sin(p)])
    up = np.array([-np.sin(t) * np.sin(p), np.cos(t), -np.sin(t) * np.cos(p)])
    centre = np.array([0, SPEC_HEIGHT / 2, 0])
    x = (hull @ right) - (centre @ right)
    y = (hull @ up) - (centre @ up)
    top, bottom, left, right_edge = bbox(mask)
    height, width = mask.shape
    # Use both edges: the centre of the projected bounds can differ from the projected 3D centre.
    dx = ((left + right_edge - width) / 2) / scale - (x.min() + x.max()) / 2
    dy = ((top + bottom - height) / 2) / scale + (y.min() + y.max()) / 2
    return float(dx), float(dy)


def aim_check(good, extra):
    """10e. {'centre': {(cat, a): metres}, 'head_centre': {...}, 'tilt': {(cat, a): degrees},
    'aim_row': {(cat, a): metres}, 'absolute': {(cat, a): (dx, dy) in metres}}; centre is against the image centre,
    only the dy of 'absolute' is reported (dx follows the fingertips)"""
    out = dict(centre={}, head_centre={}, tilt={}, aim_row={}, absolute={})
    if 0 not in good or good[0].get('m') is None:
        return out
    rows0 = np.flatnonzero(good[0]['m'].any(1))
    s = (rows0[-1] - rows0[0]) / SPEC_HEIGHT
    rings = {'main': good, 'el30': extra.get('el30', {}), 'low20': extra.get('low20', {})}
    U = {}
    for cat, items in rings.items():
        for a in (0, 45, 90, 135):
            v1, v2 = items.get(a), items.get(a + 180)
            if v1 is None or v2 is None or v1.get('m') is None or v2.get('m') is None:
                continue
            U[(cat, a)] = (edge_mid(v1['m']) + edge_mid(v2['m'])) / 2
    top = next(iter(extra.get('top', {}).values()), None)
    if top is not None and top.get('m') is not None and U:
        U[('top', 0)] = edge_mid(top['m']) - edge_mid(good[0]['m']) + U.get(('main', 0), np.median(list(U.values())))
    if U:
        mid = good[0]['m'].shape[1] / 2                   # spec: the body centre Q projects to the image centre
        out['centre'] = {k: (u - mid) / s for k, u in U.items()}
    # head close-ups: the same mirror pairs on the head rows only (above the shoulders)
    heads, Uh = extra.get('head', {}), {}
    sh = s * HEAD_ZOOM
    for a in (0, 45, 90, 135):
        v1, v2 = heads.get(a), heads.get(a + 180)
        if v1 is None or v2 is None or v1.get('m') is None or v2.get('m') is None:
            continue
        mids = []
        for v in (v1, v2):
            r = np.flatnonzero(v['m'].any(1))
            mids.append(edge_mid(v['m'], (r[0], r[0] + int(0.15 * sh))) if r.size else None)
        if None not in mids:
            Uh[a] = sum(mids) / 2
    if len(Uh) >= 2:
        med = np.median(list(Uh.values()))
        out['head_centre'] = {('head', a): (u - med) / sh for a, u in Uh.items()}
    # tilt and aim row of the +30° / −20° rings against the main-ring hull
    hull = quick_hull(good)
    hull = hull - [0, hull[:, 1].min(), 0]
    for a, v in sorted(good.items()):
        mask = v['m']
        t, b, _, _ = bbox(mask)
        out['absolute']['main', a] = absolute_aim_offset(hull, mask, (b - t) / SPEC_HEIGHT, a, 0)
    if top is not None and top.get('m') is not None:
        out['absolute']['top', 0] = absolute_aim_offset(hull, top['m'], s, 0, 90)
    for cat in ('el30', 'low20'):
        th0 = RING_EL[cat]; rows_ = {}
        for a, v in sorted(rings[cat].items()):
            ref = good.get(a)
            if v.get('m') is None or ref is None or ref.get('m') is None:
                continue
            p = np.radians(a)
            r = np.flatnonzero(v['m'].any(1))
            k = lower_width(v['m']) / max(1, lower_width(ref['m']))            # this view's own scale (no arms)
            if k > 0:
                out['absolute'][cat, a] = absolute_aim_offset(hull, v['m'], s * k, a, th0)
            else:
                continue
            t0 = np.radians(th0)
            q = hull @ np.array([-np.sin(t0) * np.sin(p), np.cos(t0), -np.sin(t0) * np.cos(p)])
            if a not in (90, 270):           # side views: the hull is too deep there (Luna perfect photos: 38 mm)
                # the image row of the aim point (the body's centre), in metres of the spec's scale. Not in the
                # photo's own scale and not from the feet: a photo drawn 1 % large about the image centre is aimed
                # where the others are, and read 10-20 mm off (its size is 10d's to tell, once)
                rows_[a] = (r[-1] + s * k * (q.min() - SPEC_HEIGHT / 2 * np.cos(t0))) / s
            if a in (90, 270) or abs(k - 1) > WIDTH_FAIL:
                continue                     # side views: hull too deep; wrong scale: fix the distance first
            h_img = (r[-1] - r[0]) / (s * k)
            r0 = np.flatnonzero(ref['m'].any(1)); h_lvl = (r0[-1] - r0[0]) / s
            ths = np.arange(th0 - 30, th0 + 30.01, 0.25)
            hs = []
            for th in ths:
                t = np.radians(th)
                q = hull @ np.array([-np.sin(t) * np.sin(p), np.cos(t), -np.sin(t) * np.cos(p)])
                hs.append(q.max() - q.min())
            hs = np.array(hs); h0 = hs[np.argmin(np.abs(ths))]
            expect = hs[np.argmin(np.abs(ths - th0))] / h0
            # if the tilted view should be about as tall as the level view, a drawing without foreshortening looks
            # the same: the height cannot measure the tilt (luna-v1 low20 135° / 225°: expected 100.3–100.5 %,
            # read as an 18° error on perfect photos)
            if abs(expect - 1) < 0.02:
                continue
            out['tilt'][(cat, a)] = (float(ths[np.argmin(np.abs(hs - h_img))] - th0), h_img / h_lvl, float(expect))
        if len(rows_) >= 3:
            med = np.median(list(rows_.values()))
            out['aim_row'].update({(cat, a): float(x - med) for a, x in rows_.items()})
    return out


# section 10f, lighting fixed to the person (spec: even, all-round soft light, close to the bare surface colour).
# The same surface must have the same brightness in every view. Main-ring hull surface points are sampled in
# neighbouring views (level a / a+45°, +30° and −20° vs level at the same angle; cameras as in section 10, inside the
# silhouettes, facing both cameras, blurred luma) and the signed median and P90 of the difference are compared.
# Perfect photos (flat render of the texture): |median| ≤ 0.5, P90 ≤ 11.1 / 255; v1220 (light fixed to the camera):
# median up to 19.5, P90 up to 49.
SURF_MED_PASS = ease.rule('gate1.SURF_MED_PASS', 3.0)
# FAIL when both the overall and the low-contrast median exceed this, same sign (perfect photos <= 0.7):
# light that follows the camera bakes as colour seams
SURF_MED_FAIL = ease.rule('gate1.SURF_MED_FAIL', 6.0)
SURF_P90_PASS = ease.rule('gate1.SURF_P90_PASS', 18.0)
LIGHT_TURN_WARN = ease.rule('gate1.LIGHT_TURN_WARN', 6.0)    # / 255: the part of the brightness difference between neighbouring level photos that is the same all the way round
BALANCE_FAIL = ease.rule('gate1.BALANCE_FAIL', 25.0)        # / 255: a whole photo brighter or darker than the front photo by more than this is not balanced, it is redrawn
SURF_MIN_SAMPLES = 200
SURF_EDGE_CONTRAST = 25


def hull_surface(hull, vs=0.01):
    """surface voxels of the hull and outward normals (smoothed occupancy gradient)"""
    from scipy import ndimage as ndi
    lo = hull.min(0)
    idx = np.round((hull - lo) / vs).astype(int)
    G = np.zeros(idx.max(0) + 3, np.float32); G[tuple(idx.T)] = 1
    grad = np.gradient(ndi.gaussian_filter(G, 1.5))
    surf = ndi.binary_erosion(G)[tuple(idx.T)] == 0
    I = idx[surf]
    N = -np.stack([g[tuple(I.T)] for g in grad], 1)
    return hull[surf], N / (np.linalg.norm(N, axis=1, keepdims=True) + 1e-9)


def surface_luma(P, N, im, m, c):
    """Return blurred lightness, visibility, and distance from high-contrast image boundaries."""
    s_, cu, cv_, ph, th = c
    p, t = np.radians(ph), np.radians(th)
    r = np.array([np.cos(p), 0, -np.sin(p)]); u = np.array([-np.sin(t) * np.sin(p), np.cos(t), -np.sin(t) * np.cos(p)])
    f = np.array([np.sin(p) * np.cos(t), np.sin(t), np.cos(p) * np.cos(t)])
    col, row = cu + s_ * (P @ r), cv_ - s_ * (P @ u)
    H_, W_ = m.shape
    ok = (col >= 0) & (col < W_) & (row >= 0) & (row < H_)
    ci, ri = np.clip(col.astype(int), 0, W_ - 1), np.clip(row.astype(int), 0, H_ - 1)
    dep = P @ f; cell = 8
    zb = np.full((H_ // cell + 1, W_ // cell + 1), -9.0); np.maximum.at(zb, (ri[ok] // cell, ci[ok] // cell), dep[ok])
    inner = cv2.erode(m.astype(np.uint8), np.ones((25, 25), np.uint8)) > 0
    vis = ok & (dep >= zb[ri // cell, ci // cell] - 0.02) & (N @ f > 0.5) & inner[ri, ci]
    lightness = cv2.cvtColor(im, cv2.COLOR_BGR2LAB)[..., 0]
    L = cv2.GaussianBlur(lightness.astype(np.float32), (0, 0), 6)
    # A small reprojection error near a sharp edge can sample the wrong material. Keep
    # the original measurements for acceptance and report an additional interior measurement.
    radius = max(12, round(H_ * 0.01))
    contrast = cv2.morphologyEx(lightness, cv2.MORPH_GRADIENT,
                                np.ones((2 * radius + 1, 2 * radius + 1), np.uint8))
    interior = contrast[ri, ci] < SURF_EDGE_CONTRAST
    return L[ri, ci], vis, interior


def compare_surface_luma(first, second):
    """Measure overall and low-contrast shared samples, with both counts even when too small."""
    L1, visible1, interior1 = first
    L2, visible2, interior2 = second
    common = visible1 & visible2
    away_from_edges = common & interior1 & interior2
    delta = L1 - L2

    def summarize(selected):
        n = int(selected.sum())
        if n < SURF_MIN_SAMPLES:
            return None, None, n
        values = delta[selected]
        return float(np.median(values)), float(np.percentile(np.abs(values), 90)), n

    return summarize(common), summarize(away_from_edges)


def surface_luma_check(good, extra):
    """10f. Report a pair of overall and interior lightness summaries per view pair."""
    hull = quick_hull(good)
    P, N = hull_surface(hull)
    cams, s0 = {}, []
    for a, v in good.items():                          # level ring: the cameras quick_hull was carved with
        t, b, _, _ = bbox(v['m']); s_ = (b - t) / SPEC_HEIGHT
        cams[('main', a)] = (s_, axis_column(good, a), float(b), float(a), 0.0); s0.append(s_)
    for cat in ('el30', 'low20'):
        for a, v in extra.get(cat, {}).items():
            if v.get('m') is not None:
                cams[(cat, a)] = tuple(fit_view(hull, v['m'], a, RING_EL[cat], scale=float(np.median(s0)))[1])
    view = {('main', a): v for a, v in good.items()}
    view.update({(cat, a): v for cat in ('el30', 'low20') for a, v in extra.get(cat, {}).items()})
    samp = {k: surface_luma(P, N, view[k]['im'], view[k]['m'], c) for k, c in cams.items()}
    out = {}
    for a in sorted(good):
        pairs = [(('main', a), ('main', (a + 45) % 360))] + [((cat, a), ('main', a)) for cat in ('el30', 'low20')]
        for k1, k2 in pairs:
            if k1 not in samp or k2 not in samp:
                continue
            out[(k1, k2)] = compare_surface_luma(samp[k1], samp[k2])
    return out


# section 10g, lighting of the head close-ups: a close-up and the level full-body view at the same azimuth see the
# same surface from the same direction, so with the zoom fixed (HEAD_ZOOM, section 10d) the close-up scaled down
# and aligned on the head top / centre column must have the same lightness as the head of the full-body view.
# The signed median of the difference (blurred Lab L, inside both eroded silhouettes) measures the lighting; P90 is
# mostly hair-shape differences and is reported only. Perfect photos: |median| ≤ 0.7, P90 ≤ 6 / 255;
# v1240 head 135°: +18.
HEAD_LUMA_PASS = ease.rule('gate1.HEAD_LUMA_PASS', 3.0)


def head_luma_check(good, heads, span=0.18):
    """10g. {angle: (median, p90, samples)} close-up minus full-body head lightness"""
    out = {}
    if 0 not in good or good[0].get('m') is None:
        return out
    r0 = np.flatnonzero(good[0]['m'].any(1))
    s = (r0[-1] - r0[0]) / SPEC_HEIGHT
    hpx = int(span * s)

    def lightness(im):
        return cv2.cvtColor(im, cv2.COLOR_BGR2LAB)[..., 0].astype(np.float32)
    k = np.ones((5, 5), np.uint8)
    for a, v in sorted(heads.items()):
        ref = good.get(a)
        if ref is None or ref.get('m') is None or v.get('m') is None:
            continue
        mf, mc = ref['m'], v['m']
        rf, rc = np.flatnonzero(mf.any(1)), np.flatnonzero(mc.any(1))
        if not rf.size or not rc.size:
            continue
        cm = mc[rc[0]:rc[0] + int(hpx * HEAD_ZOOM)]
        ci = lightness(v['im'])[rc[0]:rc[0] + int(hpx * HEAD_ZOOM)]
        small_i = cv2.resize(ci, None, fx=1 / HEAD_ZOOM, fy=1 / HEAD_ZOOM, interpolation=cv2.INTER_AREA)
        small_m = cv2.resize(cm.astype(np.uint8), None, fx=1 / HEAD_ZOOM, fy=1 / HEAD_ZOOM,
                             interpolation=cv2.INTER_AREA) > 0
        fm, fi = mf[rf[0]:rf[0] + hpx], lightness(ref['im'])[rf[0]:rf[0] + hpx]
        h, W = min(fm.shape[0], small_m.shape[0]), fm.shape[1]
        off = int(round(edge_mid(fm) - edge_mid(cm) / HEAD_ZOOM))
        A, B = np.zeros((h, W), bool), np.zeros((h, W), np.float32)
        xs = np.arange(small_m.shape[1]) + off; ok = (xs >= 0) & (xs < W)
        A[:, xs[ok]] = small_m[:h, ok]; B[:, xs[ok]] = small_i[:h, ok]
        inner = (cv2.erode(A.astype(np.uint8), k) > 0) & (cv2.erode(fm[:h].astype(np.uint8), k) > 0)
        if inner.sum() < SURF_MIN_SAMPLES:
            out[a] = (None, None, int(inner.sum()))
            continue
        d = (cv2.GaussianBlur(B, (0, 0), 2) - cv2.GaussianBlur(fi[:h], (0, 0), 2))[inner]
        out[a] = (float(np.median(d)), float(np.percentile(np.abs(d), 90)), int(inner.sum()))
    return out


# section 10h, ears (#25, #17): the close-up and the level full-body view at the same azimuth see the ear from the
# same direction, so after scaling the close-up down by HEAD_ZOOM the image structure (blurred gradient magnitude)
# must line up. The best shift is searched for the whole head and for the ear band (6–14 cm below the head top);
# the ear's shift relative to the head's is where the close-up draws the ear compared with the full-body view.
# 0° / 180° are skipped (no ear in profile). Perfect photos: 0 mm, gradient correlation 0.99; v1220 / v1240: 1–6 mm.
EAR_PASS, EAR_FAIL = ease.rule('gate1.EAR_PASS', 0.003), ease.rule('gate1.EAR_FAIL', 0.005)             # metres; perfect photos 0 mm
EAR_VIEWS = (45, 90, 135, 225, 270, 315)


def ear_check(good, heads, search=20):
    """10h. {angle: (ear offset m, head shift (dx, dy) m, correlation)}"""
    out = {}
    if 0 not in good or good[0].get('m') is None:
        return out
    r0 = np.flatnonzero(good[0]['m'].any(1))
    s = (r0[-1] - r0[0]) / SPEC_HEIGHT
    h, W, pad = int(0.22 * s), int(0.30 * s), search

    def lightness(im):
        return cv2.cvtColor(im, cv2.COLOR_BGR2LAB)[..., 0].astype(np.float32)

    def grad(I):
        I = cv2.GaussianBlur(I, (0, 0), 1.0)
        return np.hypot(cv2.Sobel(I, cv2.CV_32F, 1, 0), cv2.Sobel(I, cv2.CV_32F, 0, 1))

    def crop(L, m, zoom):
        r = np.flatnonzero(m.any(1))
        if not r.size:
            return None
        y0 = max(0, r[0] - int(pad * zoom))
        L, m = L[y0:r[0] + int(h * zoom)], m[y0:r[0] + int(h * zoom)]
        if zoom != 1:
            L = cv2.resize(L, None, fx=1 / zoom, fy=1 / zoom, interpolation=cv2.INTER_AREA)
            m = cv2.resize(m.astype(np.uint8), None, fx=1 / zoom, fy=1 / zoom, interpolation=cv2.INTER_AREA) > 0
        top = r[0] / zoom - y0 / zoom
        c = np.flatnonzero(m[int(top):int(top + 0.12 * s)].any(0))
        if not c.size:
            return None
        x0 = int((c[0] + c[-1]) / 2 - W / 2 - pad)
        if x0 < 0 or x0 + W + 2 * pad > L.shape[1]:
            return None
        return grad(L[:, x0:x0 + W + 2 * pad])

    for a in EAR_VIEWS:
        ref, v = good.get(a), heads.get(a)
        if ref is None or v is None or ref.get('m') is None or v.get('m') is None:
            continue
        F, C = crop(lightness(ref['im']), ref['m'], 1), crop(lightness(v['im']), v['m'], HEAD_ZOOM)
        if F is None or C is None:
            continue
        n = min(len(F), len(C)) - 2 * pad
        if n < 0.15 * s:
            continue

        def best(r0_, r1_):
            a_ = F[pad + r0_:pad + r1_, pad:-pad]
            top = (-2.0, 0, 0)
            for dy in range(-pad, pad + 1):
                for dx in range(-pad, pad + 1):
                    b_ = C[pad + r0_ - dy:pad + r1_ - dy, pad - dx:C.shape[1] - pad - dx]
                    if b_.shape != a_.shape:
                        continue
                    ncc = float((a_ * b_).sum() / (np.sqrt((a_ * a_).sum() * (b_ * b_).sum()) + 1e-6))
                    if ncc > top[0]:
                        top = (ncc, dx, dy)
            return top
        _, hx, hy = best(0, n)
        ncc, ex, ey = best(int(0.06 * s) + pad, min(n, int(0.14 * s) + pad))
        out[a] = (float(np.hypot(ex - hx, ey - hy) / s), (hx / s, hy / s), ncc)
    return out


# section 11, face consistency of the head close-ups (needs mediapipe). Ratios of vertical distances only, so with
# level orthographic cameras they are the same in every view; MediaPipe itself reads 3/4 faces a little
# differently, so the 3/4 views are compared with the bias measured on perfect (rendered) photos.
FACE_VIEWS = (0, 45, 315)
# 3/4 view / frontal view on perfect photos depends on the face's depth: old test model prop 1.018–1.034, hair
# 1.071–1.074; luna-v1 prop 0.964–0.983, hair 1.002–1.014. The bias is centred between them and the pass band
# covers both (±3.5 %) plus a margin.
FACE_BIAS = {'prop': 0.999, 'hair': 1.038}
FACE_PASS, FACE_FAIL = ease.rule('gate1.FACE_PASS', 0.045), ease.rule('gate1.FACE_FAIL', 0.07)              # |ratio / bias - 1|


def detect_face_landmarks(im):
    if facemesh.available():
        return 'nomp'
    h, w = im.shape[:2]; L = facemesh.find(im)
    return None if L is None else L[:, :2] * [w, h]


def face_measures(im, m):
    """(eye->mouth / brow->chin, head top->brow / brow->chin, face height px) or None if no face"""
    L = detect_face_landmarks(im)
    if L is None or isinstance(L, str):
        return L
    foreground_rows = np.flatnonzero(m.any(1))
    if not foreground_rows.size:
        return None
    top = foreground_rows[0]
    brow = L[[105, 334], 1].mean(); eye = L[[33, 133, 362, 263], 1].mean()
    mouth = L[[61, 291, 13, 14], 1].mean(); chin = L[152, 1]
    face = chin - brow
    if not np.isfinite(L).all() or face <= 0 or mouth <= eye or brow <= top:
        return None
    return (mouth - eye) / face, (brow - top) / face, face


# section 11b, head direction. MediaPipe's 3D face landmarks give the face yaw (angle of the cheek-to-cheek line
# 234 -> 454 to the image plane). The spec: the head faces straight ahead, so in the 45° / 315° views the face is
# turned 45° from the camera, in the close-up and in the full-body view alike. Perfect photos (old test model and
# luna-v1): 40–47°, close-up and full-body head of the same angle within 1°. v1240: close-ups 35–36° against 47° in
# the full-body views (close-ups under-rotated); polished set: 26–32° in both (head turned toward the camera).
YAW_PASS, YAW_FAIL = ease.rule('gate1.YAW_PASS', 8.0), ease.rule('gate1.YAW_FAIL', 12.0)                  # |face yaw| against the file angle
YAW_PAIR_PASS, YAW_PAIR_FAIL = ease.rule('gate1.YAW_PAIR_PASS', 4.0), ease.rule('gate1.YAW_PAIR_FAIL', 8.0)         # close-up against the full-body head at the same angle
YAW_VIEWS = {0: '01_000deg_front', 45: '02_045deg_front_left', 315: '08_315deg_front_right'}


def face_yaw(im):
    """|yaw| of the face in degrees (0 = facing the camera), from MediaPipe's 3D landmarks; None without a face"""
    if facemesh.available():
        return 'nomp'
    h, w = im.shape[:2]; L = facemesh.find(im)
    if L is None:
        return None
    v = np.array([L[454, 0] - L[234, 0], 0.0, L[454, 2] - L[234, 2]]) * w
    return float(abs(np.degrees(np.arctan2(v[2], v[0]))))


# section 11c, face position: close-up against the full-body view of the same angle. The spec cameras are fixed
# (orthographic; full-body views aimed at the body centre on the axis, close-ups 4x zoom aimed at the head centre,
# 12.8 cm below the head top at 1.65 m), so every close-up pixel has a known place in the full-body view. MediaPipe
# finds the eyes, nose, mouth, chin and forehead in both; the offset between them is how far the AI moved the face.
# A shift common to all close-ups (framing) is taken by the camera fit, so 45° / 315° are measured against 0°.
# Perfect photos (old test model, luna-v1): 0.2–0.6 mm. R13 8–9 mm (the pre-bake check then fails 11 items:
# eyes / nose / mouth of the close-up land 2 cm off the full-body face), polished 7–18 mm, v1240 14–24 mm.
FACEPOS_PASS, FACEPOS_FAIL = ease.rule('gate1.FACEPOS_PASS', 3.0), ease.rule('gate1.FACEPOS_FAIL', 6.0)          # mm, close-up face against the full-body face, relative to 0°
FACEPOS_IDX = [33, 133, 362, 263, 1, 4, 61, 291, 13, 14, 152, 10]    # eye corners, nose, mouth, chin, forehead


def face_offset(full, m, close):
    """offset (mm, image x right / y down) of the close-up face mapped into the full-body view, against the face
    the detector finds in the full-body view itself; None without a face, 'nomp' without mediapipe"""
    rows = np.flatnonzero(m.any(1))
    if not rows.size:
        return None
    t, b = rows[0], rows[-1]
    s = (b - t) / SPEC_HEIGHT                                        # px per metre in the full-body view
    W = full.shape[1]
    hc = np.array([W / 2, t + 0.128 * SPEC_HEIGHT / 1.65 * s])       # head centre on the axis (spec aim)
    Lc = detect_face_landmarks(close)
    if Lc is None or isinstance(Lc, str):
        return Lc
    c = np.flatnonzero(m[t:t + int(0.08 * (b - t))].any(0))          # same crop as body_head_crop
    if not c.size:
        return None
    cx, s_ = (c[0] + c[-1]) // 2, int(0.16 * (b - t))
    y0, x0 = max(0, t - 20), max(0, cx - s_ // 2 - 40)
    crop = cv2.resize(full[y0:t + s_, x0:cx + s_ // 2 + 40], None, fx=4, fy=4, interpolation=cv2.INTER_CUBIC)
    Lf = detect_face_landmarks(crop)
    if Lf is None or isinstance(Lf, str):
        return Lf
    Lf = Lf / 4 + [x0, y0]
    Lcm = hc + (Lc - [close.shape[1] / 2, close.shape[0] / 2]) / HEAD_ZOOM
    return 1000 * np.median((Lcm - Lf)[FACEPOS_IDX], 0) / s


# The person, 2026-12-06, decision 42 A: 「放大圖照模型準就好：臉部位置改成對模型的頭量（不對全身照）」. A close-up is drawn
# on the model's head (guides.model_head, fitted onto the full-body photo's head); measured against the full-body photo's
# face it could not pass when that photo's head was itself off the model (ChatGPT avatar_001 v162-v167, head_045deg six
# rounds at 6.5-9.6 mm). With the figure's model at hand, the close-up's face is measured against the model's own
# landmarks projected onto that base (guides.model_face; the detector finds no face it can trust on the grey model).
MODEL_FACES = {}     # angle: (468 x 2 model landmarks in the close-up's frame, which face the camera); model_faces()


def model_faces(folder):
    """{angle: (points, near)} for the 45° / 315° close-ups of the photos in `folder`, on the model of the figure whose
    workspace holds them (model_lock.json in a folder above, its order and state as next_step has them); {} when there
    is none (photos checked on their own)"""
    try:
        import guides, next_step
        d = os.path.abspath(folder); ws = None
        for _ in range(5):
            if os.path.isfile(os.path.join(d, 'model_lock.json')):
                ws = d; break
            d = os.path.dirname(d)
        if ws is None:
            return {}
        lock = json.load(open(os.path.join(ws, 'model_lock.json'), encoding='utf-8'))
        sp = os.path.join(ws, 'avatar_state.json')
        state = json.load(open(sp, encoding='utf-8')) if os.path.isfile(sp) else {}
        order = next_step.orders().get(f'{os.path.basename(os.path.dirname(ws)).lower()}/{os.path.basename(ws)}')
        model = next_step.figure_model(order, state) if order else \
            dict(lock.get('build') or {}, follow=bool(lock.get('fitted_to')), fitted=lock.get('fitted_to'))
        if guides.the_model(model, os.path.join(ws, 'model')) is None:
            return {}
        P = guides.Photos(folder); out = {}
        for a in (0, 45, 315):                  # 0° for the mouth (11f); 11c measures 45° and 315°
            pts, near = guides.model_face(P, a)
            if pts is not None:
                out[a] = (pts, near)
        return out
    except Exception:
        return {}


def face_offset_model(m, close, model):
    """offset (mm, image x right / y down) of the close-up's face against the model's face on its base (`model`:
    model_faces()[angle]); `m` the full-body mask of that angle (its scale). None without a face, 'nomp' without mediapipe"""
    rows = np.flatnonzero(m.any(1))
    if not rows.size:
        return None
    s = (rows[-1] - rows[0]) / SPEC_HEIGHT * HEAD_ZOOM / 1000           # close-up px per mm
    Lc = detect_face_landmarks(close)
    if Lc is None or isinstance(Lc, str):
        return Lc
    Lc = Lc * (m.shape[1] / close.shape[1])                              # the base's frame is the full-body photo's size
    pts, near = model
    idx = [i for i in FACEPOS_IDX if near[i]] or FACEPOS_IDX
    return np.median((Lc - pts)[idx], 0) / s


def face_position_check(views, extra):
    """11c. [(level, label, message)]"""
    heads = extra.get('head', {})
    if MODEL_FACES:
        out = []
        for a in (45, 315):
            o = None
            if a in MODEL_FACES and a in views and a in heads and views[a].get('m') is not None and heads[a].get('im') is not None:
                o = face_offset_model(views[a]['m'], heads[a]['im'], MODEL_FACES[a])
            if isinstance(o, str):
                return [(FAIL, '放大圖臉部位置', f'找不了臉，第 11c 項無法檢查（{facemesh.available()}）')]
            if o is None:
                out.append((WARN, f'head {a}° 臉部位置', '放大圖找不到臉，或模型的頭量不到，無法比較'))
                continue
            e = float(np.hypot(*o))
            lvl = PASS if e <= FACEPOS_PASS else WARN if e <= FACEPOS_FAIL else FAIL
            msg = (f'放大圖的臉和底圖（模型的頭）上模型的臉差 {e:.1f} mm（左右 {o[0]:+.1f}、上下 {o[1]:+.1f}；'
                   f'應 ≤ {FACEPOS_PASS:g} mm，> {FACEPOS_FAIL:g} mm 判 FAIL）')
            if lvl != PASS:
                msg += (' → 眼睛、鼻子、嘴、下巴照模型圖（底圖）的位置畫：' +
                        ('、'.join(w for w, v in (('往下' if o[1] < 0 else '往上', abs(o[1])), ('往右' if o[0] < 0 else '往左', abs(o[0]))) if v >= 1.5) or '對齊') +
                        '，臉的大小和底圖一樣')
            out.append((lvl, f'head {a}° 臉部位置', msg))
        return out
    off = {}
    for a in YAW_VIEWS:
        if a in views and a in heads and views[a].get('m') is not None and heads[a].get('im') is not None:
            off[a] = face_offset(views[a]['im'], views[a]['m'], heads[a]['im'])
    if 'nomp' in [o for o in off.values() if isinstance(o, str)]:
        return [(FAIL, '放大圖臉部位置', f'找不了臉，第 11c 項無法檢查（{facemesh.available()}）')]
    ref = off.get(0)
    if ref is None:
        return [(WARN, '放大圖臉部位置', '0° 的放大圖或全身圖找不到臉，第 11c 項無法比較（第 11 / 11b 項會說明）')]
    out = []
    for a in (45, 315):
        o = off.get(a)
        if o is None:
            out.append((WARN, f'head {a}° 臉部位置', '放大圖或全身圖找不到臉，無法比較'))
            continue
        d = o - ref; e = float(np.hypot(*d))
        lvl = PASS if e <= FACEPOS_PASS else WARN if e <= FACEPOS_FAIL else FAIL
        msg = (f'放大圖的臉放回全身圖，和全身圖的臉差 {e:.1f} mm（左右 {d[0]:+.1f}、上下 {d[1]:+.1f}，以 0° 為準；'
               f'應 ≤ {FACEPOS_PASS:g} mm，> {FACEPOS_FAIL:g} mm 判 FAIL；完美照片 ≤ 0.6 mm）')
        if lvl != PASS:
            msg += (' → 放大圖和同角度全身圖的臉位置不同：烘焙時放大圖的五官會貼到錯的位置（兩層臉）。重新生成這張放大圖，'
                    '它必須是同角度全身圖頭部的 4 倍放大，眼睛、鼻子、嘴的位置和全身圖一致')
        out.append((lvl, f'head {a}° 臉部位置', msg))
    return out



# section 11f, the mouth against the model's (the person, 2026-12-06: 「加一項check 照片跟模型的嘴」「先加check」). On each
# of the 0° / 45° / 315° close-ups the face is first laid on the model's (the median offset of the eyes, nose, forehead
# and chin), then the mouth is measured where it is left: its corners, the middle of the lips, and how far the lips
# are apart beyond the model's (the model's mouth is shut). Measured on Gemini avatar_001 v193: the front close-up's
# corners 6-8 mm out (a smile with the teeth), 45° the mouth 6-7 mm high, 315° a corner 13 mm out. Shown, not yet held:
# every row is a WARN at most until the person says whether a mouth off the model's sends the photo back.
MOUTH_PASS = 3.0          # mm, a corner or the middle of the lips from the model's, the face laid on the model's
MOUTH_OPEN_PASS = 2.0     # mm, the lips further apart than the model's
MOUTH_FACE_IDX = [33, 133, 362, 263, 1, 4, 10, 152]     # eye corners, nose, forehead, chin: what lays the face on the model's
MOUTH_CORNERS, MOUTH_UPPER, MOUTH_LOWER = (61, 291), 0, 17


def mouth_offsets(close, m, model):
    """(worst corner mm, middle of the lips (x, y) mm, lips apart beyond the model's mm or None) of a close-up against
    the model's face on its base (`model`: MODEL_FACES[angle]); None without a face, 'nomp' without mediapipe"""
    rows = np.flatnonzero(m.any(1))
    if not rows.size:
        return None
    s = (rows[-1] - rows[0]) / SPEC_HEIGHT * HEAD_ZOOM / 1000           # close-up px per mm
    L = detect_face_landmarks(close)
    if L is None or isinstance(L, str):
        return L
    L = L * (m.shape[1] / close.shape[1])
    pts, near = model
    f = [i for i in MOUTH_FACE_IDX if near[i]] or MOUTH_FACE_IDX
    d = (L - pts - np.median((L - pts)[f], 0)) / s
    corners = [i for i in MOUTH_CORNERS if near[i]]
    corner = max((float(np.hypot(*d[i])) for i in corners), default=0.0)
    lips = [i for i in (MOUTH_UPPER, MOUTH_LOWER) if near[i]] or [MOUTH_UPPER, MOUTH_LOWER]
    middle = d[lips].mean(0)
    apart = float(d[MOUTH_LOWER, 1] - d[MOUTH_UPPER, 1]) if near[MOUTH_UPPER] and near[MOUTH_LOWER] else None
    return corner, middle, apart


def mouth_check(views, extra):
    """11f. [(level, label, message)]: WARN at most (see MOUTH_PASS)"""
    heads = extra.get('head', {}); out = []
    for a in (0, 45, 315):
        if a not in MODEL_FACES or a not in views or a not in heads or views[a].get('m') is None or heads[a].get('im') is None:
            continue
        o = mouth_offsets(heads[a]['im'], views[a]['m'], MODEL_FACES[a])
        if isinstance(o, str):
            return [(WARN, '嘴對模型', f'找不了臉，第 11f 項無法檢查（{facemesh.available()}）')]
        if o is None:
            out.append((WARN, f'head {a}° 嘴對模型', '放大圖找不到臉，無法比較'))
            continue
        corner, middle, apart = o
        mid = float(np.hypot(*middle))
        bad = corner > MOUTH_PASS or mid > MOUTH_PASS or (apart is not None and apart > MOUTH_OPEN_PASS)
        msg = (f'臉對齊模型之後，嘴角離模型的嘴角最遠 {corner:.1f} mm、嘴唇中間差 {mid:.1f} mm（上下 {middle[1]:+.1f}，'
               f'正數是比模型低）' + (f'、上下唇比模型多張開 {apart:.1f} mm' if apart is not None else '') +
               f'（應 ≤ {MOUTH_PASS:g} mm、張開 ≤ {MOUTH_OPEN_PASS:g} mm；模型的嘴是閉的；只報數字，不退回照片）')
        out.append((WARN if bad else PASS, f'head {a}° 嘴對模型', msg))
    return out

def body_head_crop(im, m):
    """the head of a full-body view, enlarged 4x (about the close-up scale) for the face detector"""
    r = np.flatnonzero(m.any(1))
    if not r.size:
        return None
    t, H = r[0], r[-1] - r[0]
    c = np.flatnonzero(m[t:t + int(0.08 * H)].any(0))
    if not c.size:
        return None
    cx, s_ = (c[0] + c[-1]) // 2, int(0.16 * H)
    crop = im[max(0, t - 20):t + s_, max(0, cx - s_ // 2 - 40):cx + s_ // 2 + 40]
    return cv2.resize(crop, None, fx=4, fy=4, interpolation=cv2.INTER_CUBIC)


def head_yaw_check(views, extra):
    """11b. [(level, label, message)]"""
    out = []
    heads = extra.get('head', {})
    for a in YAW_VIEWS:
        expect = min(a, 360 - a)
        close = face_yaw(heads[a]['im']) if a in heads and heads[a].get('im') is not None else None
        body = None
        if a in views and views[a].get('m') is not None:
            crop = body_head_crop(views[a]['im'], views[a]['m'])
            body = face_yaw(crop) if crop is not None else None
        if 'nomp' in (close, body):
            return [(FAIL, '頭部朝向', f'找不了臉，第 11b 項無法檢查（{facemesh.available()}）')]
        for what, y in (('head', close), ('全身', body)):
            if y is None:
                continue
            e = abs(y - expect)
            lvl = PASS if e <= YAW_PASS else WARN if e <= YAW_FAIL else FAIL
            msg = (f'臉的轉向約 {y:.0f}°，檔名 {expect}°（差 {e:.0f}°，應 ≤ {YAW_PASS:g}°，> {YAW_FAIL:g}° 判 FAIL）')
            if lvl != PASS and expect:
                msg += (' → 臉轉得' + ('不夠（頭朝鏡頭轉）' if y < expect else '太多')
                        + '：頭要朝正前方、和身體同方向，只有相機繞著轉'
                        + ('；放大圖的相機角度要和檔名相同' if what == 'head' else ''))
            out.append((lvl, f'{what} {a}° 頭部朝向', msg))
        if close is not None and body is not None and expect:
            d = abs(close - body)
            lvl = PASS if d <= YAW_PAIR_PASS else WARN if d <= YAW_PAIR_FAIL else FAIL
            msg = f'放大圖 {close:.0f}° 對全身圖 {body:.0f}°（差 {d:.0f}°，應 ≤ {YAW_PAIR_PASS:g}°，> {YAW_PAIR_FAIL:g}° 判 FAIL）'
            if lvl != PASS:
                msg += ' → 放大圖和同角度全身圖的臉朝向不同：重新生成放大圖，臉的角度和全身圖一致'
            out.append((lvl, f'head {a}° 放大圖對全身朝向', msg))
    return out


def face_check(extra):
    """11. returns list of (level, label, message)"""
    heads = extra.get('head', {})
    out = []
    M = {}
    for a in FACE_VIEWS:
        v = heads.get(a)
        if v is None or v.get('m') is None:
            out.append((FAIL, f'head {a}° 臉部', '缺少可用的頭部放大圖'))
            continue
        r = face_measures(v['im'], v['m'])
        if r == 'nomp':
            return [(FAIL, '臉部一致性', f'找不了臉，第 11 項無法檢查（{facemesh.available()}）')]
        if r is None:
            out.append((FAIL, f'head {a}° 臉部', '找不到臉（MediaPipe）：正面 / 3/4 頭部放大圖要清楚看到五官，'
                                                   '不要被頭髮遮住，也不要轉超過 45°'))
        else:
            M[a] = r
            out.append((PASS, f'head {a}° 臉部', f'找到臉，臉高 {r[2]:.0f} px'))
    if 0 not in M:
        return out
    pass_limit, fail_limit = FACE_PASS, FACE_FAIL
    for a in (45, 315):
        if a not in M:
            continue
        for k, i, what in (('prop', 0, '五官比例（眼到嘴 / 眉到下巴）'), ('hair', 1, '頭髮高度 / 臉高（頭頂到眉 / 眉到下巴）')):
            dev = (M[a][i] / M[0][i]) / FACE_BIAS[k] - 1
            lvl = PASS if abs(dev) <= pass_limit else WARN if abs(dev) <= fail_limit else FAIL
            if k == 'hair' and lvl == FAIL:
                # what it guarded against (the cameras laid on the hair's outline, two faces in the texture) is gone: the
                # ring is locked and laid on the face (facering, 2.66.116). Gemini avatar_001 v200 head_045deg: 11 % here,
                # on the result every feature within 2.6 mm, the head's outline 2 % off
                lvl = WARN
            msg = (f'{what}：{M[a][i]:.3f}，正面 {M[0][i]:.3f}，扣掉 3/4 偵測偏差後差 {100 * dev:+.1f}%'
                   f'（應在 ±{100 * pass_limit:.0f}% 內' + ('，只提醒）' if k == 'hair' else f'，> {100 * fail_limit:.0f}% 判 FAIL）'))
            if lvl != PASS:
                if k == 'hair':
                    msg += (' → 這張 3/4 放大圖的' + ('臉畫得比正面大（或頭髮比較扁）' if dev < 0 else '臉畫得比正面小（或頭髮比較蓬）') +
                            '：重建用頭髮輪廓對齊相機，臉會和正面錯開，貼圖出現兩層臉。重新生成，要求和 head_000 '
                            '同一個髮型、同樣的頭髮蓬度、同樣的臉部大小')
                else:
                    msg += ' → 五官位置和正面不同（不是同一張臉 / 表情不同），重新生成這張'
            out.append((lvl, f'head {a}° vs 0° {"五官比例" if k == "prop" else "髮高比"}', msg))
    return out


def perspective_check(good, extra):
    """10b. per ring: signed mean of the near-hand shift over the 4 diagonal views (near hand: image right at
    45° / 225°, image left at 135° / 315°). Leg-asymmetry bias cancels in the signed mean.
    Returns {ring: (p, est_distance_in_half_spans, {angle: shift})}."""
    sign = {45: 1, 135: -1, 225: 1, 315: -1}
    rings = {'main': good, 'el30': extra.get('el30', {}), 'low20': extra.get('low20', {})}
    out = {}
    for k, items in rings.items():
        vals = {a: near_hand_shift(items[a]['m']) for a in sign if a in items and items[a].get('m') is not None}
        vals = {a: x for a, x in vals.items() if x is not None}
        if len(vals) >= 3:
            p = float(np.mean([sign[a] * x for a, x in vals.items()]))
            out[k] = (p, (np.sin(np.radians(45)) / p) if p > 1e-3 else float('inf'), vals)
    return out


def project_hull(hull, phi, th, s, cu, cv, shape, D=None, Q=4, vs=0.01):
    """filled silhouette (1/Q resolution) of the voxel hull seen by an orthographic camera (D=None) or a
    perspective camera D metres from the body centre (same image scale s at the body centre)."""
    p, t = np.radians(phi), np.radians(th)
    r = np.array([np.cos(p), 0, -np.sin(p)])
    u = np.array([-np.sin(t) * np.sin(p), np.cos(t), -np.sin(t) * np.cos(p)])
    f = np.array([np.sin(p) * np.cos(t), np.sin(t), np.cos(p) * np.cos(t)])      # toward the camera
    a, b = hull @ r, hull @ u
    k_s = s
    if D is not None:
        c0 = np.array([0.0, 0.85, 0.0])
        k = D / np.maximum(0.3, D - (hull @ f - c0 @ f))
        a = c0 @ r + (a - c0 @ r) * k; b = c0 @ u + (b - c0 @ u) * k
        k_s = s * k.max()
    H_, W_ = shape[0] // Q, shape[1] // Q
    img = np.zeros((H_, W_), np.uint8)
    c = ((cu + s * a) / Q).astype(int); rr = ((cv - s * b) / Q).astype(int)
    ok = (c >= 0) & (c < W_) & (rr >= 0) & (rr < H_)
    img[rr[ok], c[ok]] = 1
    kk = 2 * int(np.ceil(k_s * vs / Q)) + 1                 # close the gaps between projected voxels
    img = cv2.morphologyEx(img, cv2.MORPH_CLOSE, np.ones((kk, kk), np.uint8))
    ff = img * 255; mk = np.zeros((H_ + 2, W_ + 2), np.uint8)
    cv2.floodFill(ff, mk, (0, 0), 128)
    return ff != 128


def fit_view(hull, m, phi, th, D=None, init=None, Q=4, scale=None):
    """fit scale / offsets (and ±4° of angle) of the hull projection to the photo mask by IoU; a given scale
    (fixed camera distance, section 10d) is kept. Returns (iou, params)."""
    ms = cv2.resize(m.astype(np.uint8), (m.shape[1] // Q, m.shape[0] // Q), interpolation=cv2.INTER_AREA) > 0

    def score(x):
        img = project_hull(hull, x[3], x[4], x[0], x[1], x[2], m.shape, D, Q)
        return (img & ms).sum() / max(1, (img | ms).sum())
    if init is None:
        t, b, l, r_ = bbox(m)
        p, tt = np.radians(phi), np.radians(th)
        rr = np.array([np.cos(p), 0, -np.sin(p)]); uu = np.array([-np.sin(tt) * np.sin(p), np.cos(tt), -np.sin(tt) * np.cos(p)])
        a, bb = hull @ rr, hull @ uu
        s0 = (b - t) / (bb.max() - bb.min()) if scale is None else scale
        x = [s0, (l + r_) / 2 - s0 * (a.max() + a.min()) / 2, (t + b) / 2 + s0 * (bb.max() + bb.min()) / 2, phi, th]
    else:
        x = list(init)
    best = (score(x), x)
    for frac in (0.04, 0.015, 0.005):
        steps = [(0, x[0] * frac), (1, 400 * frac), (2, 400 * frac), (3, 100 * frac), (4, 100 * frac)][scale is not None:]
        improved = True
        while improved:
            improved = False
            for i, d in steps:
                for sg in (1, -1):
                    y = list(best[1]); y[i] += sg * d
                    if i == 3 and abs(y[3] - phi) > 4 or i == 4 and abs(y[4] - th) > 4:
                        continue
                    v = score(y)
                    if v > best[0] + 1e-4:
                        best = (v, y); improved = True
    return best


def ring_consistency(good, extra, out_png):
    """10. project the main-ring hull into every body view (main ring leave-one-out, el30, low20), paint
    red = hull beyond the photo, blue = photo beyond the hull, and test perspective. Returns result rows."""
    views = [('main', a, v) for a, v in sorted(good.items())] + \
            [(cat, a, v) for cat in ('el30', 'low20') for a, v in sorted(extra.get(cat, {}).items()) if v.get('m') is not None]
    full_hull = quick_hull(good)
    rows, tiles = [], []
    main_scales = []
    for cat, a, v in views:
        hull = quick_hull({k: w for k, w in good.items() if k != a}) if cat == 'main' else full_hull
        m = v['m']; th = RING_EL[cat]
        # fixed camera distance: the tilted rings are drawn at the level ring's scale (section 10d checks it)
        scale = float(np.median(main_scales)) if cat != 'main' and main_scales else None
        iou_o, x_o = fit_view(hull, m, a, th, scale=scale)
        if cat == 'main':
            main_scales.append(x_o[0])
        Q = 4
        ms = cv2.resize(m.astype(np.uint8), (m.shape[1] // Q, m.shape[0] // Q), interpolation=cv2.INTER_AREA) > 0
        img = project_hull(hull, x_o[3], x_o[4], x_o[0], x_o[1], x_o[2], m.shape, None, Q)
        k3 = np.ones((3, 3), np.uint8)
        blue = ms & (cv2.dilate(img.astype(np.uint8), k3) == 0)          # photo has body, hull does not
        red = img & (cv2.dilate(ms.astype(np.uint8), k3) == 0)           # hull has body, photo does not
        cover = 1 - blue.sum() / max(1, ms.sum())
        red_fr = red.sum() / max(1, ms.sum())
        # where is the blue? hands = outer part of the span, head = top, feet = bottom, else body
        where = {}
        by, bx = np.nonzero(blue)
        if len(by):
            fy, fx = np.nonzero(ms); t_, b_, l_, r_ = fy.min(), fy.max(), fx.min(), fx.max()
            band = ms[int(t_ + 0.70 * (b_ - t_)):int(t_ + 0.93 * (b_ - t_))]
            axis = np.nonzero(band)[1].mean() if band.any() else (l_ + r_) / 2
            half = max(1, (r_ - l_) / 2)
            hand = np.abs(bx - axis) > 0.55 * half
            head = ~hand & (by < t_ + 0.14 * (b_ - t_))
            feet = ~hand & (by > t_ + 0.90 * (b_ - t_))
            for k_, sel_ in (('手', hand), ('頭', head), ('腳', feet), ('身體 / 腿', ~hand & ~head & ~feet)):
                if sel_.mean() >= 0.15:
                    where[k_] = float(sel_.mean())
        rows.append(dict(cat=cat, ang=a, name=v['name'], iou=iou_o, cover=cover, red=red_fr, where=where))
        # overlay tile: photo, red / blue painted, cropped to the figure
        sm = cv2.resize(v['im'], (ms.shape[1], ms.shape[0]), interpolation=cv2.INTER_AREA)
        sm[red] = (0, 0, 255); sm[blue] = (255, 0, 0)
        ys, xs = np.nonzero(ms | img)
        tile = sm[max(0, ys.min() - 8):ys.max() + 8, max(0, xs.min() - 8):xs.max() + 8]
        sc = 300 / tile.shape[0]; tile = cv2.resize(tile, (max(1, int(tile.shape[1] * sc)), 300))
        tile = cv2.copyMakeBorder(tile, 40, 0, 0, max(0, 260 - tile.shape[1]), cv2.BORDER_CONSTANT, value=(255, 255, 255))
        lab = f'{cat} {a}' if cat != 'main' else f'main {a} (LOO)'
        cv2.putText(tile, lab, (4, 16), 0, 0.5, (0, 0, 0), 1)
        cv2.putText(tile, f'cover {100 * cover:.1f}%  red {100 * red_fr:.0f}%', (4, 34), 0, 0.45,
                    (0, 0, 200) if cover < 0.95 else (0, 120, 0), 1)
        tiles.append(tile)
    hmax = max(t.shape[0] for t in tiles)
    tiles = [cv2.copyMakeBorder(t, 0, hmax - t.shape[0], 0, 0, cv2.BORDER_CONSTANT, value=(255, 255, 255)) for t in tiles]
    per = 8
    lines_ = []
    for i in range(0, len(tiles), per):
        row = tiles[i:i + per]
        lines_.append(np.hstack(row))
    wmax = max(l.shape[1] for l in lines_)
    lines_ = [cv2.copyMakeBorder(l, 0, 0, 0, wmax - l.shape[1], cv2.BORDER_CONSTANT, value=(255, 255, 255)) for l in lines_]
    sheet = np.vstack(lines_)
    sheet = cv2.copyMakeBorder(sheet, 0, 30, 0, 0, cv2.BORDER_CONSTANT, value=(255, 255, 255))
    cv2.putText(sheet, 'blue = photo has body, main-ring shape does not (must be ~0)   red = shape beyond photo (info)',
                (8, sheet.shape[0] - 10), 0, 0.55, (0, 0, 0), 1)
    cv2.imwrite(out_png, sheet)
    return rows


def grey_blob(im, m):
    """largest light, colourless blob stuck to the body outline (AI smudge). Blobs touching the image border are
    ignored (limbs cut by the frame). Returns its area as a fraction of the body area and its bbox."""
    lab = cv2.cvtColor(im, cv2.COLOR_BGR2LAB).astype(np.float32)
    ch = np.hypot(lab[..., 1] - 128, lab[..., 2] - 128)
    g = (m & (ch < 6) & (lab[..., 0] > 170)).astype(np.uint8)
    g = cv2.morphologyEx(g, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    outer = m & (cv2.distanceTransform(m.astype(np.uint8), cv2.DIST_L2, 5) < 6)
    H_, W_ = m.shape
    n, lb, st, _ = cv2.connectedComponentsWithStats(g)
    best, box = 0, None
    for i in range(1, n):
        x, y, w, h, area = st[i]
        if area < 400 or x <= 1 or y <= 1 or x + w >= W_ - 1 or y + h >= H_ - 1:
            continue
        if ((lb == i) & outer).sum() > 0.6 * area ** 0.5 and area > best:
            best, box = area, (int(x), int(y), int(w), int(h))
    return best / max(1, m.sum()), box


def skin_lightness(im, m):
    hsv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV)
    skin = m & (hsv[..., 0] < 25) & (hsv[..., 1] > 40) & (hsv[..., 2] > 120)
    if skin.sum() < 500:
        return None
    return float(cv2.cvtColor(im, cv2.COLOR_BGR2LAB)[..., 0][skin].mean())


REGION_LIGHTNESS = {
    'feet': ('腳部', (100, 210, 255)),
    'top': ('上衣', (195, 65, 230)),
    'pants': ('褲子', (240, 80, 65)),
    'hair': ('頭髮', (55, 170, 240)),
    'skin': ('身體皮膚', (90, 225, 80)),
}
REGION_LUMA_LIMIT = 18.0  # 8-bit OpenCV Lab L channel; coarse screen, WARN only (10f checks the same surface)
REGION_LUMA_RELIABLE_PIXELS = 500  # after scaling the image to at most 768 pixels on the long edge
REGION_LUMA_REFERENCE_VIEWS = 3
# The same region seen from another direction is a different surface (a close-up shows only the collar, the top
# view the shoulder tops, the front hair includes the hairline), so like is compared with like: a +30° / −20° view
# with the level view at the same azimuth, a level view or close-up with the median of the other views of its
# group; the single top view compares only its hair and skin with the level ring.
REGION_TOP_VIEW = ('hair', 'skin')


def photo_region_lightness(im, mask, category):
    """Estimate disjoint visible regions for this white-background, rose-top avatar."""
    h, w = im.shape[:2]
    scale = min(1.0, 768 / max(h, w))
    size = (max(1, round(w * scale)), max(1, round(h * scale)))
    picture = cv2.resize(im, size, interpolation=cv2.INTER_AREA)
    foreground = cv2.resize(mask.astype(np.uint8), size, interpolation=cv2.INTER_NEAREST)
    if not foreground.any():
        return picture, np.zeros(foreground.shape, np.uint8), {}
    top, bottom, left, right = bbox(foreground)
    y = (np.arange(size[1])[:, None] - top) / max(1, bottom - top)
    x = (np.arange(size[0])[None, :] - (left + right) / 2) / max(1, right - left)
    interior = cv2.erode(foreground, np.ones((3, 3), np.uint8)).astype(bool)
    light, a, b = np.moveaxis(cv2.cvtColor(picture, cv2.COLOR_BGR2LAB), -1, 0)
    a, b = a.astype(np.int16), b.astype(np.int16)
    warm_skin = (b >= 134) & (b >= a - 4)
    rose = (a >= 135) & (a - b >= 3)
    neutral = (np.abs(a - 128) <= 11) & (np.abs(b - 128) <= 9)
    if category == 'top':
        hair = (np.abs(x) <= .13) & (light < 142) & warm_skin
        upper = (np.abs(x) <= .26) & rose
        feet = pants = np.zeros(interior.shape, dtype=bool)
    elif category == 'head':
        hair = (y <= .18) | ((y <= .78) & (light < 142) & warm_skin)
        upper = (y >= .58) & rose
        feet = pants = np.zeros(interior.shape, dtype=bool)
    else:
        hair = (np.abs(x) <= .32) & ((y <= .055) | ((y <= .17) & (light < 142) & warm_skin))
        upper = (y >= .16) & (y <= .52) & (np.abs(x) <= .37) & rose
        feet = (y >= .89) & warm_skin
        pants = (y >= .43) & neutral & ~warm_skin
    labels = np.zeros(interior.shape, np.uint8)
    stats = {}
    minimum = max(40, round(.001 * np.count_nonzero(interior)))
    regions = dict(feet=feet, top=upper & ~hair, pants=pants, hair=hair, skin=warm_skin)
    for code, region in enumerate(REGION_LIGHTNESS, 1):
        candidate = (interior & regions[region] & (labels == 0)).astype(np.uint8)
        candidate = cv2.morphologyEx(candidate, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)).astype(bool)
        pixels = int(np.count_nonzero(candidate))
        if pixels >= minimum:
            labels[candidate] = code
            stats[region] = (float(np.median(light[candidate])), pixels)
    return picture, labels, stats


def report_region_lightness(views, extra, output_dir=None):
    """Compare same-kind lightness samples with the horizontal photos."""
    photos = [('main', a, v) for a, v in sorted(views.items())]
    photos.extend((cat, a, v) for cat, ring in extra.items() for a, v in sorted(ring.items()))
    samples = {}
    if output_dir is not None:
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        palette = np.array([(0, 0, 0), *(color for _, color in REGION_LIGHTNESS.values())], dtype=np.uint8)
    for cat, angle, photo in photos:
        mask = photo.get('m')
        if mask is None:
            samples[cat, angle] = {}
            continue
        picture, labels, stats = photo_region_lightness(photo['im'], mask, cat)
        samples[cat, angle] = stats
        if output_dir is not None:
            overlay = cv2.addWeighted(picture, .55, palette[labels], .45, 0)
            overlay[labels == 0] = picture[labels == 0]
            cv2.imwrite(str(output_dir / (Path(photo['name']).stem + '_regions.png')), overlay)
    rows = []
    begin('9b', f'分區亮度粗篩（各區域 Lab L 中位數，俯角／仰角對同角度水平圖，水平主環與頭部放大圖對同組其他張，俯視圖只比頭髮和皮膚。'
          f'亮差 > {REGION_LUMA_LIMIT:g}/255 報 WARN，只供複核，同一表面的亮度由第 10f 項驗收）')
    for cat, angle, photo in photos:
        name = photo['name']
        stats = samples[cat, angle]
        details = []
        levels = []
        for region, (label, _) in REGION_LIGHTNESS.items():
            lightness, count = stats.get(region, (None, 0))
            if cat in ('el30', 'low20'):          # the level view at the same azimuth sees nearly the same surface
                reference, needed = ([samples['main', angle][region]]
                                     if region in samples.get(('main', angle), {}) else []), 1
            else:                                 # level ring / close-ups: the other views of the same group
                ring_ref = 'main' if cat == 'top' else cat
                reference = [v[region] for (ring, a), v in samples.items()
                             if ring == ring_ref and (ring, a) != (cat, angle) and region in v]
                needed = REGION_LUMA_REFERENCE_VIEWS
            if cat in ('top', 'head') and region not in REGION_TOP_VIEW:   # close-ups show a sliver of the top
                reference = []
            large_reference = [value for value, pixels in reference if pixels >= REGION_LUMA_RELIABLE_PIXELS]
            reliable_reference = len(large_reference) >= needed
            reference_values = large_reference if reliable_reference else [value for value, _ in reference]
            ref = float(np.median(reference_values)) if len(reference_values) >= needed else None
            delta = None if lightness is None or ref is None else lightness - ref
            if lightness is None:
                level = 'NOT_MEASURED'
                details.append(f'{label}未量測')
            elif delta is None:
                level = 'NO_REFERENCE'
                details.append(f'{label} L={lightness:.1f}（不比較：同環參考不足或看到的是不同表面）')
            else:
                level = WARN if abs(delta) > REGION_LUMA_LIMIT else PASS
                levels.append(level)
                evidence = '' if level == PASS else f'，{count} px、{len(large_reference)} 張足量參考'
                details.append(f'{label} L={lightness:.1f}（差 {delta:+.1f}/255，{level}{evidence}）')
            rows.append((name, region, label, lightness, count, ref, delta, level))
        level = FAIL if FAIL in levels else WARN if WARN in levels or not levels else PASS
        report(level, name + ' 分區亮度', '、'.join(details))
    if output_dir is not None:
        with (output_dir / 'region_brightness.csv').open('w', encoding='utf-8-sig', newline='') as file:
            writer = csv.writer(file)
            writer.writerow(('image', 'region', 'label', 'median_l', 'pixels', 'reference_l', 'delta_l', 'status'))
            writer.writerows(rows)


def report_blob(tag, im, m):
    fr, box = grey_blob(im, m)
    if fr >= SPECK_WARN:
        report(FAIL if fr >= SPECK_FAIL else WARN, tag + ' 灰白雜點',
               f'身體輪廓上有一塊偏白、沒有顏色的色塊，佔身體 {100 * fr:.1f}%（位置 x={box[0]}, y={box[1]}, '
               f'{box[2]}x{box[3]} 像素）；看起來是 AI 留下的雜點，重建時會被當成身體並貼到皮膚上，請清除後重新生成')


def hand_row_fraction(m):
    """vertical position of the outermost (left & right) points, as a fraction of height from the top"""
    t, b, l, r = bbox(m)
    yl = np.nonzero(m[:, l])[0].mean()
    yr = np.nonzero(m[:, r])[0].mean()
    return ((yl - t) / (b - t), (yr - t) / (b - t))


# ---------------------------------------------------------------- head overlap
C0 = np.array([0.0, SPEC_HEIGHT / 2, 0.0])          # body centre; set again by main() from --height


def camera_axes(phi, th):
    """image right r, image up u, toward-camera f (unit vectors)"""
    p, t = np.radians(phi), np.radians(th)
    r = np.array([np.cos(p), 0.0, -np.sin(p)])
    u = np.array([-np.sin(t) * np.sin(p), np.cos(t), -np.sin(t) * np.cos(p)])
    f = np.array([np.sin(p) * np.cos(t), np.sin(t), np.cos(p) * np.cos(t)])
    return r, u, f


def camera_project(P, c):
    """(col, row) arrays for points P (N, 3)"""
    r, u, f = camera_axes(c['phi'], c['th'])
    D = c.get('D')
    if not D:
        return c['cu'] + c['s'] * (P @ r), c['cv'] - c['s'] * (P @ u)
    Q = P - C0
    k = D / np.maximum(0.05 * D, D - Q @ f)
    return c['cu'] + c['s'] * (C0 @ r + k * (Q @ r)), c['cv'] - c['s'] * (C0 @ u + k * (Q @ u))


def camera_toward(P, c):
    """unit vectors from the points toward the camera (N, 3)"""
    _, _, f = camera_axes(c['phi'], c['th'])
    D = c.get('D')
    if not D:
        return np.broadcast_to(f, P.shape)
    v = C0 + D * f - P
    return v / np.linalg.norm(v, axis=1, keepdims=True)


def camera_depth(P, c):
    """larger = closer to the camera (for z-buffers)"""
    _, _, f = camera_axes(c['phi'], c['th'])
    D = c.get('D')
    if not D:
        return P @ f
    return -np.linalg.norm(C0 + D * f - P, axis=1)


FRONT = 'head_000deg'
CHEEKS = (('左臉頰', 'head_045deg', 1), ('右臉頰', 'head_315deg', -1))
MIN_SAMPLES = 60
# Brightness thresholds use the 0–255 grayscale scale unless noted.
# calibrated on perfect photos (flat render, lighting perfectly consistent): mean skin brightness per view differs
# up to 6 % (each view shows different skin), the cheek quantiles up to 11 / 255. The same-surface comparison of
# section 10f measures lighting directly.
EXPOSURE_MAX_DIFF = ease.rule('gate1.EXPOSURE_WARN', 0.07)
PHOTO_CHEEK_MAX_DIFF = 12.0
# lightness P90 through the reconstructed head (#28, perfect photos): cheeks 13–16, full-body head vs close-up 20–30
# (mostly hair edges and mesh error, not light); lighting itself is measured on the photos (10f / 10g)
PROJECTED_LUMA_PASS = ease.rule('gate2.PROJECTED_LUMA_PASS', 20.0)
BODY_HEAD_LUMA_PASS = ease.rule('gate2.BODY_HEAD_LUMA_PASS', 35.0)


def projected_samples(points, normals, cam, image, mask):
    """Sample luma on surface points visible in this source photo."""
    col, row = camera_project(points, cam)
    height, width = image.shape
    in_frame = (col >= 1) & (row >= 1) & (col < width - 2) & (row < height - 2)
    col = np.clip(col, 0, width - 1)
    row = np.clip(row, 0, height - 1)
    incidence = np.einsum('ij,ij->i', normals, camera_toward(points, cam))

    cell = 4
    grid_width, grid_height = width // cell + 1, height // cell + 1
    x, y = (col / cell).astype(int), (row / cell).astype(int)
    depth = camera_depth(points, cam)
    depth_grid = np.full((grid_height, grid_width), -1e9, dtype=np.float32)
    np.maximum.at(depth_grid, (y[in_frame], x[in_frame]), depth[in_frame])
    visible = depth >= cv2.dilate(depth_grid, np.ones((3, 3), np.uint8))[y, x] - 0.012
    col_index, row_index = np.rint(col).astype(int), np.rint(row).astype(int)
    valid = in_frame & visible & (incidence > 0.2) & (mask[row_index, col_index] > 0)
    return col_index, row_index, image[row_index, col_index].astype(float), valid


def read_view(folder, work, stem):
    image = cv2.imread(str(folder / f'{stem}.jpg'), cv2.IMREAD_GRAYSCALE)
    mask = cv2.imread(str(work / f'mask_{stem}.png'), cv2.IMREAD_GRAYSCALE)
    if image is None or mask is None or image.shape != mask.shape:
        raise ValueError(f'{stem} 缺少可配對的照片或遮罩')
    mask = cv2.erode(mask, np.ones((9, 9), np.uint8))
    return image, mask


def head_surface_samples(vertices, normals, triangles, spacing=0.002, top=1.40):
    """points spread evenly over the head surface (about one per `spacing` squared), normals interpolated: the
    cheek comparison must not depend on how dense the mesh is (the MakeHuman template has a few vertices per cm²
    on the cheek, the hull mesh many, so the same cheek gave 2-43 samples instead of hundreds)"""
    T = triangles[(vertices[triangles][:, :, 1] >= top).any(1)]
    a, b, c = (vertices[T[:, k]] for k in range(3))
    area = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
    rng = np.random.default_rng(0)
    n = np.floor(area / spacing ** 2 + rng.random(len(T))).astype(int)      # expected count = area / spacing²
    idx = np.repeat(np.arange(len(T)), n)
    u, v = rng.random(len(idx)), rng.random(len(idx))
    flip = u + v > 1
    u[flip], v[flip] = 1 - u[flip], 1 - v[flip]
    w = 1 - u - v
    Ti = T[idx]
    P = w[:, None] * vertices[Ti[:, 0]] + u[:, None] * vertices[Ti[:, 1]] + v[:, None] * vertices[Ti[:, 2]]
    N = w[:, None] * normals[Ti[:, 0]] + u[:, None] * normals[Ti[:, 1]] + v[:, None] * normals[Ti[:, 2]]
    N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-12
    keep = P[:, 1] >= top
    return P[keep], N[keep]


def cheek_band(landmarks, shape, col, row):
    """Locate the transition around the eroded landmark outline used for the frontal bake."""
    face = np.zeros(shape, np.uint8)
    hull = cv2.convexHull(np.rint(landmarks).astype(np.int32))
    cv2.fillConvexPoly(face, hull, 1)
    face = cv2.erode(face, np.ones((61, 61), np.uint8))
    inside = cv2.distanceTransform(face, cv2.DIST_L2, 3)
    outside = cv2.distanceTransform(1 - face, cv2.DIST_L2, 3)

    top, bottom = landmarks[:, 1].min(), landmarks[:, 1].max()
    face_height = bottom - top
    cheek_rows = (row >= top + 0.45 * face_height) & (row <= top + 0.90 * face_height)
    return cheek_rows & (inside[row, col] <= 32) & (outside[row, col] <= 32)


# MediaPipe landmark indices. Keep the mouth out of the scale/translation fit.
FEATURE_POINTS = (
    ('眼部', (33, 133, 159, 145, 263, 362, 386, 374)),
    ('鼻部', (1, 2, 4, 98, 327)),
    ('嘴部', (61, 291, 13, 14, 17, 0)),
)
# landmark offsets between views, fraction of the 2048 px frame; calibrated on perfect photos reconstructed with the
# spec angles (#28): up to 23.6 px (1.15 %), so pass ≤ 1.35 % (27.6 px), FAIL > 2 % (41 px)
ALIGNMENT_REVIEW_FRACTION = 0.0135
ALIGNMENT_FAIL_FRACTION = ease.rule('gate2.ALIGNMENT_FAIL_FRACTION', 0.02)
ALIGNMENT_FAIL_MIN_POINTS = 3

# Tuple endpoints use the mean image position of the specified landmarks.
RIGHT_EYE_CENTER, LEFT_EYE_CENTER = (33, 133), (362, 263)
EYE_MIDLINE = RIGHT_EYE_CENTER + LEFT_EYE_CENTER
MOUTH_CENTER = (13, 14)
FACE_DIMENSIONS = (
    ('眼距（眼角中點）', RIGHT_EYE_CENTER, LEFT_EYE_CENTER),
    ('內眼角距', (133,), (362,)),
    ('外眼角距', (33,), (263,)),
    ('右眼寬', (33,), (133,)),
    ('左眼寬', (362,), (263,)),
    ('右眼開合', (159,), (145,)),
    ('左眼開合', (386,), (374,)),
    ('鼻翼寬', (98,), (327,)),
    ('鼻樑至鼻尖', (168,), (1,)),
    ('眼線中心至鼻尖', EYE_MIDLINE, (1,)),
    ('鼻底至上唇', (2,), (0,)),
    ('嘴寬', (61,), (291,)),
    ('唇部開合', (13,), (14,)),
    ('嘴部中心至下巴', MOUTH_CENTER, (152,)),
    ('顴部寬', (234,), (454,)),
    ('下顎寬', (172,), (397,)),
    ('前額至下巴', (10,), (152,)),
)
FEATURE_ANCHORS = tuple(dict.fromkeys(
    [(index,) for _, indices in FEATURE_POINTS for index in indices] +
    [anchor for _, first, second in FACE_DIMENSIONS for anchor in (first, second)]))
DIMENSION_REVIEW_FRACTION = 0.04
DIMENSION_REVIEW_MIN_PX = 2.0
DIMENSION_FAIL_FRACTION = ease.rule('gate2.DIMENSION_FAIL_FRACTION', 0.08)
DIMENSION_FAIL_MIN_PX = ease.rule('gate2.DIMENSION_FAIL_MIN_PX', 5.0)
# Gate stable dimensions with reliable paired landmarks. Openings/face outlines stay advisory.
CRITICAL_DIMENSIONS = {
    '眼距（眼角中點）', '內眼角距', '外眼角距', '右眼寬', '左眼寬',
    '鼻翼寬', '鼻樑至鼻尖', '嘴寬',
}


def mesh_point_at(pixel, triangles, projected, depths):
    """Find the foremost surface point under a pixel in an orthographic view."""
    x, y = pixel
    cols, rows = projected[:, :, 0], projected[:, :, 1]
    candidates = np.flatnonzero(
        (cols.min(1) <= x) & (cols.max(1) >= x) &
        (rows.min(1) <= y) & (rows.max(1) >= y))
    if not len(candidates):
        return None, None

    a, b, c = projected[candidates].transpose(1, 0, 2)
    edge1, edge2 = b - a, c - a
    delta = pixel - a
    denominator = edge1[:, 0] * edge2[:, 1] - edge1[:, 1] * edge2[:, 0]
    nondegenerate = np.abs(denominator) > 1e-9
    safe = np.where(nondegenerate, denominator, 1)
    w1 = (delta[:, 0] * edge2[:, 1] - delta[:, 1] * edge2[:, 0]) / safe
    w2 = (edge1[:, 0] * delta[:, 1] - edge1[:, 1] * delta[:, 0]) / safe
    weights = np.column_stack((1 - w1 - w2, w1, w2))
    inside = nondegenerate & (weights.min(1) >= -1e-7)
    if not inside.any():
        return None, None

    hit_indices = candidates[inside]
    hit_weights = weights[inside]
    front = np.argmax((depths[hit_indices] * hit_weights).sum(1))
    triangle = triangles[hit_indices[front]]
    point = hit_weights[front] @ triangle
    normal = np.cross(triangle[1] - triangle[0], triangle[2] - triangle[0])
    return point, normal / max(np.linalg.norm(normal), 1e-12)


def estimate_scale_translation(projected, observed):
    """Fit a single positive isotropic scale and a translation in pixel space."""
    x_center, y_center = projected.mean(0), observed.mean(0)
    x, y = projected - x_center, observed - y_center
    variance = np.sum(x * x)
    if variance <= 1e-9:
        return None
    scale = np.sum(x * y) / variance
    if scale <= 0:
        return None
    return scale, y_center - scale * x_center


def projected_triangles(triangles, cam):
    flat = triangles.reshape(-1, 3)
    xy = np.column_stack(camera_project(flat, cam)).reshape(-1, 3, 2)
    return xy, camera_depth(flat, cam).reshape(-1, 3)


def landmark_correspondences(triangles, front_cam, side_cam, frontal, oblique):
    front_xy, front_depth = projected_triangles(triangles, front_cam)
    side_xy, side_depth = projected_triangles(triangles, side_cam)
    _, _, direction = camera_axes(side_cam['phi'], side_cam['th'])
    samples = {}
    for anchor in FEATURE_ANCHORS:
        point, normal = mesh_point_at(frontal[list(anchor)].mean(0), triangles, front_xy, front_depth)
        if point is None or normal @ direction < 0.25:
            continue
        pixel = np.array(camera_project(point, side_cam))
        visible, _ = mesh_point_at(pixel, triangles, side_xy, side_depth)
        if visible is None or np.linalg.norm(visible - point) > 0.008:
            continue
        samples[anchor] = (pixel, oblique[list(anchor)].mean(0))
    return samples


def group_landmark_samples(samples):
    pairs = {}
    for label, indices in FEATURE_POINTS:
        visible = [samples[(i,)] for i in indices if (i,) in samples]
        if visible:
            pairs[label] = tuple(np.asarray(visible).transpose(1, 0, 2))
        else:
            pairs[label] = (np.empty((0, 2)), np.empty((0, 2)))
    return pairs


def dimension_status(label, difference, fraction, calibrated):
    # Feature sizes read by MediaPipe on 3/4 close-ups against the reconstructed face differ by up to 29 % on perfect
    # photos (#28): MediaPipe's 3/4 bias and the silhouette-built face, not the photos. Reported for diagnosis only.
    return 'INFO'
    if (calibrated and label in CRITICAL_DIMENSIONS
            and abs(difference) > DIMENSION_FAIL_MIN_PX
            and abs(fraction) > DIMENSION_FAIL_FRACTION):
        return FAIL
    if abs(difference) > DIMENSION_REVIEW_MIN_PX and abs(fraction) > DIMENSION_REVIEW_FRACTION:
        return WARN
    return PASS


def report_face_dimensions(side, samples, scale):
    """Compare distances in the same view, before and after correcting global scale."""
    failed = False
    for label, first, second in FACE_DIMENSIONS:
        if first not in samples or second not in samples:
            print(f'[INFO] 五官尺寸 {side} {label}：共同可見點不足')
            continue
        projected_a, observed_a = samples[first]
        projected_b, observed_b = samples[second]
        expected = float(np.linalg.norm(projected_a - projected_b))
        observed = float(np.linalg.norm(observed_a - observed_b))
        if expected < 1.0:
            print(f'[INFO] 五官尺寸 {side} {label}：投影距離小於 1 px')
            continue

        reference = expected * scale if scale is not None else expected
        difference = observed - reference
        fraction = difference / reference
        level = dimension_status(label, difference, fraction, scale is not None)
        failed |= level == FAIL
        resized = f'，縮放後投影 {reference:.1f} px' if scale is not None else ''
        suffix = '縮放後差' if scale is not None else '原始差'
        print(f'[{level}] 五官尺寸 {side} {label}：原始投影 {expected:.1f} px，照片 {observed:.1f} px'
              f'{resized}；{suffix} {difference:+.1f} px（{100 * fraction:+.1f}%）')
    return failed


# Each endpoint comes from the side where it faces the camera.
BILATERAL_DIMENSIONS = (
    ('眼距（眼角中點）', RIGHT_EYE_CENTER, LEFT_EYE_CENTER),
    ('外眼角距', (33,), (263,)),
    ('嘴寬', (61,), (291,)),
    ('顴部寬', (234,), (454,)),
    ('下顎寬', (172,), (397,)),
)


def oblique_endpoints_to_front(side, samples, fit, triangles, front_cam, side_cam):
    """Back-project the visible, nearer half of an oblique photo to frontal pixels."""
    scale, shift = fit
    near_index = 0 if side == 'head_315deg' else 1
    anchors = {(first, second)[near_index] for _, first, second in BILATERAL_DIMENSIONS}
    side_xy, side_depth = projected_triangles(triangles, side_cam)
    front_xy, front_depth = projected_triangles(triangles, front_cam)
    _, _, side_direction = camera_axes(side_cam['phi'], side_cam['th'])
    projected = {}
    for anchor in anchors.intersection(samples):
        normalized_pixel = (samples[anchor][1] - shift) / scale
        point, normal = mesh_point_at(normalized_pixel, triangles, side_xy, side_depth)
        if point is None or normal @ side_direction < 0.25:
            continue
        pixel = np.array(camera_project(point, front_cam))
        visible, _ = mesh_point_at(pixel, triangles, front_xy, front_depth)
        if visible is not None and np.linalg.norm(visible - point) <= 0.008:
            projected[anchor] = pixel
    return projected


def report_bilateral_dimensions(frontal, back_projected, overlay_kpis=None):
    """Compare frontal spans using one visible endpoint from each oblique view."""
    right = back_projected.get('head_315deg', {})
    left = back_projected.get('head_045deg', {})
    failed = False
    for label, first, second in BILATERAL_DIMENSIONS:
        if first not in right or second not in left:
            print(f'[INFO] 五官尺寸 斜面回投正面 {label}：左右可見端點不足')
            continue
        reference = float(np.linalg.norm(frontal[list(first)].mean(0) - frontal[list(second)].mean(0)))
        if reference < 1.0:
            print(f'[INFO] 五官尺寸 斜面回投正面 {label}：正面距離小於 1 px')
            continue
        estimated = float(np.linalg.norm(right[first] - left[second]))
        difference = estimated - reference
        fraction = difference / reference
        level = dimension_status(label, difference, fraction, calibrated=True)
        failed |= level == FAIL
        if overlay_kpis is not None and first == RIGHT_EYE_CENTER and second == LEFT_EYE_CENTER:
            overlay_kpis['bilateral_eye_span'] = (100 * fraction, level)
        print(f'[{level}] 五官尺寸 斜面回投正面 {label}：正面照片 {reference:.1f} px，'
              f'左右斜面回投 {estimated:.1f} px；差 {difference:+.1f} px（{100 * fraction:+.1f}%）')
    return failed


def report_landmark_alignment(work, cameras, frontal, vertices, photo_height, overlay_kpis=None):
    min_count = max(index for anchor in FEATURE_ANCHORS for index in anchor) + 1
    sides = [(f'head_{angle}deg', work / f'face_lm33_{angle}.npy') for angle in ('045', '315')]
    if len(frontal) < min_count or not any(path.is_file() for _, path in sides):
        print('[WARN] 五官投影：取樣資料不足，需要正面與斜面特徵點')
        return False
    try:
        with np.load(work / 'uvmesh.npz') as mesh:
            triangles = vertices[mesh['tri']]
        triangles = triangles[(triangles[:, :, 1] >= 1.36).any(1)]
    except (OSError, KeyError, IndexError, ValueError) as error:
        print(f'[WARN] 五官投影：無法讀取三角網格（{error}）')
        return False

    limit = photo_height * ALIGNMENT_REVIEW_FRACTION
    fail_limit = photo_height * ALIGNMENT_FAIL_FRACTION
    back_projected = {}
    failed = False
    for side, path in sides:
        if not path.is_file() or side not in cameras:
            print(f'[WARN] 五官投影 {side}：缺少斜面特徵點或相機')
            continue
        if cameras[FRONT].get('D') or cameras[side].get('D'):
            print(f'[WARN] 五官投影 {side}：需要正交頭部相機')
            continue
        try:
            oblique = np.load(path)
            if (oblique.ndim != 2 or oblique.shape[0] < min_count or oblique.shape[1] < 2
                    or not np.isfinite(oblique[:, :2]).all()):
                raise ValueError('斜面特徵點無效')
        except (OSError, ValueError) as error:
            print(f'[WARN] 五官投影 {side}：{error}')
            continue

        samples = landmark_correspondences(triangles, cameras[FRONT], cameras[side], frontal, oblique[:, :2])
        pairs = group_landmark_samples(samples)
        eyes, nose = pairs['眼部'], pairs['鼻部']
        fit = None
        if len(eyes[0]) >= 2 and len(nose[0]) >= 2:
            fit = estimate_scale_translation(np.vstack((eyes[0], nose[0])), np.vstack((eyes[1], nose[1])))
        if fit is not None:
            scale, shift = fit
            print(f'[INFO] 五官投影 {side}：用眼鼻試算整體縮放 {scale:.3f}× 與平移'
                  f'（x {shift[0]:+.1f}，y {shift[1]:+.1f} px）；嘴部用於驗證')
        else:
            print(f'[WARN] 五官投影 {side}：共同可見眼鼻點不足，無法試算整體縮放')

        for label, (points, targets) in pairs.items():
            if len(points) < 2:
                print(f'[WARN] 五官投影 {side} {label}：共同可見點不足（{len(points)} 點）')
                continue
            offsets = targets - points
            before = float(np.median(np.linalg.norm(offsets, axis=1)))
            dx, dy = np.median(offsets, axis=0)
            fitted = scale * points + shift if fit is not None else points
            after = float(np.median(np.linalg.norm(targets - fitted, axis=1)))
            if fit is not None and len(points) >= ALIGNMENT_FAIL_MIN_POINTS and after > fail_limit:
                level = FAIL
                failed = True
            else:
                level = WARN if before > limit or after > limit else PASS
            if overlay_kpis is not None and fit is not None:
                overlay_kpis.setdefault(side, {})[label] = (after, level)
            correction = f'{before:.1f} → {after:.1f} px' if fit is not None else f'{before:.1f} px'
            guidance = '；整體校正後仍需複核局部對位' if fit is not None and after > limit else ''
            if level == FAIL:
                guidance += f'（校正後失敗門檻 > {fail_limit:.1f} px）'
            print(f'[{level}] 五官投影 {side} {label}：中位偏移 {correction}'
                  f'（{len(points)} 點，目標 ≤ {limit:.1f} px）；'
                  f'原始偏移 x {dx:+.1f}、y {dy:+.1f} px（右、下為正）{guidance}')
        failed |= report_face_dimensions(side, samples, fit[0] if fit is not None else None)
        if fit is not None:
            back_projected[side] = oblique_endpoints_to_front(
                side, samples, fit, triangles, cameras[FRONT], cameras[side])
    if len(back_projected) == len(sides):
        failed |= report_bilateral_dimensions(frontal, back_projected, overlay_kpis)
    return failed


HEAD_YAW_LIMIT = 10.0
FACE_AUDIT_MIN_PAIRS = 20
FACE_OUTLINE_FADE_MM = 15.0
FACE_OVAL = (10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288,
             397, 365, 379, 378, 400, 377, 152, 148, 176, 149, 150, 136,
             172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109)
FACE_DEPTH_REGIONS = (
    ('鼻尖', (1,)),
    ('右眼窩周圍', (33, 133, 159, 145)),
    ('左眼窩周圍', (263, 362, 386, 374)),
)


# head close-up ring aim (pre-bake, stage 2): the close-ups are aimed at a point on the rotation axis (spec, as the
# perfect photos are rendered). The reconstruction fits that point from the close-up silhouettes; hair and the bun
# can pull it off the axis, and then every 3/4 close-up lands sideways on the head mesh: at 45° / 315° the face is
# shifted by aim_z x sin45 in opposite directions (R14: aim 21.4 mm in front of the axis -> 15.9 px predicted,
# 15.5 px measured; perfect photos within 1 mm). Orthographic: cu = U - s (qx cos phi - qz sin phi).
HEAD_AIM_PASS, HEAD_AIM_FAIL = ease.rule('gate2.HEAD_AIM_PASS', 0.003), ease.rule('gate2.HEAD_AIM_FAIL', 0.005)      # metres off the rotation axis


def head_ring_aim(cameras):
    """(qx, qz) in metres of the point the 8 head close-ups are aimed at (least squares over their cameras)"""
    A, b = [], []
    for angle in range(0, 360, 45):
        c = cameras.get(f'head_{angle:03d}deg')
        if not isinstance(c, dict) or c.get('D'):
            continue
        p = np.radians(c['phi'])
        # the ring as headreg33 fitted it: headfuse moves the face close-ups one by one onto the head afterwards
        # (register_heights, register_sides) and keeps the ring's place under 'ring'. Read after those moves, the
        # side close-ups' 7-13 mm took the aim point 5.6 mm off the axis (Gemini avatar_001 v151; v150, before them, 2.4)
        A.append([1.0, -c['s'] * np.cos(p), c['s'] * np.sin(p)]); b.append((c.get('ring') or c)['cu'])
    if len(A) < 3:
        return None
    _, qx, qz = np.linalg.lstsq(np.array(A), np.array(b), rcond=None)[0]
    return float(qx), float(qz)


def report_head_ring_aim(cameras):
    q = head_ring_aim(cameras)
    if q is None:
        print('[WARN] 頭部放大圖環對準點：少於 3 張正交頭部相機，無法計算')
        return False
    d = float(np.hypot(*q))
    status = PASS if d <= HEAD_AIM_PASS else WARN if d <= HEAD_AIM_FAIL else FAIL
    msg = (f'[{status}] 頭部放大圖環對準點：離旋轉軸 {1000 * d:.1f} mm（左右 {1000 * q[0]:+.1f}、前後 {1000 * q[1]:+.1f} mm；'
           f'應 ≤ {1000 * HEAD_AIM_PASS:g} mm，> {1000 * HEAD_AIM_FAIL:g} mm 判 FAIL；完美照片 ≤ 1 mm）')
    if status != PASS:
        msg += ' → 重建把放大圖相機的對準點擬合到旋轉軸外（頭髮／髮髻的剪影），3/4 放大圖會左右貼錯位置：程式（headreg）'
    print(msg)
    return status == FAIL


# mesh on the floor (pre-bake, stage 2): the reconstructed body stands on y = 0 (the photos' feet). The MakeHuman fit
# moves the feet rigidly with the leg field; R17's thin hull pulled the legs 5 cm down and the feet went 5.2 cm
# under the floor (the GLB check only warns). Hull meshes 0.0 cm; MakeHuman on perfect / polished photos +0.9-1.0 cm.
FLOOR_PASS, FLOOR_FAIL = ease.rule('gate2.FLOOR_PASS', 0.015), ease.rule('gate2.FLOOR_FAIL', 0.03)             # |lowest point| in metres


def report_mesh_floor(work):
    try:
        with np.load(Path(work) / 'uvmesh.npz') as mesh:
            y0 = float(mesh['pos'][:, 1].min())
            span = float(np.ptp(mesh['pos'][:, 1]))
            body = 'grp' in mesh.files                 # the pipeline's mesh has bake groups; test patches do not
    except (OSError, KeyError, ValueError) as error:
        print(f'[WARN] 網格落地：讀不到網格（{error}）')
        return False
    if span < 1.0 or not body:                        # a test patch, not a reconstructed body: nothing stands on it
        print(f'[INFO] 網格落地：不是重建的全身網格（高 {100 * span:.0f} cm、沒有烘焙分組），略過')
        return False
    d = abs(y0)
    status = PASS if d <= FLOOR_PASS else WARN if d <= FLOOR_FAIL else FAIL
    msg = (f'[{status}] 網格落地：最低點 y = {100 * y0:+.1f} cm（應在 ±{100 * FLOOR_PASS:g} cm 內，'
           f'超過 ±{100 * FLOOR_FAIL:g} cm 判 FAIL；外殼網格 0.0、MakeHuman +0.9–1.0 cm）')
    if status != PASS:
        msg += ' → 重建的身體沒有站在地面上（腳陷進地板或浮起來）：程式（MakeHuman 擬合 mh_fit 的腳）'
    print(msg)
    return status == FAIL


def report_head_yaws(cameras):
    failed = False
    for angle in range(0, 360, 45):
        name = f'head_{angle:03d}deg'
        if name not in cameras:
            print(f'[WARN] 頭部相機角度 {name}：沒有相機資料')
            continue
        final = cameras[name]
        stages = [('剪影對位', final['pre_face'])] if isinstance(final.get('pre_face'), dict) else []
        for label, camera in [*stages, ('最終相機', final)]:
            yaw = camera.get('phi')
            if not isinstance(yaw, (float, int)) or not np.isfinite(yaw):
                print(f'[WARN] 頭部相機角度 {name} {label}：角度無效')
                continue
            delta = (yaw - angle + 180) % 360 - 180
            status = FAIL if abs(delta) > HEAD_YAW_LIMIT + 1e-6 else PASS
            failed |= status == FAIL
            print(f'[{status}] 頭部相機角度 {name} {label}：'
                  f'{yaw % 360:.1f}°，相對檔名 {delta:+.1f}°（上限 ±{HEAD_YAW_LIMIT:g}°）')
    return failed


def load_face_audit_triangles(path):
    """Read the binary XYZ triangle PLY written by the reconstruction."""
    with path.open('rb') as stream:
        header = []
        for _ in range(32):
            line = stream.readline(512).strip()
            if line == b'end_header':
                break
            if not line:
                raise ValueError('PLY 檔頭不完整')
            if not line.startswith(b'comment '):
                header.append(line)
        else:
            raise ValueError('PLY 檔頭超出支援格式')
        if (len(header) != 8 or header[:2] != [b'ply', b'format binary_little_endian 1.0']
                or header[3:6] != [b'property float x', b'property float y', b'property float z']
                or not header[2].startswith(b'element vertex ') or not header[6].startswith(b'element face ')
                or header[7] != b'property list uchar int vertex_indices'):
            raise ValueError('需要重建輸出的 binary little-endian XYZ 三角形 PLY')
        nv, nf = (int(header[i].split()[-1]) for i in (2, 6))
        if nv <= 0 or nf <= 0 or path.stat().st_size - stream.tell() != 12 * nv + 13 * nf:
            raise ValueError('PLY 頂點或面數與檔案長度不符')
        vertices = np.fromfile(stream, dtype='<f4', count=3 * nv).reshape(-1, 3)
        faces = np.fromfile(stream, dtype=[('count', 'u1'), ('vertices', '<i4', (3,))], count=nf)
    indices = faces['vertices']
    if (not np.isfinite(vertices).all() or (faces['count'] != 3).any()
            or indices.min() < 0 or indices.max() >= nv):
        raise ValueError('PLY 包含無效的頂點或三角形')
    return vertices[indices[(vertices[indices, 1] >= 1.36).any(axis=1)]]


def surface_landmarks(triangles, camera, pixels):
    projected, depth = projected_triangles(triangles, camera)
    points = np.full((len(pixels), 3), np.nan)
    normals = points.copy()
    for index, pixel in enumerate(pixels):
        point, normal = mesh_point_at(pixel, triangles, projected, depth)
        if point is not None:
            points[index], normals[index] = point, normal
    return points, normals


def visible_audit_landmarks(triangles, camera, points, normals, frame_size):
    projected, depth = projected_triangles(triangles, camera)
    facing = (normals @ camera_axes(camera['phi'], camera['th'])[2]) > 0.25
    visible = np.zeros(len(points), dtype=bool)
    for index in np.flatnonzero(facing):
        pixel = np.asarray(camera_project(points[index], camera))
        if not ((0 <= pixel) & (pixel < frame_size)).all():
            continue
        hit, _ = mesh_point_at(pixel, triangles, projected, depth)
        visible[index] = hit is not None and np.linalg.norm(hit - points[index]) <= 0.008
    return visible


def report_face_depth(frontal, scale, depth_change):
    oval_pixels = frontal[list(FACE_OVAL)].astype(np.float32)
    hull = cv2.convexHull(oval_pixels)
    inner_distance = np.array([cv2.pointPolygonTest(hull, tuple(map(float, p)), True) for p in frontal])
    fade_indices = np.flatnonzero((inner_distance > 0) & (inner_distance <= scale * FACE_OUTLINE_FADE_MM / 1000))
    regions = (*FACE_DEPTH_REGIONS, ('臉部輪廓', FACE_OVAL),
               (f'輪廓內 {FACE_OUTLINE_FADE_MM:g} mm 過渡帶', fade_indices))
    for label, indices in regions:
        depths = depth_change[list(indices)]
        depths = depths[np.isfinite(depths)]
        if not len(depths):
            print(f'[WARN] 臉部深度 {label}：網格取樣不足')
            continue
        print(f'[INFO] 臉部深度 {label}：朝正面為正，修正量中位數 {np.median(depths):+.1f} mm，'
              f'最大絕對位移 {np.max(np.abs(depths)):.1f} mm（{len(depths)} 點）')


def front_oblique_advice():
    """what to do when the frontal close-up's features do not land on a 3/4 close-up's (median > 2 % of the photo
    height after the face relief): that close-up draws another face. Until 1.50.0 this FAIL had no advice"""
    return ('這張斜面放大圖的五官位置和正面放大圖湊不成同一張臉（常見：AI 把斜面放大圖的臉畫得比正面大、長，或五官高度不同）；'
            '重畫這張：照同角度全身圖頭部的 4 倍放大，眼睛、鼻子、嘴巴的高度和彼此的距離與正面放大圖一致，'
            '臉相對頭髮的大小與正面放大圖一致')


def report_face_reconstruction(work, cameras, landmarks, photo_height):
    """Compare the same visible landmarks before and after face3d."""
    if len(landmarks) < 468 or cameras[FRONT].get('D'):
        print('[WARN] 臉部重建一致性：需要正交正面相機與 468 個特徵點')
        return False
    frontal = landmarks[:468]
    try:
        before_mesh = load_face_audit_triangles(work / 'body33s_noface.ply')
        after_mesh = load_face_audit_triangles(work / 'body33s.ply')
    except (OSError, ValueError) as error:
        print(f'[WARN] 臉部重建一致性：無法驗證修正前後網格（{error}）')
        return False
    front_cam = cameras[FRONT]
    before, normal_before = surface_landmarks(before_mesh, front_cam, frontal)
    after, normal_after = surface_landmarks(after_mesh, front_cam, frontal)
    direction = camera_axes(front_cam['phi'], front_cam['th'])[2]
    depth_change = (after - before) @ direction * 1000
    failed = False
    assessed = False
    for _, side, _ in CHEEKS:
        camera = cameras.get(side, {})
        prior = camera.get('pre_face')
        if not isinstance(prior, dict) or not prior or prior.get('D') or camera.get('D'):
            print(f'[WARN] 正面／斜面一致性 {side}：缺少 face3d 前後的正交相機')
            continue
        try:
            oblique = np.load(work / f'face_lm33_{side[5:8]}.npy')
            if oblique.ndim != 2 or oblique.shape[0] < 468 or oblique.shape[1] < 2:
                raise ValueError('需要 468 個斜面特徵點')
            oblique = oblique[:468, :2]
            if not np.isfinite(oblique).all():
                raise ValueError('斜面特徵點含無效座標')
        except (OSError, ValueError) as error:
            print(f'[WARN] 正面／斜面一致性 {side}：{error}')
            continue
        observed = ((0 <= oblique) & (oblique < photo_height)).all(axis=1)
        paired = (observed &
                  visible_audit_landmarks(before_mesh, prior, before, normal_before, photo_height) &
                  visible_audit_landmarks(after_mesh, camera, after, normal_after, photo_height))
        count = int(paired.sum())
        if count < FACE_AUDIT_MIN_PAIRS:
            print(f'[WARN] 正面／斜面一致性 {side}：前後共同可見點不足（{count}/468）')
            continue
        assessed = True
        initial_xy = np.column_stack(camera_project(before[paired], prior))
        final_xy = np.column_stack(camera_project(after[paired], camera))
        initial_px = np.linalg.norm(initial_xy - oblique[paired], axis=1)
        final_px = np.linalg.norm(final_xy - oblique[paired], axis=1)
        initial_mm = initial_px * 1000 / prior['s']
        final_mm = final_px * 1000 / camera['s']
        initial_median_px, final_median_px = np.median(initial_px), np.median(final_px)
        initial_mm_median, final_mm_median = np.median(initial_mm), np.median(final_mm)
        level = PASS
        if final_median_px > photo_height * ALIGNMENT_FAIL_FRACTION:
            level = FAIL
            failed = True
        elif final_median_px > photo_height * ALIGNMENT_REVIEW_FRACTION or final_mm_median > initial_mm_median + 0.5:
            level = WARN
        print(f'[{level}] 正面／斜面一致性 {side}：中位錯位 '
              f'{initial_mm_median:.1f} → {final_mm_median:.1f} mm '
              f'（{initial_median_px:.1f} → {final_median_px:.1f} px），'
              f'P90 {np.percentile(initial_mm, 90):.1f} → {np.percentile(final_mm, 90):.1f} mm'
              f'（兩階段共同可見 {count}/468 點）')
        if level == FAIL:
            print(f'  → {front_oblique_advice()}')
    if assessed:
        report_face_depth(frontal, front_cam['s'], depth_change)
    return failed


# head close-up ring agreement (pre-bake): every two neighbouring close-ups (45° apart) sampled on the same head
# surface, skin only (hair is drawn differently in every AI image), exposure offset removed; median luma difference.
# Where two close-ups disagree, the bake joins them on the cheek / jaw and the finished head shows a smeared face at
# 45–90° (Gemini avatar_001 v003, ChatGPT R52), although the frontal and the outline look right.
# Calibrated (trimmed head, headsil33): perfect photos 1–4 / 255, synth_c 3–5;
# Gemini v003 10–17, R52 7–18, R54 8–13 (all smeared at the side). Back pairs (135/180, 180/225) see little skin:
# counted only with enough samples.
HEAD_PAIR_PASS, HEAD_PAIR_FAIL, HEAD_PAIR_MIN = ease.rule('gate2.HEAD_PAIR_PASS', 6.0), ease.rule('gate2.HEAD_PAIR_FAIL', 8.0), 300


HEAD_PAIR_RING = 5               # this many of the 8 neighbouring pairs disagree: the ring, not one or two close-ups


def head_pair_advice(n_redo):
    """how to redraw the close-ups that disagree: one or two -> match the neighbours; most of the ring -> the whole
    ring at once from one reference (R54: three redrawn one by one, every pair still 8-13)"""
    if n_redo >= 5:
        return ('整圈放大圖彼此都對不上（不是一兩張的問題）：不要一張張補，整組 8 張一次重畫：同一個人、同一個光源方向'
                '（固定在人身上，不跟著鏡頭轉）、同一個膚色與曝光；以 head_000deg 為準，每張都是同角度全身圖頭部的 4 倍放大，'
                '臉頰、下巴、耳朵在相鄰兩張裡的位置和形狀一致')
    return ('相鄰角度的放大圖把臉頰、下巴畫得不一樣（位置、形狀或明暗），烘焙後側面會糊成一塊；'
            '照同角度全身圖頭部的 4 倍放大重畫，和相鄰兩張的臉一致')


def report_head_pairs(folder, work, cameras):
    folder, work = Path(folder), Path(work)
    try:
        with np.load(work / 'uvmesh.npz') as mesh:
            points, normals = head_surface_samples(mesh['pos'], mesh['nrm'], mesh['tri'])
    except (OSError, KeyError, ValueError) as error:
        print(f'[WARN] 頭部放大圖相鄰一致：讀不到網格（{error}）')
        return False
    views = {}
    for a in range(0, 360, 45):
        name = f'head_{a:03d}deg'
        if name not in cameras:
            continue
        try:
            image, mask = read_view(folder, work, name)
        except ValueError:
            continue
        alike = cv2.imread(str(work / 'matched' / f'{name}.png'), cv2.IMREAD_GRAYSCALE)   # what is baked (facematch.py)
        if alike is not None and alike.shape == image.shape:
            image = alike
        _, _, luma, valid = projected_samples(points, normals, cameras[name], cv2.GaussianBlur(image, (0, 0), 3), mask)
        facing = np.einsum('ij,ij->i', normals, camera_toward(points, cameras[name])) > 0.5
        views[a] = (luma, valid & facing & (luma > 120))      # skin, seen at most 60° off
    failed, bad = False, {}
    for a in sorted(views):
        b = (a + 45) % 360
        if b not in views:
            continue
        common = views[a][1] & views[b][1]
        label = f'頭部放大圖相鄰一致 head_{a:03d}deg / head_{b:03d}deg'
        if common.sum() < HEAD_PAIR_MIN:
            print(f'[INFO] {label}：共同看到的皮膚太少（{common.sum()} 點），略過')
            continue
        delta = views[a][0][common] - views[b][0][common]
        diff = float(np.median(np.abs(delta - np.median(delta))))
        status = PASS if diff <= HEAD_PAIR_PASS else WARN if diff <= HEAD_PAIR_FAIL else FAIL
        if status != PASS:
            bad[(a, b)] = status
        failed |= status == FAIL
        print(f'[{status}] {label}：同一塊皮膚的亮度差中位數 {diff:.1f} / 255（{common.sum()} 點，'
              f'應 ≤ {HEAD_PAIR_PASS:g}，> {HEAD_PAIR_FAIL:g} 判 FAIL；完美照片 1–5）')
    if bad:
        worst = {k: v for k, v in bad.items() if v == FAIL} or bad
        count = {}
        for a, b in worst:
            count[a] = count.get(a, 0) + 1; count[b] = count.get(b, 0) + 1
        shared = [a for a in sorted(count) if count[a] >= 2]      # in two disagreeing pairs: this one is off
        redo = [f'head_{a:03d}deg' for a in (shared or sorted(count))]
        if len(worst) >= HEAD_PAIR_RING:                          # R55 (#79): 6 pairs failed, 4 close-ups were named,
            redo = [f'head_{a:03d}deg' for a in range(0, 360, 45)]   # three rounds of patching, 3-7 pairs still fail
        print(f'  → 要重畫的頭部放大圖：{"、".join(redo)}。{head_pair_advice(len(redo))}')
    return failed


def report_head_overlap(folder, work, overlay_kpis=None, overlay_dir=None):
    folder, work = Path(folder), Path(work)
    try:
        cameras = json.loads((work / 'cams33.json').read_text(encoding='utf-8'))
        if not isinstance(cameras, dict) or any(not isinstance(camera, dict) for camera in cameras.values()):
            raise ValueError('cams33.json 需要相機資料物件')
    except (OSError, ValueError) as error:
        print(f'[WARN] 頭部投影重疊：未完成檢查（{error}）')
        return 0
    failed = report_head_yaws(cameras)
    failed |= report_head_ring_aim(cameras)
    failed |= report_mesh_floor(work)
    failed |= report_head_pairs(folder, work, cameras)
    failed |= report_body_head_pairs(folder, work, cameras, overlay_dir)
    try:
        landmarks = np.load(work / 'face_lm33.npy')
        if (landmarks.ndim != 2 or landmarks.shape[0] < 3 or landmarks.shape[1] < 2
                or not np.isfinite(landmarks[:, :2]).all()):
            raise ValueError('正面臉部特徵點無效')
        landmarks = landmarks[:, :2]
        with np.load(work / 'uvmesh.npz') as mesh:
            vertices = mesh['pos']
            if 'tri' in mesh.files:
                points, normals = head_surface_samples(vertices, mesh['nrm'], mesh['tri'])
            else:                                       # a point set without faces: its points are the samples
                head = vertices[:, 1] >= 1.40
                points, normals = vertices[head], mesh['nrm'][head]
        frontal_image, frontal_mask = read_view(folder, work, FRONT)
        col, row, frontal_luma, frontal_valid = projected_samples(
            points, normals, cameras[FRONT], frontal_image, frontal_mask)
    except (OSError, KeyError, IndexError, ValueError) as error:
        print(f'[WARN] 頭部投影重疊：未完成檢查（{error}）')
        return int(failed)

    band = cheek_band(landmarks, frontal_image.shape, col, row)
    face_midline = np.median(landmarks[:, 0])
    for cheek, side, direction in CHEEKS:
        label = f'{cheek} {FRONT} / {side}'
        try:
            image, mask = read_view(folder, work, side)
            _, _, side_luma, side_valid = projected_samples(points, normals, cameras[side], image, mask)
        except (ValueError, KeyError) as error:
            print(f'[WARN] {label}：未完成檢查（{error}）')
            continue

        common = band & frontal_valid & side_valid & (direction * (col - face_midline) > 0)
        count = np.count_nonzero(common)
        if count < MIN_SAMPLES:
            print(f'[WARN] {label}：共同可見取樣不足（{count} 點）')
            continue

        delta = np.abs(frontal_luma[common] - side_luma[common])
        median = float(np.median(delta))
        p90 = float(np.percentile(delta, 90))
        status = PASS if p90 <= PROJECTED_LUMA_PASS else WARN
        guidance = '，請複核重疊區亮度和對位' if status != PASS else ''
        print(f'[{status}] {label}：亮度絕對差中位數 {median:.1f}，第 90 百分位 {p90:.1f} / 255'
              f'（{count} 點，目標 ≤ {PROJECTED_LUMA_PASS:g}）{guidance}')
    failed |= report_landmark_alignment(work, cameras, landmarks, vertices, frontal_image.shape[0], overlay_kpis)
    failed |= report_face_reconstruction(work, cameras, landmarks, frontal_image.shape[0])
    if failed:
        print('烘焙前驗證有 FAIL：請檢查列出的頭部相機、覆蓋率或五官偏差。')
    return int(failed)


# ---------------------------------------------------------------- front/back reprojection report
OVERLAY_SIZE = 384
OVERLAY_TILE_SIZE = 256
OVERLAY_MIN_COVERAGE = 0.05
OVERLAY_LUMA_TOLERANCE = 20
OVERLAY_DEPTH_TOLERANCE = 0.012


def rasterize_surface(vertices, faces, cam, size=OVERLAY_SIZE, photo_size=2048, with_points=False):
    """Rasterize nearest depth and optional surface position at thumbnail pixel centers."""
    col, row = camera_project(vertices, cam)
    factor = size / photo_size
    image_xy = (np.column_stack((col, row)) + 0.5) * factor - 0.5
    _, _, direction = camera_axes(cam['phi'], cam['th'])
    depth = vertices @ direction
    distance = cam.get('D')
    reciprocal = None
    if distance:
        reciprocal = 1 / np.maximum(0.05 * distance, distance - (vertices - C0) @ direction)

    depth_map = np.full(size * size, -np.inf, np.float32)
    positions = np.full((size * size, 3), np.nan, np.float32) if with_points else None
    corners = image_xy[faces]
    bounds_low = np.maximum(0, np.ceil(corners.min(axis=1))).astype(int)
    bounds_high = np.minimum(size - 1, np.floor(corners.max(axis=1))).astype(int)
    sizes = np.maximum(0, bounds_high - bounds_low + 1)
    total_pixels = np.r_[0, np.cumsum(sizes[:, 0] * sizes[:, 1])]
    start = 0
    while start < len(faces):
        # Bound scratch allocations even when a few large triangles cover the whole image.
        pixel_limit = np.searchsorted(total_pixels, total_pixels[start] + 400_000, side='right') - 1
        stop = max(start + 1, min(start + 4096, pixel_limit))
        batch = slice(start, stop)
        ids, batch_corners = faces[batch], corners[batch]
        lo, spans = bounds_low[batch], sizes[batch]
        counts = spans[:, 0] * spans[:, 1]
        start = stop
        if not counts.any():
            continue

        candidates = np.repeat(np.arange(len(ids)), counts)
        offsets = np.arange(counts.sum()) - np.repeat(np.cumsum(counts) - counts, counts)
        width = spans[candidates, 0]
        x = lo[candidates, 0] + offsets % width
        y = lo[candidates, 1] + offsets // width

        a, b, c = batch_corners[candidates].transpose(1, 0, 2)
        edge1, edge2 = b - a, c - a
        delta = np.column_stack((x, y)) - a
        determinant = edge1[:, 0] * edge2[:, 1] - edge1[:, 1] * edge2[:, 0]
        valid = np.abs(determinant) > 1e-9
        divisor = np.where(valid, determinant, 1)
        u = (delta[:, 0] * edge2[:, 1] - delta[:, 1] * edge2[:, 0]) / divisor
        v = (edge1[:, 0] * delta[:, 1] - edge1[:, 1] * delta[:, 0]) / divisor
        weights = np.column_stack((1 - u - v, u, v))
        inside = valid & (weights.min(axis=1) >= -1e-7)
        if not inside.any():
            continue

        indices = ids[candidates[inside]]
        weights = weights[inside]
        if reciprocal is not None:
            weights *= reciprocal[indices]
            weights /= weights.sum(axis=1, keepdims=True)
        z = np.sum(depth[indices] * weights, axis=1)
        pixel = y[inside] * size + x[inside]
        order = np.lexsort((z, pixel))
        ordered_pixel = pixel[order]
        nearest = order[np.r_[ordered_pixel[1:] != ordered_pixel[:-1], True]]
        nearest = nearest[z[nearest] > depth_map[pixel[nearest]]]
        depth_map[pixel[nearest]] = z[nearest]
        if positions is not None:
            positions[pixel[nearest]] = np.einsum('ij,ijk->ik', weights[nearest], vertices[indices[nearest]])

    return depth_map.reshape(size, size), None if positions is None else positions.reshape(size, size, 3)


def reproject_photo(positions, target_mask, camera, source_depth, source_image, source_mask):
    """Pull source colors only where both masks and the source z-buffer agree."""
    valid_target = target_mask & np.isfinite(positions[:, :, 0])
    points = positions[valid_target]
    warped = np.full((*target_mask.shape, 3), 216, np.uint8)
    shared = np.zeros(target_mask.shape, bool)
    denominator = int(target_mask.sum())
    if not len(points):
        return warped, shared, denominator
    col, row = camera_project(points, camera)
    height, width = source_mask.shape
    in_frame = (col >= 1) & (row >= 1) & (col < width - 2) & (row < height - 2)
    col = np.clip(col, 0, width - 1)
    row = np.clip(row, 0, height - 1)
    size = source_depth.shape[0]
    x = np.clip(np.rint((col + 0.5) * size / width - 0.5).astype(int), 0, size - 1)
    y = np.clip(np.rint((row + 0.5) * size / height - 0.5).astype(int), 0, size - 1)
    _, _, direction = camera_axes(camera['phi'], camera['th'])
    z = points @ direction
    source_visible = np.abs(source_depth[y, x] - z) <= OVERLAY_DEPTH_TOLERANCE
    visible = in_frame & source_visible & (source_mask[np.rint(row).astype(int), np.rint(col).astype(int)] > 0)
    shared[valid_target] = visible
    if visible.any():
        # Thumbnail maps stay within OpenCV's remap size limits.
        map_x = np.zeros(target_mask.shape, np.float32)
        map_y = np.zeros_like(map_x)
        map_x[shared], map_y[shared] = col[visible], row[visible]
        warped[shared] = cv2.remap(source_image, map_x, map_y, cv2.INTER_LINEAR)[shared]
    return warped, shared, denominator


def load_overlay_view(folder, work, name):
    image = cv2.imread(str(folder / f'{name}.jpg'))
    mask = cv2.imread(str(work / f'mask_{name}.png'), cv2.IMREAD_GRAYSCALE)
    if image is None or mask is None or image.shape[:2] != mask.shape or image.shape[0] != image.shape[1]:
        raise ValueError(f'{name} 缺少同尺寸的正方形照片與遮罩')
    return image, mask


BODY_HEAD_MIN_OVERLAP = 0.60
BODY_HEAD_REVIEW_OVERLAP = 0.80
BODY_HEAD_MIN_HEIGHT = 1.42  # same head area used for camera scale in head registration


def compare_body_head_landmarks(im, work, head, head_camera, body_camera, triangles):
    """Measure the direct landmark residual in the full-body photo, without a refit."""
    side = head.removeprefix('head_').removesuffix('deg')
    path = work / ('face_lm33.npy' if side == '000' else f'face_lm33_{side}.npy')
    close = np.load(path)
    if (close.ndim != 2 or close.shape[0] < 468 or close.shape[1] < 2 or
            not np.isfinite(close[:, :2]).all()):
        raise ValueError('缺少可用的頭部放大圖特徵點')
    if head_camera.get('D') or body_camera.get('D'):
        raise ValueError('五官量測需要正交相機')
    points = triangles.reshape(-1, 3)
    points = points[points[:, 1] >= BODY_HEAD_MIN_HEIGHT]
    if not len(points):
        raise ValueError('網格缺少頭部範圍')
    projected = np.column_stack(camera_project(points, body_camera))
    low, high = projected.min(axis=0), projected.max(axis=0)
    margin = (high - low) * 0.16
    x0, y0 = np.maximum(np.floor(low - margin), 0).astype(int)
    x1, y1 = np.minimum(np.ceil(high + margin), list(im.shape[:2][::-1])).astype(int)
    if x1 - x0 < 32 or y1 - y0 < 32:
        raise ValueError('全身照的頭部裁切範圍不足')
    roi = im[y0:y1, x0:x1]
    scale = max(1.0, 512 / max(roi.shape[:2]))
    enlarged = cv2.resize(roi, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    full = detect_face_landmarks(enlarged)
    if isinstance(full, str):
        raise ValueError('全身照五官檢查需要 MediaPipe')
    if full is None or not np.isfinite(full).all():
        raise ValueError('全身照的頭部裁切找不到有效五官')
    full = full * np.array([roi.shape[1] / enlarged.shape[1], roi.shape[0] / enlarged.shape[0]]) + [x0, y0]
    samples = landmark_correspondences(triangles, head_camera, body_camera, close[:, :2], full)
    return {label: (float(np.median(np.linalg.norm(expected - observed, axis=1))), len(expected))
            for label, (expected, observed) in group_landmark_samples(samples).items() if len(expected) >= 3}


def compare_body_head_pair(folder, work, body, head, cameras, vertices, faces):
    close, mask = load_overlay_view(folder, work, head)
    full, full_mask = load_overlay_view(folder, work, body)
    size = close.shape[0]
    _, surface = rasterize_surface(vertices, faces, cameras[head], photo_size=size, with_points=True)
    depth, _ = rasterize_surface(vertices, faces, cameras[body], size=768, photo_size=full.shape[0])
    ref = cv2.resize(close, (OVERLAY_SIZE, OVERLAY_SIZE), interpolation=cv2.INTER_AREA)
    mask = cv2.resize(mask, (OVERLAY_SIZE, OVERLAY_SIZE), interpolation=cv2.INTER_NEAREST) > 0
    _, head_bottom = camera_project(np.array([0.0, BODY_HEAD_MIN_HEIGHT, 0.0]), cameras[head])
    mask &= np.arange(OVERLAY_SIZE)[:, None] < (head_bottom + 0.5) * OVERLAY_SIZE / size
    # The reference denominator comes from the photo, so missing mesh/hair pixels lower coverage.
    warped, shared, denominator = reproject_photo(surface, mask, cameras[body], depth, full, full_mask)
    delta = cv2.absdiff(cv2.cvtColor(ref, cv2.COLOR_BGR2GRAY), cv2.cvtColor(warped, cv2.COLOR_BGR2GRAY))
    coverage = shared.sum() / max(1, denominator)
    if denominator < MIN_SAMPLES:
        return None, ref, warped, shared, delta, full
    p90 = float(np.percentile(delta[shared], 90)) if shared.sum() >= MIN_SAMPLES else None
    if coverage < BODY_HEAD_MIN_OVERLAP:
        status = FAIL
    elif coverage < BODY_HEAD_REVIEW_OVERLAP or p90 is None or p90 > BODY_HEAD_LUMA_PASS:
        status = WARN
    else:
        status = PASS
    return (coverage, p90, status), ref, warped, shared, delta, full


def report_body_head_pairs(folder, work, cameras, overlay_dir=None):
    body_views = {slot[1]: name for name in cameras
                  if (slot := photo_slot(name)) and slot[0] == 'main'}
    if not body_views:
        print('[WARN] 全身／頭部一致性：缺少水平全身相機')
        return False
    try:
        with np.load(work / 'uvmesh.npz') as mesh:
            vertices, faces = mesh['pos'], mesh['tri']
    except (OSError, KeyError, ValueError) as error:
        print(f'[WARN] 全身／頭部一致性：缺少有效網格（{error}）')
        return False
    rows, fields = [], []
    failed = False
    triangles = vertices[faces[(vertices[faces, 1] >= 1.36).any(axis=1)]]
    for angle in range(0, 360, 45):
        head, body = f'head_{angle:03d}deg', body_views.get(angle)
        label = f'全身／頭部一致性 {angle:03d}°'
        if not body or head not in cameras:
            print(f'[WARN] {label}：缺少同角度的全身照或頭部相機')
            continue
        try:
            metrics, ref, warped, shared, delta, full = compare_body_head_pair(
                folder, work, body, head, cameras, vertices, faces)
        except (KeyError, ValueError) as error:
            print(f'[WARN] {label}：{error}')
            continue
        if metrics is None:
            print(f'[WARN] {label}：頭部參考區域取樣不足')
            continue
        coverage, p90, status = metrics
        geometry = {}
        geometry_status = 'NOT_APPLICABLE'
        if angle in FACE_VIEWS:
            geometry_status = PASS
            try:
                geometry = compare_body_head_landmarks(full, work, head, cameras[head], cameras[body], triangles)
            except (OSError, KeyError, ValueError) as error:
                print(f'[WARN] {label} 五官：{error}')
            for part in ('眼部', '鼻部', '嘴部'):
                if part not in geometry:
                    if geometry_status == PASS:
                        geometry_status = 'NOT_MEASURED'
                    print(f'[WARN] {label} {part}：共同可見五官點不足')
                    continue
                pixels, count = geometry[part]
                equivalent = pixels * cameras[head]['s'] / cameras[body]['s']
                frame = full.shape[0]                  # of this photo: the pre-bake check does not read the folder (1024 or 2048)
                level = FAIL if equivalent > frame * ALIGNMENT_FAIL_FRACTION else (
                    WARN if equivalent > frame * ALIGNMENT_REVIEW_FRACTION else PASS)
                if level == FAIL or (level == WARN and geometry_status == PASS):
                    geometry_status = level
                print(f'[{level}] {label} {part}：中位偏移 {pixels:.1f} px（全身照），'
                      f'換算頭部放大圖 {equivalent:.1f} px（{count} 點）')
        if geometry_status == FAIL or (geometry_status in (WARN, 'NOT_MEASURED') and status == PASS):
            status = FAIL if geometry_status == FAIL else WARN
        failed |= status == FAIL
        enough = coverage >= BODY_HEAD_MIN_OVERLAP and p90 is not None
        brightness = f'亮度差 P90 {p90:.1f}/255' if enough else '亮度差取樣不足'
        print(f'[{status}] {label} {body} → {head}：頭部共同覆蓋 {coverage:.1%}，{brightness}')
        if overlay_dir is not None:
            luma_caption = f'P90 {p90:.1f}/255' if enough else 'P90 unavailable'
            rows.append(render_overlay_row(f'{body} to {head}', f'Coverage {coverage:.1%} | {luma_caption} | {status}',
                                           ref, warped, shared, delta))
            geometry_fields = tuple(f'{geometry[p][0]:.1f}' if p in geometry else '' for p in ('眼部', '鼻部', '嘴部'))
            fields.append((angle, body, head, f'{100 * coverage:.2f}', f'{p90:.1f}' if enough else '',
                           *geometry_fields, geometry_status, status))
    if rows:
        output = Path(overlay_dir)
        try:
            output.mkdir(parents=True, exist_ok=True)
            with (output / 'body_head_overlap.csv').open('w', encoding='utf-8', newline='') as handle:
                table = csv.writer(handle)
                table.writerow(('angle', 'source_body', 'reference_head', 'coverage_percent', 'luma_p90',
                                'eye_median_body_px', 'nose_median_body_px', 'mouth_median_body_px',
                                'geometry_status', 'status'))
                table.writerows(fields)
            if not cv2.imwrite(str(output / 'body_head_overlap.png'), np.vstack(rows)):
                raise OSError('無法寫入全身／頭部疊圖')
        except (OSError, cv2.error) as error:
            print(f'[WARN] 全身／頭部疊圖：{error}')
    return failed


def render_overlay_row(label, detail, ref, warped, shared, delta):
    overlay = cv2.cvtColor(cv2.cvtColor(ref, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)
    overlay = cv2.addWeighted(overlay, 0.5, np.full_like(overlay, 238), 0.5, 0)
    overlay[shared] = cv2.addWeighted(ref, 0.5, warped, 0.5, 0)[shared]
    heat = np.full_like(ref, 216)
    heat[shared] = cv2.applyColorMap(np.clip(delta.astype(np.float32) * 4, 0, 255).astype(np.uint8),
                                    cv2.COLORMAP_TURBO)[shared]
    tiles = [cv2.resize(image, (OVERLAY_TILE_SIZE, OVERLAY_TILE_SIZE), interpolation=cv2.INTER_AREA)
             for image in (ref, warped, overlay, heat)]
    row = np.full((OVERLAY_TILE_SIZE + 64, OVERLAY_TILE_SIZE * 4, 3), 255, np.uint8)
    cv2.putText(row, label, (8, 18), cv2.FONT_HERSHEY_SIMPLEX, .48, (28, 36, 48), 1, cv2.LINE_AA)
    cv2.putText(row, detail, (8, 38), cv2.FONT_HERSHEY_SIMPLEX, .48, (28, 36, 48), 1, cv2.LINE_AA)
    for i, text in enumerate(('Reference', 'Warped view', '50/50 overlay', 'Luma difference')):
        cv2.putText(row, text, (i * OVERLAY_TILE_SIZE + 8, 59), cv2.FONT_HERSHEY_SIMPLEX, .49,
                    (28, 36, 48), 1, cv2.LINE_AA)
    row[64:] = np.hstack(tiles)
    return row


def overlay_geometry_fields(reference, source, kpis):
    fields = dict(oblique_eye_median_px='', oblique_nose_median_px='', oblique_mouth_median_px='',
                  alignment_status='NOT_APPLICABLE', bilateral_eye_span_error_percent='',
                  bilateral_eye_span_status='NOT_APPLICABLE')
    if reference != FRONT or source not in {name for _, name, _ in CHEEKS}:
        return fields

    measurements = kpis.get(source, {})
    for label, column in zip(('眼部', '鼻部', '嘴部'),
                             ('oblique_eye_median_px', 'oblique_nose_median_px', 'oblique_mouth_median_px')):
        if label in measurements:
            fields[column] = f'{measurements[label][0]:.1f}'
    levels = {level for _, level in measurements.values()}
    fields['alignment_status'] = (FAIL if FAIL in levels else
                                  'NOT_MEASURED' if len(measurements) < 3 else
                                  WARN if WARN in levels else PASS)
    eye_span = kpis.get('bilateral_eye_span')
    fields['bilateral_eye_span_status'] = 'NOT_MEASURED'
    if eye_span is not None:
        fields['bilateral_eye_span_error_percent'] = f'{eye_span[0]:+.1f}'
        fields['bilateral_eye_span_status'] = eye_span[1]
    return fields


def report_view_overlays(folder, work, output, overlay_kpis=None):
    """Write diagnostic sheets and CSV without changing the baking acceptance decision."""
    folder, work, output = Path(folder), Path(work), Path(output)
    cameras = json.loads((work / 'cams33.json').read_text(encoding='utf-8'))
    with np.load(work / 'uvmesh.npz') as mesh:
        vertices, faces = mesh['pos'], mesh['tri']
    output.mkdir(parents=True, exist_ok=True)
    targets = {}
    for name, cam in cameras.items():
        slot = photo_slot(name)
        if slot in (('main', 0), ('main', 180), ('head', 0), ('head', 180)):
            targets[slot] = name
    if not targets:
        raise ValueError('缺少正面或背面的參考相機')

    rows_by_target = {}
    render_targets = {}
    for (kind, angle), name in sorted(targets.items()):
        image, mask = load_overlay_view(folder, work, name)
        _, positions = rasterize_surface(vertices, faces, cameras[name], photo_size=image.shape[0], with_points=True)
        render_targets[name] = (kind, angle, positions,
                                cv2.resize(image, (OVERLAY_SIZE, OVERLAY_SIZE), interpolation=cv2.INTER_AREA),
                                cv2.resize(mask, (OVERLAY_SIZE, OVERLAY_SIZE), interpolation=cv2.INTER_NEAREST) > 0)
        rows_by_target[name] = []

    fieldnames = ('reference', 'source', 'shared_pixels', 'coverage_percent', 'luma_median', 'luma_p90', 'status',
                  'coverage_status', 'luma_within_20_percent', 'luma_status',
                  *overlay_geometry_fields('', '', {}).keys())
    with (output / 'view_overlap.csv').open('w', encoding='utf-8', newline='') as log:
        writer = csv.DictWriter(log, fieldnames=fieldnames)
        writer.writeheader()
        for name, cam in sorted(cameras.items()):
            try:
                image, mask = load_overlay_view(folder, work, name)
            except ValueError as error:
                print(f'[WARN] 回投疊圖：{error}')
                continue
            source_depth, _ = rasterize_surface(vertices, faces, cam, photo_size=image.shape[0])
            for target, (kind, angle, positions, ref, target_mask) in render_targets.items():
                if name == target or (kind == 'head') != (cam['kind'] == 'head'):
                    continue
                warped, shared, denominator = reproject_photo(positions, target_mask, cam, source_depth, image, mask)
                count = int(shared.sum())
                coverage = count / max(1, denominator)
                delta = cv2.absdiff(cv2.cvtColor(ref, cv2.COLOR_BGR2GRAY),
                                    cv2.cvtColor(warped, cv2.COLOR_BGR2GRAY))
                enough = coverage >= OVERLAY_MIN_COVERAGE
                median, p90, within = None, None, None
                if enough:
                    difference = delta[shared]
                    median = float(np.median(difference))
                    p90 = float(np.percentile(difference, 90))
                    within = 100 * float(np.mean(difference <= OVERLAY_LUMA_TOLERANCE))
                coverage_status = 'SUFFICIENT' if enough else 'LOW_COVERAGE'
                luma_status = ('NOT_MEASURED' if p90 is None else
                               'REVIEW' if p90 > OVERLAY_LUMA_TOLERANCE else 'WITHIN_LUMA_LIMIT')
                status = luma_status if enough else coverage_status
                geometry = overlay_geometry_fields(target, name, overlay_kpis or {})
                summary = f'P90 {p90:.1f}/255' if p90 is not None else 'P90 unavailable'
                label = f'{name} to {target}  |  overlap {coverage:.1%}  |  {summary}  |  {status}'
                detail = (f'Luma within {OVERLAY_LUMA_TOLERANCE}/255: {within:.1f}%'
                          if within is not None else 'Luma agreement: insufficient overlap')
                if geometry['alignment_status'] != 'NOT_APPLICABLE':
                    mouth = geometry['oblique_mouth_median_px'] or 'N/A'
                    detail += f'  |  Mouth (oblique) {mouth} px  |  Alignment {geometry["alignment_status"]}'
                    eye_span = geometry['bilateral_eye_span_error_percent']
                    if eye_span:
                        detail += f'  |  Eye span (both sides) {eye_span}%'
                rows_by_target[target].append(render_overlay_row(label, detail, ref, warped, shared, delta))
                writer.writerow(dict(reference=target, source=name, shared_pixels=count,
                                     coverage_percent=f'{100 * coverage:.2f}', coverage_status=coverage_status,
                                     luma_median='' if median is None else f'{median:.1f}',
                                     luma_p90='' if p90 is None else f'{p90:.1f}', status=status,
                                     luma_within_20_percent='' if within is None else f'{within:.2f}',
                                     luma_status=luma_status, **geometry))

    count = 0
    for target, rows in rows_by_target.items():
        if rows:
            kind, angle = render_targets[target][:2]
            path = output / f'{kind}_{"front" if angle == 0 else "back"}.png'
            if not cv2.imwrite(str(path), np.vstack(rows)):
                raise OSError(f'無法寫入 {path}')
            count += len(rows)
    print(f'[INFO] 正背面回投疊圖：{count} 組比對，輸出 {output}（灰底表示未共同可見）')


RING_ANGLES = tuple(range(0, 360, 45))
FRAME_PIXELS = 2048               # the frame of this set: set from its photos when they are read (frame_of)
FRAME_SIZES = (1024, 2048)        # what a photo may be, as it was drawn (the user, 2026-11-30: 1024 or 2048, never rescaled)
FRAME_SPEC = 1024                 # what the SOP asks for (the user, 2026-11-30: the whole flow is 1024 x 1024 by default):
                                  # the guides, the model pictures and every instruction say this size; 2048 is still read


def frame_of(folder):
    """the side of the square photos in a folder, when they are all one of FRAME_SIZES; else None. Gemini's image tool
    gives 1024 x 1024 and nothing else; the rules are in metres or in shares of the frame, so they hold at either"""
    import glob as _glob
    sizes = set()
    for f in sorted(_glob.glob(os.path.join(str(folder), '*.jpg'))):
        im = cv2.imread(f)
        if im is not None:
            sizes.add(im.shape[:2])
    if len(sizes) == 1:
        h, w = sizes.pop()
        if h == w and h in FRAME_SIZES:
            return h
    return None
PHOTO_SUFFIXES = {'.jpg', '.jpeg', '.png', '.webp', '.bmp', '.tif', '.tiff', '.heic', '.heif', '.avif'}


def photo_slot(stem):
    if stem == 'top' or stem.startswith('top_'):
        return 'top', 0
    match = re.match(r'(el30|head|low20)_(\d{3})deg(?:$|[_\-.])', stem)
    if match:
        return match[1], int(match[2])
    match = re.match(r'\d{2}_(\d{3})deg(?:$|[_\-.])', stem)
    if match:
        return 'main', int(match[1])
    return None


def is_canonical_stem(stem, category, angle):
    if category == 'top':
        return stem == 'top'
    if category == 'main':
        front_prefix = stem.startswith('01_')
        return front_prefix == (angle == 0) and bool(re.fullmatch(r'\d{2}_\d{3}deg(?:_.+)?', stem))
    return stem == f'{category}_{angle:03d}deg'


def load_photos(folder, out):
    """Validate the names and bytes that the reconstruction stage will consume."""
    global FRAME_PIXELS
    frame = None                                   # the side of this set's photos: the first readable one sets it
    views = {}
    extra = {'top': {}, 'el30': {}, 'head': {}, 'low20': {}}
    out = Path(out).resolve()
    own_outputs = {out, *(out.with_stem(out.stem + suffix).with_suffix('.png')
                          for suffix in ('_top_check', '_silhouette_check', '_head_review'))}
    slots, pixels = {}, {}
    try:
        paths = sorted(Path(folder).iterdir())
    except OSError as error:
        report(FAIL, '照片資料夾', str(error))
        return views, extra
    for path in paths:
        if not path.is_file() or path.suffix.lower() not in PHOTO_SUFFIXES or path.resolve() in own_outputs:
            continue
        slot = photo_slot(path.stem.lower())
        if slot is None and path.suffix.lower() != '.jpg':
            continue   # Other preview formats are not read by the reconstruction.
        if slot is None:
            report(FAIL, path.name, '檔名不符合重建規格')
            continue

        category, angle = slot
        previous = slots.setdefault(slot, path.name)
        if previous != path.name:
            report(FAIL, path.name, f'與 {previous} 使用同一個 {category} {angle:03d}° 位置')
        if (angle not in RING_ANGLES or not is_canonical_stem(path.stem, category, angle)
                or path.suffix != '.jpg'):
            report(FAIL, path.name, '需要規格檔名及小寫 .jpg 副檔名')
            continue

        try:
            data = path.read_bytes()
        except OSError as error:
            report(FAIL, path.name, f'讀不到照片（{error}）')
            continue
        if not data.startswith(b'\xff\xd8\xff'):
            report(FAIL, path.name, '檔案內容須為 JPEG')
            continue
        image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
        if image is None:
            report(FAIL, path.name, 'JPEG 無法解碼')
            continue
        height, width = image.shape[:2]
        if height != width or height not in FRAME_SIZES:
            report(FAIL, path.name, f'實際尺寸 {width} × {height}，規格是 {FRAME_SPEC} × {FRAME_SPEC}（生圖工具直接輸出的大小，不可以放大或縮小；{max(FRAME_SIZES)} × {max(FRAME_SIZES)} 也收）')
            continue
        if frame is None:
            frame = height; FRAME_PIXELS = height
        elif height != frame:
            report(FAIL, path.name, f'實際尺寸 {width} × {height}，這一組其他照片是 {frame} × {frame}：33 張要一樣大')
            continue

        digest = hashlib.sha256(image).digest()
        original = pixels.setdefault(digest, (slot, path.name))
        if original[0] != slot:
            report(FAIL, path.name, f'與 {original[1]} 的像素完全相同，須提供不同視角')
        ring = views if category == 'main' else extra[category]
        ring.setdefault(angle, dict(name=path.name, im=image))
    return views, extra


def review_head_photos(head_views, out):
    if len(head_views) > 1:
        previews = {a: (cv2.resize(v['im'], (128, 128), interpolation=cv2.INTER_AREA).astype(np.float32),
                        cv2.resize(v['m'].astype(np.uint8), (128, 128), interpolation=cv2.INTER_NEAREST) > 0)
                    for a, v in head_views.items()}
        for (a, (image, mask)), (b, (other, other_mask)) in combinations(previews.items(), 2):
            region = mask | other_mask
            if region.any() and np.abs(image[region] - other[region]).mean() < 3.0:
                report(WARN, '頭部疑似重複',
                       f'{head_views[a]["name"]} 與 {head_views[b]["name"]} 影像很接近，請複核拍攝角度')

    tiles, crops = [], []
    for angle in (315, 0, 45):
        if angle not in head_views:
            continue
        view = head_views[angle]
        mask = view['m']
        top, bottom, _, _ = bbox(mask)
        last = top + round(0.72 * (bottom - top))
        head_bottom = top + round(0.58 * (bottom - top))
        cols = np.flatnonzero(mask[top:head_bottom + 1].any(axis=0))
        padding = max(8, round(0.04 * (bottom - top)))
        image = view['im'][max(0, top - padding):last + 1,
                           max(0, cols[0] - padding):cols[-1] + 1 + padding]
        crops.append((view['name'], image))
    # one scale for the three: each filling its own tile drew the front head 1.2 x the side ones (the bun is wider),
    # and the person read it as heads of different sizes
    scale = min((min(360 / c.shape[1], 430 / c.shape[0]) for _, c in crops), default=1)
    for name, image in crops:
        height, width = image.shape[:2]
        crop = cv2.resize(image, (max(1, round(width * scale)), max(1, round(height * scale))),
                          interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR)
        tile = np.full((480, 380, 3), 255, np.uint8)
        left = (tile.shape[1] - crop.shape[1]) // 2
        tile[42:42 + crop.shape[0], left:left + crop.shape[1]] = crop
        cv2.putText(tile, name, (12, 27), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (30, 30, 30), 1, cv2.LINE_AA)
        tiles.append(tile)
    if tiles:
        path = str(Path(out).with_suffix(''))
        path += '_head_review.png'
        if cv2.imwrite(path, np.hstack(tiles)):
            print(f'  頭部局部對照圖（複核左右臉頰、鼻翼和嘴角）: {path}')
        else:
            report(WARN, '頭部局部對照圖', f'無法寫入 {path}')


def photo_cheek_percentiles(view, horizontal_position):
    """Estimate cheek brightness in a silhouette-relative crop, without registration."""
    small = cv2.resize(view['im'], (512, 512), interpolation=cv2.INTER_AREA)
    mask = cv2.resize(view['m'].astype(np.uint8), (512, 512), interpolation=cv2.INTER_NEAREST) > 0
    top, bottom, _, _ = bbox(mask)
    height = bottom - top
    luma = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    samples = []
    # At these heights the centre patch in an oblique view is the visible cheek.
    for row in range(int(top + 0.42 * height), int(top + 0.54 * height)):
        columns = np.flatnonzero(mask[row])
        if columns.size < 16:
            continue
        first, last = columns[0], columns[-1]
        left = round(first + (last - first) * (horizontal_position - 0.06))
        right = round(first + (last - first) * (horizontal_position + 0.06))
        samples.extend(luma[row, left:right + 1][mask[row, left:right + 1]])
    if len(samples) < MIN_SAMPLES:
        return None
    return np.percentile(samples, (20, 50, 80))


def check_photo_cheek_brightness(head_views):
    if 0 not in head_views:
        report(WARN, '臉頰亮度粗篩', '缺少可取樣的正面照片')
        return
    for angle, cheek, front_position, side_position in (
            (45, '左臉頰', 0.73, 0.48), (315, '右臉頰', 0.27, 0.52)):
        label = f'{cheek} 0° / {angle}° 亮度粗篩'
        if angle not in head_views:
            report(WARN, label, '缺少可取樣的斜面照片')
            continue
        front = photo_cheek_percentiles(head_views[0], front_position)
        side = photo_cheek_percentiles(head_views[angle], side_position)
        if front is None or side is None:
            report(WARN, label, '臉頰取樣不足，請人工複核')
            continue
        difference = float(np.max(np.abs(front - side)))
        status = PASS if difference <= PHOTO_CHEEK_MAX_DIFF else WARN
        guidance = '，請比對頭部對照圖及光線' if status == WARN else ''
        report(status, label, f'亮度分位差最大 {difference:.1f} / 255'
                              f'（目標 ≤ {PHOTO_CHEEK_MAX_DIFF:g}）{guidance}')


def finish(out=None):
    failures = sum(r[0] == FAIL for r in results)
    warnings = sum(r[0] == WARN for r in results)
    passes = sum(r[0] == PASS for r in results)
    print('\n' + summary_line(failures, warnings, passes, '照片初篩總結') +
          (f'   報告圖: {out}' if out else ''))
    if failures:
        print('有 FAIL：請先修正列出的問題再重建。')
    elif warnings:
        print('照片初篩有 WARN：請複核，烘焙前仍需檢查投影。')
    else:
        print('照片初篩通過：可以開始重建，烘焙前仍需檢查投影。')
    sys.exit(1 if failures else 0)


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=f'check_turnaround {__version__}', epilog=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--version', action='version', version=f'check_turnaround {__version__}')
    ap.add_argument('folder')
    ap.add_argument('--pose', choices=['tpose', 'apose'], default='tpose')
    ap.add_argument('--height', type=float, default=SPEC_HEIGHT,
                    help=f'人物規格身高（公尺，預設 {SPEC_HEIGHT:g}）。尺度與所有 mm 門檻、身體中心（半個身高）都以此換算')
    ap.add_argument('--out', default='turnaround_report.png')
    ap.add_argument('--min-height', type=int, default=2000)
    ap.add_argument('--staged', action='store_true', help='照片是一張一張分段畫、每張畫好就量過的：只量要整組一起看的項目')
    ap.add_argument('--head-overlap-work', metavar='WORK_DIR',
                    help='用重建中間檔檢查頭部重疊區亮度及五官對位')
    ap.add_argument('--view-overlay-dir', metavar='DIR', help='輸出各角度回投到正面/背面的疊圖與 CSV')
    ap.add_argument('--region-luma-dir', metavar='DIR', help='輸出 OpenCV 分區檢查疊圖與亮度 CSV')
    args = ap.parse_args()
    set_spec_height(args.height)
    STAGED_RUN[0] = args.staged
    if args.view_overlay_dir and not args.head_overlap_work:
        ap.error('--view-overlay-dir 需要 --head-overlap-work')
    print(f'check_turnaround 版本 {__version__}（照片須先經 AI 修正，一套門檻：完美照片 + 小餘裕）')
    if args.head_overlap_work:
        overlay_kpis = {} if args.view_overlay_dir else None
        tally = sys.stdout = TagCounter(sys.stdout)
        status = report_head_overlap(args.folder, args.head_overlap_work, overlay_kpis, args.view_overlay_dir)
        if args.view_overlay_dir:
            try:
                report_view_overlays(args.folder, args.head_overlap_work, args.view_overlay_dir, overlay_kpis)
            except (OSError, KeyError, ValueError) as error:
                print(f'[WARN] 正背面回投疊圖：{error}')
        sys.stdout = tally.out
        n = tally.n
        print('\n' + summary_line(n[FAIL], n[WARN], n[PASS], '烘焙前檢查總結'))
        sys.exit(status)

    views, extra = load_photos(args.folder, args.out)
    print(f'主環找到 {len(views)} 張: ' + ', '.join(f'{a}°' for a in sorted(views)))
    for k, lab_ in (('top', '俯視'), ('el30', '俯角環'), ('head', '頭部放大圖'), ('low20', '仰角')):
        if extra[k]:
            print(f'{lab_} {len(extra[k])} 張: ' + ', '.join(v['name'] for _, v in sorted(extra[k].items())))

    # ---- 0. completeness
    begin('0', '完整性（還缺哪些圖）')
    ring = RING_ANGLES
    miss_card = [a for a in (0, 90, 180, 270) if a not in views]
    miss_diag = [a for a in (45, 135, 225, 315) if a not in views]
    report(FAIL if miss_card else PASS, 'A 主環（正 / 側 / 背）',
           f'缺 {", ".join(f"{a:03d}deg" for a in miss_card)}' if miss_card else '0/90/180/270 都有')
    report(FAIL if miss_diag else PASS, 'A 主環（斜角）',
           f'缺 {", ".join(f"{a:03d}deg" for a in miss_diag)}' if miss_diag else '45/135/225/315 都有')
    if extra['top']:
        report(PASS, 'B 俯視', '有')
    else:
        report(FAIL, 'B 俯視', '缺 top.jpg：水平相機看不到手臂的上下厚度與肩膀頂部，手臂會變成扁板')
    miss = [a for a in ring if a not in extra['el30']]
    report(FAIL if miss else PASS, 'C 俯角環 30°',
           ('全部缺（el30_000deg … el30_315deg）' if len(miss) == 8 else f'缺 {", ".join(f"el30_{a:03d}deg" for a in miss)}')
           if miss else '8 張都有')
    miss = [a for a in ring if a not in extra['head']]
    report(FAIL if miss else PASS, 'D 頭部放大圖環',
           ('全部缺（head_000deg … head_315deg）' if len(miss) == 8 else f'缺 {", ".join(f"head_{a:03d}deg" for a in miss)}')
           if miss else '8 張都有')
    miss = [a for a in ring if a not in extra['low20']]
    report(FAIL if miss else PASS, 'E 仰角環 20°',
           ('全部缺（low20_000deg … low20_315deg）' if len(miss) == 8 else f'缺 {", ".join(f"low20_{a:03d}deg" for a in miss)}')
           if miss else '8 張都有')

    if any(item[0] == FAIL for item in results):
        finish()

    # ---- 1. per image: resolution, background, shadow, segmentation
    begin('1', '單張檢查（解析度 / 背景 / 地面陰影 / 去背）')
    for a, v in sorted(views.items()):
        im = v['im']; H, W = im.shape[:2]
        m, lab, bg = segment(im)
        v['m'] = m
        tag = f"{a:3d}° {v['name']}"
        if m is None or m.sum() < 0.02 * H * W:
            report(FAIL, tag, '去背失敗：找不到人物（背景要純白、均勻）')
            continue
        t, b, l, r = bbox(m)
        fig_h = b - t
        v['fig_h'], v['top'], v['bot'] = fig_h, t, b
        report_blob(tag, im, m)
        big = H >= args.min_height or H in FRAME_SIZES       # a size of the spec as it was drawn: 1024 is one (2026-11-30)
        report(PASS if big else FAIL, tag,
               f'解析度 {W}x{H}，人物高 {fig_h}px' + ('' if big else f'（建議圖高 ≥ {args.min_height}）'))
        if t < 0.02 * H or b > 0.98 * H or l < 2 or r > W - 3:
            report(FAIL, tag, '人物碰到畫面邊緣，需完整入鏡並留白')
        bgL = float(np.median(bg[..., 0]))
        if bgL < 215:
            report(WARN, tag, f'背景偏暗（L={bgL:.0f}），要純白背景')
        # floor shadow: dark pixels outside the figure in the bottom band
        band = slice(int(b - 0.06 * fig_h), min(H, int(b + 0.04 * fig_h)))
        Lb = lab[band, :, 0]; mb = m[band]
        dark = (Lb < np.median(bg[band, :, 0]) - 12) & ~cv2.dilate(mb.astype(np.uint8), np.ones((9, 9), np.uint8)).astype(bool)
        frac = dark.sum() / max(1, dark.size)
        if frac > SHADOW_FAIL:
            report(FAIL, tag, f'腳邊有地面陰影（{100 * frac:.1f}% 的底部區域），去背會受影響')

    good = {a: v for a, v in views.items() if v.get('m') is not None}
    if 0 not in good:
        sys.exit('正面圖去背失敗，無法繼續')

    # ---- 2. framing consistency
    begin('2', '構圖一致性（每張人物高度、頭頂與腳底位置）')
    hs = np.array([v['fig_h'] for v in good.values()])
    spread = (hs.max() - hs.min()) / hs.mean()
    report(PASS if spread < HEIGHT_PASS else WARN if spread < HEIGHT_FAIL else FAIL, '人物高度',
           f'差異 {100 * spread:.1f}%（應 < {100 * HEIGHT_FAIL:g}%：相機距離與焦距需相同）')
    tops = np.array([v['top'] / v['im'].shape[0] for v in good.values()])
    bots = np.array([v['bot'] / v['im'].shape[0] for v in good.values()])
    d = max(np.ptp(tops), np.ptp(bots))
    report(PASS if d < ROWS_PASS else FAIL if d >= ROWS_FAIL else WARN, '頭頂 / 腳底位置',
           f'差異 {100 * d:.1f}% 圖高（應 < {100 * ROWS_PASS:g}%：相機高度需固定）')
    # absolute framing (spec, section 九): the level views are BODY_FRAME wide, so a SPEC_HEIGHT figure fills
    # SPEC_HEIGHT / BODY_FRAME of the height; perfect photos 84.2 % (1.64 m model) and 86.1 % (luna-v1, 1.68 m)
    fill = float(np.median(hs)) / good[0]['im'].shape[0]
    spec_fill = SPEC_HEIGHT / BODY_FRAME
    lvl = PASS if abs(fill - spec_fill) <= FILL_PASS else FAIL if abs(fill - spec_fill) > FILL_FAIL else WARN
    report(lvl, '構圖佔比', f'水平環人物高佔畫面 {100 * fill:.1f}%，規格 {100 * spec_fill:.1f}%（畫面寬 {BODY_FRAME:g} m，'
           f'身高 {SPEC_HEIGHT:g} m；差 ≤ {100 * FILL_PASS:g} 個百分點通過，> {100 * FILL_FAIL:g} 判 FAIL）'
           + ('' if lvl == PASS else ' → 構圖' + ('太緊（人物畫太大）' if fill > spec_fill else '太鬆（人物畫太小）')
              + '：所有全身圖用同一個畫面寬 1.95 m 的構圖，人物高約佔 85%，頭頂和腳底各留約 7.7%'))
    # ---- 3. pose
    begin('3', f'姿勢（{args.pose}）')
    f0 = good[0]['m']
    span0, h0 = hand_span(f0)
    yl, yr = hand_row_fraction(f0)
    ratio = span0 / h0
    if args.pose == 'tpose':
        ok = yl < 0.30 and yr < 0.30 and ratio > 0.85
        report(PASS if ok else FAIL, 'T-pose（正面）',
               f'手尖高度在身高的 {100 * yl:.0f}% / {100 * yr:.0f}% 處（應 < 30%，手臂水平）；'
               f'雙手展開寬 / 身高 = {ratio:.2f}（應 > 0.85）')
    else:
        ok = 0.35 < yl < 0.60 and 0.35 < yr < 0.60
        report(PASS if ok else WARN, 'A-pose（正面）', f'手尖高度 {100 * yl:.0f}% / {100 * yr:.0f}%')
    sym = abs(yl - yr)
    report(PASS if sym < HANDS_PASS else WARN if sym < HANDS_FAIL else FAIL, '左右手對稱',
           f'兩手高度差 {100 * sym:.1f}% 身高（應 < {100 * HANDS_PASS:g}%）')

    # ---- 4. real angle of each view (from the hand span; arms lie in the body plane, span ∝ |cos θ|)
    begin('4', f'實際角度估計（由雙手展開寬度推算，誤差 ≤ {ANGLE_PASS}° 通過，> {ANGLE_FAIL}° 判 FAIL）')
    for a, v in sorted(good.items()):
        if a in (0, 180):
            continue
        sp, hh = hand_span(v['m'])
        r_ = min(1.0, (sp / hh) / (span0 / h0))
        est = np.degrees(np.arccos(r_))                       # 0..90, distance from the front/back axis
        expect = min(a % 180, 180 - a % 180)                  # 45 -> 45, 90 -> 90, 135 -> 45
        if expect == 90:
            # at a true profile the T-pose arms point at the camera: span ~ shoulder depth only
            ok_ = r_ < SIDE_SPAN_FAIL
            report(PASS if ok_ else FAIL, f'{a:3d}°',
                   f'展開寬比例 {r_:.2f}（真側面時手臂朝鏡頭，應接近軀幹厚度；目前推算約 {est:.0f}° 而非 90°）'
                   if not ok_ else f'展開寬比例 {r_:.2f}，像真正側面')
        else:
            err = abs(est - expect)
            report(PASS if err <= ANGLE_PASS else WARN if err <= ANGLE_FAIL else FAIL, f'{a:3d}°',
                   f'推算約 {est:.1f}°（應為 {expect}°，誤差 {err:.1f}°，應 ≤ {ANGLE_PASS}°，'
                   f'> {ANGLE_FAIL}° 判 FAIL；完美照片最多 2°）')

    # ---- 5. true profiles: the legs must overlap
    begin('5', '側面是否為真正 90°（兩腿應完全重疊）')
    for a in (90, 270):
        if a not in good:
            report(WARN, f'{a}°', '缺少這張（最重要的兩張之一）')
            continue
        cnt0, w0 = leg_runs(good[0]['m'])
        single = np.median(w0[cnt0 == 2] / 2) if (cnt0 == 2).any() else np.median(w0 / 2)
        cnt, w = leg_runs(good[a]['m'])
        rat = np.median(w) / single
        report(PASS if rat < 1 + SIDE_LEGS_FAIL else FAIL, f'{a}° 腿部',
               f'側面小腿寬 = 正面單腿寬的 {rat:.2f} 倍（真側面兩腿重疊，應 < {1 + SIDE_LEGS_FAIL:g}；'
               f'越大代表兩條腿並排、角度不到 90°）')

    # ---- 6. consistency between opposite / mirrored views
    begin('6', '一致性（鏡像對應的兩張輪廓應幾乎相同，代表同一個身體、同一個姿勢）')
    # 相差 180° 的兩張從正反兩面拍同一個身體，輪廓必定互為鏡像（最嚴格的檢查）
    # 左右對稱的兩張（45/315、135/225）只在身體左右對稱時才相同，標準放寬
    pairs = [(0, 180, '0° vs 180°（正 / 背）', MIRROR_PASS), (90, 270, '90° vs 270°（左 / 右側）', MIRROR_PASS),
             (45, 225, '45° vs 225°', MIRROR_PASS), (135, 315, '135° vs 315°', MIRROR_PASS),
             (45, 315, '45° vs 315°（左右對稱）', MIRROR_SYM_PASS), (135, 225, '135° vs 225°（左右對稱）', MIRROR_SYM_PASS)]
    for a, b, label, thr in pairs:
        if a in good and b in good:
            na, nb = normalise(good[a]['m']), normalise(good[b]['m'])[:, ::-1]
            s = best_iou_shift(na, nb)
            if a % 90:
                # 斜角：透視讓靠近相機的手臂看起來較長，正反兩側長短相反，整體輪廓不會完全鏡像；
                # 所以只比對手臂以下的身體部分（若用正交 / 長焦相機，整體也會吻合）
                h_ = na.shape[0]; cut = int(0.30 * h_)
                na2, nb2 = na.copy(), nb.copy(); na2[:cut] = 0; nb2[:cut] = 0
                sb = best_iou_shift(na2, nb2)
                report(PASS if sb > thr else WARN if sb > thr - MIRROR_BAND else FAIL, label,
                       f'身體（手臂以下）鏡像重合度 {sb:.2f}（應 > {thr:.2f}）；含手臂 {s:.2f}'
                       + ('（手臂差異來自透視，正常）' if s < sb - 0.03 else ''))
            else:
                report(PASS if s > thr else WARN if s > thr - MIRROR_BAND else FAIL, label,
                       f'鏡像重合度 {s:.2f}（應 > {thr:.2f}）')

    # ---- 6b. mirrored duplicates: a view that is just a horizontal flip of another view
    begin('6b', '翻轉複製檢查（某張是否只是另一張左右翻轉，而不是真的從另一側拍）')
    angs = sorted(good)
    found = False
    for i_, a in enumerate(angs):
        for b_ in angs[i_ + 1:]:
            A = cv2.resize(good[a]['im'], (256, 256), interpolation=cv2.INTER_AREA).astype(np.float32)
            B = cv2.resize(good[b_]['im'], (256, 256), interpolation=cv2.INTER_AREA).astype(np.float32)
            fgm = cv2.resize((good[a]['m'] | good[b_]['m'][:, ::-1]).astype(np.uint8), (256, 256)) > 0
            dflip = np.abs(A - B[:, ::-1]).max(2)[fgm].mean()
            if dflip < 4:
                found = True
                report(FAIL, f'{a}° vs {b_}°',
                       f'{b_}° 是 {a}° 的左右翻轉複製（前景差異 {dflip:.1f}）。形狀可用（假設身體左右對稱），'
                       f'但臉、髮線、衣服的不對稱細節會被鏡像；最好真的從另一側生成。')
    if not found:
        report(PASS, '翻轉複製', '沒有發現左右翻轉複製的圖')

    # ---- 6c. lighting direction. Spec: even, all-round light fixed to the person, so no image side of the body is
    # systematically brighter (perfect photos: |left-right| ≤ 4.5 %, the texture's own asymmetry). A light fixed to
    # the camera makes the same image side brighter in every view (v190 / v1220: 8–15 %): the same surface then
    # changes brightness with the view. The two image sides can show different materials and body regions, so
    # confirm a suspected lighting or mirror issue with the shared-surface and duplicate-image checks.
    begin('6c', '光線方向粗篩（畫面左右可見的材質與部位不同，需以第 10f 項回投確認）')

    def light_dir(im, m, r0=0.30, r1=0.95):
        L = cv2.cvtColor(im, cv2.COLOR_BGR2LAB)[..., 0].astype(float)
        t, b, _, _ = bbox(m)
        vals = []
        for r in range(int(t + r0 * (b - t)), int(t + r1 * (b - t)), 3):
            for a_, b2 in runs(m[r]):
                w_ = b2 - a_
                if w_ < 25:
                    continue
                q = max(3, w_ // 4)
                lft = L[r, a_ + 2:a_ + 2 + q].mean(); rgt = L[r, b2 - 1 - q:b2 - 1].mean()
                vals.append((lft - rgt) / (lft + rgt + 1e-6))
        v = np.array(vals)
        return (float(np.median(v)), float((v > 0).mean())) if len(v) else (0.0, 0.5)

    ld = {a: light_dir(v['im'], v['m']) for a, v in good.items()}
    lp = SHADE_REVIEW
    for a, d in sorted(ld.items()):
        lvl = PASS if abs(d[0]) <= lp else WARN
        msg = f'畫面左右亮度差 {100 * d[0]:+.1f}%（{"左" if d[0] > 0 else "右"}側較亮；應 ≤ {100 * lp:.0f}%）'
        if lvl != PASS:
            msg += ' → 左右可見的皮膚、衣物面積或本色可能不同。請用第 10f 項比對共同可見的表面。'
        report(lvl, f'{a}° 明暗方向', msg)
    strong = {a: d for a, d in ld.items() if abs(d[0]) > SHADE_REVIEW and (d[1] > 0.65 or d[1] < 0.35)}
    if len(strong) < max(3, 0.6 * len(good)):
        report(PASS, '光線方向', '整組光線沒有明顯方向性（平光），翻轉由第 6b 項與第 10f 項檢查')
    else:
        signs = np.array([np.sign(d[0]) for d in strong.values()])
        major = np.sign(signs.sum()) or 1.0
        side = '畫面左側' if major > 0 else '畫面右側'
        odd = [a for a, d in strong.items() if np.sign(d[0]) != major]
        if not odd:
            report(WARN, '光線方向', f'多張照片都是{side}較亮，請用第 10f 項確認是否為同一表面的亮差')
        for a in sorted(odd):
            d = ld[a]
            pct = 100 * (d[1] if major < 0 else 1 - d[1])
            report(WARN, f'{a}° 光線',
                   f'這張是{"畫面左側" if major < 0 else "畫面右側"}較亮（{pct:.0f}% 的列），'
                   f'其他張都是{side}較亮，請比對第 6b 項的翻轉複製與第 10f 項的共同表面')

    # ---- 7. proportions: front width vs back width, side depth left vs right, per body height level
    begin('7', '身材比例一致性（各高度的寬度 / 厚度）')

    widths = build_widths
    for a, b, label in ((0, 180, '正面 vs 背面 寬度'), (90, 270, '左側 vs 右側 厚度')):
        if a in good and b in good:
            wa, wb = widths(good[a]['m']), widths(good[b]['m'])
            devs = np.abs(wa / wb - 1); k_ = int(np.argmax(devs)); dev = devs[k_]
            lv = ['胸', '腰', '臀', '大腿', '小腿'][k_]
            report(PASS if dev < BUILD_PASS else WARN if dev < BUILD_FAIL else FAIL, label,
                   f'胸/腰/臀/大腿/小腿最大差異 {100 * dev:.0f}%，在「{lv}」（應 < {100 * BUILD_PASS:g}%，'
                   f'≥ {100 * BUILD_FAIL:g}% FAIL；腳踝見 7c）')

    # ---- 7b. feet: same stance in every view (front/back: gap between the feet; mirrored pairs agree)
    begin('7b', '腳的位置一致性（每張雙腳要站在同一個位置）')

    def feet_gap(m):
        t, b, _, _ = bbox(m)
        gaps = []
        for fr in (0.90, 0.93, 0.96):
            rr = [q for q in runs(m[int(t + fr * (b - t))]) if q[1] - q[0] > 3]
            if len(rr) >= 2:
                rr = sorted(rr, key=lambda q: q[1] - q[0])[-2:]
                rr = sorted(rr)
                gaps.append(((rr[1][0] + rr[1][1]) - (rr[0][0] + rr[0][1])) / 2 / (b - t))
        return np.median(gaps) if gaps else None
    g0 = feet_gap(good[0]['m']) if 0 in good else None
    g180 = feet_gap(good[180]['m']) if 180 in good else None
    if g0 is not None and g180 is not None:
        dg = abs(g0 - g180)
        report(PASS if dg < FEET_GAP_PASS else WARN if dg < FEET_GAP_FAIL else FAIL, '腳間距 正面 vs 背面',
               f'{100 * g0:.1f}% vs {100 * g180:.1f}% 身高（差 {100 * dg:.1f}%，應 < {100 * FEET_GAP_PASS:g}%）')
    elif g0 is None:
        report(WARN, '腳間距', '正面圖看不出兩隻腳（腳併攏或去背黏在一起），建議雙腳與肩同寬')
    for a in (45, 315):
        if a in good and (180 + a) % 360 in good:
            ga, gb = feet_gap(good[a]['m']), feet_gap(good[(180 + a) % 360]['m'])
            if ga is not None and gb is not None:
                dg = abs(ga - gb)
                report(PASS if dg < FEET_GAP_DIAG_FAIL else FAIL, f'腳間距 {a}° vs {(180 + a) % 360}°',
                       f'{100 * ga:.1f}% vs {100 * gb:.1f}% 身高（差 {100 * dg:.1f}%，應 < {100 * FEET_GAP_DIAG_FAIL:g}%）')

    # ---- 7c. ankles / feet: same width in mirrored pairs (a mismatch makes the reconstruction shave an ankle off)
    begin('7c', '腳踝一致性（相差 180° 的兩張，腳踝寬度要相同）')

    an = {a: ankles(v['m']) for a, v in good.items()}
    TH = ANKLE_FAIL
    if 0 in an and 180 in an and None not in an[0][:2] and None not in an[180][:2]:
        # front image-left = her right leg = back image-right
        for leg, fa, fb in (('她的右腳', an[0][0], an[180][1]), ('她的左腳', an[0][1], an[180][0])):
            d_ = abs(fa / fb - 1)
            report(PASS if d_ < TH else FAIL, f'腳踝 0° vs 180°（{leg}）',
                   f'{100 * fa:.2f}% vs {100 * fb:.2f}% 身高（差 {100 * d_:.0f}%，應 < {100 * TH:.0f}%）')
    for a, b2 in ((90, 270), (45, 225), (135, 315)):
        if a in an and b2 in an and an[a][2] and an[b2][2]:
            d_ = abs(an[a][2] / an[b2][2] - 1)
            report(PASS if d_ < TH else FAIL, f'腳踝 {a}° vs {b2}°',
                   f'雙腳踝總寬 {100 * an[a][2]:.2f}% vs {100 * an[b2][2]:.2f}% 身高（差 {100 * d_:.0f}%，應 < {100 * TH:.0f}%）'
                   + ('；這兩張的腳形或站位不同，重新生成其中一張' if d_ >= TH else ''))

    # ---- 8. extra image sets (B–E)
    if any(extra.values()):
        begin('8', '額外圖片檢查（俯視 / 俯角環 / 頭部放大圖 / 仰角）')
    for cat, items in extra.items():
        hs_ = []
        for a, v in sorted(items.items()):
            im = v['im']; H_, W_ = im.shape[:2]
            m, lab, bg = segment(im)
            tag = f'{cat} {v["name"]}'
            if m is None or m.sum() < 0.01 * H_ * W_:
                report(FAIL, tag, '去背失敗：找不到人物（背景要純白、均勻）')
                continue
            v['m'] = m
            report_blob(tag, im, m)
            t, b, l, r = bbox(m)
            minh = 1500 if cat == 'head' else args.min_height
            if max(H_, W_) < minh and max(H_, W_) not in FRAME_SIZES:
                report(WARN, tag, f'解析度 {W_}x{H_}（建議 ≥ {minh}）')
            if cat == 'head':
                # close-ups are cut at the shoulders (sides / bottom); only the top of the head must be in frame
                if t < 2:
                    report(FAIL, tag, '頭頂被切到，上方需留白')
            elif l < 2 or r > W_ - 3 or t < 2 or b > H_ - 3:
                report(FAIL, tag, '人物碰到畫面邊緣，需完整入鏡並留白')
            if cat == 'top':
                ar = (r - l) / max(1, b - t)
                report(PASS if ar > 2.5 else FAIL, tag,
                       f'俯視輪廓寬 / 高 = {ar:.1f}（T-pose 從正上方看應是左右很長的十字形，> 2.5；'
                       f'若太小可能不是正上方、或手臂不在畫面橫向）')
                if len(good) >= 6:
                    hull_ = quick_hull(good)
                    cs, fs, sr, cov, hshare, ov_, where_ = top_consistency(hull_, m)
                    ovp = os.path.splitext(args.out)[0] + '_top_check.png'
                    cv2.imwrite(ovp, ov_)
                    lvl = PASS if cov >= TOP_COVER_PASS else WARN if cov >= TOP_COVER_FAIL else FAIL
                    why = '' if lvl == PASS else (
                        '；超出的部分主要在頭部（%d%%）→ 俯視相機太近、透視太強（頭被拍得太大），請用長焦距 / 正交投影、相機拉遠重新生成' % (100 * hshare)
                        if hshare > 0.5 else
                        '；超出的部分在：' + '、'.join(f'{k}（{100 * v:.0f}%）' for k, v in where_.items()) +
                        ' → 這些部位在俯視圖和主環裡的位置 / 大小不一致（或相機不在正上方），請重新生成 top.jpg，'
                        '讓髮髻、腳的位置和主環相同（對照圖紅色 = 只有俯視圖有，綠色 = 只有主環有，手臂的綠色正常）')
                    report(lvl, tag + ' 與主環一致性',
                           f'俯視圖身體中段有 {100 * cov:.1f}% 落在主環重建形狀之內（應 ≥ {100 * TOP_COVER_PASS:g}%）；'
                           f'重合度 {cs:.2f}（含手臂 {fs:.2f}，主環看不到手臂上下厚度，只供參考）；對照圖 {ovp}' + why)
            if cat == 'head':
                hfrac = (b - t) / H_
                report(PASS if hfrac >= 0.6 else WARN, tag, f'頭到肩高度佔畫面 {100 * hfrac:.0f}%（應 ≥ 60%）')
            hs_.append(b - t); v['h'] = b - t
        if len(hs_) >= 2 and cat in ('el30', 'head', 'low20'):
            if cat == 'head':
                sp = (max(hs_) - min(hs_)) / np.mean(hs_); what = '各張頭部高度差'
            else:
                # tilted cameras: the figure height depends on the azimuth (arms tilt in the image), but views 180°
                # apart are mirror images of each other and must have the same height
                prs = [(items[a]['h'], items[a + 180]['h']) for a in (0, 45, 90, 135)
                       if a in items and a + 180 in items and 'h' in items[a] and 'h' in items[a + 180]]
                sp = max((abs(x - y) / ((x + y) / 2) for x, y in prs), default=0.0); what = '相差 180° 的兩張人物高度差'
            # perfect photos: head 0 %, el30 / low20 pairs up to 2.3 % (front and back are not exact mirrors from above)
            # perfect photos of luna-v1: el30 pairs 4.8 % (feet forward, bun back: not mirror images from above)
            sp_pass = HEAD_SIZE_PASS if cat == 'head' else RING_SIZE_PASS
            sp_fail = HEAD_SIZE_FAIL if cat == 'head' else RING_SIZE_FAIL
            report(PASS if sp < sp_pass else WARN if sp < sp_fail else FAIL, f'{cat} 大小一致',
                   f'{what} {100 * sp:.1f}%（應 < {100 * sp_pass:.1f}%）')
        if cat not in ('el30', 'head', 'low20'):
            continue
        okv = {a: v for a, v in items.items() if v.get('m') is not None}
        # (a) real angles for the body rings, from the hand span relative to that ring's own 000 view
        if cat in ('el30', 'low20') and 0 in okv:
            sp0, h0_ = hand_span(okv[0]['m'])
            for a, v in sorted(okv.items()):
                if a in (0, 180):
                    continue
                sp_, hh_ = hand_span(v['m'])
                r_ = min(1.0, (sp_ / hh_) / (sp0 / h0_))
                exp_ = min(a % 180, 180 - a % 180)
                if exp_ == 90:
                    report(PASS if r_ < SIDE_SPAN_FAIL else FAIL, f'{cat} {a}° 角度',
                           f'展開寬比例 {r_:.2f}（真側面應 < {SIDE_SPAN_FAIL:g}）' + ('' if r_ < SIDE_SPAN_FAIL else '，角度不到 90°'))
                else:
                    est_ = np.degrees(np.arccos(r_))
                    e_ = abs(est_ - exp_)
                    p_, f_ = ANGLE_RING_PASS, ANGLE_RING_FAIL
                    report(PASS if e_ <= p_ else WARN if e_ <= f_ else FAIL, f'{cat} {a}° 角度',
                           f'推算約 {est_:.1f}°（應為 {exp_}°，誤差 {e_:.1f}°，應 ≤ {p_}°，> {f_}° 判 FAIL；'
                           f'俯 / 仰角會讓推算略有偏差，完美照片最多 4°）')
        # (b) flipped copies inside the ring
        angs_ = sorted(okv)
        flips = []
        for i_, a in enumerate(angs_):
            for b_ in angs_[i_ + 1:]:
                A = cv2.resize(okv[a]['im'], (256, 256), interpolation=cv2.INTER_AREA).astype(np.float32)
                B = cv2.resize(okv[b_]['im'], (256, 256), interpolation=cv2.INTER_AREA).astype(np.float32)
                fgm = cv2.resize((okv[a]['m'] | okv[b_]['m'][:, ::-1]).astype(np.uint8), (256, 256)) > 0
                if np.abs(A - B[:, ::-1]).max(2)[fgm].mean() < 4:
                    flips.append(f'{b_}° 是 {a}° 的左右翻轉')
        report(FAIL if flips else PASS, f'{cat} 翻轉複製', '；'.join(flips) if flips else '沒有發現左右翻轉複製的圖')
        # (c) lighting direction consistent within the ring
        # head close-ups: use only neck / shoulders (face vs hair colour would fake a lighting direction)
        ldr = {a: (light_dir(v['im'], v['m'], 0.75, 0.98) if cat == 'head' else light_dir(v['im'], v['m']))
               for a, v in okv.items()}
        strong_ = {a: d for a, d in ldr.items() if abs(d[0]) > SHADE_REVIEW and (d[1] > 0.65 or d[1] < 0.35)}
        if len(strong_) >= max(3, 0.6 * len(okv)):
            maj = np.sign(sum(np.sign(d[0]) for d in strong_.values())) or 1.0
            odd_ = sorted(a for a, d in strong_.items() if np.sign(d[0]) != maj)
            report(WARN, f'{cat} 光線方向',
                   f'{", ".join(f"{a}°" for a in odd_)} 的亮側和其他張相反，請比對翻轉複製與共同表面' if odd_
                   else f'多張照片都是{"畫面左側" if maj > 0 else "畫面右側"}較亮，請比對共同表面')
        else:
            report(PASS, f'{cat} 光線方向', '光線沒有明顯方向性，此項不判斷')

    review_head_photos({a: v for a, v in extra['head'].items() if v.get('m') is not None}, args.out)

    # ---- 8b. outline sharpness (focus / motion blur / heavy resampling) and the close-up framing
    begin('8b', f'輪廓清晰度（人物邊緣過渡寬度，≤ {EDGE_PASS:g} px 通過，> {EDGE_FAIL:g} px 判 FAIL）')
    widths = {}
    for v in list(views.values()) + [w for items in extra.values() for w in items.values()]:
        if v.get('im') is not None and v.get('m') is not None:
            widths[v['name']] = outline_width(v['im'])
    soft = {n: w for n, w in widths.items() if w is not None and w > EDGE_PASS}
    vals = [w for w in widths.values() if w is not None]
    if soft:
        worst = max(soft.values())
        report(FAIL if worst > EDGE_FAIL else WARN, '輪廓清晰度',
               f'{len(soft)} 張邊緣過渡 > {EDGE_PASS:g} px：' + '、'.join(f'{n} {w:.1f}' for n, w in
                                                                    sorted(soft.items(), key=lambda x: -x[1]))
               + f' → 對焦模糊、動態模糊或放大重取樣，去背邊界不準；> {EDGE_FAIL:g} px 判 FAIL，重新生成或用原解析度輸出')
    elif vals:
        report(PASS, '輪廓清晰度', f'{len(vals)} 張邊緣過渡 {min(vals):.1f}–{max(vals):.1f} px（應 ≤ {EDGE_PASS:g}）')

    # head close-ups (spec): aimed at the head centre, half a head below the top -> head top at HEAD_TOP of the
    # height; perfect photos (both models) 23.7 %. The pipeline fits the close-up aim itself, so only a warning.
    htops = [v['m'].any(1).argmax() / v['m'].shape[0] for v in extra.get('head', {}).values() if v.get('m') is not None]
    if htops:
        ht = float(np.median(htops))
        lvl = PASS if abs(ht - HEAD_TOP) <= HEAD_TOP_PASS else WARN
        report(lvl, '放大圖頭頂位置', f'頭部放大圖的頭頂離上緣 {100 * ht:.1f}% 圖高，規格 {100 * HEAD_TOP:.1f}%'
               f'（對準頭部中心、頭頂下半個頭高；差 ≤ {100 * HEAD_TOP_PASS:g} 個百分點通過）'
               + ('' if lvl == PASS else ' → 放大圖對準點' + ('偏低（頭被放在畫面上方）' if ht < HEAD_TOP else '偏高')
                  + '：相機對準頭部中心，頭頂離上緣約 24%'))


    # ---- 9. exposure heuristic: visible skin areas differ across views; confirm against shared surfaces
    begin('9', '曝光粗篩（各角度可見的膚色區域不同，需以第 10f 項回投確認）')
    allimgs = [(f'{a}°', v) for a, v in sorted(good.items())] + \
              [(f'{c} {a}', v) for c, items in extra.items() for a, v in sorted(items.items()) if v.get('m') is not None]
    lv = {k: skin_lightness(v['im'], v['m']) for k, v in allimgs}
    ref_ = [lv[f'{a}°'] for a in good if lv.get(f'{a}°')]
    if ref_:
        med = float(np.median(ref_))
        EXP = EXPOSURE_MAX_DIFF
        odd = [(k, x / med - 1) for k, x in lv.items() if x and abs(x / med - 1) > EXP]
        for k, d_ in odd:
            report(WARN, f'{k} 曝光',
                   f'膚色亮度比主環{"亮" if d_ > 0 else "暗"} {100 * abs(d_):.0f}%（應在 ±{100 * EXP:g}% 內）；'
                                       '請用第 10f 項確認同一表面的亮度差')
        if not odd:
            report(PASS, '曝光一致', f'{len(lv)} 張的膚色亮度都在主環的 ±{100 * EXP:.0f}% 內')

    check_photo_cheek_brightness({a: v for a, v in extra['head'].items() if v.get('m') is not None})
    report_region_lightness(views, extra, args.region_luma_dir)

    # ---- 10. silhouette consistency with the main-ring shape (red / blue sheet)
    if len(good) >= 7:
        begin('10', '剪影一致性（主環重建形狀投影到每張身體圖，輸出紅藍對照圖）')
        svp = os.path.splitext(args.out)[0] + '_silhouette_check.png'
        rows_ = ring_consistency(good, extra, svp)
        for r_ in rows_:
            lab = f"{'主環' if r_['cat'] == 'main' else r_['cat']} {r_['ang']}°"
            blue = 1 - r_['cover']
            side = r_['cat'] == 'main' and r_['ang'] in (90, 270)
            bp, bw = (BLUE_SIDE_PASS, BLUE_SIDE_WARN) if side else (BLUE_PASS, BLUE_WARN)
            if r_['cat'] in ('el30', 'low20'):
                bw = BLUE_TILTED_WARN
            lvl = PASS if blue <= bp else WARN if blue <= bw else FAIL
            msg = (f"藍色（照片有、主環形狀沒有）{100 * blue:.1f}%（應 ≤ {100 * bp:g}%，> {100 * bw:g}% 判 FAIL"
                   + ('；側面不參與建形狀，方法本身就有 2–3%' if side else '') + '）；'
                   f"紅色（形狀超出照片）{100 * r_['red']:.0f}%，只供參考：形狀由剪影雕出，一定比真實身體大，完美照片也有 3–75%")
            if lvl != PASS:
                w_ = r_['where']
                msg += '；藍色在：' + ('、'.join(f'{k}（{100 * x:.0f}%）' for k, x in w_.items()) or '各處')
                if w_.get('手', 0) + w_.get('頭', 0) >= 0.5 and w_.get('手', 0) >= 0.3:
                    msg += (' → 靠近相機的手被畫得比主環長 / 方向不同（頭也偏大）：典型的透視（見第 10b 項），'
                            '或這張的手臂姿勢和主環不同；請用 orthographic / 長焦距、相機拉遠重新生成這張')
                elif '頭' in w_ and w_['頭'] >= 0.5:
                    msg += ' → 頭被畫得比主環大：相機太近、透視太強（俯角環最常見），請相機拉遠 / 長焦距重新生成這張'
                else:
                    msg += ' → 這張的身體形狀 / 姿勢和主環不一致，請重新生成這張'
            report(lvl, lab + ' 剪影', msg)
        print(f'  對照圖: {svp}')
        begin('10b', '透視強度（斜角 4 張：兩手指尖中點應在身體中軸上；透視會讓中點偏向靠近相機的手）')
        for k, (p_, dist_, vals_) in perspective_check(good, extra).items():
            lab = {'main': '主環', 'el30': '俯角環', 'low20': '仰角環'}[k]
            lvl = PASS if p_ < PERSP_PASS else WARN if p_ < PERSP_WARN else FAIL
            msg = (f"指尖中點偏向近手 {100 * p_:.1f}% 半臂展（應 < {100 * PERSP_PASS:.0f}%；"
                   + '、'.join(f'{a}° {100 * x:+.0f}%' for a, x in sorted(vals_.items())) + '）')
            if lvl != PASS:
                msg += f"；估計相機距離約 {dist_:.0f} 倍半臂展（約 {dist_ * 0.78 * SPEC_HEIGHT / 1.65:.1f} m，以身高 {SPEC_HEIGHT:g} m 計）"
            if lvl != PASS:
                msg += (' → 照片是透視投影（相機太近），重建程式假設正交投影：手臂長度、方向在不同角度會不一致'
                        '（第 10 項藍色多在手上）。提示詞加 orthographic projection / 200mm telephoto / camera far away')
            report(lvl, lab + ' 透視', msg)
        begin('10c', '俯角 / 仰角環和水平主環的寬度比（手寬 / 臀寬、頭寬 / 臀寬）')
        for (cat, a), (dh, dd) in ring_ratio_check(good, extra).items():
            lvl = WARN if abs(dh) > RATIO_HAND_WARN or abs(dd) > RATIO_HEAD_WARN else PASS
            msg = (f'手寬比差 {100 * dh:+.0f}%、頭寬比差 {100 * dd:+.0f}%（和主環 {a}° 比，手 > {100 * RATIO_HAND_WARN:.0f}% '
                   f'或頭 > {100 * RATIO_HEAD_WARN:.0f}% 提醒複核；髮髻等立體造型在俯仰角下寬度本來就會變）')
            if lvl != PASS:
                msg += ' → 複核這張與同角度主環的手臂姿勢與頭部輪廓（俯仰角、透視或畫法不同）'
            report(lvl, f'{cat} {a}° 寬度比', msg)

    # ---- 10d. fixed camera distance
    dist = distance_check(good, extra) if args.pose == 'tpose' else {}
    if dist:
        begin('10d', f'相機距離固定（全身圖同寬 {BODY_FRAME} m 構圖；頭部放大圖是 {HEAD_ZOOM:.2f} 倍，{HEAD_FRAME:.2f} m 構圖）')
        for (cat, a), (dv, dl) in dist.items():
            head = cat == 'head'
            p_, f_ = (ZOOM_PASS, ZOOM_FAIL) if head else (WIDTH_PASS, WIDTH_FAIL)
            if cat in ('el30', 'low20'):
                f_ = WIDTH_TILTED_FAIL
            lvl = PASS if abs(dv) <= p_ else WARN if abs(dv) <= f_ else FAIL
            if head:
                msg = (f'頭寬是主環 {a}° 的 {HEAD_ZOOM * (1 + dv):.2f} 倍，規格 {HEAD_ZOOM:.2f} 倍（差 {100 * dv:+.1f}%，'
                       f'應 ≤ {100 * p_:.0f}%）')
                tag = f'head {a}° 放大倍率'
            else:
                ref = '主環 0°' if cat == 'top' else f'主環 {a}°'
                msg = (f'人物寬度和{ref}差 {100 * dv:+.1f}%（應 ≤ {100 * p_:g}%，'
                       f'偏差絕對值 > {100 * f_:g}% 判 FAIL。正交投影下傾角不改變寬度）')
                tag = f'{cat} {a}° 距離' if cat != 'top' else 'top 距離'
            if dl is not None and cat != 'top':
                msg += f'；下半身寬度差 {100 * dl:+.1f}%'
            else:
                dl = None
            if lvl == FAIL and cat in ('el30', 'low20') and a in (90, 270) and dl is not None and abs(dl) <= p_:
                # 2.55.0: from the side the whole width is the depth of the body (about 30 cm), so the limit is a few mm
                # (Gemini avatar_001 v110 el30 90°: +3.2 % is 1 cm, 5 px) and the arm points at the camera. The size of the
                # body is what the lower half says, and that passes
                lvl = WARN
                msg += (' → 身體大小正確（下半身寬度通過）。側面的寬度只有身體的厚度，這個百分比只是幾公釐，手臂又正對相機：'
                        '量不出相機距離。不用為這一項重畫')
            elif lvl != PASS:
                if dl is not None and abs(dl) <= p_:
                    msg += (' → 身體大小正確，指尖位置不同：手臂沒有水平伸直（斜了或往前），重新生成這張，'
                            'T-pose 手臂水平，和主環同角度的手臂位置相同')
                else:
                    msg += (' → 相機距離 / 構圖和規格不同：這張畫' + ('大' if (dl if dl is not None else dv) > 0 else '小') + '了。'
                            + (f'頭部放大圖一律用同一個距離，頭寬約為畫面寬的 {100 * 0.16 / HEAD_FRAME:.0f}%，重新生成這張'
                               if head else '所有全身圖（水平、俯角、仰角、俯視）用同一個相機距離與構圖，重新生成這張'))
            report(lvl, tag, msg)

    # ---- 10e. one aim point, nominal tilt
    aim = aim_check(good, extra) if args.pose == 'tpose' else {}
    if aim and any(aim.values()):
        begin('10e', '相機對準點與俯仰角（左右置中、俯角 30° / 仰角 −20°、上下對準點）')

        def lvl3(x, p_, f_):
            return (PASS if abs(x) <= p_ else WARN if abs(x) <= f_ else FAIL), p_, f_
        name = {'main': '主環', 'el30': '俯角環', 'low20': '仰角環', 'top': '俯視', 'head': '頭部放大圖'}
        for key in ('centre', 'head_centre'):
            for (cat, a), dv in aim[key].items():
                lvl, p_, f_ = lvl3(dv, CENTRE_PASS, CENTRE_TILTED_FAIL if cat in ('el30', 'low20') else CENTRE_FAIL)
                where = f'{name[cat]} 俯視 vs 正面' if cat == 'top' else f'{name[cat]} {a}° / {a + 180}°'
                ref_ = '本組共同位置' if key == 'head_centre' else '畫面中央'
                msg = (f'旋轉軸偏離{ref_} {1000 * dv:+.0f} mm（應 ≤ {1000 * p_:g} mm，'
                       f'偏差絕對值 > {1000 * f_:g} mm 判 FAIL）')
                if lvl != PASS:
                    msg += (' → 相機沒有對準身體中心：這一對照片的旋轉軸不在' + ('同組其他張的位置' if key == 'head_centre' else '畫面正中央')
                            + '（常見：手臂斜、構圖跟著人物外框置中），重新生成，旋轉軸（身體中心）固定在畫面正中央')
                report(lvl, f'{where} 置中', msg)
        for (cat, a), (dv, ratio, expect) in aim['tilt'].items():
            lvl, p_, f_ = lvl3(dv, TILT_PASS, TILT_FAIL)
            msg = (f'人物高度是主環的 {100 * ratio:.1f}%，{RING_EL[cat]:+.0f}° 正交投影應為 {100 * expect:.1f}%'
                   f'（相當於俯仰角 {RING_EL[cat] + dv:+.1f}°，差 {dv:+.1f}°，'
                   f'應 ≤ {p_:g}°，偏差絕對值 > {f_:g}° 判 FAIL）')
            if lvl == FAIL and abs(ratio - expect) <= TILT_HEIGHT_FAIL:
                lvl = WARN
                msg += (f' → 高度只差 {100 * abs(ratio - expect):.1f}%（應 ≤ {100 * TILT_HEIGHT_FAIL:g}% 才判 FAIL）：這個角度下 1° 只是身高的 0.2%，'
                        '頭髮和腳畫得不一樣就有這麼多，量不出俯仰角。不用為這一項重畫')
            elif lvl != PASS:
                msg += (' → 人物高度和規格的俯仰角不符：' + ('沒有依投影縮短（AI 常只改視角、身高照畫），'
                        if abs(RING_EL[cat] + dv) < abs(RING_EL[cat]) else '縮短過頭，') +
                        '重新生成，提示詞寫明 camera tilted ' + ('down 30 degrees' if cat == 'el30' else 'up 20 degrees') +
                        ', orthographic, same distance as the eye-level views')
            report(lvl, f'{cat} {a}° 俯仰角', msg)
        for (cat, a), dv in aim['aim_row'].items():
            lvl, p_, f_ = lvl3(dv, AIMROW_PASS, AIMROW_FAIL)
            msg = (f'對準點上下偏離本環共同位置 {1000 * dv:+.0f} mm（應 ≤ {1000 * p_:g} mm，'
                   f'偏差絕對值 > {1000 * f_:g} mm 判 FAIL）')
            ab = aim['absolute'].get((cat, a))
            if lvl == FAIL and ab is not None and abs(ab[1]) <= ABS_AIM_PASS:
                # 2.55.0: two rules read the same thing two ways and disagreed. This one reads the lowest row of the person
                # (the feet); 上下對準 below reads the whole outline against the level ring's shape. Gemini avatar_001 v110:
                # three photos +33, +34, +54 mm here, -1.8, +3.7, +4.1 mm there, cut by the spec camera 1.4-2.4 % (PASS);
                # moved by what this rule asked, one was cut 4.8 % (FAIL). The outline is the one to believe: the feet
                # are drawn differently, the body is where it should be. Five rounds of redrawing went after this.
                lvl = WARN
                msg += (f' → 這一項是從人物最低的一列（腳）量的；同一張的「上下對準」（從整個外形量）是 {1000 * ab[1]:+.1f} mm，通過：'
                        '身體中心對準了，是腳畫得和同環其他張不一樣。不用為這一項重畫')
            elif lvl != PASS:
                msg += ' → 這張相機對準的高度和同環其他張不同，重新生成，人物在畫面中的上下位置和同環其他張一致'
            report(lvl, f'{cat} {a}° 對準高度', msg)
        # vertical only: the horizontal position is the mirror-pair axis above (exact); a single view's left /
        # right bounds are the fingertips, so arm drawing errors would read as aim errors there
        for (cat, a), (_, dy) in aim['absolute'].items():
            lvl, p_, f_ = lvl3(dy, ABS_AIM_PASS, ABS_AIM_FAIL)
            msg = (f'身體中心（離地半個身高）相對畫面正中央：垂直 {1000 * dy:+.1f} mm（向下為正；'
                   f'應 ≤ {1000 * p_:g} mm，偏差絕對值 > {1000 * f_:g} mm 判 FAIL）')
            if lvl != PASS:
                msg += (' → 人物在畫面中整體偏' + ('低' if dy > 0 else '高') + '：相機沒有對準離地半個身高的身體中心，'
                        '重新生成，頭頂和腳底到畫面上下緣的距離相同')
            report(lvl, f'{name[cat]} {a}° 上下對準', msg)

    # ---- 10f. lighting fixed to the person: same surface, same brightness in every view
    surf = surface_luma_check(good, extra) if args.pose == 'tpose' and len(good) >= 6 else {}
    if surf:
        begin('10f', '同一表面亮度一致（光線要固定在人身上、全方位均勻柔光：同一塊皮膚 / 衣服在每張圖一樣亮）')
        name = {'main': '主環', 'el30': 'el30', 'low20': 'low20'}
        # one brightness per photo is the program's to set (the bake balances the photos: steps/bake33.py, 2.45.0), so
        # what is judged is what is left once every photo has its own offset: the offsets b solve b[k1] - b[k2] =
        # the pair's median over all the pairs, the level front photo staying at 0. A photo whose offset is beyond
        # BALANCE_FAIL is not one to balance: it is sent back
        keys = sorted({k for pair in surf for k in pair}); ix = {k: i for i, k in enumerate(keys)}
        meas = [(k1, k2, v[0][0]) for (k1, k2), v in surf.items() if v[0][0] is not None]
        offs = {k: 0.0 for k in keys}; turn = 0.0
        # a light that turns with the camera: in every photo the same side of the picture is the brighter one, so the
        # surface two neighbouring level photos share is brighter in the one before, all the way round. No brightness
        # per photo can take that out (the eight differences round the ring do not sum to 0); it is one number of its
        # own, the same for every neighbouring pair of the level ring (Gemini avatar_001: 13 / 255)
        step = lambda k1, k2: (k1[0] == k2[0] == 'main') * (((k2[1] - k1[1]) % 360 == 45) - ((k1[1] - k2[1]) % 360 == 45))
        if meas and ('main', 0) in ix:
            nk = len(keys)
            A_ = np.zeros((len(meas) + 1 + nk, nk + 1)); b_ = np.zeros(len(A_))
            for r_, (k1, k2, med) in enumerate(meas):
                A_[r_, ix[k1]], A_[r_, ix[k2]], A_[r_, nk], b_[r_] = 1, -1, step(k1, k2), med
            A_[len(meas), ix[('main', 0)]] = 100.0
            A_[len(meas) + 1:, :nk] = 0.02 * np.eye(nk)
            sol = np.linalg.lstsq(A_, b_, rcond=None)[0]; offs = {k: float(sol[ix[k]]) for k in keys}
            turn = float(sol[nk]) if sum(abs(step(k1, k2)) for k1, k2, _ in meas) >= 6 else 0.0
            print('    每張照片整張的亮度（對正面照，程式會調回來）：' + ('、'.join(
                f'{name[k[0]]} {k[1]}° {offs[k]:+.0f}' for k in keys if abs(offs[k]) >= 1) or '都在 1 以內'))
            for k in keys:
                if abs(offs[k]) > BALANCE_FAIL:
                    report(FAIL, f'{name[k[0]]} {k[1]}° 整張亮度', f'這張整張比正面照{"亮" if offs[k] > 0 else "暗"} {abs(offs[k]):.0f} / 255'
                           f'（程式最多調 {BALANCE_FAIL:g}）→ 這張的曝光和其他照片差太多，重新生成：皮膚和衣服的深淺照正面照')
            report(WARN if abs(turn) > LIGHT_TURN_WARN else PASS, '光線跟著相機轉',
                   f'相鄰兩張水平照共同看到的表面，前一張比後一張亮 {turn:+.1f} / 255（八對都一樣的那一部分；應 ≤ {LIGHT_TURN_WARN:g}；'
                   '完美照片 0）' + (' → 每一張的光都從畫面的同一邊來，光是跟著相機的，不是固定在人身上：貼圖在兩張照片交界的地方會有明暗的差。'
                                '重畫時光線固定在人身上、沒有方向' if abs(turn) > LIGHT_TURN_WARN else ''))
        for (k1, k2), ((med, p90, n), (interior_med, interior_p90, interior_n)) in surf.items():
            label = f'{name[k1[0]]} {k1[1]}° / {name[k2[0]]} {k2[1]}° 表面亮度'
            if med is not None:
                shift = offs[k1] - offs[k2] + turn * step(k1, k2); med -= shift
                interior_med = None if interior_med is None else interior_med - shift
            if med is None:
                report(WARN, label, f'未量測：共同可見表面取樣 {n} 點，至少需 {SURF_MIN_SAMPLES} 點，請複核回投對位')
                continue
            mp_, pp_ = SURF_MED_PASS, SURF_P90_PASS
            mf_ = SURF_MED_FAIL
            both = interior_med is not None and np.sign(interior_med) == np.sign(med) and abs(interior_med) > mf_
            lvl = FAIL if abs(med) > mf_ and both else WARN if abs(med) > mp_ or p90 > pp_ else PASS
            msg = (f'同一表面亮度差（每張整張的亮度調回之後）：中位數 {med:+.1f}、第 90 百分位 {p90:.1f} / 255（{n} 點；'
                   f'目標為中位數絕對值 ≤ {mp_:g} 且 P90 ≤ {pp_:g}；中位數與避開邊界的中位數都 > {SURF_MED_FAIL:g} 判 FAIL）')
            if lvl != PASS:
                brighter = f'{name[k1[0]]} {k1[1]}°' if med > 0 else f'{name[k2[0]]} {k2[1]}°'
                direction = f'{brighter} 的共同取樣區較亮。' if abs(med) > mp_ else ''
                if interior_med is None:
                    edge_review = f'低反差區僅 {interior_n} 點，無法複核。'
                else:
                    edge_review = (f'避開高反差邊界後，中位數 {interior_med:+.1f}、P90 {interior_p90:.1f} / 255'
                                   f'（{interior_n} 點）。')
                msg += f' → {direction}{edge_review}請先確認回投對位，再檢查光線和曝光。'
            report(lvl, label, msg)

    # ---- 10g. lighting of the head close-ups against the full-body view at the same angle
    hl = head_luma_check(good, extra.get('head', {})) if extra.get('head') else {}
    if hl:
        begin('10g', '頭部放大圖亮度（放大圖縮回全身尺度，和同角度全身圖的頭部比亮度：同一表面、同一方向，光線一致就一樣亮）')
        for a, (med, p90, n) in hl.items():
            label = f'head {a}° 放大圖亮度'
            if med is None:
                report(WARN, label, f'未量測：放大圖與全身圖頭部重疊僅 {n} 點，至少需 {SURF_MIN_SAMPLES} 點，請先看第 10d / 10e 項')
                continue
            mp_ = HEAD_LUMA_PASS
            lvl = WARN if abs(med) > mp_ else PASS
            msg = (f'放大圖減全身圖頭部亮度：中位數 {med:+.1f} / 255（P90 {p90:.0f}，多為髮型輪廓差，只供參考；{n} 點；'
                   f'中位數絕對值 ≤ {mp_:g}，超標報 WARN）')
            if lvl != PASS:
                msg += (' → 放大圖比全身圖' + ('亮' if med > 0 else '暗') + '：放大圖的光線或曝光和全身圖不同，'
                        '烘焙時臉部和脖子會有色差。重新生成，光線固定在人身上、各張曝光相同')
            report(lvl, label, msg)

    # ---- 10h. ears: close-up against the full-body view at the same angle
    ears = ear_check(good, extra.get('head', {})) if extra.get('head') else {}
    if ears:
        begin('10h', '耳朵位置（放大圖縮回全身尺度，和同角度全身圖比對：頭部對齊後，耳朵帶（頭頂下 6–14 cm）的位置要一致）')
        for a, (d, (hx, hy), ncc) in ears.items():
            ep, ef = EAR_PASS, EAR_FAIL
            lvl = PASS if d <= ep else WARN if d <= ef else FAIL
            msg = (f'耳朵相對頭部偏移 {1000 * d:.1f} mm（應 ≤ {1000 * ep:g} mm，> {1000 * ef:g} mm 判 FAIL；'
                   f'頭部整體位移 {1000 * hx:+.0f} / {1000 * hy:+.0f} mm，耳朵帶結構相關 {ncc:.2f}，完美照片 0.99）')
            if lvl != PASS:
                msg += (' → 放大圖裡的耳朵位置和全身圖不同：烘焙時兩張疊在一起會有耳朵重影（#17）。'
                        '重新生成這張放大圖，耳朵的高度與前後位置和同角度全身圖一致')
            report(lvl, f'head {a}° 耳朵位置', msg)

    # ---- 10i. all-view hull coverage: what the full-body photos carve together
    if extra.get('el30') or extra.get('low20'):
        feet_cut = {}
        cov, cut, arm_cut, lost = all_view_hull(good, extra, feet=feet_cut)
        feet = {}                                    # full-body photo -> (share of the ring's feet it removes, share
        fr = feet_reference(good)                    # of its own feet outside the reference feet)
        if fr:
            for ring_, th_, items_ in [('main', 0.0, good)] + [(r_, RING_TILT[r_], extra.get(r_, {})) for r_ in RING_TILT]:
                for a_, v_ in items_.items():
                    nm_ = v_.get('name') or (f'{ring_}_{a_:03d}deg' if ring_ != 'main' else f'主環 {a_}°')
                    feet[nm_.removesuffix('.jpg')] = (feet_cut.get((ring_, a_), (0.0, None))[0],
                                                      feet_outside(v_['m'], fr[0], fr[1], a_, th_)[0])
        feet_bad = [(n, c, f) for n, (c, f) in sorted(feet.items(), key=lambda kv: -max(kv[1][0] / FOOT_CUT_WARN,
                                                                                         kv[1][1] / FOOT_OUT_WARN))
                    if c > FOOT_CUT_WARN or f > FOOT_OUT_WARN][:10]
        top_ = next(iter(extra.get('top', {}).values()), None)
        arms_ = rebuilt_arms(good[0]['m'], top_['m']) if 0 in good and top_ is not None and top_.get('m') is not None else None
        arm_miss = {}                                # tilted photo -> share of the rebuilt arms it does not show
        if arms_:
            for r_ in RING_TILT:
                for a_, v_ in extra.get(r_, {}).items():
                    arm_miss[v_.get('name', f'{r_}_{a_:03d}deg')] = arm_missing(v_['m'], arms_[0], arms_[1], a_, RING_TILT[r_])
        worst = sorted(cut.items(), key=lambda kv: -kv[1])[:4]
        culprits = '、'.join(f'{n.removesuffix(".jpg")}（切掉 {100 * c:.1f}%）' for n, c in worst if c > HULL_CUT_CULPRIT)
        begin('10i', '全視角外殼覆蓋（24 張全身圖用規格相機一起雕出的外殼，還蓋得住每張水平全身圖多少）')
        for a, c in sorted(cov.items()):
            lvl = PASS if c >= HULL_COVER_PASS else WARN if c >= HULL_COVER_FAIL else FAIL
            # the tilted views at this angle and the opposite one see the same outline: they are the ones to redraw
            # (Gemini v009: low 90° / 270° coverage, worst final views el30_090, el30_270, low20_090, low20_270)
            here = sorted(((n, cc) for n, cc in cut.items()
                           if re.search(r'_(\d{3})deg', n) and int(re.search(r'_(\d{3})deg', n).group(1)) in (a, (a + 180) % 360)),
                          key=lambda kv: -kv[1])
            here = '、'.join(f'{n.removesuffix(".jpg")}（切掉 {100 * cc:.1f}%）' for n, cc in here)
            msg = (f'外殼蓋住照片人物的 {100 * c:.1f}%（應 ≥ {100 * HULL_COVER_PASS:g}%，< {100 * HULL_COVER_FAIL:g}% 判 FAIL；'
                   f'完美照片 ≥ 97.2%）')
            if lvl != PASS:
                msg += hull_short_advice(lost[a]['bands'], feet_bad, here, culprits)
            report(lvl, f'{a}° 全視角外殼覆蓋', msg)
        for n, c in sorted(cut.items()):
            ac = arm_cut.get(n)
            n = n.removesuffix('.jpg')
            if ac is not None and ac < HULL_CUT_MIN_PASS:
                lvl = FAIL if ac < HULL_CUT_MIN_FAIL else WARN
                report(lvl, f'{n} 斜角照是外殼形狀',
                       f'這張的手臂幾乎不切水平環外殼：{100 * ac:.1f}%（應 ≥ {100 * HULL_CUT_MIN_PASS:g}%，'
                       f'< {100 * HULL_CUT_MIN_FAIL:g}% 判 FAIL；完美照片每張 ≥ 7.7%：真實的手臂從斜角看一定比外殼細）'
                       f' → {n} 的人物輪廓就是水平環外殼的投影：照片是把「輪廓上限」綠線填滿、或從外殼／重建模型渲染'
                       '出來的，不是畫出來的人（手臂會變成扁平的厚板、側面出現方塊）。用 AI 重新生成這張：同一個人、同一姿勢、'
                       '真實的俯角 30°／仰角 20° 視角，人物在綠線以內、比綠線瘦；不要用渲染或投影產生照片')
                continue
            lvl = PASS if c <= HULL_CUT_PASS else WARN if c <= HULL_CUT_FAIL else FAIL
            msg = (f'這張用規格相機看，切掉水平環外殼身體部分（手臂以外）的 {100 * c:.1f}%（應 ≤ {100 * HULL_CUT_PASS:g}%，'
                   f'> {100 * HULL_CUT_FAIL:g}% 判 FAIL；完美照片每張 ≤ 2.1%）')
            if lvl != PASS:
                msg += (f' → {n} 和水平環對不上（人物位置、大小或俯仰角不同），重建時會把身體切掉。'
                        '重新生成這張：和水平環同一個相機距離與構圖、身體中心在畫面正中央、正交投影')
            report(lvl, f'{n} 外殼切割', msg)
            am = arm_miss.get(n + '.jpg', arm_miss.get(n))
            if am is not None:                       # the arms the rebuild makes: the same ones the sheet draws
                lvl = PASS if am <= ARM_MISS_PASS else WARN if am <= ARM_MISS_FAIL else FAIL
                msg = (f'重建的手臂（正面照定高度、俯視照定前後，就是修圖單的橘色區域）有 {100 * am:.0f}% 這張沒有畫到'
                       f'（應 ≤ {100 * ARM_MISS_PASS:g}%，> {100 * ARM_MISS_FAIL:g}% 判 FAIL；完美照片 ≤ 22%）')
            elif ac is None:
                continue
            else:                                    # no top photo: against the level ring's hull, as before 1.51
                lvl = PASS if ac <= ARM_CUT_PASS else WARN if ac <= ARM_CUT_FAIL else FAIL
                msg = (f'這張的手臂切掉水平環外殼手臂部分的 {100 * ac:.0f}%（應 ≤ {100 * ARM_CUT_PASS:g}%，'
                       f'> {100 * ARM_CUT_FAIL:g}% 判 FAIL；外殼在手臂很胖，完美照片也有 8–36%）')
            if lvl != PASS:
                msg += (f' → {n} 的手臂和水平環的手臂不一樣（抬的高度、前後角度或長短不同）：手臂只用正面與俯視照重建，'
                        '這張的手臂貼圖會貼錯位置，成品也比對不上這張照片。重新生成這張，只改手臂：T-pose 手臂完全水平、'
                        '和水平環同一高度、同樣筆直向兩側伸，手腕與手指方向相同')
            report(lvl, f'{n} 斜角照手臂', msg)

        if feet:
            begin('10j', '雙腳的位置（每張全身照的腳和別張比：缺 = 別張有腳、這張沒畫到，會把腳削掉；超出 = 這張畫到別張沒有的地方）')
            for n, (c, f) in sorted(feet.items()):
                msg = (f'缺 {100 * c:.1f}%（這張削掉的腳，佔水平環的腳；應 ≤ {100 * FOOT_CUT_WARN:g}%，完美照片 ≤ 1.2%）、'
                       f'超出 {100 * f:.1f}%（佔參考位置；應 ≤ {100 * FOOT_OUT_WARN:g}%，完美照片 ≤ 2.6%）')
                if c > FOOT_CUT_WARN:
                    msg += (f' → {n} 的腳比別張短、窄，或位置不同：別張看得到的腳，這張沒有畫到，一起雕會把那一塊削掉。'
                            '只修這張的腳：照「腳的位置」參考圖把藍色的地方補上，腳底踩在同一條地面線上')
                elif f > FOOT_OUT_WARN:
                    msg += (f' → {n} 的腳和水平環的腳不在同一個位置（腳尖的朝向、兩腳的前後、或腳底的高度不同）：一起雕會把腳削掉。'
                            '只修這張的腳：同一個站姿、腳底踩在同一條地面線上')
                report(WARN if c > FOOT_CUT_WARN or f > FOOT_OUT_WARN else PASS, f'{n} 腳的位置', msg)

    # ---- 11. face consistency of the head close-ups
    if extra.get('head'):
        begin('11', '臉部一致性（頭部放大圖 0° / 45° / 315°：找得到臉、五官比例、頭髮高度和臉的比例要一致）')
        face_results = face_check(extra)
        for lvl, lab, msg in face_results:
            report(lvl, lab, msg)
        pairs = [(a, a + 180) for a in (0, 45, 90, 135) if extra['head'].get(a) and extra['head'].get(a + 180)]
        if pairs:
            begin('11e', '相對的兩張放大圖是同一顆頭（相差 180° 的兩張，一張左右鏡像後輪廓要和另一張重合：頭頂下 22 cm，先對齊左右位置）')
        for a, b in pairs:
            pm = head_profile_mirror(extra['head'][a]['m'], extra['head'][b]['m'])
            if not pm:
                continue
            iou_, da = pm
            na, nb = f'head_{a:03d}deg', f'head_{b:03d}deg'
            lvl = PASS if iou_ >= PROFILE_MIRROR_PASS else WARN if iou_ >= PROFILE_MIRROR_FAIL else FAIL
            msg = (f'{na} 與鏡像的 {nb} 重合度 {iou_:.3f}（應 ≥ {PROFILE_MIRROR_PASS:g}，< {PROFILE_MIRROR_FAIL:g} 判 FAIL；'
                   f'完美照片 ≥ 0.999）；{nb} 的頭面積{"大" if da > 0 else "小"} {100 * abs(da):.1f}%')
            if lvl != PASS:
                msg += (f' → {na} 和 {nb} 畫的不是同一顆頭（大小、後腦勺、髮髻、鼻子或下巴的位置不同）：'
                        '重建只有一顆頭，這兩個方向的貼圖會貼歪（臉頰糊掉、下巴突出）。兩張一起重畫：先畫好一張，另一張以它的'
                        '左右鏡像為準，頭的大小、髮髻的位置與大小、鼻尖與下巴的高度都相同')
            report(lvl, f'頭部放大圖鏡像 {na} / {nb}', msg)
        begin('11b', '頭部朝向（0° / 45° / 315°：臉的轉向要等於檔名角度，放大圖和同角度全身圖一致；需要 mediapipe）')
        for lvl, lab, msg in head_yaw_check(good, extra):
            report(lvl, lab, msg)
        MODEL_FACES.clear(); MODEL_FACES.update(model_faces(args.folder))
        begin('11c', '放大圖臉部位置（45° / 315° 放大圖的臉' + ('對底圖（模型的頭）上模型的臉' if MODEL_FACES else '放回同角度全身圖，以 0° 為準') + '；需要 mediapipe）')
        for lvl, lab, msg in face_position_check(good, extra):
            report(lvl, lab, msg)
        if MODEL_FACES:
            begin('11f', '嘴對模型（0° / 45° / 315° 放大圖：臉對齊模型之後，嘴角、嘴唇的位置和張開的程度；需要 mediapipe；只報數字）')
            for lvl, lab, msg in mouth_check(good, extra):
                report(lvl, lab, msg)

    # ---- report image
    tiles = []
    allv = [(f'{a} deg', v) for a, v in sorted(views.items())] + \
           [(f'{c} {a}', v) for c, items in extra.items() for a, v in sorted(items.items())]
    for a, v in allv:
        im = v['im'].copy()
        if v.get('m') is not None:
            cnt, _ = cv2.findContours(v['m'].astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
            cv2.drawContours(im, cnt, -1, (0, 0, 255), max(2, im.shape[0] // 400))
        s = 600 / im.shape[0]
        im = cv2.resize(im, (int(im.shape[1] * s), 600))
        cv2.putText(im, str(a), (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 200), 2)
        tiles.append(im)
    wmax = max(t.shape[1] for t in tiles)
    tiles = [cv2.copyMakeBorder(t, 0, 0, 0, wmax - t.shape[1], cv2.BORDER_CONSTANT, value=(255, 255, 255)) for t in tiles]
    rows = [np.hstack(tiles[i:i + 4] + [np.full_like(tiles[0], 255)] * (4 - len(tiles[i:i + 4]))) for i in range(0, len(tiles), 4)]
    cv2.imwrite(args.out, np.vstack(rows))

    finish(args.out)


if __name__ == '__main__':
    main()
