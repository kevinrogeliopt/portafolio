"""
dashboard.py
============
Layout y callbacks del dashboard interactivo — versión mejorada.

Exporta dos símbolos públicos que usa app.py:
  - create_layout()       → árbol de componentes Dash
  - register_callbacks()  → registra todos los @app.callback
"""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from dash import Dash, dcc, html, Input, Output, State, no_update, ctx

from data_provider import load_data, get_filter_options, apply_filters, get_colonias_by_municipio, GRUPOS_EDAD
from auth import ROLE_ADMIN, ROLE_VIEWER

# ── Paleta de colores del tema oscuro ─────────────────────────────────────────
C = {
    "bg":      "#0d1117",
    "card":    "#161b22",
    "border":  "#30363d",
    "accent":  "#58a6ff",
    "accent2": "#e94560",
    "text":    "#c9d1d9",
    "muted":   "#8b949e",
    "success": "#3fb950",
    "warning": "#e3b341",
    "map_bg":  "#1c2128",
    "male":    "#58a6ff",
    "female":  "#f778ba",
}

CAT_PALETTE = [C["male"], C["female"], "#3fb950", "#d2a8ff", "#ffa657", "#79c0ff"]
GRUPO_ORDER = [g[2] for g in GRUPOS_EDAD]

COL_LABELS = {
    "curp":           "CURP",
    "nombre_display": "Nombre",
    "sexo":           "Sexo",
    "anio":           "A\u00f1o Nac.",
    "edad":           "Edad",
    "municipio":      "Municipio",
    "colonia":        "Colonia",
    "cp":             "C.P.",
    "tel_display":    "Tel\u00e9fono",
    "estado_lada":    "Estado (lada)",
    "lada":           "Lada",
    "calle":          "Calle",
    "calle":          "Calle",
    "folio":          "Folio",
    "cve":            "Clave",
    "latitud":        "Latitud",
    "longitud":       "Longitud",
}

# ── Carga única de datos ──────────────────────────────────────────────────────
_DF_FULL  = load_data()
_OPTIONS  = get_filter_options(_DF_FULL)
MAP_SAMPLE = None   # None = sin límite; pon un número (ej. 20_000) si el mapa se vuelve lento
PAGE_SIZE_ADMIN  = 50
PAGE_SIZE_VIEWER = 25


# ─────────────────────────────────────────────────────────────────────────────
# HELPERS DE ESTILO
# ─────────────────────────────────────────────────────────────────────────────
def _card(children, extra_style: dict | None = None) -> html.Div:
    style = {
        "backgroundColor": C["card"],
        "border":          f"1px solid {C['border']}",
        "borderRadius":    "12px",
        "padding":         "1.25rem",
    }
    if extra_style:
        style.update(extra_style)
    return html.Div(children, style=style)


def _label(text: str) -> html.Label:
    return html.Label(
        text,
        style={
            "fontSize": ".76rem", "color": C["muted"],
            "marginBottom": ".3rem", "display": "block",
            "textTransform": "uppercase", "letterSpacing": ".04em",
        },
    )


def _input_style() -> dict:
    return {
        "width": "100%", "padding": ".55rem .8rem",
        "backgroundColor": C["bg"], "color": C["text"],
        "border": f"1px solid {C['border']}", "borderRadius": "8px",
        "fontSize": ".88rem", "outline": "none",
    }


def _dd_style() -> dict:
    return {
        "backgroundColor": C["card"], "color": C["text"],
        "border": f"1px solid {C['border']}", "borderRadius": "8px",
    }


def _graph_cfg() -> dict:
    return {
        "displaylogo": False,
        "modeBarButtonsToRemove": ["lasso2d", "select2d", "toImage"],
        "responsive": True,
    }


def _base_layout(title: str = "", height: int = 320) -> dict:
    return dict(
        title=dict(text=title, font=dict(color=C["text"], size=13)),
        paper_bgcolor=C["card"],
        plot_bgcolor=C["card"],
        font=dict(color=C["text"], family="'Segoe UI', system-ui, sans-serif"),
        margin=dict(l=8, r=8, t=40, b=8),
        height=height,
        xaxis=dict(gridcolor=C["border"], zerolinecolor=C["border"]),
        yaxis=dict(gridcolor=C["border"], zerolinecolor=C["border"]),
        legend=dict(bgcolor=C["card"], bordercolor=C["border"], font=dict(color=C["text"])),
        hoverlabel=dict(bgcolor=C["card"], font_color=C["text"]),
    )


def _empty_fig(msg: str = "Sin datos", height: int = 320) -> go.Figure:
    fig = go.Figure()
    fig.add_annotation(
        text=msg, showarrow=False,
        font=dict(color=C["muted"], size=14),
        xref="paper", yref="paper", x=0.5, y=0.5,
    )
    fig.update_layout(
        paper_bgcolor=C["card"], plot_bgcolor=C["card"],
        height=height, margin=dict(l=8, r=8, t=40, b=8),
        xaxis=dict(visible=False), yaxis=dict(visible=False),
    )
    return fig


def _section_title(text: str) -> html.Div:
    return html.Div(
        text,
        style={
            "fontSize": ".7rem", "fontWeight": "700",
            "color": C["muted"], "textTransform": "uppercase",
            "letterSpacing": ".08em", "marginBottom": ".6rem",
            "paddingBottom": ".4rem", "borderBottom": f"1px solid {C['border']}",
        },
    )


# ─────────────────────────────────────────────────────────────────────────────
# LAYOUT
# ─────────────────────────────────────────────────────────────────────────────
def create_layout(role: str = ROLE_ADMIN, username: str = "") -> html.Div:
    opts = _OPTIONS
    mun_opts    = [{"label": v, "value": v} for v in opts["municipio"]]
    col_opts    = [{"label": v, "value": v} for v in opts["colonia"]]
    lada_opts   = [{"label": v, "value": v} for v in opts["estado_lada"] if v and v != "Sin dato"]
    anio_min, anio_max = opts["anio_min"], opts["anio_max"]
    edad_min, edad_max = opts["edad_min"], opts["edad_max"]

    step   = max(1, (anio_max - anio_min) // 10)
    marks  = {
        y: {"label": str(y), "style": {"color": C["muted"], "fontSize": ".68rem"}}
        for y in range(anio_min, anio_max + 1, step)
    }
    emarks = {
        e: {"label": str(e), "style": {"color": C["muted"], "fontSize": ".68rem"}}
        for e in range(0, edad_max + 1, 10)
    }

    sidebar = html.Div(
        style={
            "width": "280px", "minWidth": "280px",
            "backgroundColor": C["card"],
            "borderRight": f"1px solid {C['border']}",
            "padding": "1.25rem 1rem",
            "overflowY": "auto", "height": "calc(100vh - 54px)",
            "position": "sticky", "top": "54px",
            "display": "flex", "flexDirection": "column", "gap": "1rem",
        },
        children=[
            # ── Búsqueda rápida ───────────────────────────────────────────────
            _section_title("Búsqueda rápida"),
            # CURP — siempre en el DOM; visible solo para admin
            html.Div(
                style={"display": "none" if role == ROLE_VIEWER else "block"},
                children=[
                    _label("CURP (exacta)"),
                    dcc.Input(
                        id="inp-curp", type="text", debounce=True,
                        placeholder="AUSS860210MOCGNN08…",
                        style=_input_style(),
                    ),
                ],
            ),
            html.Div([
                _label("Nombre completo (parcial)"),
                dcc.Input(
                    id="inp-nombre", type="text", debounce=True,
                    placeholder="Buscar nombre…",
                    style=_input_style(),
                ),
            ]),
            # Folio — siempre en el DOM; visible solo para admin
            html.Div(
                style={"display": "none" if role == ROLE_VIEWER else "block"},
                children=[
                    _label("Folio"),
                    dcc.Input(
                        id="inp-folio", type="text", debounce=True,
                        placeholder="620062800600…",
                        style=_input_style(),
                    ),
                ],
            ),
            # CVE — siempre en el DOM; visible solo para admin
            html.Div(
                style={"display": "none" if role == ROLE_VIEWER else "block"},
                children=[
                    _label("Clave (CVE)"),
                    dcc.Input(
                        id="inp-cve", type="text", debounce=True,
                        placeholder="Buscar por clave…",
                        style=_input_style(),
                    ),
                ],
            ),

            # ── Filtros principales ───────────────────────────────────────────
            _section_title("Filtros principales"),
            html.Div([
                _label("Sexo"),
                dcc.Dropdown(
                    id="dd-sexo",
                    options=[
                        {"label": "Masculino", "value": "M"},
                        {"label": "Femenino",  "value": "F"},
                    ],
                    multi=True, placeholder="Todos…", style=_dd_style(),
                ),
            ]),
            html.Div([
                _label("Municipio"),
                dcc.Dropdown(
                    id="dd-municipio", options=mun_opts,
                    multi=True, placeholder="Todos los municipios…", style=_dd_style(),
                ),
            ]),
            html.Div([
                _label("Colonia"),
                dcc.Dropdown(
                    id="dd-colonia", options=col_opts,
                    multi=True, placeholder="Todas las colonias…", style=_dd_style(),
                    optionHeight=35,
                ),
            ]),
            html.Div([
                _label("Código Postal"),
                dcc.Input(
                    id="inp-cp", type="text", debounce=True,
                    placeholder="69190…",
                    style=_input_style(),
                ),
            ]),
            html.Div([
                html.Label("Año de nacimiento", id="lbl-anio", style={
                    "fontSize": ".76rem", "color": C["muted"],
                    "marginBottom": ".3rem", "display": "block",
                    "textTransform": "uppercase", "letterSpacing": ".04em",
                }),
                dcc.RangeSlider(
                    id="slider-anio", min=anio_min, max=anio_max, step=1,
                    value=[anio_min, anio_max], marks=marks,
                    tooltip={"placement": "bottom", "always_visible": False},
                    updatemode="mouseup",
                ),
            ]),
            html.Div([
                html.Label("Rango de edad", id="lbl-edad", style={
                    "fontSize": ".76rem", "color": C["muted"],
                    "marginBottom": ".3rem", "display": "block",
                    "textTransform": "uppercase", "letterSpacing": ".04em",
                }),
                dcc.RangeSlider(
                    id="slider-edad", min=edad_min, max=edad_max, step=1,
                    value=[edad_min, edad_max], marks=emarks,
                    tooltip={"placement": "bottom", "always_visible": False},
                    updatemode="mouseup",
                ),
            ]),
            html.Div([
                _label("Tiene teléfono"),
                dcc.RadioItems(
                    id="radio-tel",
                    options=[
                        {"label": " Todos",  "value": "todos"},
                        {"label": " Sí",     "value": "si"},
                        {"label": " No",     "value": "no"},
                    ],
                    value="todos",
                    inline=True,
                    labelStyle={"marginRight": "1rem", "fontSize": ".85rem", "color": C["text"]},
                ),
            ]),

            # ── Filtros avanzados — solo admin ────────────────────────────────
            html.Div(
                style={"display": "none" if role == ROLE_VIEWER else "block"},
                children=[
                    _section_title("Filtros avanzados"),
                    html.Div([
                        _label("Estado de la lada"),
                        dcc.Dropdown(
                            id="dd-lada", options=lada_opts,
                            multi=True, placeholder="Todos…", style=_dd_style(),
                        ),
                    ]),
                ],
            ),

            # Botón limpiar
            html.Button(
                "✕ Limpiar filtros",
                id="btn-limpiar",
                n_clicks=0,
                style={
                    "width": "100%", "padding": ".6rem",
                    "backgroundColor": "transparent",
                    "color": C["muted"],
                    "border": f"1px solid {C['border']}",
                    "borderRadius": "8px",
                    "cursor": "pointer", "fontSize": ".82rem",
                    "marginTop": ".5rem",
                },
            ),
        ],
    )

    main = html.Div(
        style={"flex": "1", "overflowX": "hidden", "padding": "1.5rem"},
        children=[

            # ── Banner sin resultados ─────────────────────────────────────────
            html.Div(
                id="no-results-banner",
                style={"display": "none"},
            ),

            # ── KPI row ───────────────────────────────────────────────────────
            html.Div(
                id="kpi-row",
                style={
                    "display": "grid",
                    "gridTemplateColumns": "repeat(auto-fit, minmax(140px, 1fr))",
                    "gap": "1rem", "marginBottom": "1.5rem",
                },
            ),

            # ── Fila 1: Barras municipios + Dona sexo ─────────────────────────
            html.Div(
                style={
                    "display": "grid",
                    "gridTemplateColumns": "2fr 1fr",
                    "gap": "1rem", "marginBottom": "1rem",
                },
                children=[
                    _card(dcc.Graph(id="chart-municipios", config=_graph_cfg())),
                    _card(dcc.Graph(id="chart-sexo",       config=_graph_cfg())),
                ],
            ),

            # ── Fila 2: Histograma edades + Línea por año ─────────────────────
            html.Div(
                style={
                    "display": "grid",
                    "gridTemplateColumns": "1fr 1fr",
                    "gap": "1rem", "marginBottom": "1rem",
                },
                children=[
                    _card(dcc.Graph(id="chart-edades",  config=_graph_cfg())),
                    _card(dcc.Graph(id="chart-anio",    config=_graph_cfg())),
                ],
            ),

            # ── Fila 3: Barras apiladas municipio x sexo + Cobertura tel ──────
            html.Div(
                style={
                    "display": "grid",
                    "gridTemplateColumns": "2fr 1fr",
                    "gap": "1rem", "marginBottom": "1rem",
                },
                children=[
                    _card(dcc.Graph(id="chart-mun-sexo",  config=_graph_cfg())),
                    _card(dcc.Graph(id="chart-cp",        config=_graph_cfg())),
                ],
            ),

            # ── Fila 4: Cobertura telefónica por municipio ────────────────────
            html.Div(
                style={"marginBottom": "1rem"},
                children=[
                    _card(dcc.Graph(id="chart-tel-cobertura", config=_graph_cfg())),
                ],
            ),

            # ── Mapa ──────────────────────────────────────────────────────────
            _card(
                html.Div([
                    html.Div(
                        style={
                            "display": "flex", "justifyContent": "space-between",
                            "alignItems": "center", "marginBottom": ".75rem",
                            "flexWrap": "wrap", "gap": ".5rem",
                        },
                        children=[
                            html.Div([
                                html.Span("🗺 Distribución geográfica",
                                          style={"fontWeight": "600", "color": C["accent"]}),
                                html.Span(
                                    " · Haz clic en un punto para filtrar por municipio",
                                    style={"fontSize": ".72rem", "color": C["muted"],
                                           "marginLeft": ".4rem"},
                                ),
                            ]),
                            html.Div(
                                style={"display": "flex", "alignItems": "center",
                                       "gap": "1.25rem", "flexWrap": "wrap"},
                                children=[
                                    html.Span(id="map-counter",
                                              style={"fontSize": ".8rem", "color": C["muted"]}),
                                    html.Div([
                                        _label("Tipo:"),
                                        dcc.RadioItems(
                                            id="radio-map-type",
                                            options=[
                                                {"label": " Grupos",        "value": "cluster"},
                                                {"label": " Puntos",        "value": "scatter"},
                                                {"label": " Mapa de calor", "value": "heatmap"},
                                            ],
                                            value="cluster",
                                            inline=True,
                                            labelStyle={"marginRight": ".8rem",
                                                        "fontSize": ".8rem",
                                                        "color": C["text"]},
                                        ),
                                    ]),
                                    html.Div(
                                        id="map-color-controls",
                                        children=[
                                            _label("Color por:"),
                                            dcc.RadioItems(
                                                id="radio-map-color",
                                                options=[
                                                    {"label": " Sexo",      "value": "sexo"},
                                                    {"label": " Municipio", "value": "municipio"},
                                                ],
                                                value="sexo",
                                                inline=True,
                                                labelStyle={"marginRight": ".8rem",
                                                            "fontSize": ".8rem",
                                                            "color": C["text"]},
                                            ),
                                        ],
                                    ),
                                ],
                            ),
                        ],
                    ),
                    dcc.Graph(
                        id="map-scatter",
                        config={
                            **_graph_cfg(),
                            "modeBarButtonsToRemove": ["lasso2d", "select2d"],
                        },
                    ),
                ]),
                extra_style={"marginBottom": "1rem"},
            ),

            # ── Tabla de búsqueda ─────────────────────────────────────────────
            _card(
                html.Div([
                    # Banner de restricción para viewer
                    html.Div(
                        style={"display": "none" if role == ROLE_ADMIN else "flex",
                               "alignItems": "center", "gap": ".5rem",
                               "backgroundColor": "rgba(227,179,65,.08)",
                               "border": "1px solid rgba(227,179,65,.3)",
                               "borderRadius": "8px", "padding": ".5rem .9rem",
                               "marginBottom": ".75rem", "fontSize": ".78rem",
                               "color": C["warning"]},
                        children=[
                            html.Span("⚠"),
                            html.Span("Vista restringida: datos sensibles enmascarados · máx. 25 filas · sin acceso a exportación"),
                        ],
                    ),
                    html.Div(
                        style={"display": "flex", "justifyContent": "space-between",
                               "alignItems": "center", "marginBottom": ".75rem"},
                        children=[
                            html.Span(
                                id="table-title",
                                style={"fontWeight": "600", "color": C["accent"]},
                            ),
                            html.Div(
                                style={"display": "flex", "alignItems": "center", "gap": "1rem"},
                                children=[
                                    html.Span(
                                        id="table-page-info",
                                        style={"fontSize": ".75rem", "color": C["muted"]},
                                    ),
                                    html.Button(
                                        "⬇ Descargar CSV",
                                        id="btn-download",
                                        n_clicks=0,
                                        style={
                                            "padding": ".4rem .9rem",
                                            "backgroundColor": C["accent"],
                                            "color": "#0d1117",
                                            "border": "none",
                                            "borderRadius": "6px",
                                            "cursor": "pointer",
                                            "fontSize": ".8rem",
                                            "fontWeight": "600",
                                            **({"display": "none"} if role != ROLE_ADMIN else {}),
                                        },
                                    ),
                                    dcc.Download(id="download-csv"),
                                ],
                            ),
                        ],
                    ),
                    html.Div(id="data-table", style={"overflowX": "auto"}),
                    # ── Controles de paginación (fijos en DOM) ────────────────
                    html.Div(
                        id="pagination-controls",
                        style={"display": "none"},   # update_all lo muestra/oculta
                        children=[
                            html.Button(
                                "← Anterior", id="btn-prev-page", n_clicks=0,
                                style={},
                            ),
                            html.Span(
                                id="pagination-label",
                                style={"fontSize": ".82rem", "color": C["text"],
                                       "minWidth": "120px", "textAlign": "center"},
                            ),
                            html.Button(
                                "Siguiente →", id="btn-next-page", n_clicks=0,
                                style={},
                            ),
                        ],
                    ),
                ])
            ),

        ],
    )

    return html.Div(
        style={
            "backgroundColor": C["bg"], "minHeight": "100vh",
            "color": C["text"],
            "fontFamily": "'Segoe UI', system-ui, sans-serif",
        },
        children=[
            # Navbar
            html.Div(
                style={
                    "background":      f"linear-gradient(90deg, {C['card']} 0%, #1c2128 100%)",
                    "borderBottom":    f"1px solid {C['border']}",
                    "padding":         ".75rem 2rem",
                    "display":         "flex",
                    "alignItems":      "center",
                    "justifyContent":  "space-between",
                    "position":        "sticky", "top": "0", "zIndex": "200",
                    "height":          "54px",
                },
                children=[
                    html.Div(
                        style={"display": "flex", "alignItems": "center", "gap": ".6rem"},
                        children=[
                            html.Span("🗺", style={"fontSize": "1.4rem"}),
                            html.Span("Dashboard Oaxaca",
                                      style={"fontSize": "1.2rem", "fontWeight": "700",
                                             "color": C["accent"]}),
                            # Badge de rol
                            html.Span(
                                f"{'Admin' if role == ROLE_ADMIN else '👁 Consulta'}",
                                style={
                                    "fontSize": ".72rem", "fontWeight": "700",
                                    "padding": ".2rem .6rem", "borderRadius": "20px",
                                    "backgroundColor": (
                                        "rgba(63,185,80,.15)" if role == ROLE_ADMIN
                                        else "rgba(227,179,65,.15)"
                                    ),
                                    "color": C["success"] if role == ROLE_ADMIN else C["warning"],
                                    "border": f"1px solid {'rgba(63,185,80,.4)' if role == ROLE_ADMIN else 'rgba(227,179,65,.4)'}",
                                    "letterSpacing": ".03em",
                                },
                            ),
                            html.Span(
                                f"· {username}" if username else "",
                                style={"fontSize": ".8rem", "color": C["muted"]},
                            ),
                        ],
                    ),
                    html.A(
                        "Cerrar sesión", href="/logout",
                        style={
                            "color": C["muted"], "fontSize": ".82rem",
                            "textDecoration": "none",
                            "border": f"1px solid {C['border']}",
                            "padding": ".3rem .75rem", "borderRadius": "6px",
                        },
                    ),
                ],
            ),

            # Rol del usuario (consumido por callbacks)
            dcc.Store(id="user-role", data=role),
            # Página actual de la tabla
            dcc.Store(id="table-page", data=0),

            # Body: sidebar + main
            html.Div(
                style={"display": "flex", "alignItems": "flex-start"},
                children=[sidebar, main],
            ),
        ],
    )


# ─────────────────────────────────────────────────────────────────────────────
# CALLBACKS
# ─────────────────────────────────────────────────────────────────────────────
def register_callbacks(app: Dash) -> None:

    # ── Etiquetas dinámicas sliders ──────────────────────────────────────────
    @app.callback(
        Output("lbl-anio", "children"),
        Input("slider-anio", "value"),
    )
    def update_lbl_anio(v):
        if not v or len(v) < 2:
            return "Año de nacimiento"
        return f"Año de nacimiento: {v[0]} – {v[1]}"

    @app.callback(
        Output("lbl-edad", "children"),
        Input("slider-edad", "value"),
    )
    def update_lbl_edad(v):
        if not v or len(v) < 2:
            return "Rango de edad"
        return f"Rango de edad: {v[0]} – {v[1]} años"

    # ── Callback: opciones de colonia según municipio seleccionado ───────────
    @app.callback(
        Output("dd-colonia", "options"),
        Output("dd-colonia", "value"),
        Input("dd-municipio", "value"),
        State("dd-colonia",  "value"),
    )
    def update_colonias(municipios, colonias_actuales):
        """
        Cuando cambia la selección de municipios:
        - Recalcula las colonias disponibles (solo las del/los municipio/s elegido/s).
        - Descarta las colonias previamente seleccionadas que ya no están disponibles.
        """
        colonias_disponibles = get_colonias_by_municipio(_DF_FULL, municipios or [])
        nuevas_opciones = [{"label": c, "value": c} for c in colonias_disponibles]

        if not municipios:
            return nuevas_opciones, None

        # Mantener solo las colonias seleccionadas que siguen siendo válidas
        if colonias_actuales:
            colonias_validas = [c for c in colonias_actuales if c in colonias_disponibles]
        else:
            colonias_validas = []

        return nuevas_opciones, colonias_validas or None

    # ── Limpiar filtros ──────────────────────────────────────────────────────
    @app.callback(
        Output("inp-curp",     "value"),
        Output("inp-nombre",   "value"),
        Output("inp-folio",    "value"),
        Output("inp-cve",      "value"),
        Output("dd-sexo",      "value"),
        Output("dd-municipio", "value"),
        Output("dd-colonia",   "value", allow_duplicate=True),
        Output("inp-cp",       "value"),
        Output("slider-anio",  "value"),
        Output("slider-edad",  "value"),
        Output("radio-tel",    "value"),
        Output("dd-lada",      "value"),
        Input("btn-limpiar",   "n_clicks"),
        prevent_initial_call=True,
    )
    def limpiar_filtros(n_clicks):
        if not n_clicks:
            return (no_update,) * 12
        opts = _OPTIONS
        return (
            "",
            "",
            "",
            "",
            None,
            None,
            None,
            "",
            [opts["anio_min"], opts["anio_max"]],
            [opts["edad_min"], opts["edad_max"]],
            "todos",
            None,
        )


    @app.callback(
        Output("kpi-row",             "children"),
        Output("chart-municipios",    "figure"),
        Output("chart-sexo",          "figure"),
        Output("chart-edades",        "figure"),
        Output("chart-anio",          "figure"),
        Output("chart-mun-sexo",      "figure"),
        Output("chart-cp",            "figure"),
        Output("chart-tel-cobertura", "figure"),
        Output("map-scatter",         "figure"),
        Output("map-counter",         "children"),
        Output("data-table",          "children"),
        Output("table-title",         "children"),
        Output("table-page-info",     "children"),
        Output("no-results-banner",   "style"),
        Output("no-results-banner",   "children"),
        Output("pagination-controls", "style"),
        Output("pagination-label",    "children"),
        Output("btn-prev-page",       "disabled"),
        Output("btn-prev-page",       "style"),
        Output("btn-next-page",       "disabled"),
        Output("btn-next-page",       "style"),
        Input("inp-curp",       "value"),
        Input("inp-nombre",     "value"),
        Input("inp-folio",      "value"),
        Input("dd-sexo",        "value"),
        Input("dd-municipio",   "value"),
        Input("dd-colonia",     "value"),
        Input("inp-cp",         "value"),
        Input("slider-anio",    "value"),
        Input("slider-edad",    "value"),
        Input("radio-tel",      "value"),
        Input("dd-lada",        "value"),
        Input("radio-map-color","value"),
        Input("radio-map-type", "value"),
        Input("table-page",     "data"),
        Input("inp-cve",        "value"),
        State("user-role",      "data"),
    )
    def update_all(
        curp, nombre, folio,
        sexo, municipios, colonias, cp,
        anio_range, edad_range,
        radio_tel, lada,
        map_color, map_type,
        page, cve,
        role,
    ):
        tiene_tel = None
        if radio_tel == "si":
            tiene_tel = True
        elif radio_tel == "no":
            tiene_tel = False

        df = apply_filters(
            _DF_FULL,
            curp=curp or "",
            nombre=nombre or "",
            folio=folio or "",
            cve=cve or "",
            sexo=sexo or [],
            municipios=municipios or [],
            colonias=colonias or [],
            cp=cp or "",
            anio_range=tuple(anio_range) if anio_range else None,
            edad_range=tuple(edad_range) if edad_range else None,
            tiene_tel=tiene_tel,
            estado_lada=lada or [],
        )
        total = len(df)

        # ── KPIs ──────────────────────────────────────────────────────────────
        n_hombres  = int((df["sexo"] == "M").sum()) if total else 0
        n_mujeres  = int((df["sexo"] == "F").sum()) if total else 0
        n_con_tel  = int(df["tiene_tel"].sum()) if total else 0
        n_sin_tel  = total - n_con_tel
        edad_prom  = f"{df['edad'].mean():.1f}" if total else "–"
        n_mun      = df["municipio"].nunique() if total else 0

        kpi_specs = [
            ("Total registros",   f"{total:,}",       C["accent"]),
            ("Municipios",        f"{n_mun:,}",        C["success"]),
            ("Hombres",           f"{n_hombres:,}",    C["male"]),
            ("Mujeres",           f"{n_mujeres:,}",    C["female"]),
            ("Edad promedio",     edad_prom,            C["warning"]),
            ("Con teléfono",      f"{n_con_tel:,}",    C["success"]),
            ("Sin teléfono",      f"{n_sin_tel:,}",    C["accent2"]),
        ]
        kpi_row = [
            html.Div(
                style={
                    "backgroundColor": C["bg"],
                    "border": f"1px solid {C['border']}",
                    "borderRadius": "10px", "padding": ".9rem",
                    "textAlign": "center",
                },
                children=[
                    html.Div(lbl, style={"fontSize": ".68rem", "color": C["muted"],
                                         "textTransform": "uppercase", "letterSpacing": ".04em",
                                         "marginBottom": ".35rem"}),
                    html.Div(val, style={"fontSize": "1.45rem", "fontWeight": "700",
                                         "color": col}),
                ],
            )
            for lbl, val, col in kpi_specs
        ]

        # ── Top 15 municipios (barras horizontales) ───────────────────────────
        if total:
            top_mun = (
                df.groupby("municipio").size()
                .reset_index(name="count")
                .sort_values("count", ascending=False).head(15)
            )
            fig_mun = px.bar(
                top_mun, x="count", y="municipio", orientation="h",
                color="count",
                color_continuous_scale=[[0, "#1c2128"], [1, C["accent"]]],
                labels={"count": "Registros", "municipio": "Municipio"},
            )
            fig_mun.update_coloraxes(showscale=False)
            fig_mun.update_layout(**_base_layout("Top 15 municipios por registros"))
        else:
            fig_mun = _empty_fig("Sin datos")

        # ── Dona sexo ─────────────────────────────────────────────────────────
        if total:
            sex_df = (
                df["sexo"].value_counts().reset_index()
                .rename(columns={"sexo": "Sexo", "count": "N"})
            )
            sex_df["Sexo"] = sex_df["Sexo"].map(
                {"M": "Masculino", "F": "Femenino"}
            ).fillna("Sin dato")
            fig_sexo = px.pie(
                sex_df, names="Sexo", values="N",
                hole=0.55,
                color="Sexo",
                color_discrete_map={
                    "Masculino": C["male"],
                    "Femenino":  C["female"],
                    "Sin dato":  C["muted"],
                },
            )
            fig_sexo.update_traces(
                textposition="outside",
                textinfo="percent+label",
                hovertemplate="<b>%{label}</b><br>%{value:,} registros<extra></extra>",
            )
            fig_sexo.update_layout(**_base_layout("Distribución por sexo"))
        else:
            fig_sexo = _empty_fig("Sin datos")

        # ── Histograma grupos de edad ─────────────────────────────────────────
        if total:
            age_df = (
                df["grupo_edad"].value_counts().reset_index()
                .rename(columns={"grupo_edad": "Grupo", "count": "N"})
            )
            # Ordenar por el orden definido en GRUPOS_EDAD
            age_df["_order"] = age_df["Grupo"].apply(
                lambda g: GRUPO_ORDER.index(g) if g in GRUPO_ORDER else 99
            )
            age_df = age_df.sort_values("_order")
            fig_edades = px.bar(
                age_df, x="Grupo", y="N",
                color="N",
                color_continuous_scale=[[0, "#1c2128"], [1, C["accent"]]],
                labels={"Grupo": "Grupo de edad", "N": "Registros"},
                text="N",
            )
            fig_edades.update_traces(texttemplate="%{text:,}", textposition="outside")
            fig_edades.update_coloraxes(showscale=False)
            fig_edades.update_layout(**_base_layout("Distribución por grupos de edad"))
        else:
            fig_edades = _empty_fig("Sin datos")

        # ── Registros por año de nacimiento ───────────────────────────────────
        if total:
            year_df = df.groupby("anio").size().reset_index(name="count")
            fig_anio = px.line(
                year_df, x="anio", y="count", markers=True,
                labels={"anio": "Año de nacimiento", "count": "Registros"},
                color_discrete_sequence=[C["accent"]],
            )
            fig_anio.update_traces(line_width=2, marker_size=4)
            fig_anio.update_layout(**_base_layout("Registros por año de nacimiento"))
        else:
            fig_anio = _empty_fig("Sin datos")

        # ── Barras apiladas: top 10 municipios x sexo ─────────────────────────
        if total:
            top10 = (
                df.groupby("municipio").size()
                .nlargest(10).index.tolist()
            )
            ms_df = (
                df[df["municipio"].isin(top10)]
                .assign(Sexo=lambda d: d["sexo"].map(
                    {"M": "Masculino", "F": "Femenino"}).fillna("Sin dato"))
                .groupby(["municipio", "Sexo"]).size()
                .reset_index(name="N")
            )
            fig_mun_sexo = px.bar(
                ms_df, x="municipio", y="N", color="Sexo",
                barmode="stack",
                color_discrete_map={
                    "Masculino": C["male"],
                    "Femenino":  C["female"],
                    "Sin dato":  C["muted"],
                },
                labels={"municipio": "Municipio", "N": "Registros"},
            )
            fig_mun_sexo.update_xaxes(tickangle=-35)
            fig_mun_sexo.update_layout(**_base_layout("Top 10 municipios por sexo"))
        else:
            fig_mun_sexo = _empty_fig("Sin datos")

        # ── Top CPs ───────────────────────────────────────────────────────────
        if total:
            cp_df = (
                df[df["cp"].str.strip() != ""]
                .groupby("cp").size()
                .reset_index(name="count")
                .sort_values("count", ascending=False).head(15)
            )
            if len(cp_df):
                fig_cp = px.bar(
                    cp_df, x="cp", y="count",
                    color="count",
                    color_continuous_scale=[[0, "#1c2128"], [1, C["warning"]]],
                    labels={"cp": "C.P.", "count": "Registros"},
                )
                fig_cp.update_coloraxes(showscale=False)
                fig_cp.update_xaxes(tickangle=-45)
                fig_cp.update_layout(**_base_layout("Top 15 códigos postales"))
            else:
                fig_cp = _empty_fig("Sin CPs disponibles")
        else:
            fig_cp = _empty_fig("Sin datos")

        # ── Cobertura telefónica por municipio ────────────────────────────────
        if total:
            tel_cob = (
                df.groupby("municipio")
                .agg(total_mun=("tiene_tel", "count"),
                     con_tel=("tiene_tel", "sum"))
                .reset_index()
            )
            tel_cob = tel_cob[tel_cob["total_mun"] >= 5]
            tel_cob["pct_sin_tel"] = (
                (1 - tel_cob["con_tel"] / tel_cob["total_mun"]) * 100
            ).round(1)
            tel_cob["pct_con_tel"] = (100 - tel_cob["pct_sin_tel"]).round(1)
            tel_cob = (
                tel_cob.sort_values("pct_sin_tel", ascending=False).head(20)
            )
            fig_tel = px.bar(
                tel_cob,
                y="municipio", x="pct_sin_tel",
                orientation="h",
                color="pct_sin_tel",
                color_continuous_scale=[[0, C["success"]], [0.5, C["warning"]], [1, C["accent2"]]],
                labels={"municipio": "Municipio", "pct_sin_tel": "% sin teléfono"},
                custom_data=["total_mun", "con_tel", "pct_con_tel"],
                text="pct_sin_tel",
            )
            fig_tel.update_traces(
                texttemplate="%{text:.1f}%",
                textposition="outside",
                hovertemplate=(
                    "<b>%{y}</b><br>"
                    "Sin teléfono: %{x:.1f}%<br>"
                    "Con teléfono: %{customdata[2]:.1f}%<br>"
                    "Total registros: %{customdata[0]:,}<extra></extra>"
                ),
            )
            fig_tel.update_coloraxes(showscale=False)
            fig_tel.update_layout(
                **_base_layout("Top 20 municipios con menor cobertura telefónica", height=380),
            )
            fig_tel.update_xaxes(range=[0, min(110, tel_cob["pct_sin_tel"].max() * 1.15)])
        else:
            fig_tel = _empty_fig("Sin datos", height=380)

        # ── Mapa ──────────────────────────────────────────────────────────────
        if total:
            if MAP_SAMPLE is not None and total > MAP_SAMPLE:
                df_map = df.sample(MAP_SAMPLE, random_state=42)
                map_counter = f"Mostrando {MAP_SAMPLE:,} de {total:,} puntos"
            else:
                df_map = df
                map_counter = f"Mostrando {total:,} puntos"

            map_center = {
                "lat": float(df_map["latitud"].mean()),
                "lon": float(df_map["longitud"].mean()),
            }

            if map_type == "cluster":
                hover_col = "hover_viewer" if role == ROLE_VIEWER else "hover"
                fig_map = go.Figure(go.Scattermapbox(
                    lat=df_map["latitud"].tolist(),
                    lon=df_map["longitud"].tolist(),
                    mode="markers",
                    marker=dict(
                        size=9,
                        color=C["accent"],
                        opacity=0.85,
                    ),
                    cluster=dict(
                        enabled=True,
                        color=[C["success"], C["warning"], C["accent2"]],
                        step=[-1, 50, 200],
                        size=[22, 32, 44],
                        opacity=0.88,
                    ),
                    customdata=df_map[[hover_col, "municipio"]].values,
                    hovertemplate="%{customdata[0]}<extra></extra>",
                    showlegend=False,
                ))
                fig_map.update_layout(
                    mapbox=dict(
                        style="open-street-map",
                        zoom=6,
                        center=map_center,
                    ),
                    height=540,
                )
                map_counter = f"Grupos · {len(df_map):,} registros"

            elif map_type == "heatmap":
                fig_map = px.density_mapbox(
                    df_map,
                    lat="latitud", lon="longitud",
                    radius=12,
                    zoom=6,
                    center=map_center,
                    height=540,
                    color_continuous_scale=[
                        [0.0,  "rgba(0,0,0,0)"],
                        [0.2,  "#0f3460"],
                        [0.5,  C["accent"]],
                        [0.8,  C["warning"]],
                        [1.0,  C["accent2"]],
                    ],
                )
                fig_map.update_traces(
                    hovertemplate="<b>%{lat:.4f}, %{lon:.4f}</b><extra></extra>",
                )
                map_counter = f"Mapa de calor · {len(df_map):,} registros"
            else:
                color_col = map_color if map_color in df_map.columns else "sexo"
                if color_col == "sexo":
                    color_map = {"M": C["male"], "F": C["female"], "Sin dato": C["muted"]}
                    palette   = [C["male"], C["female"], C["muted"]]
                else:
                    color_map = None
                    palette   = CAT_PALETTE

                hover_col = "hover_viewer" if role == ROLE_VIEWER else "hover"

                fig_map = px.scatter_mapbox(
                    df_map,
                    lat="latitud", lon="longitud",
                    color=color_col,
                    hover_data={hover_col: True, "latitud": False, "longitud": False,
                                "municipio": False, color_col: False},
                    custom_data=[hover_col, "municipio"],
                    color_discrete_map=color_map,
                    color_discrete_sequence=palette,
                    zoom=6,
                    center=map_center,
                    height=540,
                )
                fig_map.update_traces(
                    hovertemplate="%{customdata[0]}<extra></extra>",
                    marker_size=6,
                    marker_opacity=0.78,
                )
        else:
            fig_map     = _empty_fig("Sin datos con coordenadas válidas", height=540)
            map_counter = "Sin datos"

        _map_common = dict(
            paper_bgcolor=C["map_bg"],
            plot_bgcolor=C["map_bg"],
            margin=dict(l=0, r=0, t=0, b=0),
            legend=dict(bgcolor=C["card"], bordercolor=C["border"],
                        font=dict(color=C["text"])),
            coloraxis_colorbar=dict(
                bgcolor=C["card"], tickfont=dict(color=C["text"]),
                title=dict(font=dict(color=C["muted"])),
            ),
        )
        if map_type == "cluster":
            fig_map.update_layout(**_map_common)
        else:
            fig_map.update_layout(mapbox_style="open-street-map", **_map_common)

        # ── Banner sin resultados ─────────────────────────────────────────────
        if total == 0:
            no_results_style = {
                "display": "flex", "flexDirection": "column",
                "alignItems": "center", "justifyContent": "center",
                "backgroundColor": "rgba(88,166,255,.04)",
                "border": f"1px dashed {C['border']}",
                "borderRadius": "12px", "padding": "2.5rem",
                "marginBottom": "1.5rem", "textAlign": "center", "gap": ".5rem",
            }
            no_results_children = [
                html.Span("🔍", style={"fontSize": "2.5rem"}),
                html.Div("Sin resultados",
                         style={"fontSize": "1.2rem", "fontWeight": "700",
                                "color": C["text"]}),
                html.Div("Ningún registro cumple los filtros activos. "
                         "Prueba ampliar el rango de edad, cambiar el municipio "
                         "o usar el botón \"Limpiar filtros\".",
                         style={"fontSize": ".85rem", "color": C["muted"],
                                "maxWidth": "420px"}),
            ]
        else:
            no_results_style    = {"display": "none"}
            no_results_children = []

        # ── Tabla con paginación ──────────────────────────────────────────────
        page_size = PAGE_SIZE_ADMIN if role == ROLE_ADMIN else PAGE_SIZE_VIEWER
        page      = max(0, int(page or 0))
        total_pages = max(1, -(-total // page_size))   # ceil division
        page      = min(page, total_pages - 1)

        start = page * page_size
        end   = min(start + page_size, total)

        SHOW_COLS = [
            "curp", "nombre_display", "sexo", "anio", "edad",
            "municipio", "colonia", "cp", "tel_display", "estado_lada", "calle",
            *( ["cve"] if role == ROLE_ADMIN else [] ),
        ]
        cols     = [c for c in SHOW_COLS if c in df.columns]
        table_df = df[cols].iloc[start:end]
        if role == ROLE_VIEWER:
            table_df = _mask_sensitive_df(table_df)
        table = _build_table(table_df)

        t_title   = f"Resultados: {total:,} registros encontrados"
        page_info = (f"Mostrando {start + 1:,}–{end:,} de {total:,}"
                     if total else "")

        # ── Estilos de botones de paginación ──────────────────────────────────
        show_pagination = total > page_size
        pag_container_style = {
            "display": "flex" if show_pagination else "none",
            "justifyContent": "center", "alignItems": "center", "gap": ".6rem",
            "marginTop": ".9rem", "paddingTop": ".75rem",
            "borderTop": f"1px solid {C['border']}",
        }
        _btn_base = {
            "padding": ".35rem .85rem", "border": f"1px solid {C['border']}",
            "borderRadius": "6px", "fontSize": ".8rem", "fontWeight": "600",
        }
        prev_disabled = (page == 0)
        next_disabled = (page >= total_pages - 1)
        prev_style = {**_btn_base,
                      "backgroundColor": "transparent", "color": C["muted"],
                      "cursor": "default", "opacity": ".4"} if prev_disabled \
               else {**_btn_base, "backgroundColor": C["accent"],
                     "color": "#0d1117", "cursor": "pointer"}
        next_style = {**_btn_base,
                      "backgroundColor": "transparent", "color": C["muted"],
                      "cursor": "default", "opacity": ".4"} if next_disabled \
               else {**_btn_base, "backgroundColor": C["accent"],
                     "color": "#0d1117", "cursor": "pointer"}
        pag_label = f"Página {page + 1} de {total_pages}" if show_pagination else ""

        return (
            kpi_row,
            fig_mun, fig_sexo, fig_edades, fig_anio,
            fig_mun_sexo, fig_cp,
            fig_tel,
            fig_map, map_counter,
            table, t_title, page_info,
            no_results_style, no_results_children,
            pag_container_style, pag_label,
            prev_disabled, prev_style,
            next_disabled, next_style,
        )

    # ── Callback descarga CSV (solo admin) ───────────────────────────────────
    @app.callback(
        Output("download-csv", "data"),
        Input("btn-download", "n_clicks"),
        State("inp-curp",       "value"),
        State("inp-nombre",     "value"),
        State("inp-folio",      "value"),
        State("dd-sexo",        "value"),
        State("dd-municipio",   "value"),
        State("dd-colonia",     "value"),
        State("inp-cp",         "value"),
        State("slider-anio",    "value"),
        State("slider-edad",    "value"),
        State("radio-tel",      "value"),
        State("dd-lada",        "value"),
        State("user-role",      "data"),
        prevent_initial_call=True,
    )
    def download_csv(
        n_clicks,
        curp, nombre, folio,
        sexo, municipios, colonias, cp,
        anio_range, edad_range,
        radio_tel, lada,
        role,
    ):
        if not n_clicks or role != ROLE_ADMIN:
            return no_update

        tiene_tel = None
        if radio_tel == "si":
            tiene_tel = True
        elif radio_tel == "no":
            tiene_tel = False

        df = apply_filters(
            _DF_FULL,
            curp=curp or "",
            nombre=nombre or "",
            folio=folio or "",
            sexo=sexo or [],
            municipios=municipios or [],
            colonias=colonias or [],
            cp=cp or "",
            anio_range=tuple(anio_range) if anio_range else None,
            edad_range=tuple(edad_range) if edad_range else None,
            tiene_tel=tiene_tel,
            estado_lada=lada or [],
        )

        EXPORT_COLS = [
            "curp", "nombre_display", "sexo", "anio", "edad",
            "municipio", "colonia", "cp", "tel_display",
            "lada", "estado_lada", "calle", "folio", "cve",
            "latitud", "longitud",
        ]
        cols = [c for c in EXPORT_COLS if c in df.columns]
        export = df[cols].copy()
        export["sexo"] = export["sexo"].map(
            {"M": "Masculino", "F": "Femenino"}
        ).fillna("Sin dato")

        return dcc.send_data_frame(export.to_csv, "resultados_oaxaca.csv", index=False)

    # ── Callback: click en mapa → filtrar por municipio ──────────────────────
    @app.callback(
        Output("dd-municipio", "value", allow_duplicate=True),
        Input("map-scatter",   "clickData"),
        State("dd-municipio",  "value"),
        State("radio-map-type","value"),
        prevent_initial_call=True,
    )
    def map_click_filter(click_data, current_municipios, map_type):
        if not click_data or map_type == "heatmap":
            return no_update
        try:
            municipio = click_data["points"][0]["customdata"][1]
        except (KeyError, IndexError, TypeError):
            return no_update
        if not municipio or municipio in ("Sin municipio", "Sin Municipio", "Sin dato"):
            return no_update
        current = list(current_municipios) if current_municipios else []
        if municipio not in current:
            current.append(municipio)
        return current

    # ── Callback: mostrar/ocultar control de color según tipo de mapa ────────
    @app.callback(
        Output("map-color-controls", "style"),
        Input("radio-map-type", "value"),
    )
    def toggle_color_controls(map_type):
        if map_type in ("heatmap", "cluster"):
            return {"display": "none"}
        return {}

    # ── Callback: resetear página al cambiar cualquier filtro ─────────────────
    _FILTER_IDS = [
        "inp-curp", "inp-nombre", "inp-folio", "inp-cve", "dd-sexo", "dd-municipio",
        "dd-colonia", "inp-cp", "slider-anio", "slider-edad",
        "radio-tel", "dd-lada",
    ]

    @app.callback(
        Output("table-page", "data"),
        [Input(fid, "value") for fid in _FILTER_IDS],
        prevent_initial_call=True,
    )
    def reset_page_on_filter(*_):
        return 0

    # ── Callback: prev / next página ─────────────────────────────────────────
    @app.callback(
        Output("table-page", "data", allow_duplicate=True),
        Input("btn-prev-page",  "n_clicks"),
        Input("btn-next-page",  "n_clicks"),
        State("table-page",     "data"),
        State("user-role",      "data"),
        # estados de filtros para recalcular total_pages
        State("inp-curp",       "value"),
        State("inp-nombre",     "value"),
        State("inp-folio",      "value"),
        State("inp-cve",        "value"),
        State("dd-sexo",        "value"),
        State("dd-municipio",   "value"),
        State("dd-colonia",     "value"),
        State("inp-cp",         "value"),
        State("slider-anio",    "value"),
        State("slider-edad",    "value"),
        State("radio-tel",      "value"),
        State("dd-lada",        "value"),
        prevent_initial_call=True,
    )
    def paginate(prev_n, next_n,
                 current_page, role,
                 curp, nombre, folio, cve, sexo, municipios, colonias,
                 cp, anio_range, edad_range, radio_tel, lada):
        triggered = ctx.triggered_id
        if not triggered:
            return no_update

        # Recalcular total para saber el límite de páginas
        tiene_tel = True if radio_tel == "si" else (False if radio_tel == "no" else None)
        df_f = apply_filters(
            _DF_FULL,
            curp=curp or "", nombre=nombre or "", folio=folio or "",
            cve=cve or "",
            sexo=sexo or [], municipios=municipios or [], colonias=colonias or [],
            cp=cp or "",
            anio_range=tuple(anio_range) if anio_range else None,
            edad_range=tuple(edad_range) if edad_range else None,
            tiene_tel=tiene_tel, estado_lada=lada or [],
        )
        page_size   = PAGE_SIZE_ADMIN if role == ROLE_ADMIN else PAGE_SIZE_VIEWER
        total_pages = max(1, -(-len(df_f) // page_size))
        page        = int(current_page or 0)

        if triggered == "btn-prev-page":
            return max(0, page - 1)
        if triggered == "btn-next-page":
            return min(total_pages - 1, page + 1)
        return no_update

    # ── Callback: cross-filter — clic en chart municipios ────────────────────
    @app.callback(
        Output("dd-municipio",    "value", allow_duplicate=True),
        Input("chart-municipios", "clickData"),
        State("dd-municipio",     "value"),
        prevent_initial_call=True,
    )
    def chart_municipios_click(click_data, current):
        if not click_data:
            return no_update
        try:
            municipio = click_data["points"][0]["y"]   # barra horizontal
        except (KeyError, IndexError):
            return no_update
        current = list(current or [])
        if municipio and municipio not in current:
            current.append(municipio)
        return current or no_update

    # ── Callback: cross-filter — clic en barras apiladas municipio×sexo ──────
    @app.callback(
        Output("dd-municipio",   "value", allow_duplicate=True),
        Input("chart-mun-sexo",  "clickData"),
        State("dd-municipio",    "value"),
        prevent_initial_call=True,
    )
    def chart_mun_sexo_click(click_data, current):
        if not click_data:
            return no_update
        try:
            municipio = click_data["points"][0]["x"]   # barra vertical
        except (KeyError, IndexError):
            return no_update
        current = list(current or [])
        if municipio and municipio not in current:
            current.append(municipio)
        return current or no_update

    # ── Callback: cross-filter — clic en chart cobertura tel ─────────────────
    @app.callback(
        Output("dd-municipio",       "value", allow_duplicate=True),
        Input("chart-tel-cobertura", "clickData"),
        State("dd-municipio",        "value"),
        prevent_initial_call=True,
    )
    def chart_tel_click(click_data, current):
        if not click_data:
            return no_update
        try:
            municipio = click_data["points"][0]["y"]   # barra horizontal
        except (KeyError, IndexError):
            return no_update
        current = list(current or [])
        if municipio and municipio not in current:
            current.append(municipio)
        return current or no_update

    # ── Callback: cross-filter — clic en dona de sexo ────────────────────────
    @app.callback(
        Output("dd-sexo",    "value", allow_duplicate=True),
        Input("chart-sexo",  "clickData"),
        State("dd-sexo",     "value"),
        prevent_initial_call=True,
    )
    def chart_sexo_click(click_data, current):
        if not click_data:
            return no_update
        try:
            label = click_data["points"][0]["label"]
        except (KeyError, IndexError):
            return no_update
        val = "M" if label == "Masculino" else ("F" if label == "Femenino" else None)
        if not val:
            return no_update
        current = list(current or [])
        if val not in current:
            current.append(val)
        return current


# ─────────────────────────────────────────────────────────────────────────────
# HELPERS DE TABLA Y ENMASCARAMIENTO
# ─────────────────────────────────────────────────────────────────────────────
def _mask_curp(value: str) -> str:
    v = str(value).strip()
    if len(v) <= 6:
        return "***"
    return v[:4] + "*" * (len(v) - 6) + v[-2:]


def _mask_tel(value: str) -> str:
    v = str(value).strip()
    if not v:
        return v
    if len(v) <= 4:
        return "***"
    return v[:2] + "*" * (len(v) - 4) + v[-2:]


def _mask_text(value: str, visible: int = 3) -> str:
    v = str(value).strip()
    if not v or v in ("Sin dato", "Sin colonia", "Sin municipio"):
        return v
    if len(v) <= visible:
        return v[0] + "**"
    return v[:visible] + "***"


def _mask_cp(value: str) -> str:
    v = str(value).strip()
    if not v:
        return v
    if len(v) <= 2:
        return "**"
    return v[:2] + "*" * (len(v) - 2)


def _mask_sensitive_df(df: pd.DataFrame) -> pd.DataFrame:
    masked = df.copy()
    if "curp" in masked.columns:
        masked["curp"] = masked["curp"].apply(_mask_curp)
    if "tel_display" in masked.columns:
        masked["tel_display"] = masked["tel_display"].apply(_mask_tel)
    if "colonia" in masked.columns:
        masked["colonia"] = masked["colonia"].apply(_mask_text)
    if "calle" in masked.columns:
        masked["calle"] = masked["calle"].apply(_mask_text)
    if "cp" in masked.columns:
        masked["cp"] = masked["cp"].apply(_mask_cp)
    return masked


def _build_table(df: pd.DataFrame) -> html.Table:
    th = {
        "padding": ".45rem .7rem", "textAlign": "left",
        "fontSize": ".72rem", "color": C["muted"],
        "borderBottom": f"2px solid {C['border']}",
        "whiteSpace": "nowrap", "textTransform": "uppercase",
        "letterSpacing": ".04em",
    }
    td = {
        "padding": ".4rem .7rem", "fontSize": ".78rem",
        "borderBottom": f"1px solid {C['border']}",
        "color": C["text"], "whiteSpace": "nowrap",
        "maxWidth": "200px", "overflow": "hidden",
        "textOverflow": "ellipsis",
    }
    headers = [COL_LABELS.get(col, col.upper()) for col in df.columns]
    return html.Table(
        style={"width": "100%", "borderCollapse": "collapse"},
        children=[
            html.Thead(html.Tr([html.Th(h, style=th) for h in headers])),
            html.Tbody([
                html.Tr([
                    html.Td(
                        "Masculino" if (col == "sexo" and str(v) == "M") else
                        "Femenino"  if (col == "sexo" and str(v) == "F") else str(v),
                        style=td
                    )
                    for col, v in zip(df.columns, row)
                ])
                for row in df.itertuples(index=False)
            ]),
        ],
    )