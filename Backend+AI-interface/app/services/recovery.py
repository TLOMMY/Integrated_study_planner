# -*- coding: utf-8 -*-
"""
复苏模式（回归三步）与"新的开始"入口。

什么时候进入复苏（满足任一）：
- 断签：连续学习过 2 天以上，之后有 1–2 天没打卡、也没被补签卡补上；
- 连续 3 天及以上没打卡；
- 用户在健康度提示里选了"先从小事开始"（POST /recovery/start）。
是否处于复苏只看"今天以前"的记录，所以今天做完第一步以后状态不会变；复苏只针对当天，明天打过卡就自然结束。

回归三步：专注 10 分钟、完成 1 个任务（推荐预计时长最短的）、看一眼本周安排（要用户点一下）。
三步做完：获得"重新出发"徽章（隐藏成就 comeback）和固定 50 XP（每 14 天最多一次）；
断签后 2 天内做完，还能把断掉的天补回来（kind=repaired，不耗补签卡，每月 1 次）。
提示语只说现在能做什么，不展示"你已经几天没学习"这类失败数据。
"""

from datetime import date, timedelta
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core import timeutil
from app.models import Exam, Recovery, StreakFreeze, StudyTask, User, XpEvent
from app.services import gamification
from app.services.tasks import task_to_dict, visible_tasks

RECOVERY_FOCUS = 10
RECOVERY_XP = 50
RECOVERY_XP_EVERY = 14
REPAIR_MAX_GAP = 2
INACTIVE_DAYS = 3
STREAK_MIN_RUN = 2

REASON_TEXT = {
    "streak_break": "连续记录断了一下，做完这三件小事就能接着来",
    "inactive": "好久不见，先从三件小事开始",
    "manual": "先从三件小事开始，慢慢找回节奏",
}


def _gap_info(db: Session, user: User, today: date) -> Optional[dict]:
    """今天以前最近一次学习（含补签补上的日子）、之后缺了几天、那一段连续了几天。"""
    studied = gamification.active_days(db, user.id)
    covered = studied | gamification.plan_freezes(db, user.id, today, studied).used
    before = [d for d in covered if d < today]
    if not before:
        return None
    last = max(before)
    run, cursor = 0, last
    while cursor in covered:
        run += 1
        cursor -= timedelta(days=1)
    return {"last": last, "gap": (today - last).days - 1, "run": run}


def _auto_reason(info: Optional[dict]) -> Optional[str]:
    if not info or info["gap"] < 1:
        return None
    if info["gap"] >= INACTIVE_DAYS:
        return "inactive"
    return "streak_break" if info["run"] >= STREAK_MIN_RUN else None


def _smallest_task(db: Session, user: User, today: date) -> Optional[StudyTask]:
    key = today.isoformat()
    return (visible_tasks(db.query(StudyTask).filter(
        StudyTask.user_id == user.id, StudyTask.completed.is_(False),
        (StudyTask.due_date.is_(None)) | (StudyTask.due_date <= key)))
        .order_by(StudyTask.duration_minutes.asc(), StudyTask.priority.desc(), StudyTask.id.asc()).first())


def _xp_available(db: Session, user: User, today: date) -> bool:
    since = today - timedelta(days=RECOVERY_XP_EVERY - 1)
    return db.query(XpEvent.id).filter(XpEvent.user_id == user.id, XpEvent.reason == "recovery",
                                       XpEvent.event_date >= since).first() is None


def _repaired_this_month(db: Session, user: User, today: date) -> bool:
    month = today.strftime("%Y-%m")
    return db.query(Recovery.id).filter(Recovery.user_id == user.id, Recovery.repaired_days > 0,
                                        Recovery.day.like(f"{month}-%")).first() is not None


def status(db: Session, user: User, today: Optional[date] = None) -> dict:
    today = today or timeutil.today()
    key = today.isoformat()
    row = db.query(Recovery).filter(Recovery.user_id == user.id, Recovery.day == key).first()
    info = _gap_info(db, user, today)
    reason = row.reason if row else _auto_reason(info)
    if not reason:
        return {"active": False}

    focus = gamification.focus_minutes_by_day(db, user.id, since=today).get(key, 0)
    done_today = db.query(func.count(StudyTask.id)).filter(
        StudyTask.user_id == user.id, StudyTask.completed.is_(True),
        StudyTask.completed_at >= timeutil.combine(today, "00:00")).scalar() or 0
    smallest = _smallest_task(db, user, today) if not done_today else None
    steps = [
        {"key": "focus", "title": f"专注 {RECOVERY_FOCUS} 分钟", "done": focus >= RECOVERY_FOCUS,
         "hint": f"今天已专注 {focus} 分钟" if focus else "比平常的 25 分钟短一些", "minutes": RECOVERY_FOCUS},
        {"key": "task", "title": "完成 1 个最小的任务", "done": done_today >= 1,
         "hint": f"推荐：{smallest.title}（约 {int(smallest.duration_minutes or 0)} 分钟）" if smallest else "任何一个任务都行",
         "task": task_to_dict(smallest, today) if smallest else None},
        {"key": "week", "title": "看一眼本周安排", "done": bool(row and row.week_viewed_at),
         "hint": "排得太满的话，可以一键自动分散"},
    ]
    gap_days = []
    if reason == "streak_break" and info and 1 <= info["gap"] <= REPAIR_MAX_GAP:
        gap_days = [(info["last"] + timedelta(days=i)).isoformat() for i in range(1, info["gap"] + 1)]
    used_month = _repaired_this_month(db, user, today)
    completed = bool(row and row.completed_at)
    return {
        "active": True,
        "date": key,
        "reason": reason,
        "text": REASON_TEXT.get(reason, REASON_TEXT["manual"]),
        "steps": steps,
        "done_count": sum(1 for s in steps if s["done"]),
        "completed": completed,
        "xp": int(row.xp or 0) if completed else (RECOVERY_XP if _xp_available(db, user, today) else 0),
        "repair": {
            "possible": bool(gap_days) and not used_month and not completed,
            "days": gap_days,
            "used_this_month": used_month,
            "repaired_days": int(row.repaired_days or 0) if row else 0,
        },
    }


def _ensure_row(db: Session, user: User, day: str, reason: str) -> Recovery:
    row = db.query(Recovery).filter(Recovery.user_id == user.id, Recovery.day == day).first()
    if row is None:
        row = Recovery(user_id=user.id, day=day, reason=reason)
        db.add(row)
        db.flush()
    return row


def start(db: Session, user: User) -> dict:
    """用户主动选择"先从小事开始"。已经处于复苏时沿用原来的原因。"""
    current = status(db, user)
    _ensure_row(db, user, timeutil.today().isoformat(), current.get("reason") or "manual")
    return status(db, user)


def mark_week_viewed(db: Session, user: User) -> dict:
    current = status(db, user)
    if not current["active"]:
        return current
    row = _ensure_row(db, user, current["date"], current["reason"])
    if not row.week_viewed_at:
        row.week_viewed_at = timeutil.now()
        db.flush()
    return status(db, user)


def settle(db: Session, user: User) -> Optional[dict]:
    """三步都做完时落库：发 XP、修复连续天数。由 RewardTracker.finish 在每次写操作后调用。"""
    current = status(db, user)
    if not current["active"] or current["completed"] or current["done_count"] < len(current["steps"]):
        return None
    row = _ensure_row(db, user, current["date"], current["reason"])
    row.completed_at = timeutil.now()
    xp = gamification.award(db, user.id, RECOVERY_XP, "recovery", current["date"]) if current["xp"] else 0
    row.xp = xp
    repaired = 0
    if current["repair"]["possible"]:
        for day in current["repair"]["days"]:
            db.add(StreakFreeze(user_id=user.id, day=day, kind="repaired"))
            repaired += 1
        row.repaired_days = repaired
    db.flush()
    return {"completed": True, "xp": xp, "repaired_days": repaired}


# ---------------------------------------------------------------- 新的开始
def fresh_start(db: Session, user: User, today: Optional[date] = None) -> Optional[dict]:
    """
    周一、月初、开学第一周、考试结束、隔了很久回来时，成长页给一个"新的开始"入口。
    key 用于前端记住"这一次已经看过 / 关掉了"。
    """
    today = today or timeutil.today()
    semester = timeutil.parse_date(user.semester_start)
    if semester and semester <= today < semester + timedelta(days=7):
        return {"kind": "semester", "key": f"semester:{semester.isoformat()}", "title": "新学期开始了",
                "text": "新的学期，给自己定一个小目标吧"}
    recent = (db.query(Exam.exam_date).filter(Exam.user_id == user.id,
                                              Exam.exam_date >= (today - timedelta(days=3)).isoformat(),
                                              Exam.exam_date < today.isoformat())
              .order_by(Exam.exam_date.desc()).first())
    if recent:
        upcoming = db.query(Exam.id).filter(Exam.user_id == user.id, Exam.exam_date >= today.isoformat(),
                                            Exam.exam_date <= (today + timedelta(days=6)).isoformat()).first()
        if not upcoming:
            return {"kind": "exam_end", "key": f"exam_end:{recent[0]}", "title": "考试结束了",
                    "text": "辛苦了。休息一下，再给接下来的日子定个新节奏"}
    studied = [d for d in gamification.active_days(db, user.id) if d < today]
    if studied and (today - max(studied)).days > 7:
        return {"kind": "long_break", "key": f"long_break:{today.isoformat()}", "title": "欢迎回来",
                "text": "新的开始，先从一件小事做起"}
    if today.day <= 3:
        return {"kind": "month", "key": f"month:{today.strftime('%Y-%m')}", "title": f"{today.month} 月开始了",
                "text": "新的一个月，重新出发"}
    if today.weekday() == 0:
        return {"kind": "week", "key": f"week:{today.isoformat()}", "title": "新的一周，重新开始",
                "text": "这周从今天开始，先定一件今天要做的小事"}
    return None
