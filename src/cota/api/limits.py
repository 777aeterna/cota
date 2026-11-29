"""Límites del servidor: tiempo de cálculo, tamaño y frecuencia de pedidos, y host admitido.

Se configuran con variables de entorno:
COTA_TIMEOUT_S (20), COTA_WORKERS (2), COTA_RATE_LIMIT (300 por minuto y por IP; 0 lo desactiva)
y COTA_ALLOWED_HOSTS (localhost,127.0.0.1,[::1]; "*" admite cualquiera).
"""

from __future__ import annotations

import atexit
import multiprocessing
import os
import threading
import time
from collections.abc import Callable
from typing import Any

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

MAX_BODY = 10_000_000
_ARRANQUE_MAX_S = 60.0


class ServidorOcupado(Exception):
    """No hay un trabajador libre dentro del tiempo de espera."""


# --- Tiempo de cálculo ---
# Un hilo atascado en SymPy no se puede interrumpir; un proceso sí se puede terminar.


def _bucle(conexion: Any) -> None:
    import cota.core.fitting  # noqa: F401  (se importa antes de empezar a medir el tiempo)
    import cota.core.propagation  # noqa: F401

    conexion.send(("listo", None))
    while True:
        try:
            funcion, args, kwargs = conexion.recv()
        except (EOFError, OSError):
            return
        try:
            respuesta = ("ok", funcion(*args, **kwargs))
        except ValueError as exc:
            respuesta = ("valor", str(exc))
        except Exception as exc:  # se informa al proceso principal
            respuesta = ("error", type(exc).__name__)
        conexion.send(respuesta)


class _Trabajador:
    def __init__(self) -> None:
        contexto = multiprocessing.get_context("spawn")
        self.conexion, hijo = contexto.Pipe()
        self.proceso = contexto.Process(target=_bucle, args=(hijo,), daemon=True)
        self.proceso.start()
        hijo.close()
        try:
            if not self.conexion.poll(_ARRANQUE_MAX_S):
                raise RuntimeError("El proceso de cálculo no arrancó.")
            self.conexion.recv()
        except BaseException:
            self.terminar()
            raise

    def terminar(self) -> None:
        self.proceso.kill()
        self.proceso.join(5)
        self.conexion.close()


_libres: list[_Trabajador] = []
_cerrojo = threading.Lock()
_cupos = threading.BoundedSemaphore(max(1, int(os.environ.get("COTA_WORKERS", "2"))))


def run_limited(funcion: Callable[..., Any], *args: Any, timeout: float | None = None, **kwargs: Any) -> Any:
    """Ejecuta `funcion` en un proceso aparte y lo termina si supera el tiempo máximo."""
    limite = float(os.environ.get("COTA_TIMEOUT_S", "20")) if timeout is None else timeout
    if not _cupos.acquire(timeout=limite):
        raise ServidorOcupado("El servidor está ocupado; intente de nuevo en unos segundos.")
    try:
        with _cerrojo:
            trabajador = _libres.pop() if _libres else None
        if trabajador is None or not trabajador.proceso.is_alive():
            trabajador = _Trabajador()
        reutilizable = False
        try:
            trabajador.conexion.send((funcion, args, kwargs))
            if not trabajador.conexion.poll(limite):
                raise ValueError(f"El cálculo superó el tiempo máximo de {limite:g} s; simplifique la expresión.")
            try:
                estado, dato = trabajador.conexion.recv()
            except (EOFError, OSError) as exc:
                raise ValueError("El cálculo se interrumpió (posible falta de memoria).") from exc
            reutilizable = True
        finally:
            if reutilizable:
                with _cerrojo:
                    _libres.append(trabajador)
            else:
                trabajador.terminar()
    finally:
        _cupos.release()
    if estado == "ok":
        return dato
    if estado == "valor":
        raise ValueError(dato)
    raise ValueError(f"No se pudo completar el cálculo ({dato}).")


@atexit.register
def _cerrar() -> None:
    with _cerrojo:
        while _libres:
            _libres.pop().terminar()


# --- Pedidos ---


def _nombre_host(valor: str) -> str:
    if valor.startswith("["):
        return valor.split("]")[0] + "]"
    return valor.split(":")[0]


class ProteccionMiddleware:
    """Rechaza hosts ajenos (DNS rebinding), cuerpos enormes y exceso de pedidos a la API."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app
        admitidos = os.environ.get("COTA_ALLOWED_HOSTS", "localhost,127.0.0.1,[::1]")
        self.hosts = {h.strip().lower() for h in admitidos.split(",") if h.strip()}
        self.por_minuto = int(os.environ.get("COTA_RATE_LIMIT", "300"))
        self.ventana = 0
        self.pedidos: dict[str, int] = {}

    def _excede_frecuencia(self, ip: str) -> bool:
        if self.por_minuto <= 0:
            return False
        ventana = int(time.monotonic() // 60)
        if ventana != self.ventana:
            self.ventana = ventana
            self.pedidos.clear()
        self.pedidos[ip] = self.pedidos.get(ip, 0) + 1
        return self.pedidos[ip] > self.por_minuto

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def rechazar(codigo: int, detalle: str) -> None:
            await JSONResponse({"detail": detalle}, status_code=codigo)(scope, receive, send)

        cabeceras = dict(scope["headers"])
        host = _nombre_host(cabeceras.get(b"host", b"").decode("latin-1").lower())
        if "*" not in self.hosts and host not in self.hosts:
            await rechazar(400, "Host no admitido (ver COTA_ALLOWED_HOSTS).")
            return
        cliente = scope.get("client")
        if scope["path"].startswith("/api/") and self._excede_frecuencia(cliente[0] if cliente else ""):
            await rechazar(429, "Demasiados pedidos; espere un minuto.")
            return

        # Se lee el cuerpo completo antes de pasarlo: así el límite vale también sin Content-Length.
        mensajes: list[Message] = []
        total = 0
        while True:
            mensaje = await receive()
            mensajes.append(mensaje)
            total += len(mensaje.get("body", b""))
            if total > MAX_BODY:
                await rechazar(413, "El pedido es demasiado grande.")
                return
            if mensaje["type"] != "http.request" or not mensaje.get("more_body", False):
                break

        async def repetir() -> Message:
            return mensajes.pop(0) if mensajes else await receive()

        await self.app(scope, repetir, send)
