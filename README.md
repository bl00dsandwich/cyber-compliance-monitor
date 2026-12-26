# LexMon

*Como un monitor de procesos, pero para normas.*

Avisa de los cambios en las normas que elijas. Sin instalación, sin cuenta y sin enviar datos de tu organización.

> 🎄 **¡Felices fiestas!**
>
> Este es mi regalo para quienes pasáis el año entre auditorías, parches y correos que empiezan por «es urgente».
> Que en 2027 los únicos cambios sin leer sean los de LexMon, que las copias de seguridad se restauren a la primera
> y que nadie despliegue en viernes.
>
> Un abrazo, y gracias por estar ahí.

![Árbol de normas y, debajo, las publicaciones que les afectan](capturas/cambios.jpg)

*Las capturas muestran publicaciones reales del BOE. Las evaluaciones, las notas y el aviso sin leer son de ejemplo.*

## Uso

1. Extrae todo el ZIP y abre `Iniciar.cmd`. Necesita Python 3.10 o posterior, sin paquetes adicionales.
2. Marca las normas que te afectan. Al marcar o desmarcar una, cambian también las que dependen de ella; para actuar sobre una sola, usa el botón derecho. Con Mayús se marcan varias seguidas.
   Si no sabes por dónde empezar, usa **Filtro > Según mi organización**.
3. Pulsa **Consultar ahora**.

La primera consulta muestra lo publicado desde enero del año pasado (o las últimas noticias de cada organismo), marcado como **Anterior a tu vigilancia**. Las siguientes avisan de lo que cambie. Al abrirse, LexMon consulta solo si hoy aún no lo ha hecho o si hay normas vigiladas sin datos o con error. Para cerrar, usa **Archivo > Salir**.

Si ya vigilas alguna norma, la ventana se abre mostrando solo las vigiladas; con **Ver todas** añades más. LexMon recuerda el orden, las columnas, el panel y su altura, y si prefieres otra vista, la última que elijas en el desplegable.

La ventana funciona como un explorador de procesos:

- **Árbol:** cada norma, con su desarrollo y sus guías debajo. La relación es orientativa. Pulsa una columna para ordenar; la tercera pulsación vuelve al árbol.
- **Colores:** verde, cambios sin leer; rojo, error en la fuente; amarillo, requisitos por revisar; azul, vigilada. Están en Ayuda > Colores.
- **Panel inferior:** cambios o requisitos de la norma elegida, o las acciones pendientes de todas.
- **Barra inferior:** pulsa los cambios sin leer, lo pendiente de revisar o una fuente con error para ver solo las normas afectadas.
- **Columnas:** elígelas en **Ver > Columnas** o con el botón derecho en la cabecera.
- **Doble clic:** propiedades y nota de la norma.
- **Teclado:** flechas, Espacio para vigilar, Intro para Propiedades y F5 para consultar.

| Archivo | Para qué sirve |
|---|---|
| `Iniciar.cmd` | Abre la aplicación |
| `Portable.cmd` | Guarda los datos en la carpeta `datos`, junto al programa. Desde entonces la usan todos los `.cmd` |
| `Actualizar.cmd` | Consulta sin abrir ventanas, para el Programador de tareas |
| `Diagnostico.cmd` | Comprueba Python y la conexión con cada fuente |

## Qué vigila

| Fuente | Qué compara |
|---|---|
| BOE | Diario (secciones I y III), normas que afectan a cada norma y texto consolidado, artículo por artículo |
| Unión Europea | Modificaciones, derogaciones, correcciones y nuevas versiones consolidadas, según la Oficina de Publicaciones. No compara el texto |
| NIST | Noticias que citan cada publicación |
| ENISA, AEPD, EDPB | Todas las noticias nuevas |
| Portal del ENS | Todas sus novedades |
| CCN | Noticias de su web que anuncian guías CCN-STIC nuevas o actualizadas. No todas se anuncian: revisa el listado de vez en cuando |
| OWASP ASVS, CIS Controls | Número de versión publicado |
| Marcos de la biblioteca | Si CISO Assistant publica otra versión del archivo |

ISO, UNE y OWASP SAMM aparecen como **solo enlace**: no se vigilan.

## Filtro según tu organización (opcional)

Describe tu organización en una pantalla y el árbol mostrará solo lo que conviene mirar primero, con el motivo: **Probable**, **Comprobar** o **Guía**. No marca nada por ti: decide norma a norma o pulsa **Vigilar las probables**. Cambiar las respuestas nunca deja de vigilar una norma.

Es orientativo y puede no incluir normas que te afecten. Para ver el catálogo completo, pulsa **Ver todas**. Las respuestas se guardan en tu equipo y se incluyen al exportar todo en JSON.

## Filtro por países

**Filtro > Por países** muestra solo las normas y los marcos de los países que elijas. Se combina con el filtro de tu organización. Al marcar un Estado de la Unión Europea se propone también la normativa europea.

Solo se vigilan en su fuente oficial las leyes de España y de la Unión Europea. De los demás países hay guías y marcos en la biblioteca, no toda su legislación. No incluye sentencias.

![Selección de países](capturas/paises.jpg)

## Biblioteca de marcos (opcional)

El botón **Biblioteca** ofrece 259 marcos de controles de 33 países o ámbitos: NIST, ISO 27001, DORA, NIS 2, CIS, ANSSI, BSI y otros. Proceden del proyecto abierto [CISO Assistant](https://github.com/intuitem/ciso-assistant-community), de intuitem. LexMon solo incluye el índice: marca los que quieras, o todos los que se ven con la casilla de la cabecera, y pulsa **Descargar seleccionados**.

- Al descargarlo, aparece en el árbol, queda vigilado y se evalúa en **Requisitos**. Se usa la traducción al español si el marco la tiene.
- Si se publica otra versión, recibes un aviso. Con **Norma > Actualizar marco** ves qué requisitos evaluados han cambiado.
- **Norma > Quitar marco** lo elimina y conserva tus evaluaciones.
- No son textos oficiales. El proyecto usa la licencia AGPL v3 y cada marco conserva los derechos de su autor: comprueba que puedes usarlo, sobre todo los de ISO, CIS o PCI.
- El índice no se actualiza solo: los marcos que el proyecto añada llegarán con una nueva edición de LexMon.

![Biblioteca con varios marcos seleccionados](capturas/biblioteca.jpg)

## Requisitos (opcional)

Selecciona una norma y pulsa **Requisitos** para ver qué exige y anotar cómo la cumples. Si aún no están, un botón los descarga del BOE o de la biblioteca; no hace falta vigilar la norma. Cada requisito admite un grado de implantación (N, P, L, F o No aplica) y una nota con evidencias. Si cambia su texto oficial, pasa a **Revisar** y muestra la diferencia; tu evaluación se conserva.

Para ir rápido, cambia el grado directamente en la lista, o abre un requisito y usa **Guardar y siguiente** (Ctrl+Intro), que recorre los que muestra el filtro. Si cierras con algo sin guardar, LexMon pregunta antes. La columna **Evaluados** cuenta los que ya tienen grado, no los que se cumplen.

- **BOE:** un requisito por artículo, disposición o anexo, con el texto oficial. Los que no tienen contenido vigente se omiten.
- **ENS:** además, las medidas del anexo II una a una.
- **RGPD:** solo los artículos 33 y 34, en resúmenes orientativos sin revisión jurídica. No detecta cambios en su texto.
- **Marcos de la biblioteca:** todos sus controles evaluables.
- **Resto:** sin requisitos.

### Plan de acción

En la ficha de cada requisito puedes apuntar qué hay que hacer, quién y para cuándo. El panel **Pendientes** reúne las acciones de todas las normas, por fecha y con las vencidas en rojo; busca por responsable para ver las de una persona y expórtalas a CSV. Al marcar una acción como **Hecha** sale de la lista, pero el grado no cambia solo: actualízalo tú.

LexMon no envía avisos ni correos. Las vencidas se ven al abrirlo, en la barra inferior.

### Similares en otros marcos

Al abrir un requisito de un marco de la biblioteca, la ficha muestra los que se le parecen en los demás marcos que tengas, con el grado que les pusiste. Un clic los abre y **Volver** te devuelve al de partida. La primera vez, pulsa **Descargar equivalencias**.

- Las tablas son de CISO Assistant y cubren 66 de los 259 marcos; las más completas son las de ISO 27001:2022. Solo se usan las que relacionan dos marcos directamente: LexMon no las encadena ni busca parecidos por su cuenta.
- La mayoría solo indica que dos requisitos coinciden en parte. Cumplir uno no garantiza cumplir el otro, así que las evaluaciones no se copian.
- El ENS solo tiene tabla con el marco de Cisco, y es muy genérica. Su correspondencia con ISO 27001 está en la guía CCN-STIC 825, que LexMon no incluye. El RGPD y el texto de la directiva NIS 2 no tienen; los requisitos técnicos de NIS 2 (Reglamento 2024/2690) sí.
- Al actualizar un marco se borran sus tablas, por si han cambiado, y se pueden volver a descargar.

No todos los artículos contienen obligaciones, ni cada uno equivale a una sola. La escala es una adaptación de ISO/IEC 33020 y no implica conformidad con ella. El programa no calcula un porcentaje de cumplimiento.

![Medidas del ENS con su grado de implantación y sus evidencias](capturas/requisitos.jpg)

## Línea de comandos

```
Actualizar.cmd --csv cambios.csv --html informe.html
Iniciar.cmd --json todo.json
```

Opciones: `--actualizar`, `--diagnostico`, `--csv`, `--requisitos`, `--html`, `--json`, `--datos CARPETA`, `--sin-abrir`. Las rutas relativas parten de la carpeta del programa.

Códigos de salida: `0` correcto, `1` error de arranque, `2` alguna fuente con error, `3` ya estaba abierto.

Consulta diaria a las 9:00 (ajusta la ruta):

```
schtasks /create /tn LexMon /sc daily /st 09:00 /tr "\"C:\Utilidades\LexMon\Actualizar.cmd\""
```

## Datos y red

- Los datos se guardan en `%LOCALAPPDATA%\LexMon` o en `datos`, si existe esa carpeta. Para desinstalar, borra la carpeta del programa y la de datos.
- Solo escucha en `127.0.0.1`.
- Se conecta por HTTPS a `www.boe.es`, `publications.europa.eu`, `csrc.nist.gov`, `www.enisa.europa.eu`, `www.aepd.es`, `www.edpb.europa.eu`, `ens.ccn.cni.es`, `www.ccn.cni.es`, `asvs.owasp.org` y `www.cisecurity.org`. Si usas la biblioteca, también a `api.github.com` y `raw.githubusercontent.com`. Usa el proxy del sistema.
- Las peticiones no incluyen el nombre de la organización, las respuestas del filtro, las notas ni las evaluaciones. Cada fuente sí puede ver qué normas se consultan.

## Límites

- Ayuda a detectar cambios; no decide si una norma te aplica ni sustituye la revisión jurídica.
- Que no haya avisos no acredita que no haya cambios. Mira la situación de cada norma y de cada fuente al pie de la ventana.
- «Mismo tema» y «Mención en el título» son coincidencias orientativas.
- El BOE y la Unión Europea pueden tardar días en actualizar relaciones y textos consolidados.
- Los artículos muestran la última redacción publicada, que puede no estar aún en vigor. Se indica la fecha.
- Las guías CCN-STIC no vienen con LexMon ni se descargan solas: el CCN prohíbe redistribuirlas y su listado rechaza a los programas. Se abren en el navegador.
- El filtro web de tu red puede bloquear alguna fuente. En ese caso aparece con error; pide a quien lo gestione que la permita.
- Las páginas de noticias pueden cambiar de formato. En ese caso la fuente aparece con error.
- Si pasan más de 30 días sin consultar, el diario del BOE solo se revisa en los últimos 30. Se avisa.

## Pruebas

`py -3 -m unittest -v`. No necesitan conexión.

## Licencia

Apache 2.0. Consulta `LICENSE` y, sobre los contenidos de terceros, `LICENSING.md`.
