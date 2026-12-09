create table organizations (
  id uuid primary key,
  name text not null
);

create table users (
  id uuid primary key,
  org_id uuid not null references organizations(id),
  email text not null unique,
  full_name text not null,
  role text not null default 'member',
  deleted_at timestamptz
);

create table tasks (
  id uuid primary key,
  org_id uuid not null references organizations(id),
  title text not null,
  assignee_id uuid references users(id),
  attachment_oid oid
);

create table comments (
  id uuid primary key,
  org_id uuid not null references organizations(id),
  task_id uuid not null references tasks(id),
  body text not null
);

alter table tasks enable row level security;
alter table tasks force row level security;
alter table comments enable row level security;

create policy tasks_org on tasks using (org_id = current_setting('app.org_id')::uuid);
create policy comments_org on comments for select using (org_id = current_setting('app.org_id')::uuid);

alter table organizations owner to app_user;
alter table users owner to app_user;
alter table tasks owner to app_user;
alter table comments owner to app_user;
