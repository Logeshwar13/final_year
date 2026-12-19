-- FocusLearn Supabase / PostgreSQL Schema
-- Run this in your Supabase SQL Editor (https://psgqcrblovksabtyugru.supabase.co)

create extension if not exists "pgcrypto";

-- 1. Users & Role-Based Login Credentials
create table if not exists public.users (
  id uuid primary key default gen_random_uuid(),
  email text unique not null,
  password_hash text not null,
  full_name text not null,
  role text not null check (role in ('student', 'teacher', 'parent')),
  age integer,
  dob date,
  sensory_mode text default 'calm',
  alert_threshold integer default 50,
  created_at timestamptz not null default now()
);

-- 2. Student Profiles & Personal ASD Calibration Baselines
create table if not exists public.students (
  id uuid primary key default gen_random_uuid(),
  student_code text unique not null,
  user_id uuid references public.users(id) on delete set null,
  teacher_id uuid references public.users(id) on delete set null,
  parent_id uuid references public.users(id) on delete set null,
  full_name text not null,
  diagnosis_profile text default 'ASD',
  baseline_calibration jsonb,
  learning_streak_days integer not null default 0,
  badges_earned integer not null default 0,
  created_at timestamptz not null default now()
);

-- 3. Learning Sessions
create table if not exists public.learning_sessions (
  id uuid primary key default gen_random_uuid(),
  student_id uuid not null references public.students(id) on delete cascade,
  lesson_id text not null,
  emotion_mode text not null default 'vit',
  started_at timestamptz not null default now(),
  ended_at timestamptz,
  avg_attention numeric(5,2) default 0,
  avg_engagement numeric(5,2) default 0,
  frames_analyzed integer not null default 0,
  status text not null default 'ACTIVE' check (status in ('ACTIVE', 'COMPLETED'))
);

-- 4. Frame-by-Frame / Windowed 4-Agent Telemetry Logs
create table if not exists public.telemetry_logs (
  id bigserial primary key,
  session_id uuid not null references public.learning_sessions(id) on delete cascade,
  student_id uuid not null references public.students(id) on delete cascade,
  attention_score numeric(5,2) not null,
  ocular_score numeric(5,2) not null,
  pose_score numeric(5,2) not null,
  gaze_state text not null default 'Focused on Screen',
  is_looking_away boolean not null default false,
  ear numeric(6,4),
  pitch numeric(6,2),
  yaw numeric(6,2),
  emotion_state text not null,
  emotion_confidence numeric(5,4),
  engagement_score numeric(5,2) not null,
  engagement_band text not null,
  pipeline_latency_ms numeric(7,2),
  created_at timestamptz not null default now()
);

-- 5. Closed-Loop Intervention Audit Log (IDA)
create table if not exists public.interventions (
  id uuid primary key default gen_random_uuid(),
  intervention_code text not null,
  session_id uuid references public.learning_sessions(id) on delete set null,
  student_id uuid not null references public.students(id) on delete cascade,
  intervention_type text not null,
  trigger_emotion text not null,
  trigger_engagement numeric(5,2) not null,
  status text not null default 'ACTIVE' check (status in ('ACTIVE', 'RESOLVED', 'ESCALATED')),
  recovery_engagement numeric(5,2),
  triggered_at timestamptz not null default now(),
  resolved_at timestamptz
);

-- 6. Weekly Parent Digests & IEP Progress Reports
create table if not exists public.iep_reports (
  id uuid primary key default gen_random_uuid(),
  student_id uuid not null references public.students(id) on delete cascade,
  week_start date not null,
  week_end date not null,
  total_sessions integer not null default 0,
  avg_attention numeric(5,2) not null default 0,
  avg_engagement numeric(5,2) not null default 0,
  recovery_rate_pct numeric(5,2) not null default 100,
  emotion_distribution jsonb not null default '{}'::jsonb,
  recommendations jsonb not null default '[]'::jsonb,
  created_at timestamptz not null default now()
);

-- Indexes for fast Teacher & Parent dashboard queries
create index if not exists idx_telemetry_session_time on public.telemetry_logs(session_id, created_at desc);
create index if not exists idx_telemetry_student_time on public.telemetry_logs(student_id, created_at desc);
create index if not exists idx_interventions_student_time on public.interventions(student_id, triggered_at desc);
create index if not exists idx_iep_student_week on public.iep_reports(student_id, week_start desc);

-- Seed demo role accounts (2 teachers, 4 parents, student)
insert into public.users (email, password_hash, full_name, role)
values
  ('student@focuslearn.ai',  crypt('student123', gen_salt('bf')), 'Aarav (Student)', 'student'),
  ('teacher@focuslearn.ai',  crypt('teacher123', gen_salt('bf')), 'Mrs. Keerthika (Educator)', 'teacher'),
  ('teacher2@focuslearn.ai', crypt('teacher123', gen_salt('bf')), 'Mr. Arvind (Special Educator)', 'teacher'),
  ('parent@focuslearn.ai',   crypt('parent123',  gen_salt('bf')), 'Parent / Guardian (Aarav)', 'parent'),
  ('parent2@focuslearn.ai',  crypt('parent123',  gen_salt('bf')), 'Parent / Guardian (Karthikeyan)', 'parent'),
  ('parent3@focuslearn.ai',  crypt('parent123',  gen_salt('bf')), 'Parent / Guardian (Rohan)', 'parent'),
  ('parent4@focuslearn.ai',  crypt('parent123',  gen_salt('bf')), 'Parent / Guardian (Yadu)', 'parent')
on conflict (email) do nothing;

-- 7. Teacher-Scheduled Classes & 1-on-1 Meetings
create table if not exists public.scheduled_meetings (
  id uuid primary key default gen_random_uuid(),
  teacher_id uuid references public.users(id) on delete set null,
  target_student_id text not null default 'all', -- 'all' or student_code
  title text not null,
  meeting_type text not null default 'Live Class',
  scheduled_for timestamptz not null,
  notes text default '',
  created_at timestamptz not null default now()
);

create index if not exists idx_scheduled_meetings_time on public.scheduled_meetings(scheduled_for asc);

insert into public.students (student_code, full_name, diagnosis_profile, user_id, teacher_id, parent_id)
select
  'asd-learner-01',
  'Aarav (ASD Demo)',
  'ASD',
  (select id from public.users where email = 'student@focuslearn.ai' limit 1),
  (select id from public.users where email = 'teacher@focuslearn.ai' limit 1),
  (select id from public.users where email = 'parent@focuslearn.ai' limit 1)
on conflict (student_code) do nothing;

insert into public.students (student_code, full_name, diagnosis_profile, teacher_id, parent_id)
values
  (
    'asd-learner-02',
    'Karthikeyan V',
    'ASD',
    (select id from public.users where email = 'teacher@focuslearn.ai' limit 1),
    (select id from public.users where email = 'parent2@focuslearn.ai' limit 1)
  ),
  (
    'asd-learner-03',
    'Rohan Kumar K V',
    'ADHD',
    (select id from public.users where email = 'teacher2@focuslearn.ai' limit 1),
    (select id from public.users where email = 'parent3@focuslearn.ai' limit 1)
  ),
  (
    'asd-learner-04',
    'Yadu Raj A',
    'Down Syndrome',
    (select id from public.users where email = 'teacher2@focuslearn.ai' limit 1),
    (select id from public.users where email = 'parent4@focuslearn.ai' limit 1)
  )
on conflict (student_code) do nothing;
