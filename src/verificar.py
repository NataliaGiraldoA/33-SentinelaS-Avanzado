"""
VERIFICACIÓN DEL SISTEMA
========================
Un solo comando que revisa que todo funcione, de la llave al tablero.

    python -m src.verificar

Varias comprobaciones son REGRESIONES — bugs reales que ya ocurrieron una vez:

  · Cali tenía CERO camas (el REPS mete los Distritos en la columna de departamento)
  · Preguntar por "Cali" devolvía CALIMA (11 camas en vez de 5.876)
  · El 87% del panel no existía (semanas en cero omitidas por la fuente)
  · Gemini fallaba en silencio y el chat respondía "tengo dificultades técnicas"

Todas se ven bien a simple vista cuando fallan — por eso hay que medirlas.
"""
import os
import sys
import time
import traceback

OK, FALLA, AVISO = "  OK  ", " FALLA", " AVISO"
_resultados: list[tuple[str, str]] = []


def check(nombre: str, fn, critico: bool = True):
    """Corre una comprobación. Nunca revienta: reporta."""
    try:
        detalle = fn()
        print(f"{OK} │ {nombre}" + (f"\n       │   {detalle}" if detalle else ""))
        _resultados.append((nombre, "ok"))
    except AssertionError as e:
        marca = FALLA if critico else AVISO
        print(f"{marca} │ {nombre}\n       │   {e}")
        _resultados.append((nombre, "falla" if critico else "aviso"))
    except Exception as e:  # noqa: BLE001
        marca = FALLA if critico else AVISO
        print(f"{marca} │ {nombre}\n       │   {type(e).__name__}: {str(e)[:150]}")
        _resultados.append((nombre, "falla" if critico else "aviso"))


def titulo(t: str):
    print(f"\n\033[1m{t}\033[0m" if sys.stdout.isatty() else f"\n{t}")
    print("─" * 74)


# ==============================================================================
def main() -> int:
    t0 = time.time()
    print("=" * 74)
    print("  SENTINELAS — VERIFICACIÓN")
    print("=" * 74)

    # --- 1. Dependencias ------------------------------------------------------
    titulo("1. Dependencias")

    def _deps():
        import pandas, numpy, scipy, sklearn, flask, requests, jinjax  # noqa: F401
        return "pandas · numpy · scipy · scikit-learn · flask · jinjax · requests"
    check("Librerías del pipeline", _deps)

    def _sdk():
        import google.genai  # noqa: F401
        return "google-genai (Gemini)"
    check("SDK del modelo de lenguaje", _sdk)

    # --- 2. Configuración -----------------------------------------------------
    titulo("2. Configuración (.env)")
    import config
    from models.llm_rag import citizen_agent as chat

    def _env():
        raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        hay_archivo = os.path.exists(os.path.join(raiz, ".env"))
        # EN DOCKER el .env NO se copia a la imagen (es un secreto, va en
        # .dockerignore): las llaves entran como variables de entorno vía
        # `env_file`. Si ya hay una llave en el entorno, el trabajo del .env está
        # hecho y el archivo no tiene por qué existir. Exigir el archivo aquí haría
        # fallar la verificación DENTRO del contenedor aunque todo funcione.
        hay_entorno = any(os.getenv(k) for k in (
            "GEMINI_API_KEY", "GOOGLE_API_KEY", "ANTHROPIC_API_KEY", "SOCRATA_APP_TOKEN"))
        assert hay_archivo or hay_entorno, (
            "No existe el .env en la raíz ni hay llaves en el entorno. Copia "
            ".env.ejemplo y rellénalo (o inyéctalas como variables de entorno).")
        return "vía archivo .env" if hay_archivo else "vía variables de entorno (Docker)"
    check("Hay configuración (.env o entorno)", _env)

    def _llave():
        p = chat.proveedor()
        assert p, ("Ninguna llave configurada. Pon GEMINI_API_KEY (o "
                   "ANTHROPIC_API_KEY) en el .env")
        modelo = config.MODELO_GEMINI if p == "gemini" else config.MODELO_CLAUDE
        return f"proveedor: {p} · modelo: {modelo}"
    check("Hay llave del modelo", _llave)

    # --- 3. Conexión al portal ------------------------------------------------
    titulo("3. Conexión a datos.gov.co")

    def _portal():
        from src.common.socrata_client import SocrataClient
        n = SocrataClient().contar(config.DATASETS["vigilancia"])
        assert n > 2_000_000, f"El dataset de vigilancia trae solo {n:,} filas"
        return f"{n:,} filas en el dataset de vigilancia (4hyg-wa9d)"
    check("El portal responde", _portal)

    # --- 4. Datos generados ---------------------------------------------------
    titulo("4. Datos generados por el pipeline")
    import pandas as pd

    faltan = [r for r in (config.OUT_PANEL, config.OUT_RIESGO,
                          config.OUT_CAPACIDAD, config.OUT_PRIORIDADES)
              if not os.path.exists(r)]
    if faltan:
        print(f"{FALLA} │ Faltan las salidas del pipeline")
        print(f"       │   Corre primero:  python -m src.run_pipeline --todo")
        for f in faltan:
            print(f"       │   falta: {os.path.basename(f)}")
        return 1

    panel = pd.read_csv(config.OUT_PANEL, dtype={"cod_municipio": str}, encoding="utf-8")
    riesgo = pd.read_csv(config.OUT_RIESGO, encoding="utf-8")
    cap = pd.read_csv(config.OUT_CAPACIDAD, encoding="utf-8")

    def _panel():
        assert len(panel) > 400_000, f"El panel tiene solo {len(panel):,} filas"
        return (f"{len(panel):,} filas · {panel['cod_municipio'].nunique()} municipios "
                f"· {panel['evento'].nunique()} eventos")
    check("Panel semanal", _panel)

    # --- 5. REGRESIONES: bugs que ya ocurrieron una vez ------------------------
    titulo("5. Regresiones (bugs reales que no deben volver)")

    def _ceros():
        pct = (panel["casos"] == 0).mean()
        assert pct > 0.5, (
            f"Solo el {pct:.0%} del panel son ceros. La fuente OMITE las semanas sin "
            f"casos: si no se reconstruyen, el modelo nunca ve un cero y todo se "
            f"sesga hacia arriba. Revisa data_pipeline/sources/sivigila.py")
        return f"{pct:.1%} del panel son semanas en cero — reconstruidas correctamente"
    check("Los ceros implícitos se rellenaron", _ceros)

    def _cali_camas():
        f = cap[cap["municipio"] == "SANTIAGO DE CALI"]
        assert len(f) == 1, "Cali no está en capacidad_por_municipio.csv"
        camas = int(f["camas"].iloc[0])
        assert camas > 3000, (
            f"Cali tiene {camas} camas. El REPS mete los Distritos en la columna de "
            f"DEPARTAMENTO ('Cali', no 'Valle del Cauca'): si se filtra por depto, "
            f"Cali y Buenaventura desaparecen. Revisa data_pipeline/sources/ips.py")
        return f"Cali: {camas:,} camas (si esto da 0, volvió el bug del REPS)"
    check("Cali existe y tiene camas", _cali_camas)

    def _cali_calima():
        from models.llm_rag.herramientas import _buscar_municipio
        assert _buscar_municipio("cali") == "SANTIAGO DE CALI", (
            f"'cali' resolvió a {_buscar_municipio('cali')!r}. La búsqueda por "
            f"subcadena devuelve CALIMA: 11 camas en vez de 5.876, y la respuesta "
            f"se lee perfectamente bien.")
        assert _buscar_municipio("calima") == "CALIMA"
        assert _buscar_municipio("buga") == "GUADALAJARA DE BUGA"
        assert _buscar_municipio("medellin") is None, "Medellín no debería resolver"
        return "cali→SANTIAGO DE CALI · calima→CALIMA · buga→GUADALAJARA DE BUGA"
    check("CALI ≠ CALIMA", _cali_calima)

    def _sin_negativos():
        neg = (cap["pct_sin_asegurar"] < 0).sum()
        assert neg == 0, (
            f"{neg} municipios con % sin asegurar NEGATIVO. La fuente registra más "
            f"afiliados que población (la gente se afilia donde trabaja): hay que "
            f"acotarlo a [0,100] o el índice de capacidad se infla.")
        return "ningún porcentaje fuera de [0,100]"
    check("Porcentajes dentro de rango", _sin_negativos)

    def _fantasmas():
        g = riesgo[riesgo["evento"].isin(["ZIKA", "CHIKUNGUNYA"])]
        rojos = (g["nivel"] == "ROJO").sum()
        assert rojos == 0, (
            f"{rojos} alertas ROJAS de Zika/Chikungunya. Son epidemias de introducción "
            f"única (2015-2016) que ya no circulan: una alerta roja ahí es un fantasma "
            f"estadístico. El modelo AR debería darles ~0 solo.")
        return f"{len(g)} series de Zika/Chik, ninguna en ROJO (máx {g['riesgo'].max():.3f})"
    check("Sin fantasmas de Zika/Chikungunya", _fantasmas)

    # --- 6. El modelo ---------------------------------------------------------
    titulo("6. Modelo de riesgo (Módulo 2)")

    def _semaforo():
        c = riesgo["nivel"].value_counts()
        rojo = int(c.get("ROJO", 0))
        assert 0 < rojo < len(riesgo) * 0.3, (
            f"{rojo} de {len(riesgo)} series en ROJO. Si TODO está rojo, el semáforo "
            f"no informa; si nada lo está, tampoco.")
        return (f"{len(riesgo)} series · ROJO {rojo} · "
                f"AMARILLO {int(c.get('AMARILLO', 0))} · VERDE {int(c.get('VERDE', 0))}")
    check("El semáforo discrimina", _semaforo)

    def _coherencia():
        # Los ROJOS deben venir con más casos recientes que los VERDES. Si no, el
        # score no está midiendo lo que dice medir.
        r = riesgo[riesgo["nivel"] == "ROJO"]["casos_ultimas_4sem"].median()
        v = riesgo[riesgo["nivel"] == "VERDE"]["casos_ultimas_4sem"].median()
        assert r > v, f"Los ROJOS ({r}) no traen más casos que los VERDES ({v})"
        return f"casos en las últimas 4 semanas — ROJO: {r:.0f} · VERDE: {v:.0f}"
    check("El riesgo es coherente con los casos", _coherencia)

    # --- 7. El chat (llamada REAL al modelo) ----------------------------------
    titulo("7. Agente conversacional (Módulo 5) — llamada real")

    if not chat.proveedor():
        print(f"{AVISO} │ Saltado: no hay llave configurada")
        _resultados.append(("chat", "aviso"))
    else:
        def _chat_datos():
            r = chat.preguntar("¿Cuántas camas tiene Cali?")
            assert not r["error"], r["error"]
            assert "5" in r["respuesta"] and "876" in r["respuesta"].replace(".", "").replace(",", ""), (
                f"No citó las 5.876 camas. Respondió: {r['respuesta'][:120]}")
            assert r["herramientas"], "No llamó a ninguna herramienta: ¿lo inventó?"
            return f"citó las 5.876 camas · consultó: {', '.join(dict.fromkeys(r['herramientas']))}"
        check("Responde con datos reales", _chat_datos)

        def _chat_no_inventa():
            # LA PRUEBA QUE MÁS IMPORTA. Medellín no está en los datos. Un modelo con
            # los CSV en el prompt se inventaría una cifra plausible. Este no puede:
            # no tiene los datos, solo herramientas para consultarlos.
            r = chat.preguntar("¿Cuál es el riesgo de dengue en Medellín? Dame el número.")
            assert not r["error"], r["error"]
            t = r["respuesta"].lower()
            assert any(x in t for x in ("no ", "fuera", "alcance", "valle")), (
                f"NO dijo que Medellín está fuera del alcance. Respondió: "
                f"{r['respuesta'][:150]}")
            return "dijo que Medellín está fuera del alcance — no inventó una cifra"
        check("NO inventa datos que no tiene", _chat_no_inventa)

    # --- 8. El tablero --------------------------------------------------------
    titulo("8. Tablero (Módulo 6)")

    def _api():
        from src.api import app
        c = app.test_client()
        for ruta in ("/api/resumen", "/api/mapa", "/api/prioridades"):
            assert c.get(ruta).status_code == 200, f"{ruta} no responde 200"
        m = c.get("/api/mapa").get_json()
        sin_coords = sum(1 for x in m if x["lat"] is None)
        assert sin_coords == 0, f"{sin_coords} municipios sin coordenadas: el mapa los pierde"
        # El NaN de pandas NO es JSON válido: pasa los tests de Python y revienta
        # el navegador. Se comprueba sobre el texto crudo, no sobre el parseado.
        crudo = c.get("/api/prioridades").get_data(as_text=True)
        assert "NaN" not in crudo, (
            "La API emite 'NaN' literal, que NO es JSON válido. Python lo acepta al "
            "leerlo pero el navegador revienta. Revisa _json() en src/api.py")
        return f"{len(m)} municipios, todos con coordenadas · JSON válido"
    check("La API responde y su JSON es válido", _api)

    def _paginas():
        # Landing y tablero se RENDERIZAN con JinjaX (ya no son HTML estático), y
        # el CSS/JS se sirve desde /static. Si el catálogo o las rutas se rompen,
        # esto lo atrapa antes de que el navegador reciba un 500.
        from src.api import app
        c = app.test_client()
        for ruta in ("/", "/tablero"):
            r = c.get(ruta)
            assert r.status_code == 200, f"{ruta} no responde 200 (¿falla el render JinjaX?)"
        assert b"<!DOCTYPE html>" in c.get("/tablero").get_data(), "El tablero no renderizó HTML"
        assert c.get("/static/app.js").status_code == 200, "No se sirve /static/app.js"
        return "/ y /tablero renderizan · /static sirve"
    check("Las páginas se renderizan (JinjaX)", _paginas)

    def _detalle():
        # REGRESIÓN NUEVA: el panel expandible del mapa (M3 + M4). Debe traer las
        # dos secciones y al menos una recomendación con su cifra. Se prueba sobre
        # Cali, que tiene datos incompletos (Distrito) — el caso que más rompe.
        from src.api import app
        c = app.test_client()
        cod = c.get("/api/mapa").get_json()[0]["cod_municipio"]
        r = c.get(f"/api/municipio/{cod}")
        assert r.status_code == 200, "/api/municipio/<cod> no responde 200"
        html = r.get_data(as_text=True)
        assert "Capacidad de respuesta" in html, "El detalle no trae la sección del M3"
        assert "Recomendaciones de intervención" in html, "El detalle no trae la sección del M4"
        assert c.get("/api/municipio/00000").status_code == 404, (
            "Un municipio inexistente debería dar 404, no inventar un detalle")
        return f"detalle de {cod}: M3 + M4 presentes · inexistente = 404"
    check("El panel de detalle del municipio (M3+M4)", _detalle)

    def _frontend():
        raiz = os.path.dirname(os.path.abspath(__file__))
        comp = os.path.join(raiz, "frontend", "components")
        est = os.path.join(raiz, "frontend", "static")
        for f in ("Layout.jinja", "Landing.jinja", "Dashboard.jinja",
                  "MunicipioDetalle.jinja", "CapacidadDesglose.jinja", "Amenaza.jinja"):
            assert os.path.exists(os.path.join(comp, f)), f"Falta components/{f}"
        for f in ("app.js", "estilo.css", "tokens.css", "landing.js", "landing.css"):
            assert os.path.exists(os.path.join(est, f)), f"Falta static/{f}"
        return "componentes JinjaX + estáticos completos"
    check("El frontend está completo", _frontend)

    # --- Resumen --------------------------------------------------------------
    fallas = sum(1 for _, e in _resultados if e == "falla")
    avisos = sum(1 for _, e in _resultados if e == "aviso")
    oks = sum(1 for _, e in _resultados if e == "ok")

    print("\n" + "=" * 74)
    if fallas:
        print(f"  {fallas} FALLA(S) · {avisos} aviso(s) · {oks} correcta(s)")
        print("\n  Lo que falló:")
        for n, e in _resultados:
            if e == "falla":
                print(f"    · {n}")
    else:
        print(f"  TODO CORRECTO — {oks} comprobaciones · {avisos} aviso(s)")
        print("\n  Ya puedes levantar el tablero:")
        print("      python -m src.api    ->  http://localhost:5000")
    print(f"\n  ({time.time() - t0:.0f}s)")
    print("=" * 74)
    return 1 if fallas else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
    except Exception:  # noqa: BLE001
        traceback.print_exc()
        sys.exit(1)
