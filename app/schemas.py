from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

# Допустимые колонки канбан-доски (используются в US-02, US-03, US-06)
TaskStatus = Literal["todo", "in_progress", "review", "done"]


class TaskCreate(BaseModel):
    """Схема для создания новой задачи (US-01)."""

    title: str = Field(..., min_length=1, max_length=255, description="Название задачи")
    description: str | None = Field(
        default=None, max_length=1000, description="Подробное описание"
    )
    priority: int = Field(
        default=1, ge=1, le=5, description="Приоритет от 1 (низкий) до 5 (критический)"
    )


class TaskUpdate(BaseModel):
    """Схема для частичного редактирования полей задачи."""

    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=1000)
    priority: int | None = Field(default=None, ge=1, le=5)


class TaskAssign(BaseModel):
    """Схема для назначения исполнителя (US-05)."""

    assignee: str = Field(
        ..., min_length=1, max_length=100, description="Имя исполнителя"
    )


class TaskStatusUpdate(BaseModel):
    """Схема для перемещения задачи между статусами (US-06)."""

    status: TaskStatus


class TaskResponse(BaseModel):
    """Схема ответа API с полной информацией о задаче (US-02, US-04)."""

    id: int
    title: str
    description: str | None
    status: TaskStatus
    assignee: str | None
    priority: int
    created_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)
