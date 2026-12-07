# -*- coding: utf-8 -*-
"""成长体系：XP 流水与成就解锁记录。"""

from sqlalchemy import Column, Date, DateTime, ForeignKey, Integer, String, UniqueConstraint

from app.core.database import Base
from app.core.timeutil import now, today


class XpEvent(Base):
    """
    XP 流水。每条奖励都有 ref，(user_id, reason, ref) 唯一，
    保证"同一任务完成两次只加一次分""每日目标一天只奖励一次"。
    """

    __tablename__ = "xp_events"
    __table_args__ = (UniqueConstraint("user_id", "reason", "ref", name="uq_xp_event_ref"),)

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    amount = Column(Integer, nullable=False)
    reason = Column(String(40), nullable=False)
    ref = Column(String(80), nullable=False)
    event_date = Column(Date, default=today, index=True)
    created_at = Column(DateTime, default=now)


class UserAchievement(Base):
    __tablename__ = "user_achievements"
    __table_args__ = (UniqueConstraint("user_id", "code", name="uq_user_achievement"),)

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    code = Column(String(40), nullable=False)
    unlocked_at = Column(DateTime, default=now)


class TaskPostpone(Base):
    """
    任务推迟流水：每次把未完成任务从某天挪到更晚的一天记一条。
    days = 推迟的天数（任务·天），用于计划健康度；undo 撤销时删掉对应的那条。
    kind：postpone 一键推迟 / move 批量移动、拖动改期 / edit 编辑里改日期 / spread 自动分散。
    task_id 不设外键：任务删除后流水留着也不影响（健康度只统计还存在的任务）。
    """

    __tablename__ = "task_postpones"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    task_id = Column(Integer, nullable=False, index=True)
    from_date = Column(String(10), nullable=False)
    to_date = Column(String(10), nullable=False)
    days = Column(Integer, default=0)
    kind = Column(String(20), default="postpone")
    event_date = Column(Date, default=today, index=True)
    created_at = Column(DateTime, default=now)


class Recovery(Base):
    """
    复苏模式（回归三步）：某天进入复苏后的记录，一天一条。
    第 1、2 步（专注 10 分钟、完成 1 个任务）从当天的记录现算；第 3 步"看一眼本周安排"要用户点一下，记在 week_viewed_at。
    reason：streak_break 断签 / inactive 连续 3 天没打卡 / manual 用户在健康度提示里选了"先从小事开始"。
    """

    __tablename__ = "recoveries"
    __table_args__ = (UniqueConstraint("user_id", "day", name="uq_recovery_day"),)

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    day = Column(String(10), nullable=False)
    reason = Column(String(20), default="manual")
    week_viewed_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    xp = Column(Integer, default=0)
    # 这次回归补回的断签天数（每月最多修复 1 次）
    repaired_days = Column(Integer, default=0)
    created_at = Column(DateTime, default=now)


class DailyQuest(Base):
    """
    每日任务：一天一条。三项的进度从当天的专注和任务记录现算，这里只记轮换项、是否换过、宝箱。
    rotation：第三项（轮换项）的 code；swapped：当天已经换过一次。
    """

    __tablename__ = "daily_quests"
    __table_args__ = (UniqueConstraint("user_id", "day", name="uq_daily_quest_day"),)

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    day = Column(String(10), nullable=False)
    rotation = Column(String(30), nullable=False)
    swapped = Column(Integer, default=0)
    chest_xp = Column(Integer, nullable=True)
    chest_opened_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=now)
