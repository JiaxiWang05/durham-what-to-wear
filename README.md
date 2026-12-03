# durham-what-to-wear

根据杜伦 (Durham, UK) 当天天气，从自己的衣服库里推荐穿搭，并把衣服拼在一起预览。页面右上角可切换 English / 中文。

Outfit picks from your own wardrobe for today's weather in Durham, UK, with a flat-lay preview. Toggle English / 中文 at the top right.

- 打开 / Open: https://jiaxiwang05.github.io/durham-what-to-wear/
- 天气来自 [Open-Meteo](https://open-meteo.com/)（免费，无需 key），按白天 08–20 点体感温度和降水概率推荐
- **日系甜妹**：一套 Claude 设计的搭配（looks.json，带发型/袜子小技巧，缺的单品显示为「想添置」），一套随机创意叠穿，交替出现
- **创意叠穿**：随机挑一个配色思路（同色系 / 奶油白一身 / 灰色系 / 一件亮色 + 白灰）和一个叠穿结构（衬衫穿在吊带或无袖裙里面、毛衣套在连衣裙外面、衬衫领子翻出毛衣、三层叠穿等），不选运动款
- **室内有暖气**：打开后里面按 21°C 穿，外套仍按外面天气，提示出门穿哪件
- **日常 / Go out**：原来的天气推荐；Go out 只选可爱款，按室内 15–22°C 搭配
- 推荐里会提示出门要穿的外套；点「换一套」会避开前 3 套里出现过的衣服
- **场合输入**：例如「约会 室内20度」「去健身房」「面试」「圣诞市场 户外」「在家」「日系」
- **待洗 / 轮换 / 不喜欢这套**：记录只存在当前浏览器
- **萌妹衣橱还缺什么**：looks.json 里的 wishlist

## clothes.json

照片放 `photos/`，在 `clothes.json` 里登记：

```json
{"name": "米色小狗卫衣", "name_en": "Beige dog sweatshirt", "cat": "top", "warmth": 3,
 "waterproof": false, "styles": ["cute", "casual"], "file": "dog-sweatshirt.jpg"}
```

- `cat`：outer 外套 / top 上衣 / dress 连衣裙 / bottom 下装 / legs 袜子打底 / shoes 鞋 / acc 配饰(帽/围巾/手套)
- `warmth`：1 很薄 … 5 很厚
- `styles`：cute 可爱 / sport 运动 / formal 正式 / casual 日常，用于 Go out 和场合输入
- `pattern`（可选）：true 表示格子/条纹/印花，上衣和下装最多一件有花纹
- `layer`（可选）：`mid` 可以穿在羽绒服里面
- `kind`：配饰写 hat / scarf / gloves；T 恤写 `tee`，所有 T 恤都可以穿在卫衣里面
- 网页里临时上传的照片只存在当前浏览器（IndexedDB），不会进仓库
- `styles` 里的 `sweet` 表示日系甜美，用于甜妹模式
- `lay`（可选）：`under` 可以穿在里面（衬衫/薄长袖）、`over` 吊带背心叠在衬衫外、`overdress` 无袖裙里面可以加衬衫、`knit` 毛衣可以套在衬衫或连衣裙外面
- `key`：还没有照片的衣服用 key 标识，先显示为色块；有照片后加 `file`
- `looks.json`：Claude 设计的搭配（`items` 写 file 或 key，`role: under` 表示穿在里面）和想添置清单
- `weather.py`：命令行查看杜伦天气
