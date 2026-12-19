# -*- coding: utf-8 -*-
"""Сохранение и чтение результатов: Google Sheets (основное) или локальный CSV (фолбэк).

На Streamlit Cloud используется Google Sheets через сервисный аккаунт (secrets.toml).
Локально (без настроенных secrets) результаты пишутся в results_local.csv рядом с app.py.
Запись дублируется двумя попытками с паузой (транзиентные сбои); при неудаче строка
остаётся в приложении для ручного «Повторить отправку».
"""

from __future__ import annotations

import os
import time

import pandas as pd
import streamlit as st

RESULT_COLUMNS = [
    "дата_время", "фамилия_имя", "класс", "режим",
    "блок1_балл", "блок1_макс", "блок2_балл", "блок2_макс",
    "блок3_балл", "блок3_макс", "всего_баллов", "всего_макс",
    "процент", "отметка", "длительность_мин", "ошибки",
]

LOCAL_CSV = os.path.join(os.path.dirname(__file__), "results_local.csv")

NUMERIC_COLUMNS = [
    "блок1_балл", "блок2_балл", "блок3_балл", "всего_баллов",
    "всего_макс", "процент",
]


def _sheet_url() -> str | None:
    return st.secrets.get("gsheet_url")


def _sheet_name() -> str:
    return st.secrets.get("gsheet_name", "Тренажёр_причастия_результаты")


def _worksheet():
    """Лист «результаты» с защитой от гонки при первом создании."""
    import gspread
    creds = st.secrets["gcp_service_account"]
    gc = gspread.service_account_from_dict(dict(creds))
    url = _sheet_url()
    sh = gc.open_by_url(url) if url else gc.open(_sheet_name())
    try:
        ws = sh.worksheet("результаты")
    except gspread.WorksheetNotFound:
        try:
            ws = sh.add_worksheet(title="результаты", rows=1000, cols=len(RESULT_COLUMNS))
            ws.append_row(RESULT_COLUMNS)
        except gspread.APIError:
            # лист уже создан параллельным запросом другого ученика
            ws = sh.worksheet("результаты")
    return ws


def _message(exc: Exception) -> str:
    detail = str(exc)
    if "secrets" in detail or "Secret" in detail:
        return "не настроен доступ к Google Sheets (secrets.toml)"
    return detail[:140]


def _ensure_space(ws) -> None:
    """Расширить лист, если до края осталось меньше 100 строк."""
    try:
        used = len(ws.col_values(1))
        if ws.row_count - used < 100:
            ws.add_rows(500)
    except Exception:  # noqa: BLE001 — не мешаем основной записи
        pass


def append_result(row: dict) -> tuple[bool, str]:
    """Записать попытку. Возвращает (в_google_sheets, сообщение)."""
    values = [row.get(c, "") for c in RESULT_COLUMNS]
    last_exc: Exception | None = None
    for _ in range(2):
        try:
            ws = _worksheet()
            _ensure_space(ws)
            ws.append_row(values, value_input_option="USER_ENTERED")
            return True, "Результат сохранён в Google-таблицу."
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
            time.sleep(0.8)
    pd.DataFrame([values], columns=RESULT_COLUMNS).to_csv(
        LOCAL_CSV, mode="a", header=not os.path.exists(LOCAL_CSV),
        index=False, encoding="utf-8-sig",
    )
    return False, (f"Google Sheets недоступен ({_message(last_exc)}). "
                   "Результат временно сохранён локально — нажмите «Повторить отправку».")


def _norm_mark(v) -> str:
    """Отметка → строка «5»/«4»/«3»/«2»/«—» независимо от типа колонки."""
    if v is None or str(v).strip() == "":
        return "—"
    n = pd.to_numeric(v, errors="coerce")
    if pd.notna(n):
        return str(int(n))
    return str(v)


def _tidy(df: pd.DataFrame) -> pd.DataFrame:
    for c in NUMERIC_COLUMNS:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    if "отметка" in df.columns:
        df["отметка"] = df["отметка"].map(_norm_mark)
    return df


def load_results() -> tuple[pd.DataFrame, str]:
    """Прочитать все попытки. Возвращает (DataFrame, источник)."""
    try:
        ws = _worksheet()
        rows = ws.get_all_values()
        try:
            if ws.row_count - len(rows) < 100:
                ws.add_rows(500)
        except Exception:  # noqa: BLE001
            pass
        if len(rows) <= 1:
            return pd.DataFrame(columns=RESULT_COLUMNS), "Google-таблица (пуста)"
        header = [h.strip() for h in rows[0]]
        if header[:len(RESULT_COLUMNS)] != RESULT_COLUMNS:
            return pd.DataFrame(columns=RESULT_COLUMNS), (
                "⚠️ Заголовки листа «результаты» изменились — проверьте таблицу. "
                f"Ожидалось: {', '.join(RESULT_COLUMNS[:4])}, …")
        df = _tidy(pd.DataFrame(rows[1:], columns=header))
        return df, "Google-таблица"
    except Exception as exc:  # noqa: BLE001
        if os.path.exists(LOCAL_CSV):
            try:
                df = _tidy(pd.read_csv(LOCAL_CSV, encoding="utf-8-sig"))
                return df, f"локальный файл results_local.csv (Google Sheets: {_message(exc)})"
            except Exception as exc2:  # noqa: BLE001
                return pd.DataFrame(columns=RESULT_COLUMNS), f"нет данных ({_message(exc2)})"
        return pd.DataFrame(columns=RESULT_COLUMNS), "нет данных"


def mark(percentage: float) -> str:
    """Перевод процентов в отметку: >=90 → 5, >=70 → 4, >=50 → 3, иначе 2."""
    try:
        if percentage is None or pd.isna(percentage):
            return "—"
    except TypeError:
        return "—"
    if percentage >= 90:
        return "5"
    if percentage >= 70:
        return "4"
    if percentage >= 50:
        return "3"
    return "2"
