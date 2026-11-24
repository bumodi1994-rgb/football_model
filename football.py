#!/usr/bin/env python3
"""
Football Probability Model
==========================

Программа расчёта вероятностей футбольных матчей.

Использование:
    python football.py update                   # подтянуть свежие данные с ruscore.ru
    python football.py update --retrain         # + переобучить модель
    python football.py init                     # создать структуру проекта
    python football.py demo                     # демо-данные + прогноз
    python football.py train                    # обучить модель
    python football.py predict HOME AWAY        # прогноз матча
    python football.py predict HOME AWAY --odds 2.20 3.40 3.80
    python football.py scan                     # все пары из лиги
    python football.py value --odds odds.csv    # value-ставки по списку матчей
    python football.py backtest                 # проверить модель на истории
    python football.py calibrate                # подобрать ρ
    python football.py report                   # отчёт по логу ставок
"""

from __future__ import annotations

import argparse
import os
import sys

import pandas as pd
import yaml

# Локальные модули
from data import load_history, load_ratings, load_odds
from model import FootballModel
from reports import print_prediction
from storage import (
    save_state, load_state, add_prediction, update_result,
    compute_roi, load_log,
)
from demo import generate_demo
from data_ruscore import update_from_last as ruscore_update


DEFAULT_CONFIG = "config.yaml"


# =========================================================
# Работа с конфигом
# =========================================================

def load_config(path: str = DEFAULT_CONFIG) -> dict:
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"Файл конфигурации не найден: {path}\n"
            f"Запусти: python football.py init"
        )
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def save_config(cfg: dict, path: str = DEFAULT_CONFIG):
    with open(path, "w", encoding="utf-8") as f:
        yaml.safe_dump(cfg, f, allow_unicode=True, sort_keys=False)


def default_config() -> dict:
    return {
        "model": {
            "half_life_days": 90,
            "rho": -0.10,
            "max_goals": 10,
            "first_half_share": 0.45,
            "cards_1h_share": 0.40,
            "corners_1h_share": 0.47,
            "offsides_1h_share": 0.50,
            "fouls_1h_share": 0.48,
            "bayes_k": 6.0,
        },
        "elo": {"k": 20, "start": 1500, "home_bonus": 65},
        "betting": {
            "value_threshold": 1.20,
            "min_value": 1.03,
            "max_stake_pct": 0.02,
            "bankroll": 10000,
        },
        "data": {"min_matches": 10, "top_rating": 2, "weak_rating": 4},
        "paths": {
            "history": "data/history.csv",
            "ratings": "data/ratings.csv",
            "log": "data/predictions.csv",
            "state": "data/model_state.json",
            "odds": "data/odds.csv",
        },
    }


# =========================================================
# Команды
# =========================================================

def cmd_init(args):
    """Создаёт структуру проекта."""
    print("Инициализация проекта...")
    cfg = default_config()

    os.makedirs("data", exist_ok=True)
    save_config(cfg)

    # Пустая история с заголовками
    hist_path = cfg["paths"]["history"]
    if not os.path.exists(hist_path):
        pd.DataFrame(columns=[
            "date", "home", "away", "home_goals", "away_goals",
            "home_goals_1h", "away_goals_1h",
            "home_yellow", "away_yellow",
            "home_corners", "away_corners",
            "home_offsides", "away_offsides",
            "home_fouls", "away_fouls",
        ]).to_csv(hist_path, index=False, encoding="utf-8-sig")

    # Пустые рейтинги
    ratings_path = cfg["paths"]["ratings"]
    if not os.path.exists(ratings_path):
        pd.DataFrame(columns=["team", "rating"]).to_csv(
            ratings_path, index=False, encoding="utf-8-sig"
        )

    print("  ✓ config.yaml")
    print(f"  ✓ {hist_path}")
    print(f"  ✓ {ratings_path}")
    print()
    print("Дальше:")
    print("  1. Заполни data/history.csv матчами")
    print("  2. Заполни data/ratings.csv (team,rating)")
    print("  3. Запусти: python football.py train")
    print("  4. Прогноз: python football.py predict \"Арсенал\" \"Челси\"")


def cmd_demo(args):
    """Создаёт демо-данные и делает прогноз."""
    cfg = load_config()
    print("Генерация демо-данных...")
    generate_demo(n=400, path=cfg["paths"]["history"])

    print()
    print("Обучение модели...")
    df = load_history(cfg["paths"]["history"])
    ratings = load_ratings(cfg["paths"]["ratings"])

    model = FootballModel(cfg)
    model.fit(df, ratings)

    teams = sorted(model.goals_stats.attack_home.keys())
    print()
    print(f"Команды ({len(teams)}): {', '.join(teams[:10])}...")

    if len(teams) >= 2:
        home, away = teams[0], teams[1]
        pred = model.predict(home, away)
        print_prediction(pred, odds={"1": 2.20, "X": 3.40, "2": 3.80})


def cmd_train(args):
    """Обучает модель."""
    cfg = load_config()
    print("Загрузка данных...")
    df = load_history(cfg["paths"]["history"])
    ratings = load_ratings(cfg["paths"]["ratings"])

    print("Обучение...")
    model = FootballModel(cfg)
    model.fit(df, ratings)

    # Сохраняем состояние
    last_date = df["date"].max().strftime("%Y-%m-%d")
    save_state(cfg["paths"]["state"], model.elo, model.league, last_date)
    print(f"  ✓ Модель сохранена (последний матч: {last_date})")

    # Показываем топ-5 команд по Elo
    print()
    print("  Топ-10 по Elo:")
    top = sorted(model.elo.items(), key=lambda x: -x[1])[:10]
    for i, (t, e) in enumerate(top, 1):
        print(f"    {i:>2}. {t:<20} {e:.0f}")
def cmd_update(args):
    """Подтягивает свежие матчи с ruscore.ru в data/history.csv.

    Опции:
        --days N        если CSV пуст, начать с N дней назад (по умолчанию 30)
        --retrain       после обновления сразу обучить модель
    """
    cfg = load_config()
    csv_path = cfg["paths"]["history"]

    print(f"Обновление {csv_path} с ruscore.ru...")
    from pathlib import Path
    added = ruscore_update(Path(csv_path), max_days=args.days)
    print(f"  ✓ Добавлено новых матчей: {added}")

    if args.retrain:
        print()
        print("Переобучение модели...")
        df = load_history(csv_path)
        ratings = load_ratings(cfg["paths"]["ratings"])
        model = FootballModel(cfg)
        model.fit(df, ratings)
        last_date = df["date"].max().strftime("%Y-%m-%d")
        save_state(cfg["paths"]["state"], model.elo, model.league, last_date)
        print(f"  ✓ Модель сохранена (последний матч: {last_date})")


def cmd_predict(args):
    """Прогноз на матч."""
    cfg = load_config()
    df = load_history(cfg["paths"]["history"])
    ratings = load_ratings(cfg["paths"]["ratings"])

    model = FootballModel(cfg)
    model.fit(df, ratings, verbose=False)

    pred = model.predict(args.home, args.away)

    odds = None
    if args.odds:
        if len(args.odds) != 3:
            print("Ошибка: --odds принимает 3 числа (П1 X П2)")
            sys.exit(1)
        odds = {"1": args.odds[0], "X": args.odds[1], "2": args.odds[2]}

    print_prediction(pred, odds)

    # Логируем value-ставки
    if odds:
        from markets import market_from_matrix
        g = market_from_matrix(pred["mtx_goals"])
        found = []
        for name, key in (("П1", "1"), ("X", "X"), ("П2", "2")):
            my = g[key]
            odd = odds[key]
            v = my * odd
            if v > cfg["betting"]["value_threshold"]:
                found.append((name, my, odd, v))

        if found:
            print()
            print("  ── VALUE-СТАВКИ ──")
            bank = cfg["betting"]["bankroll"]
            max_stake = bank * cfg["betting"]["max_stake_pct"]
            for name, my, odd, v in found:
                stake = round(max_stake, 2)
                print(f"    {name}: моя {my*100:.2f}%, кэф {odd:.2f}, "
                      f"value {v:.3f}, ставка {stake}")

            if args.log:
                for name, my, odd, v in found:
                    idx = add_prediction(
                        cfg["paths"]["log"],
                        pd.Timestamp.today().strftime("%Y-%m-%d"),
                        args.home, args.away,
                        name, my, odd,
                        round(max_stake, 2)
                    )
                    print(f"    → запись #{idx} добавлена в лог")


def cmd_scan(args):
    """Сканирует все пары команд и находит value."""
    cfg = load_config()
    df = load_history(cfg["paths"]["history"])
    ratings = load_ratings(cfg["paths"]["ratings"])
    odds_df = load_odds(cfg["paths"]["odds"])

    model = FootballModel(cfg)
    model.fit(df, ratings, verbose=False)


    # Фильтр: матчи на сегодня + 1 день по московскому времени
    import pandas as pd
    if not odds_df.empty and "date" in odds_df.columns:
        today_msk = pd.Timestamp.now(tz="Europe/Moscow").normalize().tz_localize(None)
        days_ahead = getattr(args, "days", 1)
        end_msk = today_msk + pd.Timedelta(days=days_ahead)
        odds_df = odds_df[(odds_df["date"] >= today_msk) & (odds_df["date"] <= end_msk)]
        print(f"Окно (МСК): {today_msk.strftime('%d.%m.%Y')} — {end_msk.strftime('%d.%m.%Y')}")
    if odds_df.empty:
        print(f"Нет матчей в окне {today_msk.strftime('%d.%m.%Y')} — {end_msk.strftime('%d.%m.%Y')}.")
        print("(данные в odds.csv есть, но все матчи вне этого окна)")
        return

    from markets import market_from_matrix

    threshold = cfg["betting"]["value_threshold"]
    print(f"Сканирование {len(odds_df)} матчей (порог value: {threshold})")
    print()

    found = []
    for _, row in odds_df.iterrows():
        home, away = row["home"], row["away"]
        try:
            pred = model.predict(home, away)
        except ValueError:
            continue

        g = market_from_matrix(pred["mtx_goals"])
        for name, key, odd_col in (
            ("П1", "1", "odd_1"),
            ("X", "X", "odd_x"),
            ("П2", "2", "odd_2"),
        ):
            if odd_col not in row or pd.isna(row[odd_col]):
                continue
            odd = float(row[odd_col])
            my = g[key]
            v = my * odd
            if v >= threshold:
                found.append({
                    "match": f"{home} - {away}",
                    "market": name,
                    "prob": my,
                    "odd": odd,
                    "value": v,
                })

    if not found:
        print("  Value-ставок не найдено")
        return

    found.sort(key=lambda x: -x["value"])

    print(f"  {'Матч':<35} {'Рынок':<6} {'Моя':>8} {'Кэф':>7} {'Value':>8}")
    print(f"  {'-'*35} {'-'*6} {'-'*8} {'-'*7} {'-'*8}")
    for f in found:
        print(f"  {f['match']:<35} {f['market']:<6} "
              f"{f['prob']*100:>7.2f}% {f['odd']:>7.2f} {f['value']:>8.3f}")


def cmd_value(args):
    """Ищет value-ставки по указанным матчам и кэфам."""
    cmd_scan(args)


def cmd_backtest(args):
    """Бэктест модели на истории."""
    from backtest import backtest

    cfg = load_config()
    df = load_history(cfg["paths"]["history"])
    ratings = load_ratings(cfg["paths"]["ratings"])

    if len(df) < 30:
        print(f"Слишком мало данных для бэктеста: {len(df)} матчей")
        return

    print("Бэктест модели...")
    backtest(df, cfg, ratings, train_share=args.train_share)


def cmd_calibrate(args):
    """Подбирает оптимальные параметры."""
    from backtest import optimize_rho

    cfg = load_config()
    df = load_history(cfg["paths"]["history"])
    ratings = load_ratings(cfg["paths"]["ratings"])

    print("Калибровка ρ (Dixon-Coles)...")
    best_rho, best_ll = optimize_rho(df, cfg, ratings)

    print()
    if args.save:
        cfg["model"]["rho"] = best_rho
        save_config(cfg)
        print(f"  ✓ ρ = {best_rho:+.3f} сохранён в config.yaml")
    else:
        print(f"  ρ = {best_rho:+.3f} (не сохранён, используй --save)")


def cmd_report(args):
    """Отчёт по логу ставок."""
    cfg = load_config()
    path = cfg["paths"]["log"]

    if not os.path.exists(path):
        print("Лог прогнозов пуст.")
        return

    df = load_log(path)
    resolved = df[df["result"].notna()]
    pending = df[df["result"].isna()]

    print("=" * 60)
    print("  ОТЧЁТ ПО СТАВКАМ")
    print("=" * 60)
    print(f"  Всего:     {len(df)}")
    print(f"  Разрешено: {len(resolved)}")
    print(f"  В ожидании: {len(pending)}")

    if len(resolved) > 0:
        roi = compute_roi(path)
        print()
        print(f"  Оборот:        {roi['staked']:.2f}")
        print(f"  Прибыль:       {roi['profit']:+.2f}")
        print(f"  ROI:           {roi['roi']*100:+.2f}%")
        print(f"  Попаданий:     {roi['hit_rate']*100:.2f}%")
        print(f"  Средний кэф:   {roi['avg_odd']:.2f}")

        # По рынкам
        print()
        print("  ПО РЫНКАМ:")
        for market, sub in resolved.groupby("market"):
            if sub.empty:
                continue
            hit = sub["result"].astype(int).mean()
            profit = sub["profit"].astype(float).sum()
            stake = sub["stake"].astype(float).sum()
            roi_m = profit / stake if stake > 0 else 0
            print(f"    {market:<6} {len(sub):>4} ставок, "
                  f"попад. {hit*100:.1f}%, ROI {roi_m*100:+.2f}%")

    if args.list_pending and len(pending) > 0:
        print()
        print("  В ОЖИДАНИИ РЕЗУЛЬТАТА:")
        for idx, row in pending.iterrows():
            print(f"    #{idx}: {row['home']} - {row['away']} "
                  f"[{row['market']}] @ {row['odd']}")


def cmd_result(args):
    """Отмечает результат прогноза."""
    cfg = load_config()
    won = args.won == "1"
    update_result(cfg["paths"]["log"], args.idx, won)
    print(f"  ✓ Запись #{args.idx} обновлена: {'победа' if won else 'проигрыш'}")


# =========================================================
# CLI
# =========================================================

def main():
    parser = argparse.ArgumentParser(
        prog="football",
        description="Football Probability Model",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Примеры:
  python football.py init
  python football.py demo
  python football.py train
  python football.py predict "Арсенал" "Челси"
  python football.py predict "Арсенал" "Челси" --odds 2.20 3.40 3.80 --log
  python football.py scan
  python football.py backtest
  python football.py calibrate --save
  python football.py report --list-pending
  python football.py result 3 --won 1
        """
    )

    sub = parser.add_subparsers(dest="cmd", required=True)

    # init
    p_init = sub.add_parser("init", help="Создать структуру проекта")
    p_init.set_defaults(func=cmd_init)

    # demo
    p_demo = sub.add_parser("demo", help="Демо-данные и прогноз")
    p_demo.set_defaults(func=cmd_demo)

    # train
    p_train = sub.add_parser("train", help="Обучить модель")
    p_train.set_defaults(func=cmd_train)
        # update
    p_upd = sub.add_parser("update", help="Подтянуть свежие матчи с ruscore.ru")
    p_upd.add_argument("--days", type=int, default=30,
                       help="Если CSV пуст, начать с N дней назад (default: 30)")
    p_upd.add_argument("--retrain", action="store_true",
                       help="После обновления сразу переобучить модель")
    p_upd.set_defaults(func=cmd_update)

    # predict
    p_pred = sub.add_parser("predict", help="Прогноз матча")
    p_pred.add_argument("home", help="Хозяева")
    p_pred.add_argument("away", help="Гости")
    p_pred.add_argument("--odds", nargs=3, type=float,
                        help="Коэффициенты (П1 X П2)")
    p_pred.add_argument("--log", action="store_true",
                        help="Записать value-ставки в лог")
    p_pred.set_defaults(func=cmd_predict)

    # scan
    p_scan = sub.add_parser("scan", help="Найти value по всем матчам из odds.csv")
    p_scan.add_argument("--days", type=int, default=1,
                        help="Сколько дней вперёд сканировать (по умолчанию 1)")
    p_scan.set_defaults(func=cmd_scan)

    # value (alias)
    p_val = sub.add_parser("value", help="Алиас scan")
    p_val.set_defaults(func=cmd_value)

    # backtest
    p_bt = sub.add_parser("backtest", help="Бэктест на истории")
    p_bt.add_argument("--train-share", type=float, default=0.8,
                      help="Доля матчей для обучения (по умолчанию 0.8)")
    p_bt.set_defaults(func=cmd_backtest)

    # calibrate
    p_cal = sub.add_parser("calibrate", help="Подобрать ρ")
    p_cal.add_argument("--save", action="store_true",
                       help="Сохранить лучший ρ в config.yaml")
    p_cal.set_defaults(func=cmd_calibrate)

    # report
    p_rep = sub.add_parser("report", help="Отчёт по логу ставок")
    p_rep.add_argument("--list-pending", action="store_true",
                       help="Показать нерешённые прогнозы")
    p_rep.set_defaults(func=cmd_report)

    # result
    p_res = sub.add_parser("result", help="Отметить результат прогноза")
    p_res.add_argument("idx", type=int, help="Индекс записи в логе")
    p_res.add_argument("--won", choices=["0", "1"], required=True,
                       help="1 — зашла, 0 — проиграла")
    p_res.set_defaults(func=cmd_result)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
