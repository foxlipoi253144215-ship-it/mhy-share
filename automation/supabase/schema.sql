create table if not exists public.versions (
 id text primary key, game_id text not null check(game_id in ('gi','hsr','zzz')),
 version text not null, name text, start_at timestamptz, end_at timestamptz,
 source_url text, status text not null default 'pending' check(status in ('verified','pending','estimated')),
 updated_at timestamptz not null default now()
);
create table if not exists public.events (
 id text primary key, game_id text not null check(game_id in ('gi','hsr','zzz')),
 name text not null, category text not null, start_at timestamptz, end_at timestamptz,
 description text, source_url text, status text not null default 'pending' check(status in ('verified','pending','estimated')),
 updated_at timestamptz not null default now()
);
alter table public.versions enable row level security;
alter table public.events enable row level security;
drop policy if exists "Public read versions" on public.versions;
create policy "Public read versions" on public.versions for select using(true);
drop policy if exists "Public read events" on public.events;
create policy "Public read events" on public.events for select using(true);
grant select on public.versions,public.events to anon,authenticated;
grant all on public.versions,public.events to service_role;
