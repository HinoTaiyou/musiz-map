"""画面と map/index.html の地図をつなぐ。"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import streamlit.components.v1 as components

_LABEL_MAP = components.declare_component(
    "label_map",
    path=str(Path(__file__).resolve().parent),
)


def label_map(
    *,
    lat: float,
    lon: float,
    zoom: float,
    move: int,
    pin: dict[str, Any] | None,
    favorites: list[dict[str, Any]] | None = None,
    shares: list[dict[str, Any]] | None = None,
    here: dict[str, float] | None = None,
    height: int = 560,
) -> dict[str, Any] | None:
    value = _LABEL_MAP(
        lat=float(lat),
        lon=float(lon),
        zoom=float(zoom),
        move=int(move),
        pin=pin,
        favorites=list(favorites or []),
        shares=list(shares or []),
        here=here,
        height=int(height),
        default=None,
        key="musiz-label-map",
    )
    return value if isinstance(value, dict) else None
