"""Создаёт app_v2.py."""

CONTENT = '''"""Streamlit-дашборд v2: прогноз + скан + автокэфы + список команд."""
import streamlit as st
import pandas as pd
from pathlib import Path

from football import load_config
from data import load_history, load_ratings
from model import FootballModel
from markets import market_from_matrix


st.set_page_config(page_title="Football Model", layout="wide")


@st.cache_resource(show_spinner="Загружаем модель...")
def load_model():
    cfg = load_config()
    df = load_history(cfg["paths"]["history"])
    ratings = load_ratings(cfg["paths"]["ratings"])
    model = FootballModel(cfg)
    model.fit(df, ratings, verbose=False)
    return cfg, model, df


@st.cache_data(show_spinner=False)
def get_team_list(df):
    return sorted(set(df["home"]).union(df["away"]))


@st.cache_data(show_spinner=False)
def get_odds_for_match(home, away):
    path = Path("data/odds.csv")
    if not path.exists():
        return None
    o = pd.read_csv(path)
    o.columns = [c.strip().lower() for c in o.columns]
    if "date" not in o.columns:
        return None
    o["date"] = pd.to_datetime(o["date"], dayfirst=True, errors="coerce")
    sub = o[(o["home"] == home) & (o["away"] == away)]
    if sub.empty:
        return None
    row = sub.sort_values("date").iloc[-1]
    return {
        "odd_1": float(row.get("odd_1", 0) or 0),
        "odd_x": float(row.get("odd_x", 0) or 0),
        "odd_2": float(row.get("odd_2", 0) or 0),
    }


def market_table(m, lines):
    rows = []
    for line in lines:
        over = m.get(f"over_{line}")
        if over is None:
            continue
        rows.append({
            "Линия": line,
            "ТБ %": round(over * 100, 2),
            "ТМ %": round((1 - over) * 100, 2),
        })
    return pd.DataFrame(rows)


def show_market(m, lines, lam_pair, title):
    st.subheader(title)
    if lam_pair:
        st.caption(
            f"λ хозяев = {lam_pair[0]:.2f}, λ гостей = {lam_pair[1]:.2f}, "
            f"сумма = {sum(lam_pair):.2f}"
        )
    df = market_table(m, lines)
    if df.empty:
        st.info("Нет данных")
        return
    st.dataframe(df, width="stretch", hide_index=True)


def render_match_tab(model, df):
    teams = get_team_list(df)
    c1, c2 = st.columns(2)
    with c1:
        h_idx = teams.index("Манчестер Сити") if "Манчестер Сити" in teams else 0
        home = st.selectbox("Хозяева", teams, index=h_idx)
    with c2:
        a_idx = teams.index("Арсенал") if "Арсенал" in teams else 1
        away = st.selectbox("Гости", teams, index=a_idx)

    auto = get_odds_for_match(home, away)
    if auto and auto["odd_1"] > 0:
        st.caption(
            f"Кэфы из odds.csv: П1 {auto['odd_1']:.2f}, "
            f"X {auto['odd_x']:.2f}, П2 {auto['odd_2']:.2f}"
        )

    with st.expander("Кэфы букмекера (можно править)", expanded=False):
        o1_def = auto["odd_1"] if auto and auto["odd_1"] > 0 else 1.70
        ox_def = auto["odd_x"] if auto and auto["odd_x"] > 0 else 3.80
        o2_def = auto["odd_2"] if auto and auto["odd_2"] > 0 else 4.50
        c1, c2, c3 = st.columns(3)
        odd_1 = c1.number_input("П1", min_value=0.0, format="%.2f", value=o1_def, key=f"o1_{home}_{away}")
        odd_x = c2.number_input("X", min_value=0.0, format="%.2f", value=ox_def, key=f"ox_{home}_{away}")
        odd_2 = c3.number_input("П2", min_value=0.0, format="%.2f", value=o2_def, key=f"o2_{home}_{away}")

    if not st.button("Рассчитать", type="primary"):
        return

    try:
        pred = model.predict(home, away)
    except ValueError as e:
        st.error(f"Команда не найдена: {e}")
        return

    g = market_from_matrix(pred["mtx_goals"])
    c = market_from_matrix(pred["mtx_cards"])
    co = market_from_matrix(pred["mtx_corners"])
    of = market_from_matrix(pred["mtx_offsides"])
    fo = market_from_matrix(pred["mtx_fouls"])

    st.divider()
    m1, m2, m3 = st.columns(3)
    m1.metric("Elo хозяев", f"{pred['elo_home']:.0f}")
    m2.metric("Elo гостей", f"{pred['elo_away']:.0f}")
    m3.metric("λ голов", f"{pred['lambda_goals'][0]:.2f} / {pred['lambda_goals'][1]:.2f}")

    tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs(
        ["Голы", "Карточки", "Углы", "Офсайды", "Фолы", "Букмекер"]
    )

    with tab1:
        st.subheader("Исходы 1X2")
        t1, t2, t3 = st.columns(3)
        t1.metric("П1", f"{g['1']*100:.1f}%")
        t2.metric("X", f"{g['X']*100:.1f}%")
        t3.metric("П2", f"{g['2']*100:.1f}%")

        st.subheader("Двойной шанс")
        d1, d2, d3 = st.columns(3)
        d1.metric("1X", f"{g['1X']*100:.1f}%")
        d2.metric("12", f"{g['12']*100:.1f}%")
        d3.metric("X2", f"{g['X2']*100:.1f}%")

        show_market(g, [0.5, 1.5, 2.5, 3.5, 4.5, 5.5], pred["lambda_goals"], "Тоталы (ТБ/ТМ)")

        st.subheader("Обе забьют")
        b1, b2 = st.columns(2)
        b1.metric("ДА", f"{g['btts_yes']*100:.1f}%")
        b2.metric("НЕТ", f"{g['btts_no']*100:.1f}%")

        st.subheader("Форы (хозяева)")
        ah = [{"Фора": l, "%": round(g[f"ah_h_{l}"]*100, 2)}
              for l in (-2.5, -1.5, -0.5, 0.5, 1.5, 2.5) if f"ah_h_{l}" in g]
        if ah:
            st.dataframe(pd.DataFrame(ah), width="stretch", hide_index=True)

        st.subheader("Точный счёт (топ-10)")
        cs = [{"Счёт": f"{h}:{a}", "%": round(g[f"cs_{h}_{a}"]*100, 2)}
              for h in range(6) for a in range(6) if f"cs_{h}_{a}" in g]
        cs = sorted(cs, key=lambda x: -x["%"])[:10]
        if cs:
            st.dataframe(pd.DataFrame(cs), width="stretch", hide_index=True)

    with tab2:
        show_market(c, [2.5, 3.5, 4.5, 5.5, 6.5], pred["lambda_cards"], "Жёлтые карточки")
    with tab3:
        show_market(co, [7.5, 8.5, 9.5, 10.5, 11.5, 12.5], pred["lambda_corners"], "Угловые")
    with tab4:
        show_market(of, [1.5, 2.5, 3.5, 4.5, 5.5], pred["lambda_offsides"], "Офсайды")
    with tab5:
        show_market(fo, [16.5, 18.5, 20.5, 22.5, 24.5, 26.5], pred["lambda_fouls"], "Фолы")

    with tab6:
        if not (odd_1 > 0 and odd_x > 0 and odd_2 > 0):
            st.info("Введите кэфы для сравнения")
        else:
            invs = [1/odd_1, 1/odd_x, 1/odd_2]
            s = sum(invs)
            fair = [i/s for i in invs]
            my = [g["1"], g["X"], g["2"]]
            rows = []
            for name, my_p, fair_p, odd in zip(["П1", "X", "П2"], my, fair, [odd_1, odd_x, odd_2]):
                v = my_p * odd
                rows.append({
                    "Рынок": name, "Моя %": round(my_p*100, 2),
                    "Бук %": round(fair_p*100, 2), "Кэф": odd,
                    "Value": round(v, 3), "Флаг": "VALUE" if v > 1.05 else "",
                })
            st.subheader("Сравнение с букмекером")
            st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
            vs = [r for r in rows if r["Флаг"] == "VALUE"]
            if vs:
                st.subheader("Value-сигналы")
                for r in vs:
                    st.success(f"{r['Рынок']}: {r['Моя %']}%, кэф {r['Кэф']}, value {r['Value']}")
            else:
                st.info("Value-сигналов нет")


def render_scan_tab(model):
    st.subheader("Скан матчей из odds.csv")
    st.caption("Все матчи с кэфами + value-сигналы")

    path = Path("data/odds.csv")
    if not path.exists():
        st.warning("data/odds.csv не найден")
        return

    o = pd.read_csv(path)
    o.columns = [c.strip().lower() for c in o.columns]
    if "date" not in o.columns:
        st.warning("Нет колонки date")
        return
    o["date"] = pd.to_datetime(o["date"], dayfirst=True, errors="coerce")

    today = pd.Timestamp.now().normalize()
    days = st.slider("Дней вперёд", 1, 30, 14)
    end = today + pd.Timedelta(days=days)
    o = o[(o["date"] >= today) & (o["date"] <= end)].copy()

    if o.empty:
        st.info(f"Нет матчей в окне {today.date()} — {end.date()}")
        return

    threshold = st.slider("Мин. value", 1.00, 1.50, 1.05, 0.01)
    min_odd = st.slider("Мин. кэф", 1.0, 3.0, 1.5, 0.1)

    if not st.button("Сканировать", type="primary"):
        return

    signals = []
    bar = st.progress(0)
    for i, (_, row) in enumerate(o.iterrows()):
        bar.progress((i + 1) / len(o))
        try:
            pred = model.predict(row["home"], row["away"])
        except ValueError:
            continue
        g = market_from_matrix(pred["mtx_goals"])
        for name, key, col in (("П1", "1", "odd_1"), ("X", "X", "odd_x"), ("П2", "2", "odd_2")):
            odd = row.get(col)
            if pd.isna(odd):
                continue
            odd = float(odd)
            if odd < min_odd:
                continue
            my = g[key]
            v = my * odd
            if v >= threshold:
                signals.append({
                    "Дата": row["date"].strftime("%d.%m.%Y"),
                    "Матч": f"{row['home']} - {row['away']}",
                    "Рынок": name,
                    "Моя %": round(my*100, 1),
                    "Кэф": odd,
                    "Value": round(v, 3),
                })
    bar.empty()

    if signals:
        sdf = pd.DataFrame(signals).sort_values("Value", ascending=False)
        st.success(f"Найдено {len(signals)} сигналов")
        st.dataframe(sdf, width="stretch", hide_index=True)
        csv = sdf.to_csv(index=False).encode("utf-8-sig")
        st.download_button("Скачать CSV", csv, "signals.csv", "text/csv")
    else:
        st.info("Сигналов не найдено")


def main():
    st.title("Football Model")
    cfg, model, df = load_model()

    mode = st.radio("Режим", ["Прогноз матча", "Скан матчей"], horizontal=True)
    st.divider()

    if mode == "Прогноз матча":
        render_match_tab(model, df)
    else:
        render_scan_tab(model)


if __name__ == "__main__":
    main()
'''

with open("app_v2.py", "w", encoding="utf-8") as f:
    f.write(CONTENT)

print(f"OK, записано {len(CONTENT)} символов в app_v2.py")