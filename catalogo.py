"""Catálogo de normas y guías. Orienta sobre a quién suelen afectar; no es un dictamen."""

from urllib.parse import quote

MARCOS_WEB = "https://github.com/intuitem/ciso-assistant-community/blob/main/backend/library/libraries/"
EURLEX = "https://eur-lex.europa.eu/legal-content/ES/TXT/?uri=CELEX:"
BOE_ACT = "https://www.boe.es/buscar/act.php?id="

# id, nombre, referencia, identificador oficial, área, a quién suele afectar, dónde mirar,
# referencias que se buscan en los títulos del BOE, temas que se buscan en los títulos del BOE
LEYES = [
    ("ENS", "Esquema Nacional de Seguridad", "Real Decreto 311/2022", "BOE-A-2022-7191", "Seguridad",
     "Sector público y sus proveedores tecnológicos.", "Art. 2 y anexos I y II",
     "Real Decreto 311/2022|Esquema Nacional de Seguridad|CCN-STIC", "instrucción técnica de seguridad|instrucciones técnicas de seguridad"),
    ("NIS2", "Seguridad de redes y sistemas (NIS 2)", "Directiva (UE) 2022/2555", "32022L2555", "Seguridad",
     "Entidades de los sectores de los anexos I y II, según tamaño y excepciones.", "Arts. 2, 3, 21 y 23 y anexos I y II", "", ""),
    ("NIS-IT", "Medidas NIS 2 para servicios digitales", "Reglamento de Ejecución (UE) 2024/2690", "32024R2690", "Seguridad",
     "Nube, centros de datos, DNS, servicios gestionados y otros proveedores digitales incluidos.", "Art. 1 y anexo", "", ""),
    ("RDL12", "Seguridad de redes y sistemas", "Real Decreto-ley 12/2018", "BOE-A-2018-12257", "Seguridad",
     "Operadores de servicios esenciales y proveedores de servicios digitales.", "Ámbito de aplicación y vigencia",
     "Real Decreto-ley 12/2018", "seguridad de las redes y sistemas de información|ciberseguridad"),
    ("RD43", "Desarrollo de la seguridad de redes", "Real Decreto 43/2021", "BOE-A-2021-1192", "Seguridad",
     "Entidades sujetas al Real Decreto-ley 12/2018.", "Ámbito de aplicación y vigencia", "Real Decreto 43/2021", ""),
    ("DORA", "Resiliencia operativa digital financiera", "Reglamento (UE) 2022/2554", "32022R2554", "Seguridad",
     "Entidades financieras y sus proveedores de servicios TIC.", "Arts. 2 y 28 a 31", "", ""),
    ("CRA", "Reglamento de Ciberresiliencia", "Reglamento (UE) 2024/2847", "32024R2847", "Seguridad",
     "Fabricantes, importadores y distribuidores de productos con elementos digitales.", "Arts. 2, 3, 13, 14 y 71", "", ""),
    ("CSA", "Reglamento sobre la Ciberseguridad", "Reglamento (UE) 2019/881", "32019R0881", "Seguridad",
     "Interesados en la certificación europea de ciberseguridad.", "Marco de certificación", "", ""),
    ("EUCC", "Esquema europeo de certificación EUCC", "Reglamento de Ejecución (UE) 2024/482", "32024R0482", "Seguridad",
     "Fabricantes y compradores de productos TIC certificados.", "Ámbito y exigencias contractuales", "", ""),
    ("SOLID", "Reglamento de Cibersolidaridad", "Reglamento (UE) 2025/38", "32025R0038", "Seguridad",
     "Seguimiento del marco europeo de respuesta a incidentes.", "Ámbito de aplicación", "", ""),
    ("CER", "Resiliencia de entidades críticas", "Directiva (UE) 2022/2557", "32022L2557", "Seguridad",
     "Entidades designadas como críticas.", "Designación como entidad crítica", "", ""),
    ("PIC", "Protección de infraestructuras críticas", "Ley 8/2011", "BOE-A-2011-7630", "Seguridad",
     "Operadores designados como críticos.", "Designación y obligaciones del operador",
     "Ley 8/2011, de 28 de abril", "infraestructuras críticas|entidades críticas"),
    ("PIC-RD", "Reglamento de infraestructuras críticas", "Real Decreto 704/2011", "BOE-A-2011-8849", "Seguridad",
     "Operadores designados como críticos.", "Planes de seguridad", "Real Decreto 704/2011", ""),
    ("RGPD", "Reglamento General de Protección de Datos", "Reglamento (UE) 2016/679", "32016R0679", "Privacidad",
     "Prácticamente cualquier organización que trate datos de personas.", "Arts. 2, 3, 5, 9, 28 y 32 a 34", "", ""),
    ("LOPDGDD", "Protección de datos y derechos digitales", "Ley Orgánica 3/2018", "BOE-A-2018-16673", "Privacidad",
     "Organizaciones con actividad en España que traten datos personales.", "Arts. 2 y 34 y título X",
     "Ley Orgánica 3/2018", "protección de datos personales|derechos digitales"),
    ("IA", "Reglamento de Inteligencia Artificial", "Reglamento (UE) 2024/1689", "32024R1689", "Servicios digitales",
     "Quien desarrolla, distribuye o utiliza sistemas de IA.", "Arts. 2 a 6 y 113", "", ""),
    ("DATOS", "Reglamento de Datos", "Reglamento (UE) 2023/2854", "32023R2854", "Servicios digitales",
     "Productos conectados, servicios en la nube y sus clientes.", "Arts. 1 y 2 y capítulo VI", "", ""),
    ("DSA", "Reglamento de Servicios Digitales", "Reglamento (UE) 2022/2065", "32022R2065", "Servicios digitales",
     "Alojamiento, plataformas y otros servicios intermediarios.", "Arts. 2 y 3 y capítulo III", "", ""),
    ("EIDAS", "Identidad electrónica y servicios de confianza", "Reglamento (UE) 910/2014", "32014R0910", "Servicios digitales",
     "Uso o prestación de firma, sello e identidad electrónica.", "Ámbito y servicios de confianza", "", ""),
    ("EIDAS2", "Marco europeo de identidad digital", "Reglamento (UE) 2024/1183", "32024R1183", "Servicios digitales",
     "Quien deba aceptar o integrar carteras de identidad digital.", "Modificaciones de eIDAS", "", ""),
    ("LSSI", "Servicios de la sociedad de la información", "Ley 34/2002", "BOE-A-2002-13758", "Servicios digitales",
     "Webs, comercio electrónico y comunicaciones comerciales.", "Arts. 2 a 4, 10, 21 y 22",
     "Ley 34/2002, de 11 de julio", "servicios de la sociedad de la información"),
    ("SIF", "Sistemas informáticos de facturación", "Real Decreto 1007/2023", "BOE-A-2023-24840", "Facturación",
     "Usuarios y fabricantes de programas de facturación.", "Arts. 1 a 4 del reglamento y disposiciones finales",
     "Real Decreto 1007/2023|VERI*FACTU|Verifactu", "sistemas informáticos de facturación|registros de facturación"),
    ("HAC", "Especificaciones de los sistemas de facturación", "Orden HAC/1177/2024", "BOE-A-2024-22138", "Facturación",
     "Fabricantes de programas de facturación.", "Ámbito y especificaciones técnicas", "HAC/1177/2024", ""),
    ("B2B", "Factura electrónica entre empresas", "Real Decreto 238/2026", "BOE-A-2026-7295", "Facturación",
     "Empresas y profesionales que se facturan entre sí en España.", "Ámbito de aplicación y disposiciones finales",
     "Real Decreto 238/2026", "factura electrónica|facturación electrónica"),
    ("FAC", "Obligaciones de facturación", "Real Decreto 1619/2012", "BOE-A-2012-14696", "Facturación",
     "Quien expide facturas en España.", "Arts. 2, 6 y 8 del reglamento", "Real Decreto 1619/2012", "obligaciones de facturación"),
    ("ET", "Estatuto de los Trabajadores", "Real Decreto Legislativo 2/2015", "BOE-A-2015-11430", "Personas",
     "Empresas con personal contratado en España.", "Arts. 1 a 3", "Real Decreto Legislativo 2/2015|Estatuto de los Trabajadores",
     "salario mínimo interprofesional|registro de jornada"),
    ("PRL", "Prevención de riesgos laborales", "Ley 31/1995", "BOE-A-1995-24292", "Personas",
     "Organizaciones con personal en España.", "Arts. 3, 14 y 16", "Ley 31/1995", "prevención de riesgos laborales"),
    ("IGUAL", "Igualdad en el ámbito laboral", "Ley Orgánica 3/2007", "BOE-A-2007-6115", "Personas",
     "Empresas con personal; el plan de igualdad depende sobre todo de la plantilla.", "Arts. 45 a 49",
     "Ley Orgánica 3/2007", "planes de igualdad"),
    ("CANAL", "Protección de las personas informantes", "Ley 2/2023", "BOE-A-2023-4513", "Gobierno",
     "Sector público, empresas de 50 o más personas y supuestos sectoriales.", "Arts. 10 y 13",
     "Ley 2/2023, de 20 de febrero", "protección de las personas informantes|canal de denuncias"),
    ("LCSP", "Contratos del sector público", "Ley 9/2017", "BOE-A-2017-12902", "Gobierno",
     "Administraciones y sus contratistas.", "Arts. 2, 3, 122 y 202",
     "Ley 9/2017, de 8 de noviembre|Ley de Contratos del Sector Público", ""),
    ("LPAC", "Procedimiento administrativo común", "Ley 39/2015", "BOE-A-2015-10565", "Gobierno",
     "Administraciones públicas y quien se relaciona con ellas.", "Arts. 2, 14 y 16",
     "Ley 39/2015, de 1 de octubre", "procedimiento administrativo común"),
    ("CONSUMO", "Defensa de consumidores y usuarios", "Real Decreto Legislativo 1/2007", "BOE-A-2007-20555", "Consumo",
     "Venta de productos o servicios a particulares.", "Arts. 2, 3, 60 y 92 y siguientes",
     "Real Decreto Legislativo 1/2007", "defensa de los consumidores"),
    ("ACC", "Accesibilidad de productos y servicios", "Ley 11/2023, título I", "BOE-A-2023-11022", "Consumo",
     "Comercio electrónico, banca y otros servicios incluidos para consumidores.", "Título I y anexo I",
     "Ley 11/2023, de 8 de mayo", "requisitos de accesibilidad"),
    ("PACIENTE", "Autonomía del paciente y documentación clínica", "Ley 41/2002", "BOE-A-2002-22188", "Sanidad",
     "Centros sanitarios y quien gestione historias clínicas.", "Arts. 1, 7 y 14 a 18", "Ley 41/2002", "historia clínica"),
    ("MDR", "Productos sanitarios", "Reglamento (UE) 2017/745", "32017R0745", "Sanidad",
     "Fabricantes y distribuidores de productos sanitarios, incluido el software médico.", "Arts. 1 y 2 y anexo VIII", "", ""),
]

# id, nombre, referencia, enlace, fuente ("" = solo enlace), ámbito, expresión que se busca en las noticias
GUIAS = [
    ("NIST-CSF", "Marco de ciberseguridad", "NIST CSF 2.0", "https://www.nist.gov/cyberframework", "NIST",
     "Marco voluntario de gestión de la ciberseguridad.", r"\bcsf\b|cybersecurity framework"),
    ("NIST-53", "Controles de seguridad y privacidad", "NIST SP 800-53", "https://csrc.nist.gov/publications/detail/sp/800-53/rev-5/final", "NIST",
     "Catálogo de controles de referencia.", r"800-53(?!\d)"),
    ("NIST-207", "Arquitectura Zero Trust", "NIST SP 800-207", "https://csrc.nist.gov/publications/detail/sp/800-207/final", "NIST",
     "Diseño de arquitecturas Zero Trust.", r"800-207(?!\d)|zero trust"),
    ("NIST-218", "Desarrollo seguro (SSDF)", "NIST SP 800-218", "https://csrc.nist.gov/publications/detail/sp/800-218/final", "NIST",
     "Equipos que desarrollan software.", r"800-218(?!\d)|\bssdf\b"),
    ("ASVS", "Verificación de seguridad de aplicaciones", "OWASP ASVS", "https://asvs.owasp.org/", "ASVS",
     "Equipos que desarrollan o contratan aplicaciones.", ""),
    ("CIS", "Controles CIS", "CIS Controls", "https://www.cisecurity.org/controls", "CIS", "Lista priorizada de medidas de seguridad.", ""),
    ("ENISA-G", "Noticias de ENISA", "ENISA", "https://www.enisa.europa.eu/news", "ENISA", "Agencia de la UE para la Ciberseguridad.", ""),
    ("AEPD-G", "Noticias de la AEPD", "AEPD", "https://www.aepd.es/prensa-y-comunicacion/notas-de-prensa", "AEPD",
     "Agencia Española de Protección de Datos.", ""),
    ("EDPB-G", "Noticias del EDPB", "EDPB", "https://www.edpb.europa.eu/news/news_en", "EDPB", "Comité Europeo de Protección de Datos.", ""),
    ("CCN-STIC", "Guías CCN-STIC anunciadas por el CCN", "CCN-STIC", "https://www.ccn-cert.cni.es/es/guias-de-acceso-publico-ccn-stic/", "CCN-A",
     "Cualquier organización; en el sector público ayudan a aplicar el ENS. Avisa de las guías que el CCN anuncia en su web, no de todas las que publica.", r"\bguias?\b"),
    ("CCN-800", "Novedades y guías CCN-STIC del ENS", "CCN-STIC 800",
     "https://www.ccn-cert.cni.es/guias/guias-series-ccn-stic/800-guia-esquema-nacional-de-seguridad.html", "CCN",
     "Organizaciones sujetas al ENS. Se vigilan las novedades del Portal del ENS, no cada guía: revisa el listado de vez en cuando.", ""),
    ("SAMM", "Madurez de desarrollo seguro", "OWASP SAMM", "https://owaspsamm.org/", "", "Equipos que desarrollan software.", ""),
    ("UNE-G", "Catálogo de normas UNE", "UNE", "https://www.une.org/encuentra-tu-norma/busca-tu-norma", "", "Normalización española.", ""),
]

ISO = [
    ("27001", "ISO/IEC", "Gestión de seguridad de la información"), ("27002", "ISO/IEC", "Controles de seguridad"),
    ("27005", "ISO/IEC", "Riesgos de seguridad"), ("27017", "ISO/IEC", "Seguridad en la nube"),
    ("27018", "ISO/IEC", "Datos personales en la nube"), ("27034", "ISO/IEC", "Seguridad de aplicaciones (serie)"),
    ("27035", "ISO/IEC", "Gestión de incidentes (serie)"), ("27036", "ISO/IEC", "Seguridad con proveedores (serie)"),
    ("27701", "ISO/IEC", "Gestión de la privacidad"), ("20000-1", "ISO/IEC", "Gestión de servicios de TI"),
    ("22301", "ISO", "Continuidad de negocio"), ("42001", "ISO/IEC", "Gestión de la IA"),
    ("23894", "ISO/IEC", "Riesgos de la IA"), ("29147", "ISO/IEC", "Divulgación de vulnerabilidades"),
    ("30111", "ISO/IEC", "Tratamiento de vulnerabilidades"),
]

# Árbol de la ventana: hijo -> (padre, relación). Es una ayuda para orientarse, no una clasificación oficial.
RELACIONES = {
    "NIS-IT": ("NIS2", "Reglamento de ejecución"), "RDL12": ("NIS2", "Régimen español de la directiva NIS anterior"),
    "RD43": ("RDL12", "Desarrollo reglamentario"), "CCN-800": ("ENS", "Guías de aplicación"), "CCN-STIC": ("ENS", "Guías de seguridad"),
    "EUCC": ("CSA", "Esquema de certificación de su marco"), "ENISA-G": ("CSA", "Agencia regulada por la norma"),
    "ISO-29147": ("CRA", "Estándar relacionado"), "ISO-30111": ("CRA", "Estándar relacionado"),
    "PIC-RD": ("PIC", "Desarrollo reglamentario"), "LOPDGDD": ("RGPD", "Adaptación en España"),
    "AEPD-G": ("RGPD", "Autoridad de control española"), "EDPB-G": ("RGPD", "Comité europeo"),
    "ISO-42001": ("IA", "Estándar relacionado"), "ISO-23894": ("ISO-42001", "Estándar relacionado"),
    "EIDAS2": ("EIDAS", "Norma que la modifica"), "HAC": ("SIF", "Especificaciones técnicas"),
    "NIST-53": ("NIST-CSF", "Publicación relacionada"), "NIST-207": ("NIST-CSF", "Publicación relacionada"),
    "NIST-218": ("NIST-CSF", "Publicación relacionada"), "SAMM": ("ASVS", "Otro proyecto de OWASP"),
    **{"ISO-" + n: ("ISO-27001", "Estándar relacionado") for n in ("27002", "27005", "27017", "27018", "27034", "27035", "27036", "27701")},
}


# País o ámbito de las guías. Las normas del BOE son de España y las de EUR-Lex, de la Unión Europea; el resto, internacional.
PAISES = {"NIST-CSF": "US", "NIST-53": "US", "NIST-207": "US", "NIST-218": "US", "ENISA-G": "UE", "EDPB-G": "UE",
          "AEPD-G": "ES", "CCN-800": "ES", "CCN-STIC": "ES", "UNE-G": "ES"}


def _partes(texto):
    return [t for t in texto.split("|") if t]


def _crear():
    salida = []
    for id_, nombre, ref, oficial, area, ambito, apartado, refs, temas in LEYES:
        boe = oficial.startswith("BOE-")
        salida.append(dict(id=id_, nombre=nombre, referencia=ref, oficial=oficial, area=area, ambito=ambito,
                           apartado=apartado, url=(BOE_ACT if boe else EURLEX) + oficial, fuente="BOE" if boe else "UE",
                           referencias=_partes(refs), temas=_partes(temas), patron=""))
    for id_, nombre, ref, url, fuente, ambito, patron in GUIAS:
        salida.append(dict(id=id_, nombre=nombre, referencia=ref, oficial="", area="Guías y estándares", ambito=ambito,
                           apartado="", url=url, fuente=fuente, referencias=[], temas=[], patron=patron))
    for numero, prefijo, nombre in ISO:
        salida.append(dict(id="ISO-" + numero, nombre=nombre, referencia=prefijo + " " + numero, oficial="",
                           area="Guías y estándares", ambito="Estándar voluntario, salvo exigencia contractual.", apartado="",
                           url="https://www.iso.org/search.html?q=" + numero, fuente="", referencias=[], temas=[], patron=""))
    for n in salida:
        n["padre"], n["relacion"] = RELACIONES.get(n["id"], ("", ""))
        n["pais"] = {"BOE": "ES", "UE": "UE"}.get(n["fuente"]) or PAISES.get(n["id"], "INT")
    return salida


def marco(archivo, m):
    """Ficha de un marco descargado de la biblioteca, con los mismos campos que las demás normas."""
    return dict(id="M-" + archivo, nombre=m["nombre"], referencia=m["referencia"] or archivo, oficial="", area="Marcos descargados",
                ambito="Autor: " + m["proveedor"], apartado="", url=MARCOS_WEB + quote(archivo) + ".yaml", fuente="CISO",
                referencias=[], temas=[], patron="", padre="", relacion="", pais=m["pais"])


NORMAS = _crear()
POR_ID = {n["id"]: n for n in NORMAS}
