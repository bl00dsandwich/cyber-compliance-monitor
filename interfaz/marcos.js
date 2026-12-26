"use strict";
// Lector de los marcos de CISO Assistant (YAML). Si encuentra algo que no conoce, falla con la línea: no adivina.
const plano = s => s === "" || s === "~" || s === "null" ? null : s === "true" ? true : s === "false" ? false : s;
function leerYaml(texto, valor = plano) {
  const L = texto.replace(/^\ufeff/, "").replace(/\r\n?/g, "\n").split("\n"), anclas = new Map();
  let i = 0;
  const CLAVE = /^("(?:[^"\\]|\\.)*"|'(?:[^']|'')*'|[^\s"'#&*!|>%@`{}[\],?:-](?:[^:#]|:(?=\S)|(?<=\S)#)*|[?:-](?=\S)(?:[^:#]|:(?=\S)|(?<=\S)#)*):(?=\s|$)/;
  const ESC = {0: "\0", a: "\x07", b: "\b", t: "\t", n: "\n", v: "\v", f: "\f", r: "\r", e: "\x1b", " ": " ", '"': '"', "/": "/", "\\": "\\", N: "\x85", _: "\xa0", L: "\u2028", P: "\u2029"};
  const falla = m => { throw Error(`línea ${i + 1}: ${m}`); };
  const sangria = l => l.length - l.trimStart().length;
  const vacia = l => /^\s*(#.*)?$/.test(l);
  const saltar = () => { while (i < L.length && vacia(L[i])) i++; return i < L.length; };
  const escapes = s => s.replace(/\\(x[\da-fA-F]{2}|u[\da-fA-F]{4}|U[\da-fA-F]{8}|[\s\S])/g, (_, c) =>
    c.length > 1 ? String.fromCodePoint(parseInt(c.slice(1), 16)) : c in ESC ? ESC[c] : falla("escape desconocido \\" + c));
  const simple = s => s[0] === '"' ? escapes(s.slice(1, -1)) : s[0] === "'" ? s.slice(1, -1).replace(/''/g, "'") : s.trim();
  const resto = s => { if (s.trim() && !/^\s+#|^\s*$/.test(s)) falla("texto inesperado: " + s.trim().slice(0, 40)); };

  // Une líneas como manda YAML: un salto es un espacio; una línea vacía, un salto.
  function unir(partes) {
    let r = partes[0], vacias = 0;
    for (const p of partes.slice(1)) if (p === "") vacias++; else { r += vacias ? "\n".repeat(vacias) : " "; r += p; vacias = 0; }
    return r + (vacias ? "\n".repeat(vacias) : "");
  }
  function entreComillas(s) {
    const c = s[0], fin = c === '"' ? /^"((?:[^"\\]|\\[\s\S])*)"/ : /^'((?:[^']|'')*)'/, partes = [s];
    let m, inicio = i;
    // Cada línea se comprueba por separado para no releer el texto entero.
    const abierta = l => { let k = l.primera ? 1 : 0; const t = l.t; for (; k < t.length; k++) { if (c === '"' && t[k] === "\\") k++; else if (t[k] === c) { if (c === "'" && t[k + 1] === c) k++; else return k; } } return -1; };
    let pos = abierta({t: s, primera: true});
    if (pos >= 0) { i++; resto(s.slice(pos + 1)); m = fin.exec(s); return c === '"' ? escapes(m[1]) : m[1].replace(/''/g, "'"); }
    partes[0] = s.slice(1);
    for (;;) {
      if (++i >= L.length) { i = inicio; falla("comillas sin cerrar"); }
      const t = L[i].trimStart(); pos = abierta({t});
      if (pos >= 0) { partes.push(t.slice(0, pos)); i++; resto(t.slice(pos + 1)); break; }
      partes.push(t);
    }
    if (c === "'") return unir(partes.map((p, k) => k < partes.length - 1 ? p.trimEnd() : p === "" ? "\0" : p)).replace("\0", "").replace(/''/g, "'");
    let r = "", vacias = 0, pegar = true;
    partes.forEach((p, k) => {
      const ultima = k === partes.length - 1;
      if (p.trim() === "" && !ultima && k) { vacias++; return; }
      if (k) r += vacias ? "\n".repeat(vacias) : pegar ? "" : " ";
      vacias = 0; pegar = false;
      if (!ultima) { const b = /\\*$/.exec(p)[0].length; if (b % 2) { p = p.slice(0, -1); pegar = true; } else { const q = p.trimEnd(), esc = /\\*$/.exec(q)[0].length % 2; p = esc ? q + p.slice(q.length, q.length + 1) : q; } }
      r += p;
    });
    return escapes(r);
  }
  function bloque(marca, n) {
    const m = /^([|>])(?:([-+])?([1-9])?|([1-9])([-+]))\s*(?:#.*)?$/.exec(marca) || falla("bloque no reconocido");
    const recorte = m[2] || m[5], fijo = m[3] || m[4], lineas = [];
    let base = fijo ? Math.max(n, 0) + Number(fijo) : 0;
    for (i++; i < L.length; i++) {
      const l = L[i];
      if (l.trim() === "" && (!base || l.length <= base)) { lineas.push(""); continue; }
      if (!base) { base = sangria(l); if (base <= n) { base = 0; break; } }
      if (sangria(l) < base) break;
      lineas.push(l.slice(base));
    }
    let cola = 0; while (lineas.length && lineas.at(-1) === "") { lineas.pop(); cola++; }
    let r = "";
    if (m[1] === "|") r = lineas.join("\n");
    else {
      let vacias = 0, previa = null;
      for (const l of lineas) {
        if (l === "") { vacias++; continue; }
        const mas = /^\s/.test(l);
        if (previa === null) r += "\n".repeat(vacias); else r += mas || previa ? "\n".repeat(vacias + 1) : vacias ? "\n".repeat(vacias) : " ";
        r += l; vacias = 0; previa = mas;
      }
    }
    return r + (recorte === "-" ? "" : recorte === "+" ? "\n".repeat(cola + (lineas.length ? 1 : 0)) : lineas.length ? "\n" : "");
  }
  function llaves(s) {
    let k = 0; const blanco = () => { for (;;) { while (/\s/.test(s[k] || "")) k++; if (k >= s.length) { if (++i >= L.length) falla("lista sin cerrar"); s += " " + L[i].trim(); continue; } if (s[k] === "#" && /\s/.test(s[k - 1] || "")) falla("comentario dentro de una lista"); return; } };
    const uno = () => {
      blanco();
      if (s[k] === "[") { k++; const a = []; for (;;) { blanco(); if (s[k] === "]") { k++; return a; } a.push(uno()); blanco(); if (s[k] === ",") k++; else if (s[k] !== "]") falla("lista mal formada"); } }
      if (s[k] === "{") { k++; const o = {}; for (;;) { blanco(); if (s[k] === "}") { k++; return o; } const c = uno(); blanco(); if (s[k] !== ":") falla("objeto mal formado"); k++; o[String(c)] = uno(); blanco(); if (s[k] === ",") k++; else if (s[k] !== "}") falla("objeto mal formado"); } }
      if (s[k] === '"' || s[k] === "'") { const q = s[k]; let j = k + 1; for (;;) { if (j >= s.length) { if (++i >= L.length) falla("comillas sin cerrar"); s += " " + L[i].trim(); continue; } if (q === '"' && s[j] === "\\") j += 2; else if (s[j] === q) { if (q === "'" && s[j + 1] === q) j += 2; else break; } else j++; } const r = simple(s.slice(k, j + 1)); k = j + 1; return r; }
      let j = k; while (j < s.length && !/[,[\]{}]/.test(s[j]) && !(s[j] === ":" && /[\s,[\]{}]|^$/.test(s[j + 1] || ""))) j++;
      const r = s.slice(k, j).trim(); k = j; return valor(r);
    };
    const r = uno(); resto(s.slice(k)); i++; return r;
  }
  // Valor que empieza en la línea actual; n es la sangría de quien lo contiene.
  function escalar(s, n) {
    if (s[0] === "&") { const m = /^&(\S+)\s*(.*)$/.exec(s); let r; if (m[2] === "" || m[2][0] === "#") { i++; r = nodo(n + 1); } else r = escalar(m[2], n); anclas.set(m[1], r); return r; }
    if (s[0] === "*") { const m = /^\*(\S+)\s*(#.*)?$/.exec(s); if (!m || !anclas.has(m[1])) falla("referencia desconocida"); i++; return anclas.get(m[1]); }
    if (s[0] === "|" || s[0] === ">") return bloque(s, n);
    if (s[0] === '"' || s[0] === "'") return entreComillas(s);
    if (s[0] === "[" || s[0] === "{") return llaves(s);
    if (/^[!%@`]/.test(s)) falla("sintaxis no admitida: " + s.slice(0, 20));
    const partes = []; let l = s;
    for (;;) {
      const c = /(^|\s)#/.exec(l); partes.push((c ? l.slice(0, c.index) : l).trim()); i++;
      if (c || i >= L.length) break;
      let j = i; while (j < L.length && L[j].trim() === "") j++;
      if (j >= L.length || sangria(L[j]) <= n || /^\s*#/.test(L[j]) || (n < 0 && /^(---|\.\.\.)/.test(L[j]))) break;
      while (i < j) { partes.push(""); i++; }
      l = L[i];
    }
    const r = unir(partes); return partes.length > 1 ? r : valor(r);
  }
  function nodo(min) {
    if (!saltar()) return null;
    const n = sangria(L[i]), s = L[i].slice(n);
    if (n < min) return null;
    if (/\t/.test(L[i].slice(0, n))) falla("tabulador en la sangría");
    if (/^-(\s|$)/.test(s)) return lista(n);
    if (/^\?\s/.test(s) || CLAVE.test(s)) return objeto(n);
    return escalar(s.trimEnd(), min - 1);
  }
  function lista(n) {
    const a = [];
    while (saltar() && sangria(L[i]) === n && /^-(\s|$)/.test(L[i].slice(n))) {
      const r = L[i].slice(n + 1);
      if (vacia(r)) { i++; a.push(nodo(n + 1)); } else {
        const t = r.trimStart();
        if (/^[-?]\s/.test(t) || CLAVE.test(t)) { L[i] = " ".repeat(n + 1) + r; a.push(nodo(n + 1)); } else a.push(escalar(t.trimEnd(), n));
      }
    }
    if (saltar() && sangria(L[i]) > n) falla("sangría inesperada");
    return a;
  }
  function objeto(n) {
    const o = {};
    while (saltar() && sangria(L[i]) === n && !/^-(\s|$)/.test(L[i].slice(n)) && !/^(---|\.\.\.)\s*$/.test(L[i])) {
      let s = L[i].slice(n), clave, r;
      if (/^\?\s/.test(s)) {
        L[i] = " ".repeat(n + 1) + s.slice(1); clave = String(nodo(n + 1));
        if (!saltar() || sangria(L[i]) !== n || !/^:(\s|$)/.test(L[i].slice(n))) falla("falta el valor de una clave");
        r = L[i].slice(n + 1);
        if (!vacia(r) && (/^\s*[-?]\s/.test(r) || CLAVE.test(r.trimStart()))) { L[i] = " ".repeat(n + 1) + r; o[clave] = nodo(n + 1); continue; }
      } else { const m = CLAVE.exec(s); if (!m) falla("se esperaba una clave: " + s.slice(0, 40)); clave = simple(m[1]); r = s.slice(m[0].length); }
      if (Object.hasOwn(o, clave)) falla("clave repetida: " + clave.slice(0, 40));
      if (vacia(r)) {
        i++;
        if (!saltar()) o[clave] = valor("");
        else { const k = sangria(L[i]); o[clave] = k > n ? nodo(n + 1) : k === n && /^-(\s|$)/.test(L[i].slice(n)) ? lista(n) : valor(""); }
      } else o[clave] = escalar(r.trim(), n);
    }
    if (saltar() && sangria(L[i]) > n) falla("sangría inesperada");
    return o;
  }
  if (saltar() && /^---\s*$/.test(L[i])) i++;
  const r = nodo(0);
  if (saltar() && !/^\.\.\.\s*$/.test(L[i])) falla("contenido sin leer");
  return r;
}

// Convierte una biblioteca en requisitos evaluables. Usa la traducción al español si el marco la trae.
function leerMarco(texto) {
  const d = leerYaml(texto), marcos = [d?.objects?.framework, d?.objects?.frameworks].flat().filter(Boolean), lista = [], vistos = new Set();
  const cadena = x => x === null || x === undefined ? "" : String(x).trim();
  const es = (n, campo) => cadena(n.translations?.es?.[campo]) || cadena(n[campo]);
  for (const m of marcos) {
    const nodos = m.requirement_nodes || [], porUrn = new Map(nodos.map(n => [n.urn, n]));
    for (const n of nodos) {
      if (n.assessable !== true) continue;
      const req = cadena(n.urn).split(":req_node:").pop() || falta(), ref = cadena(n.ref_id), texto = es(n, "description"), nota = es(n, "annotation");
      const inicio = texto.split("\n")[0], padre = porUrn.get(n.parent_urn), nombre = es(n, "name") || (inicio.length > 140 ? inicio.slice(0, 139).trimEnd() + "…" : inicio) || (padre ? es(padre, "name") : "");
      if (vistos.has(req)) throw Error("requisito repetido: " + req);
      vistos.add(req);
      lista.push({req, titulo: [ref, nombre].filter(Boolean).join(" · ").slice(0, 200) || req, texto: [texto || nombre || ref || req, nota && "Orientación: " + nota].filter(Boolean).join("\n\n")});
    }
  }
  if (!lista.length) throw Error("no contiene requisitos evaluables");
  return {nombre: es(d, "name"), referencia: cadena(d.ref_id), version: cadena(d.version), proveedor: cadena(d.provider), derechos: cadena(d.copyright), idioma: marcos.some(m => (m.requirement_nodes || []).some(n => n.translations?.es)) ? "es" : cadena(d.locale), lista};
  function falta() { throw Error("requisito sin identificador"); }
}

// Convierte una tabla de equivalencias en [requisito de A, requisito de B, relación]. origen es el marco A.
// Relación, vista desde A: "=" equivale, "<" está incluido en B, ">" abarca B, "~" coincide en parte.
function leerEquivalencias(texto, origen) {
  const d = leerYaml(texto), tablas = [d?.objects?.requirement_mapping_set, d?.objects?.requirement_mapping_sets].flat().filter(Boolean), pares = new Map();
  const SIGNO = {equal: "=", subset: "<", superset: ">", intersect: "~"}, VUELTA = {"=": "=", "<": ">", ">": "<", "~": "~"};
  const marco = u => String(u).split(":framework:").pop(), id = u => { const r = String(u ?? "").split(":req_node:"); if (r.length !== 2 || !r[1]) throw Error("requisito sin identificador"); return r[1]; };
  for (const t of tablas) {
    const directa = marco(t.source_framework_urn) === origen;
    if (!directa && marco(t.target_framework_urn) !== origen) throw Error("la tabla no corresponde a este marco");
    for (const m of t.requirement_mappings || []) {
      const s = Object.hasOwn(SIGNO, m.relationship) ? SIGNO[m.relationship] : null; if (!s) throw Error("relación desconocida: " + m.relationship);
      const x = id(m.source_requirement_urn), y = id(m.target_requirement_urn), [a, b, r] = directa ? [x, y, s] : [y, x, VUELTA[s]], k = a + "\n" + b;
      pares.set(k, [a, b, pares.has(k) && pares.get(k)[2] !== r ? "~" : r]);  // Si la tabla se contradice, solo se afirma lo mínimo.
    }
  }
  if (!pares.size) throw Error("la tabla está vacía");
  return [...pares.values()];
}
