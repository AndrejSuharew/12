def test_scenario_us01_create_and_view_task(client) -> None:
    """Сценарий приёмки US-01: создание задачи и её отображение на доске."""
    create_resp = client.post(
        "/tasks",
        json={
            "title": "Настроить CI/CD",
            "description": "Добавить pytest",
            "priority": 5,
        },
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert created["status"] == "todo"

    list_resp = client.get("/tasks")
    assert list_resp.status_code == 200
    assert any(item["id"] == created["id"] for item in list_resp.json())


def test_scenario_us05_assign_developer_and_filter(client) -> None:
    """Сценарий приёмки US-05: назначение исполнителя и фильтрация его задач."""
    t1 = client.post("/tasks", json={"title": "Автотесты"}).json()
    client.post("/tasks", json={"title": "Линтеры"})

    assign_resp = client.patch(f"/tasks/{t1['id']}/assign", json={"assignee": "Андрей"})
    assert assign_resp.status_code == 200
    assert assign_resp.json()["assignee"] == "Андрей"

    filtered = client.get("/tasks", params={"assignee": "Андрей"}).json()
    assert len(filtered) == 1
    assert filtered[0]["title"] == "Автотесты"


def test_scenario_us06_kanban_workflow_lifecycle(client) -> None:
    """Сценарий приёмки US-06: полный цикл движения задачи по столбцам канбана."""
    task_id = client.post("/tasks", json={"title": "Релиз MVP"}).json()["id"]

    # Попытка перепрыгнуть сразу в done должна блокироваться
    bad_move = client.patch(f"/tasks/{task_id}/status", json={"status": "done"})
    assert bad_move.status_code == 400

    # Корректный путь: todo -> in_progress -> review -> done
    for step in ("in_progress", "review", "done"):
        resp = client.patch(f"/tasks/{task_id}/status", json={"status": step})
        assert resp.status_code == 200
        assert resp.json()["status"] == step
