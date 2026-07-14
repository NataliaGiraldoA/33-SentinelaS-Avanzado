
from __future__ import annotations
import os

import pandas as pd

import config


VECTORIAL = {"DENGUE", "DENGUE GRAVE", "ZIKA", "CHIKUNGUNYA", "MALARIA VIVAX",
             "MALARIA FALCIPARUM", "MALARIA COMPLICADA", "LEISHMANIASIS CUTANEA"}
HIDRICA = {"HEPATITIS A", "FIEBRE TIFOIDEA Y PARATIFOIDEA", "LEPTOSPIROSIS"}
INMUNOPREVENIBLE = {"VARICELA INDIVIDUAL", "PAROTIDITIS", "TOS FERINA", "HEPATITIS A"}
RESPIRATORIA = {"ESI - IRAG (VIGILANCIA CENTINELA)",
                "INFECCION RESPIRATORIA AGUDA GRAVE IRAG INUSITADA",
                "TUBERCULOSIS PULMONAR"}


def _urgencia_evento(nivel) -> str:
    """La urgencia de una recomendación ligada a un evento HEREDA su semáforo."""
    return {"ROJO": "alta", "AMARILLO": "media"}.get(nivel, "info")


def recomendaciones_detalladas(fila) -> list[dict]:
    ev = fila["evento"]
    urg = _urgencia_evento(fila.get("nivel"))
    riesgo = fila.get("riesgo")
    cifra_riesgo = (f"riesgo {float(riesgo) * 100:.0f}% de superar el canal "
                    f"endémico en 4 semanas") if pd.notna(riesgo) else None
    r: list[dict] = []

    if ev in VECTORIAL:
        r.append({
            "clave": "vector", "categoria": "Control vectorial", "urgencia": urg,
            "titulo": "Eliminar criaderos y fumigación focal",
            "titulo_breve": "Control vectorial: fumigación y eliminación de criaderos",
            "detalle": ("Lo transmite el mosquito Aedes aegypti, que cría en agua "
                        "estancada limpia (tanques, llantas, floreros). Lo que corta la "
                        "transmisión es eliminar criaderos casa por casa en el área de "
                        "los casos; fumigar solo mata al adulto y el mosquito vuelve a "
                        "criar en días. Las dos acciones van juntas o no sirven."),
            "cifra": cifra_riesgo,
        })
    if ev in HIDRICA:
        irca = fila.get("irca")
        nra = fila.get("nivel_riesgo_agua")
        if pd.notna(irca) and irca >= 5:
            r.append({
                "clave": "agua", "categoria": "Agua y saneamiento",
                "urgencia": "alta" if irca >= 35 else "media",
                "titulo": "Intervenir la calidad del agua",
                "titulo_breve": f"Intervenir el agua — IRCA {irca:.1f} ({nra})",
                "detalle": (f"Se transmite por agua contaminada. El IRCA de este "
                            f"municipio es {irca:.1f} ({nra}): por encima de 5 el agua no "
                            "es apta sin tratamiento. Priorizar cloración, vigilancia de "
                            "acueductos veredales y aviso de hervir el agua."),
                "cifra": f"IRCA {irca:.1f} — {nra}",
            })
        else:
            r.append({
                "clave": "agua", "categoria": "Agua y saneamiento", "urgencia": "info",
                "titulo": "Vigilar la calidad del agua",
                "titulo_breve": "Vigilar la calidad del agua y el saneamiento",
                "detalle": ("Puede transmitirse por agua. El IRCA no está elevado, pero "
                            "conviene sostener la vigilancia de acueductos y saneamiento "
                            "básico mientras el evento circule."),
                "cifra": f"IRCA {irca:.1f}" if pd.notna(irca) else None,
            })
    if ev in INMUNOPREVENIBLE:
        cob = fila.get("cobertura_pai")
        if pd.isna(cob):
            r.append({
                "clave": "vacuna", "categoria": "Vacunación", "urgencia": "media",
                "titulo": "Verificar la cobertura de vacunación",
                "titulo_breve": "Verificar cobertura de vacunación (no reportada al PAI departamental)",
                "detalle": ("Este municipio es Distrito y reporta su PAI fuera del "
                            "sistema departamental, así que aquí no consta su cobertura. "
                            "Verificarla con la secretaría distrital antes de descartar "
                            "una brecha inmunológica."),
                "cifra": None,
            })
        elif cob < 95:
            r.append({
                "clave": "vacuna", "categoria": "Vacunación",
                "urgencia": "alta" if cob < 90 else "media",
                "titulo": "Cerrar la brecha de vacunación",
                "titulo_breve": f"Intensificar vacunación — cobertura {cob:.0f}%, meta 95%",
                "detalle": (f"La cobertura del PAI es {cob:.0f}%, por debajo del 95% que "
                            "se necesita para inmunidad de rebaño. Con el evento "
                            "circulando, cada punto por debajo del 95% es población "
                            "susceptible: intensificar jornadas y búsqueda de no vacunados."),
                "cifra": f"cobertura {cob:.0f}% (meta 95%)",
            })
    if ev in RESPIRATORIA:
        r.append({
            "clave": "respiratoria", "categoria": "Respiratorio", "urgencia": urg,
            "titulo": "Reforzar diagnóstico y aislamiento respiratorio",
            "titulo_breve": "Reforzar diagnóstico respiratorio y aislamiento",
            "detalle": ("Se transmite persona a persona por vía respiratoria. Reforzar "
                        "la toma de muestras, el aislamiento de casos y el uso de "
                        "tapabocas en los centros de salud para cortar la cadena."),
            "cifra": cifra_riesgo,
        })

    camas = fila.get("camas_10k")
    if pd.notna(camas) and camas < 5:
        r.append({
            "clave": "remision", "categoria": "Capacidad", "urgencia": "media",
            "titulo": "Preparar la ruta de remisión hospitalaria",
            "titulo_breve": f"Solo {camas:.1f} camas/10.000 hab: preparar remisión",
            "detalle": (f"El municipio tiene {camas:.1f} camas por cada 10.000 "
                        "habitantes: si el brote satura la atención local, hay que "
                        "remitir. Definir de antemano a qué hospital, con qué transporte "
                        "y con qué contacto — antes de necesitarlo, no durante."),
            "cifra": f"{camas:.1f} camas por 10.000 hab",
        })
    km = fila.get("km_a_hospital")
    if pd.notna(km) and km > 20:
        r.append({
            "clave": "transporte", "categoria": "Capacidad", "urgencia": "media",
            "titulo": "Asegurar el transporte al hospital de referencia",
            "titulo_breve": f"Hospital de referencia a {km:.0f} km: asegurar ambulancia y ruta",
            "detalle": (f"El hospital de referencia más cercano está a {km:.0f} km en "
                        "línea recta —por carretera es más—. En un caso grave el tiempo "
                        "de traslado es crítico: asegurar ambulancia disponible y una "
                        "ruta definida."),
            "cifra": f"{km:.0f} km al hospital de referencia",
        })
    sin_aseg = fila.get("pct_sin_asegurar")
    if pd.notna(sin_aseg) and sin_aseg > 10:
        r.append({
            "clave": "aseguramiento", "categoria": "Acceso", "urgencia": "media",
            "titulo": "Prever la atención a población no afiliada",
            "titulo_breve": f"{sin_aseg:.0f}% sin aseguramiento: prever atención a población no afiliada",
            "detalle": (f"El {sin_aseg:.0f}% de la población no está afiliada al sistema "
                        "de salud. En un brote esa gente igual necesita atención: definir "
                        "cómo se le atiende y se factura, o quedará por fuera y sostendrá "
                        "la transmisión."),
            "cifra": f"{sin_aseg:.0f}% sin afiliación",
        })

    if not r:
        r.append({
            "clave": "rutina", "categoria": "Vigilancia", "urgencia": "info",
            "titulo": "Mantener la vigilancia rutinaria",
            "titulo_breve": "Mantener vigilancia rutinaria",
            "detalle": ("No hay ninguna señal que exija una intervención extraordinaria "
                        "para este evento en este municipio. Sostener la vigilancia "
                        "epidemiológica habitual."),
            "cifra": None,
        })
    return r


def recomendar(fila) -> str:

    return " | ".join(x["titulo_breve"] for x in recomendaciones_detalladas(fila))


def run(riesgo: pd.DataFrame | None = None,
        capacidad: pd.DataFrame | None = None) -> pd.DataFrame:
    if riesgo is None:
        riesgo = pd.read_csv(config.OUT_RIESGO, dtype={"cod_municipio": str},
                             encoding="utf-8")
    if capacidad is None:
        capacidad = pd.read_csv(config.OUT_CAPACIDAD, dtype={"cod_municipio": str},
                                encoding="utf-8")

    print("== MÓDULO 4: ESTRATÉGICO (brecha crítica) ==")

    ctx = ["cod_municipio", "capacidad", "nivel_capacidad", "poblacion", "lat", "lon",
           "camas_10k", "km_a_hospital", "cobertura_pai", "pct_sin_asegurar",
           "irca", "nivel_riesgo_agua"]
    df = riesgo.merge(capacidad[[c for c in ctx if c in capacidad.columns]],
                      on="cod_municipio", how="left")

    huerfanos = df["capacidad"].isna().sum()
    if huerfanos:
        print(f"  !! {huerfanos} filas sin capacidad — el municipio no cruzó. Revisar.")

    df["brecha"] = (df["riesgo"] * (1 - df["capacidad"])).round(4)
    df["poblacion_expuesta"] = (df["riesgo"] * df["poblacion"]).round(0)
    df["recomendaciones"] = df.apply(recomendar, axis=1)

    df = df.sort_values("brecha", ascending=False).reset_index(drop=True)
    df.insert(0, "prioridad", df.index + 1)

    os.makedirs(config.DIR_DATOS, exist_ok=True)
    df.to_csv(config.OUT_PRIORIDADES, index=False, encoding="utf-8")

    print(f"  {len(df)} pares municipio × enfermedad priorizados")
    print(f"  -> {config.OUT_PRIORIDADES}\n")

    print("=" * 100)
    print("  RANKING POR BRECHA — criterio de EQUIDAD (riesgo alto + poca capacidad)")
    print("=" * 100)
    cols = ["prioridad", "municipio", "evento", "riesgo", "capacidad", "brecha", "poblacion"]
    print(df[cols].head(10).to_string(index=False))

    print("\n" + "=" * 100)
    print("  RANKING POR POBLACIÓN EXPUESTA — criterio de IMPACTO (otra respuesta legítima)")
    print("=" * 100)
    imp = df.sort_values("poblacion_expuesta", ascending=False)
    print(imp[["municipio", "evento", "riesgo", "poblacion", "poblacion_expuesta",
               "brecha"]].head(10).to_string(index=False))
    print("\n  Los dos rankings NO coinciden, y esa discrepancia es información:")
    print("  optimizar equidad y optimizar impacto llevan a decisiones distintas.")

    print("\n" + "=" * 100)
    print("  RECOMENDACIONES — las 3 brechas más críticas")
    print("=" * 100)
    for _, f in df.head(3).iterrows():
        print(f"\n  [{f['prioridad']}] {f['municipio']} — {f['evento']}")
        print(f"      riesgo {f['riesgo']:.2f} · capacidad {f['capacidad']:.2f} "
              f"· brecha {f['brecha']:.2f}")
        for rec in f["recomendaciones"].split(" | "):
            print(f"      -> {rec}")
    return df


if __name__ == "__main__":
    run()
