# -*- coding: utf-8 -*-
"""Тренажёр «Суффиксы -УЩ/-ЮЩ/-АЩ/-ЯЩ в причастиях» (7 класс).

Этапы: теория → регистрация (ФИ + класс) → режим (тренировка/зачёт) → практика
(спряжение → суффиксы → ЕГЭ-стиль) → результат. Результаты пишутся в Google Sheets
(при сбое — очередь повтора + локальный CSV). Пароль учителя — раздел статистики.
"""

from __future__ import annotations

from datetime import datetime, timedelta

import re

import pandas as pd
import streamlit as st

import bank
import celebrate
import sheets

st.set_page_config(
    page_title="Тренажёр: суффиксы причастий (7 класс)",
    page_icon="✏️",
    layout="centered",
)

# ------------------------------------------------------------------ состояние
DEFAULTS = {
    "stage": "theory",          # theory | register | quiz | result | admin
    "mode": None,               # train | test
    "student": None,            # {"name":…, "grade":…}
    "quiz": None,
    "q_index": 0,
    "feedback": None,           # dict разбор последнего ответа
    "answers": None,            # список результатов по вопросам
    "start_ts": None,
    "deadline": None,
    "saved": False,             # попытка успешно записана в журнал
    "pending_row": None,        # неудачная запись — ждёт «Повторить отправку»
    "save_msg": None,
    "time_up": False,
    "pwd_fails": 0,
    "pwd_lock_until": None,
}
for key, value in DEFAULTS.items():
    st.session_state.setdefault(key, value)

# ------------------------------------------------------------------ валидация банка
_bank_problems = bank.validate_bank()
if _bank_problems:
    st.error("⚠️ Банк заданий повреждён — обратитесь к учителю.\n\n"
             + "\n".join(f"- {p}" for p in _bank_problems[:6]))
    st.stop()


def go(stage: str) -> None:
    st.session_state.stage = stage
    st.rerun()


def clean_name(value: str, max_len: int = 60) -> str:
    """ФИ: только буквы (включая ё), пробелы и дефис; остальное удаляется."""
    cleaned = re.sub(r"[^а-яёa-zA-ZА-ЯЁ\s-]", "", value or "")
    cleaned = " ".join(cleaned.split())
    return cleaned[:max_len]


def clean_grade(value: str) -> str | None:
    """Класс: маска «1-2 цифры + опционально одна буква»; нормализация «7А» → «7а»."""
    m = re.match(r"^\s*(\d{1,2})\s*[-–]?\s*([а-яёa-zА-ЯЁ])?\s*$", value or "")
    if not m:
        return None
    digits, letter = m.group(1), m.group(2)
    return digits + (letter.lower() if letter else "")


def attempt_guard(active: bool) -> None:
    """Диалог браузера при обновлении/закрытии страницы во время попытки.

    Скрипт регистрирует обработчик beforeunload в окне приложения один раз;
    на каждом перерендере выставляется флаг: диалог показывается, только пока
    идёт попытка (F5 в зачёте/тренировке — с подтверждением, на остальных
    экранах — без). Не гарантируется в отдельных мобильных браузерах.
    """
    flag = "true" if active else "false"
    st.html(
        "<script>(function(){var w=(window.parent===window)?window:window.parent;"
        "if(!w)w=window;"
        "if(!w.__buInstalled){w.__buInstalled=true;"
        "w.addEventListener('beforeunload',function(e){"
        "if(w.__attemptActive){e.preventDefault();e.returnValue='';}});}"
        f"w.__attemptActive={flag};}})();</script>",
        unsafe_allow_javascript=True,
    )


def reset_attempt(mode: str) -> None:
    # неудавшаяся запись прошлой попытки — последний шанс отправки
    if st.session_state.get("pending_row") is not None:
        try:
            sheets.append_result(st.session_state.pending_row)
        except Exception:  # noqa: BLE001
            pass
    st.session_state.mode = mode
    counts = bank.COUNTS_TEST if mode == "test" else bank.COUNTS_TRAIN
    st.session_state.quiz = bank.build_quiz(counts)
    st.session_state.q_index = 0
    st.session_state.feedback = None
    st.session_state.answers = []
    st.session_state.saved = False
    st.session_state.pending_row = None
    st.session_state.save_msg = None
    st.session_state.result = None
    st.session_state.time_up = False
    now = datetime.now()
    st.session_state.start_ts = now
    if mode == "test":
        st.session_state.deadline = now + timedelta(minutes=bank.QUIZ_TIME_MIN)
    else:
        st.session_state.deadline = None
    st.session_state.stage = "quiz"
    st.rerun()


# ------------------------------------------------------------------ админ
def admin_password() -> str | None:
    try:
        return st.secrets.get("admin_password")
    except Exception:  # noqa: BLE001
        return None


def render_admin() -> None:
    st.title("📊 Статистика (учитель)")
    pwd_ok = st.session_state.get("admin_ok", False)
    if not pwd_ok:
        expected = admin_password()
        if not expected:
            st.info("Пароль администратора не настроен. "
                    "Задайте `admin_password` в разделе Secrets (см. README).")
            return
        if expected == "СМЕНИТЕ_МЕНЯ":
            st.error("Пароль не установлен: в Secrets остался плейсхолдер «СМЕНИТЕ_МЕНЯ».\n\n"
                     "Задайте свой пароль: Settings → Secrets → строка `admin_password`.")
            return
        lock_until = st.session_state.get("pwd_lock_until")
        if lock_until is not None and datetime.now() < lock_until:
            left_ms = max(int((lock_until - datetime.now()).total_seconds() * 1000), 800)
            st.error(f"Слишком много неверных попыток. Подождите "
                     f"{left_ms // 1000 + 1} с — страница перезагрузится сама, "
                     "затем снова откройте раздел учителя.")
            st.html(f"<script>setTimeout(function(){{"
                    f"(window.parent===window?window:window.parent).location.reload();"
                    f"}}, {left_ms});</script>",
                    unsafe_allow_javascript=True)
            return
        pwd = st.text_input("Пароль администратора", type="password")
        if st.button("Войти"):
            if pwd == expected:
                st.session_state.admin_ok = True
                st.session_state.pwd_fails = 0
                st.session_state.pwd_lock_until = None
                st.rerun()
            else:
                st.session_state.pwd_fails = st.session_state.get("pwd_fails", 0) + 1
                if st.session_state.pwd_fails >= 5:
                    st.session_state.pwd_lock_until = datetime.now() + timedelta(seconds=30)
                    st.rerun()  # сразу показать экран блокировки с обратным отсчётом
                else:
                    st.error(f"Неверный пароль (попытка {st.session_state.pwd_fails} из 5).")
        return

    df, source = sheets.load_results()
    if source.startswith("⚠️"):
        st.warning(source)
        return
    st.caption(f"Источник данных: {source}. Попыток: {len(df)}.")
    if df.empty:
        st.info("Пока нет ни одной попытки.")
        return

    col1, col2 = st.columns(2)
    grades = ["(все классы)"] + sorted(df["класс"].astype(str).unique())
    modes = ["(все режимы)", "Зачёт", "Тренировка"]
    grade = col1.selectbox("Класс", grades)
    mode = col2.selectbox("Режим", modes)

    view = df
    if grade != "(все классы)":
        view = view[view["класс"].astype(str) == grade]
    if mode != "(все режимы)":
        view = view[view["режим"].astype(str) == mode]

    if view.empty:
        st.info("Под фильтр ничего не попало.")
        return

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Попыток", len(view))
    m2.metric("Средний %", f"{view['процент'].mean():.0f}")
    tests = view[view["режим"] == "Зачёт"]
    m3.metric("Зачётов", len(tests))
    test_marks = pd.to_numeric(tests["отметка"], errors="coerce") if not tests.empty else None
    m4.metric("Ср. отметка",
              f"{test_marks.mean():.1f}" if test_marks is not None and test_marks.notna().any()
              else "—")

    marks = tests["отметка"].value_counts().to_dict()
    st.caption("Отметки за зачёт: " + ", ".join(
        f"«{k}» — {marks.get(k, 0)}" for k in ["5", "4", "3", "2"]))

    st.dataframe(
        view.sort_values("дата_время", ascending=False),
        use_container_width=True, hide_index=True,
    )
    csv_bytes = view.to_csv(index=False).encode("utf-8-sig")
    st.download_button("Скачать CSV", csv_bytes, "результаты_тренажёр.csv", "text/csv")

    if st.button("Выйти из раздела учителя"):
        st.session_state.admin_ok = False
        st.rerun()


# ------------------------------------------------------------------ теория
def render_theory() -> None:
    st.title("✏️ Тренажёр: суффиксы причастий")
    st.markdown("**-УЩ- / -ЮЩ- / -АЩ- / -ЯЩ- · 7 класс**")
    with st.expander("📖 Теория (обязательно прочитать)", expanded=True):
        st.markdown(bank.THEORY_MARKDOWN, unsafe_allow_html=False)
    st.write("Дальше: регистрация → практика по спряжению → практика по суффиксам → зачёт.")
    if st.button("К заданиям →", type="primary", use_container_width=True):
        go("register")


# ------------------------------------------------------------------ регистрация
def render_register() -> None:
    st.title("👤 Регистрация")
    name = st.text_input("Фамилия и имя", placeholder="Иванов Иван", max_chars=60)
    _words = [w for w in (name or "").split() if w]
    if name and (len(_words) < 2 or any(len(w.strip("-")) < 2 for w in _words)):
        st.caption("Укажите фамилию и имя полностью — например, «Иванов Иван». "
                   "Так учитель найдёт вас в журнале.")
    grade = st.text_input("Класс", placeholder="например, 7а", max_chars=10)
    st.write("**Выбери режим:**")
    mode = st.radio(
        "Режим",
        ["Тренировка (без ограничений)", "Зачёт (одна попытка, таймер)"],
        index=0, label_visibility="collapsed",
    )
    if mode.startswith("Зачёт"):
        st.warning(f"Зачёт: {bank.COUNTS_TEST['b1'] + bank.COUNTS_TEST['b2'] + bank.COUNTS_TEST['b3']}"
                   f" заданий, {bank.QUIZ_TIME_MIN} минут, одна попытка. "
                   "Результат пойдёт учителю с отметкой. "
                   "**Не обновляйте страницу (F5) — попытка сбросится.**")
        start_label = "Начать зачёт"
        mode_key = "test"
    else:
        st.info("Тренировка: столько попыток, сколько нужно; каждая пишется в журнал "
                "с пометкой «Тренировка».")
        start_label = "Начать тренировку"
        mode_key = "train"
    if st.button(start_label, type="primary", use_container_width=True):
        name_c = clean_name(name)
        grade_c = clean_grade(grade)
        if not name_c:
            st.error("Заполни фамилию и имя (только буквы, пробелы и дефис).")
            return
        if grade_c is None:
            st.error('Укажи класс цифрами и буквой, например "7а".')
            return
        st.session_state.student = {"name": name_c, "grade": grade_c}
        reset_attempt(mode_key)


# ------------------------------------------------------------------ таймер
def _timer_line() -> None:
    """Проверка дедлайна на каждом полном перерендере (в зачёте)."""
    if st.session_state.deadline is None or st.session_state.stage != "quiz":
        return
    remaining = st.session_state.deadline - datetime.now()
    if remaining.total_seconds() <= 0:
        st.session_state.time_up = True
        finish_attempt()


@st.fragment(run_every="1s")
def _timer_fragment() -> None:
    """Живой отсчёт под прогресс-баром (обновляется каждую секунду)."""
    if st.session_state.deadline is None or st.session_state.time_up:
        return
    remaining = st.session_state.deadline - datetime.now()
    if remaining.total_seconds() <= 0:
        st.session_state.time_up = True
        try:
            st.rerun(scope="app")   # полный перерендер → _timer_line завершит попытку
        except TypeError:
            pass                    # старая версия API — завершение при следующем клике
        return
    mm, ss = divmod(int(remaining.total_seconds()), 60)
    st.markdown(f"⏱ **Осталось: {mm:02d}:{ss:02d}**")


# ------------------------------------------------------------------ вопросы
def render_question() -> None:
    quiz = st.session_state.quiz
    idx = st.session_state.q_index
    q = quiz[idx]
    total = len(quiz)

    # №6: запрет выделения/копирования текста заданий (скриншоты не блокируются)
    st.markdown("""<style>
[data-testid="stAppViewContainer"] * {
    -webkit-user-select: none !important;
    user-select: none !important;
}
</style>""", unsafe_allow_html=True)

    _timer_line()
    st.progress((idx) / total, text=f"Задание {idx + 1} из {total}")
    _timer_fragment()
    if st.session_state.mode == "test":
        st.caption("Не обновляйте страницу — попытка сбросится.")
    st.caption(f"Ученик: {st.session_state.student['name']} · "
               f"класс {st.session_state.student['grade']}")

    fb = st.session_state.feedback
    if fb is None:
        _render_ask(q)
    else:
        _render_feedback(fb)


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


def _record_b3(q: dict, given: set[int]) -> None:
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
    label = "Завершить и показать результат →" \
        if st.session_state.q_index == len(st.session_state.quiz) - 1 else "Следующее задание →"
    if st.button(label, type="primary", use_container_width=True):
        if st.session_state.q_index == len(st.session_state.quiz) - 1:
            finish_attempt()
        else:
            st.session_state.q_index += 1
            st.session_state.feedback = None
            st.rerun()


# ------------------------------------------------------------------ результат
def finish_attempt() -> None:
    answers = st.session_state.answers or []
    total = len(st.session_state.quiz)
    # неотвеченные (в т. ч. из-за таймера) — засчитаны как неверные
    answered = len(answers)
    for q in st.session_state.quiz[answered:]:
        if q["type"] == "b3":
            prompt = "не отвечено (ряды: " + ", ".join(map(str, q["data"]["answer"])) + ")"
            st.session_state.answers.append({
                "type": "b3", "prompt": prompt, "given": "—",
                "right": ", ".join(map(str, q["data"]["answer"])), "ok": False,
            })
        elif q["type"] == "b1":
            st.session_state.answers.append({
                "type": "b1", "prompt": q["data"]["word"], "given": "—",
                "right": q["data"]["conj"], "ok": False,
            })
        else:
            st.session_state.answers.append({
                "type": "b2", "prompt": q["data"]["prompt"], "given": "—",
                "right": q["data"]["letter"], "ok": False,
            })

    score = sum(1 for a in st.session_state.answers if a["ok"])
    pct = round(100 * score / total)
    st.session_state.result = {
        "score": score, "total": total, "pct": pct,
        "mark": sheets.mark(pct) if st.session_state.mode == "test" else "—",
    }
    duration = (datetime.now() - st.session_state.start_ts).total_seconds() / 60
    duration = min(duration, bank.QUIZ_TIME_MIN + 1) if st.session_state.mode == "test" else duration

    mistakes = "; ".join(
        f"{a['prompt']}: дано «{a['given']}», верно «{a['right']}»"
        for a in st.session_state.answers if not a["ok"]
    ) or "нет ошибок"
    row = {
        "дата_время": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "фамилия_имя": st.session_state.student["name"],
        "класс": st.session_state.student["grade"],
        "режим": "Зачёт" if st.session_state.mode == "test" else "Тренировка",
        "всего_баллов": score, "всего_макс": total, "процент": pct,
        "отметка": st.session_state.result["mark"],
        "длительность_мин": round(duration, 1),
        "ошибки": mistakes,
    }
    for t, col_s, col_m in (("b1", "блок1_балл", "блок1_макс"),
                            ("b2", "блок2_балл", "блок2_макс"),
                            ("b3", "блок3_балл", "блок3_макс")):
        part = [a for a in st.session_state.answers if a["type"] == t]
        row[col_s] = sum(1 for a in part if a["ok"])
        row[col_m] = len(part)

    if not st.session_state.saved:
        ok, msg = sheets.append_result(row)
        if ok:
            st.session_state.saved = True
            st.session_state.pending_row = None
            st.session_state.save_msg = "✅ " + msg
        else:
            st.session_state.pending_row = row
            st.session_state.save_msg = "⚠️ " + msg

    st.session_state.stage = "result"
    st.rerun()


def render_result() -> None:
    r = st.session_state.get("result")
    st.title("🏁 Результат")
    if not r:
        st.error("Результат не найден — начните попытку заново.")
        if st.button("К регистрации", type="primary"):
            go("register")
        return

    if st.session_state.get("pending_row") is not None:
        st.warning("⚠️ Результат **ещё не записан** в Google-таблицу!\n\n"
                   + (st.session_state.save_msg or ""))
        if st.button("↻ Повторить отправку", type="primary"):
            ok, msg = sheets.append_result(st.session_state.pending_row)
            if ok:
                st.session_state.saved = True
                st.session_state.pending_row = None
                st.session_state.save_msg = "✅ " + msg
            else:
                st.session_state.save_msg = "⚠️ " + msg
            st.rerun()
    elif st.session_state.get("save_msg"):
        st.caption(st.session_state.save_msg)

    if st.session_state.time_up:
        st.warning("⏱ Время вышло — неотвеченные задания засчитаны как неверные.")
    c1, c2, c3 = st.columns(3)
    c1.metric("Баллы", f"{r['score']} / {r['total']}")
    c2.metric("Процент", f"{r['pct']}%")
    title = "Отметка" if st.session_state.mode == "test" else "Режим"
    c3.metric(title, r["mark"] if st.session_state.mode == "test"
              else "тренировка")
    if st.session_state.mode == "test":
        st.markdown(celebrate.html(r["mark"]), unsafe_allow_html=True)
    else:
        st.markdown(celebrate.html_training(int(r["pct"])), unsafe_allow_html=True)
    st.write("**Шкала отметки:** ≥90% — «5», 70–89% — «4», 50–69% — «3», <50% — «2».")

    wrong = [a for a in st.session_state.answers if not a["ok"]]
    if wrong:
        st.subheader("Разбор ошибок")
        for a in wrong:
            st.markdown(f"- **{a['prompt']}** — дано «{a['given']}», верно «{a['right']}»")
    else:
        st.success("Ошибок нет — отличная работа!")

    c1, c2 = st.columns(2)
    if c1.button("🔁 Ещё круг (тренировка)", use_container_width=True):
        reset_attempt("train")
    if c2.button("📖 К теории", use_container_width=True):
        go("theory")


# ------------------------------------------------------------------ роутер
st.sidebar.markdown("### Тренажёр\n**Суффиксы причастий** (-УЩ/-ЮЩ/-АЩ/-ЯЩ) · 7 класс")
if st.session_state.stage == "quiz":
    st.sidebar.caption("🔒 Идёт попытка.\nНавигация скрыта до её завершения.")
else:
    if st.sidebar.button("Теория"):
        go("theory")
    if st.sidebar.button("Пройти заново"):
        go("register")
    st.sidebar.divider()
    if st.sidebar.button("🔐 Раздел учителя"):
        go("admin")

stage = st.session_state.stage
attempt_guard(stage == "quiz")
if stage == "theory":
    render_theory()
elif stage == "register":
    render_register()
elif stage == "quiz":
    render_question()
elif stage == "result":
    render_result()
elif stage == "admin":
    render_admin()
