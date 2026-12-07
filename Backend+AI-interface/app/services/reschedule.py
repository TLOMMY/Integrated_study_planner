# -*- coding: utf-8 -*-
"""
改期、推迟与计划健康度。

- place_on_day：把一批任务挪到某天。原来的时刻在那天空着就保留，否则在空闲段里依次排开
  （空闲段与一键排今天一致：planner.free_slots，避开课程前后 10 分钟、现在以前、偏好之外的时段），
  不再把两天的任务原样叠到同一天。
- postpone：一键推迟（今天稍后 / 明天 / 选日期），不超过最晚截止日；那天排不下时顺延到下一天。
- record_due_change：所有改期入口都经过这里。改到更晚的日期记一条推迟流水；
  改回推迟前的日期（撤销）时把当天那条抵消掉。
- health：近 7 天推迟量、多次推迟、未来负荷、截止前排不下、逾期，算出 ok / notice / adjust 三档。
- spread_preview：把逾期和多次推迟的任务平均分到截止日前的空闲段，每天不超过每日学习时长。
- lighten_candidates：低优先级、长时间没动的任务，供"减负"批量处理。
"""

from collections import defaultdict
from datetime import date, timedelta
from typing import Dict, Iterable, List, Optional, Tuple

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.ai.planner import free_slots
from app.core import timeutil
from app.core.errors import ApiError
from app.models import StudyTask, TaskPostpone, User
from app.services import prefs as prefs_service
from app.services import schedule
from app.services.tasks import apply_schedule, shift_reminder, task_anchor, task_to_dict, visible_tasks

DEFAULT_DAILY_CAP = 180
# 没设最晚截止日时，推迟最多往后找几天的空位；自动分散默认排到未来几天
ROLL_DAYS = 7
# 健康度阈值（见企划 8.4）
NOTICE_POSTPONE_DAYS = 10
ADJUST_POSTPONE_DAYS = 20
ADJUST_MIN_TASKS = 3
PER_TASK_CAP = 3
MULTI_POSTPONE = 3
OVERLOAD_RATIO = 1.2
OVERDUE_IMPORTANT = 10


def _hm(value) -> Optional[str]:
    return value.strftime("%H:%M") if value else None


def _label(day: date) -> str:
    today = timeutil.today()
    if day == today:
        return "今天"
    if day == today + timedelta(days=1):
        return "明天"
    return f"{day.month}/{day.day}"


def daily_cap(db: Session, user: User) -> int:
    return int(prefs_service.effective(db, user).get("daily_minutes") or DEFAULT_DAILY_CAP)


# ---------------------------------------------------------------- 推迟流水
def record_due_change(db: Session, user: User, task: StudyTask, old_due: Optional[str], new_due: Optional[str],
                      kind: str = "move") -> None:
    """改期后调用：改到更晚记一条推迟；改回今天最近一次推迟前的日期视为撤销，抵消那一条。"""
    if not old_due or not new_due or old_due == new_due or task.completed or task.id is None:
        return
    if new_due > old_due:
        days = (date.fromisoformat(new_due) - date.fromisoformat(old_due)).days
        db.add(TaskPostpone(user_id=user.id, task_id=task.id, from_date=old_due, to_date=new_due, days=days,
                            kind=kind, event_date=timeutil.today()))
        task.postpone_count = int(task.postpone_count or 0) + 1
        return
    last = (db.query(TaskPostpone).filter(TaskPostpone.user_id == user.id, TaskPostpone.task_id == task.id)
            .order_by(TaskPostpone.id.desc()).first())
    if last and last.to_date == old_due and last.from_date == new_due and last.event_date == timeutil.today():
        db.delete(last)
        task.postpone_count = max(0, int(task.postpone_count or 0) - 1)


def postpone_history(db: Session, user: User, task: StudyTask) -> dict:
    rows = (db.query(TaskPostpone).filter(TaskPostpone.user_id == user.id, TaskPostpone.task_id == task.id)
            .order_by(TaskPostpone.id.desc()).limit(30).all())
    return {
        "task_id": task.id,
        "postpone_count": int(task.postpone_count or 0),
        "first_due_date": task.first_due_date,
        "deadline": task.deadline,
        "items": [{"from_date": r.from_date, "to_date": r.to_date, "days": int(r.days or 0), "kind": r.kind,
                   "at": r.created_at.isoformat(timespec="minutes") if r.created_at else None} for r in rows],
    }


# ---------------------------------------------------------------- 空闲时段
def day_busy(db: Session, user: User, day: date, exclude: Iterable[int] = ()) -> List[Tuple[str, str]]:
    """某天已占用的时段：课程 + 未完成的定时任务（exclude 里的任务除外）。"""
    skip = set(exclude)
    busy = [(c.start_time, c.end_time) for c in schedule.courses_on_date(db, user, day)]
    timed = visible_tasks(db.query(StudyTask).filter(
        StudyTask.user_id == user.id, StudyTask.due_date == day.isoformat(),
        StudyTask.start_time.isnot(None), StudyTask.completed.is_(False))).all()
    busy += [(_hm(t.start_time), _hm(t.end_time)) for t in timed if t.end_time and t.id not in skip]
    return busy


def _can_keep(day: date, start_hm: str, minutes: int, busy: List[Tuple[str, str]]) -> bool:
    """原来的时刻在这天能不能直接用：不早于现在、不跨午夜、不和课程或其他任务重叠。"""
    start = timeutil.hm_to_minutes(start_hm)
    end = start + minutes
    today = timeutil.today()
    if end > 24 * 60 or day < today:
        return False
    if day == today:
        current = timeutil.now()
        if start < current.hour * 60 + current.minute:
            return False
    return not any(start < timeutil.hm_to_minutes(e) and timeutil.hm_to_minutes(s) < end for s, e in busy)


def find_slot(day: date, minutes: int, busy: List[Tuple[str, str]], pref: Optional[dict] = None) -> Optional[str]:
    for slot in free_slots(busy, day, pref=pref):
        if slot["minutes"] >= minutes:
            return slot["start"]
    return None


def _end_hm(start_hm: str, minutes: int) -> str:
    return timeutil.minutes_to_hm(timeutil.hm_to_minutes(start_hm) + minutes)


def move_task(db: Session, user: User, task: StudyTask, day_iso: Optional[str], start_hm: Optional[str],
              kind: str = "move") -> None:
    """改期的唯一出口：改日期 / 时刻，提醒跟着平移，记推迟流水。"""
    old_due = task.due_date
    old_anchor = task_anchor(task)
    apply_schedule(task, day_iso, start_hm if day_iso else None, int(task.duration_minutes or 30))
    shift_reminder(task, old_anchor)
    record_due_change(db, user, task, old_due, day_iso, kind)


def place_on_day(db: Session, user: User, tasks: List[StudyTask], day: date, kind: str = "move",
                 untimed_overflow: bool = False) -> dict:
    """
    把任务挪到 day。定时任务按原来的时刻先后处理：原时刻空着就保留，否则找空闲段依次排开。
    排不下的：untimed_overflow=True 时改成当天不定时（用户明确选了这一天），否则留在原处由调用方询问。
    """
    pref = prefs_service.effective(db, user)
    busy = day_busy(db, user, day, exclude=[t.id for t in tasks])
    moved, untimed, overflow = [], [], []
    ordered = sorted(tasks, key=lambda t: (t.start_time is None, _hm(t.start_time) or "", -int(t.priority or 0), t.id))
    for task in ordered:
        start = _hm(task.start_time)
        if task.completed or not start:
            move_task(db, user, task, day.isoformat(), start, kind)
            moved.append(task)
            continue
        minutes = int(task.duration_minutes or 30)
        chosen = start if _can_keep(day, start, minutes, busy) else find_slot(day, minutes, busy, pref)
        if chosen:
            move_task(db, user, task, day.isoformat(), chosen, kind)
            busy.append((chosen, _end_hm(chosen, minutes)))
            moved.append(task)
        elif untimed_overflow:
            move_task(db, user, task, day.isoformat(), None, kind)
            moved.append(task)
            untimed.append(task)
        else:
            overflow.append(task)
    return {"moved": moved, "untimed": untimed, "overflow": overflow}


# ---------------------------------------------------------------- 一键推迟
def postpone(db: Session, user: User, task: StudyTask, target: str, date_str: Optional[str] = None) -> dict:
    if task.completed:
        raise ApiError(409, "任务已经完成了")
    today = timeutil.today()
    if target == "later":
        start_day = today
    elif target == "tomorrow":
        start_day = today + timedelta(days=1)
    else:
        start_day = timeutil.parse_date(date_str)
        if start_day is None:
            raise ApiError(422, "请选择要推迟到的日期")
        if start_day < today:
            raise ApiError(422, "不能推迟到已经过去的日期")
    deadline = timeutil.parse_date(task.deadline)
    if deadline and start_day > deadline:
        raise ApiError(422, f"不能晚于最晚截止日 {deadline.month}/{deadline.day}")

    # 今天稍后：一定给它一个时段；其余情况只有原本定了时刻的任务才找时段，不定时的任务只改日期
    timed = target == "later" or task.start_time is not None
    minutes = int(task.duration_minutes or 30)
    limit = deadline or start_day + timedelta(days=ROLL_DAYS - 1)
    pref = prefs_service.effective(db, user)
    original = _hm(task.start_time)
    before = {"due_date": task.due_date, "start_time": original}
    day = start_day
    while day <= limit:
        chosen = None
        if timed:
            busy = day_busy(db, user, day, exclude=[task.id])
            keep = target != "later" and original and _can_keep(day, original, minutes, busy)
            chosen = original if keep else find_slot(day, minutes, busy, pref)
        if not timed or chosen:
            move_task(db, user, task, day.isoformat(), chosen, "postpone")
            when = f"{_label(day)} {chosen}" if chosen else _label(day)
            rolled = day != start_day
            message = (f"{_label(start_day)}没有空位，已顺延到{when}" if rolled else f"已推迟到{when}")
            return {"task": task_to_dict(task), "before": before, "rolled": rolled, "message": message}
        day += timedelta(days=1)
    if deadline:
        raise ApiError(409, "截止日前已经没有空位了，可以把任务拆小，或让 AI 帮忙重新规划")
    raise ApiError(409, f"往后 {ROLL_DAYS} 天都没有足够长的空闲时段，可以把任务拆小，或让 AI 帮忙重新规划")


# ---------------------------------------------------------------- 计划健康度
def _open_tasks(db: Session, user: User) -> List[StudyTask]:
    return visible_tasks(db.query(StudyTask).filter(StudyTask.user_id == user.id, StudyTask.completed.is_(False))).all()


def _postpone_stats(db: Session, user: User, today: date) -> Dict[int, int]:
    """近 7 天每个任务的推迟天数（只算还存在的任务）。"""
    since = today - timedelta(days=6)
    rows = (db.query(TaskPostpone.task_id, func.sum(TaskPostpone.days))
            .join(StudyTask, StudyTask.id == TaskPostpone.task_id)
            .filter(TaskPostpone.user_id == user.id, TaskPostpone.event_date >= since)
            .group_by(TaskPostpone.task_id).all())
    return {task_id: int(days or 0) for task_id, days in rows if days}


def health(db: Session, user: User, ref: Optional[date] = None) -> dict:
    today = ref or timeutil.today()
    key = today.isoformat()
    cap = daily_cap(db, user)
    open_tasks = _open_tasks(db, user)
    per_task = _postpone_stats(db, user, today)
    total_days = sum(per_task.values())
    capped_days = sum(min(days, PER_TASK_CAP) for days in per_task.values())
    multi = sorted((t for t in open_tasks if int(t.postpone_count or 0) >= MULTI_POSTPONE),
                   key=lambda t: -int(t.postpone_count or 0))
    week_end = (today + timedelta(days=6)).isoformat()
    week_minutes = sum(int(t.duration_minutes or 0) for t in open_tasks if t.due_date and key <= t.due_date <= week_end)
    week_capacity = cap * 7
    since14 = (today - timedelta(days=14)).isoformat()
    overdue = [t for t in open_tasks if t.due_date and t.due_date < key]
    overdue_important = [t for t in overdue if t.due_date >= since14 and int(t.priority or 0) >= 2]

    # 截止前排不下：过了最晚截止日还没完成，或截止日前要做的总时长超过每天的学习时长 × 剩余天数
    late = [t for t in open_tasks if t.deadline and t.deadline < key]
    infeasible = None
    for deadline in sorted({t.deadline for t in open_tasks if t.deadline and t.deadline >= key}):
        need = sum(int(t.duration_minutes or 0) for t in open_tasks if t.deadline and key <= t.deadline <= deadline)
        capacity = cap * ((date.fromisoformat(deadline) - today).days + 1)
        if need > capacity:
            infeasible = {"deadline": deadline, "need": need, "capacity": capacity}
            break

    notice, adjust = [], []
    if total_days >= NOTICE_POSTPONE_DAYS:
        notice.append({"code": "postponed", "text": f"最近 7 天推迟了 {len(per_task)} 个任务，合计 {total_days} 天"})
    if multi:
        first = multi[0]
        text = (f"「{first.title}」已经推迟了 {first.postpone_count} 次" if len(multi) == 1
                else f"{len(multi)} 个任务都推迟了 {MULTI_POSTPONE} 次以上")
        notice.append({"code": "multi", "text": text})
    if week_minutes > week_capacity * OVERLOAD_RATIO:
        notice.append({"code": "overload",
                       "text": f"未来 7 天排了约 {round(week_minutes / 60)} 小时，按每天 {cap} 分钟算偏多"})
    if capped_days >= ADJUST_POSTPONE_DAYS and len(per_task) >= ADJUST_MIN_TASKS:
        adjust.append({"code": "postponed_many", "text": f"最近 7 天推迟了 {len(per_task)} 个任务，合计 {total_days} 天"})
        # 和"提醒"档的推迟条说的是同一件事，只留一条
        notice = [n for n in notice if n["code"] != "postponed"]
    if late:
        adjust.append({"code": "late", "text": f"{len(late)} 个任务已经过了最晚截止日"})
    elif infeasible:
        day = date.fromisoformat(infeasible["deadline"])
        adjust.append({"code": "infeasible", "text": f"截止到 {day.month}/{day.day} 的任务约需 "
                                                     f"{round(infeasible['need'] / 60, 1)} 小时，按每天 {cap} 分钟排不下"})
    if len(overdue_important) >= OVERDUE_IMPORTANT:
        adjust.append({"code": "overdue", "text": f"近两周有 {len(overdue_important)} 个中高优先级任务逾期"})

    level = "adjust" if adjust else "notice" if notice else "ok"
    message = {"adjust": "计划需要调整一下，选一个办法？", "notice": "最近推迟有点多，要不要重新排一下？", "ok": ""}[level]
    return {
        "date": key,
        "level": level,
        "message": message,
        "reasons": adjust + notice,
        "stats": {
            "postponed_tasks": len(per_task),
            "postponed_days": total_days,
            "multi_postponed": len(multi),
            "week_minutes": week_minutes,
            "week_capacity": week_capacity,
            "overdue": len(overdue),
            "overdue_important": len(overdue_important),
            "late": len(late),
            "daily_cap": cap,
        },
    }


def _trouble_tasks(db: Session, user: User, today: date) -> List[StudyTask]:
    """需要重新安排的任务：逾期的 + 推迟了 3 次以上的，按截止日、优先级排序。"""
    key = today.isoformat()
    picked = [t for t in _open_tasks(db, user)
              if (t.due_date and t.due_date < key) or int(t.postpone_count or 0) >= MULTI_POSTPONE]
    picked.sort(key=lambda t: (t.deadline or "9999-12-31", -int(t.priority or 0), t.due_date or "9999-12-31", t.id))
    return picked


def ai_prompt(db: Session, user: User, ref: Optional[date] = None) -> str:
    """带去 AI 对话的说明：要重排的任务、各自的截止日、未来 7 天每天大约的空闲时间。"""
    today = ref or timeutil.today()
    cap = daily_cap(db, user)
    pref = prefs_service.effective(db, user)
    lines = ["我的学习计划最近推迟得比较多，请帮我重新安排未来 7 天。", "", "需要重新安排的任务："]
    tasks = _trouble_tasks(db, user, today)[:20]
    for t in tasks:
        parts = [f"约 {int(t.duration_minutes or 30)} 分钟"]
        if t.subject:
            parts.insert(0, t.subject)
        if t.due_date:
            parts.append(f"原定 {t.due_date}")
        if t.deadline:
            parts.append(f"最晚 {t.deadline} 前完成")
        if int(t.postpone_count or 0):
            parts.append(f"已推迟 {t.postpone_count} 次")
        lines.append(f"- {t.title}（{'，'.join(parts)}）")
    if not tasks:
        lines.append("- （没有逾期任务，主要是最近推迟得多）")
    lines += ["", "未来 7 天每天大约的空闲时间："]
    for offset in range(7):
        day = today + timedelta(days=offset)
        free = sum(s["minutes"] for s in free_slots(day_busy(db, user, day), day, pref=pref))
        lines.append(f"- {day.month}/{day.day} {timeutil.weekday_label(day)}：约 {free} 分钟")
    lines += ["", f"每天的学习时长不超过 {cap} 分钟，不要把任务都堆到同一天。请先给出安排，我确认后再写入。"]
    return "\n".join(lines)


# ---------------------------------------------------------------- 自动分散
def spread_preview(db: Session, user: User, ref: Optional[date] = None) -> dict:
    today = ref or timeutil.today()
    cap = daily_cap(db, user)
    pref = prefs_service.effective(db, user)
    candidates = _trouble_tasks(db, user, today)
    ids = {t.id for t in candidates}
    horizon = today + timedelta(days=ROLL_DAYS - 1)
    far = max([horizon] + [d for d in (timeutil.parse_date(t.deadline) for t in candidates) if d])
    load: Dict[date, int] = defaultdict(int)
    for t in _open_tasks(db, user):
        day = timeutil.parse_date(t.due_date)
        if t.id not in ids and day and today <= day <= far:
            load[day] += int(t.duration_minutes or 0)
    busy: Dict[date, List[Tuple[str, str]]] = {}

    items, unplaced = [], []
    for task in candidates:
        minutes = int(task.duration_minutes or 30)
        deadline = timeutil.parse_date(task.deadline)
        limit = deadline if deadline and deadline >= today else horizon
        days = [today + timedelta(days=i) for i in range((limit - today).days + 1)]
        # 平均分：先试已排时长最少的那天
        placed = None
        for day in sorted(days, key=lambda d: (load[d], d)):
            if load[day] + minutes > cap:
                continue
            if day not in busy:
                busy[day] = day_busy(db, user, day, exclude=ids)
            start = find_slot(day, minutes, busy[day], pref)
            if start:
                busy[day].append((start, _end_hm(start, minutes)))
                load[day] += minutes
                placed = (day, start)
                break
        if placed is None:
            unplaced.append({"task_id": task.id, "title": task.title})
            continue
        items.append({"task_id": task.id, "title": task.title, "subject": task.subject or "",
                      "from_date": task.due_date, "from_time": _hm(task.start_time),
                      "date": placed[0].isoformat(), "start_time": placed[1], "minutes": minutes})
    items.sort(key=lambda i: (i["date"], i["start_time"]))
    return {"items": items, "unplaced": unplaced, "cap_minutes": cap}


def apply_schedule_items(db: Session, user: User, items: List[dict], kind: str) -> dict:
    """按给定的日期 / 时刻逐个改期（自动分散、撤销、移到收集箱共用），返回改之前的样子供撤销。"""
    ids = [int(i["id"]) for i in items]
    tasks = {t.id: t for t in db.query(StudyTask).filter(StudyTask.user_id == user.id, StudyTask.id.in_(ids)).all()}
    if len(tasks) != len(set(ids)):
        raise ApiError(404, "部分任务不存在或已被删除，请刷新后重试")
    before = []
    for item in items:
        task = tasks[int(item["id"])]
        if task.completed and kind != "undo":
            continue
        before.append({"id": task.id, "due_date": task.due_date, "start_time": _hm(task.start_time)})
        move_task(db, user, task, item.get("due_date"), item.get("start_time"), kind)
    return {"before": before, "tasks": [task_to_dict(tasks[i]) for i in dict.fromkeys(ids)]}


# ---------------------------------------------------------------- 减负
def lighten_candidates(db: Session, user: User, ref: Optional[date] = None) -> List[dict]:
    today = ref or timeutil.today()
    week_ago = (today - timedelta(days=7)).isoformat()
    stale = timeutil.now() - timedelta(days=14)
    key = today.isoformat()
    result = []
    for t in _open_tasks(db, user):
        if int(t.priority or 0) > 1:
            continue
        if t.due_date and t.due_date <= week_ago:
            reason = f"逾期 {(today - date.fromisoformat(t.due_date)).days} 天"
        elif (t.updated_at or t.created_at) and (t.updated_at or t.created_at) < stale and (not t.due_date or t.due_date < key):
            reason = "两周没有动过"
        else:
            continue
        result.append({**task_to_dict(t, today), "reason": reason})
    result.sort(key=lambda t: (t["due_date"] or "9999-12-31", t["id"]))
    return result[:30]
