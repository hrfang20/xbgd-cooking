# 星布谷地 · 食材图鉴与料理浏览器（Starbound Codex）

一个以 **Python + PySide6（Qt 6）** 构建的 Windows 桌面图鉴。左侧可在「材料」与「料理」两个入口之间切换：材料侧把《料理食材分类｜木木｜星布谷地攻略》中的 482 条食材，按“基础材料 → 子变种”聚合为 **266 张可展开材料卡**；料理侧从本地菜谱工作簿整理出 **156 道菜谱、411 个原料槽位**，支持分类 × 类型交叉筛选与展开查看完整配方。界面与数据均使用 Bilibili Wiki 对齐后的官方简体名称。

![主界面（材料 · 浅色）](docs/screenshots/main-light.png)

![料理图鉴（浅色）](docs/screenshots/dishes-light.png)

## 功能

- **「材料」/「料理」双入口**：左侧顶部两个大号入口沿用暖色卡片视觉；切换时自动收起底部详情、隐藏悬停浮层并清空旧搜索，不留下浮层或布局残影。材料入口保留完整的 14 类父子/交集分类与「商店 / 特殊」，料理入口使用独立的菜谱分类导航。
- **数量记录与自动持久化**：选中子变种后，右侧详情栏可直接输入 `0 ~ 999999` 的持有数量；按 `×`、切换子变种、切换分类/筛选、切换入口或关闭窗口时都会自动保存，下次启动按子变种恢复。有数量的子变种显示 `×N`，材料卡折叠时显示「持有 N」；数据只写入当前用户目录，不碰安装目录或 `_MEIPASS`。
- **266 张基础材料卡**：番茄、土豆、卷心菜、菠萝、黄瓜、草莓、蓝莓、水稻等变种家族聚合为一张卡；鱼类、海鲜、野果、菇类每项一张卡。
- **15 个来源分类**：水果、水果/鲜花、鲜花、蔬菜、谷物、菇类、鱼、淡水鱼、海鱼、海鲜、虾、蟹、龙虾、贝类、海胆；另有“商店/特殊”。
- **父子与交集分类**：`鱼` 包含 `淡水鱼`/`海鱼`，`海鲜` 包含 `虾`/`蟹`/`龙虾`/`贝类`/`海胆`，`水果/鲜花` 为交集分类。
- **全量简体化**：界面、分类、材料名、子变种、属性标签均为简体；`data/official_names.json` 保留源名称映射。
- **简繁双向检索**：`菠萝`/`凤梨`/`鳳梨`、`土豆`/`马铃薯`、`卷心菜`/`高丽菜`、`孤挺花`/`朱顶红`、`松叶牡丹`/`大花马齿苋` 都能命中；原繁体名称保存在 `aliases`/`source_names`/`search_text` 中。
- **筛选**：品质（普通、紫色稀有、金色特等）、颜色（红/黄/绿/蓝）、获取方式（商店购买/来源未标注）。
- **悬停属性浮层**：未展开卡显示种类、颜色/品质范围、获取与菜谱槽位；展开后悬停子变种显示该变种自身的品质、颜色、标签与可匹配槽位。
- **就地展开 + 动画 FlowLayout**：点击主卡后在当前网格展开子变种，右侧放不下的卡片平滑换行；再次点击主卡标题收起。点击子变种只选中并显示底部详情，不会收起整组。
- **异步图标加载**：`QThreadPool` 解码 PNG/WebP，QImage 缓存，主线程不阻塞。
- **高 DPI**：Qt 6 `PassThrough` 策略，支持 125%/150% 缩放。
- **无图材料占位**：肉、蛋、奶、蕈菜、16 条无图鱼和百日草使用本地 SVG 占位图。

### 料理图鉴

- **156 道菜谱全量收录**：从 `星布谷地菜谱整理.xlsx` 的 156 条数据行生成 `data/recipes.json`，保留 `简单菜谱`、`招牌菜谱`、`宴客菜谱`、`秘制菜谱`、`奇迹盛宴`、`生日菜谱`、`神秘菜谱` 七类，以及 `普通 / 稀有 / 珍贵` 三档品质。
- **分类 × 类型自由交叉**：7 类菜谱与 9 种菜品类型（主食、炖菜、炒菜、烧烤、炸物、汤羹、甜点、饮品、神秘菜肴）可任意组合，按钮上的数量随另一维筛选实时更新；另有品质、厨具筛选，以及菜名/原料/类型/厨具搜索。
- **原料槽位不丢信息**：`原料1`~`原料4` 逐个保留槽位、原料名与品质/颜色要求；紫色要求用紫色描边标记、金色特等用金色标记，其余颜色要求按实际颜色标记。具体食材优先复用 `assets/ingredients/` 本地图标，`蔬菜 / 鱼类 / 谷物 / 鲜花` 等泛类使用 `assets/placeholders/` 占位图。
- **特殊菜谱显式保留**：`配方不明`、`任意蔬菜/任意肉类/任意鱼类`、`素食 / 荤菜`、`奇迹盛宴` 等 20 道特殊菜谱不会因为没有普通原料而被过滤；卡片会显示说明性备注，而不是静默丢弃。
- **小卡与展开大卡**：折叠卡为「类型图标 + 菜名」，品质通过边框/色带/角标表达；悬停浮层显示菜名、品质、菜谱分类、菜品类型、厨具、力气与原料摘要；点击后在大卡中展开 4 列槽位，其他卡片平滑重排，再次点击标题或收起按钮还原。
- **统一手绘 SVG**：9 个菜品类型图标与煮锅、烤箱、榨汁机、通用 4 个厨具图标均为本地暖色扁平 SVG，明暗主题各自适配。未来把 `assets/dishes/<菜名>.png`（或 `recipe_<行号>.png`）放入目录并重建数据，卡片会优先使用专属菜图，无需改 UI 代码。

### 展开与子变种

![展开番茄](docs/screenshots/expanded-light.png)

### 悬停摘要与子变种精确属性

| 未展开卡片摘要 | 子变种精确属性 |
| --- | --- |
| ![悬停摘要](docs/screenshots/hover-summary-light.png) | ![悬停子变种](docs/screenshots/hover-variant-light.png) |

### 选中详情与暗色主题

| 子变种选中 | 暗色主题 |
| --- | --- |
| ![选中详情](docs/screenshots/selected-variant-light.png) | ![暗色](docs/screenshots/main-dark.png) |

### 数量自动保存

选中任意子变种后，详情栏右侧的整数输入框会载入该子变种的已存数量（默认 `0`）。输入支持键盘直接编辑，点击输入框会全选，范围限制为 `0 ~ 999999`。修改后无需再按保存：

- 点击 `×` 收起详情栏；
- 点子变种切换（先提交旧值，再载入新值）；
- 切换分类、筛选或「材料」/「料理」入口导致详情栏隐藏；
- 关闭主窗口。

以上任一动作都会把数量写入 `%LOCALAPPDATA%\StarboundCodex\inventory.json`（原子替换，损坏时隔离旧文件而不是崩溃）。下次从源码或打包版启动时自动载入。测试可用 `STARBOUND_CODEX_INVENTORY` 指向临时 JSON 文件，避免污染真实记录。

## 快速开始

### 环境

- Windows 10/11
- Python 3.11+（本项目以 Python 3.13.17 验证）
- PySide6 6.12.1、zhconv 1.4.3

### 安装与运行

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt

# 从原始 HTML/JSON 重新聚合材料，并复制本地图标
python scripts/build_data.py

# 从菜谱工作簿重建 data/recipes.json 与报告
python scripts/build_recipes.py

# 启动桌面程序
python src/main.py
```

### 测试

```powershell
python -m pytest -q
python scripts/verify_data.py
```

当前结果：**55 passed**；数据检查 **PASS**。

测试覆盖：

- 基础材料聚合（番茄 9 变种、百香果、15 个花种、单形态材料）
- 15 个分类的父类/子类/交集映射
- 官方简体名称、别名保留、简体/繁体/别名双向检索
- UI 展示字段与可视控件无繁体残留
- 品质/颜色/获取筛选、属性解析、空图标占位
- `FlowLayout` 换行、无重叠、隐藏卡跳过
- 悬停浮层切换不残留旧内容
- offscreen UI 展开/收起、子变种选中不误收起、明暗主题切换
- **数量持久化**：输入框保存/重载、切换子变种、筛选隐藏详情、切换入口、关闭窗口、损坏文件隔离、数值范围钳制
- **材料/料理双入口**：入口切换、料理分类与类型交叉筛选、搜索/品质/厨具筛选、特殊菜谱保留
- **料理卡片**：悬停浮层内容、点击展开/再点收起、槽位要求与图标、展开后卡片不重叠

## 官方简体名称对照

完整对照与未匹配项见 [docs/OFFICIAL_NAMES.md](docs/OFFICIAL_NAMES.md)，机器可读映射见 [data/official_names.json](data/official_names.json)。

| 源网页/旧译名 | 官方简体 | 依据 |
| --- | --- | --- |
| 高麗菜 | 卷心菜 | 植物页 + 菜谱工作簿 |
| 馬鈴薯 | 土豆 | 植物页 + 菜谱工作簿 |
| 鳳梨 | 菠萝 | 植物页 + 菜谱工作簿 |
| 小黃瓜 | 黄瓜 | 植物页，不是“小黄瓜” |
| 酪梨 | 牛油果 | 植物页 |
| 稻米 | 水稻 | 植物页作物名为水稻；菜谱槽位仍用稻米 |
| 松葉牡丹 | 大花马齿苋 | 花卉图鉴品种页 |
| 孤挺花 | 朱顶红 | 花卉图鉴品种页 |
| 小理花 | 小丽花 | 花卉图鉴品种页 |
| 秀珍菇 | 平菇 | 植物页 |
| 竹筍 | 竹笋 | 菜谱工作簿 |

鱼类/海鲜部分采用 53 项手工术语映射，例如：`吳郭魚 → 罗非鱼`、`大肚魚 → 食蚊鱼`、`清潔蝦 → 医生虾`、`雞心蛤 → 心鸟蛤`、`高腰海膽 → 蓝礼服海胆`、`蝦蛄 → 皮皮虾`、`九孔 → 盘鲍`、`海鳳梨 → 海菠萝`。

### 未匹配项（25 项）

Wiki 三个目标页没有对应标题时，不猜测官方译名，保留简体回退名并记录在 `data/official_names.json`：

- 花卉：`橙百日草`、`白百日草`
- 菇类：`杏鲍菇`
- 鱼类：`黑鳍澳小鳉`、`奇力鱼`、`褐鳟`、`金线鱼`、`五色锦鲤`、`宝石镜鲤`、`白雾鲤`、`白草鱼`、`闪点鲳`、`宝石桃红巨鲳`、`黑雾巨鲳`、`鳡鱼`、`蓝刻齿雀鲷`、`宝石桃葵小丑鱼`、`黑雾小丑鱼`、`宝红钩吻鲑`、`桃鮨`、`宝石蓝星鮨`、`黑白雾鮨`、`环纹盖刺鱼`
- 海鲜：`蓝蟹`、`矶沙蚕`

另有 **69 个作物颜色/果王变种**未在植物页逐条列出，按“官方基础作物名 + 简体前缀”派生，例如 `夢粉果王高麗菜 → 梦粉果王卷心菜`。完整派生清单在 `data/official_names.json` 的 `derived_names`。

## 数据规模

| 指标 | 数量 |
| --- | ---: |
| 原始材料 | 482（网页 478 + 人工确认 4） |
| 基础材料卡 | 266 |
| 子变种 | 482 |
| 多子变种基础卡 | 32（17 作物 + 15 花种） |
| 单子变种卡 | 234 |
| 本地图标文件 | 459 |
| 使用占位图的基础卡 | 21（16 条无图鱼 + 百日草 + 肉/蛋/奶/蕈菜） |
| Wiki 未匹配 | 25 |
| 手工术语映射 | 53 |
| 派生作物颜色名 | 69 |

分类数量：

```text
全部 266
水果 11 | 水果/鲜花 26 | 鲜花 15 | 蔬菜 9 | 谷物 3 | 菇类 4
鱼 141（淡水鱼 66 / 海鱼 59；另 16 条无子类标注）
海鲜 79（虾 16 / 蟹 24 / 龙虾 14 / 贝类 12 / 海胆 5）
商店 / 特殊 4
```

料理数量：

| 指标 | 数量 |
| --- | ---: |
| 菜谱总数 | 156 |
| 原料槽位 | 411 |
| 特殊菜谱 | 20（`配方不明`、`任意*`、`奇迹盛宴`、神秘菜谱等） |
| 菜谱分类 | 7 |
| 菜品类型 | 9 |
| 厨具 | 4 |
| 料理品质 | 3（普通 / 稀有 / 珍贵） |

```text
菜谱分类  简单菜谱 53 | 招牌菜谱 43 | 宴客菜谱 31 | 秘制菜谱 15
          奇迹盛宴 8 | 生日菜谱 3 | 神秘菜谱 3
菜品类型  主食 37 | 炖菜 15 | 炒菜 10 | 烧烤 15 | 炸物 7
          汤羹 14 | 甜点 27 | 饮品 28 | 神秘菜肴 3
品质      普通 58 | 稀有 61 | 珍贵 37
厨具      煮锅 79 | 烤箱 45 | 榨汁机 24 | 通用 8
```

`data/recipes_report.json` 保存生成时间、交叉校验、警告与特殊菜谱清单；`filtered` 的 136 道菜谱对应 382 个可匹配原料槽位，另 20 道特殊菜谱单列保留，合计不丢失任何菜谱。

## 项目结构

```text
.
├─ README.md
├─ .github/workflows/tests.yml
├─ .gitignore
├─ pyproject.toml
├─ requirements.txt / requirements-dev.txt
├─ src/
│  ├─ main.py                    # 入口、High-DPI、--self-test、用户目录日志
│  ├─ app_paths.py               # 源码 / _MEIPASS / onedir 资源解析
│  ├─ data_loader.py             # 材料类型化模型、检索、筛选
│  ├─ recipe_loader.py           # 菜谱模型、分类/类型/品质/厨具筛选
│  ├─ inventory.py               # 数量记录、原子 JSON 持久化、损坏隔离
│  ├─ material_aggregator.py     # 聚合规则、官方简体分类
│  ├─ text_utils.py              # 简繁转换、别名、品质/颜色标签
│  ├─ theme.py                   # 明暗主题、材料/菜品品质色与 QSS
│  └─ ui/
│     ├─ flow_layout.py          # 动画 FlowLayout
│     ├─ material_card.py        # 材料卡、子变种、数量角标
│     ├─ dish_card.py            # 料理小卡与展开大卡
│     ├─ tooltip_popup.py        # 材料/菜谱悬停浮层
│     ├─ icon_loader.py / icon_view.py
│     ├─ category_nav.py         # 材料/料理双入口与菜谱分类
│     ├─ detail_bar.py           # 子变种详情与数量输入
│     └─ main_window.py
├─ scripts/
│  ├─ build_data.py              # 源 HTML/JSON + 官方名称映射 → materials.json
│  ├─ build_recipes.py           # XLSX → recipes.json + recipes_report.json
│  ├─ make_graphics.py           # 9 菜品类型 + 4 厨具 + 5 占位 SVG
│  ├─ verify_data.py
│  ├─ make_icons.py
│  ├─ build_exe.py               # PyInstaller + manifest 检查 + ACL 标准化
│  └─ fix_exe_permissions.ps1    # 独立 ACL/完整性修复脚本
├─ packaging/StarboundCodex.spec # asInvoker manifest + 菜谱资源
├─ tests/                        # 55 个测试
├─ data/
│  ├─ materials.json
│  ├─ recipes.json
│  ├─ recipes_report.json
│  ├─ build_report.json
│  └─ official_names.json
├─ assets/
│  ├─ ingredients/               # 459 个本地图标
│  ├─ dishes/                    # 9 个菜品类型 SVG（可放同名专属菜图）
│  ├─ utensils/                  # 4 个厨具 SVG
│  ├─ placeholders/              # 13 个 SVG 占位图
│  └─ app_icon.svg / .png / .ico
├─ docs/
│  ├─ OFFICIAL_NAMES.md
│  └─ screenshots/
├─ dist/
│  ├─ StarboundCodex.exe
│  ├─ StarboundCodex/            # onedir
│  └─ smoke-test*.png
└─ 原始 HTML / _files / JSON / XLSX  # 保留原样，不改写
```

## 打包 Windows `.exe`

```powershell
# 单文件：dist/StarboundCodex.exe
python scripts/build_exe.py

# 文件夹：dist/StarboundCodex/StarboundCodex.exe
python scripts/build_exe.py --onedir
```

构建脚本会：

1. 校验材料、菜谱数据与图标（含 9 个菜品、4 个厨具 SVG）；
2. 调用 PyInstaller，且不请求管理员权限；
3. 把 `assets/`、`data/materials.json`、`data/recipes.json` 等资源打入 onefile 或 onedir；
4. 从 PE 资源验证 manifest 为 `asInvoker` + `uiAccess="false"`；
5. 调用 `scripts/fix_exe_permissions.ps1` 清除继承的 DENY/沙箱 ACL、写入 `Users:(RX)`，并把文件和目录设为 **Medium** 完整性。

如果只需要单独修复已有产物：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\fix_exe_permissions.ps1 -Path .\dist
```

只验证、不修改：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\fix_exe_permissions.ps1 -Path .\dist -VerifyOnly
```

### 运行验证

```powershell
# onefile：验证 266 张材料卡、菠萝/海菠萝、番茄 9 变种、156 道料理、
# 分类×类型交叉筛选、料理展开与数量保存往返，然后截图退出
.\dist\StarboundCodex.exe --self-test --screenshot .\dist\smoke-test.png

# onedir
.\dist\StarboundCodex\StarboundCodex.exe --self-test --screenshot .\dist\onedir-smoke-test.png
```

正常桌面自检应输出：

```text
SELFTEST ok materials=266 expanded=9 recipes=156 dish_cards=156 cross=2 inventory=roundtrip
SELFTEST screenshot=... saved=True
EXIT 0
```

**关于临时目录错误**：onefile 首次启动会把运行时解包到 `%TEMP%`。如果当前进程是受限沙箱的低完整性进程，或 `%TEMP%` 不可写，可能报 `Could not create temporary directory!` 或 `Failed to create parent directory structure`。从普通 Windows 桌面（资源管理器双击或普通 PowerShell）运行时不会出现；也可显式指定可写临时目录，或直接使用 onedir 版：

```powershell
$env:TEMP="$PWD\build\run-temp"; New-Item -ItemType Directory -Force $env:TEMP | Out-Null
.\dist\StarboundCodex.exe --self-test --screenshot .\dist\smoke-test.png
```

启动日志写入 `%LOCALAPPDATA%\StarboundCodex\startup.log`（可用 `STARBOUND_CODEX_LOG` 覆盖）；数量写入 `%LOCALAPPDATA%\StarboundCodex\inventory.json`；不会向 exe 所在目录写临时文件或缓存。QSettings 只写当前用户注册表。

## 实测结果

验证环境：Windows 11 `10.0.22621`、Python 3.13.17、PySide6 6.12.1、PyInstaller 6.22.3、150% DPI。

| 项目 | 结果 |
| --- | --- |
| `pytest -q` | **55 passed** |
| `verify_data.py` | **PASS**（156 道料理 / 411 槽位 / 20 特殊） |
| onefile | `dist/StarboundCodex.exe`，**55.2 MB** |
| onefile 自检 | 退出码 **0**；`materials=266`；`菠萝/海菠萝` 命中；番茄展开 9 变种；`recipes=156`；`dish_cards=156`；交叉筛选 `cross=2`；`inventory=roundtrip`；截图 `saved=True` |
| onedir | `dist/StarboundCodex/StarboundCodex.exe`（1.9 MB 启动器 + `_internal`，合计 **123.7 MB / 656 文件**） |
| onedir 自检 | 退出码 **0**；与 onefile 同一组自检断言，截图 `saved=True` |
| manifest | 两个 exe 均为 `asInvoker` + `uiAccess="false"`，**PASS** |
| ACL | `dist`、onefile、onedir 目录与子文件均为 **Medium**，无 DENY ACE；`VerifyOnly` **PASS** |
| 完整性/ADS | 两个产物无 `Zone.Identifier` 流 |

当前 `icacls` 结果（摘要）：

```text
dist\StarboundCodex.exe
  NT AUTHORITY\SYSTEM:(F)
  BUILTIN\Administrators:(F)
  BUILTIN\Users:(RX)
  DESKTOP-EFV7EQL\Admin:(F)
  Mandatory Label\Medium Mandatory Level:(NW)

dist\StarboundCodex
  NT AUTHORITY\SYSTEM:(OI)(CI)(F)
  BUILTIN\Administrators:(OI)(CI)(F)
  BUILTIN\Users:(OI)(CI)(RX)
  DESKTOP-EFV7EQL\Admin:(OI)(CI)(F)
  Mandatory Label\Medium Mandatory Level:(NW)
```

## 已知边界

- **沙箱权限**：当前 DSH 会话默认以 Low 完整性运行，普通命令无法提升为 Medium 或移除父目录 DENY。本次使用显式完整权限执行了权限修复；普通 Windows 桌面 PowerShell 只要对产物有所有权，直接运行 `fix_exe_permissions.ps1` 即可。脚本在失败时会打印需手动执行的命令，不会静默成功。
- **未匹配名称**：25 项 Wiki 无对应标题，保留简体回退名；不臆造官方译名。
- **作物颜色变种**：69 个颜色/果王变种未逐条出现在植物页，按官方基础名 + 简体前缀派生。
- **获取方式**：网页没有提供一般食材的获取方式，UI 保留“来源未标注”，不推断种植/钓鱼/赶海。
- **16 条鱼无子类**：来源页只有“鱼”，没有淡水鱼/海鱼标签，因此只归父类。
- **无图材料**：21 张卡使用专用 SVG 占位图。
- **`quality=null`**：UI 显示“普通”，JSON 保留原始 `null`。
- **特殊菜谱**：20 道菜谱含 `配方不明`、`任意*`、`奇迹盛宴` 等非具体原料，保留备注而非丢弃；原料匹配统计只覆盖 136 道可解析菜谱的 382 个槽位，全部 156 道仍会显示在料理页。
- **泛类原料**：`蔬菜`、`肉类`、`鱼类`、`谷物`、`鲜花` 等不是具体食材，使用占位图与要求标签；具体食材优先使用本地图标。
- **专属菜图**：`assets/dishes/` 目前只有 9 个类型图标。新增 `菜名.png` 或 `recipe_<行号>.png` 后需运行 `python scripts/build_recipes.py` 重建 JSON，`icon` 字段才会指向新图。
- **数量文件**：固定写入 `%LOCALAPPDATA%\StarboundCodex\inventory.json`；若该目录不可写，程序会保留内存中的数量并暴露 `last_error`，不会崩溃或改写安装目录。
- **onefile 启动**：首次启动需解包到可写 `%TEMP%`，会比 onedir 慢；这是 PyInstaller onefile 的固有限制。受限的低完整性沙箱可能无法创建该临时目录，普通桌面不受影响。

## 数据来源

- [植物 - 星布谷地 WIKI](https://wiki.biligame.com/xbgd/植物)
- [花卉图鉴 - 星布谷地 WIKI](https://wiki.biligame.com/xbgd/花卉图鉴)
- [生物 - 星布谷地 WIKI](https://wiki.biligame.com/xbgd/生物)
- [图鉴/鱼类](https://wiki.biligame.com/xbgd/图鉴/鱼类)
- [图鉴/海岸生物](https://wiki.biligame.com/xbgd/图鉴/海岸生物)
- 本地 `星布谷地菜谱整理.xlsx` 与保存的《料理食材分类｜木木｜星布谷地攻略》HTML。

> 本项目为个人整理与浏览工具，非游戏官方产品；食材名称、图标与游戏内容权利归原权利人所有。
