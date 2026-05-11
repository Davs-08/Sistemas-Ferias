from __future__ import annotations

import os
import shutil
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

import main


BASE_DIR = Path(__file__).resolve().parent
WORKBOOK_PATH = BASE_DIR / main.WORKBOOK_NAME


def read_sheet(sheet_name: str) -> pd.DataFrame:
    if not WORKBOOK_PATH.exists():
        return pd.DataFrame()

    excel = pd.ExcelFile(WORKBOOK_PATH, engine="openpyxl")
    if sheet_name in excel.sheet_names:
        return main.normalize_columns(pd.read_excel(WORKBOOK_PATH, sheet_name=sheet_name, engine="openpyxl"))

    if sheet_name == main.SHEET_CONTROL:
        for legacy_name in (main.LEGACY_SHEET_CONTROL_SHORT, main.LEGACY_SHEET_CONTROL):
            if legacy_name in excel.sheet_names:
                return main.normalize_columns(pd.read_excel(WORKBOOK_PATH, sheet_name=legacy_name, engine="openpyxl"))

    return pd.DataFrame()


def ensure_columns(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    df = main.ensure_dataframe_columns(df, columns)
    return df[columns + [column for column in df.columns if column not in columns]]


def parse_timestamp(value: Any) -> pd.Timestamp:
    parsed = pd.to_datetime(value, errors="coerce")
    return parsed if not pd.isna(parsed) else pd.Timestamp.min


def format_iso(value: Any) -> str:
    parsed = main.parse_date(value)
    return parsed.strftime("%Y-%m-%d") if parsed else ""


def normalize_employee_rows(employees_df: pd.DataFrame) -> pd.DataFrame:
    columns = [
        "matricula",
        "matricula_f",
        "nome",
        "cpf",
        "data_admissao",
        "id_sec",
        "sigla_gerencia",
        "regime",
        "funcao",
        "tipo_cargo",
        "cargo",
    ]
    employees_df = ensure_columns(employees_df, columns)
    employees_df["matricula_f"] = employees_df.apply(
        lambda row: main.normalize_registration(row.get("matricula_f") or row.get("matricula")),
        axis=1,
    )
    employees_df["nome"] = employees_df["nome"].apply(main.normalize_text)
    employees_df["sigla_gerencia"] = employees_df["sigla_gerencia"].apply(main.normalize_text)
    employees_df["funcao"] = employees_df["funcao"].apply(main.normalize_function_role)
    employees_df["tipo_cargo"] = employees_df["tipo_cargo"].where(
        employees_df["tipo_cargo"].apply(main.normalize_text).ne(""),
        employees_df["cargo"],
    )
    employees_df["data_admissao"] = employees_df["data_admissao"].apply(format_iso)
    employees_df = employees_df[employees_df["matricula_f"].ne("")]
    employees_df = employees_df.drop_duplicates(subset=["matricula_f"], keep="last")
    employees_df = employees_df.sort_values(
        by=["sigla_gerencia", "nome"],
        key=lambda column: column.astype(str).str.normalize("NFKD").str.lower(),
        kind="stable",
    ).reset_index(drop=True)
    return employees_df[columns]


def normalize_requests_rows(requests_df: pd.DataFrame) -> pd.DataFrame:
    columns = main.REQUEST_COLUMNS + ["nome_"]
    requests_df = ensure_columns(requests_df, columns)
    if "nome" in requests_df.columns and "nome_" in requests_df.columns:
        requests_df["nome"] = requests_df["nome"].where(
            requests_df["nome"].apply(main.normalize_text).ne(""),
            requests_df["nome_"],
        )
    requests_df["matricula"] = requests_df["matricula"].apply(main.normalize_registration)
    requests_df["data_solicitacao"] = requests_df["data_solicitacao"].apply(format_iso)
    requests_df["data_inicio"] = requests_df["data_inicio"].apply(format_iso)
    requests_df["dias"] = requests_df["dias"].apply(main.parse_int)
    requests_df = requests_df[requests_df["matricula"].ne("")]
    requests_df = requests_df.sort_values(
        by=["data_inicio", "nome"],
        ascending=[False, True],
        kind="stable",
    ).reset_index(drop=True)
    return requests_df[main.REQUEST_COLUMNS]


def normalize_approvals_rows(approvals_df: pd.DataFrame, employee_lookup: dict[str, dict[str, Any]]) -> pd.DataFrame:
    approvals_df = ensure_columns(approvals_df, main.APPROVAL_COLUMNS)
    approvals_df["matricula"] = approvals_df["matricula"].apply(main.normalize_registration)
    approvals_df["nome"] = approvals_df.apply(
        lambda row: main.normalize_text(row.get("nome"))
        or employee_lookup.get(main.normalize_registration(row.get("matricula")), {}).get("name", ""),
        axis=1,
    )
    approvals_df["data_inicio"] = approvals_df["data_inicio"].apply(format_iso)
    approvals_df["dias"] = approvals_df["dias"].apply(main.parse_int)
    approvals_df["_sort_decision"] = approvals_df["data_decisao"].apply(parse_timestamp)
    approvals_df["_sort_start"] = approvals_df["data_inicio"].apply(parse_timestamp)
    approvals_df = approvals_df.sort_values(
        by=["_sort_decision", "_sort_start", "nome"],
        ascending=[False, False, True],
        kind="stable",
    ).drop(columns=["_sort_decision", "_sort_start"])
    return approvals_df[main.APPROVAL_COLUMNS]


def normalize_programming_rows(programming_df: pd.DataFrame, employee_lookup: dict[str, dict[str, Any]]) -> pd.DataFrame:
    columns = [
        "matricula",
        "nome",
        "gerencia",
        "periodo_aquisitivo",
        "periodo_aquisitivo_inicio",
        "periodo_aquisitivo_fim",
        "vencimento",
        "mes_gozo",
    ]
    programming_df = ensure_columns(programming_df, columns)
    programming_df["matricula"] = programming_df["matricula"].apply(main.normalize_registration)
    programming_df["nome"] = programming_df.apply(
        lambda row: main.normalize_text(row.get("nome"))
        or employee_lookup.get(main.normalize_registration(row.get("matricula")), {}).get("name", ""),
        axis=1,
    )
    programming_df["gerencia"] = programming_df.apply(
        lambda row: main.normalize_text(row.get("gerencia"))
        or employee_lookup.get(main.normalize_registration(row.get("matricula")), {}).get("management", ""),
        axis=1,
    )
    programming_df["periodo_aquisitivo_inicio"] = programming_df["periodo_aquisitivo_inicio"].apply(format_iso)
    programming_df["periodo_aquisitivo_fim"] = programming_df["periodo_aquisitivo_fim"].apply(format_iso)

    def build_label(row: pd.Series) -> str:
        existing = main.normalize_text(row.get("periodo_aquisitivo"))
        start = main.parse_date(row.get("periodo_aquisitivo_inicio"))
        return existing or (main.build_acquisition_period_label(start) if start else "")

    def build_expiry(row: pd.Series) -> str:
        end = main.parse_date(row.get("periodo_aquisitivo_fim"))
        return format_iso(main.add_years(end, 2)) if end else format_iso(row.get("vencimento"))

    programming_df["periodo_aquisitivo"] = programming_df.apply(build_label, axis=1)
    programming_df["vencimento"] = programming_df.apply(build_expiry, axis=1)
    programming_df["mes_gozo"] = programming_df["mes_gozo"].apply(format_iso)
    programming_df = programming_df[programming_df["matricula"].ne("")]
    programming_df = programming_df.sort_values(
        by=["gerencia", "nome", "mes_gozo"],
        kind="stable",
    ).reset_index(drop=True)
    return programming_df[columns]


def build_open_periods_sheet(
    employee_map: dict[str, dict[str, Any]],
    requests: list[dict[str, Any]],
    control_map: dict[str, dict[str, Any]],
) -> pd.DataFrame:
    today = date.today()
    rows: list[dict[str, Any]] = []
    use_statuses = {"pendente", "solicitado", "em_validacao", "aprovado", "finalizado"}

    for employee in sorted(employee_map.values(), key=lambda item: (item.get("management", ""), item.get("name", ""))):
        periods = main.get_acquisition_periods_with_expiry(employee.get("admissionDate"), today)
        for period in periods:
            if today >= period["expiryDate"]:
                continue

            remaining_balance = main.get_remaining_balance_for_period(
                employee,
                requests,
                period["label"],
                control_map.get(employee["matricula"]),
            )
            if remaining_balance <= 0:
                continue

            taken_days = max(30 - remaining_balance, 0)
            has_requested_gozo = any(
                request["matricula"] == employee["matricula"]
                and main.normalize_text(request.get("acquisitionPeriod")) == period["label"]
                and main.normalize_text(request.get("status")) in use_statuses
                for request in requests
            )
            days_until_expiry = (period["expiryDate"] - today).days
            if days_until_expiry <= 60:
                status_period = "Vence em ate 60 dias"
            elif has_requested_gozo:
                status_period = "Solicitado"
            else:
                status_period = "Aberto"

            rows.append(
                {
                    "matricula": employee["matricula"],
                    "nome": employee["name"],
                    "gerencia": employee["management"],
                    "periodo_aquisitivo": period["label"],
                    "periodo_inicio": period["startDate"].strftime("%Y-%m-%d"),
                    "periodo_fim": period["endDate"].strftime("%Y-%m-%d"),
                    "data_liberacao": period["releaseDate"].strftime("%Y-%m-%d"),
                    "data_vencimento": period["expiryDate"].strftime("%Y-%m-%d"),
                    "dias_tirados": taken_days,
                    "saldo": remaining_balance,
                    "gozo_solicitado": "Sim" if has_requested_gozo else "Nao",
                    "status_periodo": status_period,
                    "ultima_atualizacao": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                }
            )

    periods_df = pd.DataFrame(rows, columns=main.CONTROL_COLUMNS)
    if not periods_df.empty:
        periods_df = periods_df.sort_values(
            by=["gerencia", "nome", "data_vencimento", "periodo_aquisitivo"],
            kind="stable",
        ).reset_index(drop=True)
    return periods_df


def normalize_notifications_rows(notifications_df: pd.DataFrame) -> pd.DataFrame:
    notifications_df = ensure_columns(notifications_df, main.NOTIFICATION_COLUMNS)
    notifications_df["matricula_destino"] = notifications_df["matricula_destino"].apply(main.normalize_registration)
    notifications_df["_unread"] = notifications_df["lida_em"].apply(lambda value: 0 if main.normalize_text(value) == "" else 1)
    notifications_df["_created"] = notifications_df["criada_em"].apply(parse_timestamp)
    notifications_df = notifications_df.sort_values(
        by=["_unread", "_created", "matricula_destino"],
        ascending=[True, False, True],
        kind="stable",
    ).drop(columns=["_unread", "_created"])
    return notifications_df[main.NOTIFICATION_COLUMNS]


def autosize_and_style(path: Path) -> None:
    workbook = load_workbook(path)
    header_fill = PatternFill("solid", fgColor="1E4999")
    header_font = Font(color="FFFFFF", bold=True)
    for worksheet in workbook.worksheets:
        worksheet.freeze_panes = "A2"
        worksheet.auto_filter.ref = worksheet.dimensions
        for cell in worksheet[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        for column_cells in worksheet.columns:
            max_length = 0
            column_letter = get_column_letter(column_cells[0].column)
            for cell in column_cells:
                value = "" if cell.value is None else str(cell.value)
                max_length = max(max_length, len(value))
                cell.alignment = Alignment(vertical="top", wrap_text=True)
            worksheet.column_dimensions[column_letter].width = min(max(max_length + 2, 12), 42)
        worksheet.row_dimensions[1].height = 30
    workbook.save(path)


def main_entry() -> None:
    backup_path = BASE_DIR / f"ferias_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    shutil.copy2(WORKBOOK_PATH, backup_path)

    employees_df = normalize_employee_rows(read_sheet(main.SHEET_EMPLOYEES))
    employee_map = main.build_employee_map(employees_df)
    requests_df = normalize_requests_rows(read_sheet(main.SHEET_REQUESTS))
    requests = main.build_request_records(requests_df, employee_map)
    control_map = main.build_control_map(read_sheet(main.SHEET_CONTROL))
    open_periods_df = build_open_periods_sheet(employee_map, requests, control_map)
    approvals_df = normalize_approvals_rows(read_sheet(main.SHEET_APPROVALS), employee_map)
    programming_df = normalize_programming_rows(read_sheet(main.SHEET_PROGRAMMING), employee_map)
    notifications_df = normalize_notifications_rows(read_sheet(main.SHEET_NOTIFICATIONS))

    tmp_path = WORKBOOK_PATH.with_suffix(".organizada.tmp.xlsx")
    with pd.ExcelWriter(tmp_path, engine="openpyxl") as writer:
        employees_df.to_excel(writer, sheet_name=main.SHEET_EMPLOYEES, index=False)
        open_periods_df.to_excel(writer, sheet_name=main.SHEET_CONTROL, index=False)
        requests_df.to_excel(writer, sheet_name=main.SHEET_REQUESTS, index=False)
        approvals_df.to_excel(writer, sheet_name=main.SHEET_APPROVALS, index=False)
        programming_df.to_excel(writer, sheet_name=main.SHEET_PROGRAMMING, index=False)
        notifications_df.to_excel(writer, sheet_name=main.SHEET_NOTIFICATIONS, index=False)

    autosize_and_style(tmp_path)
    os.replace(tmp_path, WORKBOOK_PATH)
    print(f"Planilha organizada: {WORKBOOK_PATH}")
    print(f"Backup criado: {backup_path}")
    print(f"Funcionarios: {len(employees_df)}")
    print(f"Periodos em aberto: {len(open_periods_df)}")
    print(f"Aprovacoes: {len(approvals_df)}")
    print(f"Programacao: {len(programming_df)}")
    print(f"Notificacoes: {len(notifications_df)}")


if __name__ == "__main__":
    main_entry()
