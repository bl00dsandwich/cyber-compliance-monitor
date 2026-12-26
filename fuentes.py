"""Lectura de las fuentes oficiales. Solo descarga y extrae; no guarda nada."""
import hashlib
import html
import json
import re
import socket
import ssl
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from html.parser import HTMLParser

AGENTE = "LexMon/3.0"
MAX = 24 * 1024 * 1024
BOE = "https://www.boe.es"
API = BOE + "/datosabiertos/api"
EURLEX = "https://eur-lex.europa.eu/legal-content/ES/TXT/?uri=CELEX:"
SPARQL = "https://publications.europa.eu/webapi/rdf/sparql"
MARCOS = "https://raw.githubusercontent.com/intuitem/ciso-assistant-community/main/backend/library/libraries/"
MARCOS_LISTA = "https://api.github.com/repos/intuitem/ciso-assistant-community/git/trees/main:backend%2Flibrary%2Flibraries"
ID_MARCO = re.compile(r"\w[\w. -]{0,149}")
ID_BOE = re.compile(r"BOE-A-\d{4}-\d+")

NOTICIAS = {  # fuente: (dirección, prefijo de ruta de las noticias; None = canal RSS)
    "NIST": ("https://csrc.nist.gov/News", "/news/20"),
    "ENISA": ("https://www.enisa.europa.eu/news", "/news/"),
    "AEPD": ("https://www.aepd.es/noticias/feed.xml", None),
    "EDPB": ("https://www.edpb.europa.eu/feed/news_en", None),
    "CCN": ("https://ens.ccn.cni.es/novedades/feed/", None),
    "CCN-A": ("https://www.ccn.cni.es/es/actualidad-ccn", "/es/actualidad-ccn/"),
}
VERSIONES = {
    "ASVS": ("https://asvs.owasp.org/", r"ASVS\s+v?(\d+(?:\.\d+)+)"),
    "CIS": ("https://www.cisecurity.org/controls", r"CIS (?:Critical Security )?Controls\s+v(\d+(?:\.\d+)+)"),
}
NOMBRES = {"BOE": "BOE", "UE": "Unión Europea", "NIST": "NIST", "ENISA": "ENISA", "AEPD": "AEPD",
           "EDPB": "EDPB", "CCN": "Portal del ENS", "CCN-A": "CCN", "ASVS": "OWASP ASVS", "CIS": "CIS Controls", "CISO": "CISO Assistant"}


def limpio(s):
    return " ".join((s or "").split())


def plano(s):
    return "".join(c for c in unicodedata.normalize("NFKD", limpio(s).casefold()) if not unicodedata.combining(c))


def contiene(texto, frase):
    """Busca la frase completa, sin distinguir mayúsculas ni acentos."""
    return re.search(r"(?<!\w)" + re.escape(plano(frase)) + r"(?!\w)", plano(texto)) is not None


# --- Descarga -----------------------------------------------------------------

class MismoServidor(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        origen, destino = urllib.parse.urlsplit(req.full_url), urllib.parse.urlsplit(newurl)
        if destino.scheme != "https" or destino.hostname != origen.hostname:
            raise ValueError("la fuente redirige a otro servidor")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def descargar(url):
    acepta = "application/xml" if url.startswith(API) else "application/sparql-results+json" if url.startswith(SPARQL) else "*/*"
    req = urllib.request.Request(url, headers={"Accept": acepta, "User-Agent": AGENTE})
    for intento in range(2):
        try:
            with urllib.request.build_opener(MismoServidor()).open(req, timeout=30) as r:
                datos = r.read(MAX + 1)
            if len(datos) > MAX:
                raise ValueError("respuesta demasiado grande")
            if not datos:
                raise ValueError("respuesta vacía")
            return datos
        except urllib.error.HTTPError as e:
            if intento or e.code not in (408, 429, 500, 502, 503, 504):
                raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if intento:
                raise
        time.sleep(2)


def motivo(e):
    """Explica el error de forma que un administrador sepa qué revisar."""
    if isinstance(e, urllib.error.HTTPError):
        return f"la fuente responde HTTP {e.code}"
    causa = getattr(e, "reason", e)
    if isinstance(causa, ssl.SSLCertVerificationError):
        return "certificado no aceptado; quizá el filtro web de tu red bloquea o inspecciona esta página (" + causa.verify_message + ")"
    if isinstance(causa, ssl.SSLError):
        return "falla la conexión segura (" + str(causa)[:120] + ")"
    if isinstance(causa, (TimeoutError, socket.timeout)):
        return "la fuente no responde a tiempo"
    if isinstance(causa, socket.gaierror):
        return "no se resuelve el nombre; revisa la conexión o el DNS"
    if isinstance(e, (urllib.error.URLError, ConnectionError)):
        return "sin conexión con la fuente; revisa el proxy o el cortafuegos (" + str(causa)[:120] + ")"
    if isinstance(e, ET.ParseError):
        return "la fuente ha devuelto un XML incorrecto"
    if isinstance(e, ValueError) and not isinstance(e, (json.JSONDecodeError, UnicodeError)):
        return str(e)[:200]
    return "respuesta con formato inesperado (" + type(e).__name__ + ")"


def leer_xml(datos):
    if re.search(rb"<!\s*(DOCTYPE|ENTITY)", datos, re.I):
        raise ValueError("XML con declaraciones no permitidas")
    return ET.fromstring(datos)


# --- BOE ----------------------------------------------------------------------

def _datos_api(datos):
    raiz = leer_xml(datos)
    data = raiz.find("data")
    if raiz.findtext("status/code") != "200" or data is None:
        raise ValueError("respuesta inesperada de la API del BOE")
    return data


def boe_sumario(dia, get=descargar):
    """Documentos de las secciones I y III publicados en un día."""
    sello = dia.strftime("%Y%m%d")
    sumario = _datos_api(get(API + "/boe/sumario/" + sello)).find("sumario")
    if sumario is None or sumario.findtext("metadatos/fecha_publicacion") != sello:
        raise ValueError("sumario ausente o de otra fecha")
    if not sumario.findall(".//item"):
        raise ValueError("sumario sin documentos")
    salida = []
    for seccion in sumario.findall("diario/seccion"):
        if seccion.get("codigo") not in ("1", "3"):
            continue
        for item in seccion.iter("item"):
            ref, titulo = limpio(item.findtext("identificador")), limpio(item.findtext("titulo"))
            if not ID_BOE.fullmatch(ref) or not titulo:
                raise ValueError("documento del sumario sin identificar")
            salida.append(dict(ref=ref, titulo=titulo, fecha=dia.isoformat(), seccion=seccion.get("codigo")))
    return salida


def boe_afectadas(ref, get=descargar):
    """Normas anteriores que un documento declara modificar, derogar, etc.: {id: descripción}."""
    raiz = leer_xml(get(BOE + "/diario_boe/xml.php?id=" + ref))
    if raiz.findtext("metadatos/identificador") != ref:
        raise ValueError("el documento recibido no es " + ref)
    salida = {}
    for rel in raiz.findall(".//anteriores/anterior"):
        base = rel.get("referencia") or limpio(rel.findtext("id_norma"))
        texto = limpio((rel.findtext("palabra") or rel.findtext("relacion") or "") + " " + (rel.findtext("texto") or ""))
        if base:
            salida[base] = limpio(salida.get(base, "") + " " + texto)
    return salida


def boe_relaciones(base, get=descargar):
    """Normas posteriores que afectan a la norma consolidada: {id: descripción}."""
    analisis = _datos_api(get(API + "/legislacion-consolidada/id/" + base + "/analisis")).find("analisis")
    if analisis is None or analisis.find("referencias") is None:
        raise ValueError("análisis del BOE sin referencias")
    salida = {}
    for post in analisis.findall("referencias/posteriores/posterior"):
        ref, accion = limpio(post.findtext("id_norma")), limpio(post.findtext("relacion"))
        if not ref or not accion:
            raise ValueError("relación normativa sin identificar")
        salida.setdefault(ref, set()).add(limpio(accion + " " + limpio(post.findtext("texto"))))
    return {ref: "; ".join(sorted(v)) for ref, v in salida.items()}


LINEA = {"p", "h1", "h2", "h3", "h4", "h5", "li", "td", "th"}


def lineas(elemento):
    """Texto en líneas. Cada fragmento sale una sola vez, aunque haya párrafos dentro de celdas."""
    if elemento.tag == "tr":
        texto = " | ".join(limpio(" ".join(celda.itertext())) for celda in elemento)
        return [texto] if texto.strip(" |") else []
    if elemento.tag in LINEA:
        texto = limpio(" ".join(elemento.itertext()))
        if not texto and elemento.find(".//img") is not None:
            texto = "[Imagen: consulta la fuente oficial]"
        return [texto] if texto else []
    salida = [limpio(elemento.text)] if limpio(elemento.text) else []
    for hijo in elemento:
        salida += lineas(hijo)
        if limpio(hijo.tail):
            salida.append(limpio(hijo.tail))
    return salida


def boe_texto(base, get=descargar):
    """Última versión publicada de cada bloque: {id: {tipo, titulo, vigencia, texto}}."""
    salida = {}
    for bloque in _datos_api(get(API + "/legislacion-consolidada/id/" + base + "/texto")).iter("bloque"):
        versiones = bloque.findall("version")
        if not versiones:
            continue
        _, ultima = max(enumerate(versiones), key=lambda x: (x[1].get("fecha_publicacion") or "", x[1].get("fecha_vigencia") or "", x[0]))
        id_ = bloque.get("id") or str(len(salida))
        salida[id_] = dict(tipo=bloque.get("tipo") or "", titulo=limpio(bloque.get("titulo")) or id_, vigencia=ultima.get("fecha_vigencia") or "",
                           texto="\n".join(lineas(ultima)))
    if not any(b["texto"] for b in salida.values()):
        raise ValueError("texto consolidado no disponible")
    return salida


# --- Unión Europea --------------------------------------------------------------

RELACION_UE = {
    "resource_legal_amends_resource_legal": "Modificación",
    "resource_legal_repeals_resource_legal": "Derogación",
    "resource_legal_implicitly_repeals_resource_legal": "Derogación",
    "resource_legal_corrects_resource_legal": "Corrección de errores",
    "act_consolidated_consolidates_resource_legal": "Nueva versión consolidada",
}
CONSULTA_UE = """PREFIX cdm: <http://publications.europa.eu/ontology/cdm#>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
SELECT DISTINCT ?base ?rel ?celex ?fecha ?titulo WHERE {
 VALUES ?base { %s }
 ?b cdm:resource_legal_id_celex ?base .
 { BIND("existe" AS ?rel) }
 UNION
 { VALUES ?rel { %s }
   ?a ?rel ?b . ?a cdm:resource_legal_id_celex ?celex .
   OPTIONAL { ?a cdm:work_date_document ?fecha }
   OPTIONAL { ?e cdm:expression_belongs_to_work ?a ;
     cdm:expression_uses_language <http://publications.europa.eu/resource/authority/language/SPA> ;
     cdm:expression_title ?titulo } }
}"""


def ue_relaciones(bases, get=descargar):
    """Actos que afectan a cada norma: {base: {celex: {tipo, fecha, titulo}}}. Una base ausente no se incluye."""
    for base in bases:
        if not re.fullmatch(r"3\d{4}[A-Z]\d{4}", base):
            raise ValueError("identificador CELEX no válido")
    consulta = CONSULTA_UE % (" ".join(f'"{b}"^^xsd:string' for b in bases), " ".join("cdm:" + r for r in RELACION_UE))
    datos = get(SPARQL + "?" + urllib.parse.urlencode({"format": "application/sparql-results+json", "query": consulta}))
    salida = {}
    for fila in json.loads(datos)["results"]["bindings"]:
        base, rel = fila["base"]["value"], fila["rel"]["value"]
        actos = salida.setdefault(base, {})
        if rel == "existe":  # Solo indica que la norma está en la fuente: no trae ningún acto.
            continue
        celex = fila["celex"]["value"]
        tipo = RELACION_UE[rel.rsplit("#", 1)[-1]]
        # Una norma que modifica a otras aparece en las versiones consolidadas de todas ellas.
        if tipo == "Nueva versión consolidada" and not celex.startswith("0" + base[1:]):
            continue
        actos[celex] = dict(tipo=tipo, fecha=fila.get("fecha", {}).get("value"), titulo=limpio(fila.get("titulo", {}).get("value")))
    return salida


# --- Guías y organismos ---------------------------------------------------------

class _Enlaces(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.enlaces, self.href, self.partes = [], None, []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.href, self.partes = dict(attrs).get("href"), []

    def handle_data(self, data):
        if self.href:
            self.partes.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self.href:
            self.enlaces.append((self.href.strip(), limpio(" ".join(self.partes))))
            self.href = None


def noticias(fuente, get=descargar):
    """{enlace: título} de las noticias visibles en la página o canal."""
    url, prefijo = NOTICIAS[fuente]
    datos, servidor, pares = get(url), urllib.parse.urlsplit(url).hostname, []
    if prefijo is None:
        pares = [(limpio(i.findtext("link")), limpio(html.unescape(i.findtext("title") or ""))) for i in leer_xml(datos).iter("item")]
    else:
        lector = _Enlaces()
        lector.feed(datos.decode("utf-8", "replace"))
        pares = [(h, t) for h, t in lector.enlaces if urllib.parse.urlsplit(urllib.parse.urljoin(url, h)).path.lower().startswith(prefijo)]
    salida = {}
    for enlace, titulo in pares:
        destino = urllib.parse.urlsplit(urllib.parse.urljoin(url, enlace))
        if destino.scheme != "https" or destino.hostname != servidor or not titulo:
            continue
        limpio_ = urllib.parse.urlunsplit((destino.scheme, destino.netloc, destino.path, destino.query, ""))
        if len(titulo) > len(salida.get(limpio_, "")):
            salida[limpio_] = titulo
    if len(salida) < (3 if prefijo else 1):  # Un canal RSS puede tener pocas entradas; una página, no.
        raise ValueError("no se reconocen noticias en la página; puede haber cambiado")
    return salida


def marcos_publicados(get=descargar):
    """{archivo: huella} de las bibliotecas de CISO Assistant. La huella es la que usa Git."""
    datos = json.loads(get(MARCOS_LISTA))
    salida = {x["path"][:-5]: x["sha"] for x in datos["tree"] if x["type"] == "blob" and x["path"].endswith(".yaml")}
    if datos.get("truncated") or not salida:
        raise ValueError("la lista de marcos ha llegado incompleta")
    return salida


def marco_texto(archivo, get=descargar):
    """(texto, huella) de un marco. El texto lo interpreta la ventana."""
    if not ID_MARCO.fullmatch(archivo):
        raise ValueError("nombre de marco no válido")
    datos = get(MARCOS + urllib.parse.quote(archivo) + ".yaml")
    return datos.decode("utf-8"), hashlib.sha1(b"blob %d\0" % len(datos) + datos, usedforsecurity=False).hexdigest()


def version_publicada(fuente, get=descargar):
    url, patron = VERSIONES[fuente]
    texto = limpio(re.sub(r"<[^>]*>", " ", html.unescape(get(url).decode("utf-8", "replace"))))
    halladas = re.findall(patron, texto, re.I)
    if not halladas:
        raise ValueError("no se encuentra el número de versión; la página puede haber cambiado")
    return max(halladas, key=lambda v: tuple(map(int, v.split("."))))
