from __future__ import annotations

import hashlib
import json
import math
import mimetypes
import os
import re
import unicodedata
from datetime import date, datetime, timedelta
from typing import Any

import pandas as pd
from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

WORKBOOK_NAME = "ferias.xlsx"
ADMIN_STORE_NAME = "admin_store.json"
SIGNED_FORMS_DIR_NAME = "formularios_assinados"
SHEET_EMPLOYEES = "funcionários"
SHEET_REQUESTS = "solicitações de férias"
SHEET_APPROVALS = "aprovação"
SHEET_CONTROL = "controle de férias"
SHEET_PROGRAMMING = "programacao"
SHEET_NOTIFICATIONS = "notificacoes"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(BASE_DIR)
FRONTEND_DIST_DIR = os.path.join(PROJECT_ROOT, "frontend", "layout", "dist")
FRONTEND_ASSETS_DIR = os.path.join(FRONTEND_DIST_DIR, "assets")
HTML_ROUTE_EXCLUSIONS = (
    "/api",
    "/assets",
    "/docs",
    "/openapi.json",
    "/redoc",
    "/favicon.svg",
    "/icons.svg",
)
TERM_CENTRO_CUSTO = "121022602021 - SECRETARIA EXECUTIVA DA RECEITA"
TERM_SECRETARIA_ORIGEM = "SECRETARIA MUNICIPAL DA FAZENDA"
TERM_UNIDADE_LOTACAO = "SECRETARIA EXECUTIVA DA RECEITA"
TERM_ORGAO_PESSOAL = "SECRETARIA EXECUTIVA DA RECEITA"
TERM_CHEFE_IMEDIATO = "AKEMI IVANA MORIMURA GARRIDO"


class VacationRequestPayload(BaseModel):
    matricula: str
    data_inicio: str
    periodo_aquisitivo: str
    dias: int
    solicitante_matricula: str | None = ""
    solicitante_nome: str | None = ""


class ApprovalPayload(BaseModel):
    status: str
    observacao: str | None = ""
    revisor_matricula: str | None = ""
    revisor_nome: str | None = ""


class UpdateVacationRequestPayload(BaseModel):
    data_inicio: str
    periodo_aquisitivo: str
    dias: int


class EmployeePayload(BaseModel):
    matricula: str
    nome: str
    cpf: str | None = ""
    regime: str | None = ""
    cargo: str
    funcao: str
    gerencia: str
    data_admissao: str


class LoginPayload(BaseModel):
    matricula: str
    senha: str


class AdminUserPayload(BaseModel):
    matricula: str
    senha: str
    role_key: str
    ativo: bool = True


class RolePayload(BaseModel):
    name: str
    canRequest: bool
    canApprove: bool
    canManageEmployees: bool
    canManageUsers: bool


def get_workbook_path() -> str:
    return os.path.join(BASE_DIR, WORKBOOK_NAME)


def get_admin_store_path() -> str:
    return os.path.join(BASE_DIR, ADMIN_STORE_NAME)


def get_signed_forms_dir() -> str:
    path = os.path.join(BASE_DIR, SIGNED_FORMS_DIR_NAME)
    os.makedirs(path, exist_ok=True)
    return path


def get_frontend_path(*parts: str) -> str:
    return os.path.join(FRONTEND_DIST_DIR, *parts)


def normalize_text(value: Any) -> str:
    if pd.isna(value):
        return ""
    return str(value).strip()


def normalize_slug(value: str) -> str:
    clean = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("utf-8")
    return clean.lower().replace(" ", "_")


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    df.columns = [normalize_slug(str(column)) for column in df.columns]
    return df


def ensure_dataframe_columns(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    if df is None or (df.empty and len(df.columns) == 0):
        return pd.DataFrame(columns=columns)

    for column in columns:
        if column not in df.columns:
            df[column] = ""

    return df


def coerce_columns_to_object(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    for column in columns:
        if column in df.columns:
            df[column] = df[column].astype(object)
    return df


def parse_date(value: Any) -> datetime | None:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None

    parsed = pd.to_datetime(value, errors="coerce")
    if pd.isna(parsed):
        return None

    return parsed.to_pydatetime()


def to_iso_date(value: Any) -> str | None:
    parsed = parse_date(value)
    return parsed.strftime("%Y-%m-%d") if parsed else None


def format_date_display(value: datetime | None) -> str:
    if not value:
        return ""
    return value.strftime("%d/%m/%Y")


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


def sanitize_filename(value: str) -> str:
    cleaned = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("utf-8")
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", cleaned.strip().lower())
    return cleaned.strip("_") or "formulario"


def calculate_end_date(start_date: Any, days: Any) -> str | None:
    start = parse_date(start_date)
    if not start:
        return None

    try:
        total_days = int(days)
    except (TypeError, ValueError):
        return None

    end_date = start + timedelta(days=max(total_days - 1, 0))
    return end_date.strftime("%Y-%m-%d")


def add_years(value: datetime, years: int) -> datetime:
    try:
        return value.replace(year=value.year + years)
    except ValueError:
        return value.replace(month=2, day=28, year=value.year + years)


def build_acquisition_period_label(start_date: datetime) -> str:
    return f"{start_date.year}/{start_date.year + 1}"


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def normalize_function_role(value: Any) -> str:
    normalized = normalize_slug(normalize_text(value))
    if normalized in {"diretora", "diretor"}:
        return "diretor"
    if normalized in {"secretaria_executiva", "secretario_executivo"}:
        return "secretaria_executiva"
    if normalized in {"manager", "gerente", "normal"}:
        return normalized
    return "normal"


def get_default_roles() -> list[dict[str, Any]]:
    return [
        {
            "key": "gerente",
            "name": "Gerente",
            "canRequest": True,
            "canApprove": False,
            "canManageEmployees": False,
            "canManageUsers": False,
        },
        {
            "key": "diretor",
            "name": "Diretor",
            "canRequest": False,
            "canApprove": True,
            "canManageEmployees": False,
            "canManageUsers": False,
        },
        {
            "key": "secretaria_executiva",
            "name": "Secretaria Executiva",
            "canRequest": False,
            "canApprove": True,
            "canManageEmployees": False,
            "canManageUsers": False,
        },
        {
            "key": "manager",
            "name": "Manager",
            "canRequest": True,
            "canApprove": True,
            "canManageEmployees": True,
            "canManageUsers": True,
        },
    ]


def ensure_admin_store() -> dict[str, Any]:
    store_path = get_admin_store_path()
    if os.path.isfile(store_path):
        with open(store_path, "r", encoding="utf-8") as file:
            loaded = json.load(file)
        loaded.setdefault("roles", get_default_roles())
        loaded.setdefault("users", [])
        return loaded

    store = {"roles": get_default_roles(), "users": []}
    with open(store_path, "w", encoding="utf-8") as file:
        json.dump(store, file, ensure_ascii=False, indent=2)
    return store


def write_admin_store(store: dict[str, Any]) -> None:
    with open(get_admin_store_path(), "w", encoding="utf-8") as file:
        json.dump(store, file, ensure_ascii=False, indent=2)


def write_workbook(sheets: dict[str, pd.DataFrame]) -> None:
    with pd.ExcelWriter(get_workbook_path(), engine="openpyxl") as writer:
        for sheet_name, dataframe in sheets.items():
            dataframe.to_excel(writer, sheet_name=sheet_name, index=False)


def load_workbook() -> dict[str, pd.DataFrame]:
    workbook_path = get_workbook_path()
    excel = pd.ExcelFile(workbook_path)
    sheet_names = [
        SHEET_EMPLOYEES,
        SHEET_REQUESTS,
        SHEET_APPROVALS,
        SHEET_CONTROL,
        SHEET_PROGRAMMING,
        SHEET_NOTIFICATIONS,
    ]
    loaded: dict[str, pd.DataFrame] = {}

    for sheet_name in sheet_names:
        if sheet_name in excel.sheet_names:
            loaded[sheet_name] = normalize_columns(pd.read_excel(workbook_path, sheet_name=sheet_name))
        else:
            loaded[sheet_name] = pd.DataFrame()

    loaded[SHEET_REQUESTS] = ensure_dataframe_columns(
        loaded[SHEET_REQUESTS],
        [
            "matricula",
            "nome",
            "data_solicitacao",
            "data_inicio",
            "periodo_aquisitivo",
            "dias",
            "status",
            "solicitante_matricula",
            "solicitante_nome",
            "observacao",
            "formulario_assinado_arquivo",
            "formulario_assinado_em",
        ],
    )
    loaded[SHEET_APPROVALS] = ensure_dataframe_columns(
        loaded[SHEET_APPROVALS],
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
    loaded[SHEET_NOTIFICATIONS] = ensure_dataframe_columns(
        loaded[SHEET_NOTIFICATIONS],
        [
            "matricula_destino",
            "titulo",
            "mensagem",
            "tipo",
            "criada_em",
            "lida_em",
        ],
    )
    return loaded


def write_loaded_workbook(workbook: dict[str, pd.DataFrame]) -> None:
    write_workbook(
        {
            SHEET_EMPLOYEES: workbook[SHEET_EMPLOYEES],
            SHEET_REQUESTS: workbook[SHEET_REQUESTS],
            SHEET_APPROVALS: workbook[SHEET_APPROVALS],
            SHEET_CONTROL: workbook[SHEET_CONTROL],
            SHEET_PROGRAMMING: workbook[SHEET_PROGRAMMING],
            SHEET_NOTIFICATIONS: workbook[SHEET_NOTIFICATIONS],
        }
    )


def get_role_map(store: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {role["key"]: role for role in store["roles"]}


def get_user_role(role_map: dict[str, dict[str, Any]], role_key: str) -> dict[str, Any] | None:
    return role_map.get(role_key)


def employee_can_have_system_user(function_role: str) -> bool:
    return normalize_function_role(function_role) in {
        "gerente",
        "diretor",
        "secretaria_executiva",
        "manager",
    }


def get_bootstrap_role_key(function_role: str) -> str:
    normalized = normalize_function_role(function_role)
    if normalized in {"gerente", "diretor", "secretaria_executiva", "manager"}:
        return normalized
    return "gerente"


def build_employee_map(employees_df: pd.DataFrame) -> dict[str, dict[str, Any]]:
    mapped: dict[str, dict[str, Any]] = {}

    for _, row in employees_df.iterrows():
        matricula = normalize_registration(row.get("matricula_f") or row.get("matricula"))
        if not matricula:
            continue

        mapped[matricula] = {
            "matricula": matricula,
            "name": normalize_text(row.get("nome")),
            "cpf": normalize_text(row.get("cpf")),
            "regime": normalize_text(row.get("regime")),
            "role": normalize_text(row.get("tipo_cargo")) or normalize_text(row.get("cargo")) or "Nao informado",
            "functionRole": normalize_function_role(row.get("funcao")),
            "management": normalize_text(row.get("sigla_gerencia")) or normalize_text(row.get("gerencia")) or "Sem gerencia",
            "admissionDate": to_iso_date(row.get("data_admissao")),
            "status": "Indisponivel",
            "statusNote": "",
            "balance": 30,
            "currentVacation": None,
            "nextVacation": None,
            "plannedVacation": None,
            "availableAcquisitionPeriods": [],
            "requestBlockedReason": "",
            "hasPendingRequest": False,
            "canAccessSystem": False,
        }

    return mapped


def build_control_map(control_df: pd.DataFrame) -> dict[str, dict[str, Any]]:
    mapped: dict[str, dict[str, Any]] = {}

    for _, row in control_df.iterrows():
        matricula = normalize_registration(row.get("matricula"))
        if not matricula:
            continue

        balance = row.get("saldo")
        taken_days = row.get("dias_tirados")

        mapped[matricula] = {
            "periodo_aquisitivo": normalize_text(row.get("periodo_aquisitivo")),
            "dias_tirados": int(taken_days) if pd.notna(taken_days) else 0,
            "saldo": int(balance) if pd.notna(balance) else 30,
        }

    return mapped


def build_programming_map(programming_df: pd.DataFrame) -> dict[str, dict[str, Any]]:
    mapped: dict[str, dict[str, Any]] = {}

    if programming_df.empty:
        return mapped

    for _, row in programming_df.iterrows():
        matricula = normalize_registration(row.get("matricula") or row.get("matricula_f"))
        if not matricula:
            continue

        start_date = (
            to_iso_date(row.get("data_inicio"))
            or to_iso_date(row.get("inicio"))
            or to_iso_date(row.get("data_programada"))
        )
        end_date = (
            to_iso_date(row.get("data_fim"))
            or to_iso_date(row.get("fim"))
            or calculate_end_date(start_date, row.get("dias"))
        )

        if not start_date or not end_date:
            continue

        mapped[matricula] = {
            "startDate": start_date,
            "endDate": end_date,
            "acquisitionPeriod": normalize_text(row.get("periodo_aquisitivo")),
        }

    return mapped


def get_started_acquisition_periods(admission_date: Any, reference_date: date) -> list[dict[str, Any]]:
    admission = parse_date(admission_date)
    if not admission:
        return []

    periods: list[dict[str, Any]] = []
    index = 0

    while index < 60:
        accrual_start = add_years(admission, index)
        release_date = add_years(admission, index + 1)
        if release_date.date() > reference_date:
            break

        periods.append(
            {
                "label": build_acquisition_period_label(accrual_start),
                "startDate": accrual_start.date(),
                "releaseDate": release_date.date(),
                "nextStartDate": release_date.date(),
            }
        )
        index += 1

    return periods


def get_next_acquisition_release_date(admission_date: Any, reference_date: date) -> date | None:
    admission = parse_date(admission_date)
    if not admission:
        return None

    index = 0
    while index < 60:
        candidate = add_years(admission, index + 1).date()
        if candidate > reference_date:
            return candidate
        index += 1

    return None


def build_request_records(
    requests_df: pd.DataFrame,
    employee_map: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    today = datetime.now().date()
    requests_df = ensure_dataframe_columns(
        requests_df,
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
            "formulario_assinado_arquivo",
            "formulario_assinado_em",
        ],
    )

    for index, row in requests_df.iterrows():
        matricula = normalize_registration(row.get("matricula"))
        employee = employee_map.get(matricula, {})
        days = int(row.get("dias")) if pd.notna(row.get("dias")) else 0
        start_date = to_iso_date(row.get("data_inicio"))
        end_date = calculate_end_date(row.get("data_inicio"), days)
        status = normalize_text(row.get("status")).lower() or "pendente"
        acquisition_period = normalize_text(row.get("periodo_aquisitivo"))
        reference_date = parse_date(start_date).date() if start_date and parse_date(start_date) else today
        started_periods = {
            period["label"]
            for period in get_started_acquisition_periods(employee.get("admissionDate"), reference_date)
        }
        acquisition_period_valid = acquisition_period in started_periods if acquisition_period else False

        if status == "aprovado" and end_date:
            parsed_end_date = parse_date(end_date)
            if parsed_end_date and parsed_end_date.date() < today:
                status = "finalizado"
                if today > parsed_end_date.date() + timedelta(days=30):
                    continue

        if status in {"aprovado", "em_validacao", "finalizado"}:
            acquisition_period_valid = True

        records.append(
            {
                "id": int(index + 1),
                "matricula": matricula,
                "employeeId": matricula,
                "employeeName": normalize_text(row.get("nome")) or normalize_text(row.get("nome_")) or employee.get("name", "Sem nome"),
                "role": employee.get("role", "Nao informado"),
                "management": employee.get("management", "Sem gerencia"),
                "requestDate": to_iso_date(row.get("data_solicitacao")),
                "startDate": start_date,
                "endDate": end_date,
                "daysRequested": days,
                "acquisitionPeriod": acquisition_period,
                "coverage": "",
                "notes": "",
                "status": status,
                "acquisitionPeriodValid": acquisition_period_valid,
                "validationMessage": "" if acquisition_period_valid else "Periodo aquisitivo incorreto para este funcionario.",
                "requesterMatricula": normalize_registration(row.get("solicitante_matricula")),
                "requesterName": normalize_text(row.get("solicitante_nome")),
                "observation": normalize_text(row.get("observacao")),
                "signedFormFileName": normalize_text(row.get("formulario_assinado_arquivo")),
                "signedFormUploadedAt": normalize_text(row.get("formulario_assinado_em")),
                "hasSignedForm": bool(normalize_text(row.get("formulario_assinado_arquivo"))),
            }
        )

    return records


def enrich_employees_with_requests(
    employee_map: dict[str, dict[str, Any]],
    control_map: dict[str, dict[str, Any]],
    programming_map: dict[str, dict[str, Any]],
    requests: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    today = datetime.now().date()

    for matricula, employee in employee_map.items():
        control = control_map.get(matricula)
        if control:
            employee["balance"] = control["saldo"]

        employee["status"] = "Disponivel"
        employee["statusNote"] = ""
        employee["plannedVacation"] = programming_map.get(matricula)

        approved_requests = [
            request
            for request in requests
            if request["matricula"] == matricula and request["status"] in {"aprovado", "finalizado"}
        ]
        approved_requests.sort(key=lambda item: item["startDate"] or "")

        pending_requests = [
            request
            for request in requests
            if request["matricula"] == matricula and request["status"] in {"pendente", "solicitado", "em_validacao"}
        ]
        employee["hasPendingRequest"] = len(pending_requests) > 0

        used_acquisition_periods = {
            normalize_text(request["acquisitionPeriod"])
            for request in approved_requests
            if normalize_text(request["acquisitionPeriod"])
        }
        started_periods = get_started_acquisition_periods(employee.get("admissionDate"), today)
        available_periods = [
            period["label"]
            for period in started_periods
            if period["label"] not in used_acquisition_periods
        ]
        employee["availableAcquisitionPeriods"] = available_periods

        admission_date = parse_date(employee.get("admissionDate"))

        if not admission_date:
            employee["status"] = "Indisponivel"
            employee["statusNote"] = "Data de admissao nao informada."
            employee["requestBlockedReason"] = employee["statusNote"]
        elif available_periods:
            employee["requestBlockedReason"] = ""
        else:
            next_available_date = get_next_acquisition_release_date(employee.get("admissionDate"), today)
            employee["status"] = "Indisponivel"
            if used_acquisition_periods and next_available_date:
                last_used_period = sorted(used_acquisition_periods)[-1]
                employee["statusNote"] = (
                    f"Periodo aquisitivo {last_used_period} ja gozado. "
                    f"Disponivel novamente em {format_date_display(datetime.combine(next_available_date, datetime.min.time()))}."
                )
            elif next_available_date:
                employee["statusNote"] = (
                    f"Calendario bloqueado ate a abertura do periodo aquisitivo em "
                    f"{format_date_display(datetime.combine(next_available_date, datetime.min.time()))}."
                )
            else:
                employee["statusNote"] = "Funcionario sem periodo aquisitivo liberado."

            employee["requestBlockedReason"] = employee["statusNote"]

        if employee["hasPendingRequest"]:
            employee["requestBlockedReason"] = "Ja existe uma solicitacao em andamento para este funcionario."

        current_request = None
        next_request = None

        for request in approved_requests:
            start = parse_date(request["startDate"])
            end = parse_date(request["endDate"])
            if not start or not end:
                continue

            if start.date() <= today <= end.date():
                current_request = request
                break

            if start.date() > today and next_request is None:
                next_request = request

        if current_request:
            employee["status"] = "Em ferias"
            employee["currentVacation"] = {
                "startDate": current_request["startDate"],
                "endDate": current_request["endDate"],
            }
        elif next_request:
            employee["status"] = "Programado"
            employee["nextVacation"] = {
                "startDate": next_request["startDate"],
                "endDate": next_request["endDate"],
            }

        employee["canAccessSystem"] = employee_can_have_system_user(employee["functionRole"])

    return list(employee_map.values())


def build_dashboard_data() -> dict[str, Any]:
    workbook = load_workbook()
    employees_df = workbook[SHEET_EMPLOYEES]
    requests_df = workbook[SHEET_REQUESTS]
    control_df = workbook[SHEET_CONTROL]
    programming_df = workbook[SHEET_PROGRAMMING]

    employee_map = build_employee_map(employees_df)
    control_map = build_control_map(control_df)
    programming_map = build_programming_map(programming_df)
    requests = build_request_records(requests_df, employee_map)
    employees = enrich_employees_with_requests(employee_map, control_map, programming_map, requests)
    managements = sorted({employee["management"] for employee in employees})

    return {
        "employees": employees,
        "requests": requests,
        "managements": managements,
    }


def get_employee_by_registration(matricula: str) -> dict[str, Any]:
    dashboard = build_dashboard_data()
    for employee in dashboard["employees"]:
        if employee["matricula"] == matricula:
            return employee
    raise HTTPException(status_code=404, detail="Funcionario nao encontrado")


def get_request_by_id(request_id: int) -> dict[str, Any]:
    requests = build_dashboard_data()["requests"]
    request = next((item for item in requests if item["id"] == request_id), None)
    if not request:
        raise HTTPException(status_code=404, detail="Solicitacao nao encontrada")
    return request


def get_available_acquisition_periods_for_reference(
    employee: dict[str, Any],
    requests: list[dict[str, Any]],
    reference_date: date,
) -> list[str]:
    used_acquisition_periods = {
        normalize_text(request["acquisitionPeriod"])
        for request in requests
        if request["matricula"] == employee["matricula"]
        and request["status"] in {"aprovado", "finalizado"}
        and normalize_text(request["acquisitionPeriod"])
    }

    started_periods = get_started_acquisition_periods(employee.get("admissionDate"), reference_date)
    return [
        period["label"]
        for period in started_periods
        if period["label"] not in used_acquisition_periods
    ]


def validate_vacation_request(
    matricula: str,
    data_inicio: str,
    periodo_aquisitivo: str,
    requests: list[dict[str, Any]],
    employee: dict[str, Any],
    request_id: int | None = None,
) -> None:
    start_date = parse_date(data_inicio)
    if not start_date:
        raise HTTPException(status_code=422, detail="Data de inicio invalida.")

    available_periods = get_available_acquisition_periods_for_reference(
        employee,
        requests,
        start_date.date(),
    )

    if employee.get("hasPendingRequest"):
        if request_id is None or any(
            request["matricula"] == matricula
            and request["status"] in {"pendente", "solicitado", "em_validacao"}
            and request["id"] != request_id
            for request in requests
        ):
            raise HTTPException(
                status_code=422,
                detail="Ja existe uma solicitacao em andamento para este funcionario.",
            )

    if not parse_date(employee.get("admissionDate")):
        raise HTTPException(status_code=422, detail="Data de admissao nao informada.")

    if periodo_aquisitivo not in available_periods:
        raise HTTPException(
            status_code=422,
            detail="Periodo aquisitivo incorreto ou ainda nao liberado para a data informada.",
        )


def build_admin_summary() -> dict[str, Any]:
    dashboard = build_dashboard_data()
    store = ensure_admin_store()
    role_map = get_role_map(store)
    employee_lookup = {employee["matricula"]: employee for employee in dashboard["employees"]}

    users = []
    for user in store["users"]:
        employee = employee_lookup.get(user["matricula"], {})
        role = get_user_role(role_map, user["role_key"])
        users.append(
            {
                "matricula": user["matricula"],
                "name": employee.get("name", user["matricula"]),
                "employeeRole": employee.get("role", "Nao informado"),
                "functionRole": employee.get("functionRole", "normal"),
                "roleKey": user["role_key"],
                "roleName": role["name"] if role else user["role_key"],
                "ativo": bool(user.get("ativo", True)),
            }
        )

    eligible_employees = [
        employee for employee in dashboard["employees"] if employee.get("canAccessSystem")
    ]

    return {
        "employees": dashboard["employees"],
        "eligibleEmployees": eligible_employees,
        "users": users,
        "roles": store["roles"],
    }


def upsert_employee_dataframe_row(
    employees_df: pd.DataFrame,
    matricula: str,
    nome: str,
    cpf: str,
    regime: str,
    cargo: str,
    funcao: str,
    gerencia: str,
    data_admissao: str,
) -> pd.DataFrame:
    employees_df = ensure_dataframe_columns(
        employees_df,
        [
            "matricula",
            "matricula_f",
            "nome",
            "data_admissao",
            "id_sec",
            "sigla_gerencia",
            "tipo_cargo",
            "cargo",
            "funcao",
            "cpf",
            "regime",
        ],
    )
    employees_df = coerce_columns_to_object(
        employees_df,
        [
            "matricula",
            "matricula_f",
            "nome",
            "data_admissao",
            "id_sec",
            "sigla_gerencia",
            "tipo_cargo",
            "cargo",
            "funcao",
            "cpf",
            "regime",
        ],
    )

    row = {
        "matricula": matricula,
        "nome": nome,
        "tipo_cargo": cargo,
        "cargo": cargo,
        "funcao": normalize_function_role(funcao),
        "sigla_gerencia": gerencia,
        "data_admissao": data_admissao,
        "cpf": cpf,
        "regime": regime,
    }

    if "matricula_f" in employees_df.columns:
        row["matricula_f"] = matricula

    registration_column = "matricula_f" if "matricula_f" in employees_df.columns else "matricula"
    mask = employees_df[registration_column].apply(normalize_registration).eq(matricula)

    if mask.any():
        for column, value in row.items():
            employees_df.loc[mask, column] = value
        return employees_df

    return pd.concat([employees_df, pd.DataFrame([row])], ignore_index=True)


def append_notification(
    notifications_df: pd.DataFrame,
    matricula_destino: str,
    titulo: str,
    mensagem: str,
    tipo: str,
) -> pd.DataFrame:
    notifications_df = ensure_dataframe_columns(
        notifications_df,
        ["matricula_destino", "titulo", "mensagem", "tipo", "criada_em", "lida_em"],
    )
    notification = {
        "matricula_destino": matricula_destino,
        "titulo": titulo,
        "mensagem": mensagem,
        "tipo": tipo,
        "criada_em": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "lida_em": "",
    }
    return pd.concat([notifications_df, pd.DataFrame([notification])], ignore_index=True)


def build_notification_records(notifications_df: pd.DataFrame, matricula: str) -> list[dict[str, Any]]:
    notifications_df = ensure_dataframe_columns(
        notifications_df,
        ["matricula_destino", "titulo", "mensagem", "tipo", "criada_em", "lida_em"],
    )
    filtered = notifications_df[
        notifications_df["matricula_destino"].apply(normalize_registration).eq(
            normalize_registration(matricula)
        )
    ]

    records = []
    for index, row in filtered.iterrows():
        records.append(
            {
                "id": int(index + 1),
                "targetMatricula": normalize_registration(row.get("matricula_destino")),
                "title": normalize_text(row.get("titulo")),
                "message": normalize_text(row.get("mensagem")),
                "type": normalize_text(row.get("tipo")),
                "createdAt": normalize_text(row.get("criada_em")),
                "readAt": normalize_text(row.get("lida_em")) or None,
            }
        )

    records.sort(key=lambda item: (item["readAt"] is not None, item["createdAt"] or ""))
    return records


if os.path.isdir(FRONTEND_ASSETS_DIR):
    app.mount("/assets", StaticFiles(directory=FRONTEND_ASSETS_DIR), name="assets")


@app.middleware("http")
async def serve_frontend_for_html_requests(request: Request, call_next):
    path = request.url.path
    accepts_html = "text/html" in request.headers.get("accept", "")
    is_comprovante = path.endswith("/comprovante")

    if accepts_html and not is_comprovante and not path.startswith(HTML_ROUTE_EXCLUSIONS):
        index_path = get_frontend_path("index.html")
        if os.path.isfile(index_path):
            return FileResponse(index_path)

    return await call_next(request)


@app.get("/painel-ferias")
@app.get("/api/painel-ferias")
def get_dashboard() -> dict[str, Any]:
    return build_dashboard_data()


@app.get("/funcionarios")
@app.get("/api/funcionarios")
def get_funcionarios() -> list[dict[str, Any]]:
    return build_dashboard_data()["employees"]


@app.get("/funcionarios/{matricula}/periodos-disponiveis")
@app.get("/api/funcionarios/{matricula}/periodos-disponiveis")
def get_periodos_disponiveis(matricula: str, data_inicio: str) -> dict[str, Any]:
    dashboard = build_dashboard_data()
    normalized = normalize_registration(matricula)
    employee = next(
        (item for item in dashboard["employees"] if item["matricula"] == normalized),
        None,
    )
    if not employee:
        raise HTTPException(status_code=404, detail="Funcionario nao encontrado")

    reference = parse_date(data_inicio)
    if not reference:
        raise HTTPException(status_code=422, detail="Data de inicio invalida.")

    periods = get_available_acquisition_periods_for_reference(
        employee,
        dashboard["requests"],
        reference.date(),
    )
    return {
        "availablePeriods": periods,
        "blockedReason": "" if periods else "Nenhum periodo aquisitivo liberado para a data informada.",
    }


@app.post("/funcionarios")
@app.post("/api/funcionarios")
def create_funcionario(payload: EmployeePayload) -> dict[str, str]:
    workbook = load_workbook()
    workbook[SHEET_EMPLOYEES] = upsert_employee_dataframe_row(
        workbook[SHEET_EMPLOYEES],
        normalize_registration(payload.matricula),
        payload.nome.strip(),
        normalize_text(payload.cpf),
        normalize_text(payload.regime),
        payload.cargo.strip(),
        payload.funcao.strip(),
        payload.gerencia.strip(),
        payload.data_admissao,
    )
    write_loaded_workbook(workbook)
    return {"message": "Funcionario salvo com sucesso"}


@app.put("/funcionarios/{matricula}")
@app.put("/api/funcionarios/{matricula}")
def update_funcionario(matricula: str, payload: EmployeePayload) -> dict[str, str]:
    if normalize_registration(matricula) != normalize_registration(payload.matricula):
        raise HTTPException(status_code=422, detail="A matricula da rota deve ser a mesma do payload.")
    return create_funcionario(payload)


@app.delete("/funcionarios/{matricula}")
@app.delete("/api/funcionarios/{matricula}")
def delete_funcionario(matricula: str) -> dict[str, str]:
    workbook = load_workbook()
    store = ensure_admin_store()
    normalized = normalize_registration(matricula)

    employees_df = workbook[SHEET_EMPLOYEES]
    requests_df = ensure_dataframe_columns(workbook[SHEET_REQUESTS], ["matricula"])
    approvals_df = ensure_dataframe_columns(workbook[SHEET_APPROVALS], ["matricula"])
    control_df = ensure_dataframe_columns(workbook[SHEET_CONTROL], ["matricula"])
    programming_df = ensure_dataframe_columns(workbook[SHEET_PROGRAMMING], ["matricula"])
    notifications_df = ensure_dataframe_columns(workbook[SHEET_NOTIFICATIONS], ["matricula_destino"])

    registration_column = "matricula_f" if "matricula_f" in employees_df.columns else "matricula"
    workbook[SHEET_EMPLOYEES] = employees_df[
        ~employees_df[registration_column].apply(normalize_registration).eq(normalized)
    ].reset_index(drop=True)
    workbook[SHEET_REQUESTS] = requests_df[
        ~requests_df["matricula"].apply(normalize_registration).eq(normalized)
    ].reset_index(drop=True)
    workbook[SHEET_APPROVALS] = approvals_df[
        ~approvals_df["matricula"].apply(normalize_registration).eq(normalized)
    ].reset_index(drop=True)
    workbook[SHEET_CONTROL] = control_df[
        ~control_df["matricula"].apply(normalize_registration).eq(normalized)
    ].reset_index(drop=True)
    workbook[SHEET_PROGRAMMING] = programming_df[
        ~programming_df["matricula"].apply(normalize_registration).eq(normalized)
    ].reset_index(drop=True)
    workbook[SHEET_NOTIFICATIONS] = notifications_df[
        ~notifications_df["matricula_destino"].apply(normalize_registration).eq(normalized)
    ].reset_index(drop=True)

    store["users"] = [user for user in store["users"] if user["matricula"] != normalized]
    write_admin_store(store)
    write_loaded_workbook(workbook)
    return {"message": "Funcionario removido com sucesso"}


@app.get("/solicitacoes")
@app.get("/api/solicitacoes")
def get_solicitacoes() -> list[dict[str, Any]]:
    return build_dashboard_data()["requests"]


@app.post("/solicitacoes")
@app.post("/api/solicitacoes")
def create_solicitacao(payload: VacationRequestPayload) -> dict[str, str]:
    workbook = load_workbook()
    employee_map = build_employee_map(workbook[SHEET_EMPLOYEES])
    requests = build_request_records(workbook[SHEET_REQUESTS], employee_map)
    employees = {
        employee["matricula"]: employee
        for employee in enrich_employees_with_requests(
            employee_map,
            build_control_map(workbook[SHEET_CONTROL]),
            build_programming_map(workbook[SHEET_PROGRAMMING]),
            requests,
        )
    }

    matricula = normalize_registration(payload.matricula)
    employee = employees.get(matricula)
    if not employee:
        raise HTTPException(status_code=404, detail="Funcionario nao encontrado")

    validate_vacation_request(
        matricula,
        payload.data_inicio,
        normalize_text(payload.periodo_aquisitivo),
        requests,
        employee,
    )

    requests_df = ensure_dataframe_columns(
        workbook[SHEET_REQUESTS],
        [
            "matricula",
            "nome",
            "data_solicitacao",
            "data_inicio",
            "periodo_aquisitivo",
            "dias",
            "status",
            "solicitante_matricula",
            "solicitante_nome",
            "observacao",
            "formulario_assinado_arquivo",
            "formulario_assinado_em",
        ],
    )

    new_row = {
        "matricula": matricula,
        "nome": employee["name"],
        "data_solicitacao": datetime.now().strftime("%Y-%m-%d"),
        "data_inicio": payload.data_inicio,
        "periodo_aquisitivo": normalize_text(payload.periodo_aquisitivo),
        "dias": payload.dias,
        "status": "pendente",
        "solicitante_matricula": normalize_registration(payload.solicitante_matricula),
        "solicitante_nome": normalize_text(payload.solicitante_nome),
        "observacao": "",
        "formulario_assinado_arquivo": "",
        "formulario_assinado_em": "",
    }

    workbook[SHEET_REQUESTS] = pd.concat([requests_df, pd.DataFrame([new_row])], ignore_index=True)
    write_loaded_workbook(workbook)
    return {"message": "Solicitacao registrada com sucesso"}


@app.post("/solicitacoes/{request_id}/status")
@app.post("/api/solicitacoes/{request_id}/status")
def update_solicitacao_status(request_id: int, payload: ApprovalPayload) -> dict[str, str]:
    if payload.status not in {"aprovado", "reprovado"}:
        raise HTTPException(status_code=400, detail="Status invalido")

    workbook = load_workbook()
    requests_df = ensure_dataframe_columns(
        workbook[SHEET_REQUESTS],
        [
            "matricula",
            "nome",
            "data_solicitacao",
            "data_inicio",
            "periodo_aquisitivo",
            "dias",
            "status",
            "solicitante_matricula",
            "solicitante_nome",
            "observacao",
            "formulario_assinado_arquivo",
            "formulario_assinado_em",
        ],
    )
    requests_df = coerce_columns_to_object(
        requests_df,
        [
            "status",
            "observacao",
            "solicitante_matricula",
            "solicitante_nome",
            "nome",
            "formulario_assinado_arquivo",
            "formulario_assinado_em",
        ],
    )
    approvals_df = ensure_dataframe_columns(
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
    approvals_df = coerce_columns_to_object(
        approvals_df,
        [
            "nome",
            "status",
            "observacao",
            "solicitante_matricula",
            "solicitante_nome",
            "revisor_matricula",
            "revisor_nome",
            "data_decisao",
        ],
    )

    row_index = request_id - 1
    if row_index < 0 or row_index >= len(requests_df):
        raise HTTPException(status_code=404, detail="Solicitacao nao encontrada")

    current_status = normalize_text(requests_df.loc[row_index, "status"]).lower()
    if payload.status == "aprovado":
        if current_status in {"aprovado", "finalizado"}:
            raise HTTPException(status_code=422, detail="Solicitacao ja concluida.")
        next_status = "aprovado" if current_status == "em_validacao" else "solicitado"
    else:
        next_status = "reprovado"

    requests_df.loc[row_index, "status"] = next_status
    requests_df.loc[row_index, "observacao"] = normalize_text(payload.observacao)
    request_row = requests_df.iloc[row_index]

    approval_entry = {
        "matricula": normalize_registration(request_row.get("matricula")),
        "nome": normalize_text(request_row.get("nome")) or normalize_text(request_row.get("nome_")),
        "data_inicio": to_iso_date(request_row.get("data_inicio")),
        "dias": int(request_row.get("dias")) if pd.notna(request_row.get("dias")) else 0,
        "status": next_status,
        "observacao": normalize_text(payload.observacao),
        "solicitante_matricula": normalize_registration(request_row.get("solicitante_matricula")),
        "solicitante_nome": normalize_text(request_row.get("solicitante_nome")),
        "revisor_matricula": normalize_registration(payload.revisor_matricula),
        "revisor_nome": normalize_text(payload.revisor_nome),
        "data_decisao": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }

    workbook[SHEET_APPROVALS] = pd.concat([approvals_df, pd.DataFrame([approval_entry])], ignore_index=True)

    if payload.status == "reprovado":
        requester_matricula = approval_entry["solicitante_matricula"]
        if requester_matricula:
            workbook[SHEET_NOTIFICATIONS] = append_notification(
                workbook[SHEET_NOTIFICATIONS],
                requester_matricula,
                "Solicitacao reprovada",
                (
                    f"A solicitacao de ferias de {approval_entry['nome']} foi reprovada. "
                    f"Motivo: {approval_entry['observacao'] or 'Nao informado'}. "
                    "Realize uma nova solicitacao."
                ),
                "reprovacao",
            )

        requests_df = requests_df.drop(index=row_index).reset_index(drop=True)

    workbook[SHEET_REQUESTS] = requests_df
    write_loaded_workbook(workbook)
    if next_status == "solicitado":
        return {"message": "Solicitacao aprovada para assinatura. Aguarde o anexo do formulario assinado."}

    if next_status == "aprovado":
        return {"message": "Documento assinado validado e solicitacao aprovada com sucesso."}

    return {"message": "Status atualizado com sucesso"}


@app.put("/solicitacoes/{request_id}")
@app.put("/api/solicitacoes/{request_id}")
def update_solicitacao(
    request_id: int, payload: UpdateVacationRequestPayload
) -> dict[str, str]:
    workbook = load_workbook()
    requests_df = workbook[SHEET_REQUESTS]
    approvals_df = workbook[SHEET_APPROVALS]

    row_index = request_id - 1
    if row_index < 0 or row_index >= len(requests_df):
        raise HTTPException(status_code=404, detail="Solicitacao nao encontrada")

    request_row = requests_df.iloc[row_index]
    matricula = normalize_registration(request_row.get("matricula"))
    employee = get_employee_by_registration(matricula)
    requests = build_dashboard_data()["requests"]

    validate_vacation_request(
        matricula,
        payload.data_inicio,
        normalize_text(payload.periodo_aquisitivo),
        requests,
        employee,
        request_id=request_id,
    )

    requests_df.loc[row_index, "data_inicio"] = payload.data_inicio
    requests_df.loc[row_index, "periodo_aquisitivo"] = normalize_text(payload.periodo_aquisitivo)
    requests_df.loc[row_index, "dias"] = payload.dias

    if not approvals_df.empty and "matricula" in approvals_df.columns:
        approval_mask = approvals_df["matricula"].apply(normalize_registration).eq(matricula)
        if approval_mask.any():
            approvals_df.loc[approval_mask, ["data_inicio", "dias"]] = [
                to_iso_date(payload.data_inicio),
                payload.dias,
            ]

    workbook[SHEET_REQUESTS] = requests_df
    workbook[SHEET_APPROVALS] = approvals_df
    write_loaded_workbook(workbook)
    return {"message": "Solicitacao atualizada com sucesso"}


@app.post("/solicitacoes/{request_id}/formulario-assinado")
@app.post("/api/solicitacoes/{request_id}/formulario-assinado")
async def upload_formulario_assinado(
    request_id: int, arquivo: UploadFile = File(...)
) -> dict[str, str]:
    workbook = load_workbook()
    requests_df = ensure_dataframe_columns(
        workbook[SHEET_REQUESTS],
        [
            "matricula",
            "nome",
            "data_solicitacao",
            "data_inicio",
            "periodo_aquisitivo",
            "dias",
            "status",
            "solicitante_matricula",
            "solicitante_nome",
            "observacao",
            "formulario_assinado_arquivo",
            "formulario_assinado_em",
        ],
    )
    requests_df = coerce_columns_to_object(
        requests_df,
        ["status", "observacao", "formulario_assinado_arquivo", "formulario_assinado_em", "nome"],
    )
    approvals_df = ensure_dataframe_columns(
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
    approvals_df = coerce_columns_to_object(
        approvals_df,
        [
            "nome",
            "status",
            "observacao",
            "solicitante_matricula",
            "solicitante_nome",
            "revisor_matricula",
            "revisor_nome",
            "data_decisao",
        ],
    )

    row_index = request_id - 1
    if row_index < 0 or row_index >= len(requests_df):
        raise HTTPException(status_code=404, detail="Solicitacao nao encontrada")

    request_row = requests_df.iloc[row_index]
    current_status = normalize_text(request_row.get("status")).lower() or "pendente"
    if current_status not in {"pendente", "solicitado", "em_validacao"}:
        raise HTTPException(status_code=422, detail="Nao e possivel anexar formulario para esta solicitacao.")

    original_name = arquivo.filename or ""
    extension = os.path.splitext(original_name)[1].lower()
    if extension not in {".pdf", ".png", ".jpg", ".jpeg"}:
        raise HTTPException(status_code=422, detail="Envie o formulario assinado em PDF, PNG, JPG ou JPEG.")

    file_bytes = await arquivo.read()
    if not file_bytes:
        raise HTTPException(status_code=422, detail="O arquivo enviado esta vazio.")

    employee_name = normalize_text(request_row.get("nome")) or "funcionario"
    start_date = to_iso_date(request_row.get("data_inicio")) or datetime.now().strftime("%Y-%m-%d")
    safe_name = sanitize_filename(employee_name)
    safe_date = start_date.replace("-", "")
    saved_name = f"{safe_name}_{safe_date}{extension}"
    save_path = os.path.join(get_signed_forms_dir(), saved_name)

    with open(save_path, "wb") as file:
        file.write(file_bytes)

    upload_timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    requests_df.loc[row_index, "formulario_assinado_arquivo"] = saved_name
    requests_df.loc[row_index, "formulario_assinado_em"] = upload_timestamp
    requests_df.loc[row_index, "status"] = "em_validacao"
    workbook[SHEET_REQUESTS] = requests_df

    approval_entry = {
        "matricula": normalize_registration(request_row.get("matricula")),
        "nome": employee_name,
        "data_inicio": to_iso_date(request_row.get("data_inicio")),
        "dias": int(request_row.get("dias")) if pd.notna(request_row.get("dias")) else 0,
        "status": "em_validacao",
        "observacao": "Formulario assinado anexado e aguardando validacao.",
        "solicitante_matricula": normalize_registration(request_row.get("solicitante_matricula")),
        "solicitante_nome": normalize_text(request_row.get("solicitante_nome")),
        "revisor_matricula": "",
        "revisor_nome": "",
        "data_decisao": upload_timestamp,
    }
    workbook[SHEET_APPROVALS] = pd.concat([approvals_df, pd.DataFrame([approval_entry])], ignore_index=True)
    write_loaded_workbook(workbook)
    return {"message": "Formulario assinado anexado com sucesso e enviado para validacao."}


@app.get("/solicitacoes/{request_id}/formulario-assinado")
@app.get("/api/solicitacoes/{request_id}/formulario-assinado")
def get_formulario_assinado(request_id: int) -> FileResponse:
    request = get_request_by_id(request_id)
    file_name = normalize_text(request.get("signedFormFileName"))
    if not file_name:
        raise HTTPException(status_code=404, detail="Nenhum formulario assinado foi anexado.")

    file_path = os.path.join(get_signed_forms_dir(), file_name)
    if not os.path.isfile(file_path):
        raise HTTPException(status_code=404, detail="Arquivo do formulario assinado nao encontrado.")

    media_type, _ = mimetypes.guess_type(file_name)
    return FileResponse(
        file_path,
        filename=file_name,
        media_type=media_type or "application/octet-stream",
        headers={"Content-Disposition": f'inline; filename="{file_name}"'},
    )


@app.get("/solicitacoes/{request_id}/comprovante")
@app.get("/api/solicitacoes/{request_id}/comprovante")
def get_solicitacao_comprovante(request_id: int) -> HTMLResponse:
    request = get_request_by_id(request_id)
    if request["status"] not in {"solicitado", "em_validacao", "aprovado", "finalizado"}:
        raise HTTPException(status_code=422, detail="Somente solicitacoes aprovadas podem imprimir o comprovante.")

    workbook = load_workbook()
    approvals_df = ensure_dataframe_columns(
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
    employee = get_employee_by_registration(request["matricula"])
    approval_rows = approvals_df[
        approvals_df["matricula"].apply(normalize_registration).eq(request["matricula"])
        & approvals_df["data_inicio"].apply(to_iso_date).eq(request["startDate"])
    ]
    approval = approval_rows.iloc[-1] if not approval_rows.empty else None

    decisao = normalize_text(approval.get("data_decisao")) if approval is not None else ""
    observacao = normalize_text(approval.get("observacao")) if approval is not None else ""
    issue_date = datetime.now()
    start_date = parse_date(request["startDate"])
    end_date = parse_date(request["endDate"])
    period_gozo = (
        f"{format_date_display(start_date)} a {format_date_display(end_date)}"
        if start_date and end_date
        else "Nao informado"
    )
    retorno_trabalho = ""
    if end_date:
        retorno_trabalho = format_date_display(end_date + timedelta(days=1))
    regime = employee.get("regime") or "Nao informado"
    cargo_funcao = employee.get("role") or "Nao informado"
    cpf = employee.get("cpf") or "Nao informado"
    issue_date_display = format_date_display(issue_date)
    acquisition_period = request["acquisitionPeriod"] or "Nao informado"

    def render_term_copy() -> str:
        return f"""
          <section class="term-copy">
            <div class="term-top">
              <div class="term-top-blank"></div>
              <div class="term-top-header">
                <p>Estado de Pernambuco</p>
                <strong>PREFEITURA DE JABOATAO DOS GUARARAPES</strong>
              </div>
              <div class="term-top-notice">
                <span>Aviso</span>
                <strong>Gozo de Ferias</strong>
              </div>
            </div>

            <table class="term-table">
              <tr>
                <td class="label">Nome</td>
                <td colspan="3">{employee["name"]}</td>
              </tr>
              <tr>
                <td class="label">Matricula</td>
                <td>{employee["matricula"]}</td>
                <td class="label right-label">CPF</td>
                <td>{cpf}</td>
              </tr>
              <tr>
                <td class="label">Centro Custo</td>
                <td>{TERM_CENTRO_CUSTO}</td>
                <td class="label right-label">Regime</td>
                <td>{regime}</td>
              </tr>
              <tr>
                <td class="label">Cargo</td>
                <td>{cargo_funcao}</td>
                <td class="label right-label">Periodo Aquisitivo</td>
                <td>{acquisition_period}</td>
              </tr>
              <tr>
                <td class="label">Secretaria de Origem</td>
                <td>{TERM_SECRETARIA_ORIGEM}</td>
                <td class="label right-label">Periodo de Gozo</td>
                <td>{period_gozo}</td>
              </tr>
              <tr>
                <td class="label">Unidade de Lotacao</td>
                <td>{TERM_UNIDADE_LOTACAO}</td>
                <td class="label right-label">Retorno ao Trabalho</td>
                <td>{retorno_trabalho or "Nao informado"}</td>
              </tr>
              <tr>
                <td class="label"></td>
                <td></td>
                <td class="label right-label">Nova Data Inicio</td>
                <td>____/____/______</td>
              </tr>
            </table>

            <p class="term-body">
              Pelo presente, comunicamos-lhe, nos termos da legislacao em vigor, a concessao de ferias relativa ao periodo acima descrito
            </p>

            <div class="signature-row signature-row-top">
              <div class="signature-box">
                <br /><br />
                <strong>Órgao de Pessoal</strong>
              </div>
              <div class="signature-box">
                <br /><br />

                <strong>Chefe Imediato</strong>
              </div>
            </div>

            <div class="signature-row signature-row-bottom">
              <div class="date-box">
                <strong>{issue_date_display}</strong>
                <span>Data</span>
              </div>
              <div class="signature-box signature-box-right">
                <strong>{employee["name"]}</strong>
                <span>Servidor</span>
              </div>
            </div>
          </section>
        """

    html = f"""
    <!DOCTYPE html>
    <html lang="pt-BR">
      <head>
        <meta charset="utf-8" />
        <title>Aviso de Gozo de Ferias</title>
        <style>
          @page {{ size: A4 landscape; margin: 9mm; }}
          body {{ font-family: Arial, sans-serif; margin: 0; padding: 14px; color: #111; background: #f4f4f5; }}
          .sheet {{ max-width: 1080px; margin: 0 auto; background: #fff; padding: 0 6px 8px; box-shadow: 0 6px 22px rgba(15, 23, 42, 0.12); }}
          .page-title {{ display: none; }}
          .term-copy {{ border: 1px solid #666; margin: 8px 0; }}
          .term-copy + .term-copy {{ border-top: 1px dashed #7c7c7c; margin-top: 6px; padding-top: 6px; }}
          .term-top {{ display: grid; grid-template-columns: 16% 67% 17%; }}
          .term-top-blank,
          .term-top-header,
          .term-top-notice {{ min-height: 48px; border-bottom: 1px solid #666; }}
          .term-top-blank {{ border-right: 1px solid #666; }}
          .term-top-header {{ text-align: center; padding-top: 6px; }}
          .term-top-header p {{ margin: 0; font-size: 12px; font-weight: 700; }}
          .term-top-header strong {{ display: block; margin-top: 4px; font-size: 14px; font-weight: 700; }}
          .term-top-notice {{ border-left: 1px solid #666; text-align: center; padding-top: 6px; }}
          .term-top-notice span {{ display: block; font-size: 12px; font-weight: 700; }}
          .term-top-notice strong {{ display: block; margin-top: 8px; font-size: 14px; font-weight: 700; }}
          .term-table {{ width: 100%; border-collapse: collapse; table-layout: fixed; font-size: 10px; }}
          .term-table td {{ border: 1px solid #666; padding: 1px 5px; vertical-align: middle; }}
          .term-table .label {{ width: 16%; text-align: right; font-weight: 700; }}
          .term-table .right-label {{ width: 17%; }}
          .term-body {{ margin: 7px 12px 0; font-size: 10px; font-weight: 700; }}
          .signature-row {{ display: grid; padding: 28px 22px 0; }}
          .signature-row-top {{ grid-template-columns: 1fr 1fr; gap: 96px; }}
          .signature-row-bottom {{ grid-template-columns: 1fr 1fr; gap: 96px; padding-top: 34px; padding-bottom: 12px; }}
          .signature-box, .date-box {{ text-align: center; font-size: 10px; }}
          .signature-box strong, .date-box strong {{ display: block; min-height: 18px; border-top: 1px solid #666; padding-top: 6px; font-weight: 400; }}
          .signature-box span, .date-box span {{ display: block; margin-top: 2px; }}
          .date-box {{ width: 58%; }}
          .signature-box-right {{ justify-self: end; width: 58%; }}
          .actions {{ margin-top: 10px; }}
          .actions button {{ border: 1px solid #666; background: #fff; padding: 8px 14px; cursor: pointer; }}
          @media print {{
            body {{ background: #fff; padding: 0; }}
            .sheet {{ box-shadow: none; padding: 0; max-width: none; }}
            .actions {{ display: none; }}
          }}
        </style>
      </head>
      <body>
        <section class="sheet">
          {render_term_copy()}
          {render_term_copy()}
          <div class="actions">
          </div>
        </section>
      </body>
    </html>
    """
    return HTMLResponse(html)


@app.get("/notificacoes/{matricula}")
@app.get("/api/notificacoes/{matricula}")
def get_notificacoes(matricula: str) -> list[dict[str, Any]]:
    workbook = load_workbook()
    return build_notification_records(workbook[SHEET_NOTIFICATIONS], matricula)


@app.post("/notificacoes/{notification_id}/visualizar")
@app.post("/api/notificacoes/{notification_id}/visualizar")
def read_notificacao(notification_id: int) -> dict[str, str]:
    workbook = load_workbook()
    notifications_df = ensure_dataframe_columns(
        workbook[SHEET_NOTIFICATIONS],
        ["matricula_destino", "titulo", "mensagem", "tipo", "criada_em", "lida_em"],
    )

    row_index = notification_id - 1
    if row_index < 0 or row_index >= len(notifications_df):
        raise HTTPException(status_code=404, detail="Notificacao nao encontrada")

    notifications_df.loc[row_index, "lida_em"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    workbook[SHEET_NOTIFICATIONS] = notifications_df
    write_loaded_workbook(workbook)
    return {"message": "Notificacao atualizada com sucesso"}


@app.get("/admin/summary")
@app.get("/api/admin/summary")
def get_admin_summary() -> dict[str, Any]:
    return build_admin_summary()


@app.post("/admin/users")
@app.post("/api/admin/users")
def create_admin_user(payload: AdminUserPayload) -> dict[str, str]:
    store = ensure_admin_store()
    role_map = get_role_map(store)
    role = get_user_role(role_map, payload.role_key)

    if not role:
        raise HTTPException(status_code=404, detail="Funcao nao encontrada.")

    matricula = normalize_registration(payload.matricula)
    employee = get_employee_by_registration(matricula)

    if not employee_can_have_system_user(employee["functionRole"]):
        raise HTTPException(
            status_code=422,
            detail="Somente gerente, diretor, secretaria executiva e manager podem ter usuario do sistema.",
        )

    expected_role_key = get_bootstrap_role_key(employee["functionRole"])
    if payload.role_key != expected_role_key:
        raise HTTPException(
            status_code=422,
            detail=f"O usuario deve usar a funcao do cadastro do funcionario: {expected_role_key}.",
        )

    existing = next((user for user in store["users"] if user["matricula"] == matricula), None)
    user_entry = {
        "matricula": matricula,
        "password_hash": hash_password(payload.senha),
        "role_key": payload.role_key,
        "ativo": payload.ativo,
    }

    if existing:
        existing.update(user_entry)
    else:
        store["users"].append(user_entry)

    write_admin_store(store)
    return {"message": "Usuario do sistema salvo com sucesso"}


@app.delete("/admin/users/{matricula}")
@app.delete("/api/admin/users/{matricula}")
def delete_admin_user(matricula: str) -> dict[str, str]:
    store = ensure_admin_store()
    normalized = normalize_registration(matricula)
    store["users"] = [user for user in store["users"] if user["matricula"] != normalized]
    write_admin_store(store)
    return {"message": "Usuario removido com sucesso"}


@app.put("/admin/roles/{role_key}")
@app.put("/api/admin/roles/{role_key}")
def update_role(role_key: str, payload: RolePayload) -> dict[str, str]:
    store = ensure_admin_store()
    role_map = get_role_map(store)
    role = role_map.get(role_key)
    if not role:
        raise HTTPException(status_code=404, detail="Funcao nao encontrada.")

    role.update(
        {
            "name": payload.name.strip(),
            "canRequest": payload.canRequest,
            "canApprove": payload.canApprove,
            "canManageEmployees": payload.canManageEmployees,
            "canManageUsers": payload.canManageUsers,
        }
    )
    write_admin_store(store)
    return {"message": "Funcao atualizada com sucesso"}


@app.post("/auth/login")
@app.post("/api/auth/login")
def login(payload: LoginPayload) -> dict[str, Any]:
    store = ensure_admin_store()
    role_map = get_role_map(store)
    matricula = normalize_registration(payload.matricula)
    user = next((item for item in store["users"] if item["matricula"] == matricula), None)

    if not store["users"]:
        employee = get_employee_by_registration(matricula)
        if not employee_can_have_system_user(employee["functionRole"]):
            raise HTTPException(status_code=401, detail="Usuario inicial nao permitido para este cargo.")
        if payload.senha != matricula:
            raise HTTPException(status_code=401, detail="No primeiro acesso, a senha inicial e a propria matricula.")

        role_key = get_bootstrap_role_key(employee["functionRole"])
        role = role_map.get(role_key)
        if not role:
            raise HTTPException(status_code=401, detail="Funcao inicial nao encontrada.")

        return {
            "user": {
                "matricula": matricula,
                "name": employee["name"],
                "employeeRole": employee["role"],
                "functionRole": employee["functionRole"],
                "roleKey": role["key"],
                "roleName": role["name"],
                "permissions": {
                    "canRequest": role["canRequest"],
                    "canApprove": role["canApprove"],
                    "canManageEmployees": role["canManageEmployees"],
                    "canManageUsers": role["canManageUsers"],
                },
            }
        }

    if not user or not user.get("ativo", True):
        raise HTTPException(status_code=401, detail="Usuario nao encontrado ou inativo.")

    if user["password_hash"] != hash_password(payload.senha):
        raise HTTPException(status_code=401, detail="Matricula ou senha invalidas.")

    employee = get_employee_by_registration(matricula)
    role = role_map.get(user["role_key"])
    if not role:
        raise HTTPException(status_code=401, detail="Funcao de acesso invalida.")

    return {
        "user": {
            "matricula": matricula,
            "name": employee["name"],
            "employeeRole": employee["role"],
            "functionRole": employee["functionRole"],
            "roleKey": role["key"],
            "roleName": role["name"],
            "permissions": {
                "canRequest": role["canRequest"],
                "canApprove": role["canApprove"],
                "canManageEmployees": role["canManageEmployees"],
                "canManageUsers": role["canManageUsers"],
            },
        }
    }


@app.get("/favicon.svg", include_in_schema=False)
def get_favicon() -> FileResponse:
    favicon_path = get_frontend_path("favicon.svg")
    if not os.path.isfile(favicon_path):
        raise HTTPException(status_code=404, detail="Arquivo nao encontrado")
    return FileResponse(favicon_path)


@app.get("/icons.svg", include_in_schema=False)
def get_icons() -> FileResponse:
    icons_path = get_frontend_path("icons.svg")
    if not os.path.isfile(icons_path):
        raise HTTPException(status_code=404, detail="Arquivo nao encontrado")
    return FileResponse(icons_path)


@app.get("/", include_in_schema=False)
@app.get("/{full_path:path}", include_in_schema=False)
def serve_frontend(full_path: str = "") -> FileResponse:
    if full_path.startswith(("api", "docs", "openapi.json", "redoc")):
        raise HTTPException(status_code=404, detail="Rota nao encontrada")

    index_path = get_frontend_path("index.html")
    if not os.path.isfile(index_path):
        raise HTTPException(status_code=503, detail="Frontend nao foi compilado")

    return FileResponse(index_path)
