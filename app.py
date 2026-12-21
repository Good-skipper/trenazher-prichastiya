# -*- coding: utf-8 -*-
"""Тренажёр «Суффиксы -УЩ/-ЮЩ/-АЩ/-ЯЩ в причастиях» (7 класс).

Этапы: теория → регистрация (ФИ + класс) → режим (тренировка/зачёт) → практика
(блок 1: спряжение → блок 2: суффиксы → блок 3: ЕГЭ-стиль) → результат.
Результаты пишутся в Google Sheets (вкладка «результаты» общей таблицы
тренажёров); при сбое — очередь повтора + локальный CSV. Пароль учителя —
раздел статистики.

Специфика тренажёра (в этом файле и bank.py): банк из трёх блоков (выбор
варианта/клеточки вместо текстового ввода), разрез журнала по блокам 1–3,
живая вкладка со старой схемой (ядро само дописывает колонку id_попытки).
Общий код всех тренажёров — в core.py (ядро; версия видна в разделе учителя).
"""

from __future__ import annotations

import streamlit as st

import bank
import core

CFG = {
    # интерфейс
    "page_title": "Тренажёр: суффиксы причастий (7 класс)",
    "page_icon": "✏️",
    "header": "✏️ Тренажёр: суффиксы причастий",
    "subheader": "**-УЩ- / -ЮЩ- / -АЩ- / -ЯЩ- · 7 класс**",
    "intro_md": "Дальше: регистрация → практика по спряжению → практика по суффиксам → зачёт.",
    "sidebar_md": "### Тренажёр\n**Суффиксы причастий** (-УЩ/-ЮЩ/-АЩ/-ЯЩ) · 7 класс",
    "grade_example": "7а",
    # попытка
    "quiz_size": bank.QUIZ_SIZE,
    "quiz_time_min": bank.QUIZ_TIME_MIN,
    "answer_placeholder": None,
    "answer_max_chars": None,
    "empty_answer_msg": "Выбери вариант.",
    # журнал
    "worksheet_default": bank.WORKSHEET_DEFAULT,
    "use_worksheet_secret": False,
    "csv_filename": bank.CSV_NAME,
    "columns": bank.JOURNAL_COLUMNS,
    "numeric_columns": bank.JOURNAL_NUMERIC,
    "legacy_header": bank.LEGACY_HEADER,   # автомиграция: дописать id_попытки
    # контент и колбэки
    "theory_md": bank.THEORY_MARKDOWN,
    "build_quiz": bank.build_quiz_for,
}

st.set_page_config(page_title=CFG["page_title"], page_icon=CFG["page_icon"],
                   layout="centered")
core.init_state()
core.validate_bank_guard()


# ------------------------------------------------------------------ колбэки журнала
def _unanswered_entry(q: dict) -> dict:
    if q["type"] == "b3":
        return {
            "type": "b3",
            "prompt": "не отвечено (ряды: " + ", ".join(map(str, q["data"]["answer"])) + ")",
            "given": "—",
            "right": ", ".join(map(str, q["data"]["answer"])), "ok": False,
        }
    if q["type"] == "b1":
        return {"type": "b1", "prompt": q["data"]["word"], "given": "—",
                "right": q["data"]["conj"], "ok": False}
    return {"type": "b2", "prompt": q["data"]["prompt"], "given": "—",
            "right": q["data"]["letter"], "ok": False}


def _mistakes_line(a: dict) -> str:
    return f"{a['prompt']}: дано «{a['given']}», верно «{a['right']}»"


def _stat_columns(answers: list[dict]) -> dict:
    # разрез по блокам попытки
    out = {}
    for t, col_s, col_m in (("b1", "блок1_балл", "блок1_макс"),
                            ("b2", "блок2_балл", "блок2_макс"),
                            ("b3", "блок3_балл", "блок3_макс")):
        part = [a for a in answers if a["type"] == t]
        out[col_s] = sum(1 for a in part if a["ok"])
        out[col_m] = len(part)
    return out


def _weak_caption(answers: list[dict]) -> str | None:
    return None   # у тренажёра нет тематического разреза — только блоки


def _mistakes_lines(wrong: list[dict]) -> list[str]:
    return [f"- **{a['prompt']}** — дано «{a['given']}», верно «{a['right']}»"
            for a in wrong]


def finish() -> None:
    core.finish_attempt(CFG, unanswered_entry=_unanswered_entry,
                        mistakes_line=_mistakes_line, stat_columns=_stat_columns)


# ------------------------------------------------------------------ экран вопроса
def _render_ask(q: dict) -> None:
    kind = q["type"]
    data = q["data"]

    if kind == "b1":
        st.subheader("1️⃣ Определи спряжение глагола")
        st.markdown(f"## {data['word']}")
        choice = st.radio(
            "Спряжение", ["I спряжение", "II спряжение"],
            label_visibility="collapsed", index=None,
        )
        if st.button("Ответить", type="primary", use_container_width=True):
            if choice is None:
                st.error("Выбери вариант.")
            else:
                _record(q, choice.split()[0])

    elif kind == "b2":
        st.subheader("2️⃣ Вставь суффикс причастия")
        st.markdown(f"## {data['prompt']}")
        choice = st.radio(
            "Пропущенная буква", ["У", "Ю", "А", "Я"],
            label_visibility="collapsed", index=None, horizontal=True,
        )
        if st.button("Ответить", type="primary", use_container_width=True):
            if choice is None:
                st.error("Выбери букву.")
            else:
                _record(q, choice)

    else:  # b3
        st.subheader("3️⃣ Формат ЕГЭ: строки с одинаковой буквой")
        st.markdown("Отметь строки, в которых **в обоих словах пропущена одна и та же буква**.")
        picks = []
        for i, row in enumerate(data["rows"], 1):
            picks.append(st.checkbox(f"{i}) {row}"))
        if st.button("Ответить", type="primary", use_container_width=True):
            given = {i for i, p in enumerate(picks, 1) if p}
            _record_b3(q, given)


def _record(q: dict, given: str) -> None:
    kind = q["type"]
    data = q["data"]
    if kind == "b1":
        right = data["conj"]
        expl = bank.b1_explain(data)
    else:
        right = data["letter"]
        expl = bank.b2_explain(data)
    st.session_state.answers.append({
        "type": kind, "prompt": data["word"] if kind == "b1" else data["prompt"],
        "given": given, "right": right, "ok": given == right,
    })
    st.session_state.feedback = {
        "ok": given == right, "right": right, "expl": expl,
    }
    st.rerun()


def _record_b3(q: dict, given: set) -> None:
    data = q["data"]
    right_set = bank.b3_correct_set(data)
    ok = given == right_set
    st.session_state.answers.append({
        "type": "b3", "prompt": f"Ряды: {', '.join(map(str, sorted(right_set)))} — верно",
        "given": ", ".join(map(str, sorted(given))) or "ничего не отмечено",
        "right": ", ".join(map(str, sorted(right_set))), "ok": ok,
    })
    st.session_state.feedback = {"ok": ok, "right_set": right_set, "expl": data["expl"]}
    st.rerun()


def _render_feedback(fb: dict) -> None:
    if fb["ok"]:
        st.success("✅ Верно!")
    else:
        st.error("❌ Неверно.")
    if "right_set" in fb:
        st.markdown("**Правильные строки: " + ", ".join(map(str, fb["right_set"])) + "**")
        for i, line in enumerate(fb["expl"], 1):
            st.markdown(f"{i}) {line}")
    else:
        st.markdown(fb["expl"])
    core.next_button(finish)


def render_question() -> None:
    core.quiz_screen(CFG, _render_ask, _render_feedback, finish)


# ------------------------------------------------------------------ роутер
screens = {
    "theory": lambda: core.render_theory(CFG),
    "register": lambda: core.render_register(CFG),
    "quiz": render_question,
    "result": lambda: core.render_result(CFG, _weak_caption, _mistakes_lines),
    "admin": lambda: core.render_admin(CFG),
}
core.router(CFG, screens)
