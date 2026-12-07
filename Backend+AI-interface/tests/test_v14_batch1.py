"""
1.4 第一批：推迟与复苏、成就系统。
- 改期不再叠在同一时刻（逾期移到某天、批量移动按空闲段依次排开）；
- 任务地点、最晚截止日、推迟次数与推迟记录；一键推迟；撤销抵消推迟；
- 计划健康度三档、带去 AI 的说明、自动分散、减负；
- 复苏模式（回归三步、修复连续天数）、新的开始；补签池上限 2；完成任务算打卡的条件；
- 成就系列 / 隐藏 / 获得情况 / 下一个目标 / 展示位；旧成就不重复发经验。
"""

import sqlite3
import tempfile
from datetime import timedelta
from pathlib import Path

from conftest import age_tasks, body
from sqlalchemy import create_engine, inspect, text

from app.core import timeutil
from app.core.database import SessionLocal
from app.core.migrate import sync_schema
from app.models import Exam, FocusRecord, StudyPlan, StudyTask, TaskPostpone, User, UserAchievement, XpEvent
from app.services import gamification, recovery, reschedule
from app.services.tasks import link_exam


def _day(offset: int) -> str:
    return (timeutil.today() + timedelta(days=offset)).isoformat()


def _task(client, headers, **fields):
    payload = {"title": fields.pop("title", "任务"), **fields}
    return body(client.post("/task/create", headers=headers, json=payload))


def _set_due(task_id: int, due: str, start: str = None, minutes: int = None):
    """直接改库里的日期（造逾期任务用，不经过改期接口，不记推迟）。"""
    db = SessionLocal()
    try:
        task = db.get(StudyTask, task_id)
        from app.services.tasks import apply_schedule

        apply_schedule(task, due, start, minutes or int(task.duration_minutes or 30))
        task.first_due_date = due
        db.commit()
    finally:
        db.close()


def _study(user_id: int, offsets, minutes: int = 30):
    db = SessionLocal()
    try:
        for offset in offsets:
            db.add(FocusRecord(user_id=user_id, record_date=_day(offset), duration_minutes=minutes, subject="高数"))
        db.commit()
    finally:
        db.close()


def _overlaps(items):
    spans = sorted((timeutil.hm_to_minutes(t["start_time"]), timeutil.hm_to_minutes(t["end_time"])) for t in items)
    return any(a[1] > b[0] for a, b in zip(spans, spans[1:]))


# ---------------------------------------------------------------- 迁移
def test_migration_adds_v14_columns_and_tables():
    path = Path(tempfile.mkdtemp()) / "v13.db"
    raw = sqlite3.connect(path)
    raw.executescript("""
        CREATE TABLE users (id INTEGER PRIMARY KEY, username VARCHAR(50), email VARCHAR(100), hashed_password VARCHAR(200));
        CREATE TABLE study_plans (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), title VARCHAR(200));
        CREATE TABLE study_tasks (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
                                  title VARCHAR(200), due_date VARCHAR(10), duration_minutes INTEGER);
        INSERT INTO users VALUES (1, 'old', 'old@example.com', 'x');
        INSERT INTO study_tasks VALUES (5, 1, '旧任务', '2026-11-01', 30);
    """)
    raw.close()
    engine = create_engine(f"sqlite:///{path.as_posix()}")
    sync_schema(engine)
    inspector = inspect(engine)
    task_cols = {c["name"] for c in inspector.get_columns("study_tasks")}
    assert {"location", "deadline", "postpone_count", "first_due_date", "checkin_ok"} <= task_cols
    assert "exam_id" in {c["name"] for c in inspector.get_columns("study_plans")}
    assert "showcase" in {c["name"] for c in inspector.get_columns("users")}
    assert {"task_postpones", "recoveries"} <= set(inspector.get_table_names())
    with engine.connect() as conn:
        row = conn.execute(text("SELECT postpone_count, checkin_ok, location FROM study_tasks WHERE id = 5")).one()
    assert tuple(row) == (0, None, None)


# ---------------------------------------------------------------- 地点 / 截止日
def test_location_and_deadline_roundtrip(client, register):
    headers, _ = register()
    task = _task(client, headers, title="小组讨论", due_date=_day(1), start_time="19:00", duration_minutes=60,
                 location="图书馆三楼", deadline=_day(3))
    assert task["location"] == "图书馆三楼" and task["deadline"] == _day(3)
    assert task["postpone_count"] == 0 and task["first_due_date"] == _day(1)
    timeline = body(client.get("/day/timeline", headers=headers, params={"date": _day(1)}))
    item = next(i for i in timeline["items"] if i["type"] == "task")
    assert item["task"]["location"] == "图书馆三楼"

    updated = body(client.put(f"/task/update/{task['id']}", headers=headers, json={"location": "  ", "deadline": None}))
    assert updated["location"] == "" and updated["deadline"] is None
    body(client.post("/task/create", headers=headers, json={"title": "晚于截止", "due_date": _day(5), "deadline": _day(2)}), 422)
    body(client.put(f"/task/update/{task['id']}", headers=headers, json={"deadline": _day(0)}), 422)


# ---------------------------------------------------------------- 改期不重叠
def test_move_overdue_to_day_does_not_overlap(client, register):
    headers, _ = register()
    a = _task(client, headers, title="离散作业", duration_minutes=50)
    b = _task(client, headers, title="英语听力", duration_minutes=50)
    _set_due(a["id"], _day(-2), "19:30", 50)
    _set_due(b["id"], _day(-1), "19:40", 50)
    result = body(client.post("/task/move-to-day", headers=headers, json={"ids": [a["id"], b["id"]], "date": _day(1)}))
    assert sorted(result["moved"]) == sorted([a["id"], b["id"]]) and result["overflow"] == []
    items = body(client.get("/task/list", headers=headers, params={"view": "range", "start": _day(1), "end": _day(1)}))["items"]
    assert len(items) == 2 and not _overlaps(items)
    assert next(t for t in items if t["id"] == a["id"])["start_time"] == "19:30", "原时刻空着就保留"
    assert all(t["postpone_count"] == 1 for t in items)
    assert {t["first_due_date"] for t in items} == {_day(-2), _day(-1)}


def test_move_to_day_reports_overflow_and_leaves_rest(client, register):
    headers, _ = register()
    ids = []
    for i in range(8):
        task = _task(client, headers, title=f"大作业{i}", duration_minutes=120)
        _set_due(task["id"], _day(-1), "19:00", 120)
        ids.append(task["id"])
    result = body(client.post("/task/move-to-day", headers=headers, json={"ids": ids, "date": _day(1)}))
    assert len(result["moved"]) == 3 and len(result["overflow"]) == 5
    left = body(client.get("/task/list", headers=headers, params={"view": "overdue"}))["items"]
    assert {t["id"] for t in left} == {o["id"] for o in result["overflow"]}
    body(client.post("/task/move-to-day", headers=headers, json={"ids": ids, "date": _day(-1)}), 422)


def test_batch_move_repacks_conflicts(client, register):
    headers, _ = register()
    a = _task(client, headers, title="A", due_date=_day(1), start_time="19:30", duration_minutes=50)
    b = _task(client, headers, title="B", due_date=_day(2), start_time="19:40", duration_minutes=50)
    data = body(client.post("/task/batch", headers=headers, json={"ids": [a["id"], b["id"]], "action": "move", "due_date": _day(3)}))
    assert data["untimed"] == []
    items = body(client.get("/task/list", headers=headers, params={"view": "range", "start": _day(3), "end": _day(3)}))["items"]
    assert len(items) == 2 and not _overlaps(items)
    # 顺延 1 天也一样
    body(client.post("/task/batch", headers=headers, json={"ids": [a["id"], b["id"]], "action": "move", "shift_days": 1}))
    items = body(client.get("/task/list", headers=headers, params={"view": "range", "start": _day(4), "end": _day(4)}))["items"]
    assert len(items) == 2 and not _overlaps(items)


# ---------------------------------------------------------------- 一键推迟
def test_postpone_tomorrow_records_history_and_respects_deadline(client, register):
    headers, _ = register()
    task = _task(client, headers, title="线代习题", due_date=_day(0), start_time="10:00", duration_minutes=45,
                 deadline=_day(2))
    data = body(client.post(f"/task/postpone/{task['id']}", headers=headers, json={"target": "tomorrow"}))
    assert data["task"]["due_date"] == _day(1) and data["task"]["start_time"] == "10:00"
    assert data["task"]["postpone_count"] == 1 and data["before"] == {"due_date": _day(0), "start_time": "10:00"}
    history = body(client.get(f"/task/postpones/{task['id']}", headers=headers))
    assert history["postpone_count"] == 1 and history["first_due_date"] == _day(0)
    assert history["items"][0]["from_date"] == _day(0) and history["items"][0]["days"] == 1

    body(client.post(f"/task/postpone/{task['id']}", headers=headers, json={"target": "date", "date": _day(5)}), 422)
    body(client.post(f"/task/postpone/{task['id']}", headers=headers, json={"target": "date"}), 422)

    # 改回原来的日期 = 撤销：抵消刚才那次推迟
    body(client.put(f"/task/update/{task['id']}", headers=headers, json={"due_date": _day(0), "start_time": "10:00"}))
    again = body(client.get(f"/task/postpones/{task['id']}", headers=headers))
    assert again["postpone_count"] == 0 and again["items"] == []


def test_postpone_untimed_keeps_untimed_and_later_gets_a_slot(client, register):
    headers, _ = register()
    loose = _task(client, headers, title="整理笔记", due_date=_day(0), duration_minutes=30)
    data = body(client.post(f"/task/postpone/{loose['id']}", headers=headers, json={"target": "tomorrow"}))
    assert data["task"]["due_date"] == _day(1) and data["task"]["start_time"] is None
    later = body(client.post(f"/task/postpone/{loose['id']}", headers=headers, json={"target": "later"}))
    # 今天还有空位就排今天，夜里没有空位时顺延到明天
    assert later["task"]["due_date"] in (_day(0), _day(1)) and later["task"]["start_time"]


def test_postpone_fails_when_nothing_fits(client, register):
    headers, _ = register()
    huge = _task(client, headers, title="通宵复习", due_date=_day(0), start_time="08:00", duration_minutes=300, deadline=_day(0))
    # 今天稍后一定要找空闲段；最长的空闲段只有 4 小时，截止日又是今天，排不下
    response = client.post(f"/task/postpone/{huge['id']}", headers=headers, json={"target": "later"})
    assert response.status_code == 409 and "拆小" in response.json()["message"]
    done = _task(client, headers, title="已完成", due_date=_day(0))
    body(client.put(f"/task/complete/{done['id']}", headers=headers))
    body(client.post(f"/task/postpone/{done['id']}", headers=headers, json={"target": "tomorrow"}), 409)


# ---------------------------------------------------------------- 健康度
def _postpones(user_id: int, task_ids, days: int):
    db = SessionLocal()
    try:
        for task_id in task_ids:
            db.add(TaskPostpone(user_id=user_id, task_id=task_id, from_date=_day(-days), to_date=_day(0), days=days,
                                kind="postpone", event_date=timeutil.today()))
        db.commit()
    finally:
        db.close()


def test_health_levels(client, register):
    headers, user = register()
    assert body(client.get("/day/health", headers=headers))["level"] == "ok"

    tasks = [_task(client, headers, title=f"任务{i}", due_date=_day(1), duration_minutes=30) for i in range(7)]
    ids = [t["id"] for t in tasks]
    # 一个任务推迟 10 天：只到"提醒"，单个任务最多计 3 天，不会直接变成"需要调整"
    _postpones(user["id"], ids[:1], 10)
    data = body(client.get("/day/health", headers=headers))
    assert data["level"] == "notice" and data["stats"]["postponed_days"] == 10
    assert "危险" not in data["message"]

    # 7 个任务各推迟 3 天：按上限算也有 21 任务·天，涉及 7 个任务 → 需要调整
    _postpones(user["id"], ids[1:], 3)
    data = body(client.get("/day/health", headers=headers))
    assert data["level"] == "adjust" and any(r["code"] == "postponed_many" for r in data["reasons"])


def test_health_multi_postpone_and_late_deadline(client, register):
    headers, _ = register()
    task = _task(client, headers, title="论文初稿", due_date=_day(0), duration_minutes=60)
    db = SessionLocal()
    try:
        db.get(StudyTask, task["id"]).postpone_count = 3
        db.commit()
    finally:
        db.close()
    data = body(client.get("/day/health", headers=headers))
    assert data["level"] == "notice" and any(r["code"] == "multi" for r in data["reasons"])

    late = _task(client, headers, title="过了截止", duration_minutes=30)
    _set_due(late["id"], _day(-3))
    db = SessionLocal()
    try:
        db.get(StudyTask, late["id"]).deadline = _day(-1)
        db.commit()
    finally:
        db.close()
    data = body(client.get("/day/health", headers=headers))
    assert data["level"] == "adjust" and any(r["code"] == "late" for r in data["reasons"])
    prompt = body(client.get("/day/health/ai-prompt", headers=headers))["prompt"]
    assert "过了截止" in prompt and "论文初稿" in prompt and "未来 7 天" in prompt


def test_health_infeasible_before_deadline(client, register):
    headers, _ = register()
    # 默认每天 180 分钟；明天截止的任务一共 8 小时，今天 + 明天排不下
    for i in range(4):
        _task(client, headers, title=f"赶工{i}", due_date=_day(0), duration_minutes=120, deadline=_day(1))
    data = body(client.get("/day/health", headers=headers))
    assert data["level"] == "adjust" and any(r["code"] == "infeasible" for r in data["reasons"])


# ---------------------------------------------------------------- 自动分散 / 减负
def test_spread_preview_commit_and_undo(client, register):
    headers, _ = register()
    ids = []
    for i in range(6):
        task = _task(client, headers, title=f"逾期{i}", duration_minutes=60)
        _set_due(task["id"], _day(-1 - i), "19:00", 60)
        ids.append(task["id"])
    preview = body(client.get("/task/spread/preview", headers=headers))
    assert preview["cap_minutes"] == 180 and len(preview["items"]) == 6
    per_day = {}
    for item in preview["items"]:
        per_day.setdefault(item["date"], []).append(item)
    assert all(sum(i["minutes"] for i in v) <= 180 for v in per_day.values())
    assert len(per_day) >= 2, "平均分到多天，不堆在同一天"
    assert all(not _overlaps([{**i, "end_time": timeutil.minutes_to_hm(timeutil.hm_to_minutes(i["start_time"]) + i["minutes"])}
                              for i in v]) for v in per_day.values())

    items = [{"id": i["task_id"], "due_date": i["date"], "start_time": i["start_time"]} for i in preview["items"]]
    done = body(client.post("/task/schedule", headers=headers, json={"items": items, "kind": "spread"}))
    assert len(done["before"]) == 6 and all(t["postpone_count"] == 1 for t in done["tasks"])
    undo = body(client.post("/task/schedule", headers=headers, json={"items": done["before"], "kind": "undo"}))
    assert all(t["postpone_count"] == 0 and t["overdue"] for t in undo["tasks"])


def test_lighten_and_move_to_inbox(client, register):
    headers, _ = register()
    stale = _task(client, headers, title="可有可无", priority=1, duration_minutes=30)
    _set_due(stale["id"], _day(-9))
    important = _task(client, headers, title="重要的", priority=3, duration_minutes=30)
    _set_due(important["id"], _day(-9))
    data = body(client.get("/task/lighten", headers=headers))
    assert [t["id"] for t in data["items"]] == [stale["id"]] and data["items"][0]["reason"].startswith("逾期")
    moved = body(client.post("/task/schedule", headers=headers, json={"items": [{"id": stale["id"], "due_date": None}], "kind": "inbox"}))
    assert moved["tasks"][0]["due_date"] is None and moved["tasks"][0]["postpone_count"] == 0


# ---------------------------------------------------------------- 打卡口径 / 补签池
def test_checkin_requires_task_age_and_duration(client, register):
    headers, user = register()
    fresh = _task(client, headers, title="刚建的", due_date=_day(0), duration_minutes=30)
    reward = body(client.put(f"/task/complete/{fresh['id']}", headers=headers))["reward"]
    assert reward["streak"]["active_today"] is False, "建完马上勾掉不算打卡"
    short = _task(client, headers, title="太短的", due_date=_day(0), duration_minutes=5)
    age_tasks(short["id"])
    assert body(client.put(f"/task/complete/{short['id']}", headers=headers))["reward"]["streak"]["active_today"] is False
    real = _task(client, headers, title="正经任务", due_date=_day(0), duration_minutes=30)
    age_tasks(real["id"])
    assert body(client.put(f"/task/complete/{real['id']}", headers=headers))["reward"]["checked_in_now"] is True

    # 1.4 以前完成的任务（checkin_ok 为空）照旧算打卡
    db = SessionLocal()
    try:
        db.add(StudyTask(user_id=user["id"], title="旧任务", completed=True, status="completed",
                         completed_at=timeutil.combine(timeutil.today() - timedelta(days=1), "10:00")))
        db.commit()
        assert gamification.streak_info(db, user["id"])["current"] == 2
    finally:
        db.close()
    assert "创建满 10 分钟" in body(client.get("/study/stats", headers=headers))["streak"]["rule"]["text"]


def test_freeze_pool_max_two(client, register):
    _, user = register()
    _study(user["id"], range(-21, 0))
    db = SessionLocal()
    try:
        u = db.get(User, user["id"])
        gamification.settle_freezes(db, u)
        db.commit()
        assert db.get(User, user["id"]).streak_freezes == 2, "21 天只发到 2 张"
    finally:
        db.close()


# ---------------------------------------------------------------- 复苏模式
def test_recovery_after_streak_break_repairs_streak(client, register):
    headers, user = register()
    _study(user["id"], [-4, -3, -2])  # 连续 3 天，昨天断了
    status = body(client.get("/study/recovery", headers=headers))
    assert status["active"] and status["reason"] == "streak_break" and status["xp"] == 50
    assert status["repair"]["possible"] and status["repair"]["days"] == [_day(-1)]
    assert [s["done"] for s in status["steps"]] == [False, False, False]
    assert "天没" not in status["text"], "不展示失败数据"

    body(client.post("/study/record", headers=headers, json={"duration_minutes": 10}))
    task = _task(client, headers, title="最小的任务", due_date=_day(0), duration_minutes=15)
    assert body(client.get("/study/recovery", headers=headers))["steps"][1]["task"]["id"] == task["id"]
    age_tasks(task["id"])
    reward = body(client.put(f"/task/complete/{task['id']}", headers=headers))["reward"]
    assert reward["recovery"] is None, "第三步还没做"

    done = body(client.post("/study/recovery/week-viewed", headers=headers))
    assert done["reward"]["recovery"] == {"completed": True, "xp": 50, "repaired_days": 1}
    assert done["reward"]["streak"]["current"] == 5, "3 + 修复的 1 天 + 今天"
    assert "comeback" in {a["code"] for a in done["reward"]["new_achievements"]}
    assert done["recovery"]["completed"] is True and done["recovery"]["repair"]["used_this_month"] is True

    # 坚持系列只算真实学习日：修复的那天不算
    db = SessionLocal()
    try:
        assert gamification._metrics(db, user["id"])["real_streak"] == 3
        # 14 天内不再发回归经验
        assert recovery._xp_available(db, db.get(User, user["id"]), timeutil.today() + timedelta(days=5)) is False
        assert recovery._xp_available(db, db.get(User, user["id"]), timeutil.today() + timedelta(days=14)) is True
    finally:
        db.close()


def test_recovery_inactive_and_manual(client, register):
    headers, user = register()
    assert body(client.get("/study/recovery", headers=headers)) == {"active": False}, "新用户不进入复苏"
    started = body(client.post("/study/recovery/start", headers=headers))
    assert started["active"] and started["reason"] == "manual" and not started["repair"]["possible"]

    other, other_user = register()
    _study(other_user["id"], [-6, -5])
    status = body(client.get("/study/recovery", headers=other))
    assert status["reason"] == "inactive" and status["repair"]["possible"] is False


def test_fresh_start_kinds(client, register):
    _, user = register()
    db = SessionLocal()
    try:
        u = db.get(User, user["id"])
        today = timeutil.today()
        monday = today - timedelta(days=today.weekday()) + timedelta(days=7)
        if monday.day <= 3:
            monday += timedelta(days=7)
        assert recovery.fresh_start(db, u, monday)["kind"] == "week"
        first = (today.replace(day=1) + timedelta(days=32)).replace(day=2)
        if first.weekday() == 0:
            first = first.replace(day=3)
        assert recovery.fresh_start(db, u, first)["kind"] == "month"
        u.semester_start = monday.isoformat()
        assert recovery.fresh_start(db, u, monday + timedelta(days=2))["kind"] == "semester"
        u.semester_start = None
        db.add(Exam(user_id=u.id, title="高数期末", subject="高等数学", exam_date=(monday + timedelta(days=8)).isoformat()))
        db.flush()
        assert recovery.fresh_start(db, u, monday + timedelta(days=10))["kind"] == "exam_end"
        db.rollback()
    finally:
        db.close()


# ---------------------------------------------------------------- 成就
def test_achievement_catalog_structure():
    codes = [a.code for a in gamification.ACHIEVEMENTS]
    assert len(codes) == len(set(codes))
    # 1.3 的成就全部保留，门槛一致的沿用为系列的一、二阶
    for old in ("first_task", "task_10", "task_50", "first_focus", "focus_10h", "focus_50h", "marathon", "early_bird",
                "streak_3", "streak_7", "streak_30", "goal_5", "planner", "ai_planner", "importer"):
        assert old in gamification.ACHIEVEMENT_MAP
    assert gamification.ACHIEVEMENT_MAP["focus_10h"].tier == 1 and gamification.ACHIEVEMENT_MAP["focus_50h"].target == 3000
    assert [a.tier for a in gamification.ACHIEVEMENTS if a.series == "days"] == [1, 2, 3, 4, 5]
    assert [a.tier for a in gamification.ACHIEVEMENTS if a.series == "streak"] == [1, 2, 3]
    assert 8 <= sum(1 for a in gamification.ACHIEVEMENTS if a.hidden) <= 12
    assert "night" not in " ".join(codes) and all("23" not in a.description for a in gamification.ACHIEVEMENTS)


def test_stats_achievements_hidden_next_goal_and_rarity(client, register):
    headers, _ = register()
    gamification._rarity_cache.clear()
    stats = body(client.get("/study/stats", headers=headers))
    by_code = {a["code"]: a for a in stats["achievements"]}
    assert by_code["days_7"]["series_name"] == "学习天数" and by_code["days_7"]["tier_name"] == "铜"
    secret = by_code["deep_focus"]
    assert secret["title"] == "隐藏成就" and secret["progress"] is None and secret["target"] is None
    assert by_code["first_task"]["kind"] == "memorial"
    rarity = by_code["first_task"]["rarity"]
    # 活跃用户少于 30 人时显示三档，否则显示百分比（整套测试跑下来测试库里的用户会超过 30 人）
    assert rarity["label"] in ("还没有人获得", "常见", "少见", "稀有") or rarity["label"].endswith("% 的用户获得")
    assert rarity["tier"] in ("common", "uncommon", "rare")
    assert {s["key"] for s in stats["series"]} == set(gamification.SERIES)
    assert stats["next_goal"] and stats["next_goal"]["text"]
    assert stats["recovery"] == {"active": False} and stats["showcase"] == []


def test_series_and_hidden_unlock(client, register):
    headers, user = register()
    _study(user["id"], range(-7, 0))
    reward = body(client.post("/study/record", headers=headers, json={"duration_minutes": 90}))["reward"]
    codes = {a["code"] for a in reward["new_achievements"]}
    assert {"days_7", "streak_7", "deep_focus"} <= codes
    deep = next(a for a in reward["new_achievements"] if a["code"] == "deep_focus")
    assert deep["title"] == "深度专注", "解锁后揭晓名称"


def test_old_achievement_not_rewarded_twice(client, register):
    headers, user = register()
    db = SessionLocal()
    try:
        db.add(UserAchievement(user_id=user["id"], code="focus_10h", unlocked_at=timeutil.now()))
        db.add(XpEvent(user_id=user["id"], amount=50, reason="achievement", ref="focus_10h", event_date=timeutil.today()))
        db.commit()
    finally:
        db.close()
    _study(user["id"], [-1], minutes=600)
    reward = body(client.post("/study/record", headers=headers, json={"duration_minutes": 5}))["reward"]
    assert "focus_10h" not in {a["code"] for a in reward["new_achievements"]}
    db = SessionLocal()
    try:
        assert db.query(XpEvent).filter_by(user_id=user["id"], reason="achievement", ref="focus_10h").count() == 1
    finally:
        db.close()


def test_ontime_and_exam_prep_series(client, register):
    headers, user = register()
    exam = body(client.post("/exams", headers=headers, json={"title": "高数期末", "subject": "高等数学",
                                                             "exam_date": _day(10)}))
    plan = body(client.post("/study-plans", headers=headers, json={"title": "高数冲刺", "start_date": _day(0),
                                                                    "end_date": _day(5), "exam_id": exam["id"]}))["plan"]
    assert plan["exam_id"] == exam["id"]
    task = _task(client, headers, title="刷题", plan_id=plan["id"], due_date=_day(1), duration_minutes=30)
    reward = body(client.put(f"/task/complete/{task['id']}", headers=headers))["reward"]
    assert "exam_1" in {a["code"] for a in reward["new_achievements"]} and "plans_1" in {a["code"] for a in reward["new_achievements"]}
    db = SessionLocal()
    try:
        metrics = gamification._metrics(db, user["id"])
        assert metrics["ontime_tasks"] == 1 and metrics["exam_preps"] == 1
    finally:
        db.close()
    body(client.put(f"/study-plans/{plan['id']}", headers=headers, json={"exam_id": 0}))
    assert body(client.get(f"/study-plans/{plan['id']}", headers=headers))["exam_id"] is None
    body(client.post("/study-plans", headers=headers, json={"title": "别人的考试", "exam_id": 999999}), 404)


def test_link_exam_by_subject(client, register):
    headers, user = register()
    body(client.post("/exams", headers=headers, json={"title": "期末", "subject": "离散数学", "exam_date": _day(20)}))
    db = SessionLocal()
    try:
        plan = StudyPlan(user_id=user["id"], title="离散数学复习", end_date=_day(15))
        db.add(plan)
        db.flush()
        link_exam(db, db.get(User, user["id"]), plan)
        assert plan.exam_id is not None
        late = StudyPlan(user_id=user["id"], title="离散数学复习", end_date=_day(25))
        db.add(late)
        db.flush()
        link_exam(db, db.get(User, user["id"]), late)
        assert late.exam_id is None, "计划在考试之后才结束，不关联"
        db.rollback()
    finally:
        db.close()


def test_showcase_and_group_badges(client, register):
    headers, user = register()
    body(client.put("/study/showcase", headers=headers, json={"codes": ["first_task"]}), 422)
    task = _task(client, headers, title="第一件事", due_date=_day(0))
    body(client.put(f"/task/complete/{task['id']}", headers=headers))
    data = body(client.put("/study/showcase", headers=headers, json={"codes": ["first_task"]}))
    assert data["showcase"] == [{"code": "first_task", "title": "初出茅庐", "icon": "lucide:sprout", "tier": 0}]
    body(client.put("/study/showcase", headers=headers, json={"codes": ["a", "b", "c", "d"]}), 422)
    assert body(client.get("/study/stats", headers=headers))["showcase"][0]["code"] == "first_task"

    group = body(client.post("/groups", headers=headers, json={"name": "自习小队"}))
    friend, _ = register()
    body(client.post("/groups/join", headers=friend, json={"invite_code": group["invite_code"]}))
    board = body(client.get(f"/groups/{group['id']}", headers=friend))["leaderboard"]
    mine = next(e for e in board["entries"] if e["user_id"] == user["id"])
    assert mine["badges"][0]["code"] == "first_task"
    body(client.put("/study/showcase", headers=headers, json={"codes": []}))
    assert body(client.get("/study/stats", headers=headers))["showcase"] == []


# ---------------------------------------------------------------- 30 天免登录
def test_remember_login_30_days_and_logout_all_still_works(client, register):
    import jwt

    from app.core.config import settings

    def claims(token):
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])

    headers, user = register()
    email = user["email"]
    short = body(client.post("/auth/login", json={"identifier": email, "password": "secret123"}))
    assert short["expires_in"] == settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60 and short["remember"] is False and not claims(short["access_token"])["rem"]
    long = body(client.post("/auth/login", json={"identifier": email, "password": "secret123", "remember": True}))
    assert long["expires_in"] == 30 * 24 * 3600 and claims(long["access_token"])["rem"] is True
    auth = {"Authorization": f"Bearer {long['access_token']}"}

    # 续期带上选择，仍是 30 天；不带就是普通时长（旧客户端）
    assert body(client.post("/auth/refresh", headers=auth, json={"remember": True}))["expires_in"] == 30 * 24 * 3600
    assert body(client.post("/auth/refresh", headers=auth))["expires_in"] == settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60

    # 退出所有设备：当前设备换发的新凭证沿用 30 天，旧凭证全部失效
    fresh = body(client.post("/users/me/logout-all", headers=auth))
    assert fresh["remember"] is True
    assert client.get("/users/me", headers=auth).status_code == 401
    assert client.get("/users/me", headers={"Authorization": f"Bearer {fresh['access_token']}"}).status_code == 200
