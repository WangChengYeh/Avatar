# Avatar demo（three.js）

[返回 README](../README.md)

成品的 rigged GLB 在 three.js 的 3D 空間裡，用它自己的骨架做 30 秒的動作，可以連聲音錄成影片。九個 demo：

| demo | 頁面 | 程式 | 內容 |
| --- | --- | --- | --- |
| 瑜伽教練 demo | `yoga_coach.html` | `yoga_coach.js` | 攝影棚和瑜伽墊，人站在原地做瑜伽的動作，相機慢慢繞；聲音是柔和的背景音、頌缽和教練的口令 |
| 瑜伽教練 demo（3D 健身房） | `yoga_gym.html` | `yoga_gym.js`、`gym3d.js` | 同樣的動作和聲音，場景是程式建的 3D 健身房：單槓架、深蹲架、啞鈴架、飛輪車都是立體的。鏡頭一直水平，柱子在畫面裡都是垂直的。`release.py` 錄這一支 |
| 運動選手 demo | `athlete.html` | `athlete.js` | 國際體操賽的場館，地板項目：會在地板上移動，有劈腿跳、單足旋轉、轉體跳；轉播的鏡頭和字卡；聲音是地板音樂、觀眾、掌聲和播報 |
| 格鬥 demo | `fighter.html` | `fighter.js` | 老街的夜市，兩個人對打，鏡頭貼近、跟著轉：連環踢、氣功、倒立迴旋踢、踩頭、昇天踢；對手是 `assets/rival.glb`（沒有就用她自己），穿黑紅戰鬥服，被打會後仰、彎腰、倒地，也會還手；打中停一下；血條、連擊數、招式名；聲音是鼓和古箏的音樂、打擊聲、喊招。人說的：「模仿快打旋風的春麗…使用相似的打法」：動作是自己寫的，沒有用遊戲的角色名、圖或音樂 |
| 冰雪魔法 demo | `ice.html` | `ice.js`、`crown.js` | 極光下的雪山：掌心的雪花、天上的大雪花、腳下結冰、冰晶和冰宮長出來、衣服變成冰的禮服和披風；avatar 唱一首中文歌（詞曲是自己寫的，`ice_song.json`），副歌接在變身，有歌詞。歌聲放在 `assets/ice/voice.s16`，做法同 KTV，不進 repo；沒有這個檔就由鐘琴奏旋律。人說的：「像冰雪奇緣elsa展現神奇的魔力」：場景、動作、音樂都是自己寫的，沒有用電影的角色名、圖或歌。禮服只在這一頁的材質裡，GLB 沒有改 |
| 精靈弓手 demo | `archer.html` | `archer.js`、`bow.js` | 月光下的森林：扮成精靈弓手，金色雕花、有發光藍翼的大弓，拉弓的兩隻手照弓和弦的位置算；連箭、扇射、大招打影子妖怪和魔王；聲音是弦樂、鼓、弓弦和招式名。人說的：「扮演傳說對決裡的特爾安娜絲」：造型、場景、技能名和聲音都是自己做的，沒有用遊戲的素材 |
| 看房 demo | `house.html` | `house.js` | 一棟有家具、庭院和泳池的現代平房（程式建的）：avatar 走進去，用中文介紹客廳、廚房、主臥、浴室；嘴照聲音大小開合，有字幕和小地圖。人說的：「可以有個房子的3d 模型，然後avatar 可以去介紹房子」 |
| 沙灘排球 demo | `beach.html` | `beach.js` | 海邊的球場：avatar 和自己的分身穿同款無肩帶的兩件式泳裝（一黑一綠，只畫在這一頁的材質裡）打三球；球照重力飛，每次擊球都打在手上；決勝球慢動作，夕陽收尾。人說的：「幫我換比基尼衣服到海邊打排球」 |
| 女子摔角 demo | `wrestle.html` | `wrestle.js` | 坐滿人的場館、四角的擂台，和另一個 avatar（`assets/rival.glb`，沒有就用自己）打冠軍賽，摔角服只畫在這一頁 |
| KTV demo | `ktv.html` | `ktv.js` | 夜景和玫瑰的舞台：拿麥克風唱歌，嘴跟著字開合，歌詞逐字變色。歌（譜和詞）放在 `assets/ktv/song.json`，歌聲放在 `assets/ktv/voice.s16`（60 秒、44.1 kHz、單聲道、16 位元；在本機用歌聲模型 espnet/opencpop_visinger2 唱出來），都不進 GitHub，沒有這個檔就不能開，所以 `release.py` 不錄這一支。格式：`title`、`credit`、`bpm`、`lines`，每一句有 `start`（第幾拍）和 `notes`，每個字是 `[字, [[音（MIDI）, 幾拍]…], 母音 a/e/i/o/u, 合成時唸的字（可省略）]`。自己有權利用的音檔和歌詞檔：`ktv.html?lrc=assets/ktv/song.lrc&audio=assets/ktv/song.mp3`。嘴只在這一頁的材質裡動，GLB 沒有改 |

`index.html` 是 demo 的入口。

**GLB、錄出來的畫面、聲音檔和 mp4 不在 repo 裡**（人在 2026-12-02 定的：「Repo 不放GLB 也不放mp4」）：它們帶著人物的樣子，repo 是公開的。GLB 怎麼放見 [assets/README.md](assets/README.md)。

## 看

    python3 demo/server.py 8765
    # 瀏覽器開 http://localhost:8765/

three.js 0.170 是頁面執行時從 jsdelivr 載入的，要連網。網址加 `?avatar=chatgpt` 換另一個 avatar。

## 場景的素材

場景的細緻度要配得上 avatar（人：「Avatar 都這麼細緻、搭配的很簡化」）。木頭、石頭、磚、布的材質和一部分家具、植物是 Poly Haven 的掃描，CC0（可以自由使用），約 270 MB，不進 repo：

    python3 demo/fetch_scene.py

抓到 `demo/assets/scene/`。沒有抓也能開，材質變成單色，少一些擺設。共用的程式在 `scan.js`：讀材質和模型、天空的光、環境遮蔽（東西貼近的地方變暗）、程式長的樹和草。每個場景自己的檔：`forest.js`（弓手）、`street.js`（格鬥，也是 KTV 的背景）、`shore.js`（沙灘）、`arena.js`（體操）、`gym3d.js`（瑜伽）、`ktvstage.js`（KTV）；冰雪和看房在 `ice.js`、`house.js`。

## 運動選手 demo 的場館

- 14 × 14 公尺的台面，裡面 12 × 12 的比賽區（白線）、藍色地毯；台邊四面會跑字的 LED 看板。
- 一圈 14 層的看台，坐滿觀眾：每個人有頭、頭髮、手和衣服，會動，有的舉手、拿旗子（`arena.js`）；隨機的相機閃光（跳躍和結束時比較多）。
- 天花板一圈燈架和光柱；跟著選手的主燈，地上是真的影子（shadow map）。
- 正後方的大螢幕：項目、選手名、計時，最後顯示分數。場邊有裁判、教練、攝影師、平衡木、高低槓、跳馬，後面一圈旗子。
- 轉播字卡：左上 LIVE 和項目、右上計時、開場和結尾的選手名條、每個動作的名稱；最後幾秒彩帶落下。
- 沒有用奧運五環和奧運的名稱（受保護的標誌）：賽事名稱是虛構的。選手名、賽事名、分數在 `athlete.js` 最上面。

## 動作怎麼寫

- 姿勢在 `POSE`：每根骨頭繞房間的軸轉幾度（T 字站姿時的讀法；x 是她的左手邊、y 向上、z 向前）。和 `body3d/pose_view.py` 第 4 關九個瑜伽姿勢是同一套寫法，那九個姿勢量過不會破圖。
- 運動選手 demo 照國際體操總會女子地板的規則編：四趟翻騰（`pass()`，助跑、側手翻內轉、後手翻、空翻）、劈腿跳、單腳旋轉、地板動作，最後慢動作重播第一趟。站著的動作用 `at(秒, 姿勢, { x, z, yaw })`；騰空的高度照重力算。體操服畫在這一頁的材質上（`leotard()`）。瑜伽教練 demo 是 `KEYS` 裡的 `[秒, 姿勢, 離地]`。
- 會自動貼地：每一格讓最低的地方（腳、手、膝、髖）剛好碰到地板。
- 運動選手 demo 的鏡頭在 `SHOTS`：從第幾秒開始、相機放哪裡、看哪裡、視角多大，硬切。

## 局部慢動作特寫

`closeups.json` 寫哪幾秒、拍哪裡、多慢；做法和檢查在 [docs/Demo-Camera.md](../docs/Demo-Camera.md)。

## 錄影

不是螢幕錄影：一格一格算（第 i 格是 i／60 秒；頁面的時間表是 60 秒，`cuts.json` 寫影片留哪幾段，接成 30 秒），每一格轉成 JPEG 送給 `server.py` 存進 `frames/<名字>/`。頁面上的「錄 30 秒」按鈕會算完 1800 格；也可以在主控台分批呼叫 `window.__sync(第幾格, 到第幾格, '資料夾名')`。送出用同步的方式：頁面在背景時瀏覽器會把非同步的工作放慢，同步的不會。

## 聲音

`make_audio.py` 產生聲音，照 `cuts.json` 剪成 30 秒：音樂和音效是程式合成的（numpy、scipy），說話的人聲是 macOS 內建的 `say`（中文美佳、英文 Samantha）。除了 KTV 和冰雪的歌聲，沒有下載任何音樂或素材。口令和音效的時間照兩個時間表排，改動作的時間要一起改。

    python3 demo/make_audio.py yoga demo/audio/yoga.wav
    python3 demo/make_audio.py athlete demo/audio/athlete.wav
    python3 demo/make_audio.py fighter demo/audio/fighter.wav
    python3 demo/make_audio.py ice demo/audio/ice.wav
    python3 demo/make_audio.py archer demo/audio/archer.wav
    python3 demo/make_audio.py house demo/audio/house.wav
    python3 demo/make_audio.py beach demo/audio/beach.wav
    python3 demo/make_audio.py wrestle demo/audio/wrestle.wav
    python3 demo/make_audio.py ktv demo/audio/ktv.wav

## 合成 mp4（30 秒、1920×1080、60 fps）

    ffmpeg -framerate 60 -i demo/frames/gemini_yoga_coach/%05d.jpg -i demo/audio/yoga.wav -c:v libx264 -pix_fmt yuv420p -crf 18 -c:a aac -b:a 192k -shortest demo/out/yoga_coach_demo.mp4
    ffmpeg -framerate 60 -i demo/frames/gemini_athlete/%05d.jpg -i demo/audio/athlete.wav -c:v libx264 -pix_fmt yuv420p -crf 23 -c:a aac -b:a 192k -shortest demo/out/athlete_demo.mp4

## Release 裡的影片

發 release 的時候不用照上面手動做：`body3d/release.py` 會用那個 release 的 GLB 把每一支影片錄好、配好聲音、放進 release 資料夾（見 [docs/Release-Quality.md](../docs/Release-Quality.md)）。它開無頭 Chrome 載入 `yoga_coach.html?record=1` 和 `athlete.html?record=1`：網址有 `record=1` 時頁面載入完就自己開始錄，錄完通知 `server.py`。

## 注意

- macOS 上，由別的 app 啟動的 `server.py` 可能讀不到 `~/Documents`（資料夾權限）：把 `demo/` 複製到別處再跑，或從終端機啟動。
- 觀眾是色塊，不是人形。小跑只是左右腳交替；跳躍沒有助跑和落地的細節。合成的音樂像電子琴的示範曲。
