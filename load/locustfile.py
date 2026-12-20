import random

from locust import HttpUser, between, task

STATUSES = ["todo", "in_progress", "review", "done"]
ASSIGNEES = ["Андрей", "Даниил", "Иван", "Елена", "Мария"]


class OptiPlanUser(HttpUser):
    wait_time = between(0.1, 0.3)

    @task(8)
    def filter_tasks_board(self) -> None:
        """Ключевой сценарий: фильтрация задач по статусу и исполнителю."""
        status = random.choice(STATUSES)
        assignee = random.choice(ASSIGNEES)
        self.client.get(
            "/tasks",
            params={"status": status, "assignee": assignee},
            name="GET /tasks?status&assignee",
        )

    @task(1)
    def get_single_task(self) -> None:
        """Открытие карточки случайной задачи."""
        task_id = random.randint(1, 15_000)
        self.client.get(f"/tasks/{task_id}", name="GET /tasks/{id}")

    @task(1)
    def create_new_task(self) -> None:
        """Создание новой задачи."""
        self.client.post(
            "/tasks",
            json={
                "title": "Нагрузочная задача",
                "description": "Создано в ходе теста Locust",
                "priority": random.randint(1, 5),
            },
            name="POST /tasks",
        )
