"""Матрицы Пуассона, Dixon-Coles, извлечение рынков."""

from __future__ import annotations

import math

import numpy as np


def _poisson(k: int, lam: float) -> float:
    return math.exp(-lam) * (lam ** k) / math.factorial(k)


def _dixon_coles(h: int, a: int, lh: float, la: float, rho: float) -> float:
    if h == 0 and a == 0:
        return max(1 - lh * la * rho, 1e-9)
    if h == 0 and a == 1:
        return max(1 + lh * rho, 1e-9)
    if h == 1 and a == 0:
        return max(1 + la * rho, 1e-9)
    if h == 1 and a == 1:
        return max(1 - rho, 1e-9)
    return 1.0


def build_matrix(lam_h: float, lam_a: float, max_goals: int,
                 rho: float, use_dixon_coles: bool = False) -> np.ndarray:
    n = max_goals + 1
    m = np.zeros((n, n))
    for h in range(n):
        for a in range(n):
            p = _poisson(h, lam_h) * _poisson(a, lam_a)
            if use_dixon_coles:
                p *= _dixon_coles(h, a, lam_h, lam_a, rho)
            m[h, a] = p

    s = m.sum()
    if s > 0:
        m /= s
    return m


def split_matrix_by_half(m: np.ndarray, first_half_share: float) -> tuple[np.ndarray, np.ndarray]:
    return m * first_half_share, m * (1 - first_half_share)


def market_from_matrix(m: np.ndarray) -> dict[str, float]:
    """Извлекает все рынки из матрицы."""
    n = m.shape[0]
    H, A = np.meshgrid(np.arange(n), np.arange(n), indexing="ij")
    total = H + A
    diff = H - A

    res = {
        "1": float(m[H > A].sum()),
        "X": float(m[H == A].sum()),
        "2": float(m[H < A].sum()),
        "1X": float(m[H >= A].sum()),
        "12": float(m[H != A].sum()),
        "X2": float(m[H <= A].sum()),
        "btts_yes": float(m[(H > 0) & (A > 0)].sum()),
        "btts_no": float(m[(H == 0) | (A == 0)].sum()),
    }

    # Тоталы — генерируем от 0.5 до (2*n - 1.5)
    for i in range(0, 2 * (n - 1)):
        line = round(i + 0.5, 1)
        res[f"over_{line}"] = float(m[total > line].sum())
        res[f"under_{line}"] = 1.0 - res[f"over_{line}"]

    # Азиатские тоталы — quarter-lines
    for line in (1.75, 2.25, 2.75, 3.25):
        lo = math.floor(line)
        hi = lo + 0.5
        p_over = 0.5 * float(m[total > lo].sum()) + 0.5 * float(m[total > hi].sum())
        res[f"over_{line}"] = p_over
        res[f"under_{line}"] = 1.0 - p_over

    # Форы
    for line in (-3.5, -2.5, -1.5, -0.5, 0.5, 1.5, 2.5, 3.5):
        res[f"ah_h_{line}"] = float(m[diff > -line].sum())

    # Точный счёт
    for h in range(0, 6):
        for a in range(0, 6):
            if h < n and a < n:
                res[f"cs_{h}_{a}"] = float(m[h, a])

    return res


def combo_matrix(m1: np.ndarray, m2: np.ndarray) -> np.ndarray:
    n1 = m1.shape[0]
    n2 = m2.shape[0]
    out = np.zeros((n1, n2))
    for i in range(n1):
        for j in range(n2):
            out[i, j] = m1[i, :].sum() * m2[j, :].sum()
    return out


def prob_over_total(m: np.ndarray, line: float) -> float:
    n = m.shape[0]
    H, A = np.meshgrid(np.arange(n), np.arange(n), indexing="ij")
    return float(m[(H + A) > line].sum())


def prob_handicap(m: np.ndarray, line: float) -> float:
    n = m.shape[0]
    H, A = np.meshgrid(np.arange(n), np.arange(n), indexing="ij")
    return float(m[(H - A) > -line].sum())