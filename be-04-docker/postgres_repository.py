from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool


class PostgresTaskRepository:
    def __init__(self, url):
        self.pool = ConnectionPool(url, kwargs={"row_factory": dict_row}, open=False)

    def init(self):
        self.pool.open(wait=True, timeout=30)

    def close(self):
        self.pool.close()

    def list_all(self):
        with self.pool.connection() as conn:
            return conn.execute("SELECT id, title, done FROM tasks ORDER BY id").fetchall()

    def get(self, task_id):
        with self.pool.connection() as conn:
            return conn.execute("SELECT id, title, done FROM tasks WHERE id = %s", (task_id,)).fetchone()

    def create(self, title):
        with self.pool.connection() as conn:
            return conn.execute(
                "INSERT INTO tasks (title) VALUES (%s) RETURNING id, title, done", (title,)
            ).fetchone()

    def update(self, task_id, title=None, done=None):
        with self.pool.connection() as conn:
            return conn.execute(
                "UPDATE tasks SET title = COALESCE(%s, title), done = COALESCE(%s, done) "
                "WHERE id = %s RETURNING id, title, done",
                (title, done, task_id),
            ).fetchone()

    def delete(self, task_id):
        with self.pool.connection() as conn:
            return conn.execute("DELETE FROM tasks WHERE id = %s", (task_id,)).rowcount == 1
