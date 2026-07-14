"""
Cliente Socrata (SODA) para datos.gov.co.

datos.gov.co corre sobre Socrata: cada dataset expone una API REST en
    https://www.datos.gov.co/resource/{id}.json
que acepta SoQL ($select, $where, $group, $order, $limit, $offset).

Clave para el rendimiento: filtrar y agregar EN EL SERVIDOR. El dataset de
vigilancia tiene 2,4M de filas; bajarlas todas para luego filtrar en pandas es
absurdo. Con $where por departamento y evento bajamos solo lo que se modela.
"""
from __future__ import annotations
import time
import requests
import pandas as pd

import config


class SocrataClient:
    def __init__(self, domain: str = config.SOCRATA_DOMAIN,
                 app_token: str | None = config.SOCRATA_APP_TOKEN,
                 page_size: int = 50000, max_retries: int = 4, timeout: int = 120):
        self.domain = domain.rstrip("/")
        self.page_size = page_size
        self.max_retries = max_retries
        self.timeout = timeout
        self.session = requests.Session()
        self._token_activo = bool(app_token)
        if app_token:
            self.session.headers.update({"X-App-Token": app_token})

    def _sin_token(self) -> None:
        """Descarta el token y sigue sin él.

        SOCRATA_APP_TOKEN es opcional (sin él solo baja el límite de peticiones
        por minuto), pero uno inválido hace que el portal responda 403 a todo.
        Mejor descartarlo y seguir que dejar caer el pipeline entero por una
        credencial opcional mal puesta.
        """
        if not self._token_activo:
            return
        self._token_activo = False
        self.session.headers.pop("X-App-Token", None)
        print("  !! SOCRATA_APP_TOKEN inválido — el portal lo rechaza (403).")
        print("     Es OPCIONAL: se descarta y se sigue sin él.")
        print("     Bórralo del .env, o saca uno válido en datos.gov.co.")

    def _get(self, dataset_id: str, params: dict) -> list[dict]:
        url = f"{self.domain}/resource/{dataset_id}.json"
        ultimo_error = None
        for intento in range(1, self.max_retries + 1):
            try:
                r = self.session.get(url, params=params, timeout=self.timeout)
                # 403 por token inválido: no es un fallo del dataset. Se quita el
                # token y se reintenta de inmediato, sin gastar el backoff.
                if r.status_code == 403 and self._token_activo \
                        and "app_token" in r.text.lower():
                    self._sin_token()
                    continue
                r.raise_for_status()
                datos = r.json()
                if isinstance(datos, dict) and datos.get("error"):
                    raise RuntimeError(datos.get("message", "error de Socrata"))
                return datos
            except Exception as e:  # noqa: BLE001
                ultimo_error = e
                if intento < self.max_retries:
                    time.sleep(2 ** intento)  # backoff exponencial
        raise RuntimeError(
            f"Falló la petición a {dataset_id} tras {self.max_retries} intentos: {ultimo_error}")

    def columnas(self, dataset_id: str) -> list[str]:
        """Columnas reales del dataset — para verificar los mapeos de config."""
        muestra = self._get(dataset_id, {"$limit": 1})
        return list(muestra[0].keys()) if muestra else []

    def contar(self, dataset_id: str, where: str | None = None) -> int:
        p = {"$select": "count(*) as n"}
        if where:
            p["$where"] = where
        return int(self._get(dataset_id, p)[0]["n"])

    def valores_distintos(self, dataset_id: str, columna: str,
                          where: str | None = None) -> list[str]:
        p = {"$select": columna, "$group": columna, "$limit": 5000}
        if where:
            p["$where"] = where
        return [f[columna] for f in self._get(dataset_id, p) if f.get(columna)]

    def fetch(self, dataset_id: str, select: str | None = None,
              where: str | None = None, order: str | None = None,
              group: str | None = None) -> pd.DataFrame:
        """Descarga paginada como DataFrame. select/where/group son SoQL crudo."""
        filas: list[dict] = []
        offset = 0
        # Un $order estable es obligatorio al paginar; sin él Socrata puede
        # repetir o saltarse filas entre páginas. En consultas agregadas :id no
        # existe, así que se ordena por la propia columna de agrupación.
        orden = order or (group if group else ":id")
        while True:
            p = {"$limit": self.page_size, "$offset": offset, "$order": orden}
            if select:
                p["$select"] = select
            if where:
                p["$where"] = where
            if group:
                p["$group"] = group
            lote = self._get(dataset_id, p)
            if not lote:
                break
            filas.extend(lote)
            if len(lote) < self.page_size:
                break
            offset += self.page_size
        return pd.DataFrame(filas)
