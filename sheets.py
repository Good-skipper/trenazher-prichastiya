# -*- coding: utf-8 -*-
"""Сохранение и чтение результатов: Google Sheets (основное) или локальный CSV (фолбэк).

На Streamlit Cloud используется Google Sheets через сервисный аккаунт (secrets.toml).
Локально (без настроенных secrets) результаты пишутся в results_local.csv рядом с app.py.
"""

from __future__ import annotations

import csv
import os
from datetime import datetime

import pandas as pd
import streamlit as st

RESULT_COLUMNS = [
    "дата_время", "фамилия_имя", "класс", "режим",
    "блок1_балл", "блок1_макс", "блок2_балл", "блок2_макс",
    "блок3_балл", "блок3_макс", "всего_баллов", "всего_макс",
    "процент", "отметка", "длительность_мин", "ошибки",
]

LOCAL_CSV = os.path.join(os.path.dirname(__file__), "results_local.csv")


def _sheet_url() -> str | None:
    return st.secrets.get("gsheet_url")


def _sheet_name() -> str:
    return st.secrets.get("gsheet_name", "Тренажёр_причастия_результаты")


def _worksheet():
    import gspread
    creds = st.secrets["gcp_service_account"]
    gc = gspread.service_account_from_dict(dict(creds))
    url = _sheet_url()
    sh = gc.open_by_url(url) if url else gc.open(_sheet_name())
    try:
        ws = sh.worksheet("результаты")
    except gspread.WorksheetNotFound:
        ws = sh.add_worksheet(title="результаты", rows=1000, cols=len(RESULT_COLUMNS))
        ws.append_row(RESULT_COLUMNS)
    return ws


def append_result(row: dict) -> tuple[bool, str]:
    """Записать попытку. Возвращает (в_google_sheets, сообщение)."""
    values = [row.get(c, "") for c in RESULT_COLUMNS]
    try:
        ws = _worksheet()
        ws.append_row(values, value_input_option="USER_ENTERED")
        return True, "Результат сохранён в Google-таблицу."
    except Exception as exc:  # noqa: BLE001 — любой сбой → локальный файл
        pd.DataFrame([values], columns=RESULT_COLUMNS).to_csv(
            LOCAL_CSV, mode="a", header=not os.path.exists(LOCAL_CSV),
            index=False, encoding="utf-8-sig",
        )
        detail = str(exc)
        if "secrets" in detail or "Secret" in detail:
            detail = "не настроен доступ к Google Sheets (secrets.toml)"
        return False, f"Google Sheets недоступен ({detail}); результат сохранён локально."


def load_results() -> tuple[pd.DataFrame, str]:
    """Прочитать все попытки. Возвращает (DataFrame, источник)."""
    try:
        ws = _worksheet()
        rows = ws.get_all_values()
        if len(rows) <= 1:
            return pd.DataFrame(columns=RESULT_COLUMNS), "Google-таблица (пуста)"
        df = pd.DataFrame(rows[1:], columns=rows[0])
        for c in ["блок1_балл", "блок2_балл", "блок3_балл", "всего_баллов",
                  "всего_макс", "процент"]:
            df[c] = pd.to_numeric(df[c], errors="coerce")
        return df, "Google-таблица"
    except Exception as exc:  # noqa: BLE001
        if os.path.exists(LOCAL_CSV):
            df = pd.read_csv(LOCAL_CSV, encoding="utf-8-sig")
            for c in ["блок1_балл", "блок2_балл", "блок3_балл", "всего_баллов",
                      "всего_макс", "процент"]:
                df[c] = pd.to_numeric(df[c], errors="coerce")
            return df, f"локальный файл results_local.csv (Google Sheets: {exc})"
        return pd.DataFrame(columns=RESULT_COLUMNS), "нет данных"


def mark(percentage: float) -> str:
    """Перевод процентов в отметку: >=90 → 5, >=70 → 4, >=50 → 3, иначе 2."""
    if percentage >= 90:
        return "5"
    if percentage >= 70:
        return "4"
    if percentage >= 50:
        return "3"
    return "2"
