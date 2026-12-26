"use strict";
const $ = s => document.querySelector(s);
const enc = x => String(x ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
const llano = s => String(s ?? "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
const hora = s => s ? new Date(s).toLocaleString("es-ES", {dateStyle: "short", timeStyle: "short"}) : "";
const dia = s => /^\d{4}-\d{2}-\d{2}/.test(s || "") ? s.slice(8, 10) + "/" + s.slice(5, 7) + "/" + s.slice(0, 4) : "";
const diaBoe = s => /^[12]\d{7}$/.test(s || "") ? s.slice(6) + "/" + s.slice(4, 6) + "/" + s.slice(0, 4) : "";
const token = $("meta[name=lexmon]").content;
const COLUMNAS = [["nombre", "Norma o guía"], ["referencia", "Referencia"], ["situacion", "Situación"], ["sin_leer", "Cambios"], ["evaluados", "Evaluados"], ["revisar", "Por revisar"],
  ["comprobada", "Comprobada"], ["fuente", "Fuente"], ["pais", "País"], ["area", "Área"], ["relacion", "Relación"]];
const NOMBRE_PAIS = Object.fromEntries(PAISES.map(([k, t]) => [k, {UE: "Unión Europea", INT: "Internacional"}[k] || t]));
const IDIOMAS = {es: "Español", en: "Inglés", fr: "Francés", de: "Alemán", it: "Italiano", nl: "Neerlandés", cs: "Checo", da: "Danés", et: "Estonio", hu: "Húngaro", lt: "Lituano", tr: "Turco", zh: "Chino"};
const GRADOS = {"": "Sin evaluar", NA: "No aplica", N: "N · No alcanzado", P: "P · Parcialmente alcanzado", L: "L · Ampliamente alcanzado", F: "F · Totalmente alcanzado"};
let E, crudo = "", R = null, sel = null, panel = "cambios", orden = "", sentido = 1, filas = [], marca = null, espera, cerrado = false, reqFiltro = "", reqVer = "", bibFiltro = "", bibPais = "", bajando = "";
// Aspecto de la ventana. Se conserva entre sesiones.
let pref = {}, ocultas = new Set(["area", "relacion"]);
const VISTAS = ["", "sugeridas", "vigiladas"], AVISOS = {novedades: "Normas con cambios sin leer", revisar: "Normas con requisitos por revisar", errores: "Normas con error"};
const cuantos = (n, uno, varios) => n + " " + (n === 1 ? uno : varios);
const recordar = d => { Object.assign(pref, d); return api("preferencias", {valor: pref}); };
let penFiltro = "";
const hoy = () => { const d = new Date(); return [d.getFullYear(), String(d.getMonth() + 1).padStart(2, "0"), String(d.getDate()).padStart(2, "0")].join("-"); };
const vencida = p => !!p.limite && !p.hecha && p.limite < hoy();
const plegadas = new Set(), elegidos = new Set(), fallidos = new Map();
let lote = null;
const norma = id => E.normas.find(n => n.id === id);
const hijas = id => E.normas.filter(n => n.padre === id);

// --- Comunicación ---
async function api(accion, datos = {}) {
  let r;
  try {
    r = await fetch("/api/" + accion, {method: "POST", headers: {"Content-Type": "application/json", "X-LexMon": token}, body: JSON.stringify(datos)});
  } catch { throw Error("LexMon no responde. Vuelve a abrir Iniciar.cmd."); }
  const d = await r.json();
  if (!r.ok) throw Error(d.error || "La sesión ha caducado. Vuelve a abrir Iniciar.cmd.");
  return d;
}
let reloj;
function avisar(texto) {
  const caja = $("#dialogo").open && $("#d-error") || $("#aviso");
  caja.textContent = texto; caja.hidden = false;
  clearTimeout(reloj); reloj = setTimeout(() => $("#aviso").hidden = true, 6000);
}
async function hacer(f) { try { await f(); } catch (e) { avisar(e.message); } }

async function refrescar() {
  clearTimeout(espera);
  try {
    const nuevo = await api("estado"), texto = JSON.stringify(nuevo), distinto = texto !== crudo, acaba = E?.ocupado && !nuevo.ocupado;
    E = nuevo; crudo = texto;
    const ideas = E.contexto.length ? sugerir(E.contexto) : {};
    for (const n of E.normas) { n.codigoPais = n.pais; n.pais = NOMBRE_PAIS[n.pais] || n.pais; const s = ideas[n.id]; n.nivel = s?.nivel || 0; n.sugerencia = s ? NIVELES[s.nivel] + ": " + s.motivo : ""; }
    if (distinto) { pintarArbol(); pintarPie(); if (panel === "cambios") pintarPanel(); else if (panel === "pendientes") pintarListaPendientes(); }
    if (acaba) {
      avisar(E.consulta?.error || (E.consulta?.nuevos ? "Cambios nuevos: " + E.consulta.nuevos : "Consulta terminada. No hay cambios nuevos."));
      if (panel === "requisitos") await cargarRequisitos();
    }
  } finally {
    if (!cerrado) espera = setTimeout(() => hacer(refrescar), E?.ocupado ? 1500 : 15000);
  }
}

// --- Árbol ---
const dePais = p => !E.paises.length || E.paises.includes(p);
function calcularFilas() {
  const q = llano($("#buscar").value), ver = $("#mostrar").value;
  // Un aviso no se oculta aunque la norma sea de otro país.
  const coincide = n => (AVISOS[ver] || dePais(n.codigoPais)) && (!ver || (ver === "sugeridas" ? n.nivel : ver === "vigiladas" ? n.vigilar : ver === "novedades" ? n.sin_leer : ver === "revisar" ? n.revisar : n.errores.length))
    && llano([n.nombre, n.referencia, n.oficial, n.id, n.pais, n.area, n.ambito, n.fuente, n.nota, n.sugerencia].join(" ")).includes(q);
  if (orden) {
    const v = E.normas.filter(coincide).sort((a, b) => sentido * (typeof a[orden] === "number" ? a[orden] - b[orden]
      : String(a[orden] ?? "").localeCompare(String(b[orden] ?? ""), "es", {numeric: true})));
    return v.map(n => ({n, nivel: 0, hijos: 0, contexto: false}));
  }
  const filtrando = q || (ver && ver !== "vigiladas") || E.paises.length;
  const rama = (n, nivel) => {
    const suyas = hijas(n.id), debajo = suyas.flatMap(h => rama(h, nivel + 1)), propia = coincide(n);
    if (!propia && !debajo.length) return [];
    const abierta = filtrando || !plegadas.has(n.id);
    return [{n, nivel, hijos: suyas.length && debajo.length, abierta, contexto: !propia}, ...(abierta ? debajo : [])];
  };
  return hijas("").flatMap(n => rama(n, 0));
}
const todasColumnas = () => E.contexto.length ? [...COLUMNAS.slice(0, 2), ["nivel", "Sugerencia"], ...COLUMNAS.slice(2)] : COLUMNAS;
const columnas = () => todasColumnas().filter(([k]) => !ocultas.has(k));
const CELDAS = {
  referencia: n => `<td>${enc(n.referencia)}</td>`, nivel: n => `<td class="sugerencia" title="${enc(n.sugerencia)}">${enc(n.sugerencia)}</td>`,
  situacion: n => `<td class="sugerencia" title="${enc(n.errores.join("\n"))}">${enc(n.errores.length ? "Error: " + n.errores[0] : n.situacion)}</td>`,
  sin_leer: n => `<td class="num">${n.sin_leer || ""}</td>`, evaluados: n => `<td class="num">${n.requisitos ? n.evaluados + " de " + n.requisitos : ""}</td>`, revisar: n => `<td class="num">${n.revisar || ""}</td>`,
  comprobada: n => `<td>${hora(n.comprobada)}</td>`, fuente: n => `<td>${enc(n.fuente || "Solo enlace")}</td>`, pais: n => `<td>${enc(n.pais)}</td>`, area: n => `<td>${enc(n.area)}</td>`, relacion: n => `<td>${enc(n.relacion)}</td>`,
};
const color = n => n.errores.length ? "c-error" : n.sin_leer ? "c-nuevo" : n.revisar ? "c-revisar" : n.vigilar ? "c-vigilada" : "c-inactiva";

function pintarArbol() {
  filas = calcularFilas();
  const visibles = columnas().slice(1);
  $("#cabecera").innerHTML = columnas().map(([k, t]) => `<th aria-sort="${orden === k ? (sentido > 0 ? "ascending" : "descending") : "none"}"><button data-orden="${k}" tabindex="-1">${t}${orden === k ? (sentido > 0 ? " ▲" : " ▼") : ""}</button></th>`).join("");
  $("#normas").innerHTML = filas.map(({n, nivel, hijos, abierta, contexto}) => `<tr data-id="${enc(n.id)}" aria-level="${nivel + 1}" ${hijos ? `aria-expanded="${!!abierta}"` : ""} aria-selected="${n.id === sel}" class="${color(n)}${n.id === sel ? " sel" : ""}${contexto ? " contexto" : ""}">
   <td class="n${nivel}"><span class="plegar" ${hijos ? `data-plegar="${enc(n.id)}"` : ""}>${hijos ? (abierta ? "−" : "+") : ""}</span><input type="checkbox" tabindex="-1" data-casilla="${enc(n.id)}" aria-label="Vigilar ${enc(n.nombre)}" ${n.vigilar ? "checked" : ""} ${n.fuente ? "" : 'disabled title="Solo enlace: la fuente no permite vigilarla"'}><span class="icono ${n.oficial ? "ley" : "guia"}"></span>${enc(n.nombre)}</td>${visibles.map(([k]) => CELDAS[k](n)).join("")}</tr>`).join("");
  $("#vacio").hidden = filas.length > 0;
  $("#consultar").disabled = E.ocupado || !E.normas.some(n => n.vigilar);
  $("#consultar").textContent = E.ocupado ? "Consultando…" : "Consultar ahora";
  $("#b-propiedades").disabled = !sel;
  const ver = $("#mostrar").value, activo = ver === "sugeridas", vistas = new Set(filas.filter(f => !f.contexto).map(f => f.n.id)), tapadas = plegadas.size ? 0 : E.normas.filter(n => n.vigilar && !vistas.has(n.id)).length;
  $("#filtro").hidden = !ver && !E.paises.length;
  const paises = E.paises.length ? `Países: <b>${enc(E.paises.map(p => NOMBRE_PAIS[p] || p).join(", "))}</b>.` : "", faltan = tapadas ? ` Vigiladas que no se ven: ${tapadas}.` : "";
  if (AVISOS[ver]) $("#filtro").innerHTML = `<span>${AVISOS[ver]}: <b>${vistas.size}</b></span><button data-a="ver-todas">Ver todas</button>`;
  else if (ver === "vigiladas") $("#filtro").innerHTML = `<span>${paises} Solo se muestran las normas que vigilas.${faltan}</span>${paises ? '<button data-a="paises">Cambiar países</button>' : ""}<button data-a="ver-todas">Ver todas para añadir más</button>`;
  else if (!activo && paises) $("#filtro").innerHTML = `<span>${paises} En la biblioteca hay ${BIBLIOTECA.filter(b => E.paises.includes(b[3])).length} marcos de esta selección.${faltan}</span><button data-a="biblioteca">Abrir biblioteca</button><button data-a="paises">Cambiar países</button><button data-a="quitar-filtros">Ver todas</button>`;
  if (activo) $("#filtro").innerHTML = `<span>${paises} Filtro según tu organización: <b>${E.normas.filter(n => n.nivel && dePais(n.codigoPais)).length}</b> normas y guías. Es orientativo; confirma el alcance.${sectorSinNormas(E.contexto) ? ` El catálogo no tiene normas propias de tu sector (${enc(sectorSinNormas(E.contexto))}): añádelas a tu revisión.` : ""}${faltan}</span>
    <button data-a="vigilar-probables" ${E.normas.some(n => n.nivel === 3 && n.fuente && !n.vigilar && dePais(n.codigoPais)) ? "" : "disabled"}>Vigilar las probables</button><button data-a="contexto">Cambiar respuestas</button><button data-a="quitar-filtros">Ver todas</button>`;
}

function pintarPie() {
  const c = E.consulta, cuenta = f => E.normas.filter(f).length;
  const ir = (t, n, v) => n ? `<button data-a="ver:${v}" title="Ver estas normas">${t}: ${n}</button>` : `<span>${t}: 0</span>`;
  const partes = [ir("Vigiladas", cuenta(n => n.vigilar), "vigiladas"), ir("Cambios sin leer", E.cambios.filter(x => !x.leido).length, "novedades"), ir("Por revisar", E.normas.reduce((t, n) => t + n.revisar, 0), "revisar"),
    ...(E.pendientes.length ? [`<button data-a="ver-pendientes" class="${E.pendientes.some(vencida) ? "mal" : ""}" title="Ver las acciones pendientes">Pendientes: ${E.pendientes.length}${E.pendientes.some(vencida) ? ", " + cuantos(E.pendientes.filter(vencida).length, "vencida", "vencidas") : ""}</button>`] : []),
    `<span>${enc(E.ocupado ? "Consultando las fuentes…" : c ? "Última consulta: " + hora(c.fin) : "Sin consultas")}</span>`];
  if (c && !E.ocupado) {
    if (c.error) partes.push(`<span class="mal">${enc(c.error)}</span>`);
    for (const [k, f] of Object.entries(c.fuentes)) partes.push(f.con_error ? `<button class="mal" data-a="ver:errores" data-v="${enc(k)}" title="Ver las normas con error">${enc(k)}: ${f.con_error} de ${f.normas} con error</button>`
      : f.avisos.length ? `<button class="ojo" data-a="avisos" data-v="${enc(k)}" title="Ver los avisos">${enc(k)}: con avisos</button>` : `<span class="bien">${enc(k)}: correcto</span>`);
  }
  $("#pie").innerHTML = partes.join("");
}

// --- Panel inferior ---
function pintarPanel() {
  $("#abajo").hidden = $("#divisor").hidden = !panel;
  $("#b-cambios").setAttribute("aria-pressed", panel === "cambios"); $("#b-requisitos").setAttribute("aria-pressed", panel === "requisitos"); $("#b-pendientes").setAttribute("aria-pressed", panel === "pendientes");
  if (panel === "cambios") pintarCambios(); else if (panel === "requisitos") pintarRequisitos(); else if (panel === "pendientes") pintarPendientes();
}
// Acciones sin terminar de todas las normas. No depende de la norma seleccionada.
function pintarPendientes() {
  $("#abajo").innerHTML = `<div class="titulo"><b>Pendientes de todas las normas</b><span id="pen-cuenta"></span><input id="pen-buscar" type="search" placeholder="Responsable, acción, norma…" aria-label="Buscar pendiente" value="${enc(penFiltro)}"><button data-a="exportar:pendientes">Exportar CSV</button></div><div id="pen-lista"></div>`;
  pintarListaPendientes();
}
const pendientesVistos = () => { const q = llano(penFiltro); return E.pendientes.filter(p => llano([p.responsable, p.accion, p.titulo, norma(p.norma)?.nombre, norma(p.norma)?.referencia].join(" ")).includes(q)); };
function pintarListaPendientes() {
  const v = pendientesVistos(), tarde = v.filter(vencida).length;
  $("#pen-cuenta").textContent = cuantos(v.length, "acción", "acciones") + (tarde ? ", " + cuantos(tarde, "vencida", "vencidas") : "");
  $("#pen-lista").innerHTML = v.length ? `<table><thead><tr><th>Acción</th><th>Responsable</th><th>Fecha límite</th><th>Norma</th><th>Requisito</th><th>Implantación</th></tr></thead><tbody>${v.map(p =>
    `<tr data-pendiente="${enc(JSON.stringify([p.norma, p.req]))}" class="${vencida(p) ? "c-error" : ""}"><td><button class="abrir">${enc(p.accion || "Sin describir")}</button></td><td>${enc(p.responsable || "Sin asignar")}</td><td>${p.limite ? dia(p.limite) + (vencida(p) ? " · vencida" : "") : "Sin fecha"}</td><td>${enc(norma(p.norma)?.referencia)}</td><td class="sugerencia" title="${enc(p.titulo)}">${enc(p.titulo)}</td><td>${enc(GRADOS[p.valor])}</td></tr>`).join("")}</tbody></table>`
    : `<p>${E.pendientes.length ? "Ninguna acción coincide." : "No hay acciones pendientes. Se añaden en la ficha de cada requisito, en Plan de acción."}</p>`;
}
// Abre la ficha sin salir de Pendientes. Anterior y Siguiente recorren las acciones de la misma norma.
async function abrirPendiente(id, req) {
  const d = await api("requisitos", {id}); if (!d.lista.some(r => r.req === req)) throw Error("No se puede abrir: vuelve a descargar los requisitos de esta norma.");
  R = d; cola = pendientesVistos().filter(p => p.norma === id).map(p => p.req); verRequisito(req, true);
}
function pintarCambios() {
  const n = sel && norma(sel), lista = E.cambios.filter(c => !n || c.norma === sel), sin = lista.filter(c => !c.leido).length, alto = $("#abajo").scrollTop;
  $("#abajo").innerHTML = `<div class="titulo"><b>${n ? enc(n.nombre) : "Todas las normas"}</b><span>${cuantos(lista.length, "cambio", "cambios")}, ${sin} sin leer</span>${sin ? '<button data-a="leidos">Marcar como leídos</button>' : ""}${n ? '<button data-a="todas">Ver todas</button>' : ""}</div>${(n?.errores || []).map(e => `<p class="mal">Error en la última consulta: ${enc(e)}</p>`).join("")}`
   + (lista.length ? `<table><thead><tr><th>Título</th>${n ? "" : "<th>Norma</th>"}<th>Tipo</th><th>Publicado</th><th>Detectado</th></tr></thead><tbody>${lista.map(c => `<tr data-cambio="${c.id}" class="${c.leido ? "" : "c-nuevo"}"><td><button class="abrir">${enc(c.titulo)}</button></td>${n ? "" : `<td>${enc(norma(c.norma)?.referencia || c.norma)}</td>`}<td>${enc(c.tipo)}</td><td>${dia(c.fecha)}</td><td>${c.previo ? "Anterior a tu vigilancia" : hora(c.visto)}</td></tr>`).join("")}</tbody></table>`
   : `<p>${n && !n.fuente ? "Solo enlace: esta fuente no permite la consulta automática, así que no se vigila." : n && !n.vigilar ? "No vigilas esta norma, así que no hay novedades que mostrar." : n && n.situacion === "Pendiente de consultar" ? "Pulsa Consultar ahora para ver sus novedades." : E.consulta ? "No se han detectado cambios ni publicaciones recientes." : "Marca las normas que te afectan y pulsa Consultar ahora. Verás lo publicado desde el año pasado y, a partir de entonces, lo que cambie."}</p>`
   + (n?.fuente && !n.vigilar ? '<p><button data-a="vigilar-consultar" class="boton">Vigilar y consultar</button></p>' : "")
   + (!n && !E.contexto.length && !E.normas.some(x => x.vigilar) ? '<p>¿No sabes por dónde empezar? <button data-a="contexto" class="boton">Filtrar según mi organización</button></p>' : ""));
  $("#abajo").scrollTop = alto;
}
async function cargarRequisitos(id = sel) {
  if (!id) { R = null; return pintarPanel(); }
  const d = await api("requisitos", {id});
  if (sel === id || $("#dialogo").open) { R = d; if (panel === "requisitos") pintarPanel(); }
}
function pintarRequisitos() {
  const caja = $("#abajo"), n = sel && norma(sel);
  if (!n) { caja.innerHTML = "<p>Selecciona una norma para ver sus requisitos.</p>"; return; }
  if (R?.norma !== sel) { caja.innerHTML = "<p>Cargando…</p>"; return; }
  const hechos = R.lista.filter(r => r.valor).length, revisar = R.lista.filter(r => r.revisar).length;
  caja.innerHTML = `<div class="titulo"><b>${enc(n.nombre)}</b>${R.lista.length ? `<span>${hechos} de ${R.lista.length} evaluados, ${revisar} por revisar</span>
    <input id="req-buscar" type="search" placeholder="Buscar en el texto" aria-label="Buscar requisito" value="${enc(reqFiltro)}">
    <select id="req-ver" aria-label="Mostrar requisitos"><option value="">Todos</option><option value="revisar">Por revisar</option>${Object.entries(GRADOS).map(([k, t]) => `<option value="=${k}">${enc(t)}</option>`).join("")}</select>
    <button data-a="exportar-requisitos">Exportar CSV</button>` : ""}</div>${R.aviso ? `<p class="ojo">${enc(R.aviso)}</p>` : ""}${ofertaRequisitos(n)}<div id="req-lista"></div>`;
  if (R.lista.length) { $("#req-ver").value = reqVer; pintarListaRequisitos(); }
}
function ofertaRequisitos(n) {
  if (n.fuente === "BOE" && !R.lista.length) return '<p><button data-a="bajar-requisitos" class="boton">Descargar requisitos del BOE</button></p>';
  const b = BIBLIOTECA.find(x => x[0] === CONTROLES[n.id]); if (!b) return n.marco || n.fuente === "BOE" ? "" : '<p><button data-a="biblioteca" class="boton">Buscar en la biblioteca</button></p>';
  return norma("M-" + b[0]) ? `<p><button data-a="ver-controles" class="boton">Ver los controles descargados: ${enc(b[1])}</button></p>`
    : `<p><button data-a="bajar-controles" class="boton">Descargar ${b[5]} controles de la biblioteca</button> ${enc(b[1])}, en ${enc((IDIOMAS[b[4]] || b[4]).toLowerCase())}. Texto no oficial. Derechos: ${enc(b[6] || "sin indicar")}</p>`;
}
const resumenPlan = p => [p.hecha ? "Hecha" : p.limite ? dia(p.limite) + (vencida(p) ? " · vencida" : "") : "", p.responsable || p.accion].filter(Boolean).join(" · ");
const requisitosVistos = () => { const q = llano(reqFiltro); return R.lista.filter(r => (!reqVer || (reqVer === "revisar" ? r.revisar : r.valor === reqVer.slice(1))) && llano([r.titulo, r.texto, r.nota, r.plan.accion, r.plan.responsable].join(" ")).includes(q)); };
function pintarListaRequisitos() {
  const v = requisitosVistos();
  $("#req-lista").innerHTML = v.length ? `<table><thead><tr><th>Requisito</th><th>Implantación</th><th>Situación</th><th>Plan</th><th>Nota y evidencias</th><th>Evaluado</th></tr></thead><tbody>${v.map(r =>
    `<tr data-req="${enc(r.req)}" class="${r.revisar ? "c-revisar" : r.valor ? "c-vigilada" : ""}"><td><button class="abrir">${enc(r.titulo)}</button></td><td><button class="grado" data-grado title="Cambiar el grado">${enc(GRADOS[r.valor])}</button></td><td>${!r.localizado ? "No localizado" : r.revisar ? "Revisar: texto cambiado" : ""}</td><td class="sugerencia ${vencida(r.plan) ? "mal" : ""}" title="${enc(r.plan.accion)}">${enc(resumenPlan(r.plan))}</td><td>${enc(r.nota.length > 90 ? r.nota.slice(0, 90) + "…" : r.nota)}</td><td>${hora(r.fecha)}</td></tr>`).join("")}</tbody></table>` : "<p>Ningún requisito coincide.</p>";
}

// --- Diálogos ---
let borrador = null, alSeguir = null, guardando = false;  // borrador: {cambiado(), guardar()} del diálogo abierto.
const sinGuardar = () => $("#dialogo").open && !!borrador?.cambiado();
// Antes de abandonar un diálogo con texto escrito, pregunta.
function abandonar(seguir) {
  if (guardando) return;
  if (!sinGuardar()) return seguir();
  alSeguir = seguir; $("#d-salir").hidden = false; $("#d-salir .principal").focus();
}
const cerrarDialogo = () => { borrador = null; $("#dialogo").close(); };
async function guardarBorrador() {
  if (guardando) return false;
  guardando = true;
  try { await borrador.guardar(); borrador = null; return true; } finally { guardando = false; }
}
function dialogo(titulo, cuerpo, botones = "", clase = "") {
  const d = $("#dialogo"); d.className = clase; borrador = null;
  d.innerHTML = `<div class="d-cab"><h2 id="d-titulo">${enc(titulo)}</h2><button data-a="cerrar" aria-label="Cerrar">✕</button></div><div class="d-cuerpo">${cuerpo}</div><p id="d-error" class="mal" hidden></p><div id="d-salir" hidden><span>Tienes cambios sin guardar.</span><button data-a="salir-guardando" class="principal">Guardar</button><button data-a="salir-sin-guardar">Descartar</button><button data-a="seguir-editando">Seguir editando</button></div><div class="d-pie">${botones}<button data-a="cerrar">Cerrar</button></div>`;
  if (!d.open) d.showModal();
  d.querySelector(".d-cuerpo").scrollTop = 0;
}
const datos = pares => `<dl>${pares.filter(p => p[1]).map(([k, v]) => `<dt>${k}</dt><dd>${v}</dd>`).join("")}</dl>`;
const enlace = (url, t) => `<a href="${enc(url)}" target="_blank" rel="noreferrer">${t}</a>`;
function diferencias(d) {
  if (!d) return "";
  return d.cambios.map(c => `<div class="dif"><b>${enc(c.apartado)} · ${enc(c.tipo)}</b>${diaBoe(c.vigencia) ? ` <small>en vigor desde ${diaBoe(c.vigencia)}</small>` : ""}${c.antes ? `<pre class="antes">${enc(c.antes)}</pre>` : ""}${c.despues ? `<pre class="despues">${enc(c.despues)}</pre>` : ""}</div>`).join("")
    + (d.total > d.cambios.length ? `<p>Se muestran ${d.cambios.length} de ${d.total} diferencias.</p>` : "");
}
function propiedades() {
  const n = sel && norma(sel); if (!n) return;
  dialogo(n.nombre, datos([["Referencia", enc(n.referencia)], ["Identificador", enc(n.oficial)], ["País", enc(n.pais)], ["Versión", enc(n.marco?.version)], ["Idioma", enc(n.marco && (IDIOMAS[n.marco.idioma] || n.marco.idioma))], ["Derechos", enc(n.marco?.derechos)], ["Descargado", hora(n.marco?.fecha)], ["Área", enc(n.area)], ["A quién suele afectar", enc(n.ambito)], ["Dónde mirar", enc(n.apartado)],
    ["Sugerencia", enc(n.sugerencia)], ["Relación", n.padre && enc(n.relacion + ": " + norma(n.padre).nombre)], ["Fuente", enc(n.fuente || "Solo enlace. No se vigila")], ["Situación", enc(n.situacion)], ["Última comprobación correcta", hora(n.comprobada)],
    ["Errores", n.errores.map(e => `<div class="mal">${enc(e)}</div>`).join("")], [n.marco ? "Origen" : "Texto oficial", enlace(n.url, n.marco ? "Abrir en CISO Assistant" : "Abrir fuente oficial")]])
    + `<label>Nota<textarea id="nota" maxlength="2000" rows="4" placeholder="Alcance, responsable, motivo…">${enc(n.nota)}</textarea></label>`, '<button data-a="guardar-nota" class="principal">Guardar nota</button>');
  borrador = {cambiado: () => $("#nota").value.trim() !== n.nota, guardar: async () => { await api("nota", {id: n.id, nota: $("#nota").value}); await refrescar(); }};
}
function verCambio(id) {
  const c = E.cambios.find(x => x.id === id); if (!c) return;
  dialogo(c.titulo, datos([["Norma", enc(norma(c.norma)?.nombre || c.norma)], ["Tipo", enc(c.tipo)], ["Publicado", dia(c.fecha)], ["Detectado", c.previo ? "Ya estaba publicado cuando empezaste a vigilar" : hora(c.visto)], ["Detalle", enc(c.detalle)], ["Publicación", enlace(c.url, "Abrir publicación")]])
    + (c.peso === 1 ? '<p class="ojo">Coincidencia orientativa: comprueba si afecta a la norma.</p>' : "") + diferencias(c.diferencias), `<button data-a="no-leido" data-v="${c.id}">Marcar como no leído</button>`);
  if (!c.leido) hacer(async () => { await api("leer", {ids: [id], leido: true}); await refrescar(); });
}
function verContexto() {
  const r = new Set(E.contexto.length ? E.contexto : ["es"]);
  const opcion = ([v, x]) => `<option value="${v}" ${v && r.has(v) ? "selected" : ""}>${enc(x)}</option>`;
  const lista = (k, t) => {
    const grupos = [...new Set(PREGUNTAS[k].map(o => o[2] || ""))];
    return `<label>${t}<select data-grupo="${k}">${grupos.map(g => { const o = PREGUNTAS[k].filter(x => (x[2] || "") === g).map(opcion).join(""); return g ? `<optgroup label="${enc(g)}">${o}</optgroup>` : o; }).join("")}</select></label>`;
  };
  dialogo("Filtrar según mi organización", `<p>Marca lo que corresponda. Verás las normas que conviene mirar primero y el motivo; tú decides cuáles vigilar. Si tienes varias actividades, márcalas en las casillas.</p>
    <div class="evaluar">${lista("sector", "Sector principal")}${lista("plantilla", "Plantilla")}</div>
    <div class="casillas">${PREGUNTAS.casillas.map(([k, t]) => `<label><input type="checkbox" value="${k}" ${r.has(k) ? "checked" : ""}>${enc(t)}</label>`).join("")}</div>
    <p class="ojo">Es orientativo y puede no incluir normas que te afecten. Las respuestas no salen de este equipo.</p>`,
    (E.contexto.length ? '<button data-a="borrar-contexto">Borrar respuestas</button>' : "") + '<button data-a="aplicar-contexto" class="principal">Aplicar filtro</button>');
}
function verPaises() {
  const grupos = [...new Set(PAISES.map(p => p[2]))], cuenta = k => { const n = E.normas.filter(x => x.codigoPais === k && !x.marco).length, b = BIBLIOTECA.filter(x => x[3] === k).length; return [n && n + " en el árbol", b && b + " en la biblioteca"].filter(Boolean).join(", "); };
  dialogo("Filtrar por países", `<p>Elige de qué países quieres ver normas y marcos. Si no marcas ninguno, se ven todos.</p>${grupos.map(g => `<h3>${enc(g)}</h3><div class="casillas paises">${PAISES.filter(p => p[2] === g).map(([k, t]) => `<label><input type="checkbox" value="${k}" ${E.paises.includes(k) ? "checked" : ""}><span>${enc(t)} <small>${cuenta(k)}</small></span></label>`).join("")}</div>`).join("")}
    <p class="ojo">LexMon vigila en su fuente oficial las leyes de España y de la Unión Europea. De los demás países hay guías y marcos de la biblioteca, no toda su legislación. No incluye sentencias.</p>`, '<button data-a="aplicar-paises" class="principal">Aplicar</button>');
}
function verBiblioteca() {
  bibPais = E.paises.length ? "*" : ""; bibFiltro = "";
  const conMarcos = PAISES.filter(p => BIBLIOTECA.some(b => b[3] === p[0]));
  dialogo("Biblioteca de marcos", `<p>Marcos de controles del proyecto abierto CISO Assistant. Marca los que quieras y descárgalos juntos desde su repositorio en GitHub. Después se vigila si publican otra versión y puedes evaluarlos en Requisitos.</p>
    <div class="herramientas"><input id="bib-buscar" type="search" placeholder="Buscar por nombre o autor" aria-label="Buscar marco"><select id="bib-pais" aria-label="País"><option value="">Todos los países</option>${E.paises.length ? '<option value="*">Países del filtro</option>' : ""}${conMarcos.map(([k]) => `<option value="${k}">${enc(NOMBRE_PAIS[k])}</option>`).join("")}</select><span id="bib-cuenta"></span></div>
    <div id="bib-lista" tabindex="0"></div><p></p><p class="ojo">No son textos oficiales. El proyecto usa la licencia AGPL v3 y cada marco conserva los derechos de su autor: comprueba que puedes usarlo, sobre todo los de ISO, CIS o PCI.</p>`, '<span id="bib-estado" role="status"></span><button data-a="soltar-marcos" id="bib-soltar">Quitar selección</button><button data-a="bajar-elegidos" id="bib-bajar" class="principal"></button>', "ancho");
  $("#bib-pais").value = bibPais; pintarBiblioteca();
}
function pintarBiblioteca() {
  const caja = $("#bib-lista"); if (!caja) return;
  const q = llano(bibFiltro), alto = caja.scrollTop, mios = new Map(E.normas.filter(n => n.marco).map(n => [n.marco.archivo, n]));
  const v = BIBLIOTECA.filter(b => (!bibPais || (bibPais === "*" ? E.paises.includes(b[3]) : b[3] === bibPais)) && llano([b[0], b[1], b[2], NOMBRE_PAIS[b[3]]].join(" ")).includes(q));
  $("#bib-cuenta").textContent = v.length + (v.length === 1 ? " marco" : " marcos");
  const listo = b => { const n = mios.get(b[0]); return n && !n.marco.nueva; }, libres = v.filter(b => !listo(b)), marcados = libres.filter(b => elegidos.has(b[0])).length;
  const suma = BIBLIOTECA.filter(b => elegidos.has(b[0])).reduce((t, b) => t + b[5], 0);
  $("#bib-bajar").textContent = lote ? "Detener" : elegidos.size ? `Descargar seleccionados (${elegidos.size})` : "Descargar seleccionados";
  $("#bib-bajar").disabled = lote ? lote.parar : !elegidos.size || !!bajando; $("#bib-soltar").disabled = !!lote || !elegidos.size;
  $("#bib-estado").textContent = lote ? `Descargando ${lote.hechos + 1} de ${lote.total}…` : elegidos.size ? suma.toLocaleString("es-ES") + " controles" : "";
  caja.innerHTML = v.length ? `<table><thead><tr><th><input type="checkbox" id="bib-todos" aria-label="Seleccionar todos los que se ven" title="Seleccionar todos los que se ven" ${libres.length && marcados === libres.length ? "checked" : ""} ${lote || !libres.length ? "disabled" : ""}></th><th>Marco</th><th>Autor</th><th>País</th><th>Idioma</th><th>Controles</th><th>Derechos</th></tr></thead><tbody>${v.map(b => { const n = mios.get(b[0]);
    return `<tr class="${n ? "c-vigilada" : ""}"><td><input type="checkbox" data-marco="${enc(b[0])}" aria-label="Seleccionar ${enc(b[1])}" ${listo(b) || elegidos.has(b[0]) ? "checked" : ""} ${listo(b) || lote ? "disabled" : ""}></td><td>${enc(b[1])}${bajando === b[0] ? " <small>Descargando…</small>" : fallidos.has(b[0]) ? ` <small class="mal">${enc(fallidos.get(b[0]))}</small>` : listo(b) ? " <small>Descargado</small>" : n ? ' <small class="ojo">Hay otra versión</small>' : ""}</td><td class="autor" title="${enc(b[2])}">${enc(b[2])}</td><td>${enc(NOMBRE_PAIS[b[3]])}</td><td>${enc(IDIOMAS[b[4]] || b[4])}</td><td class="num">${b[5]}</td><td class="derechos" title="${enc(b[6])}">${enc(b[6] || "Sin indicar")}</td></tr>`; }).join("")}</tbody></table>` : "<p>Ningún marco coincide.</p>";
  caja.scrollTop = alto;
  if ($("#bib-todos")) $("#bib-todos").indeterminate = marcados > 0 && marcados < libres.length;
}
// Descarga uno a uno para no cargar el servidor. Un fallo no detiene a los demás y queda seleccionado para reintentarlo.
async function bajarElegidos() {
  if (lote) { lote.parar = true; return pintarBiblioteca(); }
  if (bajando || !elegidos.size) return;
  const cola = BIBLIOTECA.map(b => b[0]).filter(a => elegidos.has(a)); let bien = 0;
  lote = {total: cola.length, hechos: 0, parar: false}; fallidos.clear();
  for (const a of cola) {
    if (lote.parar || cerrado) break;
    try { await traerMarco(a); elegidos.delete(a); bien++; } catch (e) { fallidos.set(a, e.message); }
    lote.hechos++;
  }
  const quedan = cola.length - bien - fallidos.size; lote = null; if (cerrado) return;
  pintarBiblioteca();
  const texto = `Marcos descargados: ${bien}.${fallidos.size ? ` Con error: ${fallidos.size}; siguen seleccionados.` : ""}${quedan ? ` Sin descargar: ${quedan}.` : ""}`;
  if ($("#bib-estado")) $("#bib-estado").textContent = texto; if (!$("#dialogo").open) avisar(texto);
}
async function traerMarco(archivo) {
  if (bajando) return null;
  bajando = archivo; pintarBiblioteca();
  try {
    const d = await api("descargar-marco", {archivo}); let m;
    try { m = leerMarco(d.texto); } catch (e) { throw Error("No se ha podido leer el marco: " + e.message); }
    m.pais = BIBLIOTECA.find(b => b[0] === archivo)?.[3] || norma("M-" + archivo)?.codigoPais || "INT";
    await api("guardar-marco", {archivo, huella: d.huella, marco: m}); await refrescar();
    return m;
  } finally { bajando = ""; pintarBiblioteca(); }
}
// La cola es la lista visible al abrir: así «Siguiente» no salta aunque el filtro deje de mostrar lo ya evaluado.
let reqAbierto = null, cola = [];
const vecino = paso => { for (let i = cola.indexOf(reqAbierto.req) + paso; cola[i]; i += paso) if (R.lista.some(r => r.req === cola[i])) return cola[i]; return null; };
const evaluarRequisito = (id, r, valor, nota, plan) => api("evaluar", {id, req: r.req, valor, nota, huella: r.huella, ...(plan ? {plan} : {})});
const leerPlan = () => ({accion: $("#p-accion").value.trim(), responsable: $("#p-responsable").value.trim(), limite: $("#p-limite").value, hecha: $("#p-hecha").checked});
const hayPlan = p => !!(p.accion || p.responsable || p.limite);
async function recargarRequisitos() { const alto = $("#abajo").scrollTop; await cargarRequisitos(R.norma); $("#abajo").scrollTop = alto; await refrescar(); }
const RELACION = {"=": "Equivalente", "<": "Este está incluido en el otro", ">": "Este abarca el otro", "~": "Coincide en parte"};
const nombreMarco = a => norma("M-" + a)?.nombre || BIBLIOTECA.find(b => b[0] === a)[1];
// Otros marcos con tabla publicada: {marco: [tablas]}.
const tablasDe = a => { const m = new Map(); for (const e of EQUIVALENCIAS) if (e[1] === a || e[2] === a) { const o = e[1] === a ? e[2] : e[1]; m.set(o, [...(m.get(o) || []), e]); } return m; };
let bajandoTablas = false;
async function cargarSimilares() {
  const n = norma(R.norma), r = reqAbierto, sigue = () => $("#similares") && reqAbierto === r;
  if (!n.marco) { $("#similares").innerHTML = n.id === "ENS" ? `<p>LexMon no incluye equivalencias para el ENS. El CCN publica su correspondencia con ISO 27001 en la guía CCN-STIC 825: ${enlace("https://www.ccn-cert.cni.es/es/guias-de-acceso-publico-ccn-stic/series-ccn-stic/800-guia-esquema-nacional-de-seguridad.html", "guías del CCN")}.</p>`
    : "<p>Solo se muestran entre marcos de la biblioteca.</p>"; return; }
  const todas = tablasDe(n.marco.archivo);
  if (!todas.size) { $("#similares").innerHTML = "<p>CISO Assistant no publica equivalencias para este marco.</p>"; return; }
  const d = await api("similares", {id: n.id, req: r.req}); if (!sigue()) return;
  const mios = [...todas.keys()].filter(a => norma("M-" + a)), resto = [...todas.keys()].filter(a => !norma("M-" + a)), faltan = mios.filter(a => todas.get(a).some(e => !d.tablas.includes(e[0])));
  const total = d.marcos.reduce((t, m) => t + m.lista.length, 0);
  $("#similares").innerHTML = d.marcos.map(m => `<details ${total <= 12 ? "open" : ""}><summary>${enc(m.nombre)} <small>${cuantos(m.lista.length, "requisito", "requisitos")}</small></summary><table><tbody>${m.lista.map(x =>
      `<tr><td><button class="abrir" data-a="similar" data-v="${enc(JSON.stringify([m.norma, x.req]))}">${enc(x.titulo)}</button></td><td>${RELACION[x.relacion]}</td><td>${enc(x.revisar ? "Revisar: texto cambiado" : GRADOS[x.valor])}</td></tr>`).join("")}</tbody></table></details>`).join("")
    + (total ? '<p class="ojo">Orientativo. Aunque se parezcan, cumplir uno no garantiza cumplir el otro. Fuente: CISO Assistant.</p>' : mios.length > faltan.length ? "<p>Las tablas descargadas no relacionan este requisito con ningún otro.</p>" : "")
    + (faltan.length ? `<p><button data-a="bajar-tablas" class="boton" ${bajandoTablas ? "disabled" : ""}>${bajandoTablas ? "Descargando…" : "Descargar equivalencias"}</button> Con ${enc(faltan.map(nombreMarco).join(", "))}.</p>` : "")
    + (resto.length ? `<details><summary>${mios.length ? "Otros marcos" : "Marcos"} con equivalencias que no has descargado <small>${resto.length}</small></summary><p>${enc(resto.map(nombreMarco).sort((a, b) => a.localeCompare(b, "es")).join(" · "))}</p><p><button data-a="ir-biblioteca" class="boton">Abrir biblioteca</button></p></details>` : "");
}
// Baja las tablas entre este marco y los que ya tienes. Un fallo no detiene a las demás.
async function bajarTablas() {
  if (bajandoTablas) return;
  const n = norma(R.norma), {tablas} = await api("similares", {id: n.id, req: reqAbierto.req}), fallos = [];
  const cola = [...tablasDe(n.marco.archivo)].filter(([a]) => norma("M-" + a)).flatMap(([, t]) => t).filter(e => !tablas.includes(e[0]));
  bajandoTablas = true;
  try {
    if ($("#similares")) await cargarSimilares();
    for (const [archivo, a, b, origen] of cola) {
      try { const d = await api("descargar-marco", {archivo}); await api("guardar-equivalencias", {archivo, a, b, pares: leerEquivalencias(d.texto, origen)}); }
      catch (e) { fallos.push(e.message); }
    }
  } finally { bajandoTablas = false; }
  if ($("#similares")) await cargarSimilares();
  if (fallos.length) throw Error(`Tablas con error: ${fallos.length} de ${cola.length}. ${fallos[0]}`);
}
// Al abrir un similar se recuerda de dónde se viene, para poder volver.
let camino = [];
async function irARequisito(id, req) {
  if (!norma(id)) throw Error("Ese marco ya no está descargado.");
  if (panel === "requisitos") { elegir(id); await cargarRequisitos(); } else { reqFiltro = reqVer = ""; R = await api("requisitos", {id}); }
  if (R?.norma !== id || !R.lista.some(r => r.req === req)) { cerrarDialogo(); throw Error("Ese requisito ya no está en el marco."); }
  verRequisito(req, false, true);
}
function verRequisito(req, seguir, enCamino) {
  if (!enCamino) camino = [];
  const r = reqAbierto = R.lista.find(x => x.req === req), suNorma = R.norma;
  if (!seguir) cola = requisitosVistos().map(x => x.req);
  const antes = vecino(-1), despues = vecino(1);
  dialogo(r.titulo, (!r.localizado ? '<p class="ojo">No se localiza en el texto actual. Se conserva tu evaluación; para retirarla, elige «Sin evaluar» y borra la nota.</p>' : r.revisar ? '<p class="ojo">El texto ha cambiado desde tu evaluación. Revísala y guárdala de nuevo.</p>' : "")
    + `<div class="evaluar"><label>Implantación<select id="valor">${Object.entries(GRADOS).map(([k, t]) => `<option value="${k}" ${k === r.valor ? "selected" : ""}>${enc(t)}</option>`).join("")}</select></label>
    <label>Nota y evidencias<textarea id="evidencia" maxlength="4000" rows="3" placeholder="Documento, ubicación…">${enc(r.nota)}</textarea></label></div>
    <h3>Plan de acción</h3><div class="plan"><label class="crece">Acción<input id="p-accion" maxlength="1000" placeholder="Qué hay que hacer" value="${enc(r.plan.accion)}"></label>
    <label>Responsable<input id="p-responsable" maxlength="200" list="p-personas" value="${enc(r.plan.responsable)}"></label><datalist id="p-personas">${[...new Set(E.pendientes.map(p => p.responsable).filter(Boolean))].sort().map(p => `<option value="${enc(p)}">`).join("")}</datalist>
    <label>Fecha límite<input id="p-limite" type="date" min="2000-01-01" max="2099-12-31" value="${enc(r.plan.limite)}"></label><label class="hecha"><input id="p-hecha" type="checkbox" ${r.plan.hecha ? "checked" : ""}>Hecha</label></div>`
    + (r.diferencias ? "<h3>Qué ha cambiado</h3>" + diferencias({...r.diferencias, cambios: r.diferencias.cambios.map(c => ({...c, apartado: "Texto"}))}) : "")
    + `<h3>Texto${diaBoe(r.vigencia) ? ` <small>en vigor desde ${diaBoe(r.vigencia)}</small>` : ""}</h3><div class="texto">${enc(r.texto)}</div><h3>Similares en otros marcos</h3><div id="similares"><p>Buscando…</p></div>`, `<span class="izquierda">${camino.length ? `<button data-a="volver" title="${enc(camino.at(-1).titulo)}">‹ Volver a ${enc(norma(camino.at(-1).id)?.referencia || "el anterior")}</button>` : ""}<button data-a="requisito" data-v="-1" ${antes ? "" : "disabled"}>‹ Anterior</button><button data-a="requisito" data-v="1" ${despues ? "" : "disabled"}>Siguiente ›</button><span>${cola.indexOf(r.req) + 1} de ${cola.length}</span></span>
    <button data-a="guardar-requisito" class="${despues ? "" : "principal"}">Guardar</button>${despues ? '<button data-a="guardar-siguiente" class="principal" title="Ctrl+Intro">Guardar y siguiente</button>' : ""}`, "ficha");
  const mismoPlan = p => ["accion", "responsable", "limite", "hecha"].every(k => p[k] === r.plan[k]);
  borrador = {cambiado: () => $("#valor").value !== r.valor || $("#evidencia").value.trim() !== r.nota || !mismoPlan(leerPlan()) || $("#p-limite").validity.badInput, guardar: async () => {
    const valor = $("#valor").value, nota = $("#evidencia").value, plan = leerPlan();
    if (!$("#p-limite").validity.valid) throw Error("Completa la fecha límite o bórrala.");
    if (plan.hecha && !hayPlan(plan)) throw Error("Describe la acción antes de marcarla como hecha.");
    if (valor || nota.trim() || hayPlan(plan) || hayPlan(r.plan) || r.valor || r.nota || r.revisar) { await evaluarRequisito(suNorma, r, valor, nota, plan); await recargarRequisitos(); }
  }};
  $("#valor").focus(); hacer(cargarSimilares);
}
// Cambia el grado sin abrir la ficha. Si el texto ha cambiado, hay que verlo antes: se abre la ficha.
function cambiarGrado(boton) {
  const r = R.lista.find(x => x.req === boton.closest("[data-req]").dataset.req);
  if (r.revisar || !r.localizado) return verRequisito(r.req);
  const s = document.createElement("select"); let hecho = false; s.dataset.grado = ""; s.setAttribute("aria-label", "Implantación");
  s.innerHTML = Object.entries(GRADOS).map(([k, t]) => `<option value="${k}" ${k === r.valor ? "selected" : ""}>${enc(t)}</option>`).join("");
  const volver = () => { if (!hecho && s.isConnected) { hecho = true; s.replaceWith(boton); } };
  s.addEventListener("blur", volver); s.addEventListener("keydown", e => { if (e.key === "Escape") { volver(); boton.focus(); } });
  s.addEventListener("change", () => { if (hecho) return; hecho = true; s.disabled = true; hacer(async () => {
    try { await evaluarRequisito(R.norma, r, s.value, r.nota); } catch (e) { s.replaceWith(boton); throw e; }
    await recargarRequisitos(); [...document.querySelectorAll("[data-req]")].find(f => f.dataset.req === r.req)?.querySelector(".grado").focus({preventScroll: true});
  }); });
  boton.replaceWith(s); s.focus();
  try { s.showPicker(); } catch { /* Sin apertura automática: se abre con un clic. */ }
}
function verColumnas() {
  dialogo("Columnas", `<p>Elige qué columnas se ven en la tabla de normas.</p><div class="casillas columnas">${todasColumnas().slice(1).map(([k, t]) => `<label><input type="checkbox" value="${k}" ${ocultas.has(k) ? "" : "checked"}>${enc(t)}</label>`).join("")}</div>
    <p>Evaluados indica cuántos requisitos tienen un grado asignado, no cuántos se cumplen.</p>`, '<button data-a="aplicar-columnas" class="principal">Aplicar</button>');
}

// --- Acciones ---
function elegir(id) {
  sel = id; reqFiltro = reqVer = ""; $("#abajo").scrollTop = 0; pintarArbol(); pintarPanel();
  $("#normas .sel")?.scrollIntoView({block: "nearest"});
  if (panel === "requisitos") hacer(cargarRequisitos);
}
async function vigilar(ids, si) {
  ids = ids.filter(i => norma(i).fuente && norma(i).vigilar !== si);
  if (ids.length) { await api("marcar", {ids, vigilar: si}); await refrescar(); }
}
const rama = id => [id, ...hijas(id).flatMap(h => rama(h.id))];
// Marcar una norma arrastra a las que dependen de ella. Con un filtro activo, solo a las que se ven.
async function vigilarRamas(ids, si) {
  const vistas = $("#buscar").value || $("#mostrar").value || E.paises.length ? new Set(filas.filter(f => !f.contexto).map(f => f.n.id)) : null;
  const todas = [...new Set(ids.flatMap(id => [id, ...rama(id).filter(x => !vistas || vistas.has(x))]))];
  const cambian = todas.filter(i => norma(i).fuente && norma(i).vigilar !== si).length;
  await vigilar(todas, si);
  if (cambian > ids.length) avisar((si ? "Marcadas: " : "Desmarcadas: ") + cambian + ", con las que dependen. Para una sola, usa el botón derecho.");
}
async function exportar(formato, id) {
  const d = await api("exportar", {formato, norma: id || null}), a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([d.tipo === "text/csv" ? "\ufeff" : "", d.contenido], {type: d.tipo}));
  a.download = d.nombre; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}
function cambiarPanel(p) { panel = panel === p ? "" : p; pintarPanel(); if (panel === "requisitos") hacer(cargarRequisitos); hacer(() => recordar({panel})); }
// Desde la barra inferior: muestra las normas afectadas y abre el panel que lo explica.
function ver(vista, fuente) {
  $("#mostrar").value = vista; $("#buscar").value = "";
  if (vista === "vigiladas") return pintarArbol();
  panel = vista === "revisar" ? "requisitos" : "cambios";
  const n = vista === "novedades" ? null : E.normas.find(x => vista === "revisar" ? x.revisar : x.errores.length && x.fuente === fuente) || E.normas.find(x => vista === "errores" && x.errores.length);
  elegir(n?.id || null);
  if (vista === "revisar") reqVer = "revisar";
}
const ACCIONES = {
  consultar: async () => { if (!E.ocupado) { await api("consultar"); await refrescar(); } },
  cambios: () => cambiarPanel("cambios"), requisitos: () => cambiarPanel("requisitos"), pendientes: () => cambiarPanel("pendientes"), "ver-pendientes": () => { penFiltro = ""; panel = "pendientes"; pintarPanel(); }, propiedades, todas: () => elegir(null),
  cerrar: () => abandonar(cerrarDialogo),
  "salir-guardando": async () => { const seguir = alSeguir; if (await guardarBorrador()) seguir(); }, "salir-sin-guardar": () => { borrador = null; alSeguir(); }, "seguir-editando": () => { $("#d-salir").hidden = true; ($("#evidencia") || $("#nota")).focus(); },
  ver: (v, fuente) => ver(v, fuente), "ver-todas": () => { $("#mostrar").value = $("#buscar").value = ""; pintarArbol(); },
  avisos: k => dialogo(k + ": avisos", `<p>La consulta ha terminado, pero conviene que sepas esto:</p><ul>${(E.consulta.fuentes[k]?.avisos || []).map(a => `<li>${enc(a)}</li>`).join("")}</ul>`),
  similar: v => abandonar(() => hacer(async () => { const [id, req] = JSON.parse(v); camino.push({id: R.norma, req: reqAbierto.req, titulo: reqAbierto.titulo}); await irARequisito(id, req); })),
  volver: () => abandonar(() => hacer(async () => { const x = camino.pop(); await irARequisito(x.id, x.req); })),
  "bajar-tablas": bajarTablas, "ir-biblioteca": () => abandonar(verBiblioteca),
  columnas: verColumnas,
  "aplicar-columnas": async () => { ocultas = new Set([...document.querySelectorAll(".columnas input:not(:checked)")].map(x => x.value)); if (ocultas.has(orden)) orden = ""; $("#dialogo").close(); pintarArbol(); await recordar({ocultas: [...ocultas], orden, sentido}); },
  leidos: async () => { await api("leer", {ids: E.cambios.filter(c => !c.leido && (!sel || c.norma === sel)).map(c => c.id), leido: true}); await refrescar(); },
  "no-leido": async v => { await api("leer", {ids: [Number(v)], leido: false}); $("#dialogo").close(); await refrescar(); },
  "guardar-nota": async () => { if (await guardarBorrador()) cerrarDialogo(); },
  "guardar-requisito": async () => { if (await guardarBorrador()) cerrarDialogo(); },
  "guardar-siguiente": async () => { if (await guardarBorrador()) { const v = vecino(1); if (v) verRequisito(v, true); else cerrarDialogo(); } },
  requisito: paso => abandonar(() => { const v = vecino(Number(paso)); if (v) verRequisito(v, true); }),
  "exportar-requisitos": () => exportar("requisitos", sel), exportar: v => exportar(v),
  vigilar: () => vigilarRamas([sel], !norma(sel).vigilar), "vigilar-una": () => vigilar([sel], !norma(sel).vigilar),
  "vigilar-vistas": () => vigilar(filas.filter(f => !f.contexto).map(f => f.n.id), true), "quitar-vistas": () => vigilar(filas.filter(f => !f.contexto).map(f => f.n.id), false),
  abrir: () => window.open(norma(sel).url, "_blank", "noopener,noreferrer"),
  copiar: async () => { const n = norma(sel); await navigator.clipboard.writeText([n.nombre, n.referencia, n.url].join("\t")); avisar("Copiado."); },
  contexto: verContexto,
  "aplicar-contexto": async () => {
    const d = $("#dialogo"), respuestas = [...d.querySelectorAll("[data-grupo]")].map(s => s.value).concat([...d.querySelectorAll(".casillas input:checked")].map(c => c.value)).filter(Boolean);
    if (!respuestas.length) throw Error("Marca al menos una opción.");
    await api("contexto", {respuestas}); d.close(); orden = ""; $("#buscar").value = ""; $("#mostrar").value = "sugeridas"; await refrescar(); pintarArbol(); pintarPanel(); $("#arriba").scrollTop = 0;
  },
  "borrar-contexto": async () => { await api("contexto", {respuestas: []}); $("#dialogo").close(); $("#mostrar").value = ""; await refrescar(); pintarArbol(); },
  "ver-sugeridas": () => { $("#mostrar").value = "sugeridas"; pintarArbol(); },
  "quitar-filtros": async () => { $("#mostrar").value = $("#buscar").value = ""; if (E.paises.length) { await api("paises", {paises: []}); await refrescar(); } pintarArbol(); },
  "vigilar-probables": () => vigilar(E.normas.filter(n => n.nivel === 3 && dePais(n.codigoPais)).map(n => n.id), true),
  paises: verPaises,
  "vigilar-consultar": async () => { await vigilar([sel], true); await ACCIONES.consultar(); },
  "bajar-requisitos": async () => { const id = sel; avisar("Descargando del BOE…"); await api("descargar-requisitos", {id}); if (sel === id) await cargarRequisitos(); avisar("Requisitos descargados."); },
  "bajar-controles": async () => { const id = sel, a = CONTROLES[id]; avisar("Descargando de la biblioteca…"); const m = await traerMarco(a); if (!m) return; if (sel === id) elegir("M-" + a); avisar("Descargado y vigilado: " + m.lista.length + " controles."); },
  "ver-controles": () => { const id = "M-" + CONTROLES[sel]; $("#buscar").value = $("#mostrar").value = ""; elegir(id); },
  "aplicar-paises": async () => { const paises = [...document.querySelectorAll(".paises input:checked")].map(c => c.value); await api("paises", {paises}); $("#dialogo").close(); orden = ""; await refrescar(); $("#arriba").scrollTop = 0; },
  biblioteca: verBiblioteca, "bajar-elegidos": bajarElegidos, "soltar-marcos": () => { elegidos.clear(); fallidos.clear(); pintarBiblioteca(); },
  "actualizar-marco": async () => { const id = sel, m = await traerMarco(norma(id).marco.archivo); if (!m) return; if (panel === "requisitos" && sel === id) await cargarRequisitos(); avisar("Marco actualizado: " + m.lista.length + " controles. Por revisar: " + norma(id).revisar + "."); },
  "quitar-marco": () => dialogo("Quitar marco", `<p>Se quitará <b>${enc(norma(sel).nombre)}</b> con su texto, su nota y sus avisos.</p><p>Las evaluaciones se conservan: reaparecerán si vuelves a descargarlo.</p>`, '<button data-a="confirmar-quitar" class="principal">Quitar</button>'),
  "confirmar-quitar": async () => { await api("quitar-marco", {id: sel}); $("#dialogo").close(); elegir(null); await refrescar(); },
  arbol: () => { orden = ""; pintarArbol(); }, expandir: () => { plegadas.clear(); orden = ""; pintarArbol(); },
  contraer: () => { E.normas.forEach(n => plegadas.add(n.id)); orden = ""; pintarArbol(); },
  colores: () => dialogo("Colores", '<ul class="leyenda"><li class="c-nuevo">Tiene cambios sin leer</li><li class="c-error">Alguna fuente ha dado error</li><li class="c-revisar">Tiene requisitos evaluados cuyo texto ha cambiado</li><li class="c-vigilada">Vigilada</li><li class="c-inactiva">Sin vigilar</li></ul><p><span class="icono ley"></span>Norma jurídica &nbsp; <span class="icono guia"></span>Guía, estándar u organismo</p>'),
  acerca: () => dialogo("Acerca de LexMon", "<p><b>LexMon</b>, de <i>lex</i> y <i>monitor</i>: como un monitor de procesos, pero para normas.</p><p>Avisa de los cambios en las normas que elijas. Ayuda a detectarlos; no decide si una norma te aplica ni sustituye la revisión jurídica.</p><p>Que no haya avisos no acredita que no haya cambios.</p><p>Basado en datos de la Agencia Estatal Boletín Oficial del Estado y de la Unión Europea. Los marcos de la biblioteca proceden de CISO Assistant, de intuitem. Los textos consolidados son informativos. La escala N, P, L y F es una adaptación de ISO/IEC 33020; usarla no implica conformidad con ella.</p><p>Atajos: flechas para moverse, Espacio para vigilar, Intro para Propiedades, F5 para consultar. En la ficha de un requisito, Ctrl+Intro guarda y pasa al siguiente.</p>"),
  salir: async () => { await api("salir"); cerrado = true; clearTimeout(espera); document.body.innerHTML = '<p class="fin">LexMon se ha cerrado. Ya puedes cerrar esta pestaña.</p>'; },
};

// --- Menús ---
const deNorma = () => { const n = sel && norma(sel), f = n && hijas(sel).length; return [
  [n?.vigilar ? "Dejar de vigilar" : "Vigilar", "vigilar", !n?.fuente, "Espacio"], [n?.vigilar ? "Dejar de vigilar solo esta" : "Vigilar solo esta", "vigilar-una", !n?.fuente || !f], null,
  [n?.marco ? "Abrir en CISO Assistant" : "Abrir fuente oficial", "abrir", !n], ...(n?.marco ? [[n.marco.nueva ? "Actualizar marco (hay otra versión)" : "Actualizar marco", "actualizar-marco"], ["Quitar marco…", "quitar-marco"]] : []), ["Copiar", "copiar", !n], ["Propiedades", "propiedades", !n, "Intro"]]; };
const MENUS = {
  archivo: () => [["Consultar ahora", "consultar", E.ocupado || !E.normas.some(n => n.vigilar), "F5"], null, ["Exportar cambios (CSV)", "exportar:cambios"], ["Exportar normas (CSV)", "exportar:normas"],
    ["Exportar requisitos vigilados (CSV)", "exportar:requisitos"], ["Exportar pendientes (CSV)", "exportar:pendientes"], ["Exportar informe (HTML)", "exportar:html"], ["Exportar todo (JSON)", "exportar:json"], null, ["Salir", "salir"]],
  ver: () => [[(panel === "cambios" ? "✓ " : "") + "Panel de cambios", "cambios"], [(panel === "requisitos" ? "✓ " : "") + "Panel de requisitos", "requisitos"], [(panel === "pendientes" ? "✓ " : "") + "Panel de pendientes", "pendientes"], null,
    [(orden ? "" : "✓ ") + "Árbol", "arbol"], ["Expandir todo", "expandir"], ["Contraer todo", "contraer"], null, ["Columnas…", "columnas"]],
  filtro: () => [["Según mi organización…", "contexto"], [(E.paises.length ? "✓ " : "") + "Por países…", "paises"], [($("#mostrar").value === "sugeridas" ? "✓ " : "") + "Ver solo las sugeridas", "ver-sugeridas", !E.contexto.length], null, ["Quitar filtros", "quitar-filtros", !$("#mostrar").value && !$("#buscar").value && !E.paises.length]],
  norma: () => [...deNorma(), null, ["Biblioteca de marcos…", "biblioteca"], null, ["Vigilar todas las que se ven", "vigilar-vistas"], ["Quitar todas las que se ven", "quitar-vistas"]],
  ayuda: () => [["Colores", "colores"], ["Acerca de LexMon", "acerca"]],
};
let menuAbierto = null;
function abrirMenu(items, x, y, nombre = "contexto") {
  const m = $("#menu"); menuAbierto = nombre;
  m.innerHTML = items.map(i => i ? `<button role="menuitem" data-a="${enc(i[1])}" ${i[2] ? "disabled" : ""}><span>${enc(i[0])}</span><kbd>${enc(i[3] || "")}</kbd></button>` : "<hr>").join("");
  m.hidden = false;
  m.style.left = Math.max(0, Math.min(x, innerWidth - m.offsetWidth - 4)) + "px"; m.style.top = Math.max(0, Math.min(y, innerHeight - m.offsetHeight - 4)) + "px";
  document.querySelectorAll("[data-menu]").forEach(b => b.setAttribute("aria-expanded", b.dataset.menu === nombre));
  m.querySelector("button:not(:disabled)")?.focus({preventScroll: true});
}
function cerrarMenu(foco) {
  if (!menuAbierto) return;
  const b = document.querySelector(`[data-menu="${menuAbierto}"]`); menuAbierto = null; $("#menu").hidden = true;
  document.querySelectorAll("[data-menu]").forEach(x => x.setAttribute("aria-expanded", false));
  if (foco) (b || $("#arriba")).focus();
}
const abrirBarra = b => { const c = b.getBoundingClientRect(); abrirMenu(MENUS[b.dataset.menu](), c.left, c.bottom, b.dataset.menu); };

// --- Eventos ---
document.addEventListener("click", e => {
  const b = e.target.closest("[data-menu]"), a = e.target.closest("[data-a]");
  if (b) { if (menuAbierto === b.dataset.menu) cerrarMenu(true); else abrirBarra(b); return; }
  if (a?.closest("#menu")) cerrarMenu(true); else cerrarMenu();
  if (a && !a.disabled) { const [k, v] = a.dataset.a.split(":"); hacer(async () => ACCIONES[k](v ?? a.dataset.v, a.dataset.v)); }
});
$("#menus").addEventListener("mouseover", e => { const b = e.target.closest("[data-menu]"); if (b && menuAbierto && menuAbierto !== b.dataset.menu && menuAbierto !== "contexto") abrirBarra(b); });
$("#menu").addEventListener("keydown", e => {
  const v = [...$("#menu").querySelectorAll("button:not(:disabled)")], i = v.indexOf(document.activeElement), barra = [...document.querySelectorAll("[data-menu]")], j = barra.findIndex(b => b.dataset.menu === menuAbierto);
  if (e.key === "Escape" || e.key === "Tab") cerrarMenu(true);
  else if (e.key === "ArrowDown" || e.key === "ArrowUp") v[(i + (e.key === "ArrowDown" ? 1 : -1) + v.length) % v.length]?.focus();
  else if ((e.key === "ArrowRight" || e.key === "ArrowLeft") && j >= 0) abrirBarra(barra[(j + (e.key === "ArrowRight" ? 1 : -1) + barra.length) % barra.length]);
  else return;
  e.preventDefault(); e.stopPropagation();
});
$("#cabecera").addEventListener("click", e => {
  const k = e.target.closest("[data-orden]")?.dataset.orden; if (!k) return;
  // Como en Process Explorer: ascendente, descendente y vuelta al árbol.
  const inicial = ["sin_leer", "revisar", "comprobada", "nivel"].includes(k) ? -1 : 1;
  if (orden !== k) { orden = k; sentido = inicial; } else if (sentido === inicial) sentido = -inicial; else orden = "";
  pintarArbol(); hacer(() => recordar({orden, sentido}));
});
$("#cabecera").addEventListener("contextmenu", e => { e.preventDefault(); verColumnas(); });
const plegar = (id, si) => { if (si) plegadas.add(id); else plegadas.delete(id); pintarArbol(); };
$("#normas").addEventListener("click", e => {
  const casilla = e.target.closest("[data-casilla]"), signo = e.target.closest("[data-plegar]"), fila = e.target.closest("[data-id]");
  if (signo) return plegar(signo.dataset.plegar, !plegadas.has(signo.dataset.plegar));
  if (casilla) {
    const id = casilla.dataset.casilla, pos = i => filas.findIndex(f => f.n.id === i);
    let ids = [id];
    if (e.shiftKey && marca && pos(marca) >= 0) { const [a, b] = [pos(marca), pos(id)].sort((x, y) => x - y); ids = filas.slice(a, b + 1).filter(f => !f.contexto).map(f => f.n.id); }
    marca = id; const si = casilla.checked; hacer(() => vigilarRamas(ids, si));
  } else if (fila && fila.dataset.id !== sel) elegir(fila.dataset.id);
});
$("#normas").addEventListener("dblclick", e => { if (e.target.closest("[data-id]") && !e.target.closest("[data-casilla],[data-plegar]")) propiedades(); });
$("#normas").addEventListener("contextmenu", e => { const f = e.target.closest("[data-id]"); if (!f) return; e.preventDefault(); if (f.dataset.id !== sel) elegir(f.dataset.id); abrirMenu(deNorma(), e.clientX, e.clientY); });
$("#arriba").addEventListener("keydown", e => {
  const i = filas.findIndex(f => f.n.id === sel), f = filas[i], ir = j => filas.length && elegir(filas[Math.max(0, Math.min(filas.length - 1, j))].n.id);
  if (e.key === "ArrowDown") ir(i + 1); else if (e.key === "ArrowUp") ir(i < 0 ? 0 : i - 1); else if (e.key === "Home") ir(0); else if (e.key === "End") ir(filas.length - 1);
  else if (e.key === " " && f) { if (f.n.fuente) hacer(ACCIONES.vigilar); } else if (e.key === "Enter" && f) propiedades();
  else if (e.key === "ArrowLeft" && f) { if (f.hijos && f.abierta) plegar(sel, true); else if (f.n.padre) elegir(f.n.padre); }
  else if (e.key === "ArrowRight" && f) { if (f.hijos && !f.abierta) plegar(sel, false); else if (f.hijos) ir(i + 1); }
  else return;
  e.preventDefault();
});
$("#abajo").addEventListener("click", e => {
  const c = e.target.closest("[data-cambio]"), r = e.target.closest("[data-req]"), p = e.target.closest("[data-pendiente]");
  if (e.target.closest("[data-a]")) return;
  if (p) return void hacer(() => abrirPendiente(...JSON.parse(p.dataset.pendiente)));
  if (e.target.matches("select")) return;
  if (e.target.matches("button[data-grado]")) cambiarGrado(e.target); else if (c) verCambio(Number(c.dataset.cambio)); else if (r) verRequisito(r.dataset.req);
});
// Escape pasa por la misma pregunta que Cerrar. «cancel» cubre el gesto de cierre que no llega como tecla.
$("#dialogo").addEventListener("keydown", e => {
  if (e.key === "Escape") { e.preventDefault(); if (!$("#d-salir").hidden) ACCIONES["seguir-editando"](); else ACCIONES.cerrar(); }
  else if (e.key === "Enter" && e.ctrlKey && $("#valor")) { e.preventDefault(); hacer(ACCIONES[$('[data-a="guardar-siguiente"]') ? "guardar-siguiente" : "guardar-requisito"]); }
});
$("#dialogo").addEventListener("cancel", e => { e.preventDefault(); ACCIONES.cerrar(); });
addEventListener("beforeunload", e => { if (sinGuardar()) e.preventDefault(); });
$("#abajo").addEventListener("input", e => {
  if (e.target.id === "pen-buscar") { penFiltro = e.target.value; return pintarListaPendientes(); }
  if (e.target.id === "req-buscar") reqFiltro = e.target.value; else if (e.target.id === "req-ver") reqVer = e.target.value; else return;
  pintarListaRequisitos();
});
$("#dialogo").addEventListener("input", e => {
  if (e.target.id === "bib-buscar") { bibFiltro = e.target.value; pintarBiblioteca(); } else if (e.target.id === "bib-pais") { bibPais = e.target.value; pintarBiblioteca(); }
  else if (e.target.id === "bib-todos") { const si = e.target.checked; document.querySelectorAll("[data-marco]:not(:disabled)").forEach(c => si ? elegidos.add(c.dataset.marco) : elegidos.delete(c.dataset.marco)); pintarBiblioteca(); }
  else if (e.target.dataset.marco) { const a = e.target.dataset.marco; if (e.target.checked) elegidos.add(a); else elegidos.delete(a); pintarBiblioteca(); [...document.querySelectorAll("[data-marco]")].find(c => c.dataset.marco === a)?.focus(); }
  // El Derecho de la Unión alcanza a sus Estados: al marcar uno se propone también.
  else if (e.target.checked && e.target.closest(".paises") && PAISES.find(p => p[0] === e.target.value)[2] === "Unión Europea") $('.paises input[value="UE"]').checked = true;
});
$("#buscar").addEventListener("input", pintarArbol);
$("#mostrar").addEventListener("input", e => { if (e.target.value === "sugeridas" && !E.contexto.length) { e.target.value = ""; verContexto(); } else if (VISTAS.includes(e.target.value)) hacer(() => recordar({ver: e.target.value})); pintarArbol(); });
document.addEventListener("keydown", e => { if (e.key === "F5" && !e.ctrlKey) { e.preventDefault(); if (E && !$("#dialogo").open && !$("#consultar").disabled) hacer(ACCIONES.consultar); } });
const repartir = y => { const m = $("main").getBoundingClientRect(); $("#abajo").style.flex = "0 0 " + Math.max(90, Math.min(m.height - 110, m.bottom - y)) + "px"; };
$("#divisor").addEventListener("pointerdown", e => { e.target.setPointerCapture(e.pointerId); e.preventDefault(); });
$("#divisor").addEventListener("pointermove", e => { if (e.target.hasPointerCapture(e.pointerId)) repartir(e.clientY); });
const recordarAlto = () => hacer(() => recordar({alto: Math.round(100 * $("#abajo").offsetHeight / $("main").offsetHeight)}));
$("#divisor").addEventListener("pointerup", recordarAlto); $("#divisor").addEventListener("keyup", e => { if (["ArrowUp", "ArrowDown"].includes(e.key)) recordarAlto(); });
$("#divisor").addEventListener("keydown", e => { if (["ArrowUp", "ArrowDown"].includes(e.key)) { e.preventDefault(); repartir($("#abajo").getBoundingClientRect().top + (e.key === "ArrowUp" ? -24 : 24)); } });
async function restaurar() {
  pref = await api("preferencias");
  const claves = [...COLUMNAS.map(x => x[0]), "nivel"];
  if (Array.isArray(pref.ocultas)) ocultas = new Set(pref.ocultas.filter(k => k !== "nombre" && claves.includes(k)));
  if (claves.includes(pref.orden) && !ocultas.has(pref.orden)) { orden = pref.orden; sentido = pref.sentido === -1 ? -1 : 1; }
  if (["", "cambios", "requisitos", "pendientes"].includes(pref.panel)) panel = pref.panel;
  if (pref.alto >= 10 && pref.alto <= 90) $("#abajo").style.flex = "0 0 " + pref.alto + "%";
}
hacer(async () => {
  await restaurar(); await refrescar();
  // Si ya vigilas algo, se abre por ahí; si no, por el catálogo completo.
  const vista = pref.ver ?? "vigiladas", hay = {vigiladas: E.normas.some(n => n.vigilar), sugeridas: E.contexto.length}[vista];
  $("#mostrar").value = hay ? vista : ""; pintarArbol(); pintarPanel(); $("#arriba").focus();
  // Al abrir se consulta si hay normas vigiladas sin datos o con error, o si hoy aún no se ha consultado.
  const vigiladas = E.normas.filter(n => n.vigilar);
  if (!E.ocupado && vigiladas.length && (vigiladas.some(n => !n.comprobada || n.errores.length) || !E.consulta || E.consulta.error || new Date(E.consulta.inicio).toDateString() !== new Date().toDateString())) await ACCIONES.consultar();
});
