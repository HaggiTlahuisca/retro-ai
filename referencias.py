"""Referencias bibliográficas de los recursos didácticos (Manual de citas y referencias).

Las referencias NO las redactan los agentes de IA: se construyen aquí con Python a partir
de los datos capturados en el sitio web (autor, fecha, título, formato y plataforma) y se
agregan después de la firma. Los datos se guardan en una tabla propia (referencias_recursos)
ligada a la URL del recurso, por lo que no se modifica la tabla de recursos existente.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any

_URL_RE = re.compile(r"https?://[^\s<>\"']+", re.IGNORECASE)
_YT_RE = re.compile(
    r"(?:youtu\.be/|youtube\.com/(?:watch\?(?:[^#\s]*&)?v=|embed/|shorts/|live/))([A-Za-z0-9_-]{6,})",
    re.IGNORECASE,
)
_COLUMNAS = ["clave", "url", "autor", "fecha", "titulo", "formato", "plataforma"]
_SQL_TABLA = """
    CREATE TABLE IF NOT EXISTS referencias_recursos (
        clave TEXT PRIMARY KEY,
        url TEXT NOT NULL,
        autor TEXT DEFAULT '',
        fecha TEXT DEFAULT '',
        titulo TEXT DEFAULT '',
        formato TEXT DEFAULT '',
        plataforma TEXT DEFAULT ''
    )
"""


def limpiar_url(url: str) -> str:
    return (url or "").strip().rstrip(".,;:)]}'\"*")


def clave_url(url: str) -> str:
    """Identificador estable de la URL (youtu.be y youtube.com/watch apuntan a la misma clave)."""
    u = limpiar_url(url)
    m = _YT_RE.search(u)
    if m:
        return "yt:" + m.group(1)
    u = re.sub(r"^https?://", "", u, flags=re.IGNORECASE)
    u = re.sub(r"^www\.", "", u, flags=re.IGNORECASE)
    u = u.split("#")[0].rstrip("/")
    return "web:" + u.lower()


def _conexion() -> Any:
    from database import DatabaseManager
    return DatabaseManager().connect()


def _fila_a_dict(row: Any) -> dict[str, str]:
    try:
        return dict(row)
    except Exception:
        return dict(zip(_COLUMNAS, row))


def _t(valor: Any) -> str:
    return str(valor or "").strip()


def guardar_referencia(url: str, autor: str, fecha: str, titulo: str, formato: str, plataforma: str) -> None:
    clave = clave_url(url)
    if clave in ("web:", "yt:"):
        return
    with _conexion() as conn:
        conn.execute(_SQL_TABLA)
        conn.execute(
            "INSERT INTO referencias_recursos (clave, url, autor, fecha, titulo, formato, plataforma) "
            "VALUES (?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(clave) DO UPDATE SET url = excluded.url, autor = excluded.autor, "
            "fecha = excluded.fecha, titulo = excluded.titulo, formato = excluded.formato, "
            "plataforma = excluded.plataforma",
            (clave, limpiar_url(url), _t(autor), _t(fecha), _t(titulo), _t(formato), _t(plataforma)),
        )


def obtener_referencia(url: str) -> dict[str, str] | None:
    clave = clave_url(url)
    try:
        with _conexion() as conn:
            conn.execute(_SQL_TABLA)
            cur = conn.execute(
                "SELECT clave, url, autor, fecha, titulo, formato, plataforma "
                "FROM referencias_recursos WHERE clave = ?",
                (clave,),
            )
            row = cur.fetchone()
        return _fila_a_dict(row) if row else None
    except Exception:
        return None


def _con_punto(texto: str) -> str:
    texto = _t(texto)
    if not texto:
        return ""
    return texto if texto[-1] in ".!?" else texto + "."


def _anio(fecha: str) -> str:
    m = re.search(r"\b(1\d{3}|2\d{3})\b", fecha or "")
    return m.group(1) if m else "s. f."


def formatear_referencia(datos: dict[str, str], url: str) -> str:
    """Autor. (Fecha). Título [Formato]. Plataforma. URL"""
    autor = _t(datos.get("autor"))
    titulo = _t(datos.get("titulo"))
    if not autor or not titulo:
        return ""
    fecha = _t(datos.get("fecha")) or "s. f."
    formato = _t(datos.get("formato"))
    if formato.lower() in ("sin formato", "ninguno"):
        formato = ""
    plataforma = _t(datos.get("plataforma"))

    partes = [_con_punto(autor), f"({fecha})."]
    partes.append(f"{titulo} [{formato}]." if formato else _con_punto(titulo))
    if plataforma:
        partes.append(_con_punto(plataforma))
    partes.append(limpiar_url(url))
    return " ".join(partes)


def referencia_desde_url(url: str) -> str:
    datos = obtener_referencia(url)
    return formatear_referencia(datos, url) if datos else ""


def cita_en_texto(url: str) -> str:
    """Cita parentética para el cuerpo de la retroalimentación, por ejemplo (Autor, 2025)."""
    datos = obtener_referencia(url)
    if not datos:
        return ""
    autor = _t(datos.get("autor")).rstrip(".")
    if not autor or not _t(datos.get("titulo")):
        return ""
    return f"({autor}, {_anio(_t(datos.get('fecha')))})"


def _orden(ref: str) -> str:
    sin_tildes = unicodedata.normalize("NFD", ref)
    return "".join(c for c in sin_tildes if unicodedata.category(c) != "Mn").casefold()


def referencias_para_texto(texto: str) -> list[str]:
    """Referencias (orden alfabético) de los recursos con datos capturados cuyo enlace aparece en el texto."""
    vistos: set[str] = set()
    refs: list[str] = []
    for m in _URL_RE.finditer(texto or ""):
        url = limpiar_url(m.group(0))
        clave = clave_url(url)
        if clave in vistos:
            continue
        vistos.add(clave)
        ref = referencia_desde_url(url)
        if ref:
            refs.append(ref)
    return sorted(refs, key=_orden)
