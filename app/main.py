from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Query, status
from sqlalchemy.orm import Session

from app import services
from app.config import settings
from app.database import Base, check_db_connection, engine, get_db
from app.schemas import (
    TaskAssign,
    TaskCreate,
    TaskResponse,
    TaskStatus,
    TaskStatusUpdate,
    TaskUpdate,
)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None, None]:
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title=settings.app_name, lifespan=lifespan)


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


@app.post("/tasks", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
def create_task_endpoint(
    payload: TaskCreate, db: Session = Depends(get_db)
) -> TaskResponse:
    return services.create_task(db, payload)


@app.get("/tasks", response_model=list[TaskResponse])
def list_tasks_endpoint(
    status_filter: TaskStatus | None = Query(default=None, alias="status"),
    assignee: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[TaskResponse]:
    return services.get_tasks(db, status_filter=status_filter, assignee=assignee)


@app.get("/tasks/{task_id}", response_model=TaskResponse)
def get_task_endpoint(task_id: int, db: Session = Depends(get_db)) -> TaskResponse:
    return services.get_task_or_404(db, task_id)


@app.patch("/tasks/{task_id}", response_model=TaskResponse)
def update_task_endpoint(
    task_id: int, payload: TaskUpdate, db: Session = Depends(get_db)
) -> TaskResponse:
    return services.update_task(db, task_id, payload)


@app.patch("/tasks/{task_id}/assign", response_model=TaskResponse)
def assign_task_endpoint(
    task_id: int, payload: TaskAssign, db: Session = Depends(get_db)
) -> TaskResponse:
    return services.assign_task(db, task_id, payload.assignee)


@app.patch("/tasks/{task_id}/status", response_model=TaskResponse)
def update_status_endpoint(
    task_id: int, payload: TaskStatusUpdate, db: Session = Depends(get_db)
) -> TaskResponse:
    return services.change_task_status(db, task_id, payload.status)
