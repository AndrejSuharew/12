import pytest
from fastapi import HTTPException

from app import services
from app.schemas import TaskCreate, UserCreate


def test_create_and_filter_tasks_in_db(db_session) -> None:
    user = services.register_user(
        db_session,
        UserCreate(
            email="andrey@example.com",
            password="secret123",
            full_name="Андрей",
            position="Developer",
        ),
    )

    t1 = services.create_task(db_session, TaskCreate(title="Task 1", priority=3))
    t2 = services.create_task(db_session, TaskCreate(title="Task 2", priority=1))
    services.assign_task(db_session, t1.id, user.id)

    by_assignee = services.get_tasks(db_session, assignee_id=user.id)
    assert len(by_assignee) == 1
    assert by_assignee[0].id == t1.id
    assert t2.assignee_id is None


def test_wip_limit_enforced_in_db(db_session) -> None:
    for i in range(services.WIP_LIMIT_IN_PROGRESS):
        t = services.create_task(db_session, TaskCreate(title=f"WIP {i}"))
        services.change_task_status(db_session, t.id, "in_progress")

    extra = services.create_task(db_session, TaskCreate(title="Overflow task"))
    with pytest.raises(HTTPException) as exc:
        services.change_task_status(db_session, extra.id, "in_progress")
    assert exc.value.status_code == 409
