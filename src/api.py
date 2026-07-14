
from __future__ import annotations
import os

import pandas as pd
from flask import Flask, abort, jsonify, request
from jinjax import Catalog

import config
from src import tablero_vista
from models.llm_rag import citizen_agent as chat

FRONTEND = os.path.join(os.path.dirname(os.path.abspath(__file__)), "frontend")
COMPONENTES = os.path.join(FRONTEND, "components")
ESTATICOS = os.path.join(FRONTEND, "static")


app = Flask(__name__, static_folder=ESTATICOS, static_url_path="/static")

catalogo = Catalog()
catalogo.add_folder(COMPONENTES)


def _leer(ruta: str) -> pd.DataFrame:
    return pd.read_csv(ruta, dtype={"cod_municipio": str}, encoding="utf-8")


def _json(df: pd.DataFrame) -> list[dict]:

    return df.astype(object).where(pd.notna(df), None).to_dict(orient="records")


@app.route("/")
def landing():
    """La puerta de entrada: la landing. El tablero vive en /tablero."""
    return catalogo.render("Landing")


@app.route("/tablero")
def tablero():
    return catalogo.render("Dashboard")


@app.route("/api/municipio/<cod>")
def api_municipio(cod: str):
    vista = tablero_vista.detalle_municipio(cod)
    if vista is None:
        abort(404)
    return catalogo.render("MunicipioDetalle", d=vista)


@app.route("/api/mapa")
def mapa():
    """Un punto por municipio: coordenadas, semáforo del peor evento, capacidad."""
    riesgo = _leer(config.OUT_RIESGO)
    cap = _leer(config.OUT_CAPACIDAD)
    peor = (riesgo.sort_values("riesgo", ascending=False)
                  .groupby("cod_municipio", as_index=False).first())

    df = cap.merge(peor[["cod_municipio", "evento", "riesgo", "nivel"]],
                   on="cod_municipio", how="left")
    df["nivel"] = df["nivel"].fillna("SIN DATOS")
    df["riesgo"] = df["riesgo"].fillna(0)
    df["evento"] = df["evento"].fillna("—")

    cols = ["cod_municipio", "municipio", "lat", "lon", "poblacion", "riesgo",
            "nivel", "evento", "capacidad", "nivel_capacidad", "camas_10k",
            "km_a_hospital", "irca"]
    return jsonify(_json(df[cols].round(4)))


@app.route("/api/riesgo")
def api_riesgo():
    df = _leer(config.OUT_RIESGO)
    if muni := request.args.get("municipio"):
        df = df[df["municipio"] == muni]
    return jsonify(_json(df.round(4)))


@app.route("/api/prioridades")
def api_prioridades():
    df = _leer(config.OUT_PRIORIDADES).head(25)
    return jsonify(_json(df.round(4)))


@app.route("/api/serie")
def api_serie():
    """Serie semanal de una (municipio, evento) para la gráfica de tendencia."""
    muni, evento = request.args.get("municipio"), request.args.get("evento")
    if not muni or not evento:
        return jsonify({"error": "faltan municipio y evento"}), 400

    p = _leer(config.OUT_PANEL)
    s = p[(p["municipio"] == muni) & (p["evento"] == evento)].copy()
    if s.empty:
        return jsonify({"error": "sin serie"}), 404

    s = s.sort_values("fecha_semana").tail(156)
    return jsonify({
        "municipio": muni, "evento": evento,
        "fechas": s["fecha_semana"].astype(str).tolist(),
        "casos": s["casos"].tolist(),
    })


@app.route("/api/resumen")
def api_resumen():
    riesgo = _leer(config.OUT_RIESGO)
    cap = _leer(config.OUT_CAPACIDAD)
    pri = _leer(config.OUT_PRIORIDADES)
    conteo = riesgo["nivel"].value_counts()
    return jsonify({
        "municipios": int(cap["municipio"].nunique()),
        "series": int(len(riesgo)),
        "rojo": int(conteo.get("ROJO", 0)),
        "amarillo": int(conteo.get("AMARILLO", 0)),
        "verde": int(conteo.get("VERDE", 0)),
        "ventana": str(riesgo["ventana"].iloc[0]) if len(riesgo) else "—",
        "top_brecha": pri.iloc[0]["municipio"] if len(pri) else "—",
        "chat_activo": chat.proveedor() is not None,
        "proveedor": chat.proveedor(),
    })


@app.route("/api/chat", methods=["POST"])
def api_chat():
    datos = request.get_json(force=True)
    pregunta = (datos.get("pregunta") or "").strip()
    if not pregunta:
        return jsonify({"error": "pregunta vacía"}), 400
    return jsonify(chat.preguntar(pregunta, datos.get("historial") or []))


def main() -> None:
    faltan = [r for r in (config.OUT_RIESGO, config.OUT_CAPACIDAD,
                          config.OUT_PRIORIDADES, config.OUT_PANEL)
              if not os.path.exists(r)]
    if faltan:
        print("!! Faltan datos. Corre primero:  python -m src.run_pipeline --todo")
        for r in faltan:
            print(f"   falta: {r}")
        return

    p = chat.proveedor()
    print("== MÓDULO 6: TABLERO ==")
    print(f"  Chat: {f'activo ({p})' if p else 'INACTIVO — falta GEMINI_API_KEY o ANTHROPIC_API_KEY'}")
    print("  -> http://localhost:5000\n")
    app.run(host="127.0.0.1", port=5000, debug=False)


if __name__ == "__main__":
    main()
