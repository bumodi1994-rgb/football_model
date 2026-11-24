"""Streamlit-дашборд: детальная аналитика по матчу."""
import streamlit as st
import pandas as pd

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
    return cfg, model


def market_table(m, lines, over_prefix="over_"):
    rows = []
    for line in lines:
        over = m.get(f"{over_prefix}{line}", None)
        if over is None:
            continue
        under = m.get(f"under_{line}", 1.0 - over)
        rows.append({
            "Линия": line,
            "ТБ %": round(over * 100, 2),
            "ТМ %": round(under * 100, 2),
        })
    return pd.DataFrame(rows)


def show_market(m, lines, lam_pair, title, over_prefix="over_"):
    st.subheader(title)
    if lam_pair:
        st.caption(
            f"λ хозяев = {lam_pair[0]:.2f}, λ гостей = {lam_pair[1]:.2f}, "
            f"сумма = {sum(lam_pair):.2f}"
        )
    df = market_table(m, lines, over_prefix)
    if df.empty:
        st.info("Нет данных")
        return
    st.dataframe(df, use_container_width=True, hide_index=True)


def main():
    st.title("Football Model — аналитика матча")
    st.caption(
        "Введите точные имена команд (как в базе) и, опционально, кэфы букмекера."
    )

    cfg, model = load_model()

    col1, col2 = st.columns(2)
    with col1:
        home = st.text_input("Хозяева", value="Манчестер Сити")
    with col2:
        away = st.text_input("Гости", value="Арсенал")

    with st.expander("Кэфы букмекера (опционально)", expanded=False):
        c1, c2, c3 = st.columns(3)
        odd_1 = c1.number_input("П1", min_value=0.0, format="%.2f", value=1.70)
        odd_x = c2.number_input("X", min_value=0.0, format="%.2f", value=3.80)
        odd_2 = c3.number_input("П2", min_value=0.0, format="%.2f", value=4.50)

    if not st.button("Рассчитать", type="primary"):
        st.stop()

    try:
        pred = model.predict(home, away)
    except ValueError as e:
        st.error(f"Команда не найдена: {e}")
        st.info("Проверьте точное написание. Список команд — в data/history.csv.")
        st.stop()

    g  = market_from_matrix(pred["mtx_goals"])
    c  = market_from_matrix(pred["mtx_cards"])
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
        t2.metric("X",  f"{g['X']*100:.1f}%")
        t3.metric("П2", f"{g['2']*100:.1f}%")

        st.subheader("Двойной шанс")
        d1, d2, d3 = st.columns(3)
        d1.metric("1X", f"{g['1X']*100:.1f}%")
        d2.metric("12", f"{g['12']*100:.1f}%")
        d3.metric("X2", f"{g['X2']*100:.1f}%")

        show_market(g, [0.5, 1.5, 2.5, 3.5, 4.5, 5.5],
                    pred["lambda_goals"], "Тоталы (ТБ/ТМ)")

        st.subheader("Азиатские тоталы")
        az_rows = []
        for line in (1.75, 2.25, 2.75, 3.25):
            v = g.get(f"over_{line}")
            if v is not None:
                az_rows.append({"Линия": line, "ТБ %": round(v*100, 2)})
        if az_rows:
            st.dataframe(pd.DataFrame(az_rows), use_container_width=True, hide_index=True)

        st.subheader("Обе забьют")
        b1, b2 = st.columns(2)
        b1.metric("ДА",  f"{g['btts_yes']*100:.1f}%")
        b2.metric("НЕТ", f"{g['btts_no']*100:.1f}%")

        st.subheader("Форы (хозяева)")
        ah_rows = []
        for line in (-2.5, -1.5, -0.5, 0.5, 1.5, 2.5):
            v = g.get(f"ah_h_{line}")
            if v is not None:
                ah_rows.append({"Фора": line, "%": round(v*100, 2)})
        if ah_rows:
            st.dataframe(pd.DataFrame(ah_rows), use_container_width=True, hide_index=True)

        st.subheader("Точный счёт (топ-10)")
        cs = []
        for h in range(6):
            for a in range(6):
                v = g.get(f"cs_{h}_{a}")
                if v is not None:
                    cs.append({"Счёт": f"{h}:{a}", "%": round(v*100, 2)})
        cs = sorted(cs, key=lambda x: -x["%"])[:10]
        if cs:
            st.dataframe(pd.DataFrame(cs), use_container_width=True, hide_index=True)

    with tab2:
        show_market(c, [2.5, 3.5, 4.5, 5.5, 6.5],
                    pred["lambda_cards"], "Жёлтые карточки")

    with tab3:
        show_market(co, [7.5, 8.5, 9.5, 10.5, 11.5, 12.5],
                    pred["lambda_corners"], "Угловые")

    with tab4:
        show_market(of, [1.5, 2.5, 3.5, 4.5, 5.5],
                    pred["lambda_offsides"], "Офсайды")

    with tab5:
        show_market(fo, [16.5, 18.5, 20.5, 22.5, 24.5, 26.5],
                    pred["lambda_fouls"], "Фолы")

    with tab6:
        if not (odd_1 > 0 and odd_x > 0 and odd_2 > 0):
            st.info("Введите кэфы П1/X/П2 в панели сверху, чтобы увидеть сравнение.")
        else:
            invs = [1/odd_1, 1/odd_x, 1/odd_2]
            s = sum(invs)
            fair = [i/s for i in invs]
            my = [g["1"], g["X"], g["2"]]
            rows = []
            for name, my_p, fair_p, odd in zip(
                ["П1", "X", "П2"], my, fair, [odd_1, odd_x, odd_2]
            ):
                v = my_p * odd
                rows.append({
                    "Рынок": name,
                    "Моя %": round(my_p*100, 2),
                    "Бук %": round(fair_p*100, 2),
                    "Кэф": odd,
                    "Value": round(v, 3),
                    "Флаг": "VALUE" if v > 1.05 else "",
                })
            st.subheader("Сравнение с букмекером")
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

            st.subheader("Value-сигналы (value > 1.05)")
            vs = [r for r in rows if r["Флаг"] == "VALUE"]
            if vs:
                for r in vs:
                    st.success(
                        f"{r['Рынок']}: модель {r['Моя %']}%, "
                        f"кэф {r['Кэф']}, value {r['Value']}"
                    )
            else:
                st.info("Value-сигналов нет.")


if __name__ == "__main__":
    main()
