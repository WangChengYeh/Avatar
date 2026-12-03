# 模型的頭髮和衣服：來源與授權

這個資料夾裡的頭髮和衣服是 MakeHuman 社群的素材（<https://static.makehumancommunity.org/assets/assetpacks.html>），只放了貼合用的 `.mhclo` 和網格 `.obj`，沒有放貼圖。每一款的作者和授權也寫在它自己的 `asset.build`。

| 種類 | 名稱 | 作者 | 授權 | 來自哪一包 |
| --- | --- | --- | --- | --- |
| 頭髮 | `rehmanpolanski_hair_bun_brown` | Rehman Polanski | 素材包頁面列為 CC0；檔案開頭寫的是 AGPL3（見下） | Hair 01 |
| 上衣 | `punkduck_sport_bra` | punkduck | CC BY 3.0 | Underwear 02 |
| 下身 | `elvs_disco_pants_skinny` | Elvaerwyn | CC-BY | Pants 02 |

- CC BY 的兩款：使用時要標示作者（就是這張表）。
- 頭髮那一款：官方的素材包頁面把 Hair 01 整包列為 CC0，但它的 `.mhclo` 檔頭寫 `AGPL3 (see also http://www.makehuman.org/doc/node/external_tools_license.html)`，兩邊不一致。2026-12-03 已告訴人；要換成授權沒有疑問的款式時，用 `python body3d/model_wear.py hair <名稱> <素材資料夾>` 換。
- 加一款新的：`python body3d/model_wear.py <hair|top|bottom> <名稱> <這台機器 MakeHuman 擴充的素材資料夾>`，再把它加進這張表。
