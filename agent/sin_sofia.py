"""
Números con los que Sofía NUNCA habla: ni contesta ni les manda nada automático.

Hoy: la dueña de 2Body Pachuca (pedido de Joel, 9-dic-2026). El equipo humano sí puede
escribirle desde el celular, la consola o GHL: solo se apaga a Sofía.

Se comparan los últimos 10 dígitos, así da igual si llega como 52…, 521… o +52 ….
Para agregar más sin tocar código: variable SOFIA_SIN_SOFIA="5512345678,5587654321".
"""
from __future__ import annotations

import os

_FIJOS = {
    "5565826893",  # dueña de 2Body Pachuca
}


def _diez(tel: str) -> str:
    d = "".join(c for c in str(tel or "") if c.isdigit())
    return d[-10:]


def numeros() -> set[str]:
    extra = {_diez(t) for t in (os.getenv("SOFIA_SIN_SOFIA") or "").split(",") if _diez(t)}
    return _FIJOS | extra


def es_sin_sofia(tel: str) -> bool:
    """True si Sofía no debe hablar con este número (ni contestar ni mandar automáticos)."""
    t = str(tel or "")
    if t.startswith("msgr:"):
        return False
    d = _diez(t)
    return len(d) == 10 and d in numeros()


class ProveedorSinSofia:
    """
    Envoltura del proveedor para los envíos AUTOMÁTICOS (seguimiento, recordatorios,
    automatizaciones). A los números de la lista no les manda nada y responde True, para
    que el motor lo dé por hecho y no lo reintente. Todo lo demás pasa igual.
    """

    def __init__(self, base):
        self._base = base

    def __getattr__(self, nombre):
        return getattr(self._base, nombre)

    async def enviar_mensaje(self, telefono, *a, **k):
        if es_sin_sofia(telefono):
            return True
        return await self._base.enviar_mensaje(telefono, *a, **k)

    async def enviar_botones(self, telefono, *a, **k):
        if es_sin_sofia(telefono):
            return True
        return await self._base.enviar_botones(telefono, *a, **k)

    async def enviar_plantilla(self, telefono, *a, **k):
        if es_sin_sofia(telefono):
            return True
        return await self._base.enviar_plantilla(telefono, *a, **k)
