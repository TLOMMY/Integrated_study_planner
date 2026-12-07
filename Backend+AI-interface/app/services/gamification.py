# -*- coding: utf-8 -*-
"""
成长体系：XP / 等级 / 连续打卡 / 每日目标 / 成就 / 排行榜 / 热力图。

所有统计都从 focus_records、study_tasks、xp_events 现算，不存冗余字段，
因此不会出现"缓存的连续天数和真实记录对不上"的问题。
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Set

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.core import timeutil
from app.models import FocusRecord, ImportLog, StreakFreeze, StudyPlan, StudyTask, User, UserAchievement, XpEvent

# ---------------------------------------------------------------- XP 规则
XP_TASK = 10
XP_TASK_HIGH = 15
XP_PER_FOCUS_MINUTE = 1
XP_POMODORO_BONUS = 5
# 开着防切出、整轮一次都没切出的完整番茄，再加一点
XP_NO_DISTRACTION = 3
XP_DAILY_GOAL = 20
XP_PLAN_COMPLETE = 30
FOCUS_XP_DAILY_CAP = 300

# 1.4 任务与计划经验（从 settings.XP_RULES_FROM 起生效，之前完成的照旧规则）：
# 完成任务 = 基础 5 + 预计时长 ÷ 10（最多 +6）；当天前 6 个按全额（按经验流水计数），之后每个 1；创建不满 10 分钟就完成的只给 1。
# 任务关联的专注累计满 10 分钟，另加 3。
XP_TASK_BASE = 5
XP_TASK_BONUS_MAX = 6
XP_TASK_FULL_PER_DAY = 6
XP_TASK_MIN = 1
XP_TASK_QUICK_MINUTES = 10
XP_TASK_FOCUS_LINK = 3
TASK_FOCUS_LINK_MIN = 10
# 学习计划：计划内实际专注每 60 分钟 +10，最低 30、最高 100；创建满 24 小时才给；少于 3 个任务只给 10
XP_PLAN_PER_HOUR = 10
XP_PLAN_MIN = 30
XP_PLAN_MAX = 100
XP_PLAN_SMALL = 10
PLAN_MIN_TASKS = 3
PLAN_MIN_AGE_HOURS = 24


def new_rules(day: date) -> bool:
    from app.core.config import settings

    return day.isoformat() >= settings.XP_RULES_FROM


def task_estimate(task: StudyTask, day: date) -> int:
    """算经验用的时长：关联过专注用实际专注分钟；否则用当天 0 点时的预计时长（当天改过的取改之前的值）。"""
    if int(task.focus_minutes or 0) > 0:
        return int(task.focus_minutes)
    if task.snapshot_date == day.isoformat() and task.estimate_snapshot is not None:
        return int(task.estimate_snapshot)
    return int(task.duration_minutes or 0)


def task_xp(db: Session, user_id: int, task: StudyTask, at: datetime) -> int:
    day = at.date()
    if not new_rules(day):
        return XP_TASK_HIGH if int(task.priority or 0) >= 3 else XP_TASK
    if task.created_at and at - task.created_at < timedelta(minutes=XP_TASK_QUICK_MINUTES):
        return XP_TASK_MIN
    full = db.query(func.count(XpEvent.id)).filter(XpEvent.user_id == user_id, XpEvent.event_date == day,
                                                  XpEvent.reason == "task", XpEvent.amount > XP_TASK_MIN).scalar() or 0
    if full >= XP_TASK_FULL_PER_DAY:
        return XP_TASK_MIN
    return XP_TASK_BASE + min(XP_TASK_BONUS_MAX, task_estimate(task, day) // 10)


def plan_xp(plan: StudyPlan, at: datetime) -> int:
    if not new_rules(at.date()):
        return XP_PLAN_COMPLETE
    if plan.created_at and at - plan.created_at < timedelta(hours=PLAN_MIN_AGE_HOURS):
        return 0
    tasks = [t for t in (plan.tasks or []) if getattr(t, "deleted_at", None) is None]
    if len(tasks) < PLAN_MIN_TASKS:
        return XP_PLAN_SMALL
    minutes = sum(int(t.focus_minutes or 0) for t in tasks)
    return max(XP_PLAN_MIN, min(XP_PLAN_MAX, minutes // 60 * XP_PLAN_PER_HOUR))


@dataclass(frozen=True)
class Achievement:
    code: str
    title: str
    description: str
    icon: str
    metric: str
    target: int
    xp: int
    # 系列成就：series 为系列 key，tier 为第几阶（1 铜 … 5 钻石）；单次纪念与隐藏成就 series 为空
    series: Optional[str] = None
    tier: int = 0
    hidden: bool = False


# ---------------------------------------------------------------- 成就（1.4：系列 + 单次纪念 + 隐藏）
# 系列成就分阶，能长期积累的分五阶。1.3 的"十小时定律 / 专注大师 / 一周不断 / 月度坚持"门槛与新系列第一、二阶一致，
# 直接沿用原来的 code 作为那一阶，已经拿到的人不会再领一次经验，也就不需要迁移。
TIER_NAMES = ["铜", "银", "金", "铂金", "钻石"]
TIER_XP = [30, 80, 150, 250, 400]

SERIES = {
    "focus": {"name": "专注", "icon": "lucide:hourglass", "metric": "focus_minutes", "unit": 60,
              "targets": [10, 50, 150, 400, 1000], "desc": "累计专注 {n} 小时",
              "codes": ["focus_10h", "focus_50h", "focus_150h", "focus_400h", "focus_1000h"]},
    "days": {"name": "学习天数", "icon": "lucide:calendar-check", "metric": "study_days", "unit": 1,
             "targets": [7, 30, 100, 200, 365], "desc": "累计学习 {n} 天（不要求连续）"},
    "ontime": {"name": "守时", "icon": "lucide:alarm-clock-check", "metric": "ontime_tasks", "unit": 1,
               "targets": [20, 100, 300, 600, 1000], "desc": "按时完成 {n} 个任务"},
    "plans": {"name": "计划", "icon": "lucide:map", "metric": "plans_completed", "unit": 1,
              "targets": [1, 5, 15, 30, 50], "desc": "完成 {n} 个学习计划"},
    "streak": {"name": "坚持", "icon": "lucide:flame", "metric": "real_streak", "unit": 1,
               "targets": [7, 30, 100], "desc": "连续学习 {n} 天（补签保住的日子不算）",
               "codes": ["streak_7", "streak_30", "streak_100"]},
    "exam": {"name": "应考", "icon": "lucide:graduation-cap", "metric": "exam_preps", "unit": 1,
             "targets": [1, 5, 15], "desc": "考试日前完成 {n} 次复习计划"},
}


def _series_achievements() -> List[Achievement]:
    items = []
    for key, spec in SERIES.items():
        codes = spec.get("codes") or [f"{key}_{n}" for n in spec["targets"]]
        for index, (n, code) in enumerate(zip(spec["targets"], codes)):
            items.append(Achievement(code, f"{spec['name']} · {TIER_NAMES[index]}", spec["desc"].format(n=n),
                                     spec["icon"], spec["metric"], n * spec["unit"], TIER_XP[index],
                                     series=key, tier=index + 1))
    return items


MEMORIALS: List[Achievement] = [
    Achievement("first_task", "初出茅庐", "完成第 1 个任务", "lucide:sprout", "tasks_completed", 1, 10),
    Achievement("task_10", "行动派", "累计完成 10 个任务", "lucide:list-checks", "tasks_completed", 10, 30),
    Achievement("task_50", "任务收割机", "累计完成 50 个任务", "lucide:swords", "tasks_completed", 50, 80),
    Achievement("first_focus", "第一个番茄", "完成第 1 次专注", "lucide:timer", "focus_sessions", 1, 10),
    Achievement("marathon", "马拉松", "单日专注满 4 小时", "lucide:flame-kindling", "max_day_minutes", 240, 40),
    Achievement("early_bird", "早起的鸟儿", "在早上 8 点前开始专注", "lucide:sunrise", "early_sessions", 1, 20),
    Achievement("streak_3", "三天打鱼", "连续学习 3 天", "lucide:flame", "longest_streak", 3, 20),
    Achievement("goal_5", "目标达人", "累计 5 天达成每日目标", "lucide:target", "goal_days", 5, 40),
    Achievement("planner", "计划通", "创建第 1 个学习计划", "lucide:map", "plans_created", 1, 10),
    Achievement("ai_planner", "AI 搭档", "采纳 1 份 AI 生成的计划", "lucide:sparkles", "ai_plans", 1, 20),
    Achievement("importer", "课表搬家", "成功导入一次课表", "lucide:file-spreadsheet", "imports", 1, 20),
]

HIDDEN_XP = 30
HIDDEN: List[Achievement] = [
    Achievement("morning", "晨读", "早上 7–9 点开始专注，累计 5 次", "lucide:sun", "morning_sessions", 5, HIDDEN_XP, hidden=True),
    Achievement("sweeper", "清道夫", "一天里把逾期任务全部处理完（至少 3 个）", "lucide:brush", "sweeper", 1, HIDDEN_XP, hidden=True),
    Achievement("comeback", "重新出发", "完成一次回归三步", "lucide:rotate-ccw", "recoveries", 1, HIDDEN_XP, hidden=True),
    Achievement("weekend", "周末学者", "同一个周末的周六、周日都专注满 60 分钟", "lucide:coffee", "weekend_full", 1, HIDDEN_XP, hidden=True),
    Achievement("deep_focus", "深度专注", "单次专注满 90 分钟", "lucide:brain", "max_session", 90, HIDDEN_XP, hidden=True),
    Achievement("zen", "心无旁骛", "开着防切出，完成 10 个一次都没切出的番茄", "lucide:leaf", "no_distraction", 10, HIDDEN_XP, hidden=True),
    Achievement("polymath", "一日三科", "同一天专注 3 个不同的科目", "lucide:library", "max_subjects_day", 3, HIDDEN_XP, hidden=True),
    Achievement("early_finish", "未雨绸缪", "比排定的日期提前 3 天以上完成一个任务", "lucide:calendar-clock", "early_finishes", 1, HIDDEN_XP, hidden=True),
    Achievement("perfect_week", "全勤周", "同一周的七天都达成每日目标", "lucide:calendar-heart", "perfect_weeks", 1, HIDDEN_XP, hidden=True),
]

ACHIEVEMENTS: List[Achievement] = _series_achievements() + MEMORIALS + HIDDEN
ACHIEVEMENT_MAP: Dict[str, Achievement] = {item.code: item for item in ACHIEVEMENTS}


# ---------------------------------------------------------------- 等级
def level_cost(level: int) -> int:
    """从 level 升到 level+1 需要的 XP：100, 150, 200 ……"""
    return 100 + (level - 1) * 50


# 称号：Lv.30 之前每 5 级一个，之后每 10 级一个，排到 Lv.60；再往后每 10 级加一颗星
LEVEL_TITLES = [(1, "新生"), (5, "学徒"), (10, "自习常客"), (15, "笔记达人"), (20, "学术新星"), (25, "学霸"),
                (30, "学神"), (40, "学海行者"), (50, "博学之士"), (60, "一代宗师")]
# 解锁的只有装饰和音效，不影响功能。kind：frame 头像框 / noise 白噪音 / theme 主题；key 与前端一致
LEVEL_UNLOCKS = [
    {"level": 3, "kind": "frame", "key": "wood", "name": "头像框 · 木"},
    {"level": 5, "kind": "frame", "key": "bronze", "name": "头像框 · 铜"},
    {"level": 10, "kind": "noise", "key": "waves", "name": "白噪音 · 海浪"},
    {"level": 15, "kind": "theme", "key": "ink-bamboo", "name": "主题 · 墨竹"},
    {"level": 20, "kind": "frame", "key": "silver", "name": "头像框 · 银"},
    {"level": 25, "kind": "theme", "key": "gold-list", "name": "主题 · 金榜"},
    {"level": 30, "kind": "frame", "key": "gold", "name": "头像框 · 金"},
    {"level": 40, "kind": "noise", "key": "fire", "name": "白噪音 · 炉火"},
    {"level": 50, "kind": "theme", "key": "star-river", "name": "主题 · 星河"},
    {"level": 60, "kind": "frame", "key": "prism", "name": "头像框 · 彩"},
]


def level_title(level: int) -> dict:
    title = next(name for at, name in reversed(LEVEL_TITLES) if level >= at)
    stars = max(0, (level - LEVEL_TITLES[-1][0]) // 10)
    upcoming = next(((at, name) for at, name in LEVEL_TITLES if at > level), None)
    return {"title": title, "stars": stars,
            "next_title": {"level": upcoming[0], "title": upcoming[1]} if upcoming else None}


def level_unlocks(level: int) -> List[dict]:
    return [{**item, "unlocked": level >= item["level"]} for item in LEVEL_UNLOCKS]


def frame_for(level: int) -> str:
    owned = [item["key"] for item in LEVEL_UNLOCKS if item["kind"] == "frame" and level >= item["level"]]
    return owned[-1] if owned else ""


def level_info(total_xp: int) -> dict:
    level, remaining = 1, max(0, int(total_xp))
    while remaining >= level_cost(level):
        remaining -= level_cost(level)
        level += 1
    need = level_cost(level)
    upcoming = next((item for item in LEVEL_UNLOCKS if item["level"] > level), None)
    return {
        "level": level,
        "total_xp": int(total_xp),
        "xp_in_level": remaining,
        "xp_for_next": need,
        "progress": round(remaining / need * 100),
        **level_title(level),
        "frame": frame_for(level),
        "next_unlock": upcoming,
    }


def total_xp(db: Session, user_id: int) -> int:
    return int(db.query(func.coalesce(func.sum(XpEvent.amount), 0)).filter(XpEvent.user_id == user_id).scalar())


def award(db: Session, user_id: int, amount: int, reason: str, ref: str, on: Optional[date] = None) -> int:
    """幂等发放 XP，同一 (reason, ref) 只记一次；返回实际发放数量。"""
    if amount <= 0:
        return 0
    exists = db.query(XpEvent.id).filter_by(user_id=user_id, reason=reason, ref=ref).first()
    if exists:
        return 0
    db.add(XpEvent(user_id=user_id, amount=amount, reason=reason, ref=ref, event_date=on or timeutil.today()))
    db.flush()
    return amount


def revoke(db: Session, user_id: int, reason: str, ref: str) -> int:
    event = db.query(XpEvent).filter_by(user_id=user_id, reason=reason, ref=ref).first()
    if not event:
        return 0
    amount = event.amount
    db.delete(event)
    db.flush()
    return amount


def focus_xp_today(db: Session, user_id: int, day: date) -> int:
    return int(
        db.query(func.coalesce(func.sum(XpEvent.amount), 0))
        .filter(XpEvent.user_id == user_id, XpEvent.event_date == day, XpEvent.reason.in_(["focus", "pomodoro", "no_distraction"]))
        .scalar()
    )


# ---------------------------------------------------------------- 活跃天与连续打卡
def focus_minutes_by_day(db: Session, user_id: int, since: Optional[date] = None) -> Dict[str, int]:
    query = db.query(FocusRecord.record_date, func.sum(FocusRecord.duration_minutes)).filter(
        FocusRecord.user_id == user_id
    )
    if since:
        query = query.filter(FocusRecord.record_date >= since.isoformat())
    return {str(day): int(total or 0) for day, total in query.group_by(FocusRecord.record_date).all()}


def completed_tasks_by_day(db: Session, user_id: int, since: Optional[date] = None) -> Dict[str, int]:
    """每天完成的、算打卡的任务数（checkin_ok 为空的是 1.4 以前完成的，照旧算）。"""
    query = db.query(StudyTask.completed_at).filter(
        StudyTask.user_id == user_id, StudyTask.completed.is_(True), StudyTask.completed_at.isnot(None),
        or_(StudyTask.checkin_ok.is_(None), StudyTask.checkin_ok.is_(True)),
    )
    if since:
        query = query.filter(StudyTask.completed_at >= timeutil.combine(since, "00:00"))
    counts: Dict[str, int] = defaultdict(int)
    for (completed_at,) in query.all():
        counts[completed_at.date().isoformat()] += 1
    return counts


# 打卡规则——当天累计专注 ≥ 5 分钟，或完成至少 1 个任务（任务要创建满 10 分钟、预计时长 ≥ 10 分钟，
# 建一个任务马上勾掉不算；见 tasks.counts_for_checkin）。
# 连续天数、断签保护卡、成就、热力图、周报都经由 active_days / is_checked_in，口径一致。
STREAK_MIN_FOCUS = 5
STREAK_MIN_TASKS = 1
CHECKIN_TASK_MIN_AGE = 10
CHECKIN_TASK_MIN_MINUTES = 10
STREAK_RULE_TEXT = (f"当天专注满 {STREAK_MIN_FOCUS} 分钟，或完成 {STREAK_MIN_TASKS} 个任务即算打卡"
                    f"（任务要创建满 {CHECKIN_TASK_MIN_AGE} 分钟、预计 {CHECKIN_TASK_MIN_MINUTES} 分钟以上）")


def is_checked_in(focus_minutes: int, tasks_done: int) -> bool:
    return int(focus_minutes or 0) >= STREAK_MIN_FOCUS or int(tasks_done or 0) >= STREAK_MIN_TASKS


def streak_rule() -> dict:
    return {"min_focus_minutes": STREAK_MIN_FOCUS, "min_tasks": STREAK_MIN_TASKS, "text": STREAK_RULE_TEXT,
            "task_min_age": CHECKIN_TASK_MIN_AGE, "task_min_minutes": CHECKIN_TASK_MIN_MINUTES}


def active_days(db: Session, user_id: int) -> Set[date]:
    """打卡成功的日子（见 STREAK_MIN_FOCUS / STREAK_MIN_TASKS）。"""
    minutes = focus_minutes_by_day(db, user_id)
    tasks = completed_tasks_by_day(db, user_id)
    return {date.fromisoformat(d) for d in set(minutes) | set(tasks) if is_checked_in(minutes.get(d, 0), tasks.get(d, 0))}


def checkin_today(db: Session, user_id: int, day: Optional[date] = None) -> dict:
    """某天（默认今天）的打卡进度：专注分钟、完成任务数、是否已打卡、还差几分钟。"""
    day = day or timeutil.today()
    minutes = focus_minutes_by_day(db, user_id, since=day).get(day.isoformat(), 0)
    tasks = completed_tasks_by_day(db, user_id, since=day).get(day.isoformat(), 0)
    done = is_checked_in(minutes, tasks)
    return {"date": day.isoformat(), "focus_minutes": minutes, "tasks_done": tasks, "checked_in": done,
            "focus_needed": 0 if done else max(0, STREAK_MIN_FOCUS - minutes)}


# ---------------------------------------------------------------- 断签保护卡（补签池）
# 每真实学习 7 天得 1 张，最多存 2 张（1.4 起从 3 张降到 2 张；之前已经攒到 3 张的不收回，用掉后按新上限）。
# 另有"修复"：断签后 2 天内完成回归三步，把缺的天补回来，不耗卡、每月 1 次，记为 kind=repaired（见 services/recovery.py）。
FREEZE_EVERY = 7
FREEZE_MAX = 2
COVER_KINDS = ("used", "repaired")


@dataclass
class FreezePlan:
    """断签保护卡的推演结果：已落库的流水 + 本次推演新增的（尚未落库）。"""

    held: int
    used: Set[date]
    new_used: List[date]
    new_earned: List[date]
    new_capped: List[date]


def _freeze_rows(db: Session, user_id: int) -> Dict[date, str]:
    rows = db.query(StreakFreeze.day, StreakFreeze.kind).filter(StreakFreeze.user_id == user_id).all()
    result = {}
    for day, kind in rows:
        parsed = timeutil.parse_date(day)
        if parsed:
            result[parsed] = kind or "used"
    return result


def plan_freezes(db: Session, user_id: int, ref: Optional[date] = None, days: Optional[Set[date]] = None) -> FreezePlan:
    """
    推演断签保护卡（纯计算，不写库）：
    1. 连续学习（只算真实学习日，保护日不算）每满 7 的倍数天获得 1 张，最多持有 3 张；
    2. 今天之前有缺勤缺口、且持有的卡够补满整个缺口时，自动逐天消耗补上；
       不够补满就不消耗（补了也保不住连续记录，卡留着下次用）。
    结果只依赖学习记录与已落库的流水，同一输入多次推演结果相同。
    """
    ref = ref or timeutil.today()
    active = days if days is not None else active_days(db, user_id)
    rows = _freeze_rows(db, user_id)
    user = db.get(User, user_id)
    held = int(getattr(user, "streak_freezes", 0) or 0)
    used = {d for d, kind in rows.items() if kind in COVER_KINDS}
    processed = {d for d, kind in rows.items() if kind in ("earned", "capped")}
    plan = FreezePlan(held=held, used=set(used), new_used=[], new_earned=[], new_capped=[])

    def covered(day: date) -> bool:
        return day in active or day in plan.used

    def earn_run(end: date) -> None:
        """以 end 结尾的连续段里，补发尚未处理的"满 7 天"奖励。"""
        if not covered(end):
            return
        start = end
        while covered(start - timedelta(days=1)):
            start -= timedelta(days=1)
        count, cursor = 0, start
        while cursor <= end:
            if cursor in active:
                count += 1
                if count % FREEZE_EVERY == 0 and cursor not in processed:
                    processed.add(cursor)
                    if plan.held < FREEZE_MAX:
                        plan.held += 1
                        plan.new_earned.append(cursor)
                    else:
                        plan.new_capped.append(cursor)
            cursor += timedelta(days=1)

    history = [d for d in (active | plan.used) if d < ref]
    if history:
        last = max(history)
        gap = (ref - last).days - 1
        if gap <= FREEZE_MAX:
            earn_run(last)
        if 0 < gap <= plan.held:
            for offset in range(1, gap + 1):
                day = last + timedelta(days=offset)
                plan.used.add(day)
                plan.new_used.append(day)
                plan.held -= 1
    earn_run(ref)
    return plan


def settle_freezes(db: Session, user: User, ref: Optional[date] = None) -> dict:
    """把推演出的保护卡变化落库（只在会提交事务的写操作里调用，如完成任务、记录专注）。"""
    plan = plan_freezes(db, user.id, ref)
    if not (plan.new_used or plan.new_earned or plan.new_capped):
        return {"used": [], "earned": []}
    for kind, items in (("used", plan.new_used), ("earned", plan.new_earned), ("capped", plan.new_capped)):
        for day in items:
            db.add(StreakFreeze(user_id=user.id, day=day.isoformat(), kind=kind))
    user.streak_freezes = plan.held
    db.flush()
    return {"used": [d.isoformat() for d in plan.new_used], "earned": [d.isoformat() for d in plan.new_earned]}


def streak_info(db: Session, user_id: int, ref: Optional[date] = None) -> dict:
    """
    连续打卡：今天或昨天有学习即保持连续；被断签保护卡补上的日子视为已学习。
    at_risk=True 表示"昨天之前一直连着，今天还没学"，前端会提醒用户别断火。
    本函数只读：保护卡的消耗与获得在这里按规则推演出来，由 settle_freezes 在写操作中落库。
    """
    ref = ref or timeutil.today()
    studied = active_days(db, user_id)
    plan = plan_freezes(db, user_id, ref, studied)
    days = studied | plan.used
    active_today = ref in studied

    cursor = ref if active_today else ref - timedelta(days=1)
    current = 0
    protected = []
    while cursor in days:
        current += 1
        if cursor not in studied:
            protected.append(cursor)
        cursor -= timedelta(days=1)

    longest, run, previous = 0, 0, None
    for day in sorted(days):
        run = run + 1 if previous and day - previous == timedelta(days=1) else 1
        longest = max(longest, run)
        previous = day

    week_start = timeutil.monday_of(ref)
    week = [
        {
            "date": (week_start + timedelta(days=i)).isoformat(),
            "label": timeutil.WEEKDAY_CN[i],
            "active": (week_start + timedelta(days=i)) in studied,
            "frozen": (week_start + timedelta(days=i)) in plan.used and (week_start + timedelta(days=i)) not in studied,
            "is_today": week_start + timedelta(days=i) == ref,
        }
        for i in range(7)
    ]
    # 本轮连续里最近一次被保护卡补上的日子（前端据此提示"已用保护卡保住连续记录"）
    last_protected = max(protected).isoformat() if protected else None
    studied_in_run = current - len(protected)
    return {
        "current": current,
        "longest": max(longest, current),
        "active_today": active_today,
        "at_risk": current > 0 and not active_today,
        "week": week,
        "freezes": plan.held,
        "freeze_max": FREEZE_MAX,
        "protected_days": sorted(d.isoformat() for d in protected),
        "last_protected": last_protected,
        "next_freeze_in": FREEZE_EVERY - studied_in_run % FREEZE_EVERY,
        # 打卡规则与参考日（默认今天）的打卡进度，前端据此显示"今天已打卡 / 还差 N 分钟"
        "rule": streak_rule(),
        "today": checkin_today(db, user_id, ref),
    }


# ---------------------------------------------------------------- 每日目标
def daily_goal_info(db: Session, user: User, day: Optional[date] = None) -> dict:
    day = day or timeutil.today()
    minutes = focus_minutes_by_day(db, user.id, since=day).get(day.isoformat(), 0)
    goal = int(user.daily_goal_minutes or 60)
    return {
        "date": day.isoformat(),
        "goal_minutes": goal,
        "done_minutes": minutes,
        "progress": min(100, round(minutes / goal * 100)) if goal else 0,
        "reached": minutes >= goal,
    }


# ---------------------------------------------------------------- 成就：指标
def _longest_run(days: Set[date]) -> int:
    longest, run, previous = 0, 0, None
    for day in sorted(days):
        run = run + 1 if previous and day - previous == timedelta(days=1) else 1
        longest = max(longest, run)
        previous = day
    return longest


def _sweeper_today(db: Session, user_id: int, today: date) -> int:
    """今天把逾期任务全部处理完：今天处理过（完成或往后挪）至少 3 个逾期任务，且现在没有逾期任务了。"""
    from app.models import TaskPostpone

    key = today.isoformat()
    start = timeutil.combine(today, "00:00")
    done = db.query(func.count(StudyTask.id)).filter(
        StudyTask.user_id == user_id, StudyTask.completed.is_(True), StudyTask.completed_at >= start,
        StudyTask.due_date.isnot(None), StudyTask.due_date < key).scalar() or 0
    moved = db.query(func.count(func.distinct(TaskPostpone.task_id))).filter(
        TaskPostpone.user_id == user_id, TaskPostpone.event_date == today, TaskPostpone.from_date < key).scalar() or 0
    if done + moved < 3:
        return 0
    left = db.query(StudyTask.id).filter(StudyTask.user_id == user_id, StudyTask.completed.is_(False),
                                         StudyTask.due_date.isnot(None), StudyTask.due_date < key).first()
    return 0 if left else 1


def _metrics(db: Session, user_id: int) -> Dict[str, int]:
    from app.models import Exam, Recovery

    today = timeutil.today()
    by_day = focus_minutes_by_day(db, user_id)
    real_days = active_days(db, user_id)
    goal_dates = {d for (d,) in db.query(XpEvent.event_date).filter(XpEvent.user_id == user_id, XpEvent.reason == "daily_goal")}
    sessions = (db.query(FocusRecord.started_at, FocusRecord.duration_minutes, FocusRecord.record_date, FocusRecord.subject)
                .filter(FocusRecord.user_id == user_id).all())
    starts = [s for s, _, _, _ in sessions if s is not None]
    subjects_by_day: Dict[str, Set[str]] = defaultdict(set)
    for _, _, day, subject in sessions:
        if subject and subject.strip():
            subjects_by_day[day].add(subject.strip())
    done_tasks = (db.query(StudyTask.due_date, StudyTask.completed_at, StudyTask.postpone_count)
                  .filter(StudyTask.user_id == user_id, StudyTask.completed.is_(True), StudyTask.completed_at.isnot(None)).all())
    ontime = early = 0
    for due, completed_at, postponed in done_tasks:
        if not due:
            continue
        finished = completed_at.date().isoformat()
        if finished <= due and int(postponed or 0) <= 1:
            ontime += 1
        if (date.fromisoformat(due) - completed_at.date()).days >= 3:
            early += 1
    all_plans = db.query(StudyPlan).filter(StudyPlan.user_id == user_id).all()
    plans = [p for p in all_plans if p.deleted_at is None]
    exam_dates = {e.id: e.exam_date for e in db.query(Exam).filter(Exam.user_id == user_id)}
    exam_preps = sum(1 for p in plans if p.status == "completed" and p.exam_id in exam_dates and p.completed_at
                     and p.completed_at.date().isoformat() <= exam_dates[p.exam_id])
    weekend = sum(1 for day in by_day if date.fromisoformat(day).weekday() == 5 and by_day[day] >= 60
                  and by_day.get((date.fromisoformat(day) + timedelta(days=1)).isoformat(), 0) >= 60)
    mondays = {d - timedelta(days=d.weekday()) for d in goal_dates}
    perfect = sum(1 for m in mondays if all(m + timedelta(days=i) in goal_dates for i in range(7)))
    return {
        "tasks_completed": len(done_tasks),
        "focus_sessions": sum(1 for _, minutes, _, _ in sessions if minutes and minutes > 0),
        "focus_minutes": sum(by_day.values()),
        "max_day_minutes": max(by_day.values(), default=0),
        "early_sessions": sum(1 for s in starts if 4 <= s.hour < 8),
        "longest_streak": streak_info(db, user_id)["longest"],
        "goal_days": len(goal_dates),
        "plans_created": len(all_plans),
        "ai_plans": sum(1 for p in all_plans if p.source == "ai"),
        "imports": db.query(func.count(ImportLog.id))
        .filter(ImportLog.user_id == user_id, ImportLog.success_count > 0)
        .scalar(),
        # 1.4 系列
        "study_days": len(real_days),
        "real_streak": _longest_run(real_days),
        "ontime_tasks": ontime,
        "plans_completed": sum(1 for p in plans if p.status == "completed"),
        "exam_preps": exam_preps,
        # 1.4 隐藏成就
        "morning_sessions": sum(1 for s in starts if 7 <= s.hour < 9),
        "sweeper": _sweeper_today(db, user_id, today),
        "recoveries": db.query(func.count(Recovery.id))
        .filter(Recovery.user_id == user_id, Recovery.completed_at.isnot(None)).scalar() or 0,
        "weekend_full": weekend,
        "max_session": max((int(m or 0) for _, m, _, _ in sessions), default=0),
        "no_distraction": db.query(func.count(XpEvent.id))
        .filter(XpEvent.user_id == user_id, XpEvent.reason == "no_distraction").scalar() or 0,
        "max_subjects_day": max((len(s) for s in subjects_by_day.values()), default=0),
        "early_finishes": early,
        "perfect_weeks": perfect,
    }


def evaluate_achievements(db: Session, user_id: int) -> List[dict]:
    """检查并解锁新成就，返回本次新解锁的成就（附带 XP 奖励）。"""
    unlocked = {code for (code,) in db.query(UserAchievement.code).filter_by(user_id=user_id).all()}
    pending = [item for item in ACHIEVEMENTS if item.code not in unlocked]
    if not pending:
        return []
    metrics = _metrics(db, user_id)
    fresh = []
    for item in pending:
        if metrics.get(item.metric, 0) >= item.target:
            db.add(UserAchievement(user_id=user_id, code=item.code, unlocked_at=timeutil.now()))
            award(db, user_id, item.xp, "achievement", item.code)
            fresh.append(achievement_dict(item, True, metrics))
    db.flush()
    return fresh


# ---------------------------------------------------------------- 成就：获得情况（全站）
# 分母用近 30 天活跃的用户；少于 30 人时不显示百分比（一两个人就会让数字大幅跳动，也容易猜出是谁），
# 改成"常见 / 少见 / 稀有"三档。一天统计一次，结果按日期缓存在进程里。
RARITY_MIN_USERS = 30
_rarity_cache: Dict[str, dict] = {}


def rarity_map(db: Session) -> Dict[str, dict]:
    key = timeutil.today().isoformat()
    cached = _rarity_cache.get(key)
    if cached is not None:
        return cached
    since = timeutil.today() - timedelta(days=29)
    active = {uid for (uid,) in db.query(XpEvent.user_id).join(User, User.id == XpEvent.user_id)
              .filter(XpEvent.event_date >= since, User.is_active.is_(True), User.is_demo.is_(False)).distinct()}
    counts: Dict[str, int] = defaultdict(int)
    if active:
        for code, uid in db.query(UserAchievement.code, UserAchievement.user_id).filter(UserAchievement.user_id.in_(active)):
            counts[code] += 1
    result = {}
    total = len(active)
    for item in ACHIEVEMENTS:
        count = counts.get(item.code, 0)
        ratio = count / total if total else 0
        if not count:
            label = "还没有人获得"
        elif total >= RARITY_MIN_USERS:
            label = f"{max(1, round(ratio * 100))}% 的用户获得"
        else:
            label = "常见" if ratio >= 0.5 else "少见" if ratio >= 0.15 else "稀有"
        result[item.code] = {"label": label, "tier": "common" if ratio >= 0.5 else "uncommon" if ratio >= 0.15 else "rare"}
    _rarity_cache.clear()
    _rarity_cache[key] = result
    return result


def achievement_dict(item: Achievement, unlocked: bool, metrics: Dict[str, int], unlocked_at=None,
                     rarity: Optional[dict] = None) -> dict:
    value = int(metrics.get(item.metric, 0))
    secret = item.hidden and not unlocked
    data = {
        "code": item.code,
        "title": "隐藏成就" if secret else item.title,
        "description": "达成条件保密，做到了自然会解锁" if secret else item.description,
        "icon": "lucide:circle-help" if secret else item.icon,
        "xp": item.xp,
        "unlocked": unlocked,
        "unlocked_at": unlocked_at.isoformat() if unlocked_at else None,
        "value": None if secret else min(value, item.target),
        "target": None if secret else item.target,
        "progress": 100 if unlocked else None if secret else min(99, round(value / item.target * 100)),
        "series": item.series,
        "series_name": SERIES[item.series]["name"] if item.series else None,
        "tier": item.tier,
        "tier_name": TIER_NAMES[item.tier - 1] if item.tier else None,
        "hidden": item.hidden,
        "kind": "series" if item.series else "hidden" if item.hidden else "memorial",
    }
    if rarity is not None:
        data["rarity"] = rarity.get(item.code)
    return data


def achievements_view(db: Session, user_id: int, metrics: Optional[Dict[str, int]] = None) -> List[dict]:
    rows = {code: at for code, at in db.query(UserAchievement.code, UserAchievement.unlocked_at).filter_by(user_id=user_id)}
    metrics = metrics if metrics is not None else _metrics(db, user_id)
    rarity = rarity_map(db)
    return [achievement_dict(item, item.code in rows, metrics, rows.get(item.code), rarity) for item in ACHIEVEMENTS]


# 每个指标的"还差多少"怎么说
GOAL_TEXT = {
    "focus_minutes": lambda n: f"再专注 {max(1, round(n / 60))} 小时" if n >= 60 else f"再专注 {n} 分钟",
    "study_days": lambda n: f"再学习 {n} 天",
    "ontime_tasks": lambda n: f"再按时完成 {n} 个任务",
    "plans_completed": lambda n: f"再完成 {n} 个学习计划",
    "real_streak": lambda n: f"再连续学习 {n} 天",
    "exam_preps": lambda n: f"再在考试前完成 {n} 次复习计划",
    "tasks_completed": lambda n: f"再完成 {n} 个任务",
    "goal_days": lambda n: f"再达成 {n} 天每日目标",
    "focus_sessions": lambda n: f"再完成 {n} 次专注",
    "max_day_minutes": lambda n: f"今天再专注 {n} 分钟",
    "longest_streak": lambda n: f"再连续学习 {n} 天",
    "early_sessions": lambda n: "在早上 8 点前开始一次专注",
    "plans_created": lambda n: "创建一个学习计划",
    "ai_plans": lambda n: "采纳一份 AI 生成的计划",
    "imports": lambda n: "导入一次课表",
}


def next_goal(achievements: List[dict]) -> Optional[dict]:
    """"下一个目标"卡片：没解锁、不隐藏、进度最高的那个（同进度取门槛低的）。"""
    candidates = [a for a in achievements if not a["unlocked"] and not a["hidden"] and a["target"]]
    if not candidates:
        return None
    best = max(candidates, key=lambda a: (a["progress"], -a["target"]))
    item = ACHIEVEMENT_MAP[best["code"]]
    remaining = max(1, int(best["target"]) - int(best["value"] or 0))
    phrase = GOAL_TEXT.get(item.metric, lambda n: f"还差 {n}")(remaining)
    return {"code": best["code"], "title": best["title"], "icon": best["icon"], "progress": best["progress"],
            "text": f"{phrase}，拿到「{best['title']}」"}


# ---------------------------------------------------------------- 成就展示位（个人主页，组员可见）
SHOWCASE_MAX = 3


def load_showcase(user: User) -> List[str]:
    import json

    try:
        codes = json.loads(user.showcase or "[]")
    except (TypeError, ValueError):
        return []
    return [c for c in codes if isinstance(c, str) and c in ACHIEVEMENT_MAP][:SHOWCASE_MAX]


def showcase_items(db: Session, user: User) -> List[dict]:
    """展示位里的成就（只列仍然解锁着的），给个人主页和小组成员列表用。"""
    codes = load_showcase(user)
    if not codes:
        return []
    owned = {c for (c,) in db.query(UserAchievement.code).filter(UserAchievement.user_id == user.id,
                                                                  UserAchievement.code.in_(codes))}
    result = []
    for code in codes:
        if code in owned:
            item = ACHIEVEMENT_MAP[code]
            result.append({"code": code, "title": item.title, "icon": item.icon, "tier": item.tier})
    return result


def save_showcase(db: Session, user: User, codes: List[str]) -> List[dict]:
    import json

    from app.core.errors import ApiError

    codes = list(dict.fromkeys(codes))
    if len(codes) > SHOWCASE_MAX:
        raise ApiError(422, f"最多展示 {SHOWCASE_MAX} 个成就")
    owned = {c for (c,) in db.query(UserAchievement.code).filter(UserAchievement.user_id == user.id)}
    missing = [c for c in codes if c not in owned or c not in ACHIEVEMENT_MAP]
    if missing:
        raise ApiError(422, "只能展示已经获得的成就")
    user.showcase = json.dumps(codes) if codes else None
    db.flush()
    return showcase_items(db, user)


# ---------------------------------------------------------------- 奖励回执
class RewardTracker:
    """
    在一次用户动作前后对比，生成前端庆祝动画所需的回执：
    获得多少 XP、是否升级、新成就、连续天数、每日目标是否刚刚达成。
    """

    def __init__(self, db: Session, user: User):
        self.db = db
        self.user = user
        self.xp_before = total_xp(db, user.id)
        self.level_before = level_info(self.xp_before)["level"]
        self.goal_reached_before = daily_goal_info(db, user)["reached"]
        self.checked_in_before = streak_info(db, user.id)["active_today"]

    def finish(self) -> dict:
        from app.services import quests, recovery, stickers

        freeze = settle_freezes(self.db, self.user)
        # 回归三步做完：发 XP、修复连续天数（要在算连续天数和成就之前）
        comeback = recovery.settle(self.db, self.user)
        new_achievements = evaluate_achievements(self.db, self.user.id)
        # 每日任务、月度挑战、学期限定成就
        new_achievements += quests.settle_all(self.db, self.user)
        xp_after = total_xp(self.db, self.user.id)
        level = level_info(xp_after)
        goal = daily_goal_info(self.db, self.user)
        streak = streak_info(self.db, self.user.id)
        return {
            "xp_gained": xp_after - self.xp_before,
            "level": level,
            "level_up": level["level"] > self.level_before,
            "streak": streak,
            # 这次动作让今天第一次达成打卡条件（前端播放打卡动画，一天只一次）
            "checked_in_now": streak["active_today"] and not self.checked_in_before,
            "daily_goal": goal,
            "goal_just_reached": goal["reached"] and not self.goal_reached_before,
            "new_achievements": new_achievements,
            # 本次动作触发的保护卡变化：{used: [日期], earned: [日期]}
            "streak_freeze": freeze,
            # 本次动作完成了回归三步：{completed, xp, repaired_days}；否则为 null
            "recovery": comeback,
            # 这次升级新得到的等级贴纸（一次跨多级时可能不止一张）
            "new_stickers": stickers.gained(self.level_before, level["level"]),
        }


def maybe_award_daily_goal(db: Session, user: User, day: Optional[date] = None) -> int:
    day = day or timeutil.today()
    if daily_goal_info(db, user, day)["reached"]:
        return award(db, user.id, XP_DAILY_GOAL, "daily_goal", day.isoformat(), on=day)
    return 0


def avatar_url(user) -> str:
    """自定义头像经后端读取：/users/avatar/<id>/<版本>.jpg（版本是内容摘要，换图后地址跟着变）；没有时为空。"""
    key = getattr(user, "avatar_image", None)
    return f"/users/avatar/{user.id}/{Path(key).stem}.jpg" if key else ""


# ---------------------------------------------------------------- 排行榜 / 热力图 / 科目分布
# 周榜按本周有效专注分钟排名（不按 XP）：单次满 5 分钟、通过服务器校验（离线补交的不算，1.4 以前的旧记录照算）、
# 每天最多计 8 小时。内测人少，只有一张全站周榜，显示全部人；另有"和上周同期的自己比"和 5 / 10 小时周徽章。
BOARD_MIN_SESSION = 5
BOARD_DAILY_CAP = 8 * 60
WEEK_BADGES = [{"key": "week_5h", "minutes": 300, "label": "本周 5 小时"},
               {"key": "week_10h", "minutes": 600, "label": "本周 10 小时"}]


def board_minutes(db: Session, start: date, end: date, user_ids: Optional[List[int]] = None) -> Dict[int, int]:
    query = (db.query(FocusRecord.user_id, FocusRecord.record_date, func.sum(FocusRecord.duration_minutes))
             .filter(FocusRecord.record_date >= start.isoformat(), FocusRecord.record_date <= end.isoformat(),
                     FocusRecord.duration_minutes >= BOARD_MIN_SESSION,
                     or_(FocusRecord.verified.is_(None), FocusRecord.verified.is_(True))))
    if user_ids is not None:
        query = query.filter(FocusRecord.user_id.in_(user_ids))
    totals: Dict[int, int] = defaultdict(int)
    for uid, _day, minutes in query.group_by(FocusRecord.user_id, FocusRecord.record_date).all():
        totals[uid] += min(int(minutes or 0), BOARD_DAILY_CAP)
    return totals


def week_badges_earned(db: Session, user_id: int, ref: Optional[date] = None) -> Dict[str, int]:
    """历史上每枚周徽章拿过几次（本周达标的也算）。"""
    ref = ref or timeutil.today()
    rows = (db.query(FocusRecord.record_date, func.sum(FocusRecord.duration_minutes))
            .filter(FocusRecord.user_id == user_id, FocusRecord.duration_minutes >= BOARD_MIN_SESSION,
                    FocusRecord.record_date <= ref.isoformat(),
                    or_(FocusRecord.verified.is_(None), FocusRecord.verified.is_(True)))
            .group_by(FocusRecord.record_date).all())
    weeks: Dict[date, int] = defaultdict(int)
    for day, minutes in rows:
        weeks[timeutil.monday_of(date.fromisoformat(day))] += min(int(minutes or 0), BOARD_DAILY_CAP)
    return {b["key"]: sum(1 for m in weeks.values() if m >= b["minutes"]) for b in WEEK_BADGES}


def week_self(db: Session, user: User, ref: Optional[date] = None) -> dict:
    """本周有效专注、和上周同期（周一到今天同一个星期几）比、周徽章。"""
    ref = ref or timeutil.today()
    week_start = timeutil.monday_of(ref)
    mine = board_minutes(db, week_start, ref, [user.id]).get(user.id, 0)
    last = board_minutes(db, week_start - timedelta(days=7), ref - timedelta(days=7), [user.id]).get(user.id, 0)
    earned = week_badges_earned(db, user.id, ref)
    return {
        "minutes": mine,
        "last_week_minutes": last,
        "diff": mine - last,
        "badges": [{**b, "earned": mine >= b["minutes"], "times": earned.get(b["key"], 0)} for b in WEEK_BADGES],
    }


def _user_levels(db: Session, ids: List[int]) -> Dict[int, int]:
    if not ids:
        return {}
    rows = db.query(XpEvent.user_id, func.sum(XpEvent.amount)).filter(XpEvent.user_id.in_(ids)).group_by(XpEvent.user_id)
    return {uid: level_info(int(xp or 0))["level"] for uid, xp in rows}


def _board_entry(rank: int, u: User, minutes: int, me: User, level: int) -> dict:
    from app.services import stickers

    return {
        "rank": rank,
        "user_id": u.id,
        "name": u.full_name or u.username,
        "avatar": u.avatar or "🦉",
        "avatar_url": avatar_url(u),
        "minutes": int(minutes),
        "level": level,
        "frame": frame_for(level),
        # 对方在个人主页挑出来展示的等级贴纸（最多 3 张）
        "stickers": stickers.showcase_items(u, level),
        "is_me": u.id == me.id,
        "is_demo": bool(u.is_demo) and u.id != me.id,
    }


def weekly_leaderboard(db: Session, me: User, limit: Optional[int] = None, ref: Optional[date] = None) -> dict:
    ref = ref or timeutil.today()
    week_start = timeutil.monday_of(ref)
    base = {"week_start": week_start.isoformat(), "metric": "focus_minutes", "self": week_self(db, me, ref),
            "opted_out": bool(me.board_opt_out)}
    if me.board_opt_out:
        return {**base, "entries": [], "me": None, "total": 0}
    totals = board_minutes(db, week_start, ref)
    query = db.query(User).filter(User.id.in_([uid for uid, m in totals.items() if m > 0]), User.is_active.is_(True),
                                  or_(User.board_opt_out.is_(None), User.board_opt_out.is_(False)))
    if not me.is_demo:
        query = query.filter(or_(User.is_demo.is_(False), User.id == me.id))
    users = sorted(query.all(), key=lambda u: (-totals[u.id], u.id))
    levels = _user_levels(db, [u.id for u in users] + [me.id])
    entries = [_board_entry(i, u, totals[u.id], me, levels.get(u.id, 1)) for i, u in enumerate(users, start=1)]
    mine = next((e for e in entries if e["is_me"]), None) or _board_entry(len(entries) + 1, me, 0, me, levels.get(me.id, 1))
    return {**base, "entries": entries[:limit] if limit else entries, "me": mine, "total": len(entries)}


def group_leaderboard(db: Session, me: User, member_ids: List[int], ref: Optional[date] = None) -> dict:
    """小组内本周排行：和全站周榜同一口径（有效专注分钟），没有专注的成员也列出（0 分钟垫底）。"""
    ref = ref or timeutil.today()
    week_start = timeutil.monday_of(ref)
    if not member_ids:
        return {"week_start": week_start.isoformat(), "metric": "focus_minutes", "entries": [], "me": None,
                "total": 0, "total_minutes": 0}
    totals = board_minutes(db, week_start, ref, member_ids)
    users = db.query(User).filter(User.id.in_(member_ids)).all()
    users.sort(key=lambda u: (-int(totals.get(u.id) or 0), u.id))
    levels = _user_levels(db, member_ids)
    entries = []
    for index, u in enumerate(users, start=1):
        entry = _board_entry(index, u, totals.get(u.id, 0), me, levels.get(u.id, 1))
        entry["is_demo"] = False
        # 组员在个人主页挑出来展示的成就（最多 3 个）
        entry["badges"] = showcase_items(db, u)
        entries.append(entry)
    mine = next((entry for entry in entries if entry["is_me"]), None)
    return {"week_start": week_start.isoformat(), "metric": "focus_minutes", "entries": entries, "me": mine,
            "total": len(entries), "total_minutes": sum(e["minutes"] for e in entries)}


def heatmap(db: Session, user_id: int, weeks: int = 16, ref: Optional[date] = None) -> dict:
    ref = ref or timeutil.today()
    start = timeutil.monday_of(ref) - timedelta(weeks=weeks - 1)
    minutes = focus_minutes_by_day(db, user_id, since=start)
    tasks = completed_tasks_by_day(db, user_id, since=start)

    def level(m: int, t: int) -> int:
        # 没达到打卡标准的日子不上色，与连续天数口径一致
        if not is_checked_in(m, t):
            return 0
        if m >= 120:
            return 4
        if m >= 60:
            return 3
        if m >= 30:
            return 2
        return 1

    days = []
    cursor = start
    while cursor <= ref:
        key = cursor.isoformat()
        m, t = minutes.get(key, 0), tasks.get(key, 0)
        days.append({"date": key, "minutes": m, "tasks": t, "level": level(m, t), "checked_in": is_checked_in(m, t)})
        cursor += timedelta(days=1)
    return {"start": start.isoformat(), "end": ref.isoformat(), "weeks": weeks, "days": days, "rule": streak_rule()}


def subject_breakdown(db: Session, user_id: int, days: int = 30, ref: Optional[date] = None) -> List[dict]:
    ref = ref or timeutil.today()
    since = (ref - timedelta(days=days - 1)).isoformat()
    rows = (
        db.query(func.coalesce(FocusRecord.subject, "自由专注"), func.sum(FocusRecord.duration_minutes))
        .filter(FocusRecord.user_id == user_id, FocusRecord.record_date >= since)
        .group_by(func.coalesce(FocusRecord.subject, "自由专注"))
        .order_by(func.sum(FocusRecord.duration_minutes).desc())
        .all()
    )
    items = [{"subject": subject or "自由专注", "minutes": int(total or 0)} for subject, total in rows if total]
    if len(items) > 6:
        rest = sum(item["minutes"] for item in items[5:])
        items = items[:5] + [{"subject": "其他", "minutes": rest}]
    return items


def subject_stats(db: Session, user_id: int, days: int = 30, ref: Optional[date] = None, top: int = 8) -> dict:
    """按科目统计专注分钟与占比（科目为空记作"自由专注"，超过 top 个时其余合并为"其他"）。"""
    ref = ref or timeutil.today()
    since = ref - timedelta(days=days - 1)
    label = func.coalesce(func.nullif(FocusRecord.subject, ""), "自由专注")
    rows = (
        db.query(label, func.sum(FocusRecord.duration_minutes), func.count(FocusRecord.id))
        .filter(FocusRecord.user_id == user_id, FocusRecord.record_date >= since.isoformat(),
                FocusRecord.record_date <= ref.isoformat())
        .group_by(label)
        .order_by(func.sum(FocusRecord.duration_minutes).desc())
        .all()
    )
    items = [{"subject": s, "minutes": int(m or 0), "sessions": int(c or 0)} for s, m, c in rows if m]
    if len(items) > top:
        rest = items[top - 1:]
        items = items[: top - 1] + [{"subject": "其他", "minutes": sum(i["minutes"] for i in rest),
                                      "sessions": sum(i["sessions"] for i in rest)}]
    total = sum(item["minutes"] for item in items)
    for item in items:
        item["percent"] = round(item["minutes"] / total * 100, 1) if total else 0
    return {"days": days, "start": since.isoformat(), "end": ref.isoformat(), "total_minutes": total, "items": items}
