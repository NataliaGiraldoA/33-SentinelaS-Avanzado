/* SentinelaS — landing. La gráfica del canal endémico del héroe.
 *
 * Datos REALES: dengue en Santiago de Cali, 2015 a mediados de 2017.
 * La semana 53 de 2015 no tiene reporte en la fuente (un 0 espurio): se interpola,
 * porque un cero en mitad de una epidemia es un artefacto, no un dato. */
const CASOS = [221,273,297,366,342,387,297,388,366,357,336,400,575,406,354,540,507,433,382,365,383,300,298,298,288,269,264,242,215,216,165,197,162,141,158,195,155,151,140,135,154,130,169,169,154,194,221,249,255,258,316,358,401,475,533,628,734,834,817,699,760,632,414,431,551,521,546,474,489,594,704,684,583,582,629,542,478,398,352,327,234,178,210,189,183,180,137,144,124,151,113,122,97,160,118,130,113,124,150,104,129,162,112,134,146,146,198,178,162,127,108,99,93,67,78,70,90,84,83,78,76,80,79,96,93,59,62,62,45,55];
const UMBRAL = [183,163.5,162.2,157.5,148.5,137.8,154.8,130.5,147.8,150.8,151.5,115,188.8,172.5,139.8,133.8,144.2,132,127.8,134,129,133.8,140,130.5,117.2,141,135.5,141,161,175.5,132.2,152.2,143.8,130.8,151,133.8,134.5,138,134.8,111.8,121.8,103,119.2,100.8,121.2,114.2,113,142.2,137.2,131,130,167.5,205,183,163.5,162.2,157.5,148.5,137.8,154.8,130.5,147.8,150.8,151.5,115,188.8,172.5,139.8,133.8,144.2,132,127.8,134,129,133.8,140,130.5,117.2,141,135.5,141,161,175.5,132.2,152.2,143.8,130.8,151,133.8,134.5,138,134.8,111.8,121.8,103,119.2,100.8,121.2,114.2,113,142.2,137.2,131,130,205,183,163.5,162.2,157.5,148.5,137.8,154.8,130.5,147.8,150.8,151.5,115,188.8,172.5,139.8,133.8,144.2,132,127.8,134,129,133.8,140,130.5,117.2];

const cv = document.getElementById('canal'), cx = cv.getContext('2d');
const tok = (n) => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const quieto = matchMedia('(prefers-reduced-motion: reduce)').matches;
let avance = quieto ? 1 : 0;

function pintar() {
  const dpr = devicePixelRatio || 1, W = cv.clientWidth, H = cv.clientHeight;
  cv.width = W * dpr; cv.height = H * dpr;
  cx.setTransform(dpr, 0, 0, dpr, 0, 0); cx.clearRect(0, 0, W, H);

  const pad = { i: 36, d: 10, s: 12, b: 20 };
  const w = W - pad.i - pad.d, h = H - pad.s - pad.b, maxY = 900, n = CASOS.length;
  const X = (i) => pad.i + (i / (n - 1)) * w;
  const Y = (v) => pad.s + h - (v / maxY) * h;

  cx.strokeStyle = tok('--linea'); cx.fillStyle = tok('--mudo');
  cx.font = '10px ui-monospace, monospace'; cx.lineWidth = 1;
  for (const v of [0, 300, 600, 900]) {
    cx.beginPath(); cx.moveTo(pad.i, Y(v)); cx.lineTo(W - pad.d, Y(v)); cx.stroke();
    cx.fillText(String(v), 5, Y(v) + 3);
  }

  const hasta = Math.floor(avance * (n - 1));

  /* La zona epidémica: el área donde la curva desborda su canal. Es el sujeto
     entero del proyecto, teñido. */
  cx.beginPath();
  cx.moveTo(X(0), Y(Math.min(CASOS[0], UMBRAL[0])));
  for (let i = 0; i <= hasta; i++) cx.lineTo(X(i), Y(Math.max(CASOS[i], UMBRAL[i])));
  for (let i = hasta; i >= 0; i--) cx.lineTo(X(i), Y(UMBRAL[i]));
  cx.closePath(); cx.fillStyle = tok('--alarma') + '2B'; cx.fill();

  /* El canal: trazo discontinuo. No depende del color para leerse. */
  cx.beginPath();
  UMBRAL.forEach((u, i) => i ? cx.lineTo(X(i), Y(u)) : cx.moveTo(X(i), Y(u)));
  cx.strokeStyle = tok('--mudo'); cx.lineWidth = 1.5; cx.setLineDash([5, 4]);
  cx.stroke(); cx.setLineDash([]);

  cx.beginPath();
  for (let i = 0; i <= hasta; i++) i ? cx.lineTo(X(i), Y(CASOS[i])) : cx.moveTo(X(i), Y(CASOS[i]));
  cx.strokeStyle = tok('--serie'); cx.lineWidth = 2;
  cx.lineJoin = 'round'; cx.lineCap = 'round'; cx.stroke();

  const iPico = CASOS.indexOf(834);
  if (hasta >= iPico) {
    cx.beginPath(); cx.arc(X(iPico), Y(834), 4, 0, 7);
    cx.fillStyle = tok('--alarma'); cx.fill();
    cx.strokeStyle = tok('--superf'); cx.lineWidth = 2; cx.stroke();
    cx.fillStyle = tok('--alarma'); cx.font = '600 11px ui-monospace, monospace';
    cx.fillText('834', X(iPico) - 11, Y(834) - 11);
  }
}

function animar() {
  avance = Math.min(1, avance + 0.014); pintar();
  if (avance < 1) requestAnimationFrame(animar);
}
pintar();
if (!quieto) requestAnimationFrame(animar);
addEventListener('resize', pintar);
matchMedia('(prefers-color-scheme: dark)').addEventListener('change', pintar);
new MutationObserver(pintar).observe(document.documentElement,
  { attributes: true, attributeFilter: ['data-theme'] });
