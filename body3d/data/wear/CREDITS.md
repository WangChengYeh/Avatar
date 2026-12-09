# 模型的頭髮和衣服：來源與授權

這個資料夾裡的頭髮和衣服是 MakeHuman 社群的素材（<https://static.makehumancommunity.org/assets/assetpacks.html>），只放了貼合用的 `.mhclo` 和網格 `.obj`，沒有放貼圖。每一款的作者和授權也寫在它自己的 `asset.build`。

| 種類 | 名稱 | 作者 | 授權 | 來自哪一包 |
| --- | --- | --- | --- | --- |
| 頭髮 | `rehmanpolanski_hair_bun_brown` | Rehman Polanski | AGPL3（檔案開頭寫的；素材包頁面列為 CC0，見下） | Hair 01 |
| 上衣 | `punkduck_sport_bra` | punkduck | CC BY 3.0 | Underwear 02 |
| 下身 | `elvs_disco_pants_skinny`（現在沒有人物穿；留著是因為 `tests/test_model_wear.py` 用它當「不貼身的衣服」來測） | Elvaerwyn | CC-BY | Pants 02 |
| 下身 | `yoga_leggings` | 這個專案（從 MakeHuman 的身體網格做的） | CC0 | 不是素材包：`python body3d/model_wear.py --tight bottom yoga_leggings 0.086 0.610`（褲腳和褲頭的高度照 Gemini `avatar_001` 放行的正面照量的） |
| 睫毛 | `eyelashes01` | MakeHuman（Data Collection AB、Joel Palmius、Jonas Hauquier） | CC0 | MakeHuman system assets（有貼圖） |
| 眉毛 | `eyebrow001` | 同上 | CC0 | MakeHuman system assets（只有貼圖） |

- CC BY 的兩款：使用時要標示作者（就是這張表）。
- 頭髮那一款：官方的素材包頁面把 Hair 01 整包列為 CC0，但它的 `.mhclo` 檔頭寫 `AGPL3 (see also http://www.makehuman.org/doc/node/external_tools_license.html)`，兩邊不一致。這裡照比較嚴的那一個（AGPL3）看待。人在 2026-12-03 看過，說：「AGPL ok」。
- 貼身的衣物（緊身褲）不用找素材：`python body3d/model_wear.py --tight <種類> <名稱> <下緣> <上緣>`（兩個數字是離地的高度佔身高的比例）直接取模型那一段的皮膚表面、往外 3 mm。
- 加一款新的：`python body3d/model_wear.py <hair|top|bottom> <名稱> <這台機器 MakeHuman 擴充的素材資料夾>`，再把它加進這張表。

- `hair/two_buns`：從 `rehmanpolanski_hair_bun_brown` 改的（AGPL3），`model_wear.py --two-buns`。
- `top/bodysuit_short_sleeve`、`bottom/tights`：從 MakeHuman 身體做的（CC0），`model_wear.py --tight`。
