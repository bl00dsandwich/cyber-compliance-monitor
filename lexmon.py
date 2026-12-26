#!/usr/bin/env python3
"""LexMon: avisa de los cambios en las normas que elijas."""
import argparse
from contextlib import contextmanager
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import platform
import secrets
import sys
import threading
import webbrowser

import fuentes
import informe
from motor import Motor

ROOT = Path(__file__).resolve().parent
ARCHIVOS = {"/": ("index.html", "text/html"), "/filtro.js": ("filtro.js", "text/javascript"),
            "/biblioteca.js": ("biblioteca.js", "text/javascript"), "/marcos.js": ("marcos.js", "text/javascript"),
            "/equivalencias.js": ("equivalencias.js", "text/javascript"),
            "/app.js": ("app.js", "text/javascript"), "/ui.css": ("ui.css", "text/css"),
            "/marca.svg": ("marca.svg", "image/svg+xml")}
MAX_CUERPO, MAX_MARCO = 256 * 1024, 16 * 1024 * 1024
CSP = "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"


def carpeta_datos():
    """Si existe la carpeta «datos» junto al programa, la edición es portable."""
    portable = ROOT / "datos"
    if portable.is_dir():
        return portable
    return Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".local" / "share") / "LexMon"


def atender(motor, accion, x):
    if accion == "estado":
        return motor.estado()
    if accion == "exportar":
        nombre, tipo, contenido = informe.exportar(motor, x["formato"], x.get("norma"))
        return dict(nombre=nombre, tipo=tipo, contenido=contenido)
    if accion == "requisitos":
        return motor.requisitos(x["id"])
    if accion == "preferencias":
        return motor.preferencias(x.get("valor"))
    if accion == "similares":
        return motor.similares(x["id"], x["req"])
    if accion == "descargar-marco":
        return motor.descargar_marco(x["archivo"])
    if accion == "evaluar":
        motor.evaluar(x["id"], x["req"], x["valor"], x["nota"], x["huella"], x.get("plan"))
    elif accion == "marcar":
        motor.marcar(x["ids"], x["vigilar"])
    elif accion == "nota":
        motor.anotar(x["id"], x["nota"])
    elif accion == "contexto":
        motor.contextualizar(x["respuestas"])
    elif accion == "paises":
        motor.elegir_paises(x["paises"])
    elif accion == "guardar-marco":
        motor.guardar_marco(x["archivo"], x["huella"], x["marco"])
    elif accion == "guardar-equivalencias":
        motor.guardar_equivalencias(x["archivo"], x["a"], x["b"], x["pares"])
    elif accion == "descargar-requisitos":
        motor.descargar_requisitos(x["id"])
    elif accion == "quitar-marco":
        motor.quitar_marco(x["id"])
    elif accion == "leer":
        motor.marcar_leidos(x["ids"], x["leido"])
    elif accion == "consultar":
        motor.iniciar_consulta()
    else:
        raise ValueError("Operación desconocida.")
    return dict(ok=True)


class Controlador(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def permitido(self):
        return self.headers.get("Host") == self.server.local and self.headers.get("Sec-Fetch-Site", "none") in ("same-origin", "none")

    def responder(self, datos, tipo="application/json", codigo=200):
        if not isinstance(datos, bytes):
            datos = json.dumps(datos, ensure_ascii=False).encode()
        self.send_response(codigo)
        for k, v in (("Content-Type", tipo + "; charset=utf-8"), ("Content-Length", str(len(datos))), ("Cache-Control", "no-store"),
                     ("Referrer-Policy", "no-referrer"), ("X-Content-Type-Options", "nosniff"), ("Content-Security-Policy", CSP)):
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(datos)

    def do_GET(self):
        if not self.permitido():
            return self.responder({}, codigo=403)
        if self.path not in ARCHIVOS:
            return self.responder({}, codigo=404)
        archivo, tipo = ARCHIVOS[self.path]
        datos = (ROOT / "interfaz" / archivo).read_bytes()
        if self.path == "/":
            datos = datos.replace(b"LOCAL_TOKEN", self.server.token.encode())
        self.responder(datos, tipo)

    def do_POST(self):
        largo = self.headers.get("Content-Length", "")
        n = int(largo) if largo.isdecimal() else 0
        cuerpo = self.rfile.read(n) if 0 < n <= (MAX_MARCO if self.path in ("/api/guardar-marco", "/api/guardar-equivalencias") else MAX_CUERPO) else b""
        if (not self.permitido() or self.headers.get("Origin") != "http://" + self.server.local
                or not secrets.compare_digest(self.headers.get("X-LexMon", "").encode(), self.server.token.encode())
                or not self.path.startswith("/api/") or self.headers.get_content_type() != "application/json"):
            return self.responder({}, codigo=403)
        try:
            if not cuerpo:
                raise ValueError("Tamaño de solicitud incorrecto.")
            x = json.loads(cuerpo)
            if self.path == "/api/salir":
                self.responder(dict(ok=True))
                threading.Thread(target=self.server.shutdown).start()
                return
            self.responder(atender(self.server.motor, self.path[5:], x))
        except ConnectionError:
            pass
        except ValueError as e:
            self.responder(dict(error=str(e)), codigo=400)
        except (TypeError, KeyError, AttributeError):
            self.responder(dict(error="Revisa los datos enviados."), codigo=400)
        except Exception as e:
            print("Error interno:", type(e).__name__, e, file=sys.stderr)
            self.responder(dict(error="No se ha podido completar la operación: " + type(e).__name__), codigo=500)


def servidor(motor, puerto=0):
    http = ThreadingHTTPServer(("127.0.0.1", puerto), Controlador)
    http.local = "127.0.0.1:" + str(http.server_address[1])
    http.token = secrets.token_urlsafe(32)
    http.motor = motor
    return http


@contextmanager
def instancia(ruta):
    """Una sola ejecución por carpeta de datos. Entrega False si ya hay otra."""
    ruta.mkdir(parents=True, exist_ok=True)
    with (ruta / "sesion.lock").open("a+b") as cerrojo:
        cerrojo.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(cerrojo.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(cerrojo, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            yield False
        else:
            yield True


def abrir(url):
    try:
        abierto = webbrowser.open(url)
    except Exception:
        abierto = False
    if not abierto:
        print("Abre esta dirección en el navegador: " + url, flush=True)


def diagnostico(datos):
    """Comprueba el equipo y cada fuente. No guarda ni modifica nada de la vigilancia."""
    print(f"Python {platform.python_version()} · {platform.platform()}\nDatos en {datos}\n")
    ayer = date.today() - timedelta(days=1)
    if ayer.weekday() == 6:
        ayer -= timedelta(days=1)  # El BOE no se publica los domingos.
    pruebas = [("BOE, diario", lambda: f"{len(fuentes.boe_sumario(ayer))} documentos del {ayer}"),
               ("BOE, relaciones", lambda: f"{len(fuentes.boe_relaciones('BOE-A-2022-7191'))} normas relacionadas con el ENS"),
               ("BOE, textos", lambda: f"{len(fuentes.boe_texto('BOE-A-2022-7191'))} bloques del ENS"),
               ("Unión Europea", lambda: f"{len(fuentes.ue_relaciones(['32016R0679'])['32016R0679'])} actos relacionados con el RGPD")]
    pruebas += [(fuentes.NOMBRES[k], lambda k=k: f"{len(fuentes.noticias(k))} noticias") for k in fuentes.NOTICIAS]
    pruebas += [(fuentes.NOMBRES[k], lambda k=k: "versión " + fuentes.version_publicada(k)) for k in fuentes.VERSIONES]
    pruebas.append(("Biblioteca de marcos", lambda: f"{len(fuentes.marcos_publicados())} archivos en CISO Assistant"))
    fallos = 0
    for nombre, prueba in pruebas:
        try:
            print(f"  CORRECTO  {nombre}: {prueba()}", flush=True)
        except Exception as e:
            fallos += 1
            print(f"  ERROR     {nombre}: {fuentes.motivo(e)}", flush=True)
    print("\nTodo correcto." if not fallos else f"\nFuentes con error: {fallos}.")
    return 2 if fallos else 0


def main():
    for salida in (sys.stdout, sys.stderr):
        if salida:
            salida.reconfigure(errors="replace")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--actualizar", action="store_true", help="consulta las normas vigiladas sin abrir la ventana y termina")
    p.add_argument("--diagnostico", action="store_true", help="comprueba el equipo y todas las fuentes")
    p.add_argument("--csv", type=Path, metavar="ARCHIVO", help="exporta los cambios a CSV y termina")
    p.add_argument("--requisitos", type=Path, metavar="ARCHIVO", help="exporta los requisitos de las normas vigiladas a CSV y termina")
    p.add_argument("--html", type=Path, metavar="ARCHIVO", help="exporta el informe a HTML y termina")
    p.add_argument("--json", type=Path, metavar="ARCHIVO", help="exporta todo a JSON y termina")
    p.add_argument("--datos", type=Path, help="carpeta de datos")
    p.add_argument("--sin-abrir", action="store_true", help="no abre el navegador")
    opt = p.parse_args()
    datos = opt.datos or carpeta_datos()
    if opt.diagnostico:
        return diagnostico(datos)
    por_lotes = opt.actualizar or opt.csv or opt.requisitos or opt.html or opt.json
    sesion = datos / "sesion.url"
    with instancia(datos) as disponible:
        if not disponible:
            url = sesion.read_text("utf-8") if sesion.exists() else ""
            if por_lotes or not url.startswith("http://127.0.0.1:"):
                print("LexMon ya está en marcha con esta carpeta de datos. Ciérralo y vuelve a intentarlo.")
                return 3
            print("LexMon ya está abierto: " + url)
            abrir(url)
            return 0
        sesion.unlink(missing_ok=True)
        motor = Motor(datos)
        if por_lotes:
            codigo = 0
            if opt.actualizar:
                motor.iniciar_consulta().join()
                estado = motor.estado()
                consulta = estado["consulta"]
                errores = [n for n in estado["normas"] if n["errores"]]
                print(f"Cambios nuevos: {consulta['nuevos']}. Normas con error: {len(errores)}.")
                for n in errores:
                    print(f"  {n['referencia']}: {'; '.join(n['errores'])}")
                if consulta.get("error"):
                    print(consulta["error"])
                codigo = 2 if errores or consulta.get("error") else 0
            for formato, ruta in (("cambios", opt.csv), ("requisitos", opt.requisitos), ("html", opt.html), ("json", opt.json)):
                if ruta:
                    informe.guardar(motor, formato, ruta)
                    print(f"Guardado {ruta}")
            return codigo
        with servidor(motor) as http:
            url = "http://" + http.local + "/"
            sesion.write_text(url, "utf-8")
            print("LexMon está en marcha: " + url + "\nPara terminar, usa Archivo > Salir en la aplicación o Ctrl+C aquí.", flush=True)
            if not opt.sin_abrir:
                threading.Thread(target=abrir, args=(url,), daemon=True).start()
            try:
                http.serve_forever()
            except KeyboardInterrupt:
                pass
        sesion.unlink(missing_ok=True)
        motor.esperar()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, OSError) as error:
        print("Error:", error, file=sys.stderr)
        raise SystemExit(1)
