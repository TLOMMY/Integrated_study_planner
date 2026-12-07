"""
1.4 等级贴纸：Lv.2–59 里没有其他等级奖励的 49 级，每级一张贴纸（纯装饰，不影响功能）。

- 达到等级就算获得，不单独建表；等级只升不降，所以获得的贴纸不会丢。
- 图片在前端 public/stickers/<key>.svg，key 形如 lv02（不带版本号，换新版素材只替换文件）。
- 个人主页可以挑最多 3 张展示（User.sticker_showcase，JSON 数组），组员和周榜里能看到。
"""
import json
from typing import List

from sqlalchemy.orm import Session

# (组 key, 组名, 起始等级, 结束等级)；组色由素材本身体现，后端只管分组
GROUPS = [
    ("stationery", "文具", 2, 9),
    ("campus", "校园", 11, 19),
    ("subject", "学科", 21, 29),
    ("festival", "节日", 31, 39),
    ("rare", "稀有", 41, 59),
]

# (等级, 中文名)，与素材交付包里的《贴纸清单.csv》一致
_NAMES = [
    (2, "铅笔"), (4, "橡皮"), (6, "笔记本"), (7, "直尺"), (8, "剪刀"), (9, "胶带"),
    (11, "书堆"), (12, "校铃"), (13, "自行车"), (14, "篮球"), (16, "校门旗杆"), (17, "台灯"), (18, "食堂餐盘"),
    (19, "毕业帽"),
    (21, "黑板π"), (22, "地球仪"), (23, "烧瓶"), (24, "算盘"), (26, "音符"), (27, "调色盘"), (28, "原子"),
    (29, "计算器"),
    (31, "春樱"), (32, "夏日太阳"), (33, "秋叶"), (34, "雪花"), (35, "灯笼"), (36, "月饼"), (37, "粽子"),
    (38, "圆月"), (39, "新年日历"),
    (41, "皇冠"), (42, "奖杯"), (43, "奖牌"), (44, "钻石"), (45, "星环"), (46, "星座"), (47, "火箭"), (48, "钥匙"),
    (49, "桂冠"), (51, "银河"), (52, "水晶球"), (53, "勋章"), (54, "魔法书"), (55, "羽翼"), (56, "王座"),
    (57, "星球"), (58, "永恒之焰"), (59, "传奇之龙"),
]


def _group_of(level: int) -> str:
    return next(key for key, _name, start, end in GROUPS if start <= level <= end)


STICKERS = [{"key": f"lv{level:02d}", "level": level, "name": name, "group": _group_of(level)} for level, name in _NAMES]
STICKER_MAP = {s["key"]: s for s in STICKERS}
SHOWCASE_MAX = 3


def _public(s: dict) -> dict:
    return {"key": s["key"], "level": s["level"], "name": s["name"]}


def book(level: int) -> dict:
    """贴纸册：按组列出全部贴纸和是否已获得。"""
    upcoming = next((s for s in STICKERS if s["level"] > level), None)
    return {
        "owned": sum(1 for s in STICKERS if s["level"] <= level),
        "total": len(STICKERS),
        "next": _public(upcoming) if upcoming else None,
        "groups": [
            {"key": key, "name": name, "from": start, "to": end,
             "items": [{**_public(s), "unlocked": s["level"] <= level} for s in STICKERS if s["group"] == key]}
            for key, name, start, end in GROUPS
        ],
    }


def gained(level_before: int, level_after: int) -> List[dict]:
    """这次升级新得到的贴纸（一次跨多级时可能不止一张）。"""
    return [_public(s) for s in STICKERS if level_before < s["level"] <= level_after]


def load_showcase(user) -> List[str]:
    try:
        keys = json.loads(user.sticker_showcase or "[]")
    except (TypeError, ValueError):
        return []
    if not isinstance(keys, list):
        return []
    return [k for k in keys if isinstance(k, str) and k in STICKER_MAP][:SHOWCASE_MAX]


def showcase_items(user, level: int) -> List[dict]:
    """个人主页展示的贴纸（只列等级够的），给个人主页、小组和周榜用。"""
    return [_public(STICKER_MAP[k]) for k in load_showcase(user) if STICKER_MAP[k]["level"] <= level]


def save_showcase(db: Session, user, keys: List[str], level: int) -> List[dict]:
    from app.core.errors import ApiError

    keys = list(dict.fromkeys(keys))
    if len(keys) > SHOWCASE_MAX:
        raise ApiError(422, f"最多展示 {SHOWCASE_MAX} 张贴纸")
    if any(k not in STICKER_MAP or STICKER_MAP[k]["level"] > level for k in keys):
        raise ApiError(422, "只能展示已经获得的贴纸")
    user.sticker_showcase = json.dumps(keys) if keys else None
    db.flush()
    return showcase_items(user, level)
