from __future__ import annotations

import json
import math
import unicodedata
import uuid
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
WORKBOOK_PATH = BASE_DIR / "ferias.xlsx"
ADMIN_STORE_PATH = BASE_DIR / "admin_store.json"
OUTPUT_PATH = BASE_DIR / "postgres_seed.sql"
NAMESPACE = uuid.UUID("98bc9bd2-7a0d-45f3-b9b5-25ce5f0c2d7f")

SHEET_EMPLOYEES = "funcionários"
SHEET_REQUESTS = "solicitações de férias"
SHEET_APPROVALS = "aprovação"
SHEET_CONTROL = "controle de férias"
SHEET_PROGRAMMING = "programacao"
SHEET_NOTIFICATIONS = "notificacoes"


def normalize_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and math.isnan(value):
        return ""
    return str(value).strip()


def normalize_slug(value: str) -> str:
    clean = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("utf-8")
    return clean.lower().replace(" ", "_")


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    df.columns = [normalize_slug(str(column)) for column in df.columns]
    return df


def ensure_columns(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    if df.empty and len(df.columns) == 0:
        return pd.DataFrame(columns=columns)
    for column in columns:
        if column not in df.columns:
            df[column] = None
    return df


def parse_date(value: Any) -> date | None:
    if value is None:
        return None
    if isinstance(value, float) and math.isnan(value):
        return None
    parsed = pd.to_datetime(value, errors="coerce")
    if pd.isna(parsed):
        return None
    return parsed.to_pydatetime().date()


def parse_datetime(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, float) and math.isnan(value):
        return None
    parsed = pd.to_datetime(value, errors="coerce")
    if pd.isna(parsed):
        return None
    return parsed.to_pydatetime()


def normalize_registration(value: Any) -> str:
    text = normalize_text(value)
    if not text:
        return ""
    try:
        number = float(text.replace(",", "."))
        if number.is_integer():
            return str(int(number))
    except ValueError:
        pass

    digits = "".join(char for char in text if char.isdigit())
    if digits:
        return digits.lstrip("0") or "0"
    return text


def parse_int(value: Any, default: int = 0) -> int:
    if value is None:
        return default
    if isinstance(value, float) and math.isnan(value):
        return default
    text = normalize_text(value)
    if not text:
        return default
    if "/" in text:
        return default
    try:
        return int(float(text.replace(",", ".")))
    except ValueError:
        return default


def normalize_function_role(value: Any) -> str:
    normalized = normalize_slug(normalize_text(value))
    if normalized in {"diretora", "diretor"}:
        return "diretor"
    if normalized in {"secretaria_executiva", "secretario_executivo"}:
        return "secretaria_executiva"
    if normalized in {"manager", "gerente", "normal"}:
        return normalized
    return "normal"


def stable_uuid(prefix: str, key: str) -> str:
    return str(uuid.uuid5(NAMESPACE, f"{prefix}:{key}"))


def sql_quote(value: Any) -> str:
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return str(int(value)) if isinstance(value, float) and value.is_integer() else str(value)
    if isinstance(value, datetime):
        text = value.isoformat(sep=" ")
    elif isinstance(value, date):
        text = value.isoformat()
    else:
        text = str(value)
    return "'" + text.replace("'", "''") + "'"


def add_years(value: date, years: int) -> date:
    try:
        return value.replace(year=value.year + years)
    except ValueError:
        return value.replace(month=2, day=28, year=value.year + years)


def build_label(start_date: date) -> str:
    return f"{start_date.year}/{start_date.year + 1}"


def calculate_end_date(start_date: date | None, days: int) -> date | None:
    if not start_date:
        return None
    return start_date + timedelta(days=max(days - 1, 0))


def parse_status(value: Any) -> str:
    mapping = {
        "pendente": "PENDING",
        "aprovado": "APPROVED",
        "reprovado": "REJECTED",
        "finalizado": "FINISHED",
        "cancelado": "CANCELLED",
    }
    return mapping.get(normalize_text(value).lower(), "PENDING")


def acquisition_status(total_days: int, used_days: int, has_pending: bool) -> str:
    if used_days >= total_days:
        return "USED"
    if used_days > 0:
        return "PARTIALLY_USED"
    if has_pending:
        return "PENDING"
    return "OPEN"


def load_dataframes() -> dict[str, pd.DataFrame]:
    excel = pd.ExcelFile(WORKBOOK_PATH)
    sheets: dict[str, pd.DataFrame] = {}
    for sheet_name in [
        SHEET_EMPLOYEES,
        SHEET_REQUESTS,
        SHEET_APPROVALS,
        SHEET_CONTROL,
        SHEET_PROGRAMMING,
        SHEET_NOTIFICATIONS,
    ]:
        if sheet_name in excel.sheet_names:
            sheets[sheet_name] = normalize_columns(pd.read_excel(WORKBOOK_PATH, sheet_name=sheet_name))
        else:
            sheets[sheet_name] = pd.DataFrame()
    return sheets


def main() -> None:
    workbook = load_dataframes()
    employees_df = ensure_columns(
        workbook[SHEET_EMPLOYEES],
        ["matricula", "matricula_f", "nome", "data_admissao", "id_sec", "sigla_gerencia", "tipo_cargo", "funcao"],
    )
    requests_df = ensure_columns(
        workbook[SHEET_REQUESTS],
        [
            "matricula",
            "nome",
            "nome_",
            "data_solicitacao",
            "data_inicio",
            "periodo_aquisitivo",
            "dias",
            "status",
            "solicitante_matricula",
            "solicitante_nome",
            "observacao",
        ],
    )
    approvals_df = ensure_columns(
        workbook[SHEET_APPROVALS],
        [
            "matricula",
            "nome",
            "data_inicio",
            "dias",
            "status",
            "observacao",
            "solicitante_matricula",
            "solicitante_nome",
            "revisor_matricula",
            "revisor_nome",
            "data_decisao",
        ],
    )
    control_df = ensure_columns(
        workbook[SHEET_CONTROL],
        ["matricula", "nome", "periodo_aquisitivo", "dias_tirados", "saldo"],
    )
    programming_df = workbook[SHEET_PROGRAMMING]
    notifications_df = ensure_columns(
        workbook[SHEET_NOTIFICATIONS],
        ["matricula_destino", "titulo", "mensagem", "tipo", "criada_em", "lida_em"],
    )

    admin_store = json.loads(ADMIN_STORE_PATH.read_text(encoding="utf-8"))

    departments: dict[str, dict[str, Any]] = {}
    employees: dict[str, dict[str, Any]] = {}
    period_usage: dict[tuple[str, str], int] = defaultdict(int)
    period_has_pending: dict[tuple[str, str], bool] = defaultdict(bool)
    request_lookup: dict[tuple[str, str, int], str] = {}
    user_by_matricula: dict[str, dict[str, Any]] = {}

    for _, row in employees_df.iterrows():
        matricula = normalize_registration(row.get("matricula_f") or row.get("matricula"))
        if not matricula:
            continue

        department_code = normalize_text(row.get("sigla_gerencia")) or "SEM_GERENCIA"
        if department_code not in departments:
            departments[department_code] = {
                "id": stable_uuid("department", department_code),
                "code": department_code,
                "name": department_code,
            }

        employees[matricula] = {
            "id": stable_uuid("employee", matricula),
            "matricula": matricula,
            "full_name": normalize_text(row.get("nome")) or matricula,
            "cpf": normalize_text(row.get("cpf")) or None,
            "regime": normalize_text(row.get("regime")) or None,
            "job_title": normalize_text(row.get("tipo_cargo")) or "Nao informado",
            "function_role": normalize_function_role(row.get("funcao")),
            "department_id": departments[department_code]["id"],
            "legacy_id_sec": normalize_text(row.get("id_sec")) or None,
            "admission_date": parse_date(row.get("data_admissao")),
            "active": True,
        }

    roles = []
    for role in admin_store.get("roles", []):
        roles.append(
            {
                "id": stable_uuid("role", role["key"]),
                "key": role["key"],
                "name": role["name"],
                "can_request": bool(role.get("canRequest", False)),
                "can_approve": bool(role.get("canApprove", False)),
                "can_manage_employees": bool(role.get("canManageEmployees", False)),
                "can_manage_users": bool(role.get("canManageUsers", False)),
            }
        )

    for user in admin_store.get("users", []):
        matricula = normalize_registration(user.get("matricula"))
        employee = employees.get(matricula)
        if not employee:
            continue
        user_record = {
            "id": stable_uuid("system_user", matricula),
            "employee_id": employee["id"],
            "password_hash": normalize_text(user.get("password_hash")),
            "active": bool(user.get("ativo", True)),
            "role_key": normalize_text(user.get("role_key")),
        }
        user_by_matricula[matricula] = user_record

    for _, row in requests_df.iterrows():
        matricula = normalize_registration(row.get("matricula"))
        if not matricula or matricula not in employees:
            continue
        label = normalize_text(row.get("periodo_aquisitivo"))
        status = parse_status(row.get("status"))
        days = parse_int(row.get("dias"))
        if label and status in {"APPROVED", "FINISHED"}:
            period_usage[(matricula, label)] += days
        if label and status == "PENDING":
            period_has_pending[(matricula, label)] = True

    for _, row in control_df.iterrows():
        matricula = normalize_registration(row.get("matricula"))
        label = normalize_text(row.get("periodo_aquisitivo"))
        if not matricula or not label or matricula not in employees:
            continue
        taken_days = parse_int(row.get("dias_tirados"))
        period_usage[(matricula, label)] = max(period_usage[(matricula, label)], taken_days)

    employee_periods: dict[tuple[str, str], dict[str, Any]] = {}
    current_date = date.today()

    for matricula, employee in employees.items():
        admission_date = employee["admission_date"]
        if not admission_date:
            continue

        relevant_dates = [current_date]
        employee_request_rows = requests_df[
            requests_df["matricula"].apply(normalize_registration).eq(matricula)
        ]
        for _, row in employee_request_rows.iterrows():
            request_date = parse_date(row.get("data_inicio"))
            if request_date:
                relevant_dates.append(request_date)
        employee_approval_rows = approvals_df[
            approvals_df["matricula"].apply(normalize_registration).eq(matricula)
        ]
        for _, row in employee_approval_rows.iterrows():
            approval_date = parse_date(row.get("data_inicio"))
            if approval_date:
                relevant_dates.append(approval_date)

        max_reference = max(relevant_dates)
        index = 0
        while True:
            start_date = add_years(admission_date, index)
            if start_date > max_reference:
                break
            next_start = add_years(admission_date, index + 1)
            label = build_label(start_date)
            total_days = 30
            used_days = min(period_usage[(matricula, label)], total_days)
            employee_periods[(matricula, label)] = {
                "id": stable_uuid("acquisition_period", f"{matricula}:{label}"),
                "employee_id": employee["id"],
                "label": label,
                "start_date": start_date,
                "end_date": next_start - timedelta(days=1),
                "release_date": start_date,
                "due_date": next_start - timedelta(days=1),
                "status": acquisition_status(total_days, used_days, period_has_pending[(matricula, label)]),
                "total_days": total_days,
                "used_days": used_days,
            }
            index += 1

    request_rows = []
    for legacy_number, (_, row) in enumerate(requests_df.iterrows(), start=1):
        matricula = normalize_registration(row.get("matricula"))
        employee = employees.get(matricula)
        if not employee:
            continue

        start_date = parse_date(row.get("data_inicio"))
        days = parse_int(row.get("dias"))
        end_date = calculate_end_date(start_date, days)
        label = normalize_text(row.get("periodo_aquisitivo"))
        period = employee_periods.get((matricula, label))
        if not period:
            continue

        requester_matricula = normalize_registration(row.get("solicitante_matricula"))
        request_id = stable_uuid(
            "vacation_request",
            f"{legacy_number}:{matricula}:{start_date}:{days}:{label}",
        )
        request_record = {
            "id": request_id,
            "employee_id": employee["id"],
            "acquisition_period_id": period["id"],
            "requested_by_user_id": user_by_matricula.get(requester_matricula, {}).get("id"),
            "legacy_request_number": legacy_number,
            "start_date": start_date,
            "end_date": end_date,
            "requested_days": days,
            "status": parse_status(row.get("status")),
            "notes": normalize_text(row.get("observacao")) or None,
            "rejection_reason": normalize_text(row.get("observacao")) or None
            if parse_status(row.get("status")) == "REJECTED"
            else None,
            "requested_at": parse_datetime(row.get("data_solicitacao")) or datetime.now(),
        }
        request_rows.append(request_record)
        request_lookup[(matricula, start_date.isoformat() if start_date else "", days)] = request_id

    approval_rows = []
    for index, row in approvals_df.iterrows():
        matricula = normalize_registration(row.get("matricula"))
        start_date = parse_date(row.get("data_inicio"))
        days = parse_int(row.get("dias"))
        request_id = request_lookup.get((matricula, start_date.isoformat() if start_date else "", days))
        if not request_id:
            continue
        approver_matricula = normalize_registration(row.get("revisor_matricula"))
        decision = "APPROVED" if parse_status(row.get("status")) == "APPROVED" else "REJECTED"
        approval_rows.append(
            {
                "id": stable_uuid("request_approval", f"{index + 1}:{request_id}"),
                "vacation_request_id": request_id,
                "approver_user_id": user_by_matricula.get(approver_matricula, {}).get("id"),
                "decision": decision,
                "observation": normalize_text(row.get("observacao")) or None,
                "decided_at": parse_datetime(row.get("data_decisao")) or datetime.now(),
            }
        )

    vacation_plans = []
    if not programming_df.empty:
        programming_df = normalize_columns(programming_df)
        for index, row in programming_df.iterrows():
            matricula = normalize_registration(row.get("matricula") or row.get("matricula_f"))
            employee = employees.get(matricula)
            if not employee:
                continue
            start_date = parse_date(row.get("data_inicio") or row.get("inicio") or row.get("data_programada"))
            days = parse_int(row.get("dias"))
            end_date = parse_date(row.get("data_fim") or row.get("fim")) or calculate_end_date(start_date, days)
            label = normalize_text(row.get("periodo_aquisitivo"))
            period = employee_periods.get((matricula, label)) if label else None
            if not start_date or not end_date or days <= 0:
                continue
            vacation_plans.append(
                {
                    "id": stable_uuid("vacation_plan", f"{index + 1}:{matricula}:{start_date}"),
                    "employee_id": employee["id"],
                    "acquisition_period_id": period["id"] if period else None,
                    "start_date": start_date,
                    "end_date": end_date,
                    "planned_days": days,
                    "source": "LEGACY_XLSX",
                }
            )

    notification_rows = []
    for index, row in notifications_df.iterrows():
        matricula = normalize_registration(row.get("matricula_destino"))
        employee = employees.get(matricula)
        if not employee:
            continue
        notification_rows.append(
            {
                "id": stable_uuid("notification", f"{index + 1}:{matricula}"),
                "target_employee_id": employee["id"],
                "target_user_id": user_by_matricula.get(matricula, {}).get("id"),
                "title": normalize_text(row.get("titulo")) or "Notificacao",
                "message": normalize_text(row.get("mensagem")) or "",
                "type": normalize_text(row.get("tipo")) or None,
                "created_at": parse_datetime(row.get("criada_em")) or datetime.now(),
                "read_at": parse_datetime(row.get("lida_em")),
            }
        )

    lines = [
        "-- Seed gerado automaticamente a partir de ferias.xlsx e admin_store.json",
        "begin;",
        "",
        "delete from audit_logs;",
        "delete from notifications;",
        "delete from request_approvals;",
        "delete from vacation_requests;",
        "delete from vacation_plans;",
        "delete from acquisition_periods;",
        "delete from user_roles;",
        "delete from system_users;",
        "delete from employees;",
        "delete from departments;",
        "",
    ]

    for department in sorted(departments.values(), key=lambda item: item["code"]):
        lines.append(
            "insert into departments (id, code, name) values "
            f"({sql_quote(department['id'])}, {sql_quote(department['code'])}, {sql_quote(department['name'])}) "
            "on conflict (id) do nothing;"
        )

    lines.append("")

    for employee in sorted(employees.values(), key=lambda item: item["matricula"]):
        lines.append(
            "insert into employees "
            "(id, matricula, full_name, cpf, regime, job_title, function_role, department_id, legacy_id_sec, admission_date, active) values "
            f"({sql_quote(employee['id'])}, {sql_quote(employee['matricula'])}, {sql_quote(employee['full_name'])}, "
            f"{sql_quote(employee['cpf'])}, {sql_quote(employee['regime'])}, {sql_quote(employee['job_title'])}, "
            f"{sql_quote(employee['function_role'])}, {sql_quote(employee['department_id'])}, "
            f"{sql_quote(employee['legacy_id_sec'])}, {sql_quote(employee['admission_date'])}, {sql_quote(employee['active'])}) "
            "on conflict (id) do nothing;"
        )

    lines.append("")

    for role in roles:
        lines.append(
            "insert into roles "
            "(id, key, name, can_request, can_approve, can_manage_employees, can_manage_users) values "
            f"({sql_quote(role['id'])}, {sql_quote(role['key'])}, {sql_quote(role['name'])}, "
            f"{sql_quote(role['can_request'])}, {sql_quote(role['can_approve'])}, "
            f"{sql_quote(role['can_manage_employees'])}, {sql_quote(role['can_manage_users'])}) "
            "on conflict (key) do update set "
            "name = excluded.name, "
            "can_request = excluded.can_request, "
            "can_approve = excluded.can_approve, "
            "can_manage_employees = excluded.can_manage_employees, "
            "can_manage_users = excluded.can_manage_users;"
        )

    lines.append("")

    for user in sorted(user_by_matricula.values(), key=lambda item: item["employee_id"]):
        lines.append(
            "insert into system_users (id, employee_id, password_hash, active) values "
            f"({sql_quote(user['id'])}, {sql_quote(user['employee_id'])}, {sql_quote(user['password_hash'])}, {sql_quote(user['active'])}) "
            "on conflict (id) do nothing;"
        )
        if user["role_key"]:
            lines.append(
                "insert into user_roles (user_id, role_id) values "
                f"({sql_quote(user['id'])}, "
                f"(select id from roles where key = {sql_quote(user['role_key'])})) "
                "on conflict do nothing;"
            )

    lines.append("")

    for period in sorted(employee_periods.values(), key=lambda item: (item["employee_id"], item["label"])):
        lines.append(
            "insert into acquisition_periods "
            "(id, employee_id, label, start_date, end_date, release_date, due_date, status, total_days, used_days) values "
            f"({sql_quote(period['id'])}, {sql_quote(period['employee_id'])}, {sql_quote(period['label'])}, "
            f"{sql_quote(period['start_date'])}, {sql_quote(period['end_date'])}, {sql_quote(period['release_date'])}, "
            f"{sql_quote(period['due_date'])}, {sql_quote(period['status'])}, {sql_quote(period['total_days'])}, "
            f"{sql_quote(period['used_days'])}) on conflict (id) do nothing;"
        )

    lines.append("")

    for plan in vacation_plans:
        lines.append(
            "insert into vacation_plans "
            "(id, employee_id, acquisition_period_id, start_date, end_date, planned_days, source) values "
            f"({sql_quote(plan['id'])}, {sql_quote(plan['employee_id'])}, {sql_quote(plan['acquisition_period_id'])}, "
            f"{sql_quote(plan['start_date'])}, {sql_quote(plan['end_date'])}, {sql_quote(plan['planned_days'])}, "
            f"{sql_quote(plan['source'])}) on conflict (id) do nothing;"
        )

    lines.append("")

    for request in request_rows:
        lines.append(
            "insert into vacation_requests "
            "(id, employee_id, acquisition_period_id, requested_by_user_id, legacy_request_number, start_date, end_date, requested_days, status, notes, rejection_reason, requested_at) values "
            f"({sql_quote(request['id'])}, {sql_quote(request['employee_id'])}, {sql_quote(request['acquisition_period_id'])}, "
            f"{sql_quote(request['requested_by_user_id'])}, {sql_quote(request['legacy_request_number'])}, "
            f"{sql_quote(request['start_date'])}, {sql_quote(request['end_date'])}, {sql_quote(request['requested_days'])}, "
            f"{sql_quote(request['status'])}, {sql_quote(request['notes'])}, {sql_quote(request['rejection_reason'])}, "
            f"{sql_quote(request['requested_at'])}) on conflict (id) do nothing;"
        )

    lines.append("")

    for approval in approval_rows:
        lines.append(
            "insert into request_approvals "
            "(id, vacation_request_id, approver_user_id, decision, observation, decided_at) values "
            f"({sql_quote(approval['id'])}, {sql_quote(approval['vacation_request_id'])}, "
            f"{sql_quote(approval['approver_user_id'])}, {sql_quote(approval['decision'])}, "
            f"{sql_quote(approval['observation'])}, {sql_quote(approval['decided_at'])}) "
            "on conflict (id) do nothing;"
        )

    lines.append("")

    for notification in notification_rows:
        lines.append(
            "insert into notifications "
            "(id, target_employee_id, target_user_id, title, message, type, created_at, read_at) values "
            f"({sql_quote(notification['id'])}, {sql_quote(notification['target_employee_id'])}, "
            f"{sql_quote(notification['target_user_id'])}, {sql_quote(notification['title'])}, "
            f"{sql_quote(notification['message'])}, {sql_quote(notification['type'])}, "
            f"{sql_quote(notification['created_at'])}, {sql_quote(notification['read_at'])}) "
            "on conflict (id) do nothing;"
        )

    lines.extend(
        [
            "",
            "commit;",
            "",
            f"-- departments: {len(departments)}",
            f"-- employees: {len(employees)}",
            f"-- roles: {len(roles)}",
            f"-- system_users: {len(user_by_matricula)}",
            f"-- acquisition_periods: {len(employee_periods)}",
            f"-- vacation_plans: {len(vacation_plans)}",
            f"-- vacation_requests: {len(request_rows)}",
            f"-- request_approvals: {len(approval_rows)}",
            f"-- notifications: {len(notification_rows)}",
        ]
    )

    OUTPUT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Seed SQL gerado em: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
