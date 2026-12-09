create table practices (
  id uuid primary key,
  name text not null
);

create table patients (
  id uuid primary key,
  practice_id uuid not null references practices(id),
  full_name text not null,
  birth_date date not null,
  guardian_phone text
);

create table sessions (
  id uuid primary key,
  practice_id uuid not null references practices(id),
  patient_id uuid not null references patients(id),
  starts_at timestamptz not null,
  status text not null check (status in ('planned', 'done', 'cancelled', 'missed'))
);

create table session_notes (
  id uuid primary key,
  practice_id uuid not null references practices(id),
  session_id uuid not null references sessions(id),
  body text not null
);

alter table patients enable row level security;
alter table patients force row level security;
alter table sessions enable row level security;
alter table sessions force row level security;
alter table session_notes enable row level security;
alter table session_notes force row level security;

create policy patients_select on patients for select using (practice_id = current_setting('app.practice_id')::uuid);
create policy patients_write on patients for insert with check (practice_id = current_setting('app.practice_id')::uuid);
create policy sessions_select on sessions for select using (practice_id = current_setting('app.practice_id')::uuid);
create policy sessions_write on sessions for insert with check (practice_id = current_setting('app.practice_id')::uuid);
create policy notes_select on session_notes for select using (practice_id = current_setting('app.practice_id')::uuid);
create policy notes_write on session_notes for insert with check (practice_id = current_setting('app.practice_id')::uuid);
