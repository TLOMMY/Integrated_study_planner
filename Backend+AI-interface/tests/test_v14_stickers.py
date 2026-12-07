"""1.4 等级贴纸：49 级各一张、升级回执带新贴纸、个人主页展示最多 3 张、周榜 / 小组榜可见。"""

from pathlib import Path

from conftest import body

from app.services import gamification, stickers

TAKEN = {3, 5, 10, 15, 20, 25, 30, 40, 50, 60}


def _give_xp(user_id: int, amount: int, ref: str):
    from app.core.database import SessionLocal

    db = SessionLocal()
    try:
        gamification.award(db, user_id, amount, "test_sticker", ref)
        db.commit()
    finally:
        db.close()


def _xp_to(level: int) -> int:
    return sum(gamification.level_cost(lv) for lv in range(1, level))


def test_49_stickers_fill_levels_without_other_rewards():
    levels = [s["level"] for s in stickers.STICKERS]
    assert len(levels) == 49 == len(set(levels))
    assert set(levels) == set(range(2, 60)) - TAKEN
    unlock_levels = {item["level"] for item in gamification.LEVEL_UNLOCKS}
    assert not unlock_levels & set(levels), "贴纸和头像框 / 白噪音 / 主题不占同一级"
    assert stickers.STICKER_MAP["lv02"]["name"] == "铅笔" and stickers.STICKER_MAP["lv59"]["name"] == "传奇之龙"
    assert [g["key"] for g in stickers.book(1)["groups"]] == ["stationery", "campus", "subject", "festival", "rare"]


def test_every_sticker_has_an_svg():
    folder = Path(__file__).resolve().parents[2] / "Frontend" / "public" / "stickers"
    missing = [s["key"] for s in stickers.STICKERS if not (folder / f"{s['key']}.svg").is_file()]
    assert not missing, missing


def test_gained_and_book():
    assert stickers.gained(1, 2) == [{"key": "lv02", "level": 2, "name": "铅笔"}]
    assert stickers.gained(2, 3) == [], "Lv.3 是头像框，不给贴纸"
    assert [s["key"] for s in stickers.gained(3, 7)] == ["lv04", "lv06", "lv07"], "一次跨多级全部给"
    book = stickers.book(4)
    assert book["owned"] == 2 and book["total"] == 49 and book["next"]["key"] == "lv06"
    assert stickers.book(60)["next"] is None


def test_level_up_receipt_carries_new_sticker(client, register):
    from app.core.database import SessionLocal
    from app.models import User

    headers, user = register()
    _give_xp(user["id"], _xp_to(2) - 5, "almost")
    db = SessionLocal()
    try:
        me = db.get(User, user["id"])
        tracker = gamification.RewardTracker(db, me)
        gamification.award(db, me.id, 10, "test_sticker", "cross")
        receipt = tracker.finish()
        assert receipt["level_up"] and receipt["new_stickers"] == [{"key": "lv02", "level": 2, "name": "铅笔"}]
        tracker = gamification.RewardTracker(db, me)
        assert tracker.finish()["new_stickers"] == [], "没升级就没有新贴纸"
        db.rollback()
    finally:
        db.close()


def test_sticker_showcase_rules_and_visibility(client, register):
    headers, user = register()
    stats = body(client.get("/study/stats", headers=headers))
    assert stats["stickers"]["owned"] == 0 and stats["sticker_showcase"] == []
    body(client.put("/study/sticker-showcase", headers=headers, json={"keys": ["lv02"]}), 422)

    _give_xp(user["id"], _xp_to(7), "lv7")
    body(client.put("/study/sticker-showcase", headers=headers, json={"keys": ["lv08"]}), 422)  # Lv.8 还没到
    body(client.put("/study/sticker-showcase", headers=headers, json={"keys": ["lv03"]}), 422)  # 不存在
    body(client.put("/study/sticker-showcase", headers=headers, json={"keys": ["lv02", "lv04", "lv06", "lv07"]}), 422)
    data = body(client.put("/study/sticker-showcase", headers=headers, json={"keys": ["lv07", "lv02", "lv02"]}))
    assert [s["key"] for s in data["sticker_showcase"]] == ["lv07", "lv02"]
    stats = body(client.get("/study/stats", headers=headers))
    assert stats["stickers"]["owned"] == 4 and [s["name"] for s in stats["sticker_showcase"]] == ["直尺", "铅笔"]

    group = body(client.post("/groups", headers=headers, json={"name": "贴纸小队"}))
    friend, _ = register()
    body(client.post("/groups/join", headers=friend, json={"invite_code": group["invite_code"]}))
    board = body(client.get(f"/groups/{group['id']}", headers=friend))["leaderboard"]
    mine = next(e for e in board["entries"] if e["user_id"] == user["id"])
    assert [s["key"] for s in mine["stickers"]] == ["lv07", "lv02"]
    assert body(client.get("/study/leaderboard", headers=headers))["me"]["stickers"][0]["key"] == "lv07"

    body(client.put("/study/sticker-showcase", headers=headers, json={"keys": []}))
    assert body(client.get("/study/stats", headers=headers))["sticker_showcase"] == []
