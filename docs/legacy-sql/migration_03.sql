BEGIN;
ALTER TABLE payments ADD COLUMN IF NOT EXISTS provider text;
ALTER TABLE payments ADD COLUMN IF NOT EXISTS provider_payment_id text UNIQUE;
COMMIT;
