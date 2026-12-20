from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Task
from app.schemas import TaskCreate, TaskStatus, TaskUpdate

# Граф допустимых переходов между статусами (для US-06)
ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "todo": {"in_progress"},
    "in_progress": {"todo", "review"},
    "review": {"in_progress", "done"},
    "done": {"review"},
}

# Ограничение незавершённой работы из методологии Scrumban (ЛР 1)
WIP_LIMIT_IN_PROGRESS = 3


def validate_status_transition(current_status: str, new_status: str) -> None:
    """Проверяет, разрешён ли переход задачи из текущего статуса в новый."""
    if current_status == new_status:
        return
    allowed = ALLOWED_TRANSITIONS.get(current_status, set())
    if new_status not in allowed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Invalid status transition from '{current_status}' to '{new_status}'"
            ),
        )


def check_wip_limit(db: Session, new_status: str) -> None:
    """Проверяет соблюдение WIP-лимита при переводе задачи в работу."""
    if new_status != "in_progress":
        return
    stmt = select(func.count(Task.id)).where(Task.status == "in_progress")
    active_count = db.scalar(stmt) or 0
    if active_count >= WIP_LIMIT_IN_PROGRESS:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"WIP limit ({WIP_LIMIT_IN_PROGRESS}) reached for 'in_progress'",
        )


def create_task(db: Session, payload: TaskCreate) -> Task:
    """Создаёт новую задачу в статусе 'todo' (US-01)."""
    task = Task(
        title=payload.title,
        description=payload.description,
        priority=payload.priority,
        status="todo",
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


def get_tasks(
    db: Session,
    status_filter: str | None = None,
    assignee: str | None = None,
) -> list[Task]:
    """Возвращает список задач с опциональной фильтрацией (US-02, US-03)."""
    query = select(Task)
    if status_filter:
        query = query.where(Task.status == status_filter)
    if assignee:
        query = query.where(Task.assignee == assignee)
    return list(db.scalars(query).all())


def get_task_or_404(db: Session, task_id: int) -> Task:
    """Возвращает задачу по ID или выбрасывает 404 (US-04)."""
    task = db.get(Task, task_id)
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Task with id={task_id} not found",
        )
    return task


def update_task(db: Session, task_id: int, payload: TaskUpdate) -> Task:
    """Частично обновляет поля задачи."""
    task = get_task_or_404(db, task_id)
    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(task, field, value)
    db.commit()
    db.refresh(task)
    return task


def assign_task(db: Session, task_id: int, assignee: str) -> Task:
    """Назначает исполнителя на задачу (US-05)."""
    task = get_task_or_404(db, task_id)
    task.assignee = assignee
    db.commit()
    db.refresh(task)
    return task


def change_task_status(db: Session, task_id: int, new_status: TaskStatus) -> Task:
    """Перемещает задачу по канбан-доске с проверкой правил и WIP-лимита (US-06)."""
    task = get_task_or_404(db, task_id)
    validate_status_transition(task.status, new_status)
    if task.status != "in_progress" and new_status == "in_progress":
        check_wip_limit(db, new_status)
    task.status = new_status
    db.commit()
    db.refresh(task)
    return task
