from db import init_db, transaction


def to_task(row):
    return {"id": row["id"], "title": row["title"], "done": bool(row["done"])}


class SqliteTaskRepository:
    def __init__(self, path):
        self.path = path

    def init(self):
        init_db(self.path)

    def close(self):
        pass

    def list_all(self):
        with transaction(self.path) as conn:
            rows = conn.execute("SELECT id, title, done FROM tasks ORDER BY id").fetchall()
        return [to_task(row) for row in rows]

    def get(self, task_id):
        with transaction(self.path) as conn:
            row = conn.execute("SELECT id, title, done FROM tasks WHERE id = ?", (task_id,)).fetchone()
        return to_task(row) if row else None

    def create(self, title):
        with transaction(self.path) as conn:
            row = conn.execute(
                "INSERT INTO tasks (title, done) VALUES (?, 0) RETURNING id, title, done",
                (title,),
            ).fetchone()
        return to_task(row)

    def update(self, task_id, title=None, done=None):
        with transaction(self.path) as conn:
            row = conn.execute(
                "UPDATE tasks SET title = COALESCE(?, title), done = COALESCE(?, done) "
                "WHERE id = ? RETURNING id, title, done",
                (title, done, task_id),
            ).fetchone()
        return to_task(row) if row else None

    def delete(self, task_id):
        with transaction(self.path) as conn:
            cursor = conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        return cursor.rowcount == 1
