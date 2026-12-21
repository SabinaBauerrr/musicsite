BEGIN;
ALTER TABLE public.applications ADD COLUMN IF NOT EXISTS subscription_id integer REFERENCES public.subscriptions(id);
COMMIT;
