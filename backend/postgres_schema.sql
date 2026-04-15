create extension if not exists "pgcrypto";

create or replace function set_updated_at()
returns trigger
language plpgsql
as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

create table if not exists departments (
  id uuid primary key default gen_random_uuid(),
  code text not null unique,
  name text not null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists employees (
  id uuid primary key default gen_random_uuid(),
  matricula text not null unique,
  full_name text not null,
  cpf text,
  regime text,
  job_title text not null,
  function_role text not null
    check (function_role in ('normal', 'gerente', 'diretor', 'secretaria_executiva', 'manager')),
  department_id uuid references departments(id),
  legacy_id_sec text,
  admission_date date not null,
  active boolean not null default true,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists roles (
  id uuid primary key default gen_random_uuid(),
  key text not null unique,
  name text not null,
  can_request boolean not null default false,
  can_approve boolean not null default false,
  can_manage_employees boolean not null default false,
  can_manage_users boolean not null default false,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists system_users (
  id uuid primary key default gen_random_uuid(),
  employee_id uuid not null unique references employees(id) on delete cascade,
  password_hash text not null,
  active boolean not null default true,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists user_roles (
  user_id uuid not null references system_users(id) on delete cascade,
  role_id uuid not null references roles(id) on delete cascade,
  primary key (user_id, role_id)
);

create table if not exists acquisition_periods (
  id uuid primary key default gen_random_uuid(),
  employee_id uuid not null references employees(id) on delete cascade,
  label text not null,
  start_date date not null,
  end_date date not null,
  release_date date not null,
  due_date date not null,
  status text not null
    check (status in ('OPEN', 'PENDING', 'PARTIALLY_USED', 'USED', 'BLOCKED', 'EXPIRED')),
  total_days integer not null default 30,
  used_days integer not null default 0 check (used_days >= 0 and used_days <= total_days),
  available_days integer generated always as (greatest(total_days - used_days, 0)) stored,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (employee_id, label)
);

create table if not exists vacation_plans (
  id uuid primary key default gen_random_uuid(),
  employee_id uuid not null references employees(id) on delete cascade,
  acquisition_period_id uuid references acquisition_periods(id),
  start_date date not null,
  end_date date not null,
  planned_days integer not null check (planned_days > 0 and planned_days <= 30),
  source text not null default 'LEGACY_XLSX',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists vacation_requests (
  id uuid primary key default gen_random_uuid(),
  employee_id uuid not null references employees(id) on delete cascade,
  acquisition_period_id uuid not null references acquisition_periods(id),
  requested_by_user_id uuid references system_users(id),
  legacy_request_number integer unique,
  start_date date not null,
  end_date date not null,
  requested_days integer not null check (requested_days > 0 and requested_days <= 30),
  status text not null
    check (status in ('PENDING', 'APPROVED', 'REJECTED', 'FINISHED', 'CANCELLED')),
  notes text,
  rejection_reason text,
  requested_at timestamptz not null default now(),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create unique index if not exists vacation_requests_one_pending_per_employee
  on vacation_requests (employee_id)
  where status = 'PENDING';

create table if not exists request_approvals (
  id uuid primary key default gen_random_uuid(),
  vacation_request_id uuid not null references vacation_requests(id) on delete cascade,
  approver_user_id uuid references system_users(id),
  decision text not null check (decision in ('APPROVED', 'REJECTED')),
  observation text,
  decided_at timestamptz not null default now(),
  created_at timestamptz not null default now()
);

create table if not exists notifications (
  id uuid primary key default gen_random_uuid(),
  target_employee_id uuid references employees(id) on delete cascade,
  target_user_id uuid references system_users(id) on delete set null,
  title text not null,
  message text not null,
  type text,
  created_at timestamptz not null default now(),
  read_at timestamptz
);

create table if not exists audit_logs (
  id uuid primary key default gen_random_uuid(),
  actor_user_id uuid references system_users(id),
  entity_name text not null,
  entity_id uuid,
  action text not null,
  payload jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

insert into roles (key, name, can_request, can_approve, can_manage_employees, can_manage_users)
values
  ('gerente', 'Gerente', true, false, false, false),
  ('diretor', 'Diretor', false, true, false, false),
  ('secretaria_executiva', 'Secretaria Executiva', false, true, false, false),
  ('manager', 'Manager', true, true, true, true)
on conflict (key) do nothing;

create or replace trigger departments_set_updated_at
before update on departments
for each row execute function set_updated_at();

create or replace trigger employees_set_updated_at
before update on employees
for each row execute function set_updated_at();

create or replace trigger roles_set_updated_at
before update on roles
for each row execute function set_updated_at();

create or replace trigger system_users_set_updated_at
before update on system_users
for each row execute function set_updated_at();

create or replace trigger acquisition_periods_set_updated_at
before update on acquisition_periods
for each row execute function set_updated_at();

create or replace trigger vacation_plans_set_updated_at
before update on vacation_plans
for each row execute function set_updated_at();

create or replace trigger vacation_requests_set_updated_at
before update on vacation_requests
for each row execute function set_updated_at();

comment on table departments is 'Gerencias/setores vindos da coluna sigla_gerencia do legado.';
comment on table employees is 'Cadastro principal de funcionarios que hoje vive no Excel.';
comment on table acquisition_periods is 'Periodos anuais de ferias por funcionario, com saldo derivado do legado.';
comment on table vacation_plans is 'Programacao anual/importada da aba programacao.';
comment on table vacation_requests is 'Solicitacoes de ferias, com um pedido pendente por funcionario.';
comment on table request_approvals is 'Historico de decisoes aprovadas/reprovadas para cada solicitacao.';
comment on table notifications is 'Avisos apresentados ao solicitante no frontend.';
