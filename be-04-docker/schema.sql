CREATE TABLE IF NOT EXISTS tasks (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    title TEXT NOT NULL CHECK (length(trim(title)) > 0),
    done BOOLEAN NOT NULL DEFAULT false,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);


INSERT INTO tasks (title, done)
SELECT title, done
FROM (VALUES
    ('Read the BE-01 brief', true),
    ('Build the CRUD endpoints', false),
    ('Push to GitHub', false)
) AS seed (title, done)
WHERE NOT EXISTS (SELECT 1 FROM tasks);
