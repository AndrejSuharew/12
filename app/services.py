import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, joinedload

from app.config import settings
from app.models import Task, User, UserSession
from app.schemas import (
    TaskCreate,
    TaskStatus,
    TaskUpdate,
    UserCreate,
    UserLogin,
    UserUpdate,
)

# Граф допустимых переходов между статусами
ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "todo": {"in_progress"},
    "in_progress": {"todo", "review"},
    "review": {"in_progress", "done"},
    "done": {"review"},
}

# Ограничение незавершённой работы из методологии Scrumban
WIP_LIMIT_IN_PROGRESS = 3


# ==========================================
# Утилиты безопасности (пароли и сессии)
# ==========================================


def hash_password(password: str) -> str:
    """Хеширует пароль с помощью PBKDF2-HMAC-SHA256 без внешних зависимостей."""
    salt = secrets.token_hex(16)
    pwd_hash = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000
    ).hex()
    return f"{salt}${pwd_hash}"


def verify_password(plain_password: str, stored_password: str) -> bool:
    """Проверяет соответствие введённого пароля сохранённому хешу."""
    try:
        salt, pwd_hash = stored_password.split("$", 1)
    except ValueError:
        return False
    check_hash = hashlib.pbkdf2_hmac(
        "sha256", plain_password.encode("utf-8"), salt.encode("utf-8"), 100_000
    ).hex()
    return hmac.compare_digest(pwd_hash, check_hash)


# ==========================================
# Пользователи, авторизация и профиль (US-01, US-02, US-03)
# ==========================================


def register_user(db: Session, payload: UserCreate) -> User:
    """Регистрирует нового пользователя (US-01)."""
    existing = db.scalar(select(User).where(User.email == payload.email))
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User with this email already exists",
        )

    user = User(
        email=payload.email,
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name,
        position=payload.position,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def authenticate_user(db: Session, payload: UserLogin) -> User:
    """Проверяет email и пароль пользователя (US-02)."""
    user = db.scalar(select(User).where(User.email == payload.email))
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    return user


def create_user_session(db: Session, user_id: int) -> UserSession:
    """Создаёт новую серверную сессию в БД (US-02)."""
    token = secrets.token_urlsafe(48)
    expires_at = datetime.now(timezone.utc) + timedelta(
        hours=settings.session_expire_hours
    )
    session_obj = UserSession(
        session_token=token,
        user_id=user_id,
        expires_at=expires_at,
    )
    db.add(session_obj)
    db.commit()
    db.refresh(session_obj)
    return session_obj


def get_user_by_session_token(db: Session, token: str | None) -> User | None:
    """Возвращает пользователя по валидному токену сессии или None."""
    if not token:
        return None

    stmt = (
        select(UserSession)
        .options(joinedload(UserSession.user))
        .where(UserSession.session_token == token)
    )
    session_obj = db.scalar(stmt)
    if not session_obj:
        return None

    now = datetime.now(timezone.utc)
    expires_at = session_obj.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    if expires_at <= now:
        db.delete(session_obj)
        db.commit()
        return None

    return session_obj.user


def delete_user_session(db: Session, token: str | None) -> None:
    """Удаляет сессию при выходе из системы (logout)."""
    if not token:
        return
    db.execute(delete(UserSession).where(UserSession.session_token == token))
    db.commit()


def get_user_or_404(db: Session, user_id: int) -> User:
    """Возвращает профиль участника команды по ID или выбрасывает 404 (US-03)."""
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User with id={user_id} not found",
        )
    return user


def get_team_members(db: Session) -> list[User]:
    """Возвращает список всех участников команды (US-03)."""
    return list(db.scalars(select(User).order_by(User.id)).all())


def update_user_profile(db: Session, user: User, payload: UserUpdate) -> User:
    """Обновляет профиль текущего пользователя (US-03)."""
    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(user, field, value)
    db.commit()
    db.refresh(user)
    return user


# ==========================================
# Логика задач и канбан-доски (US-04)
# ==========================================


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
    """Создаёт новую задачу в статусе 'todo' (US-04)."""
    if payload.assignee_id is not None:
        get_user_or_404(db, payload.assignee_id)

    task = Task(
        title=payload.title,
        description=payload.description,
        priority=payload.priority,
        assignee_id=payload.assignee_id,
        status="todo",
    )
    db.add(task)
    db.commit()
    return get_task_or_404(db, task.id)


def get_tasks(
    db: Session,
    status_filter: str | None = None,
    assignee_id: int | None = None,
) -> list[Task]:
    """Возвращает список задач с подгрузкой данных исполнителя."""
    query = select(Task).options(joinedload(Task.assignee_user))
    if status_filter:
        query = query.where(Task.status == status_filter)
    if assignee_id is not None:
        query = query.where(Task.assignee_id == assignee_id)
    return list(db.scalars(query).all())


def get_task_or_404(db: Session, task_id: int) -> Task:
    """Возвращает задачу по ID с данными исполнителя или выбрасывает 404."""
    stmt = (
        select(Task).options(joinedload(Task.assignee_user)).where(Task.id == task_id)
    )
    task = db.scalar(stmt)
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
    return get_task_or_404(db, task.id)


def assign_task(db: Session, task_id: int, assignee_id: int | None) -> Task:
    """Назначает или снимает исполнителя задачи по ID пользователя."""
    task = get_task_or_404(db, task_id)
    if assignee_id is not None:
        get_user_or_404(db, assignee_id)
    task.assignee_id = assignee_id
    db.commit()
    return get_task_or_404(db, task.id)


def change_task_status(db: Session, task_id: int, new_status: TaskStatus) -> Task:
    """Перемещает задачу по канбан-доске с проверкой правил и WIP-лимита."""
    task = get_task_or_404(db, task_id)
    validate_status_transition(task.status, new_status)
    if task.status != "in_progress" and new_status == "in_progress":
        check_wip_limit(db, new_status)
    task.status = new_status
    db.commit()
    return get_task_or_404(db, task.id)
