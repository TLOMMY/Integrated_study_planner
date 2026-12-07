# -*- coding: utf-8 -*-
"""请求体校验模型。响应统一由各 service 的 *_to_dict 构造。"""

import re
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

DATE_PATTERN = r"^\d{4}-\d{2}-\d{2}$"
TIME_PATTERN = r"^([01]\d|2[0-3]):[0-5]\d$"


class _Base(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)


# ---------------------------------------------------------------- 认证 / 用户
class RegisterIn(_Base):
    email: EmailStr
    password: str = Field(min_length=6, max_length=64)
    full_name: Optional[str] = Field(default=None, max_length=40)
    username: Optional[str] = Field(default=None, min_length=3, max_length=50)
    # 邮箱验证码（选填；服务器开启 REQUIRE_EMAIL_VERIFY 时必填）
    code: Optional[str] = Field(default=None, max_length=10)
    # 同意的隐私政策 / 用户协议版本（新版前端必传；选填，旧客户端不传也能注册）
    agreed_terms_version: Optional[str] = Field(default=None, max_length=20)


class LoginIn(_Base):
    identifier: Optional[str] = None
    email: Optional[str] = None
    username: Optional[str] = None
    password: str = Field(min_length=1, max_length=64)
    # 30 天内免登录（默认不勾选；公共电脑上不要勾）
    remember: bool = False

    @model_validator(mode="after")
    def _need_identifier(self):
        if not (self.identifier or self.email or self.username):
            raise ValueError("请输入邮箱或用户名")
        return self

    @property
    def account(self) -> str:
        return (self.identifier or self.email or self.username or "").strip()


class BoardOptOutIn(_Base):
    opt_out: bool


class RefreshIn(_Base):
    """续期时带上登录时的选择：remember=True 续成 30 天，否则 24 小时。"""

    remember: bool = False


class UserUpdateIn(_Base):
    full_name: Optional[str] = Field(default=None, min_length=1, max_length=40)
    avatar: Optional[str] = Field(default=None, min_length=1, max_length=8)
    daily_goal_minutes: Optional[int] = Field(default=None, ge=10, le=600)
    # 界面主题名（default / dark / …），由前端主题注册表定义
    theme: Optional[str] = Field(default=None, pattern=r"^[a-z0-9-]{2,30}$")


class PasswordIn(_Base):
    old_password: str = Field(min_length=1, max_length=64)
    new_password: str = Field(min_length=6, max_length=64)


class EmailChangeIn(_Base):
    email: EmailStr
    password: str = Field(min_length=1, max_length=64)
    # 新邮箱的验证码（开启邮箱验证时必填；未开启时填了也会校验并标记为已验证）
    code: Optional[str] = Field(default=None, max_length=10)


PHONE_PATTERN = r"^1[3-9]\d{9}$"


class PhoneChangeIn(_Base):
    # 留空表示解绑
    phone: Optional[str] = Field(default=None, max_length=20)
    password: str = Field(min_length=1, max_length=64)

    @field_validator("phone")
    @classmethod
    def _phone(cls, value):
        if value in (None, ""):
            return None
        value = re.sub(r"[\s-]", "", value)
        if value.startswith("+86"):
            value = value[3:]
        if not re.match(PHONE_PATTERN, value):
            raise ValueError("请输入 11 位中国大陆手机号")
        return value


class PasswordConfirmIn(_Base):
    password: str = Field(min_length=1, max_length=64)


SEGMENT = Literal["morning", "afternoon", "evening"]


class StudyPrefsIn(_Base):
    """学习时段偏好：auto 按专注记录自动判断，custom 使用下面的设定。AI 排程会读取。"""

    mode: Literal["auto", "custom"] = "auto"
    segments: List[SEGMENT] = Field(default_factory=list, max_length=3)
    avoid: List[SEGMENT] = Field(default_factory=list, max_length=2)
    earliest: str = Field(default="08:00", pattern=TIME_PATTERN)
    latest: str = Field(default="22:00", pattern=TIME_PATTERN)
    block_minutes: int = Field(default=45, ge=20, le=120)
    rest_minutes: int = Field(default=10, ge=0, le=30)
    daily_minutes: Optional[int] = Field(default=None, ge=30, le=360)

    @model_validator(mode="after")
    def _range(self):
        if self.latest <= self.earliest:
            raise ValueError("最晚时间必须晚于最早时间")
        if set(self.segments) & set(self.avoid):
            raise ValueError("同一个时段不能既偏好又避开")
        return self


class FeedbackIn(_Base):
    category: Literal["bug", "suggestion", "ui", "other"] = "bug"
    content: str = Field(min_length=5, max_length=2000)
    contact: Optional[str] = Field(default=None, max_length=100)
    page: Optional[str] = Field(default=None, max_length=200)
    client: Optional[str] = Field(default=None, max_length=300)
    # 先通过 POST /feedback/images 上传得到的截图名（最多 3 张）
    images: List[str] = Field(default_factory=list, max_length=3)


# ---------------------------------------------------------------- 任务
TASK_TAG_MAX = 5
TASK_TAG_LEN = 12
TASK_LIST_LEN = 20
TASK_CHECKLIST_MAX = 30
TASK_LINKS_MAX = 10
REMIND_PATTERN = r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(:\d{2})?$"


class ChecklistItemIn(_Base):
    """子任务：id 由前端生成（不传则服务器补），标题 1-100 字。"""

    id: Optional[str] = Field(default=None, max_length=40, pattern=r"^[A-Za-z0-9_-]{1,40}$")
    title: str = Field(min_length=1, max_length=100)
    done: bool = False


class TaskLinkIn(_Base):
    """学习资源链接：只允许 http / https。source 如 bilibili / web / ai，不传时服务器按域名判断。"""

    title: Optional[str] = Field(default=None, max_length=100)
    url: str = Field(min_length=8, max_length=500)
    source: Optional[str] = Field(default=None, max_length=20, pattern=r"^[a-z0-9_-]{1,20}$")

    @field_validator("url")
    @classmethod
    def _http_only(cls, value):
        from urllib.parse import urlsplit

        parts = urlsplit(value)
        if parts.scheme.lower() not in ("http", "https") or not parts.netloc or re.search(r"\s", value):
            raise ValueError("链接只支持 http:// 或 https:// 开头的网址")
        return value


def _clean_tags(value):
    if value is None:
        return value
    tags = []
    for raw in value:
        tag = str(raw or "").strip().lstrip("#").strip()
        if not tag:
            continue
        if len(tag) > TASK_TAG_LEN:
            raise ValueError(f"标签最多 {TASK_TAG_LEN} 个字：{tag[:TASK_TAG_LEN]}…")
        if tag not in tags:
            tags.append(tag)
    if len(tags) > TASK_TAG_MAX:
        raise ValueError(f"每个任务最多 {TASK_TAG_MAX} 个标签")
    return tags


def _clean_remind(value):
    if value in (None, ""):
        return None
    from datetime import datetime

    try:
        datetime.fromisoformat(value.replace(" ", "T"))
    except ValueError:
        raise ValueError("提醒时间格式应为 YYYY-MM-DDTHH:MM")
    return value.replace(" ", "T")[:16]


class _TaskExtras(_Base):
    """v4 任务扩展字段：标签、清单分组、子任务、学习资源链接、提醒时间。"""

    tags: Optional[List[str]] = Field(default=None, max_length=20)
    list_name: Optional[str] = Field(default=None, max_length=TASK_LIST_LEN)
    checklist: Optional[List[ChecklistItemIn]] = Field(default=None, max_length=TASK_CHECKLIST_MAX)
    links: Optional[List[TaskLinkIn]] = Field(default=None, max_length=TASK_LINKS_MAX)
    remind_at: Optional[str] = Field(default=None, pattern=REMIND_PATTERN)

    @field_validator("tags")
    @classmethod
    def _tags(cls, value):
        return _clean_tags(value)

    @field_validator("remind_at")
    @classmethod
    def _remind(cls, value):
        return _clean_remind(value)


# 任务备注上限；AI 写入的备注（含学习资源链接）最多 2000 字，手动编辑时要能原样保存
NOTE_MAX = 2000
TASK_LOCATION_LEN = 100


class TaskIn(_TaskExtras):
    title: str = Field(min_length=1, max_length=200)
    subject: Optional[str] = Field(default=None, max_length=80)
    note: Optional[str] = Field(default=None, max_length=NOTE_MAX)
    due_date: Optional[str] = Field(default=None, pattern=DATE_PATTERN)
    start_time: Optional[str] = Field(default=None, pattern=TIME_PATTERN)
    duration_minutes: int = Field(default=30, ge=5, le=480)
    priority: int = Field(default=0, ge=0, le=3)
    repeat_rule: Literal["none", "daily", "weekdays", "weekly"] = "none"
    plan_id: Optional[int] = None
    source: Literal["manual", "quick"] = "manual"
    location: Optional[str] = Field(default=None, max_length=TASK_LOCATION_LEN)
    deadline: Optional[str] = Field(default=None, pattern=DATE_PATTERN)


class TaskUpdateIn(_TaskExtras):
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    subject: Optional[str] = Field(default=None, max_length=80)
    note: Optional[str] = Field(default=None, max_length=NOTE_MAX)
    due_date: Optional[str] = Field(default=None, pattern=DATE_PATTERN)
    start_time: Optional[str] = Field(default=None, pattern=TIME_PATTERN)
    duration_minutes: Optional[int] = Field(default=None, ge=5, le=480)
    priority: Optional[int] = Field(default=None, ge=0, le=3)
    repeat_rule: Optional[Literal["none", "daily", "weekdays", "weekly"]] = None
    plan_id: Optional[int] = None
    location: Optional[str] = Field(default=None, max_length=TASK_LOCATION_LEN)
    deadline: Optional[str] = Field(default=None, pattern=DATE_PATTERN)


class TaskPostponeIn(_Base):
    """一键推迟：今天稍后 / 明天 / 选日期（不超过最晚截止日）。"""

    target: Literal["later", "tomorrow", "date"]
    date: Optional[str] = Field(default=None, pattern=DATE_PATTERN)

    @model_validator(mode="after")
    def _date(self):
        if self.target == "date" and not self.date:
            raise ValueError("请选择要推迟到的日期")
        return self


class TaskMoveToDayIn(_Base):
    """把一批任务挪到某天，定时任务在空闲段里依次排开；排不下的留在原处，返回给前端询问。"""

    ids: List[int] = Field(min_length=1, max_length=200)
    date: str = Field(pattern=DATE_PATTERN)


class TaskScheduleItemIn(_Base):
    id: int
    due_date: Optional[str] = Field(default=None, pattern=DATE_PATTERN)
    start_time: Optional[str] = Field(default=None, pattern=TIME_PATTERN)


class TaskScheduleIn(_Base):
    """按给定的日期 / 时刻逐个改期：spread 自动分散的确认、undo 撤销、inbox 移到收集箱。"""

    items: List[TaskScheduleItemIn] = Field(min_length=1, max_length=100)
    kind: Literal["spread", "undo", "inbox"] = "spread"


class ShowcaseIn(_Base):
    codes: List[str] = Field(default_factory=list, max_length=3)


class StickerShowcaseIn(_Base):
    """个人主页展示的等级贴纸 key（如 lv02），最多 3 张。"""

    keys: List[str] = Field(default_factory=list, max_length=3)


class TaskChecklistIn(_Base):
    """整体替换某个任务的子任务（勾选、增删、排序都走这里）。"""

    checklist: List[ChecklistItemIn] = Field(default_factory=list, max_length=TASK_CHECKLIST_MAX)


class TaskListRenameIn(_Base):
    """重命名清单或标签；新名字已存在时合并。"""

    kind: Literal["list", "tag"] = "list"
    old_name: str = Field(min_length=1, max_length=TASK_LIST_LEN)
    new_name: str = Field(min_length=1, max_length=TASK_LIST_LEN)

    @model_validator(mode="after")
    def _check(self):
        if self.kind == "tag":
            self.new_name = self.new_name.lstrip("#").strip()
            if not self.new_name or len(self.new_name) > TASK_TAG_LEN:
                raise ValueError(f"标签需为 1-{TASK_TAG_LEN} 个字")
        return self


# ---------------------------------------------------------------- 课表
class CourseIn(_Base):
    course_name: str = Field(min_length=1, max_length=160)
    teacher: Optional[str] = Field(default="", max_length=120)
    classroom: Optional[str] = Field(default="", max_length=80)
    day_of_week: int = Field(ge=1, le=7)
    start_period: int = Field(ge=1, le=16)
    end_period: int = Field(ge=1, le=16)
    weeks: Optional[List[int]] = None
    week_text: Optional[str] = Field(default=None, max_length=80)
    color: Optional[str] = Field(default=None, pattern=r"^#[0-9A-Fa-f]{6}$")
    note: Optional[str] = Field(default="", max_length=200)
    force: bool = False

    @model_validator(mode="after")
    def _check(self):
        if self.end_period < self.start_period:
            raise ValueError("结束节次不能早于开始节次")
        if self.weeks is not None:
            self.weeks = sorted({int(w) for w in self.weeks})
            if not self.weeks:
                raise ValueError("请至少选择一个上课周")
        return self


class PeriodTime(_Base):
    start: str = Field(pattern=TIME_PATTERN)
    end: str = Field(pattern=TIME_PATTERN)


class TimetableSettingsIn(_Base):
    semester: Optional[str] = Field(default=None, min_length=1, max_length=40)
    semester_start: Optional[str] = Field(default=None, pattern=DATE_PATTERN)
    total_weeks: Optional[int] = Field(default=None, ge=1, le=30)
    period_times: Optional[List[PeriodTime]] = None

    @field_validator("period_times")
    @classmethod
    def _ordered(cls, value):
        if value is None:
            return value
        if not 4 <= len(value) <= 16:
            raise ValueError("节次数量需在 4-16 之间")
        previous = "00:00"
        for index, item in enumerate(value, start=1):
            if not (previous <= item.start < item.end):
                raise ValueError(f"第 {index} 节的时间需晚于上一节且开始早于结束")
            previous = item.end
        return value


# ---------------------------------------------------------------- 专注 / 计划 / AI
class FocusIn(_Base):
    task_id: Optional[int] = None
    duration_minutes: int = Field(ge=1, le=300)
    planned_minutes: Optional[int] = Field(default=None, ge=1, le=300)
    completed: bool = True
    started_at: Optional[str] = None
    subject: Optional[str] = Field(default=None, max_length=80)
    # 专注会话 id（跨设备同步用）：同一会话被两台设备先后提交时只记一次
    session_id: Optional[str] = Field(default=None, max_length=40)
    # 切出次数：开了防切出时由前端提交，未开启时不传
    distractions: Optional[int] = Field(default=None, ge=0, le=999)

    @field_validator("started_at")
    @classmethod
    def _iso(cls, value):
        if value and not re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}", value):
            raise ValueError("开始时间格式应为 YYYY-MM-DDTHH:MM")
        return value


class PlanIn(_Base):
    title: str = Field(min_length=1, max_length=200)
    goal: Optional[str] = Field(default=None, max_length=500)
    start_date: Optional[str] = Field(default=None, pattern=DATE_PATTERN)
    end_date: Optional[str] = Field(default=None, pattern=DATE_PATTERN)
    # True：不设日期范围（如长期的学习路线）；否则没填的日期默认从今天起 7 天
    undated: bool = False
    # 关联的考试（"应考"成就）
    exam_id: Optional[int] = None

    @model_validator(mode="after")
    def _range(self):
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValueError("结束日期不能早于开始日期")
        return self


class PlanUpdateIn(_Base):
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    goal: Optional[str] = Field(default=None, max_length=500)
    start_date: Optional[str] = Field(default=None, pattern=DATE_PATTERN)
    end_date: Optional[str] = Field(default=None, pattern=DATE_PATTERN)
    status: Optional[Literal["active", "completed", "archived"]] = None
    # True：清空日期范围
    undated: Optional[bool] = None
    # 关联的考试；传 0 表示取消关联
    exam_id: Optional[int] = None


class IdsIn(_Base):
    ids: List[int] = Field(min_length=1, max_length=200)


class AutoPlanItemIn(_Base):
    """一键排程预览里的一条（前端可能删掉了几条、改了勾选）。"""

    key: Optional[str] = Field(default=None, max_length=10)
    kind: Literal["task", "exam", "review"]
    task_id: Optional[int] = None
    title: str = Field(min_length=1, max_length=200)
    subject: Optional[str] = Field(default=None, max_length=80)
    date: str = Field(pattern=DATE_PATTERN)
    start_time: str = Field(pattern=TIME_PATTERN)
    minutes: int = Field(ge=5, le=480)
    priority: int = Field(default=0, ge=0, le=3)


class AutoPlanCommitIn(_Base):
    items: List[AutoPlanItemIn] = Field(min_length=1, max_length=30)


class TaskBatchIn(_Base):
    """批量操作任务：删除，或移动到指定日期 / 顺延 N 天（保留原来的时刻与时长）。"""

    ids: List[int] = Field(min_length=1, max_length=200)
    action: Literal["delete", "move"]
    due_date: Optional[str] = Field(default=None, pattern=DATE_PATTERN)
    shift_days: Optional[int] = Field(default=None, ge=-365, le=365)

    @model_validator(mode="after")
    def _target(self):
        if self.action == "move" and not self.due_date and not self.shift_days:
            raise ValueError("请选择要移动到的日期")
        return self


class ChatTurn(_Base):
    role: Literal["user", "assistant"]
    # 助手回合会带上上一版计划的摘要，所以放宽长度
    content: str = Field(max_length=4000)


class PlanMemory(_Base):
    """多轮对话的结构化记忆：前端原样回传上一轮返回的 memory，追问时在此基础上修改。"""

    subjects: List[str] = Field(default_factory=list, max_length=8)
    start_date: Optional[str] = Field(default=None, pattern=DATE_PATTERN)
    days: Optional[int] = Field(default=None, ge=1, le=31)
    daily_minutes: Optional[int] = Field(default=None, ge=30, le=360)
    prefer: Optional[Literal["morning", "afternoon", "evening"]] = None
    exam: bool = False
    notes: List[str] = Field(default_factory=list, max_length=12)


class AiPlanIn(_Base):
    message: str = Field(min_length=1, max_length=500)
    days: Optional[int] = Field(default=None, ge=1, le=31)
    daily_minutes: Optional[int] = Field(default=None, ge=30, le=360)
    start_date: Optional[str] = Field(default=None, pattern=DATE_PATTERN)
    prefer: Optional[Literal["morning", "afternoon", "evening"]] = None
    use_ai: bool = True
    variant: int = Field(default=0, ge=0, le=20)
    # 最近 10 轮（20 条）对话，助手回合含上一版计划摘要，供模型理解追问
    history: List[ChatTurn] = Field(default_factory=list, max_length=20)
    # 上一轮的结构化记忆（科目、日期范围、时长、偏好、要点），规则引擎和模型都会读取
    memory: Optional[PlanMemory] = None


class DraftTaskIn(_Base):
    date: str = Field(pattern=DATE_PATTERN)
    start_time: Optional[str] = Field(default=None, pattern=TIME_PATTERN)
    duration_minutes: int = Field(ge=5, le=240)
    title: str = Field(min_length=1, max_length=200)
    subject: Optional[str] = Field(default=None, max_length=80)
    priority: int = Field(default=2, ge=0, le=3)
    note: Optional[str] = Field(default=None, max_length=300)


class DraftCourseIn(_Base):
    course_name: str = Field(min_length=1, max_length=160)
    day_of_week: int = Field(ge=1, le=7)
    start_period: int = Field(ge=1, le=16)
    end_period: int = Field(ge=1, le=16)
    weeks: List[int] = Field(min_length=1, max_length=30)
    teacher: Optional[str] = Field(default="", max_length=120)
    classroom: Optional[str] = Field(default="", max_length=80)
    color: Optional[str] = Field(default=None, pattern=r"^#[0-9A-Fa-f]{6}$")
    note: Optional[str] = Field(default="", max_length=200)


class AiCommitIn(_Base):
    title: str = Field(min_length=1, max_length=200)
    goal: Optional[str] = Field(default=None, max_length=500)
    summary: Optional[str] = Field(default=None, max_length=1000)
    advice: Optional[str] = Field(default=None, max_length=4000)
    start_date: str = Field(pattern=DATE_PATTERN)
    end_date: str = Field(pattern=DATE_PATTERN)
    days: int = Field(ge=1, le=31)
    provider: Optional[str] = None
    model: Optional[str] = None
    insights: List[str] = []
    # 31 天 × 每天最多 360 分钟 / 25 分钟一段 ≈ 450，按上限放开
    tasks: List[DraftTaskIn] = Field(default_factory=list, max_length=460)
    courses: List[DraftCourseIn] = Field(default_factory=list, max_length=40)
    import_tasks: bool = True
    import_courses: bool = True

    @model_validator(mode="after")
    def _something_to_import(self):
        if not ((self.import_tasks and self.tasks) or (self.import_courses and self.courses)):
            raise ValueError("计划里没有可导入的任务或课程")
        return self


THINKING = Literal["off", "high", "max"]


class AiProviderIn(_Base):
    name: str = Field(min_length=1, max_length=40)
    base_url: str = Field(min_length=8, max_length=300)
    model: str = Field(min_length=1, max_length=120)
    api_key: Optional[str] = Field(default=None, max_length=300)
    # 思考强度：只对支持思考模式的模型（如 deepseek-v4-pro）生效
    thinking: THINKING = "high"


class AiProviderUpdateIn(_Base):
    name: Optional[str] = Field(default=None, min_length=1, max_length=40)
    base_url: Optional[str] = Field(default=None, min_length=8, max_length=300)
    model: Optional[str] = Field(default=None, min_length=1, max_length=120)
    # 不传或传 null：保留原 Key；传空串：清除 Key
    api_key: Optional[str] = Field(default=None, max_length=300)
    thinking: Optional[THINKING] = None


class AiProbeIn(_Base):
    """测试连接 / 获取模型列表：可以测已保存的配置（provider_id），也可以测表单里尚未保存的内容。"""

    provider_id: Optional[str] = None
    base_url: Optional[str] = Field(default=None, max_length=300)
    model: Optional[str] = Field(default=None, max_length=120)
    api_key: Optional[str] = Field(default=None, max_length=300)


class AiSettingsIn(_Base):
    """切换模型和/或修改思考强度（作用于当前使用的配置；auto 时存到账号上）。"""

    active: Optional[str] = Field(default=None, pattern=r"^(auto|rule|\d+)$")
    thinking: Optional[THINKING] = None
    # 服务器 DeepSeek 下选用的模型
    env_model: Optional[Literal["deepseek-flash", "deepseek-v4-pro"]] = None

    @model_validator(mode="after")
    def _something(self):
        if self.active is None and self.thinking is None and self.env_model is None:
            raise ValueError("请选择要使用的模型或思考强度")
        return self


# ---- 后台与账号：邮箱验证码、找回密码、管理后台、前端错误上报
CODE_PATTERN = r"^\d{6}$"


class EmailCodeIn(_Base):
    email: EmailStr
    purpose: Literal["register", "reset", "bind"] = "register"


class ResetPasswordIn(_Base):
    email: EmailStr
    code: str = Field(pattern=CODE_PATTERN)
    new_password: str = Field(min_length=6, max_length=64)


class VerifyEmailIn(_Base):
    code: str = Field(pattern=CODE_PATTERN)


FEEDBACK_STATUS = Literal["open", "processing", "resolved", "closed"]


class FeedbackStatusIn(_Base):
    status: FEEDBACK_STATUS


class FeedbackReplyIn(_Base):
    reply: str = Field(min_length=1, max_length=2000)
    # 回复后顺带修改状态（不传则 open 自动变为 processing）
    status: Optional[FEEDBACK_STATUS] = None
    # 同时发邮件告诉用户
    send_email: bool = False


class AdminUserUpdateIn(_Base):
    is_active: Optional[bool] = None
    is_admin: Optional[bool] = None


class AdminSettingsIn(_Base):
    """不传的字段保持不变；传空串表示清空（不再推送）。"""

    feedback_webhook: Optional[str] = Field(default=None, max_length=500)
    feedback_webhook_secret: Optional[str] = Field(default=None, max_length=200)
    feedback_notify_emails: Optional[str] = Field(default=None, max_length=500)
    public_url: Optional[str] = Field(default=None, max_length=200)
    # 服务器 DeepSeek Key 的每用户每日上限（0 = 不限）
    ai_daily_calls: Optional[int] = Field(default=None, ge=0, le=100000)
    ai_daily_tokens: Optional[int] = Field(default=None, ge=0, le=1000000000)

    @field_validator("feedback_webhook", "public_url")
    @classmethod
    def _url(cls, value):
        if value and not re.match(r"^https?://", value, re.I):
            raise ValueError("地址必须以 http:// 或 https:// 开头")
        return value

    @field_validator("feedback_notify_emails")
    @classmethod
    def _emails(cls, value):
        if not value:
            return value
        items = [e.strip() for e in re.split(r"[,，;；\s]+", value) if e.strip()]
        for item in items:
            if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", item):
                raise ValueError(f"通知邮箱格式不正确：{item}")
        return ",".join(items)


class ClientErrorIn(_Base):
    message: str = Field(min_length=1, max_length=2000)
    stack: Optional[str] = Field(default=None, max_length=8000)
    page: Optional[str] = Field(default=None, max_length=500)
    info: Optional[str] = Field(default=None, max_length=200)
    version: Optional[str] = Field(default=None, max_length=40)
    client: Optional[str] = Field(default=None, max_length=500)


# ---- AI 智能体：服务器保存的对话、流式对话、提案（新任务 / 新课程 / 修改）确认导入
class ConversationIn(_Base):
    title: Optional[str] = Field(default=None, max_length=100)


class ConversationUpdateIn(_Base):
    title: Optional[str] = Field(default=None, min_length=1, max_length=100)
    archived: Optional[bool] = None


class AgentChatIn(_Base):
    # 只发附件时可以不写字
    message: str = Field(default="", max_length=2000)
    attachments: List[int] = Field(default_factory=list, max_length=4)

    @model_validator(mode="after")
    def _not_empty(self):
        if not self.message.strip() and not self.attachments:
            raise ValueError("请输入消息或添加附件")
        return self


class ProposalApplyIn(_Base):
    """
    提交用户在卡片上编辑、勾选后的提案。items 逐条校验、逐条应用，单条失败不影响其他条，
    所以这里不做严格的字段校验（在 agent.apply_proposal 里逐条给出中文原因）。
    """

    kind: Literal["tasks", "courses", "changes", "deletes"]
    items: List[dict] = Field(min_length=1, max_length=200)
    # 新任务归入的学习计划：传 plan_id 时追加到该计划（重试失败条目时用），否则新建
    title: Optional[str] = Field(default=None, max_length=200)
    goal: Optional[str] = Field(default=None, max_length=500)
    plan_id: Optional[int] = None
    # 提案所在的消息与提案 id：导入结果会写回消息，刷新后仍能看到每条的成功 / 失败
    message_id: Optional[int] = None
    proposal_id: Optional[str] = Field(default=None, max_length=40)


class LegacyTurn(_Base):
    role: Literal["user", "assistant"]
    content: str = Field(default="", max_length=4000)


class ConversationImportIn(_Base):
    """把旧版保存在浏览器本地的对话迁移成一条服务器会话。"""

    title: str = Field(default="之前的对话", min_length=1, max_length=100)
    messages: List[LegacyTurn] = Field(min_length=1, max_length=80)


# ---- 课表分享、考试倒计时、学习小组、专注跨设备同步
class ExamIn(_Base):
    title: str = Field(min_length=1, max_length=100)
    subject: Optional[str] = Field(default=None, max_length=80)
    exam_date: str = Field(pattern=DATE_PATTERN)
    start_time: Optional[str] = Field(default=None, pattern=TIME_PATTERN)
    end_time: Optional[str] = Field(default=None, pattern=TIME_PATTERN)
    location: Optional[str] = Field(default=None, max_length=100)
    note: Optional[str] = Field(default=None, max_length=500)

    @field_validator("start_time", "end_time", "subject", "location", "note", mode="before")
    @classmethod
    def _blank_to_none(cls, value):
        return None if isinstance(value, str) and not value.strip() else value


class ExamUpdateIn(ExamIn):
    title: Optional[str] = Field(default=None, min_length=1, max_length=100)
    exam_date: Optional[str] = Field(default=None, pattern=DATE_PATTERN)


class ShareImportIn(_Base):
    # merge：与已有课程合并（冲突的跳过）；replace：先清空当前课表再导入；new：新建一套课表导入
    mode: Literal["merge", "replace", "new"] = "merge"
    # 同时采用分享者的节次时间（两边作息不同时有用）
    use_period_times: bool = False
    # mode=new 时新课表的名称，默认"<分享者>的课表"
    set_name: Optional[str] = Field(default=None, max_length=40)


class GroupIn(_Base):
    name: str = Field(min_length=1, max_length=40)


class GroupJoinIn(_Base):
    invite_code: str = Field(min_length=4, max_length=16)


class FocusStateIn(_Base):
    """进行中的专注快照。updated_at 是客户端毫秒时间戳，服务器只接受比已存更新的快照。"""

    status: Literal["idle", "running", "paused", "finished"]
    session_id: Optional[str] = Field(default=None, max_length=40)
    task: Optional[dict] = None
    planned_minutes: int = Field(default=25, ge=1, le=300)
    accumulated_ms: int = Field(default=0, ge=0, le=300 * 60000 + 60000)
    segment_start: Optional[int] = Field(default=None, ge=0)
    started_at: Optional[str] = Field(default=None, max_length=40)
    updated_at: int = Field(ge=0)
    device: Optional[str] = Field(default=None, max_length=60)


# ---- AI 与导入：撤销 AI 删除
class ProposalUndoIn(_Base):
    """撤销删除提案里已删除的条目（按消息里保存的快照恢复）。keys 为空表示撤销全部。"""

    message_id: int
    proposal_id: str = Field(min_length=1, max_length=40)
    keys: Optional[List[str]] = Field(default=None, max_length=200)


# ---- 多套课表
class TimetableSetIn(_Base):
    name: str = Field(min_length=1, max_length=40)
    # 沿用当前课表的学期名 / 开学日期 / 总周数 / 节次时间
    copy_settings: bool = True
    # 建好后立即切换过去
    activate: bool = True


class TimetableSetRenameIn(_Base):
    name: str = Field(min_length=1, max_length=40)


# ---- 新手教程
class OnboardingIn(_Base):
    # true：看完 / 跳过了新手教程；false：重置为未看过（下次登录会再次弹出）
    done: bool = True
