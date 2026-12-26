"""Selección de normas, comparación con la consulta anterior e historial de cambios."""
import difflib
import hashlib
import json
import re
import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.error import HTTPError

import catalogo
import fuentes as f
import requisitos

MAX_BLOQUES = 100
VALORES = ("", "NA", "N", "P", "L", "F")  # Sin evaluar, no aplica y grados de implantación.
DIAS_INICIALES, DIAS_MAXIMOS = 3, 30
NOTICIAS_PREVIAS = 10
SIN_PLAN = dict(accion="", responsable="", limite="", hecha=False)
INVERSA = {"=": "=", "<": ">", ">": "<", "~": "~"}  # Equivale, incluido en, abarca a y coincide en parte.


def sello():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def dump(x):
    return json.dumps(x, ensure_ascii=False)


def huella(x):
    return hashlib.sha256(x.encode()).hexdigest()


def tipo_boe(texto):
    t = f.plano(texto)
    for patron, tipo in ((r"\bderoga", "Derogación"), (r"\bcorrige|\bcorreccion|\brectifica", "Corrección de errores"),
                         (r"\bmodifica|\banade|\bsustituye|\bsuprime|\banula|\bprorroga", "Modificación")):
        if re.search(patron, t):
            return tipo
    return "Norma relacionada"


def comparar(antes, ahora):
    """Diferencias por artículo o bloque entre dos textos consolidados."""
    cambios = []
    for id_ in [*ahora, *(k for k in antes if k not in ahora)]:
        a, b = antes.get(id_), ahora.get(id_)
        if a and b and a["texto"] == b["texto"]:
            continue
        x, y = (a["texto"].splitlines() if a else []), (b["texto"].splitlines() if b else [])
        for op, i, j, k, l in difflib.SequenceMatcher(None, x, y, autojunk=False).get_opcodes():
            if op != "equal":
                cambios.append(dict(apartado=(b or a)["titulo"], vigencia=b["vigencia"] if b else "",
                                    tipo={"insert": "Añadido", "delete": "Eliminado", "replace": "Sustituido"}[op],
                                    antes="\n".join(x[i:j]), despues="\n".join(y[k:l])))
    return dict(total=len(cambios), cambios=cambios[:MAX_BLOQUES])


def cambio(norma, ref, tipo, titulo, url, fecha=None, detalle="", peso=2, diferencias=None):
    """peso 2: afecta a la norma según la fuente; peso 1: solo coincide el tema o la mención."""
    return dict(norma=norma, ref=ref, tipo=tipo, titulo=titulo, url=url, fecha=fecha, detalle=detalle, peso=peso, diferencias=diferencias)


def anterior(c):
    """Publicación que ya existía al empezar a vigilar: se muestra como contexto, leída y sin contarla como nueva."""
    return dict(c, previo=True)


def desde_previos():
    return date(date.today().year - 1, 1, 1).isoformat()


class Motor:
    def __init__(self, base, get=f.descargar):
        self.ruta = Path(base) / "lexmon.db"
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        self.get = get
        self.cerrojo = threading.Lock()
        self.ocupado = False
        self.hilo = None
        with self.db() as db:
            db.execute("CREATE TABLE IF NOT EXISTS normas(id TEXT PRIMARY KEY, vigilar INTEGER NOT NULL DEFAULT 0, nota TEXT NOT NULL DEFAULT '')")
            db.execute("CREATE TABLE IF NOT EXISTS estado(clave TEXT PRIMARY KEY, valor TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS cambios(id INTEGER PRIMARY KEY, norma TEXT NOT NULL, ref TEXT NOT NULL, visto TEXT NOT NULL,"
                       " leido INTEGER NOT NULL DEFAULT 0, peso INTEGER NOT NULL, contenido TEXT NOT NULL, UNIQUE(norma, ref))")
            # Cada evaluación es una fila nueva: la última es la vigente y las demás, el historial.
            db.execute("CREATE TABLE IF NOT EXISTS evaluaciones(id INTEGER PRIMARY KEY, norma TEXT NOT NULL, req TEXT NOT NULL, titulo TEXT NOT NULL,"
                       " texto TEXT NOT NULL, valor TEXT NOT NULL, nota TEXT NOT NULL, fecha TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS marcos(archivo TEXT PRIMARY KEY, huella TEXT NOT NULL, fecha TEXT NOT NULL,"
                       " ficha TEXT NOT NULL, lista TEXT NOT NULL)")
            db.execute("CREATE INDEX IF NOT EXISTS por_requisito ON evaluaciones(norma, req)")
            db.execute("CREATE TABLE IF NOT EXISTS planes(norma TEXT NOT NULL, req TEXT NOT NULL, accion TEXT NOT NULL, responsable TEXT NOT NULL,"
                       " limite TEXT NOT NULL, hecha INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(norma, req))")
            db.execute("CREATE TABLE IF NOT EXISTS equivalencias(archivo TEXT PRIMARY KEY, a TEXT NOT NULL, b TEXT NOT NULL, fecha TEXT NOT NULL, pares TEXT NOT NULL)")
        self._contar_pendientes()

    @contextmanager
    def db(self):
        with closing(sqlite3.connect(self.ruta, timeout=15)) as db:
            with db:
                yield db

    def leer(self, clave):
        with self.db() as db:
            r = db.execute("SELECT valor FROM estado WHERE clave=?", (clave,)).fetchone()
        return json.loads(r[0]) if r else None

    def marcos(self):
        """Marcos descargados, sin sus requisitos: {id: datos}."""
        with self.db() as db:
            return {"M-" + r[0]: dict(json.loads(r[3]), archivo=r[0], huella=r[1], fecha=r[2])
                    for r in db.execute("SELECT archivo,huella,fecha,ficha FROM marcos ORDER BY archivo")}

    def normas(self):
        """Catálogo más los marcos descargados: {id: norma}."""
        return {**catalogo.POR_ID, **{i: catalogo.marco(x["archivo"], x) for i, x in self.marcos().items()}}

    # --- Operaciones de la interfaz ---

    def marcar(self, ids, vigilar):
        normas = self.normas()
        for i in ids:
            if i not in normas:
                raise ValueError("Norma desconocida.")
            if vigilar and not normas[i]["fuente"]:
                raise ValueError(normas[i]["referencia"] + " no se puede vigilar automáticamente.")
        with self.db() as db:
            db.executemany("INSERT INTO normas(id,vigilar) VALUES(?,?) ON CONFLICT(id) DO UPDATE SET vigilar=excluded.vigilar",
                           [(i, int(bool(vigilar))) for i in ids])

    def anotar(self, id_, nota):
        if id_ not in self.normas() or not isinstance(nota, str) or len(nota) > 2000:
            raise ValueError("Nota no válida: máximo 2000 caracteres.")
        with self.db() as db:
            db.execute("INSERT INTO normas(id,nota) VALUES(?,?) ON CONFLICT(id) DO UPDATE SET nota=excluded.nota", (id_, nota.strip()))

    def contextualizar(self, respuestas):
        """Guarda las respuestas del filtro. Una lista vacía las borra."""
        if not isinstance(respuestas, list) or len(respuestas) > 50 or not all(isinstance(x, str) and re.fullmatch(r"[a-z0-9]{1,20}", x) for x in respuestas):
            raise ValueError("Respuestas no válidas.")
        with self.db() as db:
            self._guardar_estado(db, {"contexto": respuestas})

    def elegir_paises(self, paises):
        """Guarda los países del filtro. Una lista vacía muestra todos."""
        if not isinstance(paises, list) or len(paises) > 80 or not all(isinstance(x, str) and re.fullmatch(r"[A-Z]{2,3}", x) for x in paises):
            raise ValueError("Países no válidos.")
        with self.db() as db:
            self._guardar_estado(db, {"paises": paises})

    def preferencias(self, valor=None):
        """Aspecto de la ventana: panel, orden y columnas. Se guarda aquí porque el puerto cambia en cada arranque."""
        if valor is not None:
            if not isinstance(valor, dict) or len(dump(valor)) > 2000:
                raise ValueError("Preferencias no válidas.")
            with self.db() as db:
                self._guardar_estado(db, {"ventana": valor})
        return self.leer("ventana") or {}

    def descargar_marco(self, archivo):
        try:
            texto, sha = f.marco_texto(archivo, self.get)
        except Exception as e:
            raise ValueError("No se ha podido descargar: " + f.motivo(e)) from e
        return dict(texto=texto, huella=sha)

    def guardar_marco(self, archivo, sha, marco):
        """Guarda un marco ya interpretado y empieza a vigilarlo. Si existía, lo sustituye y conserva las evaluaciones."""
        ficha, lista = {k: marco[k] for k in ("nombre", "referencia", "version", "proveedor", "derechos", "idioma", "pais")}, marco["lista"]
        if (not f.ID_MARCO.fullmatch(archivo) or not re.fullmatch(r"[0-9a-f]{40}", sha) or not all(isinstance(v, str) for v in ficha.values())
                or not ficha["nombre"] or not re.fullmatch(r"[A-Z]{2,3}", ficha["pais"]) or not isinstance(lista, list) or not 0 < len(lista) <= 10000):
            raise ValueError("Marco no válido.")
        lista = [{k: r[k] for k in ("req", "titulo", "texto")} for r in lista]
        if not all(isinstance(v, str) and v for r in lista for v in r.values()) or len({r["req"] for r in lista}) != len(lista):
            raise ValueError("Marco no válido: hay requisitos vacíos o repetidos.")
        id_ = "M-" + archivo
        with self.db() as db:
            # Con otra versión del marco, sus tablas pueden haber cambiado: se vuelven a pedir.
            db.execute("DELETE FROM equivalencias WHERE (a=? OR b=?) AND NOT EXISTS (SELECT 1 FROM marcos WHERE archivo=? AND huella=?)", (archivo, archivo, archivo, sha))
            db.execute("INSERT OR REPLACE INTO marcos(archivo,huella,fecha,ficha,lista) VALUES(?,?,?,?,?)", (archivo, sha, sello(), dump(ficha), dump(lista)))
            db.execute("INSERT INTO normas(id,vigilar) VALUES(?,1) ON CONFLICT(id) DO NOTHING", (id_,))
            self._guardar_estado(db, {"marco:" + id_: sha, "norma:" + id_: dict(comprobada=sello(), errores=[])})
        self._contar_revisiones(id_)

    def quitar_marco(self, id_):
        """Quita el marco y sus avisos. Las evaluaciones se conservan por si se vuelve a descargar."""
        if id_ not in self.marcos():
            raise ValueError("Marco desconocido.")
        with self.db() as db:
            db.execute("DELETE FROM marcos WHERE archivo=?", (id_[2:],))
            db.execute("DELETE FROM equivalencias WHERE a=? OR b=?", (id_[2:], id_[2:]))
            db.execute("DELETE FROM normas WHERE id=?", (id_,))
            db.execute("DELETE FROM cambios WHERE norma=?", (id_,))
            db.executemany("DELETE FROM estado WHERE clave=?", [(k + id_,) for k in ("marco:", "norma:", "revisar:", "evaluados:")])

    def guardar_equivalencias(self, archivo, a, b, pares):
        """Guarda una tabla ya interpretada: [requisito de a, requisito de b, relación vista desde a]."""
        propios = {x["archivo"] for x in self.marcos().values()}
        if not f.ID_MARCO.fullmatch(archivo) or a == b or not {a, b} <= propios or not isinstance(pares, list) or not 0 < len(pares) <= 50000:
            raise ValueError("Tabla de equivalencias no válida.")
        if not all(isinstance(p, list) and len(p) == 3 and all(isinstance(v, str) and v for v in p) and p[2] in INVERSA for p in pares):
            raise ValueError("Tabla de equivalencias no válida.")
        with self.db() as db:
            db.execute("INSERT OR REPLACE INTO equivalencias VALUES(?,?,?,?,?)", (archivo, a, b, sello(), dump(pares)))

    def similares(self, id_, req):
        """Requisitos de otros marcos descargados que una tabla publicada relaciona con este. No encadena tablas."""
        marcos = self.marcos()
        if id_ not in marcos:
            raise ValueError("Marco desconocido.")
        with self.db() as db:
            tablas = db.execute("SELECT archivo,a,b,pares FROM equivalencias WHERE a=? OR b=? ORDER BY archivo", (id_[2:], id_[2:])).fetchall()
        halladas = {}
        for _, a, b, pares in tablas:
            directa = a == id_[2:]
            otro = "M-" + (b if directa else a)
            if otro not in marcos:
                continue
            for x, y, relacion in json.loads(pares):
                if (x if directa else y) == req:
                    suyo, relacion = (y, relacion) if directa else (x, INVERSA[relacion])
                    grupo = halladas.setdefault(otro, {})
                    grupo[suyo] = relacion if grupo.get(suyo, relacion) == relacion else "~"
        salida = []
        for otro, grupo in halladas.items():
            lista = [dict({k: r[k] for k in ("req", "titulo", "valor", "revisar")}, relacion=grupo[r["req"]])
                     for r in self.requisitos(otro)["lista"] if r["req"] in grupo and r["localizado"]]
            if lista:
                salida.append(dict(norma=otro, nombre=marcos[otro]["nombre"], lista=sorted(lista, key=lambda r: "=<>~".index(r["relacion"]))))
        return dict(tablas=[t[0] for t in tablas], marcos=sorted(salida, key=lambda x: x["nombre"]))

    def marcar_leidos(self, ids, leido):
        with self.db() as db:
            db.executemany("UPDATE cambios SET leido=? WHERE id=?", [(int(bool(leido)), int(i)) for i in ids])

    def vigiladas(self):
        with self.db() as db:
            ids = {r[0] for r in db.execute("SELECT id FROM normas WHERE vigilar=1")}
        return [n for n in self.normas().values() if n["id"] in ids and n["fuente"]]

    def estado(self):
        marcos = self.marcos()
        with self.db() as db:
            vistos = {r[0][6:]: json.loads(r[1]) for r in db.execute("SELECT clave,valor FROM estado WHERE clave LIKE 'marco:%'")}
            propias = {r[0]: r[1:] for r in db.execute("SELECT id,vigilar,nota FROM normas")}
            controles = {r[0][6:]: json.loads(r[1]) for r in db.execute("SELECT clave,valor FROM estado WHERE clave LIKE 'norma:%'")}
            consulta = db.execute("SELECT valor FROM estado WHERE clave='consulta'").fetchone()
            revisar = {r[0][8:]: json.loads(r[1]) for r in db.execute("SELECT clave,valor FROM estado WHERE clave LIKE 'revisar:%'")}
            evaluados = {r[0][10:]: json.loads(r[1]) for r in db.execute("SELECT clave,valor FROM estado WHERE clave LIKE 'evaluados:%'")}
            cambios = [dict(json.loads(r[4]), id=r[0], norma=r[1], visto=r[2], leido=bool(r[3]))
                       for r in db.execute("SELECT id,norma,visto,leido,contenido FROM cambios ORDER BY visto DESC, id DESC")]
        sin_leer = {}
        for c in cambios:
            if not c["leido"]:
                sin_leer[c["norma"]] = sin_leer.get(c["norma"], 0) + 1
        normas = []
        for n in [*catalogo.NORMAS, *(catalogo.marco(x["archivo"], x) for x in marcos.values())]:
            vigilar, nota = propias.get(n["id"], (0, ""))
            control = controles.get(n["id"], {})
            if not n["fuente"]:
                situacion = "No vigilada"
            elif not vigilar:
                situacion = ""
            elif not control:
                situacion = "Pendiente de consultar"
            else:
                situacion = "Error" if control["errores"] else "Comprobada"
            normas.append(dict({k: n[k] for k in ("id", "nombre", "referencia", "oficial", "area", "ambito", "apartado", "url", "padre", "relacion", "pais")},
                               fuente=f.NOMBRES.get(n["fuente"], ""), vigilar=bool(vigilar), nota=nota, situacion=situacion,
                               comprobada=control.get("comprobada"), errores=control.get("errores", []) if vigilar else [],
                               sin_leer=sin_leer.get(n["id"], 0), revisar=revisar.get(n["id"], 0),
                               **dict(zip(("evaluados", "requisitos"), evaluados.get(n["id"], (0, 0))))))
            if n["id"] in marcos:
                x = marcos[n["id"]]
                normas[-1]["marco"] = dict({k: x[k] for k in ("archivo", "version", "proveedor", "derechos", "idioma", "fecha")},
                                           nueva=vistos.get(n["id"], x["huella"]) != x["huella"])
        return dict(ocupado=self.ocupado, consulta=json.loads(consulta[0]) if consulta else None, contexto=self.leer("contexto") or [],
                    paises=self.leer("paises") or [], normas=normas, cambios=cambios, pendientes=self.pendientes())

    # --- Requisitos ---

    def pendientes(self):
        """Acciones sin terminar de todas las normas: primero las que vencen antes y al final las que no tienen fecha."""
        normas = self.normas()
        with self.db() as db:
            filas = db.execute("SELECT p.norma,p.req,e.titulo,e.valor,p.accion,p.responsable,p.limite FROM planes p JOIN evaluaciones e"
                               " ON e.id=(SELECT MAX(id) FROM evaluaciones WHERE norma=p.norma AND req=p.req)"
                               " WHERE p.hecha=0 ORDER BY p.limite='', p.limite, p.norma, p.req").fetchall()
        return [dict(zip(("norma", "req", "titulo", "valor", "accion", "responsable", "limite"), r)) for r in filas if r[0] in normas]

    @staticmethod
    def _plan(plan):
        """Comprueba el plan recibido. Devuelve None si está vacío."""
        accion, responsable, limite, hecha = (plan[k] for k in ("accion", "responsable", "limite", "hecha"))
        if not all(isinstance(x, str) for x in (accion, responsable, limite)) or not isinstance(hecha, bool) or len(accion) > 1000 or len(responsable) > 200:
            raise ValueError("Plan no válido: la acción admite 1000 caracteres y el responsable, 200.")
        if limite:
            try:
                if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", limite):
                    raise ValueError
                date.fromisoformat(limite)
            except ValueError:
                raise ValueError("La fecha límite no es válida.") from None
        accion, responsable = accion.strip(), responsable.strip()
        return (accion, responsable, limite, int(hecha)) if accion or responsable or limite else None

    def requisitos(self, id_):
        """Requisitos de una norma con su evaluación. Marca los que han cambiado desde que se evaluaron."""
        n = self.normas().get(id_)
        if not n:
            raise ValueError("Norma desconocida.")
        lista, aviso = [], ""
        if n["fuente"] == "BOE":
            bloques = self.leer("texto:" + n["oficial"])
            if bloques:
                lista, aviso = requisitos.de_boe(id_, bloques)
            else:
                aviso = "Todavía no se ha descargado el texto."
        elif n["fuente"] == "CISO":
            with self.db() as db:
                lista = [dict(r, vigencia="") for r in json.loads(db.execute("SELECT lista FROM marcos WHERE archivo=?", (id_[2:],)).fetchone()[0])]
            aviso = "Texto de CISO Assistant, no oficial. Compruébalo en la fuente original."
        elif id_ == "RGPD":
            lista, aviso = requisitos.rgpd(), "Solo cubre los artículos 33 y 34. " + requisitos.BORRADOR
        else:
            aviso = "No hay requisitos disponibles para esta norma."
        with self.db() as db:
            evaluados = {r[0]: r[1:] for r in db.execute("SELECT req,titulo,texto,valor,nota,fecha FROM evaluaciones WHERE norma=? ORDER BY id", (id_,))}
            planes = {r[0]: dict(zip(SIN_PLAN, (*r[1:4], bool(r[4])))) for r in db.execute("SELECT req,accion,responsable,limite,hecha FROM planes WHERE norma=?", (id_,))}
        evaluados = {k: v for k, v in evaluados.items() if v[2] or v[3] or k in planes}
        for r in lista:
            titulo, texto, valor, nota, fecha = evaluados.pop(r["req"], ("", r["texto"], "", "", None))
            cambiado = texto != r["texto"]
            r.update(valor=valor, nota=nota, fecha=fecha, revisar=cambiado, localizado=True, huella=huella(r["texto"]),
                     diferencias=comparar({"": dict(r, texto=texto)}, {"": r}) if cambiado else None)
        # Si no se localiza, la evaluación se conserva. Sin texto descargado no se puede afirmar nada.
        if lista:
            for req, (titulo, texto, valor, nota, fecha) in evaluados.items():
                lista.append(dict(req=req, titulo=titulo, texto=texto, vigencia="", valor=valor, nota=nota, fecha=fecha, revisar=True,
                                  localizado=False, huella=huella(texto), diferencias=None))
        for r in lista:
            r["plan"] = planes.get(r["req"], SIN_PLAN)
        return dict(norma=id_, aviso=aviso, lista=lista)

    def descargar_requisitos(self, id_):
        """Descarga el texto de una norma del BOE sin necesidad de vigilarla. Será la referencia de la primera comparación."""
        n = catalogo.POR_ID.get(id_)
        if not n or n["fuente"] != "BOE":
            raise ValueError("Esta norma no tiene un texto que descargar.")
        try:
            texto = f.boe_texto(n["oficial"], self.get)
        except Exception as e:
            raise ValueError("No se ha podido descargar: " + f.motivo(e)) from e
        with self.db() as db:
            db.execute("INSERT OR IGNORE INTO estado VALUES(?,?)", ("texto:" + n["oficial"], dump(texto)))
        self._contar_revisiones(id_)

    def evaluar(self, id_, req, valor, nota, version, plan=None):
        """Guarda la evaluación y, si se indica, el plan de acción. Sin plan, conserva el que hubiera."""
        datos = self._plan(plan) if plan is not None else None
        if valor not in VALORES or not isinstance(nota, str) or len(nota) > 4000:
            raise ValueError("Evaluación no válida: la nota admite 4000 caracteres.")
        r = next((r for r in self.requisitos(id_)["lista"] if r["req"] == req), None)
        if not r or r["huella"] != version:
            raise ValueError("El requisito ha cambiado mientras lo evaluabas. Vuelve a abrirlo.")
        with self.db() as db:
            db.execute("INSERT INTO evaluaciones(norma,req,titulo,texto,valor,nota,fecha) VALUES(?,?,?,?,?,?,?)",
                       (id_, req, r["titulo"], r["texto"], valor, nota.strip(), sello()))
            if datos:
                db.execute("INSERT OR REPLACE INTO planes(norma,req,accion,responsable,limite,hecha) VALUES(?,?,?,?,?,?)", (id_, req, *datos))
            elif plan is not None:
                db.execute("DELETE FROM planes WHERE norma=? AND req=?", (id_, req))
        self._contar_revisiones(id_)

    def _contar_revisiones(self, id_):
        if id_ not in self.normas():
            return  # Un marco quitado durante la consulta.
        lista = self.requisitos(id_)["lista"]
        with self.db() as db:
            self._guardar_estado(db, {"revisar:" + id_: sum(r["revisar"] for r in lista), "evaluados:" + id_: [sum(bool(r["valor"]) for r in lista), len(lista)]})

    def _contar_pendientes(self):
        """Cuenta lo ya evaluado en datos guardados por una versión anterior."""
        with self.db() as db:
            claves = {r[0] for r in db.execute("SELECT clave FROM estado WHERE clave LIKE 'texto:%' OR clave LIKE 'evaluados:%'")}
            con_datos = {r[0] for r in db.execute("SELECT DISTINCT norma FROM evaluaciones")}
        for n in self.normas().values():
            if "evaluados:" + n["id"] not in claves and (n["fuente"] == "CISO" or n["id"] in con_datos or "texto:" + n["oficial"] in claves):
                self._contar_revisiones(n["id"])

    def listar_requisitos(self, ids=None, solo_evaluados=False):
        """Filas para exportar. Sin ids, las normas vigiladas; solo_evaluados incluye también las que ya no se vigilan."""
        if solo_evaluados:
            with self.db() as db:
                ids = [r[0] for r in db.execute("SELECT DISTINCT norma FROM evaluaciones ORDER BY norma")]
        elif ids is None:
            ids = [n["id"] for n in self.vigiladas()]
        normas = self.normas()
        return [dict(r, norma=i, referencia=normas[i]["referencia"]) for i in ids if i in normas
                for r in self.requisitos(i)["lista"] if not solo_evaluados or r["valor"] or r["nota"] or r["plan"] != SIN_PLAN]

    # --- Consulta de fuentes ---

    def iniciar_consulta(self):
        with self.cerrojo:
            if self.ocupado:
                return None
            if not self.vigiladas():
                raise ValueError("Marca al menos una norma para vigilarla.")
            self.ocupado = True
        self.hilo = threading.Thread(target=self._ejecutar)
        self.hilo.start()
        return self.hilo

    def esperar(self):
        if self.ocupado:
            print("Terminando la consulta en curso…", flush=True)
        if self.hilo:
            self.hilo.join()

    def _ejecutar(self):
        res = dict(inicio=sello(), fin=None, nuevos=0, fuentes={})
        hechas = set()
        try:
            while True:
                with self.cerrojo:
                    # Incluye las normas marcadas mientras la consulta estaba en marcha.
                    pendientes = [n for n in self.vigiladas() if n["id"] not in hechas]
                    if not pendientes:
                        res["fin"] = sello()
                        with self.db() as db:
                            self._guardar_estado(db, {"consulta": res})
                        return
                hechas |= {n["id"] for n in pendientes}
                self._ronda(pendientes, res)
        except Exception as e:
            res.update(fin=sello(), error="Consulta interrumpida: " + type(e).__name__ + " · " + str(e)[:200])
            with self.db() as db:
                self._guardar_estado(db, {"consulta": res})
        finally:
            self.ocupado = False

    @staticmethod
    def _guardar_estado(db, valores):
        db.executemany("INSERT OR REPLACE INTO estado VALUES(?,?)", [(k, dump(v)) for k, v in valores.items()])

    def _ronda(self, normas, res):
        grupos = {}
        for n in normas:
            grupos.setdefault(n["fuente"], []).append(n)
        # Cada fuente es un servidor distinto: se consultan a la vez sin cargar a ninguno.
        with ThreadPoolExecutor(max_workers=8) as pool:
            tareas = {k: pool.submit(self._fuente, k, ns) for k, ns in grupos.items()}
        for k, tarea in tareas.items():
            ns = grupos[k]
            try:
                cambios, estados, errores, avisos = tarea.result()
            except Exception as e:
                cambios, estados, avisos = [], {}, []
                errores = {n["id"]: [f.motivo(e)] for n in ns}
            ahora = sello()
            for n in ns:
                previo = self.leer("norma:" + n["id"]) or {}
                fallos = errores.get(n["id"], [])
                estados["norma:" + n["id"]] = dict(comprobada=previo.get("comprobada") if fallos else ahora, errores=fallos)
            # La referencia y sus avisos se guardan juntos: no se puede perder un cambio a medias.
            with self.db() as db:
                # Los avisos nuevos van primero: una publicación anterior nunca los sustituye.
                res["nuevos"] += sum(self._registrar(db, c, ahora) for c in sorted(cambios, key=lambda c: "previo" in c))
                self._guardar_estado(db, estados)
            for n in ns:
                self._contar_revisiones(n["id"])
            previa = res["fuentes"].get(f.NOMBRES[k], dict(normas=0, con_error=0, avisos=[]))
            res["fuentes"][f.NOMBRES[k]] = dict(normas=previa["normas"] + len(ns),
                                                con_error=previa["con_error"] + sum(bool(errores.get(n["id"])) for n in ns),
                                                avisos=list(dict.fromkeys(previa["avisos"] + avisos)))

    @staticmethod
    def _registrar(db, c, ahora):
        if "previo" in c:
            db.execute("INSERT OR IGNORE INTO cambios(norma,ref,visto,leido,peso,contenido) VALUES(?,?,?,1,?,?)",
                       (c["norma"], c["ref"], ahora, c["peso"], dump({k: v for k, v in c.items() if k != "norma"})))
            return 0
        previo = db.execute("SELECT peso FROM cambios WHERE norma=? AND ref=?", (c["norma"], c["ref"])).fetchone()
        if previo and previo[0] >= c["peso"]:
            return 0
        contenido = dump({k: v for k, v in c.items() if k != "norma"})
        db.execute("INSERT INTO cambios(norma,ref,visto,peso,contenido) VALUES(?,?,?,?,?) ON CONFLICT(norma,ref) DO UPDATE SET"
                   " visto=excluded.visto, peso=excluded.peso, contenido=excluded.contenido, leido=0", (c["norma"], c["ref"], ahora, c["peso"], contenido))
        return 1

    def _fuente(self, fuente, normas):
        """Devuelve (cambios, estados que guardar, {norma: errores}, avisos)."""
        if fuente == "BOE":
            return self._boe(normas)
        if fuente == "UE":
            return self._ue(normas)
        if fuente == "CISO":
            return self._marcos(normas)
        if fuente in f.VERSIONES:
            return self._version(fuente, normas)
        return self._noticias(fuente, normas)

    def _boe(self, normas):
        cambios, estados, errores, avisos = [], {}, {n["id"]: [] for n in normas}, []

        def revisar(n):
            base, id_ = n["oficial"], n["id"]
            try:
                actual, previa = f.boe_relaciones(base, self.get), self.leer("rel:" + base)
                if self.leer("previos:" + id_) is None:
                    recientes = [r for r in actual if f.ID_BOE.fullmatch(r) and r[6:10] >= desde_previos()[:4] and (previa is None or r in previa)]
                    for ref in sorted(recientes, key=lambda r: (r[6:10], int(r[11:]))):
                        cambios.append(anterior(cambio(id_, ref, tipo_boe(actual[ref]), actual[ref][:200], f.BOE + "/diario_boe/txt.php?id=" + ref, detalle=actual[ref])))
                    estados["previos:" + id_] = True
                if previa is not None:
                    for ref, texto in actual.items():
                        if ref not in previa:
                            url = f.BOE + ("/diario_boe/txt.php?id=" + ref if f.ID_BOE.fullmatch(ref) else "/buscar/act.php?id=" + base + "&tn=6")
                            cambios.append(cambio(id_, ref, tipo_boe(texto), "Nueva norma que afecta a " + n["referencia"], url, detalle=texto))
                    faltan = len(set(previa) - set(actual))
                    if faltan:
                        avisos.append(f"{n['referencia']}: el BOE ya no muestra {faltan} relaciones conocidas.")
                estados["rel:" + base] = {**(previa or {}), **actual}
            except Exception as e:
                errores[id_].append("Relaciones: " + f.motivo(e))
            try:
                texto, previo = f.boe_texto(base, self.get), self.leer("texto:" + base)
                if previo is not None:
                    dif = comparar(previo, texto)
                    if dif["total"]:
                        cambios.append(cambio(id_, "texto:" + huella(dump([previo, texto]))[:16], "Cambio de texto",
                                              "Ha cambiado el texto consolidado de " + n["referencia"], n["url"], diferencias=dif))
                estados["texto:" + base] = texto
            except Exception as e:
                errores[id_].append("Texto: " + f.motivo(e))

        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(revisar, normas))
        try:
            fallos = self._diario(normas, cambios, estados, avisos)
        except Exception as e:
            fallos = [f.motivo(e)]
        for n in normas:
            errores[n["id"]] += ["Diario: " + x for x in fallos]
        return cambios, estados, errores, avisos

    def _diario(self, normas, cambios, estados, avisos):
        """Revisa el BOE de cada día desde la última lectura completa."""
        hoy, ultimo, fallos = date.today(), self.leer("diario"), []
        desde = hoy - timedelta(days=DIAS_INICIALES - 1)
        if ultimo:
            desde = min(desde, date.fromisoformat(ultimo))
            limite = hoy - timedelta(days=DIAS_MAXIMOS)
            if desde < limite:
                avisos.append(f"Llevas más de {DIAS_MAXIMOS} días sin consultar: no se ha revisado el diario entre {desde} y {limite}. "
                              "Las relaciones y los textos sí se comparan.")
                desde = limite
        completo = desde - timedelta(days=1)
        documentos, dia = [], desde
        while dia <= hoy:
            try:
                documentos += f.boe_sumario(dia, self.get)
                if not fallos:
                    completo = dia
            except HTTPError as e:
                if e.code != 404:
                    fallos.append(f"{dia}: {f.motivo(e)}")
                elif not fallos and dia < hoy:
                    completo = dia  # Sin edición. Si es hoy, puede que aún no se haya publicado.
            except Exception as e:
                fallos.append(f"{dia}: {f.motivo(e)}")
            dia += timedelta(days=1)

        def afectadas(d):
            try:
                return f.boe_afectadas(d["ref"], self.get)
            except Exception as e:
                return e

        generales = [d for d in documentos if d["seccion"] == "1"]
        with ThreadPoolExecutor(max_workers=3) as pool:
            for d, r in zip(generales, pool.map(afectadas, generales)):
                if isinstance(r, Exception):
                    fallos.append(f"{d['ref']}: {f.motivo(r)}")
                    completo = min(completo, date.fromisoformat(d["fecha"]) - timedelta(days=1))
                else:
                    d["afecta"] = r
        for d in documentos:
            url = f.BOE + "/diario_boe/txt.php?id=" + d["ref"]
            for n in normas:
                if d["ref"] == n["oficial"]:
                    continue
                texto = d.get("afecta", {}).get(n["oficial"])
                if texto is not None:
                    cambios.append(cambio(n["id"], d["ref"], tipo_boe(texto), d["titulo"], url, d["fecha"], texto))
                    continue
                for frases, tipo in ((n["referencias"], "Mención en el título"), (n["temas"], "Mismo tema")):
                    halladas = [x for x in frases if f.contiene(d["titulo"], x)]
                    if halladas:
                        cambios.append(cambio(n["id"], d["ref"], tipo, d["titulo"], url, d["fecha"], "Coincide: " + ", ".join(halladas), peso=1))
                        break
        # Se repetirá lo que no se haya podido leer; los avisos ya registrados no se duplican.
        estados["diario"] = max(completo, desde).isoformat()
        return fallos

    def _ue(self, normas):
        cambios, estados, errores, avisos = [], {}, {}, []
        todas = f.ue_relaciones([n["oficial"] for n in normas], self.get)
        for n in normas:
            base = n["oficial"]
            if base not in todas:
                errores[n["id"]] = ["la fuente no devuelve esta norma"]
                continue
            actual, previa = todas[base], self.leer("ue:" + base)
            if self.leer("previos:" + n["id"]) is None:
                recientes = [k for k, a in actual.items() if (a["fecha"] or "") >= desde_previos() and (previa is None or k in previa)]
                for celex in sorted(recientes, key=lambda k: actual[k]["fecha"]):
                    a = actual[celex]
                    cambios.append(anterior(cambio(n["id"], celex, a["tipo"], a["titulo"] or a["tipo"] + " de " + n["referencia"], f.EURLEX + celex, a["fecha"], "CELEX " + celex)))
                estados["previos:" + n["id"]] = True
            if previa is not None:
                for celex, a in actual.items():
                    if celex not in previa:
                        cambios.append(cambio(n["id"], celex, a["tipo"], a["titulo"] or a["tipo"] + " de " + n["referencia"],
                                              f.EURLEX + celex, a["fecha"], "CELEX " + celex))
                faltan = len(set(previa) - set(actual))
                if faltan:
                    avisos.append(f"{n['referencia']}: la fuente ya no muestra {faltan} actos conocidos.")
            estados["ue:" + base] = {**(previa or {}), **actual}
        return cambios, estados, errores, avisos

    def _noticias(self, fuente, normas):
        cambios, estados = [], {}
        actual = f.noticias(fuente, self.get)
        for n in normas:
            clave = "noticias:" + n["id"]
            previa = self.leer(clave)
            if self.leer("previos:" + n["id"]) is None:
                recientes = [u for u, t in actual.items() if (previa is None or u in previa) and (not n["patron"] or re.search(n["patron"], f.plano(t)))]
                for url in reversed(recientes[:NOTICIAS_PREVIAS]):
                    cambios.append(anterior(cambio(n["id"], url, "Noticia", actual[url], url, detalle="Publicada en " + f.NOMBRES[fuente], peso=1)))
                estados["previos:" + n["id"]] = True
            if previa is not None:
                for url, titulo in actual.items():
                    if url not in previa and (not n["patron"] or re.search(n["patron"], f.plano(titulo))):
                        cambios.append(cambio(n["id"], url, "Noticia", titulo, url, detalle="Publicada en " + f.NOMBRES[fuente], peso=1))
            estados[clave] = list(dict.fromkeys([*(previa or []), *actual]))
        return cambios, estados, {}, []

    def _marcos(self, normas):
        cambios, estados, errores = [], {}, {}
        publicados, propios = f.marcos_publicados(self.get), self.marcos()
        for n in normas:
            x = propios.get(n["id"])
            if not x:
                continue  # Se ha quitado durante la consulta.
            sha = publicados.get(x["archivo"])
            if not sha:
                errores[n["id"]] = ["el repositorio ya no publica este marco"]
                continue
            estados["marco:" + n["id"]] = sha
            if sha != x["huella"]:
                cambios.append(cambio(n["id"], "version:" + sha, "Nueva versión", "Hay otra versión de " + n["nombre"], n["url"],
                                      detalle="Para ver qué requisitos cambian, usa Norma > Actualizar marco."))
        return cambios, estados, errores, []

    def _version(self, fuente, normas):
        cambios, estados = [], {}
        actual, previa = f.version_publicada(fuente, self.get), self.leer("version:" + fuente)
        if previa and previa != actual:
            for n in normas:
                cambios.append(cambio(n["id"], "version:" + actual, "Nueva versión", f"{n['referencia']} {actual}", n["url"],
                                      detalle=f"Versión anterior: {previa}"))
        estados["version:" + fuente] = actual
        return cambios, estados, {}, []
