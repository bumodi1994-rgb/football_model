"""Красивые отчёты."""

from __future__ import annotations

from markets import market_from_matrix


def _pct(x: float) -> str:
    return f"{x*100:.2f}%"


def _safe_print(m: dict, lines: tuple, prefix: str = "    "):
    """Печатает тоталы, пропуская отсутствующие ключи."""
    for line in lines:
        key = f"over_{line}"
        if key in m:
            print(f"{prefix}ТБ {line}:  {_pct(m[key])}")

def _has_data(m: dict, sanity_key: str, threshold: float = 0.05) -> bool:
    """True, если распределение осмысленно (не вырождено).
    sanity_key — ключ типа over_4.5 для карточек и т.п."""
    return m.get(sanity_key, 0.0) >= threshold


def print_prediction(pred: dict, odds: dict | None = None):
    """Печатает полный отчёт по матчу."""
    home, away = pred["home"], pred["away"]

    print()
    print("=" * 66)
    print(f"  {home}  vs  {away}")
    print("=" * 66)
    print(f"  Elo:      {pred['elo_home']:.0f}  vs  {pred['elo_away']:.0f}")
    print(f"  λ голов:  {pred['lambda_goals'][0]:.2f}  vs  {pred['lambda_goals'][1]:.2f}")
    if "lambda_cards" in pred:
        lc = pred["lambda_cards"]
        lco = pred["lambda_corners"]
        lo = pred["lambda_offsides"]
        lf = pred["lambda_fouls"]
        print(f"  λ карт:   {lc[0]:.2f}  vs  {lc[1]:.2f}   (сумма {lc[0]+lc[1]:.2f})")
        print(f"  λ углов:  {lco[0]:.2f}  vs  {lco[1]:.2f}   (сумма {lco[0]+lco[1]:.2f})")
        print(f"  λ офс:    {lo[0]:.2f}  vs  {lo[1]:.2f}   (сумма {lo[0]+lo[1]:.2f})")
        print(f"  λ фолов:  {lf[0]:.2f}  vs  {lf[1]:.2f}   (сумма {lf[0]+lf[1]:.2f})")

    g = market_from_matrix(pred["mtx_goals"])

    # ── ИСХОДЫ ──
    print()
    print("  ── ИСХОДЫ ──")
    print(f"    П1:  {_pct(g['1'])}   1X:  {_pct(g['1X'])}")
    print(f"    X:   {_pct(g['X'])}   12:  {_pct(g['12'])}")
    print(f"    П2:  {_pct(g['2'])}   X2:  {_pct(g['X2'])}")

    # ── ТОТАЛЫ ──
    print()
    print("  ── ТОТАЛЫ ──")
    for line in (0.5, 1.5, 2.5, 3.5, 4.5, 5.5):
        k_over = f"over_{line}"
        k_under = f"under_{line}"
        if k_over in g and k_under in g:
            print(f"    ТБ {line}:  {_pct(g[k_over])}   ТМ {line}:  {_pct(g[k_under])}")

    # ── АЗИАТСКИЕ ТОТАЛЫ ──
    print()
    print("  ── АЗИАТСКИЕ ТОТАЛЫ ──")
    for line in (1.75, 2.25, 2.75, 3.25):
        k = f"over_{line}"
        if k in g:
            print(f"    ТБ {line}:  {_pct(g[k])}")

    # ── ОБЕ ЗАБЬЮТ ──
    print()
    print("  ── ОБЕ ЗАБЬЮТ ──")
    print(f"    ДА:  {_pct(g['btts_yes'])}   НЕТ:  {_pct(g['btts_no'])}")

    # ── ФОРЫ ──
    print()
    print("  ── ФОРЫ (хозяева) ──")
    for line in (-2.5, -1.5, -0.5, 0.5, 1.5, 2.5):
        k = f"ah_h_{line}"
        if k in g:
            print(f"    Ф1 {line:+.1f}:  {_pct(g[k])}")

    # ── ТОЧНЫЙ СЧЁТ ──
    print()
    print("  ── ТОЧНЫЙ СЧЁТ (топ-7) ──")
    scores = []
    for h in range(6):
        for a in range(6):
            key = f"cs_{h}_{a}"
            if key in g:
                scores.append((h, a, g[key]))
    scores.sort(key=lambda x: -x[2])
    for h, a, p in scores[:7]:
        print(f"    {h}:{a}  —  {_pct(p)}")

    # ── ЖЁЛТЫЕ КАРТОЧКИ ──
    c = market_from_matrix(pred["mtx_cards"])
    if _has_data(c, "over_4.5"):
        print()
        print("  ── ЖЁЛТЫЕ КАРТОЧКИ ──")
        _safe_print(c, (2.5, 3.5, 4.5, 5.5))

    # ── УГЛОВЫЕ ──
    co = market_from_matrix(pred["mtx_corners"])
    if _has_data(co, "over_9.5"):
        print()
        print("  ── УГЛОВЫЕ ──")
        _safe_print(co, (7.5, 8.5, 9.5, 10.5, 11.5))

    # ── ОФСАЙДЫ ──
    o = market_from_matrix(pred["mtx_offsides"])
    if _has_data(o, "over_2.5"):
        print()
        print("  ── ОФСАЙДЫ ──")
        _safe_print(o, (1.5, 2.5, 3.5, 4.5))

    # ── ФОЛЫ ──
    f = market_from_matrix(pred["mtx_fouls"])
    if _has_data(f, "over_20.5"):
        print()
        print("  ── ФОЛЫ ──")
        _safe_print(f, (18.5, 20.5, 22.5, 24.5, 26.5))

    # ── СРАВНЕНИЕ С БУКМЕКЕРОМ ──
    if odds:
        print()
        print("  ── СРАВНЕНИЕ С БУКМЕКЕРОМ ──")

        # odds = {"1": ..., "X": ..., "2": ...}
        o1 = odds.get("1")
        ox = odds.get("X")
        o2 = odds.get("2")

        if o1 and ox and o2:
            invs = [1 / o1, 1 / ox, 1 / o2]
            s = sum(invs)
            fair_1 = invs[0] / s
            fair_x = invs[1] / s
            fair_2 = invs[2] / s

            print(f"    {'Рынок':<8} {'Моя':>9} {'Бук':>9} {'Кэф':>7} {'Value':>8} {'Флаг':>10}")
            print(f"    {'-'*8} {'-'*9} {'-'*9} {'-'*7} {'-'*8} {'-'*10}")

            rows = (
                ("П1", g["1"], fair_1, o1),
                ("X", g["X"], fair_x, ox),
                ("П2", g["2"], fair_2, o2),
            )
            for name, my_p, fair_p, odd in rows:
                v = my_p * odd
                flag = "VALUE" if v > 1.05 else ""
                print(f"    {name:<8} {_pct(my_p):>9} {_pct(fair_p):>9} "
                      f"{odd:>7.2f} {v:>8.3f} {flag:>10}")
        else:
            print("    (не все коэффициенты переданы)")