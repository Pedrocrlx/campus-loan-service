INSERT INTO students (id, email)
SELECT 'local|student' || n, 'student' || n || '@example.com'
FROM generate_series(1, 20) AS students(n)
ON CONFLICT (id) DO NOTHING;
