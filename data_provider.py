"""
data_provider.py
================
Módulo de carga, limpieza y filtrado de datos.
Centraliza toda la lógica de Pandas; el dashboard consume
DataFrames ya limpios y listos para graficar.
"""

import os
import logging
import pandas as pd

logger = logging.getLogger(__name__)

# ── Ruta al CSV ───────────────────────────────────────────────────────────────
DATA_PATH = os.path.join(os.path.dirname(__file__), "data", "dbo.oaxaca1.csv.csv")

# Bounding-box de México (filtro geográfico suave)
_MX_LAT  = (14.5, 32.7)
_MX_LON  = (-117.2, -86.7)

# Año de referencia para calcular edades
_REF_YEAR = 2025

# Grupos de edad
GRUPOS_EDAD = [
    (0,  17,  "0-17"),
    (18, 25,  "18-25"),
    (26, 35,  "26-35"),
    (36, 45,  "36-45"),
    (46, 55,  "46-55"),
    (56, 65,  "56-65"),
    (66, 200, "66+"),
]


# ── Carga principal ───────────────────────────────────────────────────────────
def load_data() -> pd.DataFrame:
    """
    Carga el CSV, normaliza columnas, limpia coordenadas y devuelve
    un DataFrame listo para el dashboard.
    """
    if not os.path.exists(DATA_PATH):
        raise FileNotFoundError(
            f"No se encontró el archivo de datos en:\n  {DATA_PATH}\n"
            "Coloca tu CSV en esa ruta o ajusta DATA_PATH en data_provider.py"
        )

    try:
        df = pd.read_csv(DATA_PATH, encoding="utf-8", low_memory=False)
    except UnicodeDecodeError:
        df = pd.read_csv(DATA_PATH, encoding="latin1", low_memory=False)

    logger.info("CSV cargado: %d filas, %d columnas", len(df), len(df.columns))

    # Normalizar nombres de columnas
    df.columns = df.columns.str.strip().str.lower()

    # ── Coordenadas ──────────────────────────────────────────────────────────
    for raw, norm in [("y", "latitud"), ("x", "longitud")]:
        if raw in df.columns:
            df[norm] = pd.to_numeric(df[raw], errors="coerce")
    df = df.dropna(subset=["latitud", "longitud"])
    df = df[
        df["latitud"].between(*_MX_LAT) &
        df["longitud"].between(*_MX_LON)
    ]

    # ── Campos de texto clave ─────────────────────────────────────────────────
    _ensure_col(df, "curp",            default="")
    _ensure_col(df, "nombre_completo", default="")
    _ensure_col(df, "nombre",          default="")
    _ensure_col(df, "paterno",         default="")
    _ensure_col(df, "materno",         default="")
    _ensure_col(df, "sexo",            default="Sin dato")
    _ensure_col(df, "estado",          default="Sin dato")
    _ensure_col(df, "municipio",       default="Sin municipio")
    _ensure_col(df, "colonia",         default="Sin colonia")
    _ensure_col(df, "cp",              default="")
    _ensure_col(df, "folio",           default="")
    _ensure_col(df, "cve",             default="")
    _ensure_col(df, "calle",           default="")

    # Teléfonos
    _ensure_col(df, "msisdn",      default="")
    _ensure_col(df, "num_tel",     default="")
    _ensure_col(df, "lada",        default="")
    _ensure_col(df, "estado_lada", default="Sin dato")

    # Forzar tipo string (vienen como float/NaN cuando la columna está vacía en el CSV)
    for _tc in ["msisdn", "num_tel", "lada", "estado_lada"]:
        df[_tc] = (
            df[_tc].astype(str).str.strip()
            .replace({"nan": "", "none": "", "None": "", "NaN": ""})
            .str.replace(r"\.0$", "", regex=True)   # quita el ".0" de floats
        )

    # ── Limpiar texto ─────────────────────────────────────────────────────────
    text_cols = ["curp", "nombre_completo", "nombre", "paterno", "materno",
                 "sexo", "estado", "municipio", "colonia", "estado_lada"]
    for col in text_cols:
        df[col] = (
            df[col].astype(str).str.strip()
            .replace({"nan": "", "none": "", "None": "", "NaN": ""})
        )

    # Título en municipio y colonia para mejor presentación
    for col in ["municipio", "colonia", "estado"]:
        df[col] = df[col].str.title().replace({"": "Sin dato", "Nan": "Sin dato"})

    # Normalizar sexo → M / F / Sin dato
    # Convención CURP mexicana: H = Hombre, M = Mujer
    # También se aceptan variantes escritas
    df["sexo"] = (
        df["sexo"].str.upper()
        .map(lambda v: "M" if v in ("H", "MASCULINO", "HOMBRE", "MASC")
                  else "F" if v in ("M", "F", "FEMENINO", "MUJER", "MUJ", "FEM")
                  else "Sin dato")
    )

    # ── Año de nacimiento ─────────────────────────────────────────────────────
    if "anio_nac" in df.columns:
        df["anio"] = pd.to_numeric(df["anio_nac"], errors="coerce")
    elif "anio" in df.columns:
        df["anio"] = pd.to_numeric(df["anio"], errors="coerce")
    else:
        df["anio"] = None

    # Fecha de nacimiento
    if "fecnac" in df.columns:
        df["fecnac"] = pd.to_datetime(df["fecnac"], errors="coerce")
        # Rellenar anio desde fecnac cuando falta
        mask = df["anio"].isna() & df["fecnac"].notna()
        df.loc[mask, "anio"] = df.loc[mask, "fecnac"].dt.year
    else:
        df["fecnac"] = pd.NaT

    df = df.dropna(subset=["anio"])
    df["anio"] = df["anio"].astype(int)

    # Edad calculada
    df["edad"] = _REF_YEAR - df["anio"]
    df.loc[df["edad"] < 0, "edad"] = 0

    # Grupo de edad
    df["grupo_edad"] = df["edad"].apply(_asignar_grupo)

    # ── Teléfono disponible ───────────────────────────────────────────────────
    df["tiene_tel"] = (
        (df["msisdn"].str.strip() != "") | (df["num_tel"].str.strip() != "")
    )
    df["tel_display"] = df.apply(
        lambda r: r["msisdn"] if r["msisdn"].strip() else r["num_tel"],
        axis=1,
    )

    # ── Nombre de display (preferir nombre_completo) ──────────────────────────
    df["nombre_display"] = df.apply(
        lambda r: r["nombre_completo"] if r["nombre_completo"].strip()
        else (r["nombre"] + " " + r["paterno"] + " " + r["materno"]).strip(),
        axis=1,
    )

    # ── CP como string limpio ─────────────────────────────────────────────────
    df["cp"] = df["cp"].astype(str).str.split(".").str[0].str.strip().replace({"nan": "", "0": ""})

    # ── Hover tooltips para el mapa ──────────────────────────────────────────
    df["hover"]        = df.apply(_build_hover, axis=1)
    df["hover_viewer"] = df.apply(_build_hover_viewer, axis=1)

    logger.info("Datos limpios: %d filas válidas", len(df))
    return df.reset_index(drop=True)


# ── Helpers internos ──────────────────────────────────────────────────────────
def _ensure_col(df: pd.DataFrame, col: str, default: str) -> None:
    if col not in df.columns:
        df[col] = default


def _asignar_grupo(edad: int) -> str:
    for lo, hi, label in GRUPOS_EDAD:
        if lo <= edad <= hi:
            return label
    return "Sin dato"


def _build_hover_viewer(row: pd.Series) -> str:
    """Hover sin datos sensibles (sin CURP ni teléfono) para rol viewer."""
    parts = []
    nombre = row.get("nombre_display", "").strip()
    if nombre:
        first = nombre.split()[0] if nombre else ""
        parts.append(f"<b>{first}***</b>")
    if row.get("municipio", "") not in ("Sin Municipio", "Sin dato", ""):
        parts.append(f"Municipio: {row['municipio']}")
    sexo = row.get("sexo", "")
    if sexo in ("M", "F"):
        parts.append(f"Sexo: {'Masculino' if sexo == 'M' else 'Femenino'}")
    if "anio" in row and pd.notna(row["anio"]):
        parts.append(f"Año nac.: {int(row['anio'])}")
    col = row.get("colonia", "")
    if col not in ("Sin Colonia", "Sin dato", ""):
        parts.append(f"Col.: {col[:4]}***")
    return "<br>".join(parts) if parts else "Sin información"


def _build_hover(row: pd.Series) -> str:
    parts = []
    nombre = row.get("nombre_display", "").strip()
    if nombre:
        parts.append(f"<b>{nombre}</b>")
    if row.get("curp", "").strip():
        parts.append(f"CURP: {row['curp']}")
    if row.get("municipio", "") not in ("Sin Municipio", "Sin dato", ""):
        parts.append(f"Municipio: {row['municipio']}")
    sexo = row.get("sexo", "")
    if sexo in ("M", "F"):
        parts.append(f"Sexo: {'Masculino' if sexo == 'M' else 'Femenino'}")
    if "anio" in row and pd.notna(row["anio"]):
        parts.append(f"Año nac.: {int(row['anio'])}")
    tel = row.get("tel_display", "").strip()
    if tel:
        parts.append(f"Tel: {tel}")
    if row.get("colonia", "") not in ("Sin Colonia", "Sin dato", ""):
        parts.append(f"Col.: {row['colonia']}")
    return "<br>".join(parts) if parts else "Sin información"


# ── API pública ───────────────────────────────────────────────────────────────
def get_filter_options(df: pd.DataFrame) -> dict:
    """Devuelve los valores únicos para poblar filtros y límites del RangeSlider."""
    return {
        "sexo":        sorted(df["sexo"].dropna().unique().tolist()),
        "municipio":   sorted(df["municipio"].dropna().unique().tolist()),
        "colonia":     sorted(df["colonia"].dropna().unique().tolist()),
        "estado_lada": sorted(df["estado_lada"].dropna().unique().tolist()),
        "anio_min":    int(df["anio"].min()) if not df.empty else 2000,
        "anio_max":    int(df["anio"].max()) if not df.empty else 2000,
        "edad_min":    int(df["edad"].min()) if not df.empty else 0,
        "edad_max":    int(df["edad"].max()) if not df.empty else 99,
    }


def get_colonias_by_municipio(df: pd.DataFrame, municipios: list | None) -> list:
    """
    Devuelve las colonias únicas y ordenadas que pertenecen a los municipios
    indicados. Si `municipios` está vacío o es None, devuelve todas las colonias.
    """
    if municipios:
        subset = df[df["municipio"].isin(municipios)]
    else:
        subset = df
    return sorted(subset["colonia"].dropna().unique().tolist())


def apply_filters(
    df: pd.DataFrame,
    curp:        str | None = None,
    nombre:      str | None = None,
    sexo:        list | None = None,
    municipios:  list | None = None,
    colonias:    list | None = None,
    cp:          str | None = None,
    anio_range:  tuple | None = None,
    edad_range:  tuple | None = None,
    tiene_tel:   bool | None = None,
    estado_lada: list | None = None,
    folio:       str | None = None,
    cve:         str | None = None,
) -> pd.DataFrame:
    """Aplica los filtros del dashboard y devuelve el sub-DataFrame."""
    f = df.copy()

    if curp and curp.strip():
        f = f[f["curp"].str.upper() == curp.strip().upper()]

    if nombre and nombre.strip():
        needle = nombre.strip().lower()
        f = f[f["nombre_display"].str.lower().str.contains(needle, na=False)]

    if folio and folio.strip():
        f = f[f["folio"].astype(str).str.contains(folio.strip(), na=False)]

    if cve and cve.strip():
        f = f[f["cve"].astype(str).str.contains(cve.strip(), na=False)]

    if sexo:
        f = f[f["sexo"].isin(sexo)]

    if municipios:
        f = f[f["municipio"].isin(municipios)]

    if colonias:
        f = f[f["colonia"].isin(colonias)]

    if cp and cp.strip():
        f = f[f["cp"].str.startswith(cp.strip())]

    if anio_range and len(anio_range) == 2:
        f = f[f["anio"].between(int(anio_range[0]), int(anio_range[1]))]

    if edad_range and len(edad_range) == 2:
        f = f[f["edad"].between(int(edad_range[0]), int(edad_range[1]))]

    if tiene_tel is True:
        f = f[f["tiene_tel"]]
    elif tiene_tel is False:
        f = f[~f["tiene_tel"]]

    if estado_lada:
        f = f[f["estado_lada"].isin(estado_lada)]

    return f.reset_index(drop=True)