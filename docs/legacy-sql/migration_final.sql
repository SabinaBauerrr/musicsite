BEGIN;
ALTER TABLE students ADD COLUMN IF NOT EXISTS first_name varchar(75), ADD COLUMN IF NOT EXISTS last_name varchar(75);
-- Existing names must be verified and entered by the administrator.
UPDATE students SET full_name=last_name||' '||first_name WHERE first_name IS NOT NULL AND last_name IS NOT NULL;
ALTER TABLE enrollments DROP CONSTRAINT IF EXISTS enrollments_status_check;
ALTER TABLE enrollments ADD CONSTRAINT enrollments_status_check CHECK(status IN ('pending','active','completed','expired','cancelled'));
UPDATE enrollments e SET status='pending' WHERE status='active' AND EXISTS (SELECT 1 FROM payments p WHERE p.enrollment_id=e.id AND p.status='pending') AND EXISTS (SELECT 1 FROM v_student_debts v WHERE v.enrollment_id=e.id AND v.debt>0);
COMMIT;
