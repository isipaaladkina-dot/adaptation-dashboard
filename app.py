import os
from datetime import date

import pandas as pd
import plotly.express as px
import streamlit as st

DATA_FILE = "data.csv"
COLS = ["ФИО", "Дата начала", "Дата окончания", "Ментор",
        "Чекап", "% закрытия", "Статус", "Комментарий"]

st.set_page_config(
    page_title="Мониторинг адаптации",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ===== Палитра LIME и стили =====
BLACK = "#181818"     # Глубокий черный (для завершенных)
BEIGE = "#C1A17E"     # Благородный бежевый (для в процессе)
GREY = "#A3A3A3"      # Нейтральный серый (для приостановленных)
TEXT = "#181818"      # Основной текст
MUTED = "#7A7A7A"     # Вспомогательный текст
BORDER = "#E8E8E8"    # Тонкие границы
GRID = "#F5F5F5"      # Сетка графиков
BG = "#FFFFFF"        # Чистый белый фон
CARD = "#FFFFFF"

st.markdown(f"""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Playfair+Display:wght@500;600&display=swap');

    html, body, [class*="css"] {{
        font-family: "Inter", sans-serif;
        color: {TEXT};
    }}
    .main {{ background-color: {BG}; }}
    .block-container {{ padding-top: 2rem; padding-bottom: 2rem; max-width: 1400px; }}

    /* Заголовки с засечками для стиля LIME */
    h1 {{
        font-family: "Playfair Display", serif !important;
        color: {TEXT};
        font-size: 32px;
        font-weight: 600;
        letter-spacing: 0.5px;
        margin-bottom: 6px;
        text-transform: uppercase;
    }}
    .subtitle {{
        color: {MUTED};
        font-size: 13px;
        margin-bottom: 24px;
        font-weight: 400;
        letter-spacing: 0.5px;
        text-transform: uppercase;
    }}

    .kpi-card {{
        background: {CARD};
        border-radius: 0px; /* Острые углы для журнального стиля */
        padding: 20px 22px;
        border: 1px solid {BORDER};
        box-shadow: 0 2px 4px rgba(0,0,0,0.02);
    }}
    .kpi-label {{
        font-size: 11px;
        font-weight: 500;
        color: {MUTED};
        letter-spacing: 1px;
        text-transform: uppercase;
    }}
    .kpi-value {{
        font-family: "Playfair Display", serif;
        font-size: 30px;
        font-weight: 600;
        color: {TEXT};
        margin-top: 8px;
    }}

    section[data-testid="stSidebar"] {{
        background-color: #FAFAFA;
        border-right: 1px solid {BORDER};
    }}

    .section-title {{
        font-family: "Playfair Display", serif;
        color: {TEXT};
        font-size: 20px;
        font-weight: 600;
        margin: 24px 0 16px 0;
        padding-bottom: 8px;
        border-bottom: 2px solid {TEXT};
        letter-spacing: 0.5px;
    }}

    .context-info {{
        background: #FAFAFA;
        border-left: 4px solid {BEIGE};
        padding: 12px 16px;
        font-size: 13px;
        color: {TEXT};
        margin-bottom: 18px;
        font-weight: 500;
    }}

    /* Кнопки в стиле черного квадрата LIME */
    .stButton > button {{
        border-radius: 0px;
        font-weight: 500;
        font-size: 13px;
        letter-spacing: 0.5px;
        text-transform: uppercase;
        transition: all 0.3s ease;
    }}
    .stButton > button[kind="primary"] {{
        background-color: {BLACK};
        color: #FFFFFF;
        border: 1px solid {BLACK};
    }}
    .stButton > button[kind="primary"]:hover {{
        background-color: {BEIGE};
        color: {BLACK};
        border: 1px solid {BEIGE};
    }}

    div[data-testid="stDataFrame"], div[data-testid="stDataEditor"] {{
        border: 1px solid {BORDER};
        border-radius: 0px;
        overflow: hidden;
    }}
</style>
""", unsafe_allow_html=True)

STATUS_COLORS = {
    "В процессе": BEIGE,
    "Завершена": BLACK,
    "Приостановлена": GREY,
}


def style_fig(fig, height=380, title=""):
    fig.update_layout(
        title=dict(
            text=title, 
            font=dict(size=16, color=TEXT, family="Playfair Display, serif"), 
            x=0, xanchor="left"
        ),
        plot_bgcolor="#FFFFFF",
        paper_bgcolor="#FFFFFF",
        height=height,
        margin=dict(l=10, r=10, t=60, b=10),
        font=dict(family="Inter", size=12, color=TEXT),
        legend=dict(font=dict(size=11), title=None),
    )
    fig.update_xaxes(gridcolor=GRID, linecolor=BORDER, zeroline=False)
    fig.update_yaxes(gridcolor=GRID, linecolor=BORDER, zeroline=False)
    return fig


# ===== Загрузка / сохранение =====
def load_data():
    if not os.path.exists(DATA_FILE):
        return pd.DataFrame(columns=COLS)
    df = pd.read_csv(DATA_FILE)

    if "Чекап" in df.columns:
        s = df["Чекап"].astype(str)
        if s.str.match(r"^\d{4}-\d{2}-\d{2}$").any():
            backup = DATA_FILE.replace(".csv", "_backup.csv")
            if not os.path.exists(backup):
                df.to_csv(backup, index=False)
            df["Чекап"] = df["Чекап"].apply(
                lambda x: "Пройден" if pd.notna(x) and str(x).strip() not in ("", "nan", "None") else "Не пройден"
            )

    for c in ("Дата начала", "Дата окончания"):
        if c in df.columns:
            df[c] = pd.to_datetime(df[c], errors="coerce")

    if "% закрытия" in df.columns:
        df["% закрытия"] = pd.to_numeric(df["% закрытия"], errors="coerce").fillna(0).astype(int)

    for c in COLS:
        if c not in df.columns:
            df[c] = None
    return df[COLS]


def save_data(df):
    out = df.copy()
    for c in ("Дата начала", "Дата окончания"):
        if c in out.columns:
            out[c] = pd.to_datetime(out[c], errors="coerce").dt.strftime("%Y-%m-%d")
    out.to_csv(DATA_FILE, index=False)


if "df" not in st.session_state:
    st.session_state.df = load_data()
if "flash" not in st.session_state:
    st.session_state.flash = None


# ===== Диалог добавления =====
@st.dialog("Добавить нового сотрудника")
def add_newbie_dialog():
    df = st.session_state.df

    fio = st.text_input("ФИО", placeholder="Иванов Иван")
    c1, c2 = st.columns(2)
    with c1:
        d_start = st.date_input("Дата начала адаптации", value=date.today())
    with c2:
        d_end = st.date_input("Дата окончания адаптации", value=date.today())

    mentors_existing = sorted([m for m in df["Ментор"].dropna().unique().tolist() if str(m).strip()])
    NEW = "— Новый ментор —"
    options = mentors_existing + [NEW] if mentors_existing else [NEW]
    mentor_choice = st.selectbox("Ментор", options)
    mentor = st.text_input("Имя нового ментора", placeholder="Фамилия Имя") if mentor_choice == NEW else mentor_choice

    checkup = st.selectbox("Чекап", ["Не пройден", "Пройден"])
    pct = st.slider("Прогресс адаптации, %", 0, 100, 0, step=5)
    status = st.selectbox("Статус", ["В процессе", "Завершена", "Приостановлена"])
    comment = st.text_input("Комментарий", placeholder="необязательно")

    if st.button("Добавить", type="primary", use_container_width=True):
        if not fio.strip():
            st.error("Введите ФИО")
        elif not mentor or not mentor.strip():
            st.error("Укажите ментора")
        elif d_end < d_start:
            st.error("Дата окончания не может быть раньше даты начала")
        else:
            new_row = pd.DataFrame([{
                "ФИО": fio.strip(),
                "Дата начала": pd.to_datetime(d_start),
                "Дата окончания": pd.to_datetime(d_end),
                "Ментор": mentor.strip(),
                "Чекап": checkup,
                "% закрытия": int(pct),
                "Статус": status,
                "Комментарий": comment.strip(),
            }])
            st.session_state.df = pd.concat([st.session_state.df, new_row], ignore_index=True)
            save_data(st.session_state.df)
            st.session_state.flash = f"Сотрудник «{fio.strip()}» добавлен."
            st.rerun()


# ===== Шапка =====
head_left, head_right = st.columns([4, 1], vertical_alignment="center")
with head_left:
    st.markdown("<h1>Мониторинг адаптации</h1>", unsafe_allow_html=True)
    st.markdown(
        "<div class='subtitle'>Аналитика прогресса, сроков и статусов новых сотрудников</div>",
        unsafe_allow_html=True,
    )
with head_right:
    if st.button("+ Добавить", type="primary", use_container_width=True):
        add_newbie_dialog()

if st.session_state.flash:
    st.success(st.session_state.flash)
    st.session_state.flash = None

df = st.session_state.df

# ===== Фильтры =====
st.sidebar.markdown("### Фильтры")
mentors = sorted([m for m in df["Ментор"].dropna().unique().tolist() if str(m).strip()])
statuses = sorted([s for s in df["Статус"].dropna().unique().tolist() if str(s).strip()])

sel_mentor = st.sidebar.multiselect("Ментор", mentors, default=[], help="Показывает адаптации выбранного ментора.")
sel_status = st.sidebar.multiselect("Статус", statuses, default=[])

filtered = df.copy()
if sel_mentor:
    filtered = filtered[filtered["Ментор"].isin(sel_mentor)]
if sel_status:
    filtered = filtered[filtered["Статус"].isin(sel_status)]

if sel_mentor:
    st.markdown(
        f"<div class='context-info'>Показаны адаптации ментора: <b>{', '.join(sel_mentor)}</b></div>",
        unsafe_allow_html=True,
    )

# ===== KPI =====
total = len(filtered)
completed = int((filtered["Статус"] == "Завершена").sum())
in_progress = int((filtered["Статус"] == "В процессе").sum())
checkup_passed = int((filtered["Чекап"] == "Пройден").sum())
avg_pct = float(filtered["% закрытия"].mean()) if total else 0.0

c1, c2, c3, c4, c5 = st.columns(5)

def kpi(col, label, value):
    col.markdown(
        f"<div class='kpi-card'><div class='kpi-label'>{label}</div>"
        f"<div class='kpi-value'>{value}</div></div>",
        unsafe_allow_html=True,
    )

kpi(c1, "Всего сотрудников", total)
kpi(c2, "Завершено", completed)
kpi(c3, "В процессе", in_progress)
kpi(c4, "Средний прогресс", f"{avg_pct:.0f}%")
kpi(c5, "Чекап пройден", checkup_passed)

st.markdown("<br>", unsafe_allow_html=True)

# ===== Графики =====
st.markdown("<div class='section-title'>Аналитика адаптаций</div>", unsafe_allow_html=True)

col1, col2 = st.columns(2)

with col1:
    if total:
        by_new = filtered[["ФИО", "Статус"]].copy()
        by_new["Количество"] = 1
        fig = px.bar(
            by_new, x="ФИО", y="Количество", color="Статус",
            color_discrete_map=STATUS_COLORS,
        )
        fig.update_traces(marker_line_width=0)
        style_fig(fig, height=400, title="Количество адаптаций")
        fig.update_yaxes(gridcolor="rgba(0,0,0,0)", showticklabels=False, range=[0, 1.2], title=None)
        fig.update_xaxes(tickangle=-30, title=None)
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Нет данных для отображения.")

with col2:
    if total:
        by_status = filtered.groupby("Статус").size().reset_index(name="Кол-во")
        fig = px.pie(
            by_status, values="Кол-во", names="Статус", hole=0.6, color="Статус",
            color_discrete_map=STATUS_COLORS,
        )
        fig.update_traces(
            textposition="outside", 
            textinfo="label+percent",
            marker=dict(line=dict(color="#FFFFFF", width=2))
        )
        style_fig(fig, height=400, title="Статусы адаптаций")
        fig.update_layout(showlegend=False)
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Нет данных для отображения.")

if total:
    st.markdown("<div class='section-title'>Средний прогресс адаптаций (ispiring)</div>", unsafe_allow_html=True)
    prog = filtered[["ФИО", "% закрытия", "Статус"]].copy()
    prog["Прогресс"] = prog["% закрытия"].astype(int)
    prog = prog.sort_values("Прогресс", ascending=True)

    fig = px.bar(
        prog, x="Прогресс", y="ФИО", orientation="h", color="Статус",
        color_discrete_map=STATUS_COLORS,
        text=prog["Прогресс"].astype(str) + "%",
    )
    fig.update_traces(textposition="outside", marker_line_width=0)
    style_fig(fig, height=max(320, 40 * len(prog) + 80))
    fig.update_xaxes(ticksuffix="%", range=[0, 115], gridcolor=GRID, title=None)
    fig.update_yaxes(gridcolor="rgba(0,0,0,0)", title=None)
    st.plotly_chart(fig, use_container_width=True)

# ===== Редактируемая таблица =====
st.markdown("<div class='section-title'>Список сотрудников</div>", unsafe_allow_html=True)

if filtered.empty:
    st.info("Записей нет. Нажмите «+ Добавить», чтобы создать первую адаптацию.")
else:
    edit_view = filtered.reset_index(drop=True).copy()
    for c in ("Дата начала", "Дата окончания"):
        edit_view[c] = pd.to_datetime(edit_view[c], errors="coerce").dt.strftime("%d.%m.%Y").fillna("—")
    edit_view["% закрытия"] = edit_view["% закрытия"].astype(int)
    edit_view = edit_view.rename(columns={"% закрытия": "Прогресс, %"})

    edited = st.data_editor(
        edit_view,
        column_config={
            "Прогресс, %": st.column_config.NumberColumn(
                "Прогресс, %",
                help="Измените значение и нажмите «Сохранить изменения»",
                min_value=0,
                max_value=100,
                step=5,
                format="%d%%",
            ),
            "Чекап": st.column_config.SelectboxColumn(
                "Чекап",
                help="Выберите статус прохождения чекапа",
                options=["Не пройден", "Пройден"],
                required=True,
            ),
        },
        # Убрали "Чекап" из disabled, чтобы его можно было редактировать
        disabled=["ФИО", "Дата начала", "Дата окончания", "Ментор",
                  "Статус", "Комментарий"],
        hide_index=True,
        use_container_width=True,
        key="progress_editor",
    )

    save_col, dl_col, _ = st.columns([1, 1, 3])
    with save_col:
        if st.button("Сохранить изменения", type="primary", use_container_width=True):
            # Проверяем изменения и в прогрессе, и в чекапе
            old_progress = edit_view["Прогресс, %"].values
            new_progress = edited["Прогресс, %"].values
            old_checkup = edit_view["Чекап"].values
            new_checkup = edited["Чекап"].values

            progress_changed = old_progress != new_progress
            checkup_changed = old_checkup != new_checkup
            any_changed = progress_changed | checkup_changed

            if any_changed.any():
                for local_idx in [i for i, c in enumerate(any_changed) if c]:
                    orig_idx = filtered.index[local_idx]
                    # Сохраняем прогресс
                    st.session_state.df.at[orig_idx, "% закрытия"] = int(new_progress[local_idx])
                    # Сохраняем чекап
                    st.session_state.df.at[orig_idx, "Чекап"] = str(new_checkup[local_idx])
                
                save_data(st.session_state.df)
                st.success("Изменения сохранены.")
                st.rerun()
            else:
                st.info("Изменений нет.")
    with dl_col:
        csv = filtered.to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            "Скачать (CSV)", data=csv,
            file_name="adaptations_filtered.csv",
            mime="text/csv",
            use_container_width=True,
        )