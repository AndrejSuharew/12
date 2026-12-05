import random
from sqlalchemy import func, select

from app.database import Base, SessionLocal, engine
from app.models import Task

STATUSES = ["todo", "in_progress", "review", "done"]
ASSIGNEES = ["Андрей", "Даниил", "Иван", "Елена", "Мария", None]
TOTAL_RECORDS = 15_000
BATCH_SIZE = 1_000


def seed_database(target_count: int = TOTAL_RECORDS) -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        existing = db.scalar(select(func.count(Task.id))) or 0
        if existing >= target_count:
            print(f"В базе уже есть {existing} записей. Генерация не требуется.")
            return

        to_create = target_count - existing
        print(f"Генерация {to_create} задач в таблицу tasks...")

        for offset in range(0, to_create, BATCH_SIZE):
            batch = [
                Task(
                    title=f"Задача #{existing + offset + i}: оптимизация модуля",
                    description="Тестовое описание задачи для нагрузочного тестирования",
                    status=random.choice(STATUSES),
                    assignee=random.choice(ASSIGNEES),
                    priority=random.randint(1, 5),
                )
                for i in range(min(BATCH_SIZE, to_create - offset))
            ]
            db.bulk_save_objects(batch)
            db.commit()

        final_count = db.scalar(select(func.count(Task.id))) or 0
        print(f"Готово! Всего записей в таблице tasks: {final_count}")


if __name__ == "__main__":
    seed_database()
