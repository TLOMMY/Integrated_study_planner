# -*- coding: utf-8 -*-
"""1.4 第二批：专注服务器校验、周榜改口径、经验规则、等级称号、每日任务、月度挑战与学期限定成就。"""

import itertools
import json
from datetime import timedelta

from app.core import timeutil
from app.core.database import SessionLocal
from app.models import FocusRecord, StudyPlan, StudyTask, User
from app.services import gamification
from conftest import age_tasks, body, verified_focus


_SEQ = itertools.count(1)


def _start_session(client, auth, sid, minutes_ago=0):
    """上报一轮进行中的专注；minutes_ago 把服务器记下的开始时间往前挪。"""
    body(client.put("/study/focus-state", headers=auth, json={
        "status": "running", "session_id": sid, "planned_minutes": 25, "updated_at": int(timeutil.now().timestamp() * 1000) + 2 * 10 ** 7 + next(_SEQ) * 1000}))
    if minutes_ago:
        db = SessionLocal()
        try:
            user = next(u for u in db.query(User).all() if sid in (json.loads(u.focus_state or "{}").get("starts") or {}))
            state = json.loads(user.focus_state)
            state["starts"][sid] -= minutes_ago * 60000
            user.focus_state = json.dumps(state)
            db.commit()
        finally:
            db.close()


def _record(client, auth, minutes, **extra):
    return client.post("/study/record", headers=auth, json={"duration_minutes": minutes, "planned_minutes": minutes, **extra})


def test_focus_duration_is_capped_by_server_clock(client, auth):
    _start_session(client, auth, "forge-1", minutes_ago=10)
    data = body(_record(client, auth, 60, session_id="forge-1"))
    assert data["record"]["duration_minutes"] == 11 and data["record"]["reported_minutes"] == 60
    assert data["record"]["verified"] is True and data["reward"]["xp_gained"] >= 11


def test_overlapping_focus_is_not_counted_twice(client, auth):
    _start_session(client, auth, "ov-1", minutes_ago=30)
    body(_record(client, auth, 30, session_id="ov-1"))
    # 同一时段离线补交一份：整段重叠，不再记录
    started = (timeutil.now() - timedelta(minutes=30)).isoformat(timespec="seconds")
    body(_record(client, auth, 30, started_at=started), 409)
    # 一半重叠（60 分钟里有 30 分钟已经记过）：只记不重叠的那部分
    started = (timeutil.now() - timedelta(minutes=60)).isoformat(timespec="seconds")
    response = client.post("/study/record", headers=auth, json={"duration_minutes": 60, "started_at": started})
    data = body(response)
    assert 29 <= data["record"]["duration_minutes"] <= 31 and data["record"]["verified"] is False


def test_board_ranks_by_verified_focus_minutes_and_can_opt_out(client, register):
    me, _ = register("周榜甲")
    other, _ = register("周榜乙")
    _start_session(client, me, "b-me", minutes_ago=40)
    body(_record(client, me, 40, session_id="b-me"))
    # 离线补交的专注照常给经验，但不进周榜
    offline = body(_record(client, other, 120))
    assert offline["record"]["verified"] is False and offline["reward"]["xp_gained"] > 0
    board = body(client.get("/study/leaderboard", headers=me))
    assert board["metric"] == "focus_minutes" and board["me"]["minutes"] == 40 and board["me"]["rank"] >= 1
    assert all(e["name"] != "周榜乙" for e in board["entries"])
    assert board["self"]["minutes"] == 40 and [b["earned"] for b in board["self"]["badges"]] == [False, False]
    # 不足 5 分钟的不计入
    body(client.post("/study/record", headers=me, json={"duration_minutes": 3, "started_at": (
        timeutil.now() - timedelta(hours=3)).isoformat(timespec="seconds")}))
    assert body(client.get("/study/leaderboard", headers=me))["self"]["minutes"] == 40

    out = body(client.put("/study/board-opt-out", headers=me, json={"opt_out": True}))
    assert out["opted_out"] is True and out["entries"] == [] and out["self"]["minutes"] == 40
    assert all(e["name"] != "周榜甲" for e in body(client.get("/study/leaderboard", headers=other))["entries"])
    body(client.put("/study/board-opt-out", headers=me, json={"opt_out": False}))


def _task(client, auth, **fields):
    return body(client.post("/task/create", headers=auth, json={"title": "经验任务", "due_date": timeutil.today().isoformat(), **fields}))


def _complete_xp(client, auth, task_id):
    return body(client.put(f"/task/complete/{task_id}", headers=auth))["reward"]["xp_gained"]


def test_task_xp_rules(client, auth):
    quick = _task(client, auth, duration_minutes=60)
    # 创建不满 10 分钟就完成：只给 1
    assert _complete_xp(client, auth, quick["id"]) <= 1 + 30  # 首个任务另有"初出茅庐"成就
    db = SessionLocal()
    try:
        from app.models import XpEvent

        assert db.query(XpEvent).filter_by(reason="task", ref=str(quick["id"])).one().amount == 1
    finally:
        db.close()

    ids = [_task(client, auth, duration_minutes=60)["id"] for _ in range(7)]
    age_tasks(*ids)
    amounts = []
    for task_id in ids:
        _complete_xp(client, auth, task_id)
        db = SessionLocal()
        try:
            from app.models import XpEvent

            amounts.append(db.query(XpEvent).filter_by(reason="task", ref=str(task_id)).one().amount)
        finally:
            db.close()
    # 基础 5 + 60 ÷ 10（最多 +6）= 11；当天前 6 个全额，第 7 个只给 1
    assert amounts == [11] * 6 + [1]


def test_task_focus_link_bonus_and_estimate_snapshot(client, auth):
    task = _task(client, auth, duration_minutes=10)
    age_tasks(task["id"], minutes=60 * 24)
    # 当天把预计时长改大：按改之前的 10 分钟算
    body(client.put(f"/task/update/{task['id']}", headers=auth, json={"duration_minutes": 120}))
    _start_session(client, auth, "link-1", minutes_ago=12)
    body(_record(client, auth, 12, session_id="link-1", task_id=task["id"]))
    db = SessionLocal()
    try:
        row = db.get(StudyTask, task["id"])
        assert row.estimate_snapshot == 10 and gamification.task_estimate(row, timeutil.today()) == 12
    finally:
        db.close()
    _complete_xp(client, auth, task["id"])
    db = SessionLocal()
    try:
        from app.models import XpEvent

        events = {e.reason: e.amount for e in db.query(XpEvent).filter(XpEvent.ref == str(task["id"]),
                                                                       XpEvent.reason.in_(["task", "task_focus"]))}
    finally:
        db.close()
    # 关联过专注：按实际专注 12 分钟算（5 + 1），专注满 10 分钟另加 3
    assert events == {"task": 6, "task_focus": 3}


def test_plan_xp_rules():
    now = timeutil.now()
    fresh = StudyPlan(created_at=now - timedelta(hours=2))
    fresh.tasks = [StudyTask(focus_minutes=600) for _ in range(3)]
    assert gamification.plan_xp(fresh, now) == 0
    small = StudyPlan(created_at=now - timedelta(days=2))
    small.tasks = [StudyTask(focus_minutes=600)]
    assert gamification.plan_xp(small, now) == 10
    big = StudyPlan(created_at=now - timedelta(days=2))
    big.tasks = [StudyTask(focus_minutes=m) for m in (60, 0, 30)]
    assert gamification.plan_xp(big, now) == 30
    big.tasks = [StudyTask(focus_minutes=600) for _ in range(3)]
    assert gamification.plan_xp(big, now) == 100


def test_level_titles_and_unlocks():
    def at(level):
        return sum(gamification.level_cost(n) for n in range(1, level))

    assert gamification.level_info(0)["title"] == "新生" and gamification.level_info(0)["frame"] == ""
    lv3 = gamification.level_info(at(3))
    assert lv3["level"] == 3 and lv3["frame"] == "wood" and lv3["next_unlock"]["level"] == 5
    assert gamification.level_info(at(25))["title"] == "学霸"
    lv60 = gamification.level_info(at(60))
    assert lv60["title"] == "一代宗师" and lv60["stars"] == 0 and lv60["frame"] == "prism" and lv60["next_title"] is None
    assert gamification.level_info(at(71))["stars"] == 1


def test_daily_quests_swap_and_chest(client, auth):
    data = body(client.get("/study/quests", headers=auth))
    assert [i["slot"] for i in data["items"]] == [1, 2, 3] and 10 <= data["items"][0]["target"] <= 120
    assert data["items"][1]["title"] == "完成 1 个任务" and data["can_swap"]
    body(client.post("/study/quests/chest", headers=auth), 409)
    swapped = body(client.post("/study/quests/swap", headers=auth))
    assert swapped["items"][2]["kind"] != data["items"][2]["kind"] and not swapped["can_swap"]
    body(client.post("/study/quests/swap", headers=auth), 409)

    # 做完三项：专注满目标、完成 1 个任务、轮换项
    target = data["items"][0]["target"]
    _start_session(client, auth, "q-1", minutes_ago=target)
    body(_record(client, auth, target, session_id="q-1"))
    task = _task(client, auth, duration_minutes=30)
    age_tasks(task["id"])
    _complete_xp(client, auth, task["id"])
    view = body(client.get("/study/quests", headers=auth))
    assert view["items"][0]["done"] and view["items"][1]["done"]
    if not view["all_done"]:
        return  # 轮换项（如上午 10 点前开始专注）受运行时刻影响，做不完时不测宝箱
    opened = body(client.post("/study/quests/chest", headers=auth))
    assert opened["chest"]["opened"] and 10 <= opened["chest"]["xp"] <= 30
    body(client.post("/study/quests/chest", headers=auth), 409)


def test_monthly_challenge_and_term_achievements(client, auth):
    stats = body(client.get("/study/stats", headers=auth))
    assert stats["monthly"]["target"] >= 300 and stats["term"]["needs_setup"] in (True, False)
    assert stats["level"]["title"] and stats["level_unlocks"][0]["key"] == "wood"
    start = (timeutil.today() - timedelta(weeks=3)).isoformat()
    body(client.put("/timetable/settings", headers=auth, json={"semester_start": start, "total_weeks": 16}))
    term = body(client.get("/study/stats", headers=auth))["term"]
    assert term["term_start"] == start and len(term["items"]) == 4
    sprint = next(i for i in term["items"] if i["code"].endswith(":sprint"))
    assert sprint["hint"] and not sprint["unlocked"] and not sprint["ended"]


def test_group_board_uses_focus_minutes(client, register):
    owner, _ = register("组长")
    friend, _ = register("组员")
    group = body(client.post("/groups", headers=owner, json={"name": "周榜小组"}))
    body(client.post("/groups/join", headers=friend, json={"invite_code": group["invite_code"]}))
    _start_session(client, friend, "g-1", minutes_ago=20)
    body(_record(client, friend, 20, session_id="g-1"))
    board = body(client.get(f"/groups/{group['id']}", headers=owner))["leaderboard"]
    assert board["metric"] == "focus_minutes" and board["entries"][0]["minutes"] == 20 and board["total_minutes"] == 20


def test_old_focus_records_still_count_on_board(client, register):
    headers, user = register("旧记录")
    db = SessionLocal()
    try:
        db.add(FocusRecord(user_id=user["id"], record_date=timeutil.today().isoformat(), duration_minutes=30))
        db.commit()
    finally:
        db.close()
    assert body(client.get("/study/leaderboard", headers=headers))["self"]["minutes"] == 30
