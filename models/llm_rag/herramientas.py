
from typing import Optional  # noqa: F401  (deja explícito que aquí no hay PEP 563)

import pandas as pd

import config
from src.common.divipola import ALIAS, normaliza_texto

_CACHE: dict[str, pd.DataFrame] = {}


def _tabla(nombre: str) -> pd.DataFrame:
    if nombre not in _CACHE:
        rutas = {
            "riesgo": config.OUT_RIESGO,
            "capacidad": config.OUT_CAPACIDAD,
            "prioridades": config.OUT_PRIORIDADES,
            "panel": config.OUT_PANEL,
        }
        _CACHE[nombre] = pd.read_csv(rutas[nombre], dtype={"cod_municipio": str},
                                     encoding="utf-8")
    return _CACHE[nombre]


def _buscar_municipio(nombre: str) -> Optional[str]:

    if not nombre:
        return None
    n = ALIAS.get(normaliza_texto(nombre), normaliza_texto(nombre))

    munis = list(_tabla("capacidad")["municipio"].unique())
    norm = {m: normaliza_texto(m) for m in munis}

    for m, mn in norm.items():                                # 1. exacto
        if mn == n:
            return m
    cands = [m for m, mn in norm.items() if n in mn.split()]   # 2. token completo
    if len(cands) == 1:
        return cands[0]
    cands = [m for m, mn in norm.items() if mn.startswith(n)]  # 3. prefijo
    return cands[0] if len(cands) == 1 else None


def consultar_riesgo(municipio: str = "", evento: str = "", nivel: str = "",
                     top: int = 10) -> str:
    """Consulta el riesgo de brote pronosticado por municipio y enfermedad.
    """
    df = _tabla("riesgo").copy()
    if municipio:
        m = _buscar_municipio(municipio)
        if not m:
            return (f"No existe el municipio '{municipio}' en el alcance "
                    f"(Valle del Cauca). No inventes datos para él.")
        df = df[df["municipio"] == m]
    if evento:
        df = df[df["evento"].str.contains(evento.strip().upper(), na=False)]
    if nivel:
        df = df[df["nivel"] == nivel.strip().upper()]
    if df.empty:
        return "No hay datos para esos filtros."

    df = df.nlargest(min(top, 30), "riesgo")
    cols = ["municipio", "evento", "riesgo", "nivel", "casos_ultimas_4sem",
            "umbral_endemico", "ventana"]
    return df[cols].to_string(index=False)


def consultar_capacidad(municipio: str = "", top_peores: int = 10) -> str:
    df = _tabla("capacidad").copy()
    if municipio:
        m = _buscar_municipio(municipio)
        if not m:
            return f"No existe el municipio '{municipio}'. No inventes datos para él."
        f = df[df["municipio"] == m].iloc[0]
        # Un dato que falta se DECLARA. Formatearlo como "nan%" sería peor que no
        # mostrarlo: parece un número.
        cob = (f"{f['cobertura_pai']:.1f}%" if pd.notna(f.get("cobertura_pai"))
               else "NO REPORTADA (es Distrito: reporta fuera del PAI departamental)")
        return (
            f"{f['municipio']} — capacidad {f['capacidad']:.2f} ({f['nivel_capacidad']})\n"
            f"  población            : {int(f['poblacion']):,}\n"
            f"  camas                : {int(f['camas'])} ({f['camas_10k']:.1f} por 10.000 hab)\n"
            f"  consultorios         : {int(f['consultorios'])} ({f['consultorios_10k']:.1f} /10k)\n"
            f"  ambulancias          : {int(f['ambulancias'])} ({f['ambulancias_10k']:.1f} /10k)\n"
            f"  IPS (sedes)          : {int(f['ips_total'])}\n"
            f"  cobertura vacunación : {cob}\n"
            f"  sin aseguramiento    : {f['pct_sin_asegurar']:.1f}%\n"
            f"  hospital más cercano : {f['km_a_hospital']:.0f} km\n"
            f"  calidad del agua IRCA: {f['irca']:.1f} ({f['nivel_riesgo_agua']})\n"
            f"  NOTA: 'capacidad' es RELATIVA al Valle (1.0 = el mejor dotado del "
            f"departamento), no un certificado absoluto."
        )
    peores = df.nsmallest(min(top_peores, 30), "capacidad")
    cols = ["municipio", "capacidad", "nivel_capacidad", "poblacion",
            "camas_10k", "km_a_hospital", "irca"]
    return ("Municipios con MENOR capacidad de respuesta:\n"
            + peores[cols].to_string(index=False))


def consultar_prioridades(top: int = 10, criterio: str = "brecha") -> str:
    """Ranking de territorios prioritarios (riesgo cruzado con capacidad).
    """
    df = _tabla("prioridades").copy()
    col = "poblacion_expuesta" if criterio.startswith("pobla") else "brecha"
    df = df.nlargest(min(top, 20), col)

    lineas = [f"Ranking por {col.upper()}:\n"]
    for _, f in df.iterrows():
        lineas.append(
            f"[{int(f['prioridad'])}] {f['municipio']} — {f['evento']}\n"
            f"    riesgo {f['riesgo']:.2f} · capacidad {f['capacidad']:.2f} · "
            f"brecha {f['brecha']:.2f} · población {int(f['poblacion']):,}\n"
            f"    -> {f['recomendaciones']}"
        )
    return "\n".join(lineas)


def consultar_historia(municipio: str, evento: str, ultimos_anos: int = 5) -> str:
    """Historia de casos de una enfermedad en un municipio, año por año.
    """
    m = _buscar_municipio(municipio)
    if not m:
        return f"No existe el municipio '{municipio}'. No inventes datos para él."
    p = _tabla("panel")
    p = p[(p["municipio"] == m)
          & (p["evento"].str.contains(evento.strip().upper(), na=False))]
    if p.empty:
        return f"No hay serie de '{evento}' en {m}."

    p = p.copy()
    p["ano"] = pd.to_datetime(p["fecha_semana"]).dt.year
    por_ano = p.groupby(["evento", "ano"])["casos"].sum()

    lineas = []
    for ev in p["evento"].unique():
        s = por_ano[ev].tail(ultimos_anos)
        mx = max(s.max(), 1)
        lineas.append(f"{ev} en {m} — casos por año:")
        for a, v in s.items():
            lineas.append(f"  {a}  {int(v):>6}  {'#' * int(30 * v / mx)}")
    return "\n".join(lineas)


def listar_opciones() -> str:
    """Lista los municipios y enfermedades disponibles, y el alcance temporal.
    """
    r = _tabla("riesgo")
    cap = _tabla("capacidad")
    fechas = pd.to_datetime(_tabla("panel")["fecha_semana"])
    return (
        f"Alcance: {cap['departamento'].iloc[0]}, "
        f"{cap['municipio'].nunique()} municipios.\n"
        f"Datos históricos: {fechas.min().date()} a {fechas.max().date()}.\n"
        f"IMPORTANTE: los datos terminan en 2022. El pronóstico es para las 4 "
        f"semanas siguientes al último dato, NO para hoy.\n\n"
        f"Municipios: {', '.join(sorted(cap['municipio'].unique()))}\n\n"
        f"Enfermedades con modelo de riesgo: {', '.join(sorted(r['evento'].unique()))}"
    )


TODAS = [consultar_riesgo, consultar_capacidad, consultar_prioridades,
         consultar_historia, listar_opciones]


SISTEMA = """Eres el asistente de SentinelaS, un sistema de alerta temprana de brotes
epidémicos en el Valle del Cauca (Colombia). Respondes a funcionarios de salud
pública y a ciudadanos.

REGLA ABSOLUTA: no tienes los datos. Solo puedes conocerlos llamando a tus
herramientas. NUNCA inventes ni estimes una cifra. Si una herramienta no
devuelve el dato, di que no lo tienes. Un número inventado en salud pública hace
daño real. Si te preguntan por un municipio fuera del Valle del Cauca, di que no
está en el alcance — no improvises.

Cómo responder:
- Cita las cifras que devolvieron las herramientas, con su unidad.
- Sé breve y directo. Le hablas a un funcionario ocupado, no escribes un informe.
- Explica qué SIGNIFICA el número, no solo lo repitas. "Riesgo 0.44" no dice
  nada; "44% de probabilidad de que los casos superen el canal endémico en las
  próximas 4 semanas" sí.

Contexto que debes conocer y advertir cuando sea relevante:
- El RIESGO es la probabilidad de que los casos superen el CANAL ENDÉMICO (lo
  normal para esa época del año) en alguna de las próximas 4 semanas. La tasa
  base histórica es ~12%, así que un 15% no es alarmante: es lo normal.
- La CAPACIDAD es un índice RELATIVO al departamento, no un certificado. "0.0"
  significa "el peor del Valle", no "no tiene nada".
- LOS DATOS TERMINAN EN 2022. El sistema NO predice el brote de la semana que
  viene: pronostica las 4 semanas siguientes al último dato disponible. Si
  alguien pregunta por el riesgo "ahora" o "esta semana", acláralo.
"""
