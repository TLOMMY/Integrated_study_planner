# -*- coding: utf-8 -*-
"""
每日任务、月度挑战、学期限定成就。进度都从当天 / 当月 / 本学期的专注和任务记录现算。

每日任务：成长页顶部三项，零点刷新。
- 第一项（专注）：目标取"每日目标"和"近 7 天日均专注 × 1.1"中较小的，最少 10、最多 120 分钟；
- 第二项（计划）：按时完成今天排定的任务（今天排了 2 个以上就是 2 个），今天没排任务时改成"完成 1 个任务"；
- 第三项（轮换）：从当天可做的几项里挑一项，每天可以换一次（做完以后不能换）。
每项完成给 10 XP；三项都完成可以开宝箱，10–30 XP 随机。宝箱不掉断签保护卡。

月度挑战：本月专注达到"上个月专注 × 1.1"（最少 5 小时，取整到 10 分钟），给 50 XP。只和自己比。

学期限定成就：按"学期设置"里的开学日算本学期（开学日起 总周数 + 2 周），每学期一套，code 为 term:<开学日>:<key>。
学期结束后没拿到的变成灰色纪念、不能再获得；内容写在 TERM_ACHIEVEMENTS，之后每学期可以换。
"""

import hashlib
import math
import random
from datetime import date, timedelta
from typing import List, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core import timeutil
from app.core.errors import ApiError
from app.models import DailyQuest, Exam, FocusRecord, StudyPlan, StudyTask, User, UserAchievement, XpEvent
from app.services import gamification

QUEST_XP = 10
CHEST_MIN, CHEST_MAX = 10, 30
FOCUS_QUEST_MIN, FOCUS_QUEST_MAX = 10, 120
SESSION_MIN = 5

ROTATIONS = {
    "exam_review": {"title": "复习一次 7 天内要考的科目", "icon": "lucide:graduation-cap"},
    "no_distraction": {"title": "开着防切出，完成一个没切出的番茄", "icon": "lucide:leaf"},
    "clear_inbox": {"title": "清空收集箱（排上日期或完成）", "icon": "lucide:inbox"},
    "two_sessions": {"title": "完成 2 次专注", "icon": "lucide:timer"},
    "morning": {"title": "上午 10 点前开始一次专注", "icon": "lucide:sunrise"},
}


# ---------------------------------------------------------------- 当天的数据
def _today_focus(db: Session, user_id: int, day: date) -> List[FocusRecord]:
    return db.query(FocusRecord).filter(FocusRecord.user_id == user_id, FocusRecord.record_date == day.isoformat()).all()


def _focus_target(db: Session, user: User, day: date) -> int:
    since = day - timedelta(days=7)
    week = int(db.query(func.coalesce(func.sum(FocusRecord.duration_minutes), 0))
               .filter(FocusRecord.user_id == user.id, FocusRecord.record_date >= since.isoformat(),
                       FocusRecord.record_date < day.isoformat()).scalar() or 0)
    goal = int(user.daily_goal_minutes or 60)
    habit = math.ceil(week / 7 * 1.1 / 5) * 5 if week else goal
    return max(FOCUS_QUEST_MIN, min(goal, habit, FOCUS_QUEST_MAX))


def _due_today(db: Session, user_id: int, day: date) -> List[StudyTask]:
    from app.services.tasks import visible_tasks

    return visible_tasks(db.query(StudyTask).filter(StudyTask.user_id == user_id,
                                                    StudyTask.due_date == day.isoformat())).all()


def _exam_subjects(db: Session, user_id: int, day: date) -> List[str]:
    rows = db.query(Exam.subject).filter(Exam.user_id == user_id, Exam.exam_date >= day.isoformat(),
                                         Exam.exam_date <= (day + timedelta(days=7)).isoformat()).all()
    return [s.strip() for (s,) in rows if s and s.strip()]


def _inbox_count(db: Session, user_id: int) -> int:
    from app.services.tasks import visible_tasks

    return visible_tasks(db.query(StudyTask).filter(StudyTask.user_id == user_id, StudyTask.completed.is_(False),
                                                    StudyTask.due_date.is_(None))).count()


def _available(db: Session, user_id: int, day: date) -> List[str]:
    codes = ["two_sessions", "no_distraction", "morning"]
    if _exam_subjects(db, user_id, day):
        codes.insert(0, "exam_review")
    if _inbox_count(db, user_id):
        codes.append("clear_inbox")
    return codes


def _pick(user_id: int, day: date, codes: List[str]) -> str:
    seed = int(hashlib.md5(f"{user_id}:{day.isoformat()}".encode()).hexdigest()[:8], 16)
    return codes[seed % len(codes)]


def _row(db: Session, user: User, day: date) -> DailyQuest:
    row = db.query(DailyQuest).filter(DailyQuest.user_id == user.id, DailyQuest.day == day.isoformat()).first()
    if row is None:
        row = DailyQuest(user_id=user.id, day=day.isoformat(), rotation=_pick(user.id, day, _available(db, user.id, day)))
        db.add(row)
        db.flush()
    return row


def _rotation_progress(db: Session, user: User, code: str, day: date, focus: List[FocusRecord]) -> tuple:
    from app.services import aliases

    if code == "exam_review":
        subjects = _exam_subjects(db, user.id, day)
        texts = [r.subject or "" for r in focus if int(r.duration_minutes or 0) >= SESSION_MIN]
        start = timeutil.combine(day, "00:00")
        texts += [t.subject or t.title or "" for t in db.query(StudyTask).filter(
            StudyTask.user_id == user.id, StudyTask.completed.is_(True), StudyTask.completed_at >= start)]
        done = any(aliases.matches(s, texts) for s in subjects)
        return int(done), 1
    if code == "no_distraction":
        n = db.query(func.count(XpEvent.id)).filter(XpEvent.user_id == user.id, XpEvent.event_date == day,
                                                    XpEvent.reason == "no_distraction").scalar() or 0
        return min(1, n), 1
    if code == "clear_inbox":
        return int(_inbox_count(db, user.id) == 0), 1
    if code == "morning":
        return int(any(r.started_at and r.started_at.hour < 10 and int(r.duration_minutes or 0) >= SESSION_MIN
                       for r in focus)), 1
    sessions = sum(1 for r in focus if int(r.duration_minutes or 0) >= SESSION_MIN)
    return min(2, sessions), 2


def quests_view(db: Session, user: User, day: Optional[date] = None) -> dict:
    day = day or timeutil.today()
    row = _row(db, user, day)
    focus = _today_focus(db, user.id, day)
    minutes = sum(int(r.duration_minutes or 0) for r in focus)
    target = _focus_target(db, user, day)

    due = _due_today(db, user.id, day)
    if due:
        need = min(2, len(due))
        done = sum(1 for t in due if t.completed and t.completed_at and t.completed_at.date() <= day)
        plan = {"title": f"按时完成 {need} 个排在今天的任务", "value": min(done, need), "target": need}
    else:
        done = gamification.completed_tasks_by_day(db, user.id, since=day).get(day.isoformat(), 0)
        plan = {"title": "完成 1 个任务", "value": min(done, 1), "target": 1}

    value, need = _rotation_progress(db, user, row.rotation, day, focus)
    spec = ROTATIONS[row.rotation]
    items = [
        {"slot": 1, "kind": "focus", "title": f"专注 {target} 分钟", "icon": "lucide:hourglass",
         "value": min(minutes, target), "target": target},
        {"slot": 2, "kind": "plan", "icon": "lucide:list-checks", **plan},
        {"slot": 3, "kind": row.rotation, "title": spec["title"], "icon": spec["icon"], "value": value, "target": need,
         "rotating": True},
    ]
    for item in items:
        item["done"] = item["value"] >= item["target"]
        item["xp"] = QUEST_XP
    options = [c for c in _available(db, user.id, day) if c != row.rotation]
    return {
        "date": day.isoformat(),
        "items": items,
        "all_done": all(i["done"] for i in items),
        "can_swap": not row.swapped and not items[2]["done"] and bool(options),
        "chest": {"opened": row.chest_opened_at is not None, "xp": row.chest_xp, "min": CHEST_MIN, "max": CHEST_MAX},
    }


def settle_quests(db: Session, user: User, day: Optional[date] = None) -> dict:
    """把做完的每日任务的经验发掉（幂等，同一天同一栏只发一次）。"""
    day = day or timeutil.today()
    view = quests_view(db, user, day)
    for item in view["items"]:
        if item["done"]:
            gamification.award(db, user.id, QUEST_XP, "quest", f"{day.isoformat()}:{item['slot']}", on=day)
    return view


def swap(db: Session, user: User) -> dict:
    day = timeutil.today()
    row = _row(db, user, day)
    view = quests_view(db, user, day)
    if not view["can_swap"]:
        raise ApiError(409, "今天已经换过了" if row.swapped else "这一项已经完成，不用换了")
    options = [c for c in _available(db, user.id, day) if c != row.rotation]
    row.rotation = options[0] if len(options) == 1 else _pick(user.id + 7, day, options)
    row.swapped = 1
    db.flush()
    return quests_view(db, user, day)


def open_chest(db: Session, user: User) -> dict:
    day = timeutil.today()
    view = settle_quests(db, user, day)
    row = _row(db, user, day)
    if row.chest_opened_at is not None:
        raise ApiError(409, "今天的宝箱已经开过了")
    if not view["all_done"]:
        raise ApiError(409, "三项每日任务都完成后才能开宝箱")
    row.chest_xp = random.randint(CHEST_MIN, CHEST_MAX)
    row.chest_opened_at = timeutil.now()
    gamification.award(db, user.id, row.chest_xp, "chest", day.isoformat(), on=day)
    db.flush()
    return quests_view(db, user, day)


# ---------------------------------------------------------------- 月度挑战
MONTHLY_XP = 50
MONTHLY_MIN = 300


def _month_minutes(db: Session, user_id: int, first: date, last: date) -> int:
    return int(db.query(func.coalesce(func.sum(FocusRecord.duration_minutes), 0))
               .filter(FocusRecord.user_id == user_id, FocusRecord.record_date >= first.isoformat(),
                       FocusRecord.record_date <= last.isoformat()).scalar() or 0)


def monthly_view(db: Session, user: User, day: Optional[date] = None) -> dict:
    day = day or timeutil.today()
    first = day.replace(day=1)
    prev_last = first - timedelta(days=1)
    last_month = _month_minutes(db, user.id, prev_last.replace(day=1), prev_last)
    target = max(MONTHLY_MIN, math.ceil(last_month * 1.1 / 10) * 10)
    minutes = _month_minutes(db, user.id, first, day)
    key = first.strftime("%Y-%m")
    done_months = db.query(func.count(XpEvent.id)).filter(XpEvent.user_id == user.id, XpEvent.reason == "monthly").scalar()
    return {"month": key, "title": f"{first.month} 月挑战：专注 {round(target / 60, 1):g} 小时",
            "minutes": minutes, "target": target, "last_month_minutes": last_month,
            "progress": min(100, round(minutes / target * 100)), "done": minutes >= target, "xp": MONTHLY_XP,
            "completed_months": int(done_months or 0)}


def settle_monthly(db: Session, user: User) -> None:
    view = monthly_view(db, user)
    if view["done"]:
        gamification.award(db, user.id, MONTHLY_XP, "monthly", view["month"])


# ---------------------------------------------------------------- 学期限定成就
TERM_XP = 60
TERM_ACHIEVEMENTS = [
    {"key": "sprint", "title": "期末冲刺", "description": "最后一场考试前 14 天内专注 20 小时", "icon": "lucide:rocket",
     "target": 20 * 60, "unit": "分钟"},
    {"key": "steady", "title": "学期常驻", "description": "本学期学习 60 天（不要求连续）", "icon": "lucide:calendar-days",
     "target": 60, "unit": "天"},
    {"key": "deep", "title": "百时之功", "description": "本学期累计专注 100 小时", "icon": "lucide:hourglass",
     "target": 100 * 60, "unit": "分钟"},
    {"key": "planner", "title": "步步为营", "description": "本学期完成 5 个学习计划", "icon": "lucide:map",
     "target": 5, "unit": "个"},
]


def _term_window(user: User) -> Optional[tuple]:
    start = timeutil.parse_date(user.semester_start)
    if start is None:
        return None
    end = start + timedelta(weeks=int(user.total_weeks or 20) + 2) - timedelta(days=1)
    return start, end


def _term_values(db: Session, user: User, start: date, end: date) -> dict:
    by_day = gamification.focus_minutes_by_day(db, user.id, since=start)
    in_term = {d: m for d, m in by_day.items() if d <= end.isoformat()}
    studied = {d for d in gamification.active_days(db, user.id) if start <= d <= end}
    last_exam = (db.query(func.max(Exam.exam_date)).filter(Exam.user_id == user.id, Exam.exam_date >= start.isoformat(),
                                                         Exam.exam_date <= end.isoformat()).scalar())
    sprint = 0
    if last_exam:
        lo = (date.fromisoformat(last_exam) - timedelta(days=14)).isoformat()
        sprint = sum(m for d, m in in_term.items() if lo <= d <= last_exam)
    plans = db.query(func.count(StudyPlan.id)).filter(
        StudyPlan.user_id == user.id, StudyPlan.status == "completed", StudyPlan.deleted_at.is_(None),
        StudyPlan.completed_at >= timeutil.combine(start, "00:00"),
        StudyPlan.completed_at <= timeutil.combine(end, "23:59")).scalar() or 0
    return {"sprint": sprint, "steady": len(studied), "deep": sum(in_term.values()), "planner": int(plans),
            "_has_exam": bool(last_exam)}


def term_view(db: Session, user: User, today: Optional[date] = None) -> dict:
    today = today or timeutil.today()
    owned = {code: at for code, at in db.query(UserAchievement.code, UserAchievement.unlocked_at)
             .filter(UserAchievement.user_id == user.id, UserAchievement.code.like("term:%"))}
    window = _term_window(user)
    current = []
    if window:
        start, end = window
        values = _term_values(db, user, start, end)
        ended = today > end
        for spec in TERM_ACHIEVEMENTS:
            code = f"term:{start.isoformat()}:{spec['key']}"
            value = values[spec["key"]]
            item = {"code": code, "title": spec["title"], "description": spec["description"], "icon": spec["icon"],
                    "xp": TERM_XP, "value": min(value, spec["target"]), "target": spec["target"], "unit": spec["unit"],
                    "progress": min(100, round(value / spec["target"] * 100)), "unlocked": code in owned,
                    "unlocked_at": owned[code].isoformat() if owned.get(code) else None, "ended": ended}
            if spec["key"] == "sprint" and not values["_has_exam"]:
                item["hint"] = "导入考试安排后开始计算"
            current.append(item)
    keys = {i["code"] for i in current}
    titles = {s["key"]: s for s in TERM_ACHIEVEMENTS}
    # 以前学期拿到的，留作纪念
    past = []
    for code, at in sorted(owned.items(), key=lambda kv: kv[1] or timeutil.now(), reverse=True):
        if code in keys:
            continue
        _, term, key = code.split(":", 2)
        spec = titles.get(key, {"title": key, "icon": "lucide:award", "description": ""})
        past.append({"code": code, "term": term, "title": spec["title"], "icon": spec["icon"],
                     "description": spec.get("description", ""), "unlocked": True,
                     "unlocked_at": at.isoformat() if at else None})
    return {"term_start": window[0].isoformat() if window else None, "term_end": window[1].isoformat() if window else None,
            "items": current, "past": past, "needs_setup": window is None}


def settle_term(db: Session, user: User) -> List[dict]:
    view = term_view(db, user)
    fresh = []
    for item in view["items"]:
        if item["unlocked"] or item["ended"] or item["value"] < item["target"]:
            continue
        db.add(UserAchievement(user_id=user.id, code=item["code"], unlocked_at=timeutil.now()))
        gamification.award(db, user.id, TERM_XP, "achievement", item["code"])
        fresh.append({"code": item["code"], "title": item["title"], "icon": item["icon"], "xp": TERM_XP,
                      "description": item["description"], "kind": "term"})
    db.flush()
    return fresh


def settle_all(db: Session, user: User) -> List[dict]:
    """完成任务、记录专注后调用：每日任务、月度挑战、学期限定成就一起结算，返回新拿到的学期成就。"""
    settle_quests(db, user)
    settle_monthly(db, user)
    return settle_term(db, user)
