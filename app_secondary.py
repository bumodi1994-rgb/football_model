"""Streamlit: вторичные рынки."""
import streamlit as st
import pandas as pd
from pathlib import Path

from football import load_config
from data import load_history, load_ratings
from model import FootballModel
from markets import market_from_matrix

st.set_page_config(page_title="Secondary Markets", layout="wide")


@st.cache_resource(show_spinner="Загружаем модель...")
def load_model():
    cfg = load_config()
    df = load_history(cfg["paths"]["history"])
    ratings = load_ratings(cfg["paths"]["ratings"])
    model = FootballModel(cfg)
    model.fit(df, ratings, verbose=False)
    return cfg, model, df


@st.cache_data(show_spinner=False)
def teams(df):
    return sorted(set(df["home"]).union(df["away"]))


def load_secondary():
    p = Path("data/odds_secondary.csv")
    if not p.exists():
        return pd.DataFrame()
    d = pd.read_csv(p)
    d.columns = [c.strip().lower() for c in d.columns]
    if "date" in d.columns:
        d["date"] = pd.to_datetime(d["date"], dayfirst=True, errors="coerce")
    return d


def market_table(m, lines, lam_pair, title):
    st.subheader(title)
    if lam_pair:
        st.caption(
            f"λ хозяев = {lam_pair[0]:.2f}, λ гостей = {lam_pair[1]:.2f}, "
            f"сумма = {sum(lam_pair):.2f}"
        )
    rows = []
    for line in lines:
        over = m.get(f"over_{line}")
        if over is None:
            continue
        rows.append({"Линия": line, "ТБ %": round(over * 100, 2),
                     "ТМ %": round((1 - over) * 100, 2)})
    if rows:
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
    else:
        st.info("Нет данных")


def value_table(m, secondary_df, home, away, market, lines, title):
    st.subheader(title)
    rows = []
    for line in lines:
        over = m.get(f"over_{line}")
        if over is None:
            continue
        under = 1 - over
        odd_o = odd_u = None
        if not secondary_df.empty:
            sub = secondary_df[
                (secondary_df["home"] == home)
                & (secondary_df["away"] == away)
                & (secondary_df["market"] == market)
                & (secondary_df["line"].astype(float) == line)
            ]
            if not sub.empty:
                row = sub.iloc[-1]
                odd_o = float(row["odd_over"])
                odd_u = float(row["odd_under"])
        v_o = round(over * odd_o, 3) if odd_o else None
        v_u = round(under * odd_u, 3) if odd_u else None
        rows.append({"Линия": line, "ТБ %": round(over * 100, 2),
                     "Кэф ТБ": odd_o or "—", "Value ТБ": v_o if v_o else "—",
                     "ТМ %": round(under * 100, 2),
                     "Кэф ТМ": odd_u or "—", "Value ТМ": v_u if v_u else "—"})
    st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)


def main():
    st.title("Вторичные рынки")
    cfg, model, df = load_model()
    secondary = load_secondary()
    all_teams = teams(df)
    c1, c2 = st.columns(2)
    with c1:
        home = st.selectbox("Хозяева", all_teams, index=0)
    with c2:
        away = st.selectbox("Гости", all_teams, index=1)
    if not st.button("Рассчитать", type="primary"):
        return
    try:
        pred = model.predict(home, away)
    except ValueError as e:
        st.error(f"Команда не найдена: {e}")
        return
    st.divider()
    tab1, tab2, tab3, tab4 = st.tabs(["Карточки", "Углы", "Фолы", "Офсайды"])
    c = market_from_matrix(pred["mtx_cards"])
    co = market_from_matrix(pred["mtx_corners"])
    fo = market_from_matrix(pred["mtx_fouls"])
    of = market_from_matrix(pred["mtx_offsides"])
    with tab1:
        market_table(c, [2.5, 3.5, 4.5, 5.5, 6.5], pred["lambda_cards"], "Карточки — модель")
        st.divider()
        value_table(c, secondary, home, away, "cards",
                    [2.5, 3.5, 4.5, 5.5, 6.5], "Карточки — value")
    with tab2:
        market_table(co, [7.5, 8.5, 9.5, 10.5, 11.5], pred["lambda_corners"], "Углы — модель")
        st.divider()
        value_table(co, secondary, home, away, "corners",
                    [7.5, 8.5, 9.5, 10.5, 11.5], "Углы — value")
    with tab3:
        market_table(fo, [16.5, 18.5, 20.5, 22.5, 24.5, 26.5], pred["lambda_fouls"], "Фолы — модель")
        st.divider()
        value_table(fo, secondary, home, away, "fouls",
                    [16.5, 18.5, 20.5, 22.5, 24.5, 26.5], "Фолы — value")
    with tab4:
        market_table(of, [1.5, 2.5, 3.5, 4.5], pred["lambda_offsides"], "Офсайды — модель")
        st.divider()
        value_table(of, secondary, home, away, "offsides",
                    [1.5, 2.5, 3.5, 4.5], "Офсайды — value")


if __name__ == "__main__":
    main()
