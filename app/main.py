from fastapi import Depends, FastAPI, HTTPException, Query, status
from sqlalchemy.orm import Session

from app import services
from app.config import settings
from app.database import Base, check_db_connection, engine, get_db
from app.schemas import TaskAssign, TaskCreate, TaskResponse, TaskStatus, TaskStatusUpdate

app = FastAPI(title=settings.app_name)


@app.on_event("startup")
def on_startup() -> None:
    Base.metadata.create_all(bind=engine)


@app.get("/")
def root() -> dict[str, str]:
    return {"service": settings.app_name, "status": "running"}


@app.get("/health", status_code=status.HTTP_200_OK)
def health_check() -> dict[str, str]:
    if not check_db_connection():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database connection failed",
        )
    return {"status": "ok", "database": "connected"}


# US-01: Создание задачи
@app.post("/tasks", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
def create_task_endpoint(
    payload: TaskCreate, db: Session = Depends(get_db)
) -> TaskResponse:
    return services.create_task(db, payload)


# US-02 & US-03: Просмотр доски и фильтрация по статусу/исполнителю
@app.get("/tasks", response_model=list[TaskResponse])
def list_tasks_endpoint(
    status_filter: TaskStatus | None = Query(default=None, alias="status"),
    assignee: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[TaskResponse]:
    return services.get_tasks(db, status_filter=status_filter, assignee=assignee)


# US-04: Просмотр карточки задачи
@app.get("/tasks/{task_id}", response_model=TaskResponse)
def get_task_endpoint(task_id: int, db: Session = Depends(get_db)) -> TaskResponse:
    return services.get_task_or_404(db, task_id)


# US-05: Назначение исполнителя
@app.patch("/tasks/{task_id}/assign", response_model=TaskResponse)
def assign_task_endpoint(
    task_id: int, payload: TaskAssign, db: Session = Depends(get_db)
) -> TaskResponse:
    return services.assign_task(db, task_id, payload.assignee)


# US-06: Перемещение задачи по статусам (с контролем WIP-лимита)
@app.patch("/tasks/{task_id}/status", response_model=TaskResponse)
def update_status_endpoint(
    task_id: int, payload: TaskStatusUpdate, db: Session = Depends(get_db)
) -> TaskResponse:
    return services.change_task_status(db, task_id, payload.status)
