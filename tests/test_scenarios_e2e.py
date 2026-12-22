def test_unauthorized_access_blocked(client) -> None:
    """Без активной сессии доступ к профилю и задачам запрещён (401)."""
    assert client.get("/users/me").status_code == 401
    assert client.get("/tasks").status_code == 401


def test_scenario_us01_us02_register_login_logout(client) -> None:
    """Сценарий приёмки US-01 и US-02: регистрация, вход по сессии и выход."""
    reg = client.post(
        "/auth/register",
        json={
            "email": "ivan@example.com",
            "password": "strongpassword",
            "full_name": "Иван Петров",
            "position": "Team Lead",
        },
    )
    assert reg.status_code == 201
    assert "hashed_password" not in reg.json()

    login = client.post(
        "/auth/login",
        json={"email": "ivan@example.com", "password": "strongpassword"},
    )
    assert login.status_code == 200
    assert "optiplan_session" in login.cookies

    me = client.get("/users/me")
    assert me.status_code == 200
    assert me.json()["email"] == "ivan@example.com"

    logout = client.post("/auth/logout")
    assert logout.status_code == 204
    assert client.get("/users/me").status_code == 401


def test_scenario_us03_team_profile(auth_client) -> None:
    """Сценарий приёмки US-03: просмотр и редактирование профиля участника команды."""
    upd = auth_client.patch(
        "/users/me",
        json={"full_name": "Обновлённое Имя", "position": "Senior Developer"},
    )
    assert upd.status_code == 200
    assert upd.json()["full_name"] == "Обновлённое Имя"
    assert upd.json()["position"] == "Senior Developer"

    team = auth_client.get("/users")
    assert team.status_code == 200
    assert len(team.json()) >= 1


def test_scenario_us04_create_assign_and_workflow(auth_client) -> None:
    """Сценарий приёмки US-04 и канбан-доски: создание, назначение и движение задачи."""
    user_id = auth_client.current_user["id"]

    create_resp = auth_client.post(
        "/tasks",
        json={
            "title": "Настроить CI/CD",
            "description": "Добавить pytest",
            "priority": 5,
        },
    )
    assert create_resp.status_code == 201
    task_id = create_resp.json()["id"]

    assign_resp = auth_client.patch(
        f"/tasks/{task_id}/assign", json={"assignee_id": user_id}
    )
    assert assign_resp.status_code == 200
    assert assign_resp.json()["assignee_id"] == user_id

    filtered = auth_client.get("/tasks", params={"assignee_id": user_id}).json()
    assert len(filtered) == 1
    assert filtered[0]["title"] == "Настроить CI/CD"

    # Недопустимый переход
    bad_move = auth_client.patch(f"/tasks/{task_id}/status", json={"status": "done"})
    assert bad_move.status_code == 400

    # Корректный путь по канбан-доске
    for step in ("in_progress", "review", "done"):
        resp = auth_client.patch(f"/tasks/{task_id}/status", json={"status": step})
        assert resp.status_code == 200
        assert resp.json()["status"] == step
