"use strict";
// Filtro según la organización. Orienta sobre qué mirar primero: no decide si una norma se aplica.
const PREGUNTAS = {
  sector: [["", "Otro o sin indicar", ""],
    ["publica", "Administración y entidades públicas", "Público y social"], ["educ", "Educación", "Público y social"], ["invest", "Investigación", "Público y social"],
    ["social", "Servicios sociales y dependencia", "Público y social"], ["ong", "Asociaciones, fundaciones y ONG", "Público y social"],
    ["salud", "Sanidad y farmacias", "Salud"], ["farma", "Industria farmacéutica y productos sanitarios", "Salud"],
    ["fin", "Banca, inversión y pagos", "Finanzas"], ["seguros", "Seguros", "Finanzas"],
    ["tic", "Servicios de TI, nube y ciberseguridad", "Tecnología"], ["soft", "Desarrollo de software", "Tecnología"], ["telecom", "Telecomunicaciones e infraestructura digital", "Tecnología"],
    ["energia", "Energía", "Energía, agua y transporte"], ["agua", "Agua y saneamiento", "Energía, agua y transporte"], ["residuos", "Gestión de residuos", "Energía, agua y transporte"],
    ["transporte", "Transporte y logística", "Energía, agua y transporte"], ["correos", "Mensajería y paquetería", "Energía, agua y transporte"],
    ["industria", "Maquinaria, electrónica, equipos eléctricos y vehículos", "Industria y campo"], ["quimica", "Química", "Industria y campo"], ["alimentacion", "Alimentación y bebidas", "Industria y campo"],
    ["espacio", "Espacio", "Industria y campo"], ["otraind", "Otra industria", "Industria y campo"], ["agro", "Agricultura, ganadería y pesca", "Industria y campo"],
    ["comercio", "Comercio", "Comercio y servicios"], ["hostel", "Hostelería y turismo", "Comercio y servicios"], ["obra", "Construcción", "Comercio y servicios"], ["inmo", "Inmobiliario", "Comercio y servicios"],
    ["despacho", "Abogacía, asesoría fiscal, auditoría y notaría", "Comercio y servicios"], ["prof", "Consultoría y otros servicios profesionales", "Comercio y servicios"],
    ["seguridad", "Seguridad privada", "Comercio y servicios"], ["medios", "Medios, edición y cultura", "Comercio y servicios"], ["juego", "Juego y apuestas", "Comercio y servicios"]],
  plantilla: [["", "Sin indicar"], ["p0", "Sin personal contratado"], ["p1", "De 1 a 49 personas"], ["p50", "50 personas o más"]],
  casillas: [
    ["es", "Tiene actividad en España"],
    ["datos", "Trata datos de clientes, usuarios u otras personas"],
    ["admin", "Vende o presta servicios al sector público"],
    ["banca", "Presta servicios TIC a entidades financieras"],
    ["critico", "Ha sido designada operador crítico o de servicios esenciales"],
    ["nube", "Ofrece a terceros nube, alojamiento o servicios de TI gestionados"],
    ["plataforma", "Publica contenidos u ofertas de terceros"],
    ["software", "Vende software o productos con conexión digital"],
    ["interno", "Desarrolla software para uso propio o por encargo"],
    ["programa", "Desarrolla o vende programas de facturación"],
    ["factura", "Emite facturas"],
    ["b2b", "Vende a empresas o profesionales"],
    ["b2c", "Vende a particulares"],
    ["web", "Tiene web comercial o envía publicidad electrónica"],
    ["tienda", "Vende por internet a particulares"],
    ["ia", "Usa o desarrolla inteligencia artificial"],
    ["firma", "Usa o presta firma, sello o identidad electrónica"],
    ["clinica", "Atiende a pacientes o gestiona historias clínicas"],
    ["medico", "Fabrica o distribuye productos sanitarios, incluido software"],
  ],
};
// [código, nombre, grupo]. «UE» son las normas europeas; «INT», los estándares y marcos de organizaciones y empresas.
const PAISES = [["ES", "España", "Unión Europea"], ["UE", "Normas de la Unión Europea", "Unión Europea"], ["DE", "Alemania", "Unión Europea"], ["BE", "Bélgica", "Unión Europea"], ["CZ", "Chequia", "Unión Europea"],
  ["DK", "Dinamarca", "Unión Europea"], ["EE", "Estonia", "Unión Europea"], ["FR", "Francia", "Unión Europea"], ["HU", "Hungría", "Unión Europea"], ["IT", "Italia", "Unión Europea"], ["LT", "Lituania", "Unión Europea"], ["NL", "Países Bajos", "Unión Europea"],
  ["GB", "Reino Unido", "Resto de Europa"], ["CH", "Suiza", "Resto de Europa"], ["TR", "Turquía", "Resto de Europa"],
  ["CA", "Canadá", "América"], ["CL", "Chile", "América"], ["CO", "Colombia", "América"], ["CR", "Costa Rica", "América"], ["US", "Estados Unidos", "América"], ["DO", "República Dominicana", "América"], ["UY", "Uruguay", "América"],
  ["DZ", "Argelia", "África"], ["BJ", "Benín", "África"], ["MA", "Marruecos", "África"], ["TN", "Túnez", "África"],
  ["SA", "Arabia Saudí", "Asia y Oceanía"], ["AU", "Australia", "Asia y Oceanía"], ["CN", "China", "Asia y Oceanía"], ["KR", "Corea del Sur", "Asia y Oceanía"], ["IN", "India", "Asia y Oceanía"], ["NZ", "Nueva Zelanda", "Asia y Oceanía"],
  ["INT", "Internacional y privado (ISO, OWASP, CIS…)", "Sin país"]];
// Marco de la biblioteca con los controles de cada norma o guía que LexMon no puede descargar por sí mismo.
const CONTROLES = {"NIS2": "nis2-directive", "NIS-IT": "annex-nis2-regulation--2024-2690-with-technical-implementation-guidance-by-enisa", "DORA": "dora", "CRA": "cra-regulation-manufacturers", "CER": "cer-directive", "RGPD": "gdpr", "IA": "ai-act",
  "NIST-CSF": "nist-csf-2.0", "NIST-53": "nist-sp-800-53-rev5", "NIST-218": "nist-ssdf-1.1", "ASVS": "owasp-asvs-5.0.0", "SAMM": "owasp-samm-2.2",
  "ISO-27001": "iso27001-2022", "ISO-27017": "iso27017-2026", "ISO-27018": "iso27018-2025", "ISO-27701": "iso27701-2025", "ISO-22301": "iso22301-2019", "ISO-42001": "iso42001-2023"};
// Sectores que equivalen a otra respuesta. «esencial» reúne los de los anexos de NIS 2 que no tienen regla propia.
const IMPLICA = {tic: ["nube"], soft: ["interno"], ...Object.fromEntries(["energia", "agua", "residuos", "transporte", "correos", "telecom", "industria", "quimica", "alimentacion", "espacio", "invest", "farma"].map(s => [s, ["esencial"]]))};
const NIVELES = {3: "Probable", 2: "Comprobar", 1: "Guía"};
// [norma, nivel, condición, motivo]. Para cada norma vale la primera regla que se cumpla.
const REGLAS = (() => {
  const hay = (...k) => r => k.some(x => r.has(x));
  const es = (...k) => r => r.has("es") && k.some(x => r.has(x));
  const sinPlantilla = r => !["p0", "p1", "p50"].some(x => r.has(x));
  const desarrolla = ["software", "programa", "interno"];
  return [
    ["RGPD", 3, hay("datos", "clinica"), "tratas datos de personas"],
    ["RGPD", 3, hay("p1", "p50", "publica"), "tratas datos de tu personal o de la ciudadanía"],
    ["RGPD", 3, hay("salud", "educ", "social", "fin", "seguros", "telecom", "seguridad"), "tu actividad implica tratar datos de personas"],
    ["RGPD", 2, sinPlantilla, "confirma si tratas datos de personas"],
    ["LOPDGDD", 3, es("fin", "seguros", "salud", "educ", "energia", "telecom", "seguridad", "juego"), "tratas datos de personas; mira si necesitas delegado de protección de datos (art. 34)"],
    ["LOPDGDD", 3, es("datos", "clinica", "p1", "p50", "publica"), "tratas datos de personas en España"],
    ["LOPDGDD", 2, r => r.has("es") && sinPlantilla(r), "confirma si tratas datos de personas en España"],
    ["ENS", 3, es("publica"), "eres sector público"],
    ["ENS", 2, es("admin"), "trabajas para el sector público; mira los pliegos"],
    ["LCSP", 3, es("publica"), "eres sector público"],
    ["LCSP", 2, es("admin"), "contratas con el sector público"],
    ["LPAC", 3, es("publica"), "eres sector público"],
    ["NIS2", 2, hay("esencial", "salud", "fin", "publica", "critico"), "tu sector puede estar incluido, según tamaño y excepciones"],
    ["NIS2", 2, hay("nube", "plataforma"), "ofreces servicios digitales, según tamaño y excepciones"],
    ["NIS-IT", 2, hay("nube", "plataforma"), "ofreces servicios digitales; mira si tu tipo está incluido"],
    ["RDL12", 2, es("critico"), "prestas servicios esenciales; confirma su vigencia"],
    ["RDL12", 2, es("nube", "plataforma"), "ofreces servicios digitales; confirma su vigencia"],
    ["RD43", 2, es("critico", "nube", "plataforma"), "desarrolla el Real Decreto-ley 12/2018"],
    ["DORA", 3, hay("fin", "seguros"), "eres entidad financiera o aseguradora"],
    ["DORA", 2, hay("banca"), "prestas servicios TIC a entidades financieras"],
    ["CRA", 2, hay("software", "programa"), "vendes productos con elementos digitales"],
    ["CRA", 2, hay("industria"), "mira si tus productos se conectan a otros equipos o redes"],
    ["CER", 2, hay("critico"), "has sido designada operador crítico o esencial"],
    ["PIC", 2, es("critico"), "has sido designada operador crítico o esencial"],
    ["PIC-RD", 2, es("critico"), "has sido designada operador crítico o esencial"],
    ["IA", 2, hay("ia"), "usas o desarrollas IA; depende del uso y de tu papel"],
    ["DATOS", 2, hay("nube"), "ofreces servicios en la nube"],
    ["DATOS", 2, hay("software"), "puedes vender productos conectados"],
    ["DSA", 2, hay("nube", "plataforma"), "puedes ser prestador intermediario"],
    ["EIDAS", 2, hay("firma", "publica"), "usas o debes admitir identificación o firma electrónica"],
    ["EIDAS", 2, hay("fin", "telecom"), "tu sector puede tener que admitir la cartera de identidad digital"],
    ["EIDAS2", 2, hay("firma", "publica"), "introduce la cartera de identidad digital"],
    ["EIDAS2", 2, hay("fin", "telecom"), "tu sector puede tener que admitir la cartera de identidad digital"],
    ["LSSI", 3, es("web", "tienda"), "tienes actividad comercial por internet"],
    ["LSSI", 2, es("nube", "plataforma"), "ofreces servicios digitales"],
    ["SIF", 3, es("programa"), "desarrollas o vendes programas de facturación"],
    ["SIF", 2, es("factura"), "facturas en España; depende de tu régimen tributario"],
    ["HAC", 3, es("programa"), "desarrollas o vendes programas de facturación"],
    ["B2B", 2, r => r.has("es") && (r.has("programa") || r.has("factura") && r.has("b2b")), "hay facturación entre empresas en España"],
    ["FAC", 3, es("factura"), "emites facturas en España"],
    ["FAC", 2, es("programa"), "tus programas deben permitir cumplirlo"],
    ["ET", 2, r => r.has("es") && r.has("publica") && !r.has("p0"), "se aplica al personal laboral"],
    ["ET", 3, es("p1", "p50"), "tienes personal en España"],
    ["ET", 2, r => r.has("es") && sinPlantilla(r), "confirma si tienes personal en España"],
    ["PRL", 3, es("p1", "p50"), "tienes personal en España"],
    ["PRL", 2, r => r.has("es") && sinPlantilla(r), "confirma si tienes personal en España"],
    ["IGUAL", 2, es("publica"), "hay reglas propias para el sector público"],
    ["IGUAL", 3, es("p50"), "tienes 50 personas o más"],
    ["IGUAL", 2, es("p1"), "puede exigirlo tu convenio"],
    ["CANAL", 3, es("publica"), "eres sector público"],
    ["CANAL", 3, es("p50"), "tienes 50 personas o más"],
    ["CANAL", 2, es("fin", "seguros", "transporte", "energia", "despacho", "inmo", "juego"), "tu sector puede estar obligado con cualquier plantilla"],
    ["CONSUMO", 3, es("b2c", "tienda"), "vendes a particulares"],
    ["ACC", 2, es("fin", "transporte", "telecom", "medios"), "tu sector tiene servicios incluidos, si atiendes a particulares"],
    ["ACC", 2, es("b2c", "tienda"), "solo incluye algunos productos y servicios"],
    ["PACIENTE", 3, es("clinica"), "gestionas historias clínicas"],
    ["PACIENTE", 2, es("salud"), "trabajas en el sector sanitario"],
    ["MDR", 2, hay("medico", "farma"), "fabricas o distribuyes productos sanitarios"],
    ["CCN-800", 1, es("publica", "admin"), "ayuda a aplicar el ENS"],
    ["CCN-STIC", 1, es("publica", "admin"), "ayudan a aplicar el ENS"],
    ["AEPD-G", 1, es("datos", "clinica", "p1", "p50", "publica", "salud", "educ", "fin", "seguros"), "criterios sobre protección de datos"],
    ["EDPB-G", 1, hay("datos", "clinica"), "criterios europeos sobre protección de datos"],
    ["ENISA-G", 1, hay("nube", "plataforma", "software", "critico", "esencial"), "orientaciones sobre NIS 2 y ciberresiliencia"],
    ["ISO-27001", 1, hay("admin", "banca", "nube"), "suelen pedirla los clientes"],
    ["ISO-27017", 1, hay("nube"), "controles para servicios en la nube"],
    ["ISO-27018", 1, r => r.has("nube") && r.has("datos"), "datos personales en la nube"],
    ["ISO-20000-1", 1, hay("nube"), "gestión de servicios de TI"],
    ["ISO-22301", 1, hay("critico", "esencial", "fin", "seguros", "salud"), "continuidad de la actividad"],
    ["ISO-29147", 1, hay("software", "programa"), "gestión de vulnerabilidades de tus productos"],
    ["ISO-30111", 1, hay("software", "programa"), "gestión de vulnerabilidades de tus productos"],
    ["ASVS", 1, hay(...desarrolla), "desarrollas software"],
    ["SAMM", 1, hay(...desarrolla), "desarrollas software"],
    ["NIST-218", 1, hay(...desarrolla), "desarrollas software"],
    ["ISO-42001", 1, hay("ia"), "gobierno de la IA"],
  ];
})();
function sugerir(respuestas) {
  const r = new Set(respuestas.flatMap(x => [x, ...(IMPLICA[x] || [])])), salida = {};
  for (const [id, nivel, cumple, motivo] of REGLAS) if (!salida[id] && cumple(r)) salida[id] = {nivel, motivo};
  return salida;
}
// Nombre del sector elegido si el catálogo no tiene normas propias para él; si no, "".
function sectorSinNormas(respuestas) {
  const s = PREGUNTAS.sector.find(x => x[0] && respuestas.includes(x[0]));
  return s && JSON.stringify(sugerir([s[0], "es", "p1"])) === JSON.stringify(sugerir(["es", "p1"])) ? s[1] : "";
}
