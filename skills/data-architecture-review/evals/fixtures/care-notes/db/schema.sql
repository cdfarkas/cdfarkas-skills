create role api login bypassrls;
create role migrator login;

create table practices (
  id uuid primary key,
  name text not null
);

create table patients (
  id uuid primary key,
  practice_id uuid not null references practices(id),
  full_name text not null,
  birth_date date not null,
  nir text
);

create table notes (
  id uuid primary key,
  practice_id uuid not null references practices(id),
  patient_id uuid not null references patients(id),
  body text not null,
  created_at timestamptz not null default now()
);

alter table patients enable row level security;
alter table patients force row level security;
alter table notes enable row level security;
alter table notes force row level security;
create policy patients_practice on patients using (practice_id = current_setting('app.practice_id')::uuid);
create policy notes_practice on notes using (practice_id = current_setting('app.practice_id')::uuid);

alter table practices owner to migrator;
alter table patients owner to migrator;
alter table notes owner to migrator;

create function practice_note_counts() returns table (practice_id uuid, notes bigint)
language sql security definer as $$
  select practice_id, count(*) from notes group by practice_id
$$;
