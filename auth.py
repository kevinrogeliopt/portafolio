"""
auth.py
=======
Autenticación con Flask-Login.

Características:
  - Usuario de prueba hardcodeado (admin / password123).
  - Contraseña almacenada como hash con werkzeug.security (no en texto plano).
  - Blueprint 'auth' con rutas /login y /logout.
  - Plantilla de login inline (sin archivos externos) con diseño oscuro.

Para producción: reemplaza _USERS con una consulta a base de datos
(SQLAlchemy, psycopg2, etc.) y lee las credenciales desde variables de entorno.
"""

from flask import Blueprint, render_template_string, request, redirect, url_for, flash
from flask_login import (
    LoginManager,
    UserMixin,
    login_user,
    logout_user,
    login_required,
)
from werkzeug.security import generate_password_hash, check_password_hash

# ── Blueprint ─────────────────────────────────────────────────────────────────
auth_bp = Blueprint("auth", __name__)

# ── LoginManager (se adjunta al servidor Flask en app.py) ────────────────────
login_manager = LoginManager()
login_manager.login_view         = "auth.login"
login_manager.login_message      = "Por favor inicia sesión para continuar."
login_manager.login_message_category = "warning"


# ── Roles ─────────────────────────────────────────────────────────────────────
ROLE_ADMIN  = "admin"
ROLE_VIEWER = "viewer"


# ── Modelo de usuario ─────────────────────────────────────────────────────────
class User(UserMixin):
    """
    Usuario en memoria.
    UserMixin provee: is_authenticated, is_active, is_anonymous, get_id().
    """

    def __init__(self, user_id: str, username: str, password_hash: str, role: str = ROLE_VIEWER):
        self.id            = user_id
        self.username      = username
        self.password_hash = password_hash
        self.role          = role

    def verify_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    def __repr__(self) -> str:
        return f"<User id={self.id} username={self.username!r}>"


# ── Registro de usuarios ──────────────────────────────────────────────────────
# Para agregar usuarios duplica la entrada con un ID único y distinto.
# Nunca guardes contraseñas en texto plano; usa generate_password_hash().
_USERS: dict[str, User] = {
    "1": User(
        user_id="1",
        username="admin",
        password_hash=generate_password_hash("password123"),
        role=ROLE_ADMIN,
    ),
    "2": User(
        user_id="2",
        username="viewer",
        password_hash=generate_password_hash("viewer456"),
        role=ROLE_VIEWER,
    ),
}

# Índice por username para la búsqueda O(1) al hacer login
_USERS_BY_NAME: dict[str, User] = {u.username: u for u in _USERS.values()}


@login_manager.user_loader
def load_user(user_id: str) -> User | None:
    """
    Callback requerido por Flask-Login.
    Se llama en cada request para reconstruir el usuario desde la sesión.
    """
    return _USERS.get(user_id)


# ── Plantilla HTML del formulario de login ────────────────────────────────────
_LOGIN_TEMPLATE = """
<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Iniciar sesión – Dashboard Oaxaca</title>
  <style>
    *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

    body {
      min-height: 100vh;
      display: flex;
      align-items: center;
      justify-content: center;
      background: linear-gradient(135deg, #0d1117 0%, #161b22 50%, #0f3460 100%);
      font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
    }

    .card {
      background: #161b22;
      border: 1px solid #30363d;
      border-radius: 16px;
      padding: 2.5rem 2rem;
      width: 100%;
      max-width: 380px;
      box-shadow: 0 24px 64px rgba(0, 0, 0, .6);
    }

    .logo { font-size: 2.2rem; margin-bottom: .5rem; display: block; }

    h1 {
      font-size: 1.4rem;
      color: #58a6ff;
      margin-bottom: .25rem;
    }

    p.sub {
      color: #8b949e;
      font-size: .85rem;
      margin-bottom: 2rem;
    }

    label {
      display: block;
      font-size: .78rem;
      font-weight: 600;
      color: #8b949e;
      margin-bottom: .35rem;
      letter-spacing: .03em;
      text-transform: uppercase;
    }

    input[type=text],
    input[type=password] {
      width: 100%;
      padding: .65rem .9rem;
      background: #0d1117;
      border: 1.5px solid #30363d;
      border-radius: 8px;
      font-size: .95rem;
      color: #c9d1d9;
      margin-bottom: 1.25rem;
      transition: border-color .2s, box-shadow .2s;
    }

    input:focus {
      outline: none;
      border-color: #58a6ff;
      box-shadow: 0 0 0 3px rgba(88, 166, 255, .15);
    }

    button[type=submit] {
      width: 100%;
      padding: .75rem;
      background: #58a6ff;
      color: #0d1117;
      border: none;
      border-radius: 8px;
      font-size: .95rem;
      font-weight: 700;
      cursor: pointer;
      transition: background .2s, transform .1s;
    }

    button[type=submit]:hover  { background: #79c0ff; }
    button[type=submit]:active { transform: scale(.98); }

    .alert {
      padding: .6rem .9rem;
      border-radius: 8px;
      margin-bottom: 1rem;
      font-size: .85rem;
    }
    .alert-warning { background: #2d2a1e; border: 1px solid #9e6a03; color: #e3b341; }
    .alert-error   { background: #2d1b1e; border: 1px solid #6e2b30; color: #f85149; }

    .footer {
      margin-top: 1.5rem;
      text-align: center;
      font-size: .75rem;
      color: #484f58;
    }
  </style>
</head>
<body>
  <div class="card">
    <span class="logo">🗺</span>
    <h1>Dashboard Oaxaca</h1>
    <p class="sub">Ingresa tus credenciales para continuar</p>

    {% with messages = get_flashed_messages(with_categories=true) %}
      {% for category, message in messages %}
        <div class="alert alert-{{ 'error' if category == 'error' else 'warning' }}">
          {{ message }}
        </div>
      {% endfor %}
    {% endwith %}

    <form method="POST" autocomplete="on" novalidate>
      <label for="username">Usuario</label>
      <input
        id="username"
        name="username"
        type="text"
        placeholder="admin"
        autocomplete="username"
        value="{{ username or '' }}"
        required
      >

      <label for="password">Contraseña</label>
      <input
        id="password"
        name="password"
        type="password"
        placeholder="••••••••"
        autocomplete="current-password"
        required
      >

      <button type="submit">Iniciar sesión</button>
    </form>

    <p class="footer">Dashboard Oaxaca &copy; 2026</p>
  </div>
</body>
</html>
"""


# ── Rutas ─────────────────────────────────────────────────────────────────────
@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """
    GET  → muestra el formulario de login.
    POST → valida credenciales; si son correctas redirige al dashboard.
    """
    username_typed = ""

    if request.method == "POST":
        username_typed = request.form.get("username", "").strip()
        password       = request.form.get("password", "")

        user = _USERS_BY_NAME.get(username_typed)
        if user and user.verify_password(password):
            login_user(user, remember=False)
            # Respeta el parámetro ?next= para redirigir al destino original
            next_page = request.args.get("next") or "/"
            # Seguridad: solo redirecciones internas (evita Open Redirect)
            if not next_page.startswith("/"):
                next_page = "/"
            return redirect(next_page)

        flash("Usuario o contraseña incorrectos.", "error")

    return render_template_string(_LOGIN_TEMPLATE, username=username_typed)


@auth_bp.route("/logout")
@login_required
def logout():
    """Cierra la sesión y redirige al login."""
    logout_user()
    flash("Sesión cerrada correctamente.", "warning")
    return redirect(url_for("auth.login"))