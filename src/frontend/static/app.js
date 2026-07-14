/* SentinelaS — Módulo 6 (tablero)
 *
 * Regla que atraviesa todo este archivo: el color nunca va solo. El amarillo
 * da 1.79:1 de contraste en fondo claro (casi invisible), así que cada nivel
 * del semáforo viaja siempre como color + FORMA (▲ ● ▪) + etiqueta de texto.
 */

const css = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();

/* Los colores salen de tokens.css, no de literales aquí, para que el mapa
 * responda al tema oscuro igual que el resto del tablero. */
const SEM = {
  ROJO:       { tok: '--alarma',   forma: '▲' },
  AMARILLO:   { tok: '--alerta-m', forma: '●' },  /* el ámbar puro: es una MARCA, no texto */
  VERDE:      { tok: '--calma',    forma: '▪' },
  'SIN DATOS':{ tok: '--mudo',     forma: '·' },
};
const colorSem = (nivel) => css((SEM[nivel] || SEM['SIN DATOS']).tok);

const sello = (nivel) => {
  const s = SEM[nivel] || SEM['SIN DATOS'];
  return `<span class="sem ${nivel}"><i>${s.forma}</i><b>${nivel}</b></span>`;
};

// --- Estado ------------------------------------------------------------------
let mapa, grafica, historial = [], municipios = [];

// --- Vistas ------------------------------------------------------------------
/* El tablero son TRES tareas, no una pared de paneles: dónde está el riesgo
 * (mapa), qué hacer en un municipio (detalle) y preguntar (asistente). Cada una
 * ocupa la pantalla entera por turnos.
 *
 * Leaflet y Chart.js miden el contenedor al dibujar: si nacen dentro de una
 * vista oculta (width 0) salen deformes. Por eso, al mostrar una vista, se les
 * pide que se remidan. */
const VISTAS = ['mapa', 'municipio', 'chat'];

function mostrarVista(nombre) {
  if (!VISTAS.includes(nombre)) nombre = 'mapa';

  document.querySelectorAll('.vista').forEach(v => {
    v.classList.toggle('activa', v.id === `v-${nombre}`);
  });
  document.querySelectorAll('.pest').forEach(b => {
    const activa = b.dataset.vista === nombre;
    b.classList.toggle('activa', activa);
    b.setAttribute('aria-selected', String(activa));
  });

  if (nombre === 'mapa') mapa?.invalidateSize();
  if (nombre === 'municipio') grafica?.resize();
  if (nombre === 'chat') document.getElementById('pregunta')?.focus();

  // La vista vive en el hash: el botón "atrás" del navegador vuelve al mapa y un
  // enlace a /tablero#chat abre donde debe. Un tablero sin URL no se comparte.
  if (location.hash !== `#${nombre}`) history.pushState({}, '', `#${nombre}`);
  window.scrollTo({ top: 0, behavior: 'instant' });
}

document.getElementById('pestanas').addEventListener('click', (e) => {
  const b = e.target.closest('.pest');
  if (b) mostrarVista(b.dataset.vista);
});
window.addEventListener('popstate', () => mostrarVista(location.hash.slice(1)));

// --- Cabecera ----------------------------------------------------------------
async function cargarResumen() {
  const r = await (await fetch('/api/resumen')).json();

  document.getElementById('ventana').textContent =
    `Pronóstico para ${r.ventana} · ${r.municipios} municipios · ${r.series} series modeladas`;

  // El KPI del semáforo lleva su FORMA (▲ ● ▪), no solo el color.
  document.getElementById('fichas').innerHTML = [
    ['r', '▲', r.rojo, 'en rojo'],
    ['a', '●', r.amarillo, 'en amarillo'],
    ['v', '▪', r.verde, 'en verde'],
    ['', '', r.municipios, 'municipios'],
  ].map(([c, s, n, e]) =>
    `<div class="ficha ${c}"><div class="n">${s ? `<i>${s}</i>` : ''}${n}</div><div class="e">${e}</div></div>`
  ).join('');

  const aviso = document.getElementById('aviso-chat');
  if (!r.chat_activo) {
    aviso.textContent = 'Chat inactivo: falta GEMINI_API_KEY (o ANTHROPIC_API_KEY) en el entorno.';
    aviso.hidden = false;
    document.getElementById('pregunta').disabled = true;
    document.getElementById('enviar').disabled = true;
  } else {
    document.querySelector('#form-chat').previousElementSibling.hidden = true;
    // Por id, no por índice: al añadir el panel de detalle el chat dejó de ser
    // el 4.º <h2>, y un índice fijo apuntaría al panel equivocado.
    document.querySelector('#titulo-chat small').textContent =
      `${r.proveedor} · el modelo consulta, no inventa`;
  }
}

// --- Mapa --------------------------------------------------------------------
// Tema del mapa: usa las teselas OSCURAS de CARTO en modo oscuro, en vez de
// invertir con un filtro CSS las teselas claras (eso las dejaba grisáceas y,
// en algunos dispositivos, casi negras).
function esOscuro() {
  const t = document.documentElement.getAttribute('data-theme');
  if (t === 'dark') return true;
  if (t === 'light') return false;
  return window.matchMedia('(prefers-color-scheme: dark)').matches;
}

// Si Leaflet no cargó (CDN bloqueado, sin red) el mapa quedaba en blanco sin
// avisar. Con esto al menos se ve un mensaje en vez de una caja vacía.
function _avisoPanel(idPanel, texto) {
  const el = document.getElementById(idPanel);
  if (el) el.innerHTML = `<p class="vacio">${texto}</p>`;
}

async function cargarMapa() {
  if (typeof L === 'undefined') {
    _avisoPanel('mapa', 'No se pudo cargar Leaflet (script externo). '
      + 'Revisa la conexión a unpkg.com o la consola del navegador (F12).');
    throw new Error('Leaflet no está disponible (falló la carga del script)');
  }

  municipios = await (await fetch('/api/mapa')).json();

  mapa = L.map('mapa', { scrollWheelZoom: false });
  const estiloMapa = esOscuro() ? 'dark_all' : 'light_all';
  const teselas = L.tileLayer(
    `https://{s}.basemaps.cartocdn.com/${estiloMapa}/{z}/{x}/{y}{r}.png`,
    { attribution: '&copy; OpenStreetMap &copy; CARTO', maxZoom: 14 },
  ).addTo(mapa);

  // Si las teselas no cargan (CDN de CARTO bloqueado), el mapa se queda vacío
  // y no lo dice: un aviso es mejor que un rectángulo en blanco sin pistas.
  let fallaronTeselas = false;
  teselas.on('tileerror', () => {
    if (fallaronTeselas) return;
    fallaronTeselas = true;
    const aviso = L.control({ position: 'topleft' });
    aviso.onAdd = () => {
      const d = L.DomUtil.create('div', 'leyenda');
      d.innerHTML = '<div class="t">Sin mapa base</div>'
        + '<div class="nota">No cargaron las teselas de basemaps.cartocdn.com '
        + '(¿sin conexión o bloqueadas?). Los municipios de abajo siguen '
        + 'activos.</div>';
      return d;
    };
    aviso.addTo(mapa);
  });

  // Encuadre ajustado a los municipios que hay, no un centro y zoom a ojo:
  // con setView fijo, medio mapa se iba a departamentos que este sistema no
  // cubre, y un mapa con territorio sin datos invita a leer sus vacíos como
  // si fueran información.
  const puntos = municipios.filter(m => m.lat != null).map(m => [m.lat, m.lon]);
  mapa.fitBounds(puntos, { padding: [28, 28] });

  // El radio codifica POBLACIÓN (raíz cuadrada: el área, no el radio, debe ser
  // proporcional — si no, Cali se traga el mapa). El color+forma codifican el
  // NIVEL. Dos variables, dos canales, ninguno redundante con el otro.
  const mudo = css('--mudo');
  for (const m of municipios) {
    if (m.lat == null || m.lon == null) continue;

    const marca = L.circleMarker([m.lat, m.lon], {
      radius: Math.max(5, Math.sqrt(m.poblacion) / 90),
      fillColor: colorSem(m.nivel),
      fillOpacity: 0.78,
      color: css('--superf'),   // anillo de superficie: separa los círculos
      weight: 2,                // que se solapan
    }).addTo(mapa);

    marca.bindTooltip(`${m.municipio} — ${m.nivel}`, { direction: 'top' });
    marca.bindPopup(`
      <b>${m.municipio}</b><br>
      ${sello(m.nivel)} riesgo ${(m.riesgo * 100).toFixed(0)}%<br>
      <span style="color:${mudo}">amenaza principal:</span> ${m.evento}<br>
      <span style="color:${mudo}">población:</span> ${m.poblacion.toLocaleString('es-CO')}<br>
      <span style="color:${mudo}">camas/10k:</span> ${m.camas_10k.toFixed(1)} ·
      <span style="color:${mudo}">hospital a</span> ${m.km_a_hospital.toFixed(0)} km<br>
      <span style="color:${mudo}">IRCA (agua):</span> ${m.irca.toFixed(1)}
    `);
    marca.on('click', () => seleccionar(m));
  }

  // Leyenda: identidad nunca por color solo.
  const leyenda = L.control({ position: 'bottomright' });
  leyenda.onAdd = () => {
    const d = L.DomUtil.create('div', 'leyenda');
    d.innerHTML = '<div class="t">Riesgo de brote</div>' +
      ['ROJO', 'AMARILLO', 'VERDE'].map(n => sello(n)).join('<br>') +
      '<div class="nota">Probabilidad de superar el canal endémico en 4 semanas. ' +
      'El tamaño del círculo es la población.</div>';
    return d;
  };
  leyenda.addTo(mapa);
}

// --- Alertas -----------------------------------------------------------------
async function cargarAlertas() {
  const p = await (await fetch('/api/prioridades')).json();
  const caja = document.getElementById('alertas');
  if (!p.length) { caja.innerHTML = '<p class="vacio">sin prioridades</p>'; return; }

  // Las recomendaciones vienen unidas con " | " (una o más). En la lista se ve
  // solo la primera, con un contador si hay más — el detalle completo, con el
  // porqué de cada una, está un clic más abajo en el panel del municipio.
  caja.innerHTML = p.map(f => {
    const recs = f.recomendaciones ? f.recomendaciones.split(' | ') : [];
    const extra = recs.length > 1 ? ` <span class="mas">+${recs.length - 1} más</span>` : '';
    return `
    <div class="alerta" data-mun="${f.municipio}" data-ev="${f.evento}">
      <div class="mun">${f.prioridad}. ${f.municipio}</div>
      <div class="cif">
        <div class="b">${(f.brecha * 100).toFixed(0)}</div>
        <div class="l">brecha</div>
      </div>
      <div class="ev">${sello(f.nivel)} ${f.evento}</div>
      <div class="rec">${recs[0] || ''}${extra}</div>
    </div>`;
  }).join('');

  caja.querySelectorAll('.alerta').forEach(el => {
    el.onclick = () => {
      const m = municipios.find(x => x.municipio === el.dataset.mun);
      if (m) {
        seleccionar(m);
        if (m.lat) mapa.setView([m.lat, m.lon], 10);
      } else {
        // Por si un municipio prioritario no estuviera en el mapa: al menos la serie.
        dibujarSerie(el.dataset.mun, el.dataset.ev);
      }
    };
  });
}

// --- Selección de un municipio ----------------------------------------------
// Un clic en el mapa (o en la lista) carga la tendencia y el detalle (capacidad
// + recomendaciones), resalta la fila en prioridades y SALTA a la vista del
// municipio: el clic es una pregunta ("¿y aquí qué?") y la respuesta está allí.
//
// `ir` es false en el arranque: se precarga el municipio más crítico para que su
// vista no esté vacía, pero sin sacar a nadie del mapa sin haberlo pedido.
function seleccionar(m, ir = true) {
  dibujarSerie(m.municipio, m.evento);
  cargarDetalle(m.cod_municipio);
  resaltarPrioridad(m.municipio);
  if (ir) mostrarVista('municipio');
}

function resaltarPrioridad(municipio) {
  document.querySelectorAll('#alertas .alerta').forEach(el => {
    el.classList.toggle('activa', el.dataset.mun === municipio);
  });
}

// --- Detalle del municipio (M3 + M4) ----------------------------------------
// El HTML lo RENDERIZA el servidor con JinjaX (/api/municipio/<cod>) y aquí solo
// se inyecta. Es salida propia y con los datos ya escapados por Jinja, no input
// del usuario: por eso se puede asignar como innerHTML.
async function cargarDetalle(cod) {
  if (!cod) return;
  const caja = document.getElementById('detalle');
  const titulo = document.getElementById('titulo-municipio');
  caja.innerHTML = '<p class="vacio">cargando…</p>';
  try {
    const r = await fetch(`/api/municipio/${encodeURIComponent(cod)}`);
    if (!r.ok) {
      caja.innerHTML = '<p class="vacio">sin detalle para este municipio</p>';
      return;
    }
    caja.innerHTML = await r.text();
    const nombre = caja.querySelector('.detalle-nombre')?.textContent;
    if (nombre) {
      titulo.querySelector('small').textContent = nombre;
      // La pestaña dice de quién es el detalle que hay cargado: sin esto,
      // "Municipio" no distingue una vista vacía de una lista.
      document.getElementById('pest-municipio').textContent = nombre;
    }
  } catch (err) {
    caja.innerHTML = `<p class="vacio">error al cargar el detalle: ${err.message}</p>`;
  }
}

// --- Gráfica de tendencia ----------------------------------------------------
async function dibujarSerie(municipio, evento) {
  if (typeof Chart === 'undefined') {
    _avisoPanel('grafica-caja',
      'No se pudo cargar Chart.js (script externo). Revisa la conexión a '
      + 'cdn.jsdelivr.net o la consola del navegador (F12).');
    return;
  }
  const r = await fetch(`/api/serie?municipio=${encodeURIComponent(municipio)}` +
                        `&evento=${encodeURIComponent(evento)}`);
  if (!r.ok) return;
  const d = await r.json();

  document.getElementById('titulo-grafica').innerHTML =
    `Tendencia <small>${d.municipio} · ${d.evento} · últimas 156 semanas</small>`;

  // El canal endémico: la línea contra la que se define "brote". Sin ella la
  // gráfica no se puede leer — son casos contra nada.
  const m = municipios.find(x => x.municipio === municipio);
  const umbral = m ? (await (await fetch(
      `/api/riesgo?municipio=${encodeURIComponent(municipio)}`)).json())
      .find(x => x.evento === evento)?.umbral_endemico : null;

  if (grafica) grafica.destroy();
  grafica = new Chart(document.getElementById('grafica'), {
    type: 'line',
    data: {
      labels: d.fechas,
      datasets: [
        {
          label: 'casos por semana',
          data: d.casos,
          borderColor: css('--serie'),
          borderWidth: 2,              // marcas finas
          pointRadius: 0,              // 156 puntos: un punto por semana es ruido
          pointHoverRadius: 4,
          tension: 0.15,
          fill: false,
        },
        umbral != null ? {
          label: `canal endémico (${umbral} casos)`,
          data: d.fechas.map(() => umbral),
          borderColor: css('--mudo'),
          borderWidth: 1.5,
          borderDash: [5, 4],          // trazo distinto: no depende del color
          pointRadius: 0,
          fill: false,
        } : null,
      ].filter(Boolean),
    },
    options: {
      responsive: true, maintainAspectRatio: false,
      interaction: { mode: 'index', intersect: false },   // crosshair
      plugins: {
        legend: {                       // ≥2 series -> leyenda SIEMPRE
          display: true, position: 'bottom',
          labels: { boxWidth: 14, boxHeight: 2, color: css('--tinta-2'),
                    font: { size: 11 }, usePointStyle: false },
        },
        tooltip: {
          callbacks: { title: (c) => `semana del ${c[0].label}` },
        },
      },
      scales: {
        x: {
          ticks: { color: css('--mudo'), maxTicksLimit: 7, font: { size: 10 },
                   callback(v) { return String(this.getLabelForValue(v)).slice(0, 7); } },
          grid: { display: false },
        },
        y: {
          beginAtZero: true,
          ticks: { color: css('--mudo'), font: { size: 10 }, precision: 0 },
          grid: { color: css('--rejilla') },       // rejilla discreta, no protagonista
          border: { display: false },
        },
      },
    },
  });
}

// --- Chat --------------------------------------------------------------------
/* El modelo responde en markdown. Se renderizan solo negritas y viñetas.
 *
 * El orden importa: primero se ESCAPA el HTML, después se aplica el formato.
 * Al revés, cualquier texto que el modelo genere se ejecutaría como HTML en
 * el navegador — es entrada no confiable, aunque el modelo sea nuestro. */
const formato = (t) => t
  .replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]))
  .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
  .replace(/^\s*[*-]\s+/gm, '· ');

function pintar(quien, texto, fuentes, error) {
  const chat = document.getElementById('chat');
  chat.querySelector('.vacio')?.remove();
  const d = document.createElement('div');
  d.className = `msg ${quien === 'yo' ? 'yo' : ''} ${error ? 'err' : ''}`;
  d.innerHTML =
    `<div class="quien">${quien === 'yo' ? 'tú' : 'SentinelaS'}</div>` +
    `<div class="txt">${formato(texto)}</div>` +
    // La traza de qué se consultó: el usuario puede auditar de dónde salió cada
    // cifra. Sin esto, "confía en mí" — que es justo lo que no queremos.
    (fuentes?.length ? `<div class="fuentes">consultó: ${[...new Set(fuentes)].join(', ')}</div>` : '');
  chat.appendChild(d);
  chat.scrollTop = chat.scrollHeight;
}

// Burbuja "generando respuesta": tres puntos que laten mientras el modelo
// piensa. Se devuelve el nodo para poder quitarlo en cuanto llega la respuesta.
// El LLM puede tardar varios segundos (reintenta ante 503/429): sin esta señal,
// el chat parece colgado.
function pintarPensando() {
  const chat = document.getElementById('chat');
  chat.querySelector('.vacio')?.remove();
  const d = document.createElement('div');
  d.className = 'msg pensando';
  d.innerHTML =
    '<div class="quien">SentinelaS</div>' +
    '<div class="typing" role="status" aria-label="Generando respuesta">' +
    '<span></span><span></span><span></span></div>';
  chat.appendChild(d);
  chat.scrollTop = chat.scrollHeight;
  return d;
}

// Las preguntas de ejemplo son botones, no texto muerto: quien llega al chat sin
// saber qué se le puede pedir arranca con un clic, no con una página en blanco.
document.getElementById('sugerencias')?.addEventListener('click', (e) => {
  const b = e.target.closest('button');
  if (!b) return;
  const campo = document.getElementById('pregunta');
  if (campo.disabled) return;
  campo.value = b.textContent.trim();
  document.getElementById('form-chat').requestSubmit();
});

document.getElementById('form-chat').onsubmit = async (e) => {
  e.preventDefault();
  const campo = document.getElementById('pregunta');
  const boton = document.getElementById('enviar');
  const q = campo.value.trim();
  if (!q) return;

  pintar('yo', q);
  campo.value = '';
  campo.disabled = boton.disabled = true;
  boton.textContent = 'Pensando…';
  const pensando = pintarPensando();

  try {
    const r = await (await fetch('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ pregunta: q, historial }),
    })).json();

    pensando.remove();
    if (r.error) {
      pintar('bot', r.error, null, true);
    } else {
      pintar('bot', r.respuesta, r.herramientas);
      historial.push({ role: 'user', content: q },
                     { role: 'assistant', content: r.respuesta });
    }
  } catch (err) {
    pensando.remove();
    pintar('bot', `Error de red: ${err.message}`, null, true);
  } finally {
    campo.disabled = boton.disabled = false;
    boton.textContent = 'Preguntar';
    campo.focus();
  }
};

// --- Arranque ----------------------------------------------------------------
// Cada paso va en su propio try/catch: si uno falla (p.ej. Leaflet o Chart.js
// no cargaron por un CDN bloqueado), el resto del tablero igual arranca en
// vez de quedarse a medias en silencio.
(async () => {
  await Promise.resolve().then(cargarResumen).catch(err => {
    console.error('cargarResumen falló:', err);
  });
  await Promise.resolve().then(cargarMapa).catch(err => {
    console.error('cargarMapa falló:', err);
  });
  await Promise.resolve().then(cargarAlertas).catch(err => {
    console.error('cargarAlertas falló:', err);
    _avisoPanel('alertas', 'No se pudieron cargar las prioridades.');
  });

  // Abre con la brecha #1 ya cargada: la vista del municipio no está vacía si
  // alguien entra en ella — pero sin sacarlo del mapa, que es la puerta.
  const p = await (await fetch('/api/prioridades')).json();
  if (p.length) {
    const m = municipios.find(x => x.municipio === p[0].municipio);
    if (m) seleccionar(m, false);
    else {
      dibujarSerie(p[0].municipio, p[0].evento).catch(err => console.error('dibujarSerie falló:', err));
      cargarDetalle(p[0].cod_municipio);
      resaltarPrioridad(p[0].municipio);
    }
  }

  // Entrar por /tablero#chat abre el chat, no el mapa.
  if (location.hash) mostrarVista(location.hash.slice(1));
})();
