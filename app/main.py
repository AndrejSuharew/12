from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Cookie, Depends, FastAPI, HTTPException, Query, Response, status
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from app import services
from app.config import settings
from app.database import Base, check_db_connection, engine, get_db
from app.models import User
from app.schemas import (
    TaskAssign,
    TaskCreate,
    TaskResponse,
    TaskStatus,
    TaskStatusUpdate,
    TaskUpdate,
    UserCreate,
    UserLogin,
    UserResponse,
    UserUpdate,
)

BASE_DIR = Path(__file__).resolve().parent


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None, None]:
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title=settings.app_name, lifespan=lifespan)
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")

# ==========================================
# Зависимость проверки сессии
# ==========================================


def get_current_user(
    session_token: str | None = Cookie(
        default=None, alias=settings.session_cookie_name
    ),
    db: Session = Depends(get_db),
) -> User:
    """Извлекает текущего пользователя по HttpOnly-cookie сессии."""
    user = services.get_user_by_session_token(db, session_token)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated or session expired",
        )
    return user


# ==========================================
# Фронтенд и системные эндпоинты
# ==========================================


@app.get("/", include_in_schema=False)
def serve_frontend() -> FileResponse:
    return FileResponse(BASE_DIR / "static" / "index.html")


@app.get("/health", status_code=status.HTTP_200_OK)
def health_check() -> dict[str, str]:
    if not check_db_connection():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database connection failed",
        )
    return {"status": "ok", "database": "connected"}


# ==========================================
# Регистрация и авторизация (US-01, US-02)
# ==========================================


@app.post(
    "/auth/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Auth"],
)
def register_endpoint(
    payload: UserCreate, db: Session = Depends(get_db)
) -> UserResponse:
    """US-01: Регистрация нового пользователя."""
    return services.register_user(db, payload)


@app.post("/auth/login", response_model=UserResponse, tags=["Auth"])
def login_endpoint(
    payload: UserLogin, response: Response, db: Session = Depends(get_db)
) -> UserResponse:
    """US-02: Авторизация в системе и установка сессионной cookie."""
    user = services.authenticate_user(db, payload)
    session_obj = services.create_user_session(db, user.id)

    response.set_cookie(
        key=settings.session_cookie_name,
        value=session_obj.session_token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=settings.session_expire_hours * 3600,
    )
    return user


@app.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT, tags=["Auth"])
def logout_endpoint(
    response: Response,
    session_token: str | None = Cookie(
        default=None, alias=settings.session_cookie_name
    ),
    db: Session = Depends(get_db),
) -> None:
    """Завершение сессии и удаление cookie."""
    services.delete_user_session(db, session_token)
    response.delete_cookie(key=settings.session_cookie_name)


# ==========================================
# Профиль участника команды (US-03)
# ==========================================


@app.get("/users/me", response_model=UserResponse, tags=["Users"])
def get_my_profile_endpoint(
    current_user: User = Depends(get_current_user),
) -> UserResponse:
    """US-03: Просмотр собственного профиля."""
    return current_user


@app.patch("/users/me", response_model=UserResponse, tags=["Users"])
def update_my_profile_endpoint(
    payload: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    """US-03: Редактирование собственного профиля (имя, должность)."""
    return services.update_user_profile(db, current_user, payload)


@app.get("/users", response_model=list[UserResponse], tags=["Users"])
def list_team_members_endpoint(
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[UserResponse]:
    """US-03: Просмотр списка всех участников команды."""
    return services.get_team_members(db)


@app.get("/users/{user_id}", response_model=UserResponse, tags=["Users"])
def get_user_profile_endpoint(
    user_id: int,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    """US-03: Просмотр профиля конкретного участника команды."""
    return services.get_user_or_404(db, user_id)


# ==========================================
# Задачи (US-04 и канбан-доска)
# ==========================================


@app.post(
    "/tasks",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Tasks"],
)
def create_task_endpoint(
    payload: TaskCreate,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TaskResponse:
    """US-04: Создание новой задачи."""
    return services.create_task(db, payload)


@app.get("/tasks", response_model=list[TaskResponse], tags=["Tasks"])
def list_tasks_endpoint(
    status_filter: TaskStatus | None = Query(default=None, alias="status"),
    assignee_id: int | None = Query(default=None),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[TaskResponse]:
    return services.get_tasks(db, status_filter=status_filter, assignee_id=assignee_id)


@app.get("/tasks/{task_id}", response_model=TaskResponse, tags=["Tasks"])
def get_task_endpoint(
    task_id: int,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TaskResponse:
    return services.get_task_or_404(db, task_id)


@app.patch("/tasks/{task_id}", response_model=TaskResponse, tags=["Tasks"])
def update_task_endpoint(
    task_id: int,
    payload: TaskUpdate,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TaskResponse:
    return services.update_task(db, task_id, payload)


@app.patch("/tasks/{task_id}/assign", response_model=TaskResponse, tags=["Tasks"])
def assign_task_endpoint(
    task_id: int,
    payload: TaskAssign,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TaskResponse:
    return services.assign_task(db, task_id, payload.assignee_id)


@app.patch("/tasks/{task_id}/status", response_model=TaskResponse, tags=["Tasks"])
def update_status_endpoint(
    task_id: int,
    payload: TaskStatusUpdate,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TaskResponse:
    return services.change_task_status(db, task_id, payload.status)
