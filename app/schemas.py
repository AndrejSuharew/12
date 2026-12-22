from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

# Допустимые колонки канбан-доски
TaskStatus = Literal["todo", "in_progress", "review", "done"]


# ==========================================
# Схемы пользователей, сессий и профиля
# ==========================================


class UserCreate(BaseModel):
    """Схема для регистрации нового пользователя (US-01)."""

    email: EmailStr = Field(..., description="Электронная почта (логин)")
    password: str = Field(
        ..., min_length=6, max_length=128, description="Пароль (минимум 6 символов)"
    )
    full_name: str = Field(
        ..., min_length=1, max_length=150, description="Имя и фамилия участника"
    )
    position: str | None = Field(
        default=None, max_length=100, description="Должность или роль в команде"
    )


class UserLogin(BaseModel):
    """Схема для авторизации в системе (US-02)."""

    email: EmailStr = Field(..., description="Электронная почта")
    password: str = Field(..., description="Пароль")


class UserUpdate(BaseModel):
    """Схема для редактирования профиля участника команды (US-03)."""

    full_name: str | None = Field(default=None, min_length=1, max_length=150)
    position: str | None = Field(default=None, max_length=100)


class UserResponse(BaseModel):
    """Схема ответа с публичной информацией о пользователе / профиле (US-01, US-03)."""

    id: int
    email: EmailStr
    full_name: str
    position: str | None = None
    created_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


# ==========================================
# Схемы задач (US-04 и канбан-доска)
# ==========================================


class TaskCreate(BaseModel):
    """Схема для создания новой задачи (US-04)."""

    title: str = Field(..., min_length=1, max_length=255, description="Название задачи")
    description: str | None = Field(
        default=None, max_length=1000, description="Подробное описание"
    )
    priority: int = Field(
        default=1, ge=1, le=5, description="Приоритет от 1 (низкий) до 5 (критический)"
    )
    assignee_id: int | None = Field(
        default=None, description="ID назначенного исполнителя (опционально)"
    )


class TaskUpdate(BaseModel):
    """Схема для частичного редактирования полей задачи."""

    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=1000)
    priority: int | None = Field(default=None, ge=1, le=5)


class TaskAssign(BaseModel):
    """Схема для назначения исполнителя по ID пользователя."""

    assignee_id: int | None = Field(
        ..., description="ID пользователя-исполнителя (или null для снятия)"
    )


class TaskStatusUpdate(BaseModel):
    """Схема для перемещения задачи между статусами."""

    status: TaskStatus


class TaskResponse(BaseModel):
    """Схема ответа API с полной информацией о задаче."""

    id: int
    title: str
    description: str | None
    status: TaskStatus
    assignee_id: int | None
    assignee_user: UserResponse | None = None
    priority: int
    created_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)
