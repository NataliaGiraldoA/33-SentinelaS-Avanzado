
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import rankdata


def auc(y: np.ndarray, s: np.ndarray) -> float:
    """AUC-ROC por rangos (Mann-Whitney). Maneja empates correctamente."""
    y, s = np.asarray(y), np.asarray(s)
    pos, neg = s[y == 1], s[y == 0]
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    r = rankdata(np.concatenate([pos, neg]))
    return float((r[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2)
                 / (len(pos) * len(neg)))


def brier(y: np.ndarray, p: np.ndarray) -> float:
    return float(np.mean((np.asarray(p) - np.asarray(y)) ** 2))


def reporte(y: np.ndarray, p: np.ndarray, corte_rojo: float,
            titulo: str = "VALIDACIÓN") -> dict:
    y, p = np.asarray(y), np.asarray(p)
    base = float(y.mean())
    pred = (p >= corte_rojo).astype(int)
    vp = int(((pred == 1) & (y == 1)).sum())
    fp = int(((pred == 1) & (y == 0)).sum())
    fn = int(((pred == 0) & (y == 1)).sum())
    prec = vp / (vp + fp) if vp + fp else float("nan")
    rec = vp / (vp + fn) if vp + fn else float("nan")

    print("\n" + "=" * 68)
    print(f"  {titulo}")
    print("=" * 68)
    print(f"  Predicciones evaluadas : {len(y):,}")
    print(f"  Tasa base de brote     : {base:.1%}   <- el 'no hacer nada' a vencer")
    print()
    print(f"  AUC                    : {auc(y, p):.3f}   (0.5 = azar)")
    print(f"  Brier                  : {brier(y, p):.4f}")
    print(f"    ...tasa base constante: {brier(y, np.full_like(p, base)):.4f}   "
          f"<- hay que estar POR DEBAJO")
    print()
    print(f"  En el corte ROJO (riesgo >= {corte_rojo:.2f}):")
    print(f"    Precisión            : {prec:.1%}   de las alertas rojas, cuántas fueron brote")
    print(f"    Cobertura (recall)   : {rec:.1%}   de los brotes reales, cuántos alertamos")
    print(f"    Alertas rojas        : {int(pred.sum()):,} de {len(y):,}")

    print("\n  Calibración (¿un 30% predicho significa 30% real?):")
    t = pd.DataFrame({"p": p, "y": y})
    bins = pd.cut(t["p"], [0, .05, .15, .30, .50, 1.0], include_lowest=True)
    for rango, g in t.groupby(bins, observed=True):
        if len(g) == 0:
            continue
        real = g["y"].mean()
        print(f"    predicho {str(rango):<13} n={len(g):>6,}  real={real:>6.1%} "
              f"{'#' * int(real * 30)}")

    return {"auc": auc(y, p), "brier": brier(y, p), "base": base,
            "precision": prec, "recall": rec}
