# 每一條檢查規則

這一頁是 `body3d/checks.json` 的內容，由 `python body3d/ease.py > docs/Checks.md` 產生；要改門檻改那個檔，再重新產生這一頁。
白話的說明和圖在[技術報告第 12 篇](https://wangchengyeh.github.io/Avatar/papers/12-every-check.html)。

- 實際用的門檻 = 門檻 × 這一條的倍數 × 整體係數。
- 整體係數（`ease`）現在是 `[4, 2, 1]`。1 是原來的門檻；2 是每一條放寬兩倍；寫成階梯時，一級全過就換下一級。
- 「至少」的規則（重合、覆蓋）放寬的是可以少掉的那一段：0.95 在係數 2 時是 0.90。
- 共 155 條。「是或不是」的檢查（少了哪一張、背景不是白的、人物碰到邊緣）沒有門檻，不在這裡。

## 畫照片時（7 段）（24 條）

| 名字 | 在量什麼 | 門檻 | 單位 | 倍數 |
| --- | --- | --- | --- | --- |
| `stage.FRONT_ARM_FAIL` | 正面照手臂有沒有水平（畫照片 1.1） | 25 | mm | 1 |
| `stage.FRONT_CENTRE_FAIL` | 正面照上下、左右置中（畫照片 1.1） | 25 | mm | 1 |
| `stage.FRONT_SHAPE_FAIL` | 正面照脖子以下的外形，對模型（平均）（畫照片 1.1） | 8 | mm | 1 |
| `stage.POSE_FAIL` | 正面照兩條腿站的位置，對模型（畫照片 1.1） | 10 | mm | 1 |
| `stage.BAND_FAIL` | 外形最差的部位（小腿、大腿、臀、腰、胸），對模型（畫照片 1.1、1.3） | 12 | mm | 1 |
| `stage.HAIR_FAIL` | 頭和頭髮的外形，對戴著頭髮的模型（模型有選髮型時才量）（畫照片 1.1、1.3、1.4） | 10 | mm | 1 |
| `stage.ARM_ROW_FAIL` | 手臂上緣、下緣的高度，對正面照（畫照片 1.2–1.4） | 10 | mm | 1 |
| `stage.ROW_FAIL` | 水平照的頭頂、腳底高度，對正面照（畫照片 1.2–1.4） | 12 | mm | 1 |
| `stage.SPAN_FAIL` | 指尖到指尖的寬度，對正面照（畫照片 1.2–1.4） | 8 | % | 1 |
| `stage.FLIP_FAIL` | 背面、右側面的輪廓，對對面那張左右翻轉（不重疊的部分）（畫照片 1.2、1.3） | 10 | % | 1 |
| `stage.STANCE_FAIL` | 左側面肩膀以下的外形，對模型的側面（平均）（畫照片 1.3） | 8 | mm | 1 |
| `stage.DIAG_CENTRE_FAIL` | 斜角照人物左右的位置，對模型從那個角度看（畫照片 1.4） | 15 | mm | 1 |
| `stage.HEAD_MIRROR_FAIL` | 右後、右前斜角照的頭（含頭髮、髮髻），對正對面那張的頭左右翻轉（不重疊的部分）（畫照片 1.4） | 8 | % | 1 |
| `stage.TOP_ARM_FAIL` | 俯視裡手臂在身體前後的位置，對模型（畫照片 1.6） | 15 | mm | 1 |
| `stage.TOP_OUT_FAIL` | 俯視畫到模型的輪廓外面的部分（模型從正上方看）（畫照片 1.6） | 4 | % | 1 |
| `stage.TOP_SPAN_FAIL` | 俯視的寬度，對正面照（畫照片 1.6） | 3 | % | 1 |
| `stage.TILT_CENTRE_FAIL` | 俯角仰角照左右置中，對模型從那台相機看的樣子（畫照片 1.7） | 12 | mm | 1 |
| `stage.TILT_OUT_FAIL` | 俯角仰角照畫到模型的輪廓外面的部分（畫照片 1.7） | 3 | % | 1 |
| `stage.TILT_ROW_FAIL` | 俯角仰角照頭頂、最低點的高度，對模型（畫照片 1.7） | 25 | mm | 1 |
| `stage.TILT_SPAN_FAIL` | 俯角仰角照的寬度，對模型（畫照片 1.7） | 3 | % | 1 |
| `stage.FACE_FAIL` | 臉部一致性：不合格（第 1 關） | 9 | 比例 | 1 |
| `stage.WIDTH_FAIL` | 相機距離：不合格（水平、俯視）（第 1 關） | 5 | 比例 | 1 |
| `stage.HEAD_AIM_FAIL` | 頭部相機對準點：不合格（第 2 關） | 10 | m | 1 |
| `stage.HEAD_FAIL` | 頭部分區差異：不合格（第 4 關） | 5 | 比例 | 1 |

## 第 1 關　照片檢查（88 條）

| 名字 | 在量什麼 | 門檻 | 單位 | 倍數 |
| --- | --- | --- | --- | --- |
| `gate1.ABS_AIM_FAIL` | 上下對準：不合格 | 0.03 | m | 1 |
| `gate1.ABS_AIM_PASS` | 人物上下置中：通過 | 0.015 | m | 1 |
| `gate1.AIMROW_FAIL` | 對準高度：不合格 | 0.025 | m | 1 |
| `gate1.AIMROW_PASS` | 相機對準的高度，同一環每張一樣：通過 | 0.01 | m | 1 |
| `gate1.ANGLE_FAIL` | 水平斜角照的角度誤差：不合格 | 5 | 度 | 1 |
| `gate1.ANGLE_PASS` | 水平斜角照的角度誤差：通過 | 3 | 度 | 1 |
| `gate1.ANGLE_RING_FAIL` | 俯角仰角環的角度誤差：不合格 | 7 | 度 | 1 |
| `gate1.ANGLE_RING_PASS` | 俯角仰角環的角度誤差：通過 | 5 | 度 | 1 |
| `gate1.ANKLE_FAIL` | 相差 180° 的兩張腳踝寬度差：不合格 | 0.05 | 比例 | 1 |
| `gate1.ARM_CUT_FAIL` | 斜角照切手臂：不合格 | 0.45 | 比例 | 1 |
| `gate1.ARM_CUT_PASS` | 斜角照切掉外殼手臂的比例（沒有俯視照時）：通過 | 0.4 | 比例 | 1 |
| `gate1.ARM_MISS_FAIL` | 斜角照手臂：不合格 | 0.4 | 比例 | 1 |
| `gate1.ARM_MISS_PASS` | 重建的手臂在這張照片沒畫到的比例：通過 | 0.3 | 比例 | 1 |
| `gate1.BALANCE_FAIL` | 一張照片整張比正面照亮或暗多少：超過就不調、退回重畫 | 25 | 亮度（滿分 255） | 1 |
| `gate1.BLUE_PASS` | 人物超出水平照雕出的形狀（藍色）：通過 | 0.01 | 比例 | 1 |
| `gate1.BLUE_SIDE_PASS` | 側面照的剪影藍色：通過 | 0.035 | 比例 | 1 |
| `gate1.BLUE_SIDE_WARN` | 側面照的剪影藍色：超過不合格 | 0.045 | 比例 | 1 |
| `gate1.BLUE_TILTED_WARN` | 俯角仰角照的剪影藍色：超過不合格 | 0.025 | 比例 | 1 |
| `gate1.BLUE_WARN` | 剪影藍色：超過不合格（水平照） | 0.02 | 比例 | 1 |
| `gate1.BUILD_FAIL` | 身材比例：不合格 | 0.05 | 比例 | 1 |
| `gate1.BUILD_PASS` | 正面和背面的寬度、左右側面的厚度差：通過 | 0.03 | 比例 | 1 |
| `gate1.CENTRE_FAIL` | 置中：不合格（水平環） | 0.01 | m | 1 |
| `gate1.CENTRE_PASS` | 一對照片的旋轉軸離畫面中央：通過 | 0.005 | m | 1 |
| `gate1.CENTRE_TILTED_FAIL` | 置中：俯角仰角環不合格 | 0.012 | m | 1 |
| `gate1.EAR_FAIL` | 耳朵位置：不合格 | 0.005 | m | 1 |
| `gate1.EAR_PASS` | 耳朵位置，放大圖對全身照：通過 | 0.003 | m | 1 |
| `gate1.EDGE_FAIL` | 輪廓清晰度：不合格 | 8 | px | 1 |
| `gate1.EDGE_PASS` | 人物邊緣的過渡寬度：通過 | 4.5 | px | 1 |
| `gate1.EXPOSURE_WARN` | 膚色亮度和水平照差多少：提醒 | 0.07 | 比例 | 1 |
| `gate1.FACEPOS_FAIL` | 放大圖臉部位置：不合格 | 6 | mm | 1 |
| `gate1.FACEPOS_PASS` | 放大圖的臉放回全身照的位置差：通過 | 3 | mm | 1 |
| `gate1.FACE_FAIL` | 臉部一致性：不合格 | 0.07 | 比例 | 1 |
| `gate1.FACE_PASS` | 五官比例、髮高比和正面差多少：通過 | 0.045 | 比例 | 1 |
| `gate1.FEET_GAP_DIAG_FAIL` | 斜角的一對照片腳間距差：不合格 | 0.015 | 身高的比例 | 1 |
| `gate1.FEET_GAP_FAIL` | 腳間距（正面對背面）：不合格 | 0.025 | 身高的比例 | 1 |
| `gate1.FEET_GAP_PASS` | 正面和背面的腳間距差：通過 | 0.012 | 身高的比例 | 1 |
| `gate1.FILL_FAIL` | 構圖佔比：不合格 | 0.08 | 比例 | 1 |
| `gate1.FILL_PASS` | 構圖佔比和規格差多少：通過 | 0.02 | 比例 | 1 |
| `gate1.FOOT_CUT_WARN` | 這張削掉別張的腳：提醒 | 0.02 | 比例 | 1 |
| `gate1.FOOT_OUT_WARN` | 這張的腳超出參考位置：提醒 | 0.04 | 比例 | 1 |
| `gate1.HANDS_FAIL` | 左右手對稱：不合格 | 0.03 | 身高的比例 | 1 |
| `gate1.HANDS_PASS` | 左右手的高度差：通過 | 0.015 | 身高的比例 | 1 |
| `gate1.HEAD_LUMA_PASS` | 頭部放大圖和全身照的頭亮度差：通過（超過只提醒） | 3 | 亮度（滿分 255） | 1 |
| `gate1.HEAD_SIZE_FAIL` | 頭部放大圖大小一致：不合格 | 0.03 | 比例 | 1 |
| `gate1.HEAD_SIZE_PASS` | 各張頭部放大圖的頭高度差：通過 | 0.015 | 比例 | 1 |
| `gate1.HEIGHT_FAIL` | 人物高度：不合格 | 0.02 | 比例 | 1 |
| `gate1.HEIGHT_PASS` | 各張人物高度的差異：通過 | 0.01 | 比例 | 1 |
| `gate1.HULL_COVER_FAIL` | 外殼覆蓋：低於這個不合格 | 至少 0.95 | 比例，至少 | 1 |
| `gate1.HULL_COVER_PASS` | 24 張一起雕的外殼蓋住每張水平照的比例：通過 | 至少 0.97 | 比例，至少 | 1 |
| `gate1.HULL_CUT_FAIL` | 外殼切割：不合格 | 0.045 | 比例 | 1 |
| `gate1.HULL_CUT_PASS` | 一張俯角仰角照切掉身體的比例：通過 | 0.03 | 比例 | 1 |
| `gate1.LIGHT_TURN_WARN` | 光線跟著相機轉（相鄰水平照共同表面的亮度差裡，整圈都一樣的那一部分）：提醒 | 6 | 亮度（滿分 255） | 1 |
| `gate1.MIRROR_BAND` | 鏡像重合比通過線低多少以內只提醒，再低不合格 | 0.05 | 比例 | 1 |
| `gate1.MIRROR_PASS` | 對面的兩張輪廓鏡像重合：通過 | 至少 0.95 | 比例，至少 | 1 |
| `gate1.MIRROR_SYM_PASS` | 左右對稱的兩張輪廓重合：通過 | 至少 0.85 | 比例，至少 | 1 |
| `gate1.PERSP_PASS` | 透視：指尖中點偏向近手，通過 | 0.02 | 比例 | 1 |
| `gate1.PERSP_WARN` | 透視：超過提醒 | 0.04 | 比例 | 1 |
| `gate1.PROFILE_MIRROR_FAIL` | 頭部放大圖鏡像：低於這個不合格 | 至少 0.92 | 比例，至少 | 1 |
| `gate1.PROFILE_MIRROR_PASS` | 相對的兩張頭部放大圖鏡像重合：通過 | 至少 0.95 | 比例，至少 | 1 |
| `gate1.RATIO_HAND_WARN` | 俯角仰角的手寬比和水平照差多少：提醒 | 0.06 | 比例 | 1 |
| `gate1.RATIO_HEAD_WARN` | 俯角仰角的頭寬比差多少：提醒 | 0.12 | 比例 | 1 |
| `gate1.RING_SIZE_FAIL` | 各環大小一致：不合格 | 0.08 | 比例 | 1 |
| `gate1.RING_SIZE_PASS` | 俯角、仰角環相差 180° 的兩張人物高度差：通過 | 0.06 | 比例 | 1 |
| `gate1.ROWS_FAIL` | 頭頂 / 腳底位置：不合格 | 0.02 | 圖高的比例 | 1 |
| `gate1.ROWS_PASS` | 各張頭頂、腳底位置的差異：通過 | 0.01 | 圖高的比例 | 1 |
| `gate1.SHADE_WARN` | 畫面左右的亮度差：提醒 | 0.06 | 比例 | 1 |
| `gate1.SHADOW_FAIL` | 腳邊的地面陰影佔底部區域：不合格 | 0.01 | 比例 | 1 |
| `gate1.SIDE_LEGS_FAIL` | 側面小腿寬超過單腿寬多少倍（兩腿要重疊）：超過不合格 | 0.4 | 倍 | 1 |
| `gate1.SIDE_SPAN_FAIL` | 側面照雙手展開的寬度比（真正的側面很窄）：超過不合格 | 0.4 | 比例 | 1 |
| `gate1.SPECK_FAIL` | 灰白雜點：不合格 | 0.02 | 比例 | 1 |
| `gate1.SPECK_WARN` | 身體邊緣的灰白雜點佔人物：提醒 | 0.008 | 比例 | 1 |
| `gate1.SURF_MED_FAIL` | 表面亮度：不合格 | 6 | 亮度（滿分 255） | 1 |
| `gate1.SURF_MED_PASS` | 同一表面在兩張照片的亮度差（中位數）：通過 | 3 | 亮度（滿分 255） | 1 |
| `gate1.SURF_P90_PASS` | 同一表面亮度差的第 90 百分位：通過 | 18 | 亮度（滿分 255） | 1 |
| `gate1.TILT_FAIL` | 俯仰角：不合格 | 4 | 度 | 1 |
| `gate1.TILT_HEIGHT_FAIL` | 俯仰角：人物高度和應有的高度差到這麼多才判不合格（差得少量不出俯仰角） | 0.015 | 比例 | 1 |
| `gate1.TILT_PASS` | 俯仰角誤差：通過 | 2 | 度 | 1 |
| `gate1.TOP_COVER_FAIL` | 俯視與主環一致性：低於這個不合格 | 至少 0.98 | 比例，至少 | 1 |
| `gate1.TOP_COVER_PASS` | 俯視的身體中段落在水平照雕出的形狀裡：通過 | 至少 0.99 | 比例，至少 | 1 |
| `gate1.WIDTH_FAIL` | 相機距離：不合格（水平、俯視） | 0.02 | 比例 | 1 |
| `gate1.WIDTH_PASS` | 相機距離：人物寬度和水平照差多少，通過 | 0.01 | 比例 | 1 |
| `gate1.WIDTH_TILTED_FAIL` | 相機距離：俯角仰角照不合格 | 0.02 | 比例 | 1 |
| `gate1.YAW_FAIL` | 頭部朝向：不合格 | 12 | 度 | 1.25 |
| `gate1.YAW_PAIR_FAIL` | 放大圖對全身朝向：不合格 | 8 | 度 | 1 |
| `gate1.YAW_PAIR_PASS` | 放大圖和全身照的臉朝向差：通過 | 4 | 度 | 1 |
| `gate1.YAW_PASS` | 臉朝的方向對檔名的角度：通過 | 8 | 度 | 1.25 |
| `gate1.ZOOM_FAIL` | 放大倍率：不合格 | 0.03 | 比例 | 1 |
| `gate1.ZOOM_PASS` | 頭部放大圖的倍率差多少：通過 | 0.02 | 比例 | 1 |

## 第 2 關　烘焙前檢查（11 條）

| 名字 | 在量什麼 | 門檻 | 單位 | 倍數 |
| --- | --- | --- | --- | --- |
| `gate2.ALIGNMENT_FAIL_FRACTION` | 全身照和放大圖的五官偏移：不合格 | 0.02 | 照片邊長的比例 | 1 |
| `gate2.BODY_HEAD_LUMA_PASS` | 全身照和放大圖頭部亮度差的第 90 百分位：通過 | 35 | 亮度（滿分 255） | 1 |
| `gate2.DIMENSION_FAIL_FRACTION` | 五官尺寸差：不合格 | 0.08 | 比例 | 1 |
| `gate2.DIMENSION_FAIL_MIN_PX` | 五官尺寸差至少多少才算 | 5 | px | 1 |
| `gate2.FLOOR_FAIL` | 網格落地：不合格 | 0.03 | m | 1 |
| `gate2.FLOOR_PASS` | 網格最低點離地面：通過 | 0.015 | m | 1 |
| `gate2.HEAD_AIM_FAIL` | 頭部相機對準點：不合格 | 0.005 | m | 1 |
| `gate2.HEAD_AIM_PASS` | 頭部相機對準旋轉軸：通過 | 0.003 | m | 1 |
| `gate2.HEAD_PAIR_FAIL` | 相鄰放大圖：不合格 | 8 | 亮度（滿分 255） | 1.25 |
| `gate2.HEAD_PAIR_PASS` | 相鄰兩張放大圖同一塊皮膚的亮度差：通過 | 6 | 亮度（滿分 255） | 1 |
| `gate2.PROJECTED_LUMA_PASS` | 左右臉頰亮度差的第 90 百分位：通過 | 20 | 亮度（滿分 255） | 1 |

## 第 4 關　最終驗收（28 條）

| 名字 | 在量什麼 | 門檻 | 單位 | 倍數 |
| --- | --- | --- | --- | --- |
| `gate4.ACCEPT_FAIL` | 成品輪廓：不合格 | 0.1 | 比例 | 1 |
| `gate4.ACCEPT_PASS` | 成品輪廓對 24 張全身照，平均不一致：通過 | 0.08 | 比例 | 1 |
| `gate4.ARM_SIDE_FAIL` | 手放下來的手臂外側比同一段的前面後面亮或暗：超過判 FAIL | 25 | ／255 | 1 |
| `gate4.ARM_SIDE_PASS` | 手放下來的手臂外側（T 字站姿朝上那一面）比同一段的前面後面亮或暗：通過 | 15 | ／255 | 1 |
| `gate4.ARM_UNDER_WARN` | 手臂下面比同一段的前面後面亮或暗：提醒 | 35 | ／255 | 1 |
| `gate4.BRIGHT_AREA_WARN` | 成品比照片亮或暗超過 25／255 的面積：提醒 | 0.3 | 比例 | 1 |
| `gate4.BRIGHT_OFF_WARN` | 成品整個人物比照片亮或暗：提醒 | 12 | ／255 | 1 |
| `gate4.GARMENT_FAIL` | 衣服的邊界：不合格 | 12 | mm | 1 |
| `gate4.GARMENT_PASS` | 衣服的邊界離照片裡的邊界：通過 | 8 | mm | 1 |
| `gate4.HEAD_FAIL` | 頭部分區差異：不合格 | 0.09 | 比例 | 1 |
| `gate4.HEAD_PASS` | 頭部放大圖的頭對不上的面積：通過 | 0.06 | 比例 | 1 |
| `gate4.HEM_STEP_FAIL` | 褲腳的邊繞腿一圈最高和最低差多少：超過判 FAIL | 2 | 公分 | 1 |
| `gate4.HEM_STEP_PASS` | 褲腳的邊繞腿一圈最高和最低差多少：通過 | 1 | 公分 | 1 |
| `gate4.INNER_LEG_FAIL` | 大腿內側的亮度超出同一段腿其他地方的範圍多少：超過判 FAIL | 20 | ／255 | 1 |
| `gate4.INNER_LEG_PASS` | 大腿內側的亮度超出同一段腿其他地方的範圍多少：通過 | 12 | ／255 | 1 |
| `gate4.LEVEL_FAIL` | 水平照分區差異：不合格 | 0.025 | 比例 | 1 |
| `gate4.LEVEL_PASS` | 水平照每一區對不上的面積佔人物：通過 | 0.015 | 比例 | 1 |
| `gate4.LINE_FAIL` | 側臉的線：不合格 | 7 | mm | 1 |
| `gate4.LINE_PASS` | 側臉的線：通過 | 4.5 | mm | 1 |
| `gate4.PLACE_FAIL` | 五官位置：不合格 | 9 | mm | 1 |
| `gate4.PLACE_PASS` | 眼、眉、鼻、嘴的位置：通過 | 6 | mm | 1 |
| `gate4.POSE_TEAR_FAIL` | 擺瑜伽姿勢時三角形的邊最多被拉長多少：超過判 FAIL（破圖） | 15 | 公分 | 1 |
| `gate4.POSE_TEAR_PASS` | 擺瑜伽姿勢時三角形的邊最多被拉長多少：通過 | 10 | 公分 | 1 |
| `gate4.SHAPE_FAIL` | 五官形狀：不合格 | 3.5 | mm | 1 |
| `gate4.SHAPE_PASS` | 眼、眉、鼻、嘴的形狀：通過 | 2.2 | mm | 1 |
| `gate4.TILT_FAIL` | 俯角仰角分區差異：不合格 | 0.045 | 比例 | 1 |
| `gate4.TILT_PASS` | 俯角仰角照每一區對不上的面積：通過 | 0.03 | 比例 | 1 |
| `gate4.VIEW_WARN` | 單張輪廓不一致：提醒 | 0.12 | 比例 | 1 |

