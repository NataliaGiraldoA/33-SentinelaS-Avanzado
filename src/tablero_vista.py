"""
MÓDULO 6 — vista de DETALLE de un municipio
=====================================================
Construye el modelo de datos que el panel expandible del tablero (al hacer
clic en el mapa) renderiza con JinjaX:

  · Módulo 3 (capacidad): desglose del índice — cada componente con su valor,
    su posición relativa en el Valle y qué significa.
  · Módulo 4 (estrategia): recomendaciones detalladas por cada amenaza activa
    (roja o amarilla), con el porqué de cada intervención.

Igual que api.py, esto no recalcula el análisis: solo re-presenta lo que los
módulos 1-4 ya calcularon. La única cuenta que se rehace es el rango percentil
de cada componente (igual que en el Módulo 3), para no guardar otra columna
en el CSV solo para mostrarla aquí.
"""
from __future__ import annotations

import pandas as pd

import config
from models.simulation import modulo4_estrategia as m4

# Máximo de amenazas (eventos rojos/amarillos) a detallar por municipio. Es de
# sobra: ningún municipio del Valle tiene tantas activas a la vez. El tope existe
# para que un cambio de alcance no genere un panel infinito en silencio.
MAX_AMENAZAS = 10

# Metadatos de presentación de cada componente del índice de capacidad. El peso
# es el de config.PESOS_CAPACIDAD (la fuente de verdad); se copia aquí solo para
# mostrarlo. El orden es el que se muestra: de mayor a menor peso.
_COMPONENTES = [
    ("camas_10k",        "Camas hospitalarias",   "por 10.000 hab"),
    ("cobertura_pai",    "Cobertura de vacunación (PAI)", ""),
    ("consultorios_10k", "Consultorios",          "por 10.000 hab"),
    ("asegurados",       "Población afiliada a salud", ""),
    ("accesibilidad",    "Cercanía a un hospital", ""),
    ("ambulancias_10k",  "Ambulancias",           "por 10.000 hab"),
]


def _num(v):
    """NaN/None -> None; si no, float. Nunca inventa un cero donde falta el dato."""
    return None if v is None or pd.isna(v) else float(v)


def _percentiles(cap: pd.DataFrame) -> pd.DataFrame:
    """Rango percentil (0-1) de cada componente, RELATIVO al alcance.

    Reproduce exactamente el cálculo del Módulo 3 (`_percentil`): rank porcentual,
    NaN se queda NaN, y `accesibilidad` se invierte (más lejos = peor). Se
    recalcula aquí en vez de guardarlo para no cambiar el esquema del CSV.
    """
    asegurados = (100 - cap["pct_sin_asegurar"]).clip(0, 100)

    def pr(s: pd.Series, invertir: bool = False) -> pd.Series:
        r = s.rank(pct=True, na_option="keep")
        return (1 - r) if invertir else r

    return pd.DataFrame({
        "camas_10k":        pr(cap["camas_10k"]),
        "consultorios_10k": pr(cap["consultorios_10k"]),
        "ambulancias_10k":  pr(cap["ambulancias_10k"]),
        "cobertura_pai":    pr(cap["cobertura_pai"]),
        "asegurados":       pr(asegurados),
        "accesibilidad":    pr(cap["km_a_hospital"], invertir=True),
    }, index=cap.index)


def _texto_percentil(p: float | None) -> str:
    if p is None:
        return "sin dato para comparar"
    q = round(p * 100)
    if p >= 0.75:
        return f"entre los mejor dotados del Valle (percentil {q})"
    if p >= 0.50:
        return f"por encima de la mediana del Valle (percentil {q})"
    if p >= 0.25:
        return f"por debajo de la mediana del Valle (percentil {q})"
    return f"entre los peor dotados del Valle (percentil {q})"


def _valor_componente(clave: str, fc: pd.Series) -> str:
    """Valor CRUDO legible de un componente (el número real, no el percentil)."""
    if clave == "cobertura_pai":
        cob = fc.get("cobertura_pai")
        return f"{cob:.0f}%" if pd.notna(cob) else "no reportada"
    if clave == "asegurados":
        sa = fc.get("pct_sin_asegurar")
        return f"{100 - sa:.0f}% afiliada" if pd.notna(sa) else "sin dato"
    if clave == "accesibilidad":
        km = fc.get("km_a_hospital")
        if pd.isna(km):
            return "sin dato"
        return "hospital en el municipio" if km <= 0.5 else f"a {km:.0f} km"
    v = fc.get(clave)
    if pd.isna(v):
        return "sin dato"
    dec = 2 if clave == "ambulancias_10k" else 1
    return f"{v:.{dec}f}"


def _componentes(fc: pd.Series, pc: pd.Series) -> list[dict]:
    pesos = config.PESOS_CAPACIDAD
    salida = []
    for clave, etiqueta, unidad in _COMPONENTES:
        p = _num(pc.get(clave))
        reportado = p is not None
        salida.append({
            "clave": clave,
            "etiqueta": etiqueta,
            "unidad": unidad,
            "valor": _valor_componente(clave, fc),
            # El percentil manda la longitud de la barra. Si no hay dato, la barra
            # va a 0 pero la nota lo dice: 0 por "no reportado" no es 0 por "peor".
            "pct": round(p * 100) if reportado else 0,
            "reportado": reportado,
            "peso": round(pesos.get(clave, 0) * 100),
            "nota": _texto_percentil(p),
        })
    return salida


def _contexto_amenaza(rr: pd.Series, riesgo_pct: int) -> str:
    casos = rr.get("casos_ultimas_4sem")
    umbral = rr.get("umbral_endemico")
    partes = []
    if pd.notna(casos) and pd.notna(umbral):
        partes.append(f"{int(casos)} casos en las últimas 4 semanas frente a un canal "
                      f"endémico de {umbral:g}")
    partes.append(f"{riesgo_pct}% de probabilidad de superar ese canal en las próximas "
                  "4 semanas")
    return ". ".join(p[0].upper() + p[1:] for p in partes) + "."


def detalle_municipio(cod: str) -> dict | None:
    """Modelo de vista para un municipio. None si el código no existe."""
    cap = pd.read_csv(config.OUT_CAPACIDAD, dtype={"cod_municipio": str}, encoding="utf-8")
    sel = cap[cap["cod_municipio"] == str(cod)]
    if sel.empty:
        return None
    fc = sel.iloc[0]
    idx = sel.index[0]

    pc = _percentiles(cap).loc[idx]

    # Puesto por capacidad (1 = el mejor dotado del Valle). Es RELATIVO, y el
    # texto lo deja claro: no certifica, prioriza.
    orden = cap.sort_values("capacidad", ascending=False).reset_index(drop=True)
    rank = int(orden.index[orden["cod_municipio"] == str(cod)][0]) + 1
    total = len(cap)
    incompletos = str(fc.get("datos_incompletos") or "").strip().lower() == "sí"

    capacidad = {
        "score": round(float(fc["capacidad"]), 2),
        "nivel": str(fc["nivel_capacidad"]),
        "rank": rank,
        "total": total,
        "resumen": (f"Índice {float(fc['capacidad']):.2f} ({fc['nivel_capacidad']}) — "
                    f"puesto {rank} de {total} del Valle (1 = mejor dotado). Es una "
                    "posición RELATIVA al departamento: aquí «bajo» significa «de los "
                    "peores del Valle», no «sin nada»."),
        "componentes": _componentes(fc, pc),
        "nota_incompletos": ("Es Distrito: reporta su vacunación (PAI) fuera del sistema "
                             "departamental, así que ese componente no consta y su peso "
                             "se redistribuyó entre los demás.") if incompletos else None,
    }

    # --- Riesgo y amenazas ---------------------------------------------------
    riesgo = pd.read_csv(config.OUT_RIESGO, dtype={"cod_municipio": str}, encoding="utf-8")
    rmun = riesgo[riesgo["cod_municipio"] == str(cod)].copy()

    peor = None
    if not rmun.empty:
        pf = rmun.sort_values("riesgo", ascending=False).iloc[0]
        peor = {
            "evento": str(pf["evento"]),
            "nivel": str(pf["nivel"]),
            "riesgo_pct": round(float(pf["riesgo"]) * 100),
        }

    # Campos de capacidad que la lógica del M4 necesita para razonar (misma fila
    # que arma modulo4.run() al cruzar riesgo × capacidad).
    campos_cap = {k: fc.get(k) for k in ("irca", "nivel_riesgo_agua", "cobertura_pai",
                                         "camas_10k", "km_a_hospital", "pct_sin_asegurar")}

    activas = rmun[rmun["nivel"].isin(["ROJO", "AMARILLO"])].sort_values(
        "riesgo", ascending=False)
    amenazas = []
    for _, rr in activas.head(MAX_AMENAZAS).iterrows():
        riesgo_pct = round(float(rr["riesgo"]) * 100)
        fila = {**campos_cap, "evento": rr["evento"], "riesgo": rr["riesgo"],
                "nivel": rr["nivel"]}
        amenazas.append({
            "evento": str(rr["evento"]),
            "nivel": str(rr["nivel"]),
            "riesgo_pct": riesgo_pct,
            "contexto": _contexto_amenaza(rr, riesgo_pct),
            "recomendaciones": m4.recomendaciones_detalladas(fila),
        })
    ocultas = max(0, len(activas) - MAX_AMENAZAS)

    return {
        "cod": str(cod),
        "municipio": str(fc["municipio"]),
        "departamento": str(fc.get("departamento") or "Valle del Cauca"),
        "poblacion_txt": f"{int(fc['poblacion']):,}".replace(",", "."),
        "capacidad": capacidad,
        "riesgo": {"peor": peor},
        "amenazas": amenazas,
        "amenazas_ocultas": ocultas,
        "sin_amenazas": len(amenazas) == 0,
        "nota_sin_amenazas": (
            "Ningún evento de este municipio está en nivel rojo o amarillo para la "
            "ventana pronosticada: no requiere una intervención extraordinaria, solo "
            "vigilancia rutinaria."
            + (f" La amenaza de mayor probabilidad es {peor['evento']} "
               f"({peor['riesgo_pct']}%, nivel {peor['nivel']})." if peor else "")
        ),
    }
