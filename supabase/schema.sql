-- Gist Supabase Schema + RLS + Optional Background Cron Sync
-- Run this once in Supabase Dashboard -> SQL Editor -> New query -> Run.

create table if not exists public.user_workspaces (
  user_id uuid primary key references auth.users (id) on delete cascade,
  timezone text not null default 'Asia/Kolkata',
  credentials jsonb not null default '{}'::jsonb,
  groups jsonb not null default '[]'::jsonb,
  updates jsonb not null default '[]'::jsonb,
  last_synced_at text not null default '',
  last_error text not null default '',
  last_sync_status text not null default 'Not synced yet',
  background_sync_enabled boolean not null default true,
  sync_lock_until timestamptz,
  updated_at timestamptz not null default now()
);

alter table public.user_workspaces enable row level security;

drop policy if exists "Users can read own workspace" on public.user_workspaces;
create policy "Users can read own workspace"
  on public.user_workspaces
  for select
  to authenticated
  using ((select auth.uid()) = user_id);

drop policy if exists "Users can insert own workspace" on public.user_workspaces;
create policy "Users can insert own workspace"
  on public.user_workspaces
  for insert
  to authenticated
  with check ((select auth.uid()) = user_id);

drop policy if exists "Users can update own workspace" on public.user_workspaces;
create policy "Users can update own workspace"
  on public.user_workspaces
  for update
  to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

drop policy if exists "Users can delete own workspace" on public.user_workspaces;
create policy "Users can delete own workspace"
  on public.user_workspaces
  for delete
  to authenticated
  using ((select auth.uid()) = user_id);

-- Optional: automatic updated_at touch trigger
create or replace function public.touch_user_workspace_updated_at()
returns trigger
language plpgsql
as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

drop trigger if exists trg_touch_user_workspaces on public.user_workspaces;
create trigger trg_touch_user_workspaces
  before update on public.user_workspaces
  for each row
  execute function public.touch_user_workspace_updated_at();

-- ============================================================================
-- OPTIONAL: Free Closed-Browser Background Sync via pg_cron + pg_net (every 5 min)
-- Uncomment after setting CRON_SECRET in Vercel env vars and replacing:
--   1) https://YOUR-VERCEL-DOMAIN.vercel.app/api/cron/sync
--   2) YOUR_CRON_SECRET
-- Also enable "pg_cron" and "pg_net" in Supabase Dashboard -> Database -> Extensions.
-- ============================================================================
-- select cron.schedule(
--   'gist-background-sync',
--   '*/5 * * * *',
--   $$
--   select net.http_post(
--     url := 'https://YOUR-VERCEL-DOMAIN.vercel.app/api/cron/sync',
--     headers := jsonb_build_object(
--       'Content-Type', 'application/json',
--       'Authorization', 'Bearer YOUR_CRON_SECRET'
--     ),
--     body := '{}'::jsonb
--   );
--   $$
-- );
--
-- -- Prune old pg_cron execution logs daily so free 500 MB DB storage stays clean
-- select cron.schedule(
--   'gist-prune-cron-logs',
--   '0 3 * * *',
--   $$delete from cron.job_run_details where end_time < now() - interval '3 days';$$
-- );
