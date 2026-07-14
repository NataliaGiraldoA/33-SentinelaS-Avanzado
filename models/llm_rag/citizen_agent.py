"""
MÓDULO 5 — AGENTE CONVERSACIONAL
Traduce preguntas en lenguaje natural a consultas sobre los datos procesados y
responde con datos
"""
from __future__ import annotations
import random
import sys
import time

import config
from models.llm_rag import herramientas
from models.llm_rag.herramientas import SISTEMA, TODAS

REINTENTABLES = ("503", "429", "UNAVAILABLE", "RESOURCE_EXHAUSTED", "overloaded")
MAX_INTENTOS = 4


def _con_reintentos(fn, *args):
    ultimo = None
    for intento in range(MAX_INTENTOS):
        try:
            return fn(*args)
        except Exception as e:  # noqa: BLE001
            ultimo = e
            if not any(t in str(e) for t in REINTENTABLES):
                raise                      # error permanente: no insistas
            if intento < MAX_INTENTOS - 1:
                # Espera exponencial con ruido: si varios usuarios reintentan a la
                # vez, sin el ruido vuelven a chocar todos en el mismo instante.
                time.sleep((2 ** intento) + random.uniform(0, 0.6))
    raise ultimo


def proveedor() -> str | None:
    """Cuál se va a usar: 'gemini', 'claude' o None si no hay ninguna llave."""
    forzado = (config.PROVEEDOR_LLM or "").strip().lower()
    if forzado in {"gemini", "claude"}:
        return forzado
    if config.GEMINI_API_KEY:
        return "gemini"
    if config.ANTHROPIC_API_KEY:
        return "claude"
    return None


def _sin_llave() -> dict:
    return {
        "respuesta": "", "herramientas": [], "proveedor": None,
        "error": ("Falta la llave del modelo. En PowerShell:\n"
                  '  $env:GEMINI_API_KEY = "AIza..."        (Gemini)\n'
                  '  $env:ANTHROPIC_API_KEY = "sk-ant-..."  (Claude)'),
    }


# Gemini
def _preguntar_gemini(pregunta: str, historial: list) -> dict:
    from google import genai
    from google.genai import types

    cli = genai.Client(api_key=config.GEMINI_API_KEY)

    cfg = types.GenerateContentConfig(
        system_instruction=SISTEMA,
        tools=TODAS,        

        automatic_function_calling=types.AutomaticFunctionCallingConfig(
            maximum_remote_calls=8,
        ),
    )

    historia = [
        types.Content(
            role="user" if m["role"] == "user" else "model",
            parts=[types.Part(text=m["content"])],
        )
        for m in historial
    ]

    chat = cli.chats.create(model=config.MODELO_GEMINI, config=cfg, history=historia)
    r = _con_reintentos(chat.send_message, pregunta)

    # Rastro de auditoría: qué herramientas se llamaron de verdad, para que la
    # respuesta no sea un "confía en mí".
    usadas = [
        p.function_call.name
        for c in (r.automatic_function_calling_history or [])
        for p in (c.parts or [])
        if getattr(p, "function_call", None)
    ]
    return {"respuesta": (r.text or "").strip(), "herramientas": usadas,
            "proveedor": "gemini", "error": None}


def _preguntar_claude(pregunta: str, historial: list) -> dict:
    import anthropic
    from anthropic import beta_tool

    cli = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
    tools = [beta_tool(f) for f in TODAS]   # el decorador lee la misma firma

    runner = cli.beta.messages.tool_runner(
        model=config.MODELO_CLAUDE,
        max_tokens=4096,
        system=SISTEMA,
        tools=tools,
        messages=historial + [{"role": "user", "content": pregunta}],
        thinking={"type": "adaptive"},
    )
    usadas, texto = [], ""
    for mensaje in runner:
        for bloque in mensaje.content:
            if bloque.type == "tool_use":
                usadas.append(bloque.name)
            elif bloque.type == "text":
                texto = bloque.text     # el último texto es la respuesta final
    return {"respuesta": texto, "herramientas": usadas,
            "proveedor": "claude", "error": None}


def preguntar(pregunta: str, historial: list | None = None) -> dict:
    """{'respuesta', 'herramientas', 'proveedor', 'error'}."""
    p = proveedor()
    if not p:
        return _sin_llave()
    try:
        fn = _preguntar_gemini if p == "gemini" else _preguntar_claude
        return fn(pregunta, historial or [])
    except Exception as e:  # noqa: BLE001
        msg = str(e)

        modelo = config.MODELO_GEMINI if p == "gemini" else config.MODELO_CLAUDE
        if "404" in msg or "NOT_FOUND" in msg or "no longer available" in msg:
            msg = (f"El modelo '{modelo}' no existe, está retirado, o tu llave no "
                   f"tiene acceso.\nAveríguà cuáles SÍ te sirven (los prueba de verdad, "
                   f"no solo los lista):\n"
                   f"  python -m models.llm_rag.citizen_agent --modelos\n"
                   f"y cambia MODELO_GEMINI en el .env.")
        elif any(t in msg for t in REINTENTABLES):
            msg = (f"'{modelo}' no respondió tras {MAX_INTENTOS} intentos: el proveedor "
                   f"está saturado o se agotó tu cuota.\nNo es un fallo del sistema. "
                   f"Reintenta en un momento, o cambia MODELO_GEMINI en el .env.")
        return {"respuesta": "", "herramientas": [], "proveedor": p, "error": msg}


def listar_modelos(probar: bool = True) -> None:
    p = proveedor()
    if p != "gemini":
        print("Necesitas GEMINI_API_KEY para listar modelos de Gemini.")
        return

    from google import genai
    cli = genai.Client(api_key=config.GEMINI_API_KEY)

    candidatos = [m.name.replace("models/", "") for m in cli.models.list()
                  if "generateContent" in (getattr(m, "supported_actions", None) or [])
                  and not any(x in m.name for x in ("tts", "image", "embedding", "gemma"))]

    if not probar:
        print("\n".join(f"  {c}" for c in candidatos))
        return

    print(f"Probando {len(candidatos)} modelos con tu llave (una llamada mínima a cada uno).")
    print("Listarlos no basta: la API rechaza algunos que sí aparecen en la lista.\n")
    print(f"  {'MODELO':<34}ESTADO")
    print("  " + "-" * 62)

    sirven = []
    for m in candidatos:
        try:
            cli.models.generate_content(model=m, contents="ok")
            marca = "  <-- el configurado" if m == config.MODELO_GEMINI else ""
            print(f"  {m:<34}SIRVE{marca}")
            sirven.append(m)
        except Exception as e:  # noqa: BLE001
            msg = str(e)
            razon = ("vetado para llaves nuevas" if "no longer available" in msg
                     else "sin cuota gratuita (429)" if "429" in msg
                     else "no disponible")
            print(f"  {m:<34}no · {razon}")

    print(f"\n  Configurado ahora: MODELO_GEMINI = '{config.MODELO_GEMINI}'")
    if config.MODELO_GEMINI not in sirven:
        print(f"  !! Ese NO sirve. Cámbialo en el .env por uno de: {', '.join(sirven[:3])}")
    else:
        print("  OK — ese sirve.")


def repl() -> None:
    p = proveedor()
    print("== MÓDULO 5: CONVERSACIONAL ==")
    if not p:
        print(_sin_llave()["error"])
        return

    modelo = config.MODELO_GEMINI if p == "gemini" else config.MODELO_CLAUDE
    print(f"  Proveedor: {p} · modelo: {modelo}")
    print("  Escribe tu pregunta (o 'salir').\n")
    print("  Ejemplos:")
    print("    ¿Dónde hay más riesgo de dengue?")
    print("    ¿Cuántas camas tiene Cali?")
    print("    ¿Sigue circulando el zika en Cali?")
    print("    ¿Dónde debería intervenir primero y por qué?\n")

    historial: list = []
    while True:
        try:
            q = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not q or q.lower() in {"salir", "exit", "quit"}:
            break

        r = preguntar(q, historial)
        if r["error"]:
            print(f"\n  ERROR: {r['error']}\n")
            continue
        if r["herramientas"]:
            print(f"  [consultó: {', '.join(dict.fromkeys(r['herramientas']))}]")
        print(f"\n{r['respuesta']}\n")
        historial += [{"role": "user", "content": q},
                      {"role": "assistant", "content": r["respuesta"]}]


if __name__ == "__main__":
    if "--modelos" in sys.argv:
        listar_modelos()
    else:
        repl()
