"""
测试夹具：每次测试会话使用独立的临时 SQLite，且强制关闭 DeepSeek，避免真实网络调用。
环境变量必须在 import main 之前设置。
"""

import os
import tempfile
import uuid
from pathlib import Path

import pytest

_TMP = Path(tempfile.mkdtemp(prefix="study_planner_test_"))
os.environ["DATABASE_URL"] = "sqlite:///" + (_TMP / "test.db").as_posix()
os.environ["DEEPSEEK_API_KEY"] = ""
# 服务器视觉模型（豆包）也关掉：系统环境变量里可能配了真 Key，测试里需要时再用 monkeypatch 打开
os.environ["ARK_API_KEY"] = ""
os.environ["SEED_DEMO"] = "1"
os.environ["FEEDBACK_DIR"] = (_TMP / "feedback").as_posix()
os.environ["ADMIN_EMAILS"] = "admin@example.com"
# 邮件只记录在内存里（app.services.mail 读取），反馈通知不发出；测试绝不访问外网
os.environ["MAIL_BACKEND"] = "memory"
os.environ["FEEDBACK_WEBHOOK"] = ""
# 1.4 任务 / 计划经验新规则：测试里一律按新规则算
os.environ["XP_RULES_FROM"] = "2000-01-01"

from fastapi.testclient import TestClient  # noqa: E402

from main import app  # noqa: E402


@pytest.fixture(autouse=True)
def _reset_login_limit():
    from app.core import ratelimit

    ratelimit.reset()
    yield


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def register(client):
    def _make(name: str = "测试同学"):
        email = f"u{uuid.uuid4().hex[:10]}@example.com"
        response = client.post("/auth/register", json={"email": email, "password": "secret123", "full_name": name})
        assert response.status_code == 200, response.text
        data = response.json()["data"]
        return {"Authorization": f"Bearer {data['access_token']}"}, data["user"]

    return _make


@pytest.fixture
def auth(register):
    headers, _ = register()
    return headers


def body(response, status: int = 200):
    """断言 HTTP 状态与信封 code 一致，返回 data。"""
    payload = response.json()
    assert response.status_code == status, payload
    assert payload["code"] == status and isinstance(payload["message"], str)
    return payload["data"]


def age_tasks(*task_ids, minutes: int = 15):
    """把任务的创建时间往前挪（完成任务算打卡要求创建满 10 分钟，测试里建完马上勾掉时用）。"""
    from datetime import timedelta

    from app.core.database import SessionLocal
    from app.models import StudyTask

    db = SessionLocal()
    try:
        for task in db.query(StudyTask).filter(StudyTask.id.in_(task_ids)):
            task.created_at = task.created_at - timedelta(minutes=minutes)
        db.commit()
    finally:
        db.close()


_session_seq = [0]


def verified_focus(client, headers, minutes: int, **extra) -> dict:
    """
    提交一次"服务器校验过"的专注：先上报进行中（服务器记下开始时间），再把开始时间往前挪 minutes 分钟，最后提交。
    周榜只算校验过的专注，测试里要上榜时用它。
    """
    import json

    from app.core import timeutil
    from app.core.database import SessionLocal
    from app.models import User

    _session_seq[0] += 1
    sid = f"t-{uuid.uuid4().hex[:8]}"
    now_ms = int(timeutil.now().timestamp() * 1000) + _session_seq[0] * 1000 + 10 ** 7
    body(client.put("/study/focus-state", headers=headers,
                    json={"status": "running", "session_id": sid, "planned_minutes": max(1, minutes), "updated_at": now_ms}))
    db = SessionLocal()
    try:
        user = next(u for u in db.query(User).filter(User.focus_state.like(f"%{sid}%")))
        state = json.loads(user.focus_state)
        state["starts"][sid] -= minutes * 60000
        user.focus_state = json.dumps(state)
        db.commit()
    finally:
        db.close()
    return body(client.post("/study/record", headers=headers,
                            json={"duration_minutes": minutes, "planned_minutes": minutes, "session_id": sid, **extra}))
