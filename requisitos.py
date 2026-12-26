"""Divide el texto oficial en requisitos evaluables. No interpreta ni resume el texto del BOE."""
import re

# Encabezados del anexo II del ENS: «4.2.1 Identificación [op.acc.1].» abre una medida;
# «4.2 Control de acceso [op.acc].» abre un grupo y cierra la medida anterior.
MEDIDA = re.compile(r"\d+(?:\.\d+)+\.? (.+?) ?\[((?:org|op|mp)(?:\.[a-z]+)?\.\d+)\]\.?")
GRUPO = re.compile(r"\d+(?:\.\d+)*\.? .+\[(?:org|op|mp)(?:\.[a-z]+)?\]\.?", re.I)
SIN_CONTENIDO = re.compile(r"\((?:derogad[oa]s?|suprimid[oa]s?|anulad[oa]s?|sin contenido)\)\.?", re.I)
MINIMO_MEDIDAS = 50  # El anexo tiene 73. Por debajo de esto, el formato ha cambiado.

BORRADOR = "Resumen orientativo sin revisión jurídica. Consulta el texto oficial."
_RGPD = [
    ("33.1-01", "33.1", "Responsable", "Notificar la violación a la autoridad competente", "Salvo que sea improbable que entrañe riesgo; sin dilación indebida y, de ser posible, en 72 horas desde que tenga constancia."),
    ("33.1-02", "33.1", "Responsable", "Justificar el retraso en la notificación", "Si se notifica después de 72 horas."),
    ("33.2-01", "33.2", "Encargado", "Notificar la violación al responsable", "Sin dilación indebida tras tener constancia."),
    ("33.3.a-01", "33.3.a", "Responsable", "Describir la naturaleza de la violación", "Cuando proceda notificar a la autoridad."),
    ("33.3.a-02", "33.3.a", "Responsable", "Indicar las categorías de interesados afectados", "En la notificación, cuando sea posible."),
    ("33.3.a-03", "33.3.a", "Responsable", "Indicar el número aproximado de interesados afectados", "En la notificación, cuando sea posible."),
    ("33.3.a-04", "33.3.a", "Responsable", "Indicar las categorías de registros afectados", "En la notificación, cuando sea posible."),
    ("33.3.a-05", "33.3.a", "Responsable", "Indicar el número aproximado de registros afectados", "En la notificación, cuando sea posible."),
    ("33.3.b-01", "33.3.b", "Responsable", "Comunicar nombre y datos de contacto del DPD u otro punto de contacto", "En la notificación a la autoridad."),
    ("33.3.c-01", "33.3.c", "Responsable", "Describir las posibles consecuencias de la violación", "En la notificación a la autoridad."),
    ("33.3.d-01", "33.3.d", "Responsable", "Describir las medidas adoptadas o propuestas para remediar la violación", "En la notificación a la autoridad."),
    ("33.3.d-02", "33.3.d", "Responsable", "Describir las medidas para mitigar los posibles efectos negativos", "En la notificación, si procede."),
    ("33.5-01", "33.5", "Responsable", "Documentar los hechos relativos a cada violación", "Toda violación de seguridad de datos personales."),
    ("33.5-02", "33.5", "Responsable", "Documentar los efectos de cada violación", "Toda violación de seguridad de datos personales."),
    ("33.5-03", "33.5", "Responsable", "Documentar las medidas correctivas adoptadas", "Toda violación de seguridad de datos personales."),
    ("34.1-01", "34.1", "Responsable", "Comunicar la violación al interesado", "Alto riesgo probable, sin dilación indebida, salvo excepciones del art. 34.3."),
]


def _fila(req, titulo, texto, vigencia=""):
    return dict(req=req, titulo=titulo, texto=texto, vigencia=vigencia)


def rgpd():
    return [_fila(i, f"Art. {art}. {accion}", f"Sujeto: {sujeto}.\nCondición: {condicion}") for i, art, sujeto, accion, condicion in _RGPD]


def medidas_ens(bloque):
    """Medidas del anexo II en su orden. Lista vacía si el formato no es el esperado."""
    salida, actual = [], None
    for linea in bloque["texto"].splitlines():
        medida = MEDIDA.fullmatch(linea)
        if medida:
            actual = [medida[2], medida[1], []]
            salida.append(actual)
        elif GRUPO.fullmatch(linea) or (actual and actual[0] == "mp.s.4" and linea.startswith("6. ")):
            actual = None
        elif actual:
            actual[2].append(linea)
    codigos = [c for c, _, _ in salida]
    if len(codigos) < MINIMO_MEDIDAS or len(set(codigos)) != len(codigos):
        return []
    return [_fila(codigo, f"{codigo} {titulo}", "\n".join(texto), bloque["vigencia"]) for codigo, titulo, texto in salida]


def de_boe(norma, bloques):
    """Devuelve (requisitos, aviso). Un requisito por artículo, disposición o anexo."""
    salida, aviso = [], ""
    for id_, b in bloques.items():
        anexo = b["titulo"].upper().startswith("ANEXO")
        if b["tipo"] not in ("precepto", "anexo") and not anexo:
            continue
        if norma == "ENS" and b["titulo"].upper() == "ANEXO II":
            medidas = medidas_ens(b)
            if medidas:
                salida += medidas
                continue
            aviso = "No se han podido separar las medidas del anexo II: puede haber cambiado el formato del BOE. Se muestra el anexo entero."
        primera, _, resto = b["texto"].partition("\n")
        if primera.casefold().startswith(b["titulo"].casefold()):
            titulo, texto = primera.rstrip("."), resto
        else:
            titulo, texto = b["titulo"], b["texto"]
        if SIN_CONTENIDO.fullmatch(texto.partition("\n")[0]):
            continue
        salida.append(_fila(id_, titulo[:200], texto or primera, b["vigencia"]))
    return salida, aviso
