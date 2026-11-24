"""Создаёт файлы для вторичных рынков."""
from pathlib import Path
import csv

ADD_ODDS = """\"\"\"CLI для ручного ввода кэфов на вторичные рынки.

Использование:
    py add_odds_secondary.py \"Барселона\" \"Реал Мадрид\" cards 4.5 1.85 1.95
    py add_odds_secondary.py \"Барселона\" \"Реал Мадрид\" corners 10.5 1.90 1.90
    py add_odds_secondary.py --list
\"\"\"
import argparse
import csv
from datetime import date
from pathlib import Path

PATH = Path(\"data/odds_secondary.csv\")
HEADER = [\"date\", \"home\", \"away\", \"market\", \"line\", \"odd_over\", \"odd_under\"]
MARKETS = (\"cards\", \"corners\", \"fouls\", \"offsides\")


def load_rows():
    if not PATH.exists():
        return []
    with PATH.open(\"r\", encoding=\"utf-8-sig\", newline=\"\") as f:
        r = csv.reader(f)
        hdr = next(r, None)
        if hdr != HEADER:
            return []
        return list(r)


def save_rows(rows):
    PATH.parent.mkdir(parents=True, exist_ok=True)
    with PATH.open(\"w\", encoding=\"utf-8-sig\", newline=\"\") as f:
        w = csv.writer(f)
        w.writerow(HEADER)
        w.writerows(rows)


def cmd_add(home, away, market, line, odd_over, odd_under, date_str):
    market = market.lower()
    if market not in MARKETS:
        print(f\"Ошибка: market = {market}, допустимо: {MARKETS}\")
        return
    rows = load_rows()
    new_row = [date_str, home, away, market, f\"{line:.2f}\",
               f\"{odd_over:.2f}\", f\"{odd_under:.2f}\"]
    for i, r in enumerate(rows):
        if (r[0] == date_str and r[1] == home and r[2] == away
                and r[3] == market and abs(float(r[4]) - line) < 0.01):
            print(f\"Обновляю: {r} -> {new_row}\")
            rows[i] = new_row
            save_rows(rows)
            return
    rows.append(new_row)
    save_rows(rows)
    print(f\"Добавлено: {new_row}\")


def cmd_list():
    rows = load_rows()
    if not rows:
        print(\"Файл пуст\")
        return
    for r in rows:
        print(r)


def main():
    p = argparse.ArgumentParser()
    p.add_argument(\"home\", nargs=\"?\")
    p.add_argument(\"away\", nargs=\"?\")
    p.add_argument(\"market\", nargs=\"?\")
    p.add_argument(\"line\", nargs=\"?\", type=float)
    p.add_argument(\"odd_over\", nargs=\"?\", type=float)
    p.add_argument(\"odd_under\", nargs=\"?\", type=float)
    p.add_argument(\"--date\", default=None)
    p.add_argument(\"--list\", action=\"store_true\")
    args = p.parse_args()
    if args.list:
        cmd_list()
        return
    if not (args.home and args.away and args.market
            and args.line and args.odd_over and args.odd_under):
        p.print_help()
        return
    d = args.date or date.today().strftime(\"%d.%m.%Y\")
    cmd_add(args.home, args.away, args.market, args.line,
            args.odd_over, args.odd_under, d)


if __name__ == \"__main__\":
    main()
"""

APP_SECONDARY = """\"\"\"Streamlit: вторичные рынки.\"\"\"
import streamlit as st
import pandas as pd
from pathlib import Path

from football import load_config
from data import load_history, load_ratings
from model import FootballModel
from markets import market_from_matrix

st.set_page_config(page_title=\"Secondary Markets\", layout=\"wide\")


@st.cache_resource(show_spinner=\"Загружаем модель...\")
def load_model():
    cfg = load_config()
    df = load_history(cfg[\"paths\"][\"history\"])
    ratings = load_ratings(cfg[\"paths\"][\"ratings\"])
    model = FootballModel(cfg)
    model.fit(df, ratings, verbose=False)
    return cfg, model, df


@st.cache_data(show_spinner=False)
def teams(df):
    return sorted(set(df[\"home\"]).union(df[\"away\"]))


def load_secondary():
    p = Path(\"data/odds_secondary.csv\")
    if not p.exists():
        return pd.DataFrame()
    d = pd.read_csv(p)
    d.columns = [c.strip().lower() for c in d.columns]
    if \"date\" in d.columns:
        d[\"date\"] = pd.to_datetime(d[\"date\"], dayfirst=True, errors=\"coerce\")
    return d


def market_table(m, lines, lam_pair, title):
    st.subheader(title)
    if lam_pair:
        st.caption(
            f\"λ хозяев = {lam_pair[0]:.2f}, λ гостей = {lam_pair[1]:.2f}, \"
            f\"сумма = {sum(lam_pair):.2f}\"
        )
    rows = []
    for line in lines:
        over = m.get(f\"over_{line}\")
        if over is None:
            continue
        rows.append({\"Линия\": line, \"ТБ %\": round(over * 100, 2),
                     \"ТМ %\": round((1 - over) * 100, 2)})
    if rows:
        st.dataframe(pd.DataFrame(rows), width=\"stretch\", hide_index=True)
    else:
        st.info(\"Нет данных\")


def value_table(m, secondary_df, home, away, market, lines, title):
    st.subheader(title)
    rows = []
    for line in lines:
        over = m.get(f\"over_{line}\")
        if over is None:
            continue
        under = 1 - over
        odd_o = odd_u = None
        if not secondary_df.empty:
            sub = secondary_df[
                (secondary_df[\"home\"] == home)
                & (secondary_df[\"away\"] == away)
                & (secondary_df[\"market\"] == market)
                & (secondary_df[\"line\"].astype(float) == line)
            ]
            if not sub.empty:
                row = sub.iloc[-1]
                odd_o = float(row[\"odd_over\"])
                odd_u = float(row[\"odd_under\"])
        v_o = round(over * odd_o, 3) if odd_o else None
        v_u = round(under * odd_u, 3) if odd_u else None
        rows.append({\"Линия\": line, \"ТБ %\": round(over * 100, 2),
                     \"Кэф ТБ\": odd_o or \"—\", \"Value ТБ\": v_o if v_o else \"—\",
                     \"ТМ %\": round(under * 100, 2),
                     \"Кэф ТМ\": odd_u or \"—\", \"Value ТМ\": v_u if v_u else \"—\"})
    st.dataframe(pd.DataFrame(rows), width=\"stretch\", hide_index=True)


def main():
    st.title(\"Вторичные рынки\")
    cfg, model, df = load_model()
    secondary = load_secondary()
    all_teams = teams(df)
    c1, c2 = st.columns(2)
    with c1:
        home = st.selectbox(\"Хозяева\", all_teams, index=0)
    with c2:
        away = st.selectbox(\"Гости\", all_teams, index=1)
    if not st.button(\"Рассчитать\", type=\"primary\"):
        return
    try:
        pred = model.predict(home, away)
    except ValueError as e:
        st.error(f\"Команда не найдена: {e}\")
        return
    st.divider()
    tab1, tab2, tab3, tab4 = st.tabs([\"Карточки\", \"Углы\", \"Фолы\", \"Офсайды\"])
    c = market_from_matrix(pred[\"mtx_cards\"])
    co = market_from_matrix(pred[\"mtx_corners\"])
    fo = market_from_matrix(pred[\"mtx_fouls\"])
    of = market_from_matrix(pred[\"mtx_offsides\"])
    with tab1:
        market_table(c, [2.5, 3.5, 4.5, 5.5, 6.5], pred[\"lambda_cards\"], \"Карточки — модель\")
        st.divider()
        value_table(c, secondary, home, away, \"cards\",
                    [2.5, 3.5, 4.5, 5.5, 6.5], \"Карточки — value\")
    with tab2:
        market_table(co, [7.5, 8.5, 9.5, 10.5, 11.5], pred[\"lambda_corners\"], \"Углы — модель\")
        st.divider()
        value_table(co, secondary, home, away, \"corners\",
                    [7.5, 8.5, 9.5, 10.5, 11.5], \"Углы — value\")
    with tab3:
        market_table(fo, [16.5, 18.5, 20.5, 22.5, 24.5, 26.5], pred[\"lambda_fouls\"], \"Фолы — модель\")
        st.divider()
        value_table(fo, secondary, home, away, \"fouls\",
                    [16.5, 18.5, 20.5, 22.5, 24.5, 26.5], \"Фолы — value\")
    with tab4:
        market_table(of, [1.5, 2.5, 3.5, 4.5], pred[\"lambda_offsides\"], \"Офсайды — модель\")
        st.divider()
        value_table(of, secondary, home, away, \"offsides\",
                    [1.5, 2.5, 3.5, 4.5], \"Офсайды — value\")


if __name__ == \"__main__\":
    main()
"""

Path("add_odds_secondary.py").write_text(ADD_ODDS, encoding="utf-8")
Path("app_secondary.py").write_text(APP_SECONDARY, encoding="utf-8")

p = Path("data/odds_secondary.csv")
p.parent.mkdir(parents=True, exist_ok=True)
if not p.exists():
    with p.open("w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerow(
            ["date", "home", "away", "market", "line", "odd_over", "odd_under"]
        )
    print(f"Создан: {p}")
else:
    print(f"Уже существует: {p}")

print("OK: add_odds_secondary.py, app_secondary.py, data/odds_secondary.csv")
