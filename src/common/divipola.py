"""
DIVIPOLA — el código de municipio que amarra todas las fuentes.

Dos usos distintos, no confundirlos:

1. Como CATÁLOGO. El dataset de vigilancia (4hyg-wa9d) ya trae el código DANE
   del municipio (`cod_mun_o`), así que para el Módulo 2 NO hay que cruzar por
   nombre: solo se le pegan el nombre bonito y las coordenadas. Cero riesgo.

2. Como RESOLVEDOR de nombres. Otras fuentes (vacunación PAI, IPS) traen el
   municipio solo como texto — "CALI", "Santiago de Cali", "cali " — y ahí sí
   hay que normalizar y cruzar. Eso es lo que hace `resolver()`.
"""
from __future__ import annotations
import re
import unicodedata
import pandas as pd

import config


def normaliza_texto(s: object) -> str:
    """MAYÚSCULAS, sin tildes, sin puntuación, espacios colapsados."""
    if pd.isna(s):
        return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode("ascii")
    s = re.sub(r"[^A-Za-z0-9 ]", " ", s)
    return re.sub(r"\s+", " ", s).strip().upper()


# Nombres de uso común -> nombre canónico en DIVIPOLA.
#
# La gente escribe "CALI"; DIVIPOLA dice "SANTIAGO DE CALI". Sin esta tabla, el
# municipio más grande del Valle no cruza y se cae del sistema en silencio (ya
# pasó: Cali y Buenaventura aparecían sin una sola cama de hospital). Es
# traicionero porque no lanza excepción: devuelve NaN, igual que un dato que
# de verdad falta.
ALIAS = {
    "CALI": "SANTIAGO DE CALI",
    "BUGA": "GUADALAJARA DE BUGA",
    "BOGOTA": "BOGOTA D C",
    "BOGOTA DC": "BOGOTA D C",
    "CARTAGENA": "CARTAGENA DE INDIAS",
}


class Divipola:
    """Catálogo oficial de municipios: código, nombre, departamento, lat/lon."""

    def __init__(self, df: pd.DataFrame):
        c = config.COLS_DIVIPOLA
        ref = df.rename(columns={
            c["cod_mun"]: "cod_municipio",
            c["municipio"]: "municipio",
            c["depto"]: "departamento",
            c["lat"]: "lat",
            c["lon"]: "lon",
        }).copy()

        ref["cod_municipio"] = (ref["cod_municipio"].astype(str)
                                .str.extract(r"(\d+)")[0].str.zfill(5))
        ref["municipio"] = ref["municipio"].astype(str).str.strip()
        ref["departamento"] = ref["departamento"].astype(str).str.strip()
        # El portal publica las coordenadas con coma decimal ("-75,581775").
        for eje in ("lat", "lon"):
            if eje in ref.columns:
                ref[eje] = pd.to_numeric(
                    ref[eje].astype(str).str.replace(",", ".", regex=False),
                    errors="coerce")
            else:
                ref[eje] = pd.NA

        self.ref = (ref[["cod_municipio", "municipio", "departamento", "lat", "lon"]]
                    .drop_duplicates("cod_municipio").reset_index(drop=True))

        # Índices para resolver por nombre (fuentes que no traen código).
        self.ref["_k_mun"] = self.ref["municipio"].map(normaliza_texto)
        self.ref["_k_dep"] = self.ref["departamento"].map(normaliza_texto)
        self._por_par = dict(zip(
            zip(self.ref["_k_dep"], self.ref["_k_mun"]), self.ref["cod_municipio"]))
        # Un nombre suelto solo sirve si es inequívoco en todo el país
        # (hay 8 "SAN JUAN", 5 "SANTA ROSA"... resolverlos sin depto es adivinar).
        conteo = self.ref["_k_mun"].value_counts()
        unicos = set(conteo[conteo == 1].index)
        self._por_nombre = {m: c for m, c in zip(self.ref["_k_mun"], self.ref["cod_municipio"])
                            if m in unicos}

    def resolver(self, municipio: object, departamento: object = None) -> str | None:
        km = ALIAS.get(normaliza_texto(municipio), normaliza_texto(municipio))
        if departamento is not None:
            kd = normaliza_texto(departamento)
            if (kd, km) in self._por_par:
                return self._por_par[(kd, km)]
        # Cae al nombre suelto. Vale también cuando el departamento viene mal: el
        # REPS pone los DISTRITOS (Cali, Buenaventura, Barranquilla) en la columna
        # de departamento como si fueran departamentos, así que el par (depto, mun)
        # nunca cruza para ellos y hay que resolverlos por el nombre del municipio.
        return self._por_nombre.get(km)

    def anexar_codigo(self, df: pd.DataFrame, col_muni: str,
                      col_depto: str | None = None) -> pd.DataFrame:
        """Agrega cod_municipio a una fuente que solo trae nombres."""
        out = df.copy()
        deptos = (out[col_depto] if col_depto and col_depto in out.columns
                  else [None] * len(out))
        out["cod_municipio"] = [self.resolver(m, d) for m, d in zip(out[col_muni], deptos)]
        n_sin = int(out["cod_municipio"].isna().sum())
        if n_sin:
            ejemplos = sorted(out.loc[out["cod_municipio"].isna(), col_muni]
                              .dropna().astype(str).unique())[:8]
            print(f"  [DIVIPOLA] {n_sin} filas sin código. Sin match: {ejemplos}")
        return out

    def enriquecer(self, df: pd.DataFrame) -> pd.DataFrame:
        """Pega nombre, departamento y coordenadas a partir del código."""
        cols = ["cod_municipio", "municipio", "departamento", "lat", "lon"]
        return df.merge(self.ref[cols], on="cod_municipio", how="left")
