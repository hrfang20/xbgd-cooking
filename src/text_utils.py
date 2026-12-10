"""Text normalisation and display-label helpers.

The source page is Traditional Chinese while the recipe workbook is Simplified
Chinese.  Search therefore normalises both strings through ``zhconv`` and a
small alias table.  Importing this module must stay cheap because the Qt GUI
loads it on the main thread.
"""

from __future__ import annotations

from typing import Iterable

try:  # pragma: no cover - exercised by the source build, optional at runtime
    from zhconv import convert as _zh_convert
except Exception:  # pragma: no cover - the app still runs with a manual table
    _zh_convert = None


# Characters that occur in the bundled data and are useful when the optional
# zhconv package is unavailable (e.g. a very small frozen build).
_FALLBACK_T2S = str.maketrans(
    {
        "鮮": "鲜",
        "魚": "鱼",
        "蝦": "虾",
        "龍": "龙",
        "貝": "贝",
        "膽": "胆",
        "穀": "谷",
        "蘋": "苹",
        "鳳": "凤",
        "蓮": "莲",
        "藍": "蓝",
        "綠": "绿",
        "黃": "黄",
        "紅": "红",
        "蘿": "萝",
        "蔔": "卜",
        "鈴": "铃",
        "麥": "麦",
        "筍": "笋",
        "麗": "丽",
        "牽": "牵",
        "異": "异",
        "豐": "丰",
        "碩": "硕",
        "夢": "梦",
        "薊": "蓟",
        "薑": "姜",
        "蔥": "葱",
        "蘭": "兰",
        "蘆": "芦",
        "澤": "泽",
        "貓": "猫",
        "豬": "猪",
        "雞": "鸡",
        "鴨": "鸭",
        "鵝": "鹅",
        "鳥": "鸟",
        "魯": "鲁",
        "鮭": "鲑",
        "鱒": "鳟",
        "鯉": "鲤",
        "鯛": "鲷",
        "鯽": "鲫",
        "鯧": "鲳",
        "鮪": "鲔",
        "鱸": "鲈",
        "鱔": "鳝",
        "鰻": "鳗",
        "鰍": "鳅",
        "鱖": "鳜",
        "鱧": "鳢",
        "鱷": "鳄",
        "魨": "鲀",
        "魟": "𫚉",
        "鮃": "鲆",
        "鰺": "鲹",
        "鮑": "鲍",
        "蜆": "蚬",
        "蠣": "蛎",
        "螄": "蛳",
        "蟲": "虫",
        "龜": "龟",
        "麵": "面",
        "醬": "酱",
        "鹽": "盐",
        "藥": "药",
        "華": "华",
        "萬": "万",
        "與": "与",
        "為": "为",
        "這": "这",
        "個": "个",
        "來": "来",
        "時": "时",
        "會": "会",
        "裡": "里",
        "麼": "么",
        "開": "开",
        "關": "关",
        "點": "点",
        "種": "种",
        "類": "类",
        "級": "级",
        "質": "质",
        "價": "价",
        "顏": "颜",
        "獲": "获",
        "圖": "图",
        "鑑": "鉴",
        "覽": "览",
        "詳": "详",
        "總": "总",
        "數": "数",
        "張": "张",
        "閉": "闭",
        "啟": "启",
        "動": "动",
        "畫": "画",
        "無": "无",
        "資": "资",
        "轉": "转",
        "換": "换",
        "尋": "寻",
        "篩": "筛",
        "選": "选",
        "復": "复",
        "錯": "错",
        "誤": "误",
        "載": "载",
        "讀": "读",
        "寫": "写",
        "檔": "档",
        "應": "应",
        "該": "该",
        "顯": "显",
        "隱": "隐",
        "擴": "扩",
        "陰": "阴",
        "圓": "圆",
        "標": "标",
        "籤": "签",
        "別": "别",
        "屬": "属",
        "於": "于",
        "範": "范",
        "圍": "围",
        "風": "风",
    }
)

# Extra query aliases seen in the saved page, recipe workbook and official Wiki.
_ALIASES = {
    "土豆": "土豆",
    "马铃薯": "土豆",
    "高丽菜": "卷心菜",
    "包菜": "卷心菜",
    "圆白菜": "卷心菜",
    "凤梨": "菠萝",
    "菠萝": "菠萝",
    "小黄瓜": "黄瓜",
    "青瓜": "黄瓜",
    "胡萝卜": "胡萝卜",
    "西红柿": "番茄",
    "稻米": "水稻",
    "大米": "水稻",
    "蘑菇": "菇类",
    "酪梨": "牛油果",
    "松叶牡丹": "大花马齿苋",
    "孤挺花": "朱顶红",
    "小理花": "小丽花",
    "秀珍菇": "平菇",
    "贝类": "贝类",
    "海胆": "海胆",
    "龙虾": "龙虾",
    "虾": "虾",
    "鱼": "鱼",
    "鲜花": "鲜花",
    "水果/鲜花": "水果/鲜花",
    "谷物": "谷物",
}

_QUALITY_LABELS = {
    "purple": "紫色稀有品质",
    "gold": "金色特等品质",
    "normal": "普通",
    "unknown": "未标注",
}
_QUALITY_SHORT = {
    "purple": "紫色稀有",
    "gold": "金色特等",
    "normal": "普通",
    "unknown": "未标注",
}
_COLOR_LABELS = {
    "红色": "红色",
    "黄色": "黄色",
    "绿色": "绿色",
    "蓝色": "蓝色",
    "紫色": "紫色",
}
_COLOR_ORDER = ["红色", "黄色", "绿色", "蓝色", "紫色"]


def to_simplified(text: str) -> str:
    """Return a Simplified-Chinese form suitable for search comparison."""

    if not text:
        return ""
    if _zh_convert is not None:
        try:
            return _zh_convert(text, "zh-hans")
        except Exception:
            pass
    return text.translate(_FALLBACK_T2S)


def normalize_query(text: str) -> str:
    """Normalise a user query, including common ingredient aliases.

    Alias targets are converted back to Simplified Chinese so a query such as
    ``凤梨`` and the generated search haystack share the same form.
    """

    simplified = to_simplified(text).strip().lower()
    alias = _ALIASES.get(simplified, simplified)
    return to_simplified(alias).lower()


def search_blob(parts: Iterable[str]) -> str:
    """Build a normalised haystack from several display strings."""

    values: list[str] = []
    for part in parts:
        if not part:
            continue
        values.append(to_simplified(part))
        alias = _ALIASES.get(to_simplified(part))
        if alias:
            values.append(to_simplified(alias))
    return "\n".join(values).lower()


def quality_label(key: str, short: bool = False) -> str:
    table = _QUALITY_SHORT if short else _QUALITY_LABELS
    return table.get(key, table["unknown"])


def quality_key(raw: str | None) -> str:
    """Map source quality text to a stable UI key.

    ``None`` is the source's ordinary/unspecified quality.  The UI labels it
    ``普通`` but keeps the raw value in the generated JSON for provenance.
    """

    if not raw:
        return "normal"
    raw_s = to_simplified(raw)
    if "紫" in raw_s or "purple" in raw_s.lower():
        return "purple"
    if "金" in raw_s or "gold" in raw_s.lower():
        return "gold"
    return "unknown"


def color_label(key: str) -> str:
    return _COLOR_LABELS.get(key, key)


def color_key(raw: str) -> str:
    raw_s = to_simplified(raw)
    for key in _COLOR_ORDER:
        short = to_simplified(key)
        if short in raw_s:
            return key
    return raw


def sort_colors(colors: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for color in _COLOR_ORDER:
        if color in colors and color not in seen:
            seen.add(color)
            out.append(color)
    for color in colors:
        if color and color not in seen:
            seen.add(color)
            out.append(color)
    return out


def sort_qualities(keys: Iterable[str]) -> list[str]:
    order = ["normal", "purple", "gold", "unknown"]
    values = set(keys)
    return [key for key in order if key in values]
