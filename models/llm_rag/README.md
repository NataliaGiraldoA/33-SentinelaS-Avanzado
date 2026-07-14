# models/llm_rag/

El Módulo 5 (`models/llm_rag/`) **no usa RAG ni embeddings**: es
deliberadamente *tool-use* puro. El LLM (Gemini o Claude) recibe funciones
planas de Python (`models/llm_rag/herramientas.py`) que consultan los CSV bajo
demanda, en vez de un índice vectorial con fragmentos de texto — ver
[docs/public_impact_assessment.md](../../docs/public_impact_assessment.md)
sobre por qué esa arquitectura reduce el riesgo de que el modelo invente
cifras.

Esta carpeta queda como espacio reservado si en el futuro se agrega una capa
de recuperación semántica (por ejemplo, para responder preguntas sobre la
metodología o los límites documentados en `docs/`, que sí son texto libre y sí
se beneficiarían de RAG). Hoy no hay ningún embedding ni índice que versionar
aquí.
