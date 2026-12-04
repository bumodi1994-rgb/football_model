import streamlit as st
import pandas as pd
from pathlib import Path

from football import load_config
from data import load_history, load_ratings
from model import FootballModel
from markets import market_from_matrix

st.set_page_config(page_title="Football Model Pro", layout="wide")

@st.cache_resource(show_spinner="Загружаем модель...")
def load_model():
    cfg = load_config()
    df = load_history(cfg["paths"]["history"])
    ratings = load_ratings(cfg["paths"]["ratings"])
    # Защита от дубликатов колонок
    df = df.loc[:, ~df.columns.duplicated()]
    df = df.dropna(subset=["home", "away"])
    model = FootballModel(cfg)
    model.fit(df, ratings, verbose=False)
    return cfg, model, df

def show_form(df, team, n=5):
    team_matches = df[(df['home'] == team) | (df['away'] == team)].sort_values('date', ascending=False).head(n)
    rows = []
    for _, m in team_matches.iterrows():
        is_home = m['home'] == team
        goals_for = m['home_goals'] if is_home else m['away_goals']
        goals_against = m['away_goals'] if is_home else m['home_goals']
        if goals_for > goals_against: res = "🟢 В"
        elif goals_for == goals_against: res = "⚪ Н"
        else: res = "🔴 П"
        opponent = m['away'] if is_home else m['home']
        venue = "Д" if is_home else "Г"
        rows.append({"Дата": m['date'].strftime('%d.%m.%Y'), "Соперник": f"{venue} {opponent}", "Счет": f"{goals_for}:{goals_against}", "Результат": res})
    return pd.DataFrame(rows)

def show_h2h(df, home, away):
    h2h = df[((df['home'] == home) & (df['away'] == away)) | ((df['home'] == away) & (df['away'] == home))].sort_values('date', ascending=False)
    if h2h.empty: return None
    h2h = h2h.copy()
    h2h['date'] = h2h['date'].dt.strftime('%d.%m.%Y')
    return h2h[['date', 'home', 'away', 'home_goals', 'away_goals']].head(5)

def show_market(m, lines, lam_pair, title):
    st.subheader(title)
    if lam_pair:
        st.caption(f"λ хозяев = {lam_pair[0]:.2f}, λ гостей = {lam_pair[1]:.2f}, сумма = {sum(lam_pair):.2f}")
    rows = [{"Линия": l, "ТБ %": round(m[f"over_{l}"]*100, 2), "ТМ %": round((1-m[f"over_{l}"])*100, 2)} for l in lines if f"over_{l}" in m]
    if rows: st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    else: st.info("Нет данных")

def main():
    st.title("⚽ Football Model Pro")
    cfg, model, df = load_model()
    st.caption(f"Данные до {df['date'].max().date()}")

    mode = st.radio("Режим", ["Прогноз матча", "Скан матчей"], horizontal=True)
    st.divider()

    if mode == "Прогноз матча":
        teams = sorted(list(set(df["home"].astype(str).str.strip()) | set(df["away"].astype(str).str.strip())))
        c1, c2 = st.columns(2)
        with c1:
            hi = teams.index("Манчестер Сити") if "Манчестер Сити" in teams else 0
            home = st.selectbox("Хозяева", teams, index=hi)
        with c2:
            ai = teams.index("Арсенал") if "Арсенал" in teams else min(1, len(teams)-1)
            away = st.selectbox("Гости", teams, index=ai)

        st.subheader("📊 Последние матчи и история встреч")
        col1, col2 = st.columns(2)
        with col1:
            st.write(f"**Форма: {home}**")
            st.dataframe(show_form(df, home), hide_index=True, use_container_width=True)
        with col2:
            st.write(f"**Форма: {away}**")
            st.dataframe(show_form(df, away), hide_index=True, use_container_width=True)
        h2h_data = show_h2h(df, home, away)
        if h2h_data is not None:
            st.write("**История личных встреч (H2H)**")
            st.dataframe(h2h_data, hide_index=True, use_container_width=True)

        st.divider()
        
        if st.button("Рассчитать вероятности", type="primary"):
            try:
                pred = model.predict(home, away)
                g = market_from_matrix(pred["mtx_goals"])
                c = market_from_matrix(pred["mtx_cards"])
                co = market_from_matrix(pred["mtx_corners"])
                of = market_from_matrix(pred["mtx_offsides"])
                fo = market_from_matrix(pred["mtx_fouls"])

                m1, m2, m3 = st.columns(3)
                m1.metric("Elo хозяев", f"{pred['elo_home']:.0f}")
                m2.metric("Elo гостей", f"{pred['elo_away']:.0f}")
                m3.metric("λ голов", f"{pred['lambda_goals'][0]:.2f} / {pred['lambda_goals'][1]:.2f}")

                tab1, tab2, tab3, tab4, tab5 = st.tabs(["Голы", "Карточки", "Углы", "Фолы", "Офсайды"])
                with tab1:
                    t1, t2, t3 = st.columns(3)
                    t1.metric("П1", f"{g['1']*100:.1f}%")
                    t2.metric("X",  f"{g['X']*100:.1f}%")
                    t3.metric("П2", f"{g['2']*100:.1f}%")
                    show_market(g, [0.5, 1.5, 2.5, 3.5, 4.5, 5.5], pred["lambda_goals"], "Тоталы (ТБ/ТМ)")
                    st.metric("Обе забьют (ДА)", f"{g['btts_yes']*100:.1f}%")
                with tab2:
                    show_market(c, [2.5, 3.5, 4.5, 5.5, 6.5], pred["lambda_cards"], "Жёлтые карточки")
                with tab3:
                    show_market(co, [7.5, 8.5, 9.5, 10.5, 11.5], pred["lambda_corners"], "Угловые")
                with tab4:
                    show_market(fo, [16.5, 18.5, 20.5, 22.5, 24.5, 26.5], pred["lambda_fouls"], "Фолы")
                with tab5:
                    show_market(of, [1.5, 2.5, 3.5, 4.5], pred["lambda_offsides"], "Офсайды")

            except ValueError as e:
                st.error(f"Команда не найдена: {e}")

if __name__ == "__main__":
    main()
