"""
app.py
======
Punto de entrada de la aplicación.

Responsabilidades:
  1. Crea el servidor Flask y configura la clave secreta.
  2. Adjunta Flask-Login al servidor.
  3. Registra el Blueprint de autenticación (/login, /logout).
  4. Monta la app Dash sobre el mismo servidor Flask en la ruta raíz ("/").
  5. Protege todas las rutas del dashboard con un before_request hook.

Uso:
    python app.py

La aplicación queda disponible en http://127.0.0.1:8050
Credenciales por defecto: admin / password123
"""

import os
import logging
import secrets

from flask import Flask, request, redirect, url_for, jsonify
from flask_login import current_user, login_required
import dash
from dash import html

from auth import auth_bp, login_manager
from dashboard import create_layout, register_callbacks


# ── Logging ───────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


# ── Servidor Flask ────────────────────────────────────────────────────────────
server = Flask(__name__)

# Clave secreta: en producción usa siempre una variable de entorno.
# Nunca commits de un valor hardcodeado en un repositorio real.
server.secret_key = os.environ.get("SECRET_KEY", secrets.token_hex(32))


# ── Flask-Login ───────────────────────────────────────────────────────────────
login_manager.init_app(server)


# ── Blueprint de autenticación ────────────────────────────────────────────────
server.register_blueprint(auth_bp)


# ── Inicialización Dash ───────────────────────────────────────────────────────
app = dash.Dash(
    __name__,
    server=server,
    url_base_pathname="/",
    # Permite que el layout use IDs que se construyen dinámicamente en callbacks.
    suppress_callback_exceptions=True,
    meta_tags=[
        {"name": "viewport", "content": "width=device-width, initial-scale=1"},
    ],
    title="Dashboard Oaxaca",
)

# ── Layout y callbacks ────────────────────────────────────────────────────────
def serve_layout():
    """Layout dinámico: inyecta el rol del usuario autenticado en cada carga."""
    role = current_user.role if current_user.is_authenticated else "viewer"
    username = current_user.username if current_user.is_authenticated else ""
    return create_layout(role=role, username=username)


app.layout = serve_layout
register_callbacks(app)


# ── Protección del dashboard con Flask-Login ──────────────────────────────────
# Rutas que NO requieren autenticación (assets, login, etc.)
_PUBLIC_PREFIXES = (
    "/login",
    "/logout",
    "/_dash",          # internal Dash endpoints
    "/_reload-hash",   # hot-reload en modo debug
    "/assets",
    "/favicon.ico",
)


@server.before_request
def require_login() -> None:
    """
    Intercepta cada petición al servidor Flask/Dash.
    Si el usuario no está autenticado y la ruta no es pública,
    redirige a la pantalla de login.
    """
    if any(request.path.startswith(p) for p in _PUBLIC_PREFIXES):
        return  # ruta pública → dejar pasar

    if not current_user.is_authenticated:
        logger.debug("Acceso no autorizado a '%s' → redirigiendo a /login", request.path)
        return redirect(url_for("auth.login", next=request.path))


# ── Endpoints auxiliares de Flask ─────────────────────────────────────────────
@server.route("/health")
def health():
    """
    Endpoint de salud para monitoreo o load balancers.
    Devuelve 200 OK con un JSON simple.
    """
    return {"status": "ok", "app": "Dashboard Oaxaca"}, 200


@server.route("/api/me")
@login_required
def api_me():
    """Expone username y rol del usuario autenticado (para clientes o depuración)."""
    return jsonify(username=current_user.username, role=current_user.role)


# ── Entry point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    debug = os.environ.get("DEBUG", "true").lower() == "true"
    port  = int(os.environ.get("PORT", 8050))
    host  = os.environ.get("HOST", "0.0.0.0")

    logger.info("="*55)
    logger.info("  Dashboard Oaxaca arrancando…")
    logger.info("  URL  → http://127.0.0.1:%d", port)
    logger.info("  Admin  → admin   / password123")
    logger.info("  Viewer → viewer  / viewer456")
    logger.info("  Debug: %s", debug)
    logger.info("="*55)

    app.run(
        debug=debug,
        host=host,
        port=port,
    )