from __future__ import annotations

import hashlib
import hmac
from io import BytesIO
import json
import math
import mimetypes
import os
import re
import secrets
import unicodedata
from datetime import date, datetime, timedelta
from typing import Any

import pandas as pd
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

# ---------------------------------------------------------------------------
# Configuracao principal da API e pastas utilizadas pelo sistema
# ---------------------------------------------------------------------------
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
EDIT_ATTACHMENTS_DIR_NAME = "anexos_edicao"
VACATION_ATTACHMENTS_DIR_NAME = "anexos_ferias"
SHEET_EMPLOYEES = "funcionários"
SHEET_REQUESTS = "solicitações de férias"
SHEET_APPROVALS = "aprovação"
SHEET_CONTROL = "períodos aquisitivos em aberto"
LEGACY_SHEET_CONTROL_SHORT = "periodos aquisitivos"
LEGACY_SHEET_CONTROL = "controle de férias"
SHEET_PROGRAMMING = "programacao"
SHEET_NOTIFICATIONS = "notificacoes"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(BASE_DIR)
FRONTEND_DIST_DIR = os.path.join(PROJECT_ROOT, "frontend", "layout", "dist")
FRONTEND_ASSETS_DIR = os.path.join(FRONTEND_DIST_DIR, "assets")
FRONTEND_DEV_URL = os.environ.get("FRONTEND_DEV_URL", "").strip().rstrip("/")
HTML_ROUTE_EXCLUSIONS = (
    "/api",
    "/assets",
    "/docs",
    "/openapi.json",
    "/redoc",
    "/favicon.svg",
    "/icons.svg",
)
FRONTEND_FILE_ROUTE_SUFFIXES = (
    "/comprovante",
    "/documento-edicao",
    "/formulario-assinado",
    "/requerimento-assinado",
)
TERM_CENTRO_CUSTO = "121022602021 - SECRETARIA EXECUTIVA DA RECEITA"
TERM_SECRETARIA_ORIGEM = "SECRETARIA MUNICIPAL DA FAZENDA"
TERM_UNIDADE_LOTACAO = "SECRETARIA EXECUTIVA DA RECEITA"
TERM_ORGAO_PESSOAL = "SECRETARIA EXECUTIVA DA RECEITA"
TERM_CHEFE_IMEDIATO = "AKEMI IVANA MORIMURA GARRIDO"
ALLOWED_FRACTION_DAYS = (10, 15, 20, 30)

# ---------------------------------------------------------------------------
# Estrutura das abas/colunas persistidas no arquivo Excel principal
# ---------------------------------------------------------------------------
REQUEST_COLUMNS = [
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
    "requerimento_arquivo",
    "requerimento_em",
    "formulario_assinado_arquivo",
    "formulario_assinado_em",
    "gozo_atestado",
    "gozo_atestado_em",
    "gozo_atestado_por_matricula",
    "gozo_atestado_por_nome",
    "gozo_atestado_observacao",
    "edit_status",
    "edit_requested_start_date",
    "edit_requested_dias",
    "edit_requerimento_arquivo",
    "edit_requerimento_em",
    "edit_documento_arquivo",
    "edit_documento_em",
    "edit_observacao",
    "edit_revisor_matricula",
    "edit_revisor_nome",
    "edit_revisado_em",
]
APPROVAL_COLUMNS = [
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
    "tipo",
    "data_inicio_original",
    "data_inicio_nova",
    "arquivo",
]
CONTROL_COLUMNS = [
    "matricula",
    "nome",
    "gerencia",
    "periodo_aquisitivo",
    "periodo_inicio",
    "periodo_fim",
    "data_liberacao",
    "data_vencimento",
    "dias_tirados",
    "saldo",
    "gozo_solicitado",
    "status_periodo",
    "ultima_atualizacao",
]
NOTIFICATION_COLUMNS = ["matricula_destino", "titulo", "mensagem", "tipo", "criada_em", "lida_em"]

# ---------------------------------------------------------------------------
# Modelos de entrada recebidos pelas rotas
# ---------------------------------------------------------------------------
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


class VacationAttestationPayload(BaseModel):
    entrou_em_ferias: bool
    observacao: str | None = ""
    revisor_matricula: str | None = ""
    revisor_nome: str | None = ""


class UpdateVacationRequestPayload(BaseModel):
    data_inicio: str
    periodo_aquisitivo: str
    dias: int


class VacationEditPayload(BaseModel):
    data_inicio: str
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


class ChangePasswordPayload(BaseModel):
    matricula: str
    senha_atual: str
    nova_senha: str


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


# ---------------------------------------------------------------------------
# Utilitarios de arquivos e caminhos do projeto
# ---------------------------------------------------------------------------
def get_workbook_path() -> str:
    return os.path.join(BASE_DIR, WORKBOOK_NAME)


def get_admin_store_path() -> str:
    return os.path.join(BASE_DIR, ADMIN_STORE_NAME)


def get_signed_forms_dir() -> str:
    path = os.path.join(BASE_DIR, SIGNED_FORMS_DIR_NAME)
    os.makedirs(path, exist_ok=True)
    return path


def get_edit_attachments_dir() -> str:
    path = os.path.join(BASE_DIR, EDIT_ATTACHMENTS_DIR_NAME)
    os.makedirs(path, exist_ok=True)
    return path


def get_vacation_attachments_dir() -> str:
    path = os.path.join(BASE_DIR, VACATION_ATTACHMENTS_DIR_NAME)
    os.makedirs(path, exist_ok=True)
    return path


def get_frontend_path(*parts: str) -> str:
    return os.path.join(FRONTEND_DIST_DIR, *parts)


# ---------------------------------------------------------------------------
# Funcoes basicas de normalizacao e conversao de dados
# ---------------------------------------------------------------------------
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


def get_employee_registration_series(employees_df: pd.DataFrame) -> pd.Series:
    if employees_df is None or employees_df.empty:
        return pd.Series(dtype=object)

    primary = pd.Series("", index=employees_df.index, dtype=object)
    fallback = pd.Series("", index=employees_df.index, dtype=object)

    if "matricula_f" in employees_df.columns:
        primary = employees_df["matricula_f"].apply(normalize_registration)
    if "matricula" in employees_df.columns:
        fallback = employees_df["matricula"].apply(normalize_registration)

    return primary.where(primary.ne(""), fallback)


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


def parse_int(value: Any, default: int = 0) -> int:
    try:
        if value is None or (isinstance(value, float) and math.isnan(value)):
            return default
        return int(value)
    except (TypeError, ValueError):
        return default


def is_allowed_fraction_days(days: Any) -> bool:
    return parse_int(days) in ALLOWED_FRACTION_DAYS


def build_edit_attachment_relative_path(
    employee_name: str,
    start_date: str,
    extension: str,
    prefix: str = "alteracao",
) -> str:
    safe_name = sanitize_filename(employee_name)
    month_folder = (start_date or datetime.now().strftime("%Y-%m-%d"))[:7] or datetime.now().strftime("%Y-%m")
    file_stamp = (start_date or datetime.now().strftime("%Y-%m-%d")).replace("-", "")
    file_name = f"{prefix}_{file_stamp}{extension}"
    return os.path.join(safe_name, month_folder, file_name)


def build_vacation_attachment_relative_path(
    management: str,
    employee_name: str,
    category: str,
    start_date: str,
    extension: str,
    prefix: str,
) -> str:
    safe_management = sanitize_filename(management or "sem_gerencia")
    safe_name = sanitize_filename(employee_name or "funcionario")
    safe_category = sanitize_filename(category or "documentos")
    file_stamp = (start_date or datetime.now().strftime("%Y-%m-%d")).replace("-", "")
    time_stamp = datetime.now().strftime("%H%M%S")
    file_name = f"{prefix}_{file_stamp}_{time_stamp}{extension}"
    return os.path.join(safe_management, safe_name, safe_category, file_name)


def resolve_vacation_attachment_path(relative_path: str, legacy_dir: str | None = None) -> str:
    clean_path = normalize_text(relative_path)
    if not clean_path:
        return ""

    attachment_path = os.path.join(get_vacation_attachments_dir(), clean_path)
    if os.path.isfile(attachment_path):
        return attachment_path

    if legacy_dir:
        legacy_path = os.path.join(legacy_dir, clean_path)
        if os.path.isfile(legacy_path):
            return legacy_path

    edit_path = os.path.join(get_edit_attachments_dir(), clean_path)
    if os.path.isfile(edit_path):
        return edit_path

    return attachment_path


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


PASSWORD_HASH_PREFIX = "pbkdf2_sha256"
PASSWORD_HASH_ITERATIONS = 260_000


def hash_legacy_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        PASSWORD_HASH_ITERATIONS,
    ).hex()
    return f"{PASSWORD_HASH_PREFIX}${PASSWORD_HASH_ITERATIONS}${salt}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    stored_hash = normalize_text(stored_hash)
    if stored_hash.startswith(f"{PASSWORD_HASH_PREFIX}$"):
        try:
            _, iterations, salt, expected_digest = stored_hash.split("$", 3)
            digest = hashlib.pbkdf2_hmac(
                "sha256",
                password.encode("utf-8"),
                salt.encode("utf-8"),
                int(iterations),
            ).hex()
            return hmac.compare_digest(digest, expected_digest)
        except (TypeError, ValueError):
            return False

    return hmac.compare_digest(hash_legacy_password(password), stored_hash)


# ---------------------------------------------------------------------------
# Regras de perfis e acesso do sistema
# ---------------------------------------------------------------------------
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


def build_auth_user_payload(
    matricula: str,
    employee: dict[str, Any],
    role: dict[str, Any],
    must_change_password: bool = False,
) -> dict[str, Any]:
    return {
        "matricula": matricula,
        "name": employee["name"],
        "employeeRole": employee["role"],
        "functionRole": employee["functionRole"],
        "management": employee["management"],
        "roleKey": role["key"],
        "roleName": role["name"],
        "mustChangePassword": must_change_password,
        "permissions": {
            "canRequest": role["canRequest"],
            "canApprove": role["canApprove"],
            "canManageEmployees": role["canManageEmployees"],
            "canManageUsers": role["canManageUsers"],
        },
    }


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
        source_sheet_name = sheet_name
        if sheet_name == SHEET_CONTROL and sheet_name not in excel.sheet_names:
            if LEGACY_SHEET_CONTROL_SHORT in excel.sheet_names:
                source_sheet_name = LEGACY_SHEET_CONTROL_SHORT
            elif LEGACY_SHEET_CONTROL in excel.sheet_names:
                source_sheet_name = LEGACY_SHEET_CONTROL

        if source_sheet_name in excel.sheet_names:
            loaded[sheet_name] = normalize_columns(pd.read_excel(workbook_path, sheet_name=source_sheet_name))
        else:
            loaded[sheet_name] = pd.DataFrame()

    loaded[SHEET_REQUESTS] = ensure_dataframe_columns(
        loaded[SHEET_REQUESTS],
        REQUEST_COLUMNS,
    )
    loaded[SHEET_APPROVALS] = ensure_dataframe_columns(
        loaded[SHEET_APPROVALS],
        APPROVAL_COLUMNS,
    )
    loaded[SHEET_NOTIFICATIONS] = ensure_dataframe_columns(
        loaded[SHEET_NOTIFICATIONS],
        NOTIFICATION_COLUMNS,
    )
    loaded[SHEET_CONTROL] = ensure_dataframe_columns(loaded[SHEET_CONTROL], CONTROL_COLUMNS)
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


# ---------------------------------------------------------------------------
# Montagem de mapas auxiliares a partir das abas do Excel
# ---------------------------------------------------------------------------
def build_employee_map(employees_df: pd.DataFrame) -> dict[str, dict[str, Any]]:
    mapped: dict[str, dict[str, Any]] = {}
    registration_series = get_employee_registration_series(employees_df)

    for index, row in employees_df.iterrows():
        matricula = normalize_registration(registration_series.get(index))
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
            "openAcquisitionPeriodsCount": 0,
            "requestBlockedReason": "",
            "hasPendingRequest": False,
            "canAccessSystem": False,
        }

    return mapped


def build_control_map(control_df: pd.DataFrame) -> dict[str, dict[str, Any]]:
    mapped: dict[str, dict[str, Any]] = {}
    control_df = ensure_dataframe_columns(control_df, CONTROL_COLUMNS)

    for _, row in control_df.iterrows():
        matricula = normalize_registration(row.get("matricula"))
        if not matricula:
            continue

        period = normalize_text(row.get("periodo_aquisitivo"))
        if not period:
            continue

        employee_entry = mapped.setdefault(
            matricula,
            {
                "nome": normalize_text(row.get("nome")),
                "periods": {},
            },
        )
        employee_entry["nome"] = normalize_text(row.get("nome")) or employee_entry.get("nome", "")
        employee_entry["periods"][period] = {
            "nome": normalize_text(row.get("nome")),
            "periodo_aquisitivo": period,
            "dias_tirados": parse_int(row.get("dias_tirados")),
            "saldo": parse_int(row.get("saldo"), 30),
        }

    return mapped


def get_control_period_entry(
    control_entry: dict[str, Any] | None,
    acquisition_period: str,
) -> dict[str, Any] | None:
    if not control_entry:
        return None

    normalized_period = normalize_text(acquisition_period)
    periods = control_entry.get("periods")
    if isinstance(periods, dict):
        return periods.get(normalized_period)

    if normalize_text(control_entry.get("periodo_aquisitivo")) == normalized_period:
        return control_entry

    return None


def build_programming_map(programming_df: pd.DataFrame) -> dict[str, dict[str, Any]]:
    mapped: dict[str, dict[str, Any]] = {}

    if programming_df.empty:
        return mapped

    for _, row in programming_df.iterrows():
        matricula = normalize_registration(row.get("matricula") or row.get("matricula_f"))
        if not matricula:
            continue

        # A visualizacao da programacao anual deve espelhar as duas datas preenchidas
        # na planilha, enquanto "mes_gozo" segue como referencia operacional do aviso.
        gozo_start_date = (
            to_iso_date(row.get("mes_gozo"))
            or to_iso_date(row.get("data_inicio"))
            or to_iso_date(row.get("inicio"))
            or to_iso_date(row.get("data_programada"))
        )
        period_start = parse_date(row.get("periodo_aquisitivo_inicio"))
        period_end = parse_date(row.get("periodo_aquisitivo_fim"))
        start_date = to_iso_date(period_start) or gozo_start_date
        end_date = to_iso_date(period_end) or gozo_start_date

        if not start_date:
            continue

        acquisition_period = normalize_text(row.get("periodo_aquisitivo"))
        if not acquisition_period and period_start:
            acquisition_period = build_acquisition_period_label(period_start)

        mapped[matricula] = {
            "startDate": start_date,
            "endDate": end_date or start_date,
            "gozoStartDate": gozo_start_date or start_date,
            "acquisitionPeriod": acquisition_period,
            "acquisitionPeriodStart": to_iso_date(period_start),
            "acquisitionPeriodEnd": to_iso_date(period_end),
            "expiryDate": to_iso_date(row.get("vencimento")),
        }

    return mapped


# ---------------------------------------------------------------------------
# Controle de saldo de ferias por periodo aquisitivo
# ---------------------------------------------------------------------------
def adjust_control_balance(
    control_df: pd.DataFrame,
    matricula: str,
    employee_name: str,
    acquisition_period: str,
    days_delta: int,
) -> pd.DataFrame:
    control_df = ensure_dataframe_columns(control_df, CONTROL_COLUMNS)
    control_df = coerce_columns_to_object(
        control_df,
        ["matricula", "nome", "periodo_aquisitivo", "dias_tirados", "saldo"],
    )

    normalized = normalize_registration(matricula)
    normalized_period = normalize_text(acquisition_period)
    same_employee = control_df["matricula"].apply(normalize_registration).eq(normalized)
    same_period = same_employee & control_df["periodo_aquisitivo"].apply(normalize_text).eq(normalized_period)

    if same_period.any():
        row_index = control_df[same_period].index[0]
    else:
        row_index = None

    if row_index is None:
        if days_delta <= 0:
            return control_df

        taken_days = max(days_delta, 0)
        balance = max(30 - taken_days, 0)
        new_row = {
            "matricula": normalized,
            "nome": employee_name,
            "gerencia": "",
            "periodo_aquisitivo": normalized_period,
            "periodo_inicio": "",
            "periodo_fim": "",
            "data_liberacao": "",
            "data_vencimento": "",
            "dias_tirados": taken_days,
            "saldo": balance,
            "gozo_solicitado": "Sim" if taken_days > 0 else "Nao",
            "status_periodo": "Aberto" if balance > 0 else "Quitado",
            "ultima_atualizacao": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
        return pd.concat([control_df, pd.DataFrame([new_row])], ignore_index=True)

    current_taken = parse_int(control_df.loc[row_index, "dias_tirados"])
    current_balance = parse_int(control_df.loc[row_index, "saldo"], 30)
    next_taken = max(current_taken + days_delta, 0)
    next_balance = max(min(current_balance - days_delta, 30), 0)

    control_df.loc[row_index, "matricula"] = normalized
    control_df.loc[row_index, "nome"] = employee_name
    control_df.loc[row_index, "periodo_aquisitivo"] = normalized_period
    control_df.loc[row_index, "dias_tirados"] = next_taken
    control_df.loc[row_index, "saldo"] = next_balance
    control_df.loc[row_index, "gozo_solicitado"] = "Sim" if next_taken > 0 else "Nao"
    control_df.loc[row_index, "status_periodo"] = "Aberto" if next_balance > 0 else "Quitado"
    control_df.loc[row_index, "ultima_atualizacao"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return control_df


# ---------------------------------------------------------------------------
# Regras de periodos aquisitivos, validade e vencimento
# ---------------------------------------------------------------------------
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
        accrual_end = release_date - timedelta(days=1)

        periods.append(
            {
                "label": build_acquisition_period_label(accrual_start),
                "startDate": accrual_start.date(),
                "endDate": accrual_end.date(),
                "releaseDate": release_date.date(),
                "nextStartDate": release_date.date(),
                "expiryDate": add_years(accrual_end, 2).date(),
            }
        )
        index += 1

    return [period for period in periods if reference_date < period["expiryDate"]]


def get_acquisition_periods_with_expiry(admission_date: Any, reference_date: date) -> list[dict[str, Any]]:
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
        accrual_end = release_date - timedelta(days=1)

        periods.append(
            {
                "label": build_acquisition_period_label(accrual_start),
                "startDate": accrual_start.date(),
                "endDate": accrual_end.date(),
                "releaseDate": release_date.date(),
                "expiryDate": add_years(accrual_end, 2).date(),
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
    requests_df = ensure_dataframe_columns(requests_df, REQUEST_COLUMNS + ["nome_"])

    for index, row in requests_df.iterrows():
        matricula = normalize_registration(row.get("matricula"))
        employee = employee_map.get(matricula, {})
        days = parse_int(row.get("dias"))
        start_date = to_iso_date(row.get("data_inicio"))
        end_date = calculate_end_date(row.get("data_inicio"), days)
        status = normalize_text(row.get("status")).lower() or "pendente"
        acquisition_period = normalize_text(row.get("periodo_aquisitivo"))
        edit_status = normalize_text(row.get("edit_status")).lower()
        vacation_attestation = normalize_text(row.get("gozo_atestado")).lower()
        edit_requested_start_date = to_iso_date(row.get("edit_requested_start_date"))
        edit_requested_days = parse_int(row.get("edit_requested_dias"), days)
        request_form_path = normalize_text(row.get("requerimento_arquivo"))
        signed_form_path = normalize_text(row.get("formulario_assinado_arquivo"))
        edit_request_path = normalize_text(row.get("edit_requerimento_arquivo"))
        edit_document_path = normalize_text(row.get("edit_documento_arquivo"))
        reference_date = parse_date(start_date).date() if start_date and parse_date(start_date) else today
        started_periods = {
            period["label"]
            for period in get_started_acquisition_periods(employee.get("admissionDate"), reference_date)
        }
        acquisition_period_valid = acquisition_period in started_periods if acquisition_period else False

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
                "requestFormFileName": os.path.basename(request_form_path) if request_form_path else "",
                "requestFormUploadedAt": normalize_text(row.get("requerimento_em")),
                "hasRequestForm": bool(request_form_path),
                "signedFormFileName": os.path.basename(signed_form_path) if signed_form_path else "",
                "signedFormUploadedAt": normalize_text(row.get("formulario_assinado_em")),
                "hasSignedForm": bool(signed_form_path),
                "vacationAttestation": vacation_attestation or None,
                "vacationAttested": vacation_attestation == "sim",
                "vacationAttestedAt": normalize_text(row.get("gozo_atestado_em")),
                "vacationAttestedByMatricula": normalize_registration(row.get("gozo_atestado_por_matricula")),
                "vacationAttestedByName": normalize_text(row.get("gozo_atestado_por_nome")),
                "vacationAttestationObservation": normalize_text(row.get("gozo_atestado_observacao")),
                "editStatus": edit_status or None,
                "editRequestedStartDate": edit_requested_start_date,
                "editRequestedDays": edit_requested_days if edit_requested_start_date else None,
                "editRequestedEndDate": calculate_end_date(edit_requested_start_date, edit_requested_days),
                "editRequestFileName": os.path.basename(edit_request_path) if edit_request_path else "",
                "editRequestUploadedAt": normalize_text(row.get("edit_requerimento_em")),
                "hasEditRequest": bool(edit_request_path),
                "editDocumentFileName": os.path.basename(edit_document_path) if edit_document_path else "",
                "editDocumentUploadedAt": normalize_text(row.get("edit_documento_em")),
                "hasEditDocument": bool(edit_document_path),
                "editObservation": normalize_text(row.get("edit_observacao")),
                "editReviewerMatricula": normalize_registration(row.get("edit_revisor_matricula")),
                "editReviewerName": normalize_text(row.get("edit_revisor_nome")),
                "editReviewedAt": normalize_text(row.get("edit_revisado_em")),
            }
        )

    return records


# ---------------------------------------------------------------------------
# Enriquecimento do painel com status operacionais dos funcionarios
# ---------------------------------------------------------------------------
def enrich_employees_with_requests(
    employee_map: dict[str, dict[str, Any]],
    control_map: dict[str, dict[str, Any]],
    programming_map: dict[str, dict[str, Any]],
    requests: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    today = datetime.now().date()

    for matricula, employee in employee_map.items():
        control = control_map.get(matricula)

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

        open_periods = get_open_acquisition_periods_for_reference(
            employee,
            requests,
            today,
            control,
        )
        employee["openAcquisitionPeriodsCount"] = len(open_periods)
        available_periods = open_periods[:1]
        employee["availableAcquisitionPeriods"] = available_periods
        if available_periods:
            employee["balance"] = get_remaining_balance_for_period(
                employee,
                requests,
                available_periods[0],
                control,
            )
        else:
            employee["balance"] = 0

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
            used_acquisition_periods = {
                normalize_text(request["acquisitionPeriod"])
                for request in approved_requests
                if normalize_text(request["acquisitionPeriod"])
            }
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


# ---------------------------------------------------------------------------
# Montagem do painel consolidado e filtros por perfil logado
# ---------------------------------------------------------------------------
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


def get_active_user_entry(matricula: str) -> dict[str, Any] | None:
    normalized = normalize_registration(matricula)
    if not normalized:
        return None

    store = ensure_admin_store()
    return next(
        (
            user
            for user in store["users"]
            if user["matricula"] == normalized and bool(user.get("ativo", True))
        ),
        None,
    )


def scope_dashboard_data_for_viewer(
    dashboard: dict[str, Any],
    viewer_matricula: str | None = None,
) -> dict[str, Any]:
    normalized_viewer = normalize_registration(viewer_matricula)
    if not normalized_viewer:
        return dashboard

    viewer_user = get_active_user_entry(normalized_viewer)
    viewer_employee = next(
        (employee for employee in dashboard["employees"] if employee["matricula"] == normalized_viewer),
        None,
    )
    if not viewer_employee:
        return dashboard

    viewer_role_key = normalize_text(viewer_user.get("role_key")) if viewer_user else ""
    if viewer_role_key != "gerente" and normalize_text(viewer_employee.get("functionRole")) != "gerente":
        return dashboard

    viewer_management = normalize_text(viewer_employee.get("management"))
    scoped_employees = [
        employee
        for employee in dashboard["employees"]
        if normalize_text(employee.get("management")) == viewer_management
    ]
    scoped_requests = [
        request
        for request in dashboard["requests"]
        if normalize_text(request.get("management")) == viewer_management
    ]

    return {
        "employees": scoped_employees,
        "requests": scoped_requests,
        "managements": sorted({employee["management"] for employee in scoped_employees}),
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


def validate_manager_scope(
    viewer_matricula: str | None,
    target_management: str,
) -> None:
    normalized_viewer = normalize_registration(viewer_matricula)
    if not normalized_viewer:
        return

    viewer_user = get_active_user_entry(normalized_viewer)
    viewer_employee = get_employee_by_registration(normalized_viewer)
    viewer_role_key = normalize_text(viewer_user.get("role_key")) if viewer_user else ""
    if viewer_role_key != "gerente" and normalize_text(viewer_employee.get("functionRole")) != "gerente":
        return

    if normalize_text(viewer_employee.get("management")) != normalize_text(target_management):
        raise HTTPException(
            status_code=403,
            detail="Gerentes so podem visualizar e operar registros da propria gerencia.",
        )


def get_remaining_balance_for_period(
    employee: dict[str, Any],
    requests: list[dict[str, Any]],
    acquisition_period: str,
    control_entry: dict[str, Any] | None = None,
    request_id: int | None = None,
) -> int:
    normalized_period = normalize_text(acquisition_period)
    if not normalized_period:
        return 0

    current_request_days = next(
        (
            parse_int(request.get("daysRequested"))
            for request in requests
            if request.get("id") == request_id
            and request["matricula"] == employee["matricula"]
            and request["status"] in {"aprovado", "finalizado"}
            and normalize_text(request.get("acquisitionPeriod")) == normalized_period
        ),
        0,
    )

    period_control = get_control_period_entry(control_entry, normalized_period)
    if period_control:
        return max(parse_int(period_control.get("saldo"), 30) + current_request_days, 0)

    used_days = sum(
        parse_int(request.get("daysRequested"))
        for request in requests
        if request["matricula"] == employee["matricula"]
        and request["status"] in {"aprovado", "finalizado"}
        and normalize_text(request.get("acquisitionPeriod")) == normalized_period
        and request.get("id") != request_id
    )
    return max(30 - used_days, 0)


def get_available_acquisition_periods_for_reference(
    employee: dict[str, Any],
    requests: list[dict[str, Any]],
    reference_date: date,
    control_entry: dict[str, Any] | None = None,
    request_id: int | None = None,
) -> list[str]:
    return get_open_acquisition_periods_for_reference(
        employee,
        requests,
        reference_date,
        control_entry,
        request_id,
    )[:1]


def get_open_acquisition_periods_for_reference(
    employee: dict[str, Any],
    requests: list[dict[str, Any]],
    reference_date: date,
    control_entry: dict[str, Any] | None = None,
    request_id: int | None = None,
) -> list[str]:
    started_periods = get_started_acquisition_periods(employee.get("admissionDate"), reference_date)
    available_periods: list[str] = []

    for period in started_periods:
        remaining_balance = get_remaining_balance_for_period(
            employee,
            requests,
            period["label"],
            control_entry,
            request_id,
        )
        if remaining_balance >= min(ALLOWED_FRACTION_DAYS):
            available_periods.append(period["label"])

    return available_periods


def get_programming_request_block_reason(
    employee: dict[str, Any],
    start_date: datetime,
    periodo_aquisitivo: str,
) -> str:
    planned = employee.get("plannedVacation")
    if not planned:
        return ""

    planned_start = parse_date(planned.get("gozoStartDate") or planned.get("startDate"))
    if planned_start and (
        planned_start.year != start_date.year or planned_start.month != start_date.month
    ):
        return (
            "A aquisicao deve bater com a programacao anual: "
            f"mes programado {planned_start.strftime('%m/%Y')}."
        )

    planned_period = normalize_text(planned.get("acquisitionPeriod"))
    if planned_period and normalize_text(periodo_aquisitivo) != planned_period:
        return (
            "A aquisicao deve usar o periodo aquisitivo previsto na programacao anual: "
            f"{planned_period}."
        )

    return ""


def validate_vacation_request(
    matricula: str,
    data_inicio: str,
    periodo_aquisitivo: str,
    dias: int,
    requests: list[dict[str, Any]],
    employee: dict[str, Any],
    control_entry: dict[str, Any] | None = None,
    request_id: int | None = None,
) -> None:
    start_date = parse_date(data_inicio)
    if not start_date:
        raise HTTPException(status_code=422, detail="Data de inicio invalida.")
    end_date = parse_date(calculate_end_date(data_inicio, dias))
    if not end_date:
        raise HTTPException(status_code=422, detail="Nao foi possivel calcular o periodo informado.")

    if not is_allowed_fraction_days(dias):
        raise HTTPException(
            status_code=422,
            detail="Escolha apenas uma fracao valida de ferias: 10, 15, 20 ou 30 dias.",
        )

    available_periods = get_available_acquisition_periods_for_reference(
        employee,
        requests,
        start_date.date(),
        control_entry,
        request_id,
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

    programming_block_reason = get_programming_request_block_reason(
        employee,
        start_date,
        periodo_aquisitivo,
    )
    if programming_block_reason:
        raise HTTPException(status_code=422, detail=programming_block_reason)

    if periodo_aquisitivo not in available_periods:
        raise HTTPException(
            status_code=422,
            detail="Somente o periodo aquisitivo mais antigo com saldo pode ser solicitado.",
        )

    remaining_balance = get_remaining_balance_for_period(
        employee,
        requests,
        periodo_aquisitivo,
        control_entry,
        request_id,
    )
    if dias > remaining_balance:
        raise HTTPException(
            status_code=422,
            detail=(
                f"Saldo insuficiente para este periodo aquisitivo. "
                f"Saldo disponivel: {remaining_balance} dia(s)."
            ),
        )

    for request in requests:
        if request["matricula"] != matricula or request.get("id") == request_id:
            continue
        if request["status"] not in {"aprovado", "finalizado"}:
            continue

        existing_start = parse_date(request.get("startDate"))
        existing_end = parse_date(request.get("endDate"))
        if not existing_start or not existing_end:
            continue

        if start_date.date() <= existing_end.date() and end_date.date() >= existing_start.date():
            raise HTTPException(
                status_code=422,
                detail="Ja existe outro periodo de ferias aprovado que conflita com as datas informadas.",
            )


async def store_vacation_attachment(
    arquivo: UploadFile,
    employee: dict[str, Any],
    category: str,
    start_date: str,
    prefix: str,
    invalid_message: str,
) -> str:
    original_name = arquivo.filename or ""
    extension = os.path.splitext(original_name)[1].lower()
    if extension not in {".pdf", ".png", ".jpg", ".jpeg"}:
        raise HTTPException(status_code=422, detail=invalid_message)

    file_bytes = await arquivo.read()
    if not file_bytes:
        raise HTTPException(status_code=422, detail="O arquivo enviado esta vazio.")

    relative_path = build_vacation_attachment_relative_path(
        normalize_text(employee.get("management")) or "Sem gerencia",
        normalize_text(employee.get("name")) or "funcionario",
        category,
        start_date,
        extension,
        prefix,
    )
    save_path = os.path.join(get_vacation_attachments_dir(), relative_path)
    os.makedirs(os.path.dirname(save_path), exist_ok=True)

    with open(save_path, "wb") as file:
        file.write(file_bytes)

    return relative_path


# ---------------------------------------------------------------------------
# Resumo administrativo usado na tela de cadastro/usuarios
# ---------------------------------------------------------------------------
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
                "management": employee.get("management", "Sem gerencia"),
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
    original_order = pd.Series(range(len(employees_df)), index=employees_df.index)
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
    employees_df["_original_order"] = original_order.reindex(employees_df.index).fillna(len(employees_df)).astype(int)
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

    normalized_registrations = get_employee_registration_series(employees_df)
    mask = normalized_registrations.eq(matricula)

    if mask.any():
        row_index = employees_df[mask].index[0]
        for column, value in row.items():
            employees_df.loc[row_index, column] = value
        duplicate_indexes = employees_df[mask].index[1:]
        if len(duplicate_indexes) > 0:
            employees_df = employees_df.drop(index=duplicate_indexes)
        return (
            employees_df.sort_values("_original_order", kind="stable")
            .drop(columns=["_original_order"])
            .reset_index(drop=True)
        )

    row["_original_order"] = len(employees_df)
    return pd.concat([employees_df, pd.DataFrame([row])], ignore_index=True).sort_values(
        "_original_order",
        kind="stable",
    ).drop(columns=["_original_order"]).reset_index(drop=True)


def append_notification(
    notifications_df: pd.DataFrame,
    matricula_destino: str,
    titulo: str,
    mensagem: str,
    tipo: str,
) -> pd.DataFrame:
    notifications_df = ensure_dataframe_columns(notifications_df, NOTIFICATION_COLUMNS)
    notification = {
        "matricula_destino": matricula_destino,
        "titulo": titulo,
        "mensagem": mensagem,
        "tipo": tipo,
        "criada_em": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "lida_em": "",
    }
    return pd.concat([notifications_df, pd.DataFrame([notification])], ignore_index=True)


def append_notification_if_missing(
    notifications_df: pd.DataFrame,
    matricula_destino: str,
    titulo: str,
    mensagem: str,
    tipo: str,
) -> pd.DataFrame:
    notifications_df = ensure_dataframe_columns(notifications_df, NOTIFICATION_COLUMNS)
    normalized = normalize_registration(matricula_destino)
    exists = notifications_df[
        notifications_df["matricula_destino"].apply(normalize_registration).eq(normalized)
        & notifications_df["tipo"].apply(normalize_text).eq(tipo)
    ]
    if not exists.empty:
        return notifications_df
    return append_notification(notifications_df, normalized, titulo, mensagem, tipo)


# ---------------------------------------------------------------------------
# Notificacoes operacionais e alertas automaticos
# ---------------------------------------------------------------------------
def build_notification_records(notifications_df: pd.DataFrame, matricula: str) -> list[dict[str, Any]]:
    notifications_df = ensure_dataframe_columns(notifications_df, NOTIFICATION_COLUMNS)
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


def get_active_users_by_role(role_key: str) -> list[dict[str, Any]]:
    store = ensure_admin_store()
    normalized_role = normalize_text(role_key)
    return [
        user
        for user in store["users"]
        if normalize_text(user.get("role_key")) == normalized_role and bool(user.get("ativo", True))
    ]


def user_has_role(matricula: str, role_key: str) -> bool:
    normalized = normalize_registration(matricula)
    return any(user["matricula"] == normalized for user in get_active_users_by_role(role_key))


def get_employee_expiring_periods(
    employee: dict[str, Any],
    requests: list[dict[str, Any]],
    control_entry: dict[str, Any] | None,
    reference_date: date,
) -> list[dict[str, Any]]:
    periods = get_acquisition_periods_with_expiry(employee.get("admissionDate"), reference_date)
    expiring: list[dict[str, Any]] = []

    for period in periods:
        remaining_balance = get_remaining_balance_for_period(
            employee,
            requests,
            period["label"],
            control_entry,
        )
        if remaining_balance <= 0:
            continue

        days_until_expiry = (period["expiryDate"] - reference_date).days
        if 0 <= days_until_expiry <= 60:
            expiring.append(
                {
                    **period,
                    "remainingBalance": remaining_balance,
                    "daysUntilExpiry": days_until_expiry,
                }
            )

    return expiring


def sync_pre_vacation_notifications(workbook: dict[str, pd.DataFrame]) -> bool:
    employee_map = build_employee_map(workbook[SHEET_EMPLOYEES])
    requests = build_request_records(workbook[SHEET_REQUESTS], employee_map)
    programming_map = build_programming_map(workbook[SHEET_PROGRAMMING])
    control_map = build_control_map(workbook[SHEET_CONTROL])
    notifications_df = workbook[SHEET_NOTIFICATIONS]
    today = datetime.now().date()
    changed = False

    approved_by_employee: dict[str, dict[str, Any]] = {}
    for request in sorted(requests, key=lambda item: item.get("startDate") or ""):
        if request["status"] not in {"aprovado", "finalizado"}:
            continue

        start = parse_date(request.get("startDate"))
        if not start:
            continue

        days_until_start = (start.date() - today).days
        if days_until_start < 0 or days_until_start > 20:
            continue

        current = approved_by_employee.get(request["matricula"])
        if current is None or (request.get("startDate") or "") < (current.get("startDate") or ""):
            approved_by_employee[request["matricula"]] = request

    for matricula, employee in employee_map.items():
        reference_request = approved_by_employee.get(matricula)
        if reference_request:
            start_date = reference_request["startDate"]
            tipo = f"aviso_gozo:aprovado:{matricula}:{start_date}"
            message = (
                f"Seu aviso de ferias inicia em {format_date_display(parse_date(start_date))}. "
                "Faltam 20 dias ou menos para o gozo. Gere o aviso e anexe-o a aquisicao quando necessario."
            )
            updated = append_notification_if_missing(
                notifications_df,
                matricula,
                "Aviso de gozo de ferias",
                message,
                tipo,
            )
            if len(updated) != len(notifications_df):
                notifications_df = updated
                changed = True
            continue

        planned = programming_map.get(matricula)
        if not planned:
            continue

        gozo_reference = planned.get("gozoStartDate") or planned.get("startDate")
        start = parse_date(gozo_reference)
        if not start:
            continue

        days_until_start = (start.date() - today).days
        if days_until_start < 0 or days_until_start > 20:
            continue

        tipo = f"aviso_gozo:programacao:{matricula}:{gozo_reference}"
        message = (
            f"Sua programacao anual indica ferias a partir de {format_date_display(start)}. "
            "Se houver alteracao em relacao ao programado, abra a edicao com requerimento e assinatura da gerencia."
        )
        updated = append_notification_if_missing(
            notifications_df,
            matricula,
            "Aviso de ferias programadas",
            message,
            tipo,
        )
        if len(updated) != len(notifications_df):
            notifications_df = updated
            changed = True

        reference_request = approved_by_employee.get(matricula)
        if reference_request and reference_request.get("startDate") != gozo_reference:
            tipo = f"divergencia_programacao:{matricula}:{gozo_reference}:{reference_request['startDate']}"
            message = (
                f"A programacao anual previa {format_date_display(start)}, mas o gozo aprovado esta em "
                f"{format_date_display(parse_date(reference_request['startDate']))}. "
                "Mantenha o requerimento da alteracao anexado para auditoria."
            )
            updated = append_notification_if_missing(
                notifications_df,
                matricula,
                "Divergencia entre programacao e gozo",
                message,
                tipo,
            )
            if len(updated) != len(notifications_df):
                notifications_df = updated
                changed = True

    for matricula, employee in employee_map.items():
        expiring_periods = get_employee_expiring_periods(
            employee,
            requests,
            control_map.get(matricula),
            today,
        )
        for period in expiring_periods:
            tipo = f"vencimento_periodo:{matricula}:{period['label']}:{period['expiryDate']}"
            message = (
                f"O periodo aquisitivo {period['label']} vence em "
                f"{format_date_display(datetime.combine(period['expiryDate'], datetime.min.time()))}. "
                f"Saldo atual: {period['remainingBalance']} dia(s)."
            )
            updated = append_notification_if_missing(
                notifications_df,
                matricula,
                "Periodo aquisitivo proximo do vencimento",
                message,
                tipo,
            )
            if len(updated) != len(notifications_df):
                notifications_df = updated
                changed = True

    if changed:
        workbook[SHEET_NOTIFICATIONS] = notifications_df

    return changed


if os.path.isdir(FRONTEND_ASSETS_DIR):
    app.mount("/assets", StaticFiles(directory=FRONTEND_ASSETS_DIR), name="assets")


# ---------------------------------------------------------------------------
# Integracao com o frontend SPA e rotas publicas principais
# ---------------------------------------------------------------------------
@app.middleware("http")
async def serve_frontend_for_html_requests(request: Request, call_next):
    path = request.url.path
    accepts_html = "text/html" in request.headers.get("accept", "")
    is_backend_file_route = any(path.endswith(suffix) for suffix in FRONTEND_FILE_ROUTE_SUFFIXES)

    if accepts_html and not is_backend_file_route and not path.startswith(HTML_ROUTE_EXCLUSIONS):
        if FRONTEND_DEV_URL:
            query_suffix = f"?{request.url.query}" if request.url.query else ""
            return RedirectResponse(f"{FRONTEND_DEV_URL}{path}{query_suffix}", status_code=307)

        index_path = get_frontend_path("index.html")
        if os.path.isfile(index_path):
            return FileResponse(index_path)

    return await call_next(request)


@app.get("/painel-ferias")
@app.get("/api/painel-ferias")
def get_dashboard(viewer_matricula: str | None = None) -> dict[str, Any]:
    workbook = load_workbook()
    if sync_pre_vacation_notifications(workbook):
        write_loaded_workbook(workbook)
    return scope_dashboard_data_for_viewer(build_dashboard_data(), viewer_matricula)


@app.get("/funcionarios")
@app.get("/api/funcionarios")
def get_funcionarios(viewer_matricula: str | None = None) -> list[dict[str, Any]]:
    return scope_dashboard_data_for_viewer(build_dashboard_data(), viewer_matricula)["employees"]


@app.get("/funcionarios/{matricula}/periodos-disponiveis")
@app.get("/api/funcionarios/{matricula}/periodos-disponiveis")
def get_periodos_disponiveis(
    matricula: str,
    data_inicio: str,
    viewer_matricula: str | None = None,
) -> dict[str, Any]:
    workbook = load_workbook()
    employee_map = build_employee_map(workbook[SHEET_EMPLOYEES])
    requests = build_request_records(workbook[SHEET_REQUESTS], employee_map)
    control_map = build_control_map(workbook[SHEET_CONTROL])
    programming_map = build_programming_map(workbook[SHEET_PROGRAMMING])
    normalized = normalize_registration(matricula)
    employee = employee_map.get(normalized)
    if not employee:
        raise HTTPException(status_code=404, detail="Funcionario nao encontrado")
    employee["plannedVacation"] = programming_map.get(normalized)
    validate_manager_scope(viewer_matricula, employee.get("management", ""))

    reference = parse_date(data_inicio)
    if not reference:
        raise HTTPException(status_code=422, detail="Data de inicio invalida.")

    open_periods = get_open_acquisition_periods_for_reference(
        employee,
        requests,
        reference.date(),
        control_map.get(normalized),
    )
    periods = open_periods[:1]
    programming_block_reason = ""
    if periods:
        planned_period = normalize_text((employee.get("plannedVacation") or {}).get("acquisitionPeriod"))
        if planned_period and planned_period not in periods:
            programming_block_reason = (
                "Somente o periodo aquisitivo mais antigo com saldo pode ser solicitado: "
                f"{periods[0]}. A programacao anual indica {planned_period}."
            )
        else:
            programming_block_reason = get_programming_request_block_reason(
                employee,
                reference,
                periods[0],
            )
        if programming_block_reason:
            periods = []

    period_balances = {
        period: get_remaining_balance_for_period(
            employee,
            requests,
            period,
            control_map.get(normalized),
        )
        for period in periods
    }
    return {
        "availablePeriods": periods,
        "periodBalances": period_balances,
        "openPeriodsCount": len(open_periods),
        "requiresSignedRequest": not bool(employee.get("plannedVacation")),
        "blockedReason": ""
        if periods
        else programming_block_reason or "Nenhum periodo aquisitivo liberado para a data informada.",
    }


# ---------------------------------------------------------------------------
# Rotas de manutencao de funcionarios
# ---------------------------------------------------------------------------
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

    workbook[SHEET_EMPLOYEES] = employees_df[
        ~get_employee_registration_series(employees_df).eq(normalized)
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
def get_solicitacoes(viewer_matricula: str | None = None) -> list[dict[str, Any]]:
    return scope_dashboard_data_for_viewer(build_dashboard_data(), viewer_matricula)["requests"]


# ---------------------------------------------------------------------------
# Relatorio operacional de periodos aquisitivos em aberto
# ---------------------------------------------------------------------------
@app.get("/relatorios/ferias-em-gozo")
@app.get("/api/relatorios/ferias-em-gozo")
def export_current_vacations_report(
    gerencia: str | None = None,
    status_funcionario: str | None = None,
    viewer_matricula: str | None = None,
) -> StreamingResponse:
    workbook = load_workbook()
    employee_map = build_employee_map(workbook[SHEET_EMPLOYEES])
    control_map = build_control_map(workbook[SHEET_CONTROL])
    requests = build_request_records(workbook[SHEET_REQUESTS], employee_map)
    programming_map = build_programming_map(workbook[SHEET_PROGRAMMING])
    employees = enrich_employees_with_requests(employee_map, control_map, programming_map, requests)
    scoped_dashboard = scope_dashboard_data_for_viewer(
        {
            "employees": employees,
            "requests": requests,
            "managements": sorted({employee["management"] for employee in employees}),
        },
        viewer_matricula,
    )
    employees = scoped_dashboard["employees"]
    scoped_matriculas = {employee["matricula"] for employee in employees}
    requests = [request for request in requests if request["matricula"] in scoped_matriculas]
    selected_management = normalize_text(gerencia)
    selected_employee_status = normalize_text(status_funcionario)

    if selected_management and selected_management.lower() != "todas":
        employees = [
            employee
            for employee in employees
            if normalize_text(employee.get("management")) == selected_management
        ]
    if selected_employee_status and selected_employee_status.lower() != "todos":
        employees = [
            employee
            for employee in employees
            if normalize_text(employee.get("status")) == selected_employee_status
        ]

    today = datetime.now().date()
    request_statuses_that_use_period = {"pendente", "solicitado", "em_validacao", "aprovado", "finalizado"}
    rows: list[dict[str, Any]] = []

    for employee in sorted(employees, key=lambda item: (normalize_text(item.get("management")), normalize_text(item.get("name")))):
        periods = []
        control_entry = control_map.get(employee["matricula"])

        for period in get_acquisition_periods_with_expiry(employee.get("admissionDate"), today):
            if today >= period["expiryDate"]:
                continue

            remaining_balance = get_remaining_balance_for_period(
                employee,
                requests,
                period["label"],
                control_entry,
            )
            if remaining_balance <= 0:
                continue

            has_requested_gozo = any(
                request["matricula"] == employee["matricula"]
                and normalize_text(request.get("acquisitionPeriod")) == period["label"]
                and normalize_text(request.get("status")) in request_statuses_that_use_period
                for request in requests
            )
            periods.append(
                {
                    "period": period,
                    "remainingBalance": remaining_balance,
                    "hasRequestedGozo": has_requested_gozo,
                }
            )

        for item in periods:
            rows.append(
                {
                    "Gerencia": employee["management"],
                    "Nome": employee["name"],
                    "Matricula": employee["matricula"],
                    "Cargo": employee["role"],
                    "Quantidade de periodos em aberto": len(periods),
                    "Periodo aquisitivo": item["period"]["label"],
                    "Data de vencimento": format_date_display(
                        datetime.combine(item["period"]["expiryDate"], datetime.min.time())
                    ),
                    "Gozo solicitado?": "Sim" if item["hasRequestedGozo"] else "Nao",
                    "Saldo do periodo": item["remainingBalance"],
                }
            )

    dataframe = pd.DataFrame(
        rows
        or [
            {
                "Mensagem": "Nenhum periodo aquisitivo em aberto para os filtros informados.",
            }
        ]
    )
    if rows:
        dataframe = dataframe.sort_values(
            by=["Gerencia", "Nome", "Periodo aquisitivo"],
            kind="stable",
        )
    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        dataframe.to_excel(writer, sheet_name="Controle de ferias", index=False)
        if rows and (not selected_management or selected_management.lower() == "todas"):
            for management, group in dataframe.groupby("Gerencia", sort=True):
                sheet_name = sanitize_filename(str(management)).replace("_", " ")[:31] or "Gerencia"
                group.to_excel(writer, sheet_name=sheet_name, index=False)
    output.seek(0)

    management_slug = sanitize_filename(selected_management or "todas_as_gerencias")
    file_name = f"relatorio_controle_ferias_{management_slug}.xlsx"
    return StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{file_name}"'},
    )


# ---------------------------------------------------------------------------
# Rotas principais de aquisicao/registro de ferias
# ---------------------------------------------------------------------------
def save_solicitacao(
    payload: VacationRequestPayload,
    request_form_path: str = "",
) -> dict[str, Any]:
    workbook = load_workbook()
    employee_map = build_employee_map(workbook[SHEET_EMPLOYEES])
    control_map = build_control_map(workbook[SHEET_CONTROL])
    requests = build_request_records(workbook[SHEET_REQUESTS], employee_map)
    employees = {
        employee["matricula"]: employee
        for employee in enrich_employees_with_requests(
            employee_map,
            control_map,
            build_programming_map(workbook[SHEET_PROGRAMMING]),
            requests,
        )
    }

    matricula = normalize_registration(payload.matricula)
    employee = employees.get(matricula)
    if not employee:
        raise HTTPException(status_code=404, detail="Funcionario nao encontrado")
    validate_manager_scope(payload.solicitante_matricula, employee.get("management", ""))

    if not employee.get("plannedVacation") and not request_form_path:
        raise HTTPException(
            status_code=422,
            detail="Para ferias nao planejadas, anexe o requerimento de ferias assinado.",
        )

    validate_vacation_request(
        matricula,
        payload.data_inicio,
        normalize_text(payload.periodo_aquisitivo),
        payload.dias,
        requests,
        employee,
        control_map.get(matricula),
    )

    requests_df = ensure_dataframe_columns(workbook[SHEET_REQUESTS], REQUEST_COLUMNS)
    approvals_df = ensure_dataframe_columns(workbook[SHEET_APPROVALS], APPROVAL_COLUMNS)

    new_row = {
        "matricula": matricula,
        "nome": employee["name"],
        "data_solicitacao": datetime.now().strftime("%Y-%m-%d"),
        "data_inicio": payload.data_inicio,
        "periodo_aquisitivo": normalize_text(payload.periodo_aquisitivo),
        "dias": payload.dias,
        "status": "solicitado",
        "solicitante_matricula": normalize_registration(payload.solicitante_matricula),
        "solicitante_nome": normalize_text(payload.solicitante_nome),
        "observacao": "",
        "requerimento_arquivo": request_form_path,
        "requerimento_em": datetime.now().strftime("%Y-%m-%d %H:%M:%S") if request_form_path else "",
        "formulario_assinado_arquivo": "",
        "formulario_assinado_em": "",
        "gozo_atestado": "",
        "gozo_atestado_em": "",
        "gozo_atestado_por_matricula": "",
        "gozo_atestado_por_nome": "",
        "gozo_atestado_observacao": "",
        "edit_status": "",
        "edit_requested_start_date": "",
        "edit_requested_dias": "",
        "edit_requerimento_arquivo": "",
        "edit_requerimento_em": "",
        "edit_documento_arquivo": "",
        "edit_documento_em": "",
        "edit_observacao": "",
        "edit_revisor_matricula": "",
        "edit_revisor_nome": "",
        "edit_revisado_em": "",
    }

    workbook[SHEET_REQUESTS] = pd.concat([requests_df, pd.DataFrame([new_row])], ignore_index=True)
    workbook[SHEET_CONTROL] = adjust_control_balance(
        workbook[SHEET_CONTROL],
        matricula,
        employee["name"],
        normalize_text(payload.periodo_aquisitivo),
        payload.dias,
    )
    approval_entry = {
        "matricula": matricula,
        "nome": employee["name"],
        "data_inicio": payload.data_inicio,
        "dias": payload.dias,
        "status": "solicitado",
        "observacao": "Ferias registradas e aguardando o aviso de ferias assinado.",
        "solicitante_matricula": normalize_registration(payload.solicitante_matricula),
        "solicitante_nome": normalize_text(payload.solicitante_nome),
        "revisor_matricula": "",
        "revisor_nome": "",
        "data_decisao": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "tipo": "solicitacao",
        "data_inicio_original": "",
        "data_inicio_nova": payload.data_inicio,
        "arquivo": "",
    }
    workbook[SHEET_APPROVALS] = pd.concat([approvals_df, pd.DataFrame([approval_entry])], ignore_index=True)
    write_loaded_workbook(workbook)
    request_id = len(requests_df) + 1
    return {
        "message": "Ferias registradas. Imprima o aviso para assinatura e anexe o aviso assinado para aprovar.",
        "requestId": request_id,
    }


@app.post("/solicitacoes")
@app.post("/api/solicitacoes")
def create_solicitacao(payload: VacationRequestPayload) -> dict[str, Any]:
    return save_solicitacao(payload)


@app.post("/solicitacoes-com-requerimento")
@app.post("/api/solicitacoes-com-requerimento")
async def create_solicitacao_with_requerimento(
    matricula: str = Form(...),
    data_inicio: str = Form(...),
    periodo_aquisitivo: str = Form(...),
    dias: int = Form(...),
    solicitante_matricula: str = Form(""),
    solicitante_nome: str = Form(""),
    arquivo: UploadFile = File(...),
) -> dict[str, Any]:
    workbook = load_workbook()
    employee_map = build_employee_map(workbook[SHEET_EMPLOYEES])
    programming_map = build_programming_map(workbook[SHEET_PROGRAMMING])
    normalized = normalize_registration(matricula)
    employee = employee_map.get(normalized)
    if not employee:
        raise HTTPException(status_code=404, detail="Funcionario nao encontrado")
    employee["plannedVacation"] = programming_map.get(normalized)
    validate_manager_scope(solicitante_matricula, employee.get("management", ""))

    payload = VacationRequestPayload(
        matricula=matricula,
        data_inicio=data_inicio,
        periodo_aquisitivo=periodo_aquisitivo,
        dias=dias,
        solicitante_matricula=solicitante_matricula,
        solicitante_nome=solicitante_nome,
    )
    request_form_path = await store_vacation_attachment(
        arquivo,
        employee,
        "requerimentos",
        data_inicio,
        "requerimento_assinado",
        "Envie o requerimento assinado em PDF, PNG, JPG ou JPEG.",
    )
    return save_solicitacao(payload, request_form_path)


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
    requests_df = ensure_dataframe_columns(workbook[SHEET_REQUESTS], REQUEST_COLUMNS)
    approvals_df = ensure_dataframe_columns(workbook[SHEET_APPROVALS], APPROVAL_COLUMNS)

    row_index = request_id - 1
    if row_index < 0 or row_index >= len(requests_df):
        raise HTTPException(status_code=404, detail="Solicitacao nao encontrada")

    request_row = requests_df.iloc[row_index]
    if normalize_text(request_row.get("status")).lower() in {"aprovado", "finalizado"}:
        raise HTTPException(
            status_code=422,
            detail="Use o fluxo de alteracao de data para ferias ja aprovadas.",
        )

    matricula = normalize_registration(request_row.get("matricula"))
    employee = get_employee_by_registration(matricula)
    employee_map = build_employee_map(workbook[SHEET_EMPLOYEES])
    requests = build_request_records(workbook[SHEET_REQUESTS], employee_map)
    control_map = build_control_map(workbook[SHEET_CONTROL])

    validate_vacation_request(
        matricula,
        payload.data_inicio,
        normalize_text(payload.periodo_aquisitivo),
        payload.dias,
        requests,
        employee,
        control_map.get(matricula),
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


# ---------------------------------------------------------------------------
# Fluxo de edicao de gozo com requerimento e assinatura em duas etapas
# ---------------------------------------------------------------------------
@app.post("/solicitacoes/{request_id}/edicao")
@app.post("/api/solicitacoes/{request_id}/edicao")
def request_vacation_date_change(
    request_id: int, payload: VacationEditPayload
) -> dict[str, str]:
    workbook = load_workbook()
    requests_df = ensure_dataframe_columns(workbook[SHEET_REQUESTS], REQUEST_COLUMNS)
    requests_df = coerce_columns_to_object(
        requests_df,
        [
            "nome",
            "status",
            "edit_status",
            "edit_requested_start_date",
            "edit_requested_dias",
            "edit_requerimento_arquivo",
            "edit_requerimento_em",
            "edit_documento_arquivo",
            "edit_documento_em",
            "edit_observacao",
            "edit_revisor_matricula",
            "edit_revisor_nome",
            "edit_revisado_em",
        ],
    )
    approvals_df = ensure_dataframe_columns(workbook[SHEET_APPROVALS], APPROVAL_COLUMNS)

    row_index = request_id - 1
    if row_index < 0 or row_index >= len(requests_df):
        raise HTTPException(status_code=404, detail="Solicitacao nao encontrada")

    request_row = requests_df.iloc[row_index]
    current_status = normalize_text(request_row.get("status")).lower()
    if current_status != "aprovado":
        raise HTTPException(
            status_code=422,
            detail="Somente ferias aprovadas e futuras podem solicitar alteracao de data.",
        )

    current_start_date = to_iso_date(request_row.get("data_inicio"))
    current_days = parse_int(request_row.get("dias"))
    new_start_date = to_iso_date(payload.data_inicio)
    new_days = parse_int(payload.dias)
    if not new_start_date:
        raise HTTPException(status_code=422, detail="Data de inicio invalida.")
    if not is_allowed_fraction_days(new_days):
        raise HTTPException(
            status_code=422,
            detail="Escolha apenas uma fracao valida de ferias: 10, 15, 20 ou 30 dias.",
        )
    if new_start_date == current_start_date and new_days == current_days:
        raise HTTPException(
            status_code=422,
            detail="Informe uma nova data ou uma nova quantidade de dias diferente da atual.",
        )

    current_edit_status = normalize_text(request_row.get("edit_status")).lower()
    if current_edit_status == "em_validacao":
        raise HTTPException(
            status_code=422,
            detail="Ja existe uma alteracao aguardando validacao para esta solicitacao.",
        )

    matricula = normalize_registration(request_row.get("matricula"))
    employee_map = build_employee_map(workbook[SHEET_EMPLOYEES])
    requests = build_request_records(workbook[SHEET_REQUESTS], employee_map)
    employee = get_employee_by_registration(matricula)
    control_map = build_control_map(workbook[SHEET_CONTROL])

    validate_vacation_request(
        matricula,
        new_start_date,
        normalize_text(request_row.get("periodo_aquisitivo")),
        new_days,
        requests,
        employee,
        control_map.get(matricula),
        request_id=request_id,
    )

    employee_name = normalize_text(request_row.get("nome")) or employee["name"]
    folder_path = os.path.join(
        get_edit_attachments_dir(),
        sanitize_filename(employee_name),
        new_start_date[:7],
    )
    os.makedirs(folder_path, exist_ok=True)

    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    requests_df.loc[row_index, "edit_status"] = "pendente_requerimento"
    requests_df.loc[row_index, "edit_requested_start_date"] = new_start_date
    requests_df.loc[row_index, "edit_requested_dias"] = new_days
    requests_df.loc[row_index, "edit_requerimento_arquivo"] = ""
    requests_df.loc[row_index, "edit_requerimento_em"] = ""
    requests_df.loc[row_index, "edit_documento_arquivo"] = ""
    requests_df.loc[row_index, "edit_documento_em"] = ""
    requests_df.loc[row_index, "edit_observacao"] = (
        "Alteracao registrada. Anexe o requerimento da mudanca para iniciar a etapa de assinatura."
    )
    requests_df.loc[row_index, "edit_revisor_matricula"] = ""
    requests_df.loc[row_index, "edit_revisor_nome"] = ""
    requests_df.loc[row_index, "edit_revisado_em"] = ""

    approval_entry = {
        "matricula": matricula,
        "nome": employee_name,
        "data_inicio": current_start_date,
        "dias": new_days,
        "status": "pendente_requerimento",
        "observacao": (
            f"Alteracao registrada para {new_start_date} com {new_days} dia(s) e aguardando o requerimento inicial."
        ),
        "solicitante_matricula": normalize_registration(request_row.get("solicitante_matricula")),
        "solicitante_nome": normalize_text(request_row.get("solicitante_nome")),
        "revisor_matricula": "",
        "revisor_nome": "",
        "data_decisao": timestamp,
        "tipo": "edicao",
        "data_inicio_original": current_start_date or "",
        "data_inicio_nova": new_start_date,
        "arquivo": "",
    }

    workbook[SHEET_REQUESTS] = requests_df
    workbook[SHEET_APPROVALS] = pd.concat([approvals_df, pd.DataFrame([approval_entry])], ignore_index=True)
    write_loaded_workbook(workbook)
    return {
        "message": (
            "Alteracao registrada. Agora anexe o requerimento da mudanca para seguir com a assinatura da gerencia."
        )
    }


@app.post("/solicitacoes/{request_id}/requerimento-edicao")
@app.post("/api/solicitacoes/{request_id}/requerimento-edicao")
async def upload_edit_request_document(
    request_id: int, arquivo: UploadFile = File(...)
) -> dict[str, str]:
    workbook = load_workbook()
    requests_df = ensure_dataframe_columns(workbook[SHEET_REQUESTS], REQUEST_COLUMNS)
    requests_df = coerce_columns_to_object(
        requests_df,
        [
            "nome",
            "status",
            "edit_status",
            "edit_requested_start_date",
            "edit_requested_dias",
            "edit_requerimento_arquivo",
            "edit_requerimento_em",
            "edit_documento_arquivo",
            "edit_documento_em",
            "edit_observacao",
        ],
    )
    approvals_df = ensure_dataframe_columns(workbook[SHEET_APPROVALS], APPROVAL_COLUMNS)

    row_index = request_id - 1
    if row_index < 0 or row_index >= len(requests_df):
        raise HTTPException(status_code=404, detail="Solicitacao nao encontrada")

    request_row = requests_df.iloc[row_index]
    if normalize_text(request_row.get("status")).lower() != "aprovado":
        raise HTTPException(status_code=422, detail="Somente ferias aprovadas podem anexar requerimento de edicao.")

    requested_start_date = to_iso_date(request_row.get("edit_requested_start_date"))
    requested_days = parse_int(request_row.get("edit_requested_dias"), parse_int(request_row.get("dias")))
    if not requested_start_date:
        raise HTTPException(
            status_code=422,
            detail="Altere a data antes de anexar o requerimento da edicao.",
        )

    employee_name = normalize_text(request_row.get("nome")) or "funcionario"
    employee_map = build_employee_map(workbook[SHEET_EMPLOYEES])
    employee = employee_map.get(normalize_registration(request_row.get("matricula")), {})
    employee["name"] = employee.get("name") or employee_name
    relative_path = await store_vacation_attachment(
        arquivo,
        employee,
        "requerimentos",
        requested_start_date,
        "requerimento_edicao",
        "Envie o requerimento em PDF, PNG, JPG ou JPEG.",
    )

    upload_timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    requests_df.loc[row_index, "edit_requerimento_arquivo"] = relative_path
    requests_df.loc[row_index, "edit_requerimento_em"] = upload_timestamp
    requests_df.loc[row_index, "edit_status"] = "pendente_assinatura"
    requests_df.loc[row_index, "edit_observacao"] = (
        "Requerimento anexado. Agora anexe a versao assinada pela gerencia."
    )

    approval_entry = {
        "matricula": normalize_registration(request_row.get("matricula")),
        "nome": employee_name,
        "data_inicio": to_iso_date(request_row.get("data_inicio")),
        "dias": requested_days,
        "status": "pendente_assinatura",
        "observacao": (
            f"Requerimento anexado para {requested_start_date} com {requested_days} dia(s), aguardando assinatura da gerencia."
        ),
        "solicitante_matricula": normalize_registration(request_row.get("solicitante_matricula")),
        "solicitante_nome": normalize_text(request_row.get("solicitante_nome")),
        "revisor_matricula": "",
        "revisor_nome": "",
        "data_decisao": upload_timestamp,
        "tipo": "edicao",
        "data_inicio_original": to_iso_date(request_row.get("data_inicio")) or "",
        "data_inicio_nova": requested_start_date,
        "arquivo": relative_path,
    }

    workbook[SHEET_REQUESTS] = requests_df
    workbook[SHEET_APPROVALS] = pd.concat([approvals_df, pd.DataFrame([approval_entry])], ignore_index=True)
    write_loaded_workbook(workbook)
    return {"message": "Requerimento anexado com sucesso. Agora envie a versao assinada pela gerencia."}


@app.post("/solicitacoes/{request_id}/documento-edicao")
@app.post("/api/solicitacoes/{request_id}/documento-edicao")
async def upload_edit_document(
    request_id: int, arquivo: UploadFile = File(...)
) -> dict[str, str]:
    workbook = load_workbook()
    requests_df = ensure_dataframe_columns(workbook[SHEET_REQUESTS], REQUEST_COLUMNS)
    requests_df = coerce_columns_to_object(
        requests_df,
        [
            "nome",
            "status",
            "edit_status",
            "edit_requested_start_date",
            "edit_requested_dias",
            "edit_requerimento_arquivo",
            "edit_requerimento_em",
            "edit_documento_arquivo",
            "edit_documento_em",
            "edit_observacao",
        ],
    )
    approvals_df = ensure_dataframe_columns(workbook[SHEET_APPROVALS], APPROVAL_COLUMNS)

    row_index = request_id - 1
    if row_index < 0 or row_index >= len(requests_df):
        raise HTTPException(status_code=404, detail="Solicitacao nao encontrada")

    request_row = requests_df.iloc[row_index]
    if normalize_text(request_row.get("status")).lower() != "aprovado":
        raise HTTPException(status_code=422, detail="Somente ferias aprovadas podem anexar documento de edicao.")

    requested_start_date = to_iso_date(request_row.get("edit_requested_start_date"))
    requested_days = parse_int(request_row.get("edit_requested_dias"), parse_int(request_row.get("dias")))
    edit_request_path = normalize_text(request_row.get("edit_requerimento_arquivo"))
    if not requested_start_date:
        raise HTTPException(
            status_code=422,
            detail="Altere a data antes de anexar o requerimento assinado da edicao.",
        )
    if not edit_request_path:
        raise HTTPException(
            status_code=422,
            detail="Anexe primeiro o requerimento da mudanca antes da versao assinada.",
        )

    employee_name = normalize_text(request_row.get("nome")) or "funcionario"
    employee_map = build_employee_map(workbook[SHEET_EMPLOYEES])
    employee = employee_map.get(normalize_registration(request_row.get("matricula")), {})
    employee["name"] = employee.get("name") or employee_name
    relative_path = await store_vacation_attachment(
        arquivo,
        employee,
        "requerimentos",
        requested_start_date,
        "requerimento_assinado_edicao",
        "Envie o requerimento assinado em PDF, PNG, JPG ou JPEG.",
    )

    upload_timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    requests_df.loc[row_index, "edit_documento_arquivo"] = relative_path
    requests_df.loc[row_index, "edit_documento_em"] = upload_timestamp
    requests_df.loc[row_index, "edit_status"] = "em_validacao"
    requests_df.loc[row_index, "edit_observacao"] = (
        "Requerimento assinado anexado e aguardando validacao da secretaria executiva."
    )

    approval_entry = {
        "matricula": normalize_registration(request_row.get("matricula")),
        "nome": employee_name,
        "data_inicio": to_iso_date(request_row.get("data_inicio")),
        "dias": requested_days,
        "status": "em_validacao",
        "observacao": (
            f"Requerimento assinado anexado para {requested_start_date} com {requested_days} dia(s) e aguardando validacao."
        ),
        "solicitante_matricula": normalize_registration(request_row.get("solicitante_matricula")),
        "solicitante_nome": normalize_text(request_row.get("solicitante_nome")),
        "revisor_matricula": "",
        "revisor_nome": "",
        "data_decisao": upload_timestamp,
        "tipo": "edicao",
        "data_inicio_original": to_iso_date(request_row.get("data_inicio")) or "",
        "data_inicio_nova": requested_start_date,
        "arquivo": relative_path,
    }

    notifications_df = workbook[SHEET_NOTIFICATIONS]
    for user in get_active_users_by_role("secretaria_executiva"):
        notifications_df = append_notification_if_missing(
            notifications_df,
            user["matricula"],
            "Validacao de alteracao de ferias",
            (
                f"{employee_name} anexou o requerimento assinado para alterar a data de gozo. "
                "Valide a edicao na central de aprovacoes."
            ),
            f"validacao_edicao:{request_id}:{requested_start_date}",
        )

    workbook[SHEET_REQUESTS] = requests_df
    workbook[SHEET_APPROVALS] = pd.concat([approvals_df, pd.DataFrame([approval_entry])], ignore_index=True)
    workbook[SHEET_NOTIFICATIONS] = notifications_df
    write_loaded_workbook(workbook)
    return {"message": "Requerimento assinado anexado com sucesso e enviado para validacao da secretaria executiva."}


# ---------------------------------------------------------------------------
# Consulta e validacao final dos requerimentos de alteracao
# ---------------------------------------------------------------------------
@app.get("/solicitacoes/{request_id}/documento-edicao")
@app.get("/api/solicitacoes/{request_id}/documento-edicao")
def get_edit_document(request_id: int) -> FileResponse:
    request = get_request_by_id(request_id)
    stored_request = load_workbook()[SHEET_REQUESTS]
    stored_request = ensure_dataframe_columns(stored_request, REQUEST_COLUMNS)

    row_index = request_id - 1
    if row_index < 0 or row_index >= len(stored_request):
        raise HTTPException(status_code=404, detail="Solicitacao nao encontrada")

    relative_path = normalize_text(stored_request.iloc[row_index].get("edit_documento_arquivo"))
    if not relative_path:
        relative_path = normalize_text(stored_request.iloc[row_index].get("edit_requerimento_arquivo"))
    if not relative_path:
        raise HTTPException(status_code=404, detail="Nenhum requerimento de edicao foi anexado.")

    file_path = resolve_vacation_attachment_path(relative_path, get_edit_attachments_dir())
    if not os.path.isfile(file_path):
        raise HTTPException(status_code=404, detail="Arquivo da edicao nao encontrado.")

    file_name = os.path.basename(relative_path)
    media_type, _ = mimetypes.guess_type(file_name)
    return FileResponse(
        file_path,
        filename=file_name,
        media_type=media_type or "application/octet-stream",
        headers={"Content-Disposition": f'inline; filename="{file_name}"'},
    )


@app.post("/solicitacoes/{request_id}/edicao/status")
@app.post("/api/solicitacoes/{request_id}/edicao/status")
def review_vacation_edit(request_id: int, payload: ApprovalPayload) -> dict[str, str]:
    if payload.status not in {"aprovado", "reprovado"}:
        raise HTTPException(status_code=400, detail="Status invalido")

    if not user_has_role(payload.revisor_matricula or "", "secretaria_executiva"):
        raise HTTPException(
            status_code=403,
            detail="Somente a secretaria executiva pode validar documentos de alteracao.",
        )

    workbook = load_workbook()
    requests_df = ensure_dataframe_columns(workbook[SHEET_REQUESTS], REQUEST_COLUMNS)
    requests_df = coerce_columns_to_object(
        requests_df,
        [
            "nome",
            "status",
            "edit_status",
            "edit_requested_start_date",
            "edit_requested_dias",
            "edit_documento_arquivo",
            "edit_documento_em",
            "edit_observacao",
            "edit_revisor_matricula",
            "edit_revisor_nome",
            "edit_revisado_em",
        ],
    )
    approvals_df = ensure_dataframe_columns(workbook[SHEET_APPROVALS], APPROVAL_COLUMNS)

    row_index = request_id - 1
    if row_index < 0 or row_index >= len(requests_df):
        raise HTTPException(status_code=404, detail="Solicitacao nao encontrada")

    request_row = requests_df.iloc[row_index]
    if normalize_text(request_row.get("edit_status")).lower() != "em_validacao":
        raise HTTPException(
            status_code=422,
            detail="Nao ha documento de alteracao pendente de validacao para esta solicitacao.",
        )

    requested_start_date = to_iso_date(request_row.get("edit_requested_start_date"))
    requested_days = parse_int(request_row.get("edit_requested_dias"), parse_int(request_row.get("dias")))
    if not requested_start_date:
        raise HTTPException(status_code=422, detail="Nenhuma nova data foi registrada para esta edicao.")

    current_start_date = to_iso_date(request_row.get("data_inicio"))
    current_days = parse_int(request_row.get("dias"))
    review_timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    edit_document_path = normalize_text(request_row.get("edit_documento_arquivo"))

    if payload.status == "aprovado":
        requests_df.loc[row_index, "data_inicio"] = requested_start_date
        requests_df.loc[row_index, "dias"] = requested_days
        requests_df.loc[row_index, "edit_status"] = "aprovado"
        if requested_days != current_days:
            workbook[SHEET_CONTROL] = adjust_control_balance(
                workbook[SHEET_CONTROL],
                normalize_registration(request_row.get("matricula")),
                normalize_text(request_row.get("nome")),
                normalize_text(request_row.get("periodo_aquisitivo")),
                requested_days - current_days,
            )
        success_message = "Alteracao de data aprovada com sucesso."
    else:
        requests_df.loc[row_index, "edit_status"] = "reprovado"
        success_message = "Alteracao de data reprovada com sucesso."

    requests_df.loc[row_index, "edit_observacao"] = normalize_text(payload.observacao)
    requests_df.loc[row_index, "edit_revisor_matricula"] = normalize_registration(payload.revisor_matricula)
    requests_df.loc[row_index, "edit_revisor_nome"] = normalize_text(payload.revisor_nome)
    requests_df.loc[row_index, "edit_revisado_em"] = review_timestamp
    requests_df.loc[row_index, "edit_requested_start_date"] = ""
    requests_df.loc[row_index, "edit_requested_dias"] = ""

    approval_entry = {
        "matricula": normalize_registration(request_row.get("matricula")),
        "nome": normalize_text(request_row.get("nome")),
        "data_inicio": current_start_date,
        "dias": requested_days,
        "status": payload.status,
        "observacao": normalize_text(payload.observacao),
        "solicitante_matricula": normalize_registration(request_row.get("solicitante_matricula")),
        "solicitante_nome": normalize_text(request_row.get("solicitante_nome")),
        "revisor_matricula": normalize_registration(payload.revisor_matricula),
        "revisor_nome": normalize_text(payload.revisor_nome),
        "data_decisao": review_timestamp,
        "tipo": "edicao",
        "data_inicio_original": current_start_date or "",
        "data_inicio_nova": requested_start_date,
        "arquivo": edit_document_path,
    }

    notifications_df = workbook[SHEET_NOTIFICATIONS]
    notify_matricula = normalize_registration(request_row.get("solicitante_matricula")) or normalize_registration(
        request_row.get("matricula")
    )
    notifications_df = append_notification(
        notifications_df,
        notify_matricula,
        "Resultado da alteracao de ferias",
        (
            f"A alteracao de data de {normalize_text(request_row.get('nome'))} foi {payload.status}. "
            f"Observacao: {normalize_text(payload.observacao) or 'Nao informada'}."
        ),
        f"resultado_edicao:{request_id}:{review_timestamp}",
    )

    workbook[SHEET_REQUESTS] = requests_df
    workbook[SHEET_APPROVALS] = pd.concat([approvals_df, pd.DataFrame([approval_entry])], ignore_index=True)
    workbook[SHEET_NOTIFICATIONS] = notifications_df
    write_loaded_workbook(workbook)
    return {"message": success_message}


@app.post("/solicitacoes/{request_id}/atesto")
@app.post("/api/solicitacoes/{request_id}/atesto")
def attest_vacation_use(request_id: int, payload: VacationAttestationPayload) -> dict[str, str]:
    workbook = load_workbook()
    requests_df = ensure_dataframe_columns(workbook[SHEET_REQUESTS], REQUEST_COLUMNS)
    requests_df = coerce_columns_to_object(
        requests_df,
        [
            "status",
            "observacao",
            "gozo_atestado",
            "gozo_atestado_em",
            "gozo_atestado_por_matricula",
            "gozo_atestado_por_nome",
            "gozo_atestado_observacao",
        ],
    )
    approvals_df = ensure_dataframe_columns(workbook[SHEET_APPROVALS], APPROVAL_COLUMNS)

    row_index = request_id - 1
    if row_index < 0 or row_index >= len(requests_df):
        raise HTTPException(status_code=404, detail="Solicitacao nao encontrada")

    request_row = requests_df.iloc[row_index]
    current_status = normalize_text(request_row.get("status")).lower()
    if current_status not in {"aprovado", "finalizado"}:
        raise HTTPException(
            status_code=422,
            detail="Somente ferias aprovadas podem receber atesto de gozo.",
        )

    start_date = parse_date(request_row.get("data_inicio"))
    if start_date and start_date.date() > datetime.now().date():
        raise HTTPException(
            status_code=422,
            detail="O atesto de gozo fica disponivel a partir da data de inicio das ferias.",
        )

    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    matricula = normalize_registration(request_row.get("matricula"))
    employee_name = normalize_text(request_row.get("nome")) or normalize_text(request_row.get("nome_"))
    observation = normalize_text(payload.observacao)

    if payload.entrou_em_ferias:
        next_status = "finalizado"
        attestation_value = "sim"
        approval_observation = observation or "Atestado que o servidor entrou em ferias."
        success_message = "Gozo de ferias atestado com sucesso."
    else:
        next_status = "nao_gozado"
        attestation_value = "nao"
        approval_observation = observation or "Atestado que o servidor nao entrou em ferias."
        workbook[SHEET_CONTROL] = adjust_control_balance(
            workbook[SHEET_CONTROL],
            matricula,
            employee_name,
            normalize_text(request_row.get("periodo_aquisitivo")),
            -parse_int(request_row.get("dias")),
        )
        success_message = "Ferias marcadas como nao gozadas e saldo devolvido."

    requests_df.loc[row_index, "status"] = next_status
    requests_df.loc[row_index, "observacao"] = approval_observation
    requests_df.loc[row_index, "gozo_atestado"] = attestation_value
    requests_df.loc[row_index, "gozo_atestado_em"] = timestamp
    requests_df.loc[row_index, "gozo_atestado_por_matricula"] = normalize_registration(payload.revisor_matricula)
    requests_df.loc[row_index, "gozo_atestado_por_nome"] = normalize_text(payload.revisor_nome)
    requests_df.loc[row_index, "gozo_atestado_observacao"] = approval_observation

    approval_entry = {
        "matricula": matricula,
        "nome": employee_name,
        "data_inicio": to_iso_date(request_row.get("data_inicio")),
        "dias": parse_int(request_row.get("dias")),
        "status": next_status,
        "observacao": approval_observation,
        "solicitante_matricula": normalize_registration(request_row.get("solicitante_matricula")),
        "solicitante_nome": normalize_text(request_row.get("solicitante_nome")),
        "revisor_matricula": normalize_registration(payload.revisor_matricula),
        "revisor_nome": normalize_text(payload.revisor_nome),
        "data_decisao": timestamp,
        "tipo": "atesto",
        "data_inicio_original": to_iso_date(request_row.get("data_inicio")) or "",
        "data_inicio_nova": "",
        "arquivo": "",
    }

    workbook[SHEET_REQUESTS] = requests_df
    workbook[SHEET_APPROVALS] = pd.concat([approvals_df, pd.DataFrame([approval_entry])], ignore_index=True)
    write_loaded_workbook(workbook)
    return {"message": success_message}


# ---------------------------------------------------------------------------
# Exclusao manual de ferias e rotinas legadas de formulario assinado
# ---------------------------------------------------------------------------
@app.delete("/solicitacoes/{request_id}")
@app.delete("/api/solicitacoes/{request_id}")
def delete_solicitacao(request_id: int) -> dict[str, str]:
    workbook = load_workbook()
    requests_df = ensure_dataframe_columns(workbook[SHEET_REQUESTS], REQUEST_COLUMNS)
    approvals_df = ensure_dataframe_columns(workbook[SHEET_APPROVALS], APPROVAL_COLUMNS)

    row_index = request_id - 1
    if row_index < 0 or row_index >= len(requests_df):
        raise HTTPException(status_code=404, detail="Solicitacao nao encontrada")

    request_row = requests_df.iloc[row_index]
    current_status = normalize_text(request_row.get("status")).lower()
    if current_status == "finalizado":
        raise HTTPException(status_code=422, detail="Nao e possivel excluir ferias ja finalizadas.")

    if current_status in {"solicitado", "aprovado"}:
        workbook[SHEET_CONTROL] = adjust_control_balance(
            workbook[SHEET_CONTROL],
            normalize_registration(request_row.get("matricula")),
            normalize_text(request_row.get("nome")),
            normalize_text(request_row.get("periodo_aquisitivo")),
            -parse_int(request_row.get("dias")),
        )

    approval_entry = {
        "matricula": normalize_registration(request_row.get("matricula")),
        "nome": normalize_text(request_row.get("nome")),
        "data_inicio": to_iso_date(request_row.get("data_inicio")),
        "dias": parse_int(request_row.get("dias")),
        "status": "excluido",
        "observacao": "Ferias excluidas manualmente.",
        "solicitante_matricula": normalize_registration(request_row.get("solicitante_matricula")),
        "solicitante_nome": normalize_text(request_row.get("solicitante_nome")),
        "revisor_matricula": "",
        "revisor_nome": "",
        "data_decisao": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "tipo": "solicitacao",
        "data_inicio_original": to_iso_date(request_row.get("data_inicio")) or "",
        "data_inicio_nova": "",
        "arquivo": "",
    }

    workbook[SHEET_REQUESTS] = requests_df.drop(index=row_index).reset_index(drop=True)
    workbook[SHEET_APPROVALS] = pd.concat([approvals_df, pd.DataFrame([approval_entry])], ignore_index=True)
    write_loaded_workbook(workbook)
    return {"message": "Ferias excluidas com sucesso."}


@app.post("/solicitacoes/{request_id}/formulario-assinado")
@app.post("/api/solicitacoes/{request_id}/formulario-assinado")
async def upload_formulario_assinado(
    request_id: int, arquivo: UploadFile = File(...)
) -> dict[str, str]:
    workbook = load_workbook()
    requests_df = ensure_dataframe_columns(workbook[SHEET_REQUESTS], REQUEST_COLUMNS)
    requests_df = coerce_columns_to_object(
        requests_df,
        ["status", "observacao", "formulario_assinado_arquivo", "formulario_assinado_em", "nome"],
    )
    approvals_df = ensure_dataframe_columns(workbook[SHEET_APPROVALS], APPROVAL_COLUMNS)

    row_index = request_id - 1
    if row_index < 0 or row_index >= len(requests_df):
        raise HTTPException(status_code=404, detail="Solicitacao nao encontrada")

    request_row = requests_df.iloc[row_index]
    current_status = normalize_text(request_row.get("status")).lower() or "pendente"
    if current_status not in {"solicitado", "aprovado", "finalizado"}:
        raise HTTPException(
            status_code=422,
            detail="O aviso assinado so pode ser anexado em ferias aguardando assinatura, aprovadas ou finalizadas.",
        )

    employee_name = normalize_text(request_row.get("nome")) or "funcionario"
    start_date = to_iso_date(request_row.get("data_inicio")) or datetime.now().strftime("%Y-%m-%d")
    employee_map = build_employee_map(workbook[SHEET_EMPLOYEES])
    employee = employee_map.get(normalize_registration(request_row.get("matricula")), {})
    employee["name"] = employee.get("name") or employee_name
    saved_name = await store_vacation_attachment(
        arquivo,
        employee,
        "avisos",
        start_date,
        "aviso_assinado",
        "Envie o aviso assinado em PDF, PNG, JPG ou JPEG.",
    )

    upload_timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    requests_df.loc[row_index, "formulario_assinado_arquivo"] = saved_name
    requests_df.loc[row_index, "formulario_assinado_em"] = upload_timestamp
    requests_df.loc[row_index, "status"] = "aprovado" if current_status == "solicitado" else current_status

    approval_entry = {
        "matricula": normalize_registration(request_row.get("matricula")),
        "nome": employee_name,
        "data_inicio": to_iso_date(request_row.get("data_inicio")),
        "dias": parse_int(request_row.get("dias")),
        "status": requests_df.loc[row_index, "status"],
        "observacao": "Aviso de ferias assinado anexado. Ferias aprovadas.",
        "solicitante_matricula": normalize_registration(request_row.get("solicitante_matricula")),
        "solicitante_nome": normalize_text(request_row.get("solicitante_nome")),
        "revisor_matricula": "",
        "revisor_nome": "",
        "data_decisao": upload_timestamp,
        "tipo": "aviso_assinado",
        "data_inicio_original": to_iso_date(request_row.get("data_inicio")) or "",
        "data_inicio_nova": "",
        "arquivo": saved_name,
    }
    workbook[SHEET_REQUESTS] = requests_df
    workbook[SHEET_APPROVALS] = pd.concat([approvals_df, pd.DataFrame([approval_entry])], ignore_index=True)
    write_loaded_workbook(workbook)
    return {"message": "Aviso de ferias assinado anexado e ferias aprovadas com sucesso."}


@app.get("/solicitacoes/{request_id}/formulario-assinado")
@app.get("/api/solicitacoes/{request_id}/formulario-assinado")
def get_formulario_assinado(request_id: int) -> FileResponse:
    stored_request = load_workbook()[SHEET_REQUESTS]
    stored_request = ensure_dataframe_columns(stored_request, REQUEST_COLUMNS)

    row_index = request_id - 1
    if row_index < 0 or row_index >= len(stored_request):
        raise HTTPException(status_code=404, detail="Solicitacao nao encontrada")

    relative_path = normalize_text(stored_request.iloc[row_index].get("formulario_assinado_arquivo"))
    if not relative_path:
        raise HTTPException(status_code=404, detail="Nenhum formulario assinado foi anexado.")

    file_path = resolve_vacation_attachment_path(relative_path, get_signed_forms_dir())
    if not os.path.isfile(file_path):
        raise HTTPException(status_code=404, detail="Arquivo do formulario assinado nao encontrado.")

    file_name = os.path.basename(relative_path)
    media_type, _ = mimetypes.guess_type(file_name)
    return FileResponse(
        file_path,
        filename=file_name,
        media_type=media_type or "application/octet-stream",
        headers={"Content-Disposition": f'inline; filename="{file_name}"'},
    )


@app.get("/solicitacoes/{request_id}/requerimento-assinado")
@app.get("/api/solicitacoes/{request_id}/requerimento-assinado")
def get_requerimento_assinado(request_id: int) -> FileResponse:
    stored_request = load_workbook()[SHEET_REQUESTS]
    stored_request = ensure_dataframe_columns(stored_request, REQUEST_COLUMNS)

    row_index = request_id - 1
    if row_index < 0 or row_index >= len(stored_request):
        raise HTTPException(status_code=404, detail="Solicitacao nao encontrada")

    relative_path = normalize_text(stored_request.iloc[row_index].get("requerimento_arquivo"))
    if not relative_path:
        raise HTTPException(status_code=404, detail="Nenhum requerimento assinado foi anexado.")

    file_path = resolve_vacation_attachment_path(relative_path)
    if not os.path.isfile(file_path):
        raise HTTPException(status_code=404, detail="Arquivo do requerimento assinado nao encontrado.")

    file_name = os.path.basename(relative_path)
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
    if request["status"] not in {"solicitado", "aprovado", "finalizado"}:
        raise HTTPException(status_code=422, detail="Somente ferias registradas podem imprimir o aviso.")

    start_date_for_notice = parse_date(request.get("startDate"))
    if not start_date_for_notice:
        raise HTTPException(status_code=422, detail="Data de inicio do gozo invalida para gerar o aviso.")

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


# ---------------------------------------------------------------------------
# Notificacoes do usuario logado
# ---------------------------------------------------------------------------
@app.get("/notificacoes/{matricula}")
@app.get("/api/notificacoes/{matricula}")
def get_notificacoes(matricula: str) -> list[dict[str, Any]]:
    workbook = load_workbook()
    if sync_pre_vacation_notifications(workbook):
        write_loaded_workbook(workbook)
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


# ---------------------------------------------------------------------------
# Administracao de usuarios e regras de acesso
# ---------------------------------------------------------------------------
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
        "must_change_password": True,
        "password_updated_at": "",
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


# ---------------------------------------------------------------------------
# Autenticacao de acesso ao sistema
# ---------------------------------------------------------------------------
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

        store["users"].append(
            {
                "matricula": matricula,
                "password_hash": hash_password(matricula),
                "role_key": role_key,
                "ativo": True,
                "must_change_password": True,
                "password_updated_at": "",
            }
        )
        write_admin_store(store)

        return {
            "user": build_auth_user_payload(matricula, employee, role, must_change_password=True)
        }

    if not user or not user.get("ativo", True):
        raise HTTPException(status_code=401, detail="Usuario nao encontrado ou inativo.")

    if not verify_password(payload.senha, user.get("password_hash", "")):
        raise HTTPException(status_code=401, detail="Matricula ou senha invalidas.")

    employee = get_employee_by_registration(matricula)
    role = role_map.get(user["role_key"])
    if not role:
        raise HTTPException(status_code=401, detail="Funcao de acesso invalida.")

    return {
        "user": build_auth_user_payload(
            matricula,
            employee,
            role,
            must_change_password=bool(user.get("must_change_password", False)),
        )
    }


@app.post("/auth/change-password")
@app.post("/api/auth/change-password")
def change_password(payload: ChangePasswordPayload) -> dict[str, Any]:
    store = ensure_admin_store()
    role_map = get_role_map(store)
    matricula = normalize_registration(payload.matricula)
    user = next((item for item in store["users"] if item["matricula"] == matricula), None)

    if not user or not user.get("ativo", True):
        raise HTTPException(status_code=401, detail="Usuario nao encontrado ou inativo.")

    if not verify_password(payload.senha_atual, user.get("password_hash", "")):
        raise HTTPException(status_code=401, detail="Senha atual invalida.")

    new_password = normalize_text(payload.nova_senha)
    if len(new_password) < 6:
        raise HTTPException(status_code=422, detail="A nova senha deve ter pelo menos 6 caracteres.")
    if new_password == matricula:
        raise HTTPException(status_code=422, detail="A nova senha nao pode ser igual a matricula.")

    employee = get_employee_by_registration(matricula)
    role = role_map.get(user["role_key"])
    if not role:
        raise HTTPException(status_code=401, detail="Funcao de acesso invalida.")

    user["password_hash"] = hash_password(new_password)
    user["must_change_password"] = False
    user["password_updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    write_admin_store(store)

    return {
        "user": build_auth_user_payload(
            matricula,
            employee,
            role,
            must_change_password=False,
        )
    }


# ---------------------------------------------------------------------------
# Arquivos estaticos auxiliares do frontend
# ---------------------------------------------------------------------------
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
