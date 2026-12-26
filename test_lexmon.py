"""Pruebas sin conexión: las fuentes se sustituyen por respuestas de ensayo."""
import hashlib
import http.client
import json
import ssl
import tempfile
import threading
import unittest
from datetime import date, timedelta
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlsplit
import re
import xml.etree.ElementTree as ET

import catalogo
import fuentes as f
import informe
import motor as m
import lexmon
import requisitos

ENS = "BOE-A-2022-7191"
CDM = "http://publications.europa.eu/ontology/cdm#"


def api(xml):
    return f"<response><status><code>200</code></status><data>{xml}</data></response>".encode()


class Fuente:
    """Imita las fuentes. Los atributos se cambian para simular novedades o fallos."""
    def __init__(self):
        self.posteriores, self.articulo, self.sumario, self.anterior = "", "Texto uno", "Resolución de prueba", ""
        self.actos, self.noticias, self.version, self.falla = [], 5, "5.0.0", ()
        self.otros, self.guias = "", 1
        self.actualidad = ["Cursos STIC de 2027", "El CCN actualiza sus guías de criptografía", "Vídeo de las Jornadas STIC"]
        self.marcos = {"mi marco": b"uno"}
        self.al_llamar = lambda url: None

    @staticmethod
    def sha(datos):
        return hashlib.sha1(b"blob %d\0" % len(datos) + datos).hexdigest()

    def __call__(self, url):
        self.al_llamar(url)
        if any(x in url for x in self.falla):
            raise HTTPError(url, 403, "Forbidden", {}, None)
        if "/sumario/" in url:
            return api(f'<sumario><metadatos><fecha_publicacion>{url[-8:]}</fecha_publicacion></metadatos><diario><seccion codigo="1">'
                       f"<item><identificador>BOE-A-2026-{url[-4:]}</identificador><titulo>{self.sumario}</titulo></item></seccion></diario></sumario>")
        if "/xml.php" in url:
            return (f"<documento><metadatos><identificador>{url.split('id=')[1]}</identificador></metadatos><analisis><referencias>"
                    f"<anteriores>{self.anterior}</anteriores></referencias></analisis></documento>").encode()
        if url.endswith("/analisis"):
            return api(f"<analisis><referencias><posteriores>{self.posteriores}</posteriores></referencias></analisis>")
        if url.endswith("/texto"):
            return api(f'<texto><bloque id="a1" tipo="precepto" titulo="Artículo 1"><version fecha_publicacion="20220504" fecha_vigencia="20220505"><p>Antiguo</p></version>'
                       f'<version fecha_publicacion="20230504" fecha_vigencia="20230505"><p>{self.articulo}</p></version></bloque>{self.otros}</texto>')
        if "sparql" in url:
            bases = re.findall(r'"(3\w+)"\^\^', parse_qs(urlsplit(url).query)["query"][0])
            filas = [dict(base=dict(value=b), rel=dict(value="existe")) for b in bases]  # Como la fuente real: sin CELEX.
            filas += [dict(base=dict(value=b), rel=dict(value=CDM + r), celex=dict(value=c)) for b, r, c in self.actos if b in bases]
            return json.dumps(dict(results=dict(bindings=filas))).encode()
        if "enisa" in url:
            return "".join(f'<a href="/news/n{i}"></a><a href="/news/n{i}">Noticia {i}</a>' for i in range(self.noticias)).encode()
        if "ens.ccn" in url:
            return ("<rss><channel>" + "".join(f"<item><title>Guía {i}</title><link>https://ens.ccn.cni.es/novedades/g{i}/</link></item>"
                                               for i in range(self.guias)) + "</channel></rss>").encode()
        if "www.ccn.cni" in url:
            return "".join(f'<a href="/es/actualidad-ccn/{i}-x">{t}</a>' for i, t in enumerate(self.actualidad)).encode()
        if "api.github.com" in url:
            return json.dumps(dict(truncated=False, tree=[dict(path=k + ".yaml", type="blob", sha=self.sha(v)) for k, v in self.marcos.items()])).encode()
        if "raw.githubusercontent.com" in url:
            return self.marcos["mi marco"]
        if "asvs" in url:
            return f"<a>Download ASVS {self.version}</a> ASVS 4.0.3".encode()
        raise AssertionError(url)


class Catalogo(unittest.TestCase):
    def test_coherencia(self):
        self.assertEqual(len(catalogo.NORMAS), len(catalogo.POR_ID))
        for n in catalogo.NORMAS:
            self.assertTrue(n["url"].startswith("https://") and n["nombre"] and n["ambito"])
            self.assertTrue(n["fuente"] == "" or n["fuente"] in f.NOMBRES)
            self.assertRegex(n["pais"], r"^[A-Z]{2,3}$")
            if n["fuente"] == "BOE":
                self.assertTrue(f.ID_BOE.fullmatch(n["oficial"]))
            if n["fuente"] == "UE":
                self.assertRegex(n["oficial"], r"^3\d{4}[A-Z]\d{4}$")


    def test_filtro_usa_normas_del_catalogo(self):
        reglas = re.findall(r'^    \["([\w-]+)", [123], ', (lexmon.ROOT / "interfaz" / "filtro.js").read_text("utf-8"), re.M)
        self.assertGreater(len(reglas), 60)
        self.assertEqual(set(reglas) - set(catalogo.POR_ID), set())


    def test_biblioteca(self):
        """Cada marco del índice tiene un nombre descargable, un país con nombre y ningún duplicado."""
        texto = (lexmon.ROOT / "interfaz" / "biblioteca.js").read_text("utf-8")
        filas = [json.loads(x.rstrip(",")) for x in texto.splitlines() if x.startswith('["')]
        self.assertGreater(len(filas), 250)
        self.assertEqual(len({x[0] for x in filas}), len(filas))
        nombres = set(re.findall(r'\["([A-Z]{2,3})", "', (lexmon.ROOT / "interfaz" / "filtro.js").read_text("utf-8")))
        self.assertEqual({x[3] for x in filas} | {n["pais"] for n in catalogo.NORMAS}, nombres)
        for x in filas:
            self.assertTrue(f.ID_MARCO.fullmatch(x[0]), x[0])


    def test_indice_de_equivalencias(self):
        """Cada tabla une dos marcos distintos que están en la biblioteca."""
        interfaz = lexmon.ROOT / "interfaz"
        indice = set(re.findall(r'^\["([^"]+)"', (interfaz / "biblioteca.js").read_text("utf-8"), re.M))
        filas = [json.loads(x.rstrip(",")) for x in (interfaz / "equivalencias.js").read_text("utf-8").splitlines() if x.startswith('["')]
        self.assertGreater(len(filas), 70)
        self.assertEqual(len({x[0] for x in filas}), len(filas))
        for archivo, a, b, origen in filas:
            self.assertTrue(f.ID_MARCO.fullmatch(archivo) and a != b and origen, archivo)
            self.assertLessEqual({a, b}, indice)

    def test_marcos_relacionados(self):
        """Las normas que ofrecen controles de la biblioteca apuntan a marcos que existen."""
        interfaz = lexmon.ROOT / "interfaz"
        bloque = re.search(r"const CONTROLES = \{(.+?)\};", (interfaz / "filtro.js").read_text("utf-8"), re.S).group(1)
        pares = re.findall(r'"([\w-]+)": "([^"]+)"', bloque)
        indice = set(re.findall(r'^\["([^"]+)"', (interfaz / "biblioteca.js").read_text("utf-8"), re.M))
        self.assertGreater(len(pares), 15)
        self.assertEqual(({a for a, _ in pares} - set(catalogo.POR_ID), {b for _, b in pares} - indice), (set(), set()))


class Lectura(unittest.TestCase):
    def test_celdas_sin_duplicar(self):
        x = ET.fromstring("<version><p>Uno</p><table><tr><td><p>Dos</p><p>Tres</p></td><td>Cuatro</td></tr></table><blockquote>Cinco<p>Seis</p></blockquote></version>")
        self.assertEqual(f.lineas(x), ["Uno", "Dos Tres | Cuatro", "Cinco", "Seis"])

    def test_consolidadas_ajenas(self):
        x = Fuente()
        x.actos = [("32016R0679", "act_consolidated_consolidates_resource_legal", c) for c in ("01995L0046-20180525", "02016R0679-20160504")]
        self.assertEqual(list(f.ue_relaciones(["32016R0679"], x)["32016R0679"]), ["02016R0679-20160504"])

    def test_xml_no_permitido(self):
        with self.assertRaises(ValueError):
            f.leer_xml(b"<!DOCTYPE a><a/>")

    def test_motivo(self):
        certificado = ssl.SSLCertVerificationError(1, "x")
        certificado.verify_message = "unable to get local issuer certificate"
        self.assertIn("local issuer", f.motivo(URLError(certificado)))
        self.assertIn("conexión segura", f.motivo(URLError(ssl.SSLError(1, "x"))))
        self.assertIn("a tiempo", f.motivo(TimeoutError()))
        self.assertIn("HTTP 503", f.motivo(HTTPError("https://x", 503, "x", {}, None)))
        self.assertIn("10061", f.motivo(URLError(ConnectionRefusedError(10061, "x"))))

    def test_contiene(self):
        self.assertTrue(f.contiene("Protección de Datos personales", "proteccion de datos"))
        self.assertFalse(f.contiene("Ley 31/19955", "Ley 31/1995"))

    def test_tipos(self):
        for texto, tipo in (("SE MODIFICA el art. 2", "Modificación"), ("SE DEROGA", "Derogación"), ("CORRECCIÓN de errores", "Corrección de errores"),
                            ("SE DICTA DE CONFORMIDAD", "Norma relacionada")):
            self.assertEqual(m.tipo_boe(texto), tipo)


class Requisitos(unittest.TestCase):
    def anexo(self, medidas):
        return dict(titulo="ANEXO II", tipo="encabezado", vigencia="20220505", texto="\n".join(medidas))

    def test_medidas_ens(self):
        lineas = ["ANEXO II", "4. Marco operacional [op]", "4.1 Planificación [op.pl]."]
        for i in range(1, 61):
            lineas += [f"4.1.{i} Medida {i} [op.pl.{i}].", f"– [op.pl.{i}.1] Se hará {i}."]
        lineas += ["4.2 Control de acceso [op.acc].", "Texto del grupo", "5.8.4 Denegación de servicio [mp.s.4].", "Se protegerá.", "6. Valoración", "Otro texto"]
        r = requisitos.medidas_ens(self.anexo(lineas))
        self.assertEqual(len(r), 61)
        self.assertEqual((r[0]["req"], r[0]["titulo"], r[0]["texto"]), ("op.pl.1", "op.pl.1 Medida 1", "– [op.pl.1.1] Se hará 1."))
        self.assertEqual((r[59]["texto"], r[60]["texto"]), ("– [op.pl.60.1] Se hará 60.", "Se protegerá."))

    def test_formato_desconocido_avisa(self):
        lista, aviso = requisitos.de_boe("ENS", {"ai-2": self.anexo(["ANEXO II", "Otro formato"])})
        self.assertEqual((len(lista), bool(aviso)), (1, True))

    def test_arbol_sin_ciclos(self):
        for n in catalogo.NORMAS:
            vistos = set()
            while n["padre"]:
                self.assertNotIn(n["id"], vistos)
                vistos.add(n["id"])
                n = catalogo.POR_ID[n["padre"]]


class Vigilancia(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.fuente = Fuente()
        self.m = m.Motor(self.dir.name, self.fuente)

    def tearDown(self):
        self.m.esperar()
        self.dir.cleanup()

    def consultar(self, *ids):
        if ids:
            self.m.marcar(ids, True)
        self.m.iniciar_consulta().join()
        return self.m.estado()

    def norma(self, id_):
        return next(n for n in self.m.estado()["normas"] if n["id"] == id_)

    @staticmethod
    def nuevos(estado):
        return [c["titulo"] for c in estado["cambios"] if not c.get("previo")]

    def test_publicaciones_anteriores(self):
        """La primera consulta muestra lo reciente ya publicado, leído y sin contarlo como nuevo."""
        año = date.today().year
        def posterior(a, n):
            return f"<posterior><id_norma>BOE-A-{a}-{n}</id_norma><relacion>SE MODIFICA</relacion><texto>por {n}</texto></posterior>"
        self.fuente.posteriores = posterior(año, 20) + posterior(año - 1, 5) + posterior(año - 3, 7)
        e = self.consultar("ENS", "CCN-800")
        self.assertEqual({c["ref"] for c in e["cambios"] if c["norma"] == "ENS"}, {f"BOE-A-{año}-20", f"BOE-A-{año - 1}-5"})
        self.assertTrue(all(c["leido"] and c["previo"] for c in e["cambios"]))
        self.assertEqual((e["consulta"]["nuevos"], self.norma("ENS")["sin_leer"], len(e["cambios"])), (0, 0, 3))
        self.fuente.posteriores += posterior(año, 30)
        e = self.consultar()
        self.assertEqual((e["consulta"]["nuevos"], self.norma("ENS")["sin_leer"], len(e["cambios"])), (1, 1, 4))

    def test_anteriores_en_datos_ya_existentes(self):
        """Quien ya vigilaba antes de esta edición también las ve, una sola vez."""
        self.consultar("CCN-800")
        with self.m.db() as db:
            db.execute("DELETE FROM cambios")
            db.execute("DELETE FROM estado WHERE clave LIKE 'previos:%'")
        self.fuente.guias = 2
        e = self.consultar()
        self.assertEqual({c["titulo"]: bool(c.get("previo")) for c in e["cambios"]}, {"Guía 0": True, "Guía 1": False})
        self.assertEqual(len(self.consultar()["cambios"]), 2)

    def test_requisitos_sin_vigilar(self):
        self.m.descargar_requisitos("ENS")
        self.assertEqual(self.requisito("ENS", "a1")["texto"], "Texto uno")
        self.assertEqual(self.m.vigiladas(), [])
        self.fuente.articulo = "Texto dos"
        self.assertEqual([c["tipo"] for c in self.consultar("ENS")["cambios"]], ["Cambio de texto"])
        for id_ in ("RGPD", "nada"):
            with self.assertRaises(ValueError):
                self.m.descargar_requisitos(id_)

    def test_sin_normas(self):
        with self.assertRaises(ValueError):
            self.m.iniciar_consulta()

    def test_contexto(self):
        self.assertEqual(self.m.estado()["contexto"], [])
        self.m.contextualizar(["es", "p50"])
        self.assertEqual(self.m.estado()["contexto"], ["es", "p50"])
        self.assertEqual(self.m.vigiladas(), [])
        for malo in ("es", ["<b>"], [1]):
            with self.assertRaises(ValueError):
                self.m.contextualizar(malo)
        self.m.contextualizar([])
        self.assertEqual(self.m.estado()["contexto"], [])

    def test_paises(self):
        self.m.elegir_paises(["ES", "UE"])
        self.assertEqual(self.m.estado()["paises"], ["ES", "UE"])
        for malo in ("ES", ["es"], [1]):
            with self.assertRaises(ValueError):
                self.m.elegir_paises(malo)

    def test_preferencias(self):
        self.assertEqual(self.m.preferencias(), {})
        self.assertEqual(self.m.preferencias({"panel": "requisitos", "ocultas": ["area"]})["panel"], "requisitos")
        self.assertEqual(m.Motor(self.dir.name, self.fuente).preferencias()["ocultas"], ["area"])
        for malo in ([], "x", {"x": "a" * 3000}):
            with self.assertRaises(ValueError):
                self.m.preferencias(malo)
        self.assertEqual(self.m.preferencias()["panel"], "requisitos")

    def test_evaluados(self):
        """Cuenta los requisitos con grado, también en datos de una versión anterior."""
        def cuenta(id_):
            return self.norma(id_)["evaluados"], self.norma(id_)["requisitos"]
        self.assertEqual(cuenta("ENS"), (0, 0))
        self.m.descargar_requisitos("ENS")
        self.assertEqual(cuenta("ENS"), (0, len(self.m.requisitos("ENS")["lista"])))
        self.evaluar("ENS", "a1", "", "Solo una nota")
        self.assertEqual(cuenta("ENS")[0], 0)
        self.evaluar("ENS", "a1", "P")
        self.m.guardar_marco("mi marco", Fuente.sha(b"uno"), self.marco("A", "B"))
        self.evaluar("M-mi marco", "c0", "NA")
        antes = cuenta("ENS"), cuenta("M-mi marco")
        self.assertEqual((antes[0][0], antes[1]), (1, (1, 2)))
        with self.m.db() as db:
            db.execute("DELETE FROM estado WHERE clave LIKE 'evaluados:%'")
        self.assertEqual(cuenta("ENS"), (0, 0))
        self.m = m.Motor(self.dir.name, self.fuente)
        self.assertEqual((cuenta("ENS"), cuenta("M-mi marco")), antes)

    def marco(self, *textos):
        return dict(nombre="Mi marco", referencia="MM", version="1", proveedor="Autor", derechos="©", idioma="es", pais="INT",
                    lista=[dict(req=f"c{i}", titulo=f"Control {i}", texto=t) for i, t in enumerate(textos)])

    def test_marcos(self):
        """Descargar, evaluar, detectar otra versión, actualizar y quitar."""
        id_ = "M-mi marco"
        d = self.m.descargar_marco("mi marco")
        self.assertEqual((d["texto"], d["huella"]), ("uno", Fuente.sha(b"uno")))
        self.m.guardar_marco("mi marco", d["huella"], self.marco("A", "B"))
        self.evaluar(id_, "c0", "F", "Acta")
        self.evaluar(id_, "c1", "P")
        self.assertEqual(self.consultar()["cambios"], [])
        self.assertEqual((self.norma(id_)["situacion"], self.norma(id_)["marco"]["nueva"]), ("Comprobada", False))
        self.fuente.marcos["mi marco"] = b"dos"
        self.assertEqual([c["tipo"] for c in self.consultar()["cambios"]], ["Nueva versión"])
        self.assertEqual(self.consultar()["consulta"]["nuevos"], 0)
        self.assertTrue(self.norma(id_)["marco"]["nueva"])
        self.m.guardar_marco("mi marco", self.m.descargar_marco("mi marco")["huella"], self.marco("A2", "B"))
        self.assertEqual((self.norma(id_)["marco"]["nueva"], self.norma(id_)["revisar"]), (False, 1))
        self.assertEqual((self.requisito(id_, "c0")["nota"], self.requisito(id_, "c0")["revisar"]), ("Acta", True))
        self.assertIn("Acta", informe.exportar(self.m, "requisitos", id_)[2])
        self.fuente.marcos = {"otro": b"x"}
        self.consultar()
        self.assertEqual(self.norma(id_)["situacion"], "Error")
        self.m.quitar_marco(id_)
        self.assertEqual((self.m.marcos(), self.m.estado()["cambios"]), ({}, []))
        self.m.guardar_marco("mi marco", d["huella"], self.marco("A", "B"))
        self.assertEqual(self.requisito(id_, "c0")["nota"], "Acta")

    def test_similares(self):
        """Se ven desde los dos marcos, con la relación girada, y desaparecen si cambia o se quita uno."""
        for nombre in ("uno", "dos", "tres"):
            self.m.guardar_marco(nombre, Fuente.sha(nombre.encode()), self.marco("A", "B"))
        self.assertEqual(self.m.similares("M-uno", "c0"), dict(tablas=[], marcos=[]))
        self.m.guardar_equivalencias("t12", "uno", "dos", [["c0", "c0", "~"], ["c0", "c1", "<"], ["c1", "no existe", "="]])
        self.m.guardar_equivalencias("t23", "dos", "tres", [["c1", "c1", "="]])
        self.evaluar("M-dos", "c1", "L")
        s = self.m.similares("M-uno", "c0")
        self.assertEqual((s["tablas"], [x["norma"] for x in s["marcos"]]), (["t12"], ["M-dos"]))  # Sin encadenar con «tres».
        self.assertEqual([(r["req"], r["relacion"], r["valor"]) for r in s["marcos"][0]["lista"]], [("c1", "<", "L"), ("c0", "~", "")])
        s = self.m.similares("M-dos", "c1")
        self.assertEqual({x["norma"]: [(r["req"], r["relacion"]) for r in x["lista"]] for x in s["marcos"]}, {"M-uno": [("c0", ">")], "M-tres": [("c1", "=")]})
        self.assertEqual(self.m.similares("M-uno", "c1")["marcos"], [])
        self.m.guardar_marco("uno", Fuente.sha(b"uno"), self.marco("A", "B"))
        self.assertEqual(self.m.similares("M-uno", "c0")["tablas"], ["t12"])
        self.m.guardar_marco("uno", Fuente.sha(b"otra"), self.marco("A", "B"))
        self.assertEqual(self.m.similares("M-uno", "c0")["tablas"], [])
        self.m.quitar_marco("M-tres")
        self.assertEqual(self.m.similares("M-dos", "c1"), dict(tablas=[], marcos=[]))

    def test_equivalencias_no_validas(self):
        for nombre in ("uno", "dos"):
            self.m.guardar_marco(nombre, Fuente.sha(b"x"), self.marco("A"))
        bien = [["c0", "c0", "="]]
        for archivo, a, b, pares in (("../x", "uno", "dos", bien), ("t", "uno", "uno", bien), ("t", "uno", "falta", bien), ("t", "uno", "dos", []),
                                     ("t", "uno", "dos", [["c0", "c0", "?"]]), ("t", "uno", "dos", [["c0", "", "="]]), ("t", "uno", "dos", ["c0="])):
            with self.assertRaises(ValueError):
                self.m.guardar_equivalencias(archivo, a, b, pares)
        with self.assertRaises(ValueError):
            self.m.similares("ENS", "a1")

    def test_marco_no_valido(self):
        sha = Fuente.sha(b"uno")
        for archivo, huella, marco in (("../x", sha, self.marco("A")), ("x", "0", self.marco("A")), ("x", sha, self.marco()), ("x", sha, self.marco(""))):
            with self.assertRaises(ValueError):
                self.m.guardar_marco(archivo, huella, marco)
        with self.assertRaises(ValueError):
            self.m.descargar_marco("../x")

    def test_no_vigilable(self):
        with self.assertRaises(ValueError):
            self.m.marcar(["ISO-27001"], True)

    def test_boe(self):
        e = self.consultar("ENS")
        self.assertEqual((e["cambios"], self.norma("ENS")["situacion"]), ([], "Comprobada"))
        self.fuente.articulo = "Texto dos"
        self.fuente.posteriores = ("<posterior><id_norma>BOE-A-2026-9999</id_norma><relacion>SE MODIFICA</relacion>"
                                   "<texto>el art. 1</texto></posterior>")
        e = self.consultar()
        self.assertEqual({c["tipo"] for c in e["cambios"]}, {"Modificación", "Cambio de texto"})
        dif = next(c for c in e["cambios"] if c["diferencias"])["diferencias"]["cambios"][0]
        self.assertEqual((dif["apartado"], dif["antes"], dif["despues"]), ("Artículo 1", "Texto uno", "Texto dos"))
        self.assertEqual(self.consultar()["consulta"]["nuevos"], 0)

    def test_diario_mejora_el_aviso(self):
        self.fuente.sumario = "Resolución sobre el Esquema Nacional de Seguridad"
        e = self.consultar("ENS")
        self.assertEqual({c["tipo"] for c in e["cambios"]}, {"Mención en el título"})
        self.m.marcar_leidos([c["id"] for c in e["cambios"]], True)
        self.fuente.anterior = f'<anterior referencia="{ENS}"><palabra>MODIFICA</palabra><texto>el art. 2</texto></anterior>'
        e = self.consultar()
        self.assertEqual({c["tipo"] for c in e["cambios"]}, {"Modificación"})
        self.assertFalse(any(c["leido"] for c in e["cambios"]))

    def test_diario_no_avanza_si_falla(self):
        ayer = date.today() - timedelta(days=1)
        self.fuente.falla = (ayer.strftime("/sumario/%Y%m%d"),)
        self.consultar("ENS")
        self.assertEqual(self.norma("ENS")["situacion"], "Error")
        self.assertIsNone(self.norma("ENS")["comprobada"])
        self.assertLess(self.m.leer("diario"), ayer.isoformat())
        self.fuente.falla = ()
        self.consultar()
        self.assertEqual(self.m.leer("diario"), date.today().isoformat())
        self.assertEqual(self.norma("ENS")["situacion"], "Comprobada")

    def test_ue(self):
        self.assertEqual(self.consultar("RGPD", "NIS2")["cambios"], [])
        self.fuente.actos = [("32022L2555", "resource_legal_corrects_resource_legal", "32022L2555R(10)")]
        e = self.consultar()
        self.assertEqual([(c["norma"], c["tipo"]) for c in e["cambios"]], [("NIS2", "Corrección de errores")])
        self.assertEqual(self.consultar()["consulta"]["nuevos"], 0)

    def test_noticias_y_version(self):
        self.assertEqual(self.nuevos(self.consultar("ENISA-G", "ASVS")), [])
        self.fuente.noticias, self.fuente.version = 6, "5.1.0"
        self.assertEqual(set(self.nuevos(self.consultar())), {"Noticia 5", "OWASP ASVS 5.1.0"})

    def test_novedades_ens(self):
        self.assertEqual(self.nuevos(self.consultar("CCN-800")), [])
        self.assertEqual(self.norma("CCN-800")["situacion"], "Comprobada")
        self.fuente.guias = 2
        self.assertEqual(self.nuevos(self.consultar()), ["Guía 1"])
        self.fuente.guias = 0
        self.consultar()
        self.assertEqual(self.norma("CCN-800")["situacion"], "Error")

    def test_guias_ccn(self):
        """De la actualidad del CCN solo interesan las guías; las ya anunciadas se marcan como anteriores."""
        e = self.consultar("CCN-STIC")
        self.assertEqual((self.nuevos(e), [c["titulo"] for c in e["cambios"]]), ([], ["El CCN actualiza sus guías de criptografía"]))
        self.fuente.actualidad += ["Nueva guía CCN-STIC sobre VMware Cloud", "Abierto el plazo de inscripción"]
        self.assertEqual(self.nuevos(self.consultar()), ["Nueva guía CCN-STIC sobre VMware Cloud"])
        self.assertEqual(self.consultar()["consulta"]["nuevos"], 0)

    def test_un_fallo_no_oculta_el_resto(self):
        self.consultar("RGPD", "ASVS")
        self.fuente.falla, self.fuente.version = ("sparql",), "6.0.0"
        e = self.consultar()
        self.assertEqual(len(e["cambios"]), 1)
        self.assertIn("HTTP 403", self.norma("RGPD")["errores"][0])
        self.assertTrue(self.norma("RGPD")["comprobada"])

    def test_cambios_durante_la_consulta(self):
        """Se puede guardar durante una consulta y las normas añadidas entran en ella."""
        dentro, seguir = threading.Event(), threading.Event()
        def pausa(url):
            dentro.set()
            seguir.wait(10)
        self.fuente.al_llamar = pausa
        self.m.marcar(["ASVS"], True)
        hilo = self.m.iniciar_consulta()
        self.assertTrue(dentro.wait(10))
        try:
            self.assertIsNone(self.m.iniciar_consulta())
            self.m.anotar("ENS", "Alcance: sede")
            self.m.marcar(["RGPD"], True)
        finally:
            seguir.set()
        hilo.join()
        self.assertEqual(self.norma("ENS")["nota"], "Alcance: sede")
        self.assertEqual(self.norma("RGPD")["situacion"], "Comprobada")

    def test_exportar(self):
        self.m.anotar("ENS", "=1+1 <b>")
        self.consultar("ENS")
        self.assertIn("'=1+1", informe.exportar(self.m, "normas")[2])
        self.assertIn("&lt;b&gt;", informe.exportar(self.m, "html")[2])
        self.evaluar("ENS", "a1", "P", "Política v2")
        self.assertIn("Política v2", informe.exportar(self.m, "requisitos", "ENS")[2])
        self.assertIn("Política v2", informe.exportar(self.m, "requisitos")[2])
        todo = json.loads(informe.exportar(self.m, "json")[2])
        self.assertEqual((len(todo["normas"]), len(todo["requisitos_evaluados"])), (len(catalogo.NORMAS), 1))

    def requisito(self, id_, req):
        return next((r for r in self.m.requisitos(id_)["lista"] if r["req"] == req), None)

    def evaluar(self, id_, req, valor, nota=""):
        self.m.evaluar(id_, req, valor, nota, self.requisito(id_, req)["huella"])

    def test_solo_se_revisa_lo_que_cambia(self):
        otro = '<bloque id="a2" tipo="precepto" titulo="Artículo 2"><version><p>Artículo 2. Ámbito.</p><p>Igual</p></version></bloque>'
        self.fuente.otros = otro
        self.assertEqual(self.m.requisitos("ENS")["lista"], [])
        self.consultar("ENS")
        self.assertEqual(self.requisito("ENS", "a2")["titulo"], "Artículo 2. Ámbito")
        self.evaluar("ENS", "a1", "F", "Acta 1")
        self.evaluar("ENS", "a2", "NA")
        self.assertEqual(self.norma("ENS")["revisar"], 0)
        self.fuente.articulo = "Texto dos"
        self.consultar()
        r = self.requisito("ENS", "a1")
        self.assertEqual((r["valor"], r["nota"], r["revisar"]), ("F", "Acta 1", True))
        self.assertEqual((r["diferencias"]["cambios"][0]["antes"], r["diferencias"]["cambios"][0]["despues"]), ("Texto uno", "Texto dos"))
        self.assertFalse(self.requisito("ENS", "a2")["revisar"])
        self.assertEqual(self.norma("ENS")["revisar"], 1)
        self.evaluar("ENS", "a1", "P", "Acta 2")
        self.assertEqual(self.norma("ENS")["revisar"], 0)

    def test_requisito_no_localizado(self):
        self.fuente.otros = '<bloque id="a2" tipo="precepto" titulo="Artículo 2"><version><p>Dos</p></version></bloque>'
        self.consultar("ENS")
        self.evaluar("ENS", "a2", "L", "Prueba")
        self.fuente.otros = '<bloque id="a2" tipo="precepto" titulo="Artículo 2"><version><p>Artículo 2.</p><p>(Derogado)</p></version></bloque>'
        self.consultar()
        r = self.requisito("ENS", "a2")
        self.assertEqual((r["localizado"], r["revisar"], r["nota"]), (False, True, "Prueba"))
        self.evaluar("ENS", "a2", "")
        self.assertIsNone(self.requisito("ENS", "a2"))

    def test_plan_de_accion(self):
        """Pendientes reúne todas las normas por fecha; las hechas salen y cambiar solo el grado no toca el plan."""
        def plan(accion="", responsable="", limite="", hecha=False):
            return dict(accion=accion, responsable=responsable, limite=limite, hecha=hecha)
        def guardar(id_, req, valor, p):
            self.m.evaluar(id_, req, valor, "", self.requisito(id_, req)["huella"], p)
        self.m.descargar_requisitos("ENS")
        self.m.guardar_marco("mi marco", Fuente.sha(b"uno"), self.marco("A", "B"))
        guardar("ENS", "a1", "P", plan("Aprobar la política", "Ana", "2099-01-01"))
        guardar("M-mi marco", "c0", "", plan("Sin fecha"))
        guardar("M-mi marco", "c1", "N", plan(" Comprar ", "Luis", "2020-02-29"))
        self.assertEqual([(p["norma"], p["req"], p["accion"]) for p in self.m.estado()["pendientes"]],
                         [("M-mi marco", "c1", "Comprar"), ("ENS", "a1", "Aprobar la política"), ("M-mi marco", "c0", "Sin fecha")])
        self.evaluar("ENS", "a1", "L")
        self.assertEqual((self.requisito("ENS", "a1")["plan"], self.m.pendientes()[1]["valor"]), (plan("Aprobar la política", "Ana", "2099-01-01"), "L"))
        lineas = informe.exportar(self.m, "pendientes")[2].splitlines()
        self.assertEqual((len(lineas), lineas[1][:19]), (4, "2020-02-29;Sí;Luis;"))
        self.assertIn(";No;Ana;", lineas[2])
        self.assertIn("Aprobar la política", informe.exportar(self.m, "requisitos", "ENS")[2])
        self.assertIn("Sin fecha", informe.exportar(self.m, "html")[2])
        guardar("M-mi marco", "c1", "F", plan("Comprar", "Luis", "2020-02-29", True))
        guardar("M-mi marco", "c0", "", plan())
        self.assertEqual([p["req"] for p in self.m.pendientes()], ["a1"])
        self.assertTrue(self.requisito("M-mi marco", "c1")["plan"]["hecha"])
        self.assertEqual(self.requisito("M-mi marco", "c0")["plan"], plan())
        guardar("M-mi marco", "c0", "", plan("Otra"))
        self.m.quitar_marco("M-mi marco")
        self.assertEqual([p["req"] for p in self.m.pendientes()], ["a1"])
        self.m.guardar_marco("mi marco", Fuente.sha(b"dos"), self.marco("A2"))
        self.assertEqual([p["req"] for p in self.m.pendientes()], ["a1", "c0"])
        self.assertFalse(self.requisito("M-mi marco", "c1")["localizado"])

    def test_plan_no_valido(self):
        self.m.descargar_requisitos("ENS")
        bueno = dict(accion="x", responsable="", limite="", hecha=False)
        for malo in (dict(limite="2026-02-30"), dict(limite="20260201"), dict(limite="mañana"), dict(accion="x" * 1001), dict(responsable=None), dict(hecha="no")):
            with self.assertRaises(ValueError):
                self.m.evaluar("ENS", "a1", "P", "", self.requisito("ENS", "a1")["huella"], dict(bueno, **malo))
        self.assertEqual((self.m.pendientes(), self.requisito("ENS", "a1")["valor"]), ([], ""))

    def test_evaluacion_no_valida(self):
        with self.assertRaises(ValueError):
            self.evaluar("RGPD", "33.1-01", "X")
        with self.assertRaises(ValueError):
            self.m.evaluar("RGPD", "33.1-01", "F", "", "texto anterior")
        self.evaluar("RGPD", "33.1-01", "F")
        self.assertEqual(self.requisito("RGPD", "33.1-01")["valor"], "F")


class Servidor(unittest.TestCase):
    def test_solo_acepta_su_pagina(self):
        with tempfile.TemporaryDirectory() as d, lexmon.servidor(m.Motor(d, Fuente())) as http_:
            hilo = threading.Thread(target=http_.serve_forever)
            hilo.start()
            def pedir(token, origen, accion="estado"):
                c = http.client.HTTPConnection(http_.local, timeout=10)
                c.request("POST", "/api/" + accion, "{}", {"Content-Type": "application/json", "X-LexMon": token, "Origin": origen})
                r = c.getresponse()
                r.read()
                c.close()
                return r.status
            bueno = "http://" + http_.local
            self.assertEqual(pedir(http_.token, bueno), 200)
            self.assertEqual(pedir("otro", bueno), 403)
            self.assertEqual(pedir(http_.token, "https://ejemplo.test"), 403)
            self.assertEqual(pedir(http_.token, bueno, "salir"), 200)
            hilo.join(10)
            self.assertFalse(hilo.is_alive())

    def test_una_sola_instancia(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = lexmon.Path(d)
            with lexmon.instancia(ruta) as a, lexmon.instancia(ruta) as b:
                self.assertEqual((a, b), (True, False))


if __name__ == "__main__":
    unittest.main()
