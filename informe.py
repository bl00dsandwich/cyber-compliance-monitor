"""Exportación a CSV, HTML y JSON."""
import csv
import io
import json
from datetime import date
from html import escape

ATRIBUCION = ("Basado en datos de la Agencia Estatal Boletín Oficial del Estado (https://www.boe.es) y de la Unión Europea "
              "(https://eur-lex.europa.eu). Los marcos descargados proceden de CISO Assistant, de intuitem, y conservan los derechos de sus autores. Los textos consolidados son informativos. La ausencia de avisos no acredita que no haya cambios.")

COL_CAMBIOS = (("Detectado", "visto"), ("Norma", "norma"), ("Tipo", "tipo"), ("Título", "titulo"), ("Fecha de publicación", "fecha"),
               ("Detalle", "detalle"), ("Enlace", "url"), ("Leído", "leido"),
               ("Anterior a la vigilancia", "previo"))
COL_NORMAS = (("Vigilada", "vigilar"), ("Norma", "nombre"), ("Referencia", "referencia"), ("Área", "area"), ("Fuente", "fuente"),
              ("Situación", "situacion"), ("Última comprobación correcta", "comprobada"), ("Sin leer", "sin_leer"), ("Requisitos evaluados", "evaluados"), ("Requisitos en total", "requisitos"), ("Requisitos por revisar", "revisar"), ("Errores", "errores"),
              ("Nota", "nota"), ("Enlace", "url"))

GRADOS = {"": "Sin evaluar", "NA": "No aplica", "N": "N · No alcanzado", "P": "P · Parcialmente alcanzado",
          "L": "L · Ampliamente alcanzado", "F": "F · Totalmente alcanzado"}
COL_EVALUADOS = (("Norma", "referencia"), ("Requisito", "titulo"), ("Implantación", "grado"), ("Hay que revisarlo", "revisar"),
                 ("Nota y evidencias", "nota"), ("Acción", "accion"), ("Responsable", "responsable"), ("Fecha límite", "limite"), ("Acción hecha", "hecha"),
                 ("Evaluado", "fecha"))
COL_PENDIENTES = (("Fecha límite", "limite"), ("Vencida", "vencida"), ("Responsable", "responsable"), ("Acción", "accion"), ("Norma", "referencia"),
                  ("Requisito", "titulo"), ("Implantación", "grado"))
COL_REQUISITOS = COL_EVALUADOS + (("Localizado en el texto actual", "localizado"), ("Código", "req"), ("Texto", "texto"))


def _texto(v):
    if isinstance(v, bool):
        return "Sí" if v else "No"
    if isinstance(v, list):
        return " | ".join(map(str, v))
    return "" if v is None else str(v)


def _csv(columnas, filas):
    def celda(v):
        t = _texto(v)
        return "'" + t if t[:1] in "=+-@\t\r" and t else t  # Evita que Excel lo interprete como fórmula.
    salida = io.StringIO()
    w = csv.writer(salida, delimiter=";", lineterminator="\r\n")
    w.writerow([c for c, _ in columnas])
    w.writerows([[celda(f.get(k)) for _, k in columnas] for f in filas])
    return salida.getvalue()


def _tabla(columnas, filas):
    if not filas:
        return "<p>Sin datos.</p>"
    def celda(f, k):
        if k == "url":
            return f'<a href="{escape(f[k])}">Abrir</a>'
        return escape(_texto(f.get(k)))
    return ("<table><thead><tr>" + "".join(f"<th>{escape(c)}</th>" for c, _ in columnas) + "</tr></thead><tbody>"
            + "".join("<tr>" + "".join(f"<td>{celda(f, k)}</td>" for _, k in columnas) + "</tr>" for f in filas) + "</tbody></table>")


def _html(estado, requisitos):
    consulta = estado["consulta"] or {}
    fuentes = [dict(fuente=k, **v) for k, v in consulta.get("fuentes", {}).items()]
    vigiladas = [n for n in estado["normas"] if n["vigilar"]]
    return ('<!doctype html><html lang="es"><head><meta charset="utf-8"><title>LexMon</title><style>'
            "body{font:14px 'Segoe UI',sans-serif;margin:24px;color:#1b2733}table{border-collapse:collapse;width:100%;margin:8px 0 24px}"
            "th,td{border:1px solid #cfd7de;padding:4px 7px;text-align:left;vertical-align:top}th{background:#eef2f5}</style></head><body>"
            f"<h1>LexMon</h1><p>Última consulta: {escape(consulta.get('fin') or 'ninguna')}</p>"
            + (f"<p><b>{escape(consulta['error'])}</b></p>" if consulta.get("error") else "")
            + "<h2>Cambios detectados</h2>" + _tabla(COL_CAMBIOS, estado["cambios"])
            + "<h2>Normas vigiladas</h2>" + _tabla(COL_NORMAS, vigiladas)
            + "<h2>Requisitos evaluados</h2>" + _tabla(COL_EVALUADOS, requisitos)
            + "<h2>Fuentes consultadas</h2>"
            + _tabla((("Fuente", "fuente"), ("Normas", "normas"), ("Con error", "con_error"), ("Avisos", "avisos")), fuentes)
            + f"<p>{escape(ATRIBUCION)}</p></body></html>")


def exportar(motor, formato, norma=None):
    """Devuelve (nombre de archivo, tipo MIME, contenido)."""
    def filas(**filtro):
        return [dict(r, **r["plan"], grado=GRADOS[r["valor"]]) for r in motor.listar_requisitos(**filtro)]
    if formato == "requisitos":
        nombre = "LexMon_requisitos" + ("_" + norma if norma else "") + ".csv"
        return nombre, "text/csv", _csv(COL_REQUISITOS, filas(ids=[norma] if norma else None))
    if formato == "pendientes":
        normas, hoy = motor.normas(), date.today().isoformat()
        return "LexMon_pendientes.csv", "text/csv", _csv(COL_PENDIENTES, [
            dict(p, referencia=normas[p["norma"]]["referencia"], grado=GRADOS[p["valor"]], vencida=bool(p["limite"]) and p["limite"] < hoy) for p in motor.pendientes()])
    estado = motor.estado()
    if formato == "cambios":
        return "LexMon_cambios.csv", "text/csv", _csv(COL_CAMBIOS, estado["cambios"])
    if formato == "normas":
        return "LexMon_normas.csv", "text/csv", _csv(COL_NORMAS, estado["normas"])
    if formato == "html":
        return "LexMon.html", "text/html", _html(estado, filas(solo_evaluados=True))
    if formato == "json":
        return "LexMon.json", "application/json", json.dumps(
            dict(estado, requisitos_evaluados=filas(solo_evaluados=True), atribucion=ATRIBUCION), ensure_ascii=False, indent=2)
    raise ValueError("Formato desconocido.")


def guardar(motor, formato, ruta):
    contenido = exportar(motor, formato)[2]
    # La marca BOM hace que Excel reconozca los acentos.
    with open(ruta, "w", encoding="utf-8-sig" if formato in ("cambios", "normas", "requisitos") else "utf-8", newline="") as f:
        f.write(contenido)
