import asyncio
import unittest
from collections import Counter
from unittest.mock import AsyncMock, MagicMock, patch

from agent import ghl_anegocios
from agent.ghl_anegocios import items_factura, pagos_pendientes, preparar


class TestPreparar(unittest.TestCase):
    def test_relleno_y_correos(self):
        datos = {
            "dir": [["Perez Ana", "5530469425", "blancavg1977@gmail.com"],
                    ["Lopez Eva", "5530469425", "eva@x.com"],
                    ["Ruiz Sol", "55 3046 9425", ""],
                    ["Neri Cris", "5511472944", ""], ["Nery Cris", "5511472944", ""],
                    ["GARCIA  ARMIDA", "7711238323", "a@x.com"], ["Garcia Armida", "7711238323", "a@x.com"]],
            "notas": {"1": ["2026-11-01", "garcia armida", 100, 0, []], "2": ["2026-11-02", "", 50, 0, []]},
            "abonos": [],
        }
        p = preparar(datos)
        cl = p["clientas"]
        self.assertEqual(cl["PEREZ ANA"]["tel"], "")          # teléfono de relleno (3 clientas)
        self.assertEqual(cl["PEREZ ANA"]["correo"], "")       # correo del equipo
        self.assertEqual(cl["LOPEZ EVA"]["correo"], "eva@x.com")
        self.assertEqual(cl["NERI CRIS"]["tel"], "5511472944")  # 2 nombres: sí sirve
        self.assertEqual(cl["GARCIA ARMIDA"]["correo"], "a@x.com")  # duplicado de la misma clienta
        self.assertEqual(len(cl["GARCIA ARMIDA"]["tickets"]), 1)
        self.assertEqual([t["folio"] for t in p["sin_clienta"]], ["2"])


class TestFactura(unittest.TestCase):
    def test_descuento(self):
        items, d = items_factura({"total": 6249, "lineas": [["A", 3999, 3999], ["B", 3500, 3500]]})
        self.assertEqual(d, 1250)
        self.assertEqual(sum(i["amount"] * i["qty"] for i in items) - d, 6249)

    def test_cantidad(self):
        items, d = items_factura({"total": 1000, "lineas": [["A", 500, 1000]]})
        self.assertEqual((items[0]["qty"], items[0]["amount"], d), (2, 500, 0))

    def test_cargo_extra(self):
        items, d = items_factura({"total": 1050, "lineas": [["A", 1000, 1000]]})
        self.assertEqual(sum(i["amount"] * i["qty"] for i in items) - d, 1050)


class TestPagos(unittest.TestCase):
    T = {"total": 3000, "abonos": [("2026-11-01 10:00", {"cash": 500}),
                                   ("2026-11-05 11:00", {"card": 1000, "bank_transfer": 500})]}

    def test_todos(self):
        p = pagos_pendientes(self.T, 0)
        self.assertEqual([(x["modo"], x["monto"]) for x in p], [("cash", 500), ("card", 1000), ("bank_transfer", 500)])

    def test_salta_ya_registrados(self):
        p = pagos_pendientes(self.T, 500)
        self.assertEqual([(x["modo"], x["monto"]) for x in p], [("card", 1000), ("bank_transfer", 500)])
        self.assertEqual(pagos_pendientes(self.T, 2000), [])

    def test_sobrepago_se_topa(self):
        t = {"total": 3500, "abonos": [("2026-11-01", {"card": 4000})]}
        self.assertEqual([x["monto"] for x in pagos_pendientes(t, 0)], [3500])


class TestTelefonoFaltante(unittest.TestCase):
    def correr(self, tel_ghl, directorio, status=200):
        cl = preparar({"dir": directorio, "notas": {}, "abonos": []})["clientas"]["PEREZ ANA"]
        contacto = {"id": "c1", "tags": ["anegocios"], "phone": tel_ghl}
        c, cuenta = MagicMock(), Counter()
        c.put = AsyncMock(return_value=MagicMock(status_code=status))
        with patch.object(ghl_anegocios.ghl, "_buscar_contacto_tel", AsyncMock(return_value=None)), \
             patch.object(ghl_anegocios, "_por_nombre", AsyncMock(return_value=contacto)):
            res = asyncio.run(ghl_anegocios._asegurar_contacto(c, cl, cuenta))
        return res, c.put, cuenta

    def test_se_agrega_si_falta(self):
        res, put, cuenta = self.correr(None, [["Perez Ana", "7710000001", ""]])
        put.assert_awaited_once_with("/contacts/c1", json={"phone": "+5217710000001"})
        self.assertEqual((res["phone"], cuenta["telefonos_agregados"]), ("+5217710000001", 1))

    def test_no_sobrescribe(self):
        _, put, _ = self.correr("+5217719999999", [["Perez Ana", "7710000001", ""]])
        put.assert_not_awaited()

    def test_compartido_no_se_copia(self):
        for n in (2, 3):
            filas = [[x, "7710000001", ""] for x in ("Perez Ana", "Lopez Eva", "Ruiz Sol")[:n]]
            _, put, _ = self.correr(None, filas)
            put.assert_not_awaited()

    def test_rechazo_no_truena(self):
        res, _, cuenta = self.correr(None, [["Perez Ana", "7710000001", ""]], status=400)
        self.assertIsNone(res["phone"])
        self.assertEqual(cuenta["telefonos_agregados"], 0)


if __name__ == "__main__":
    unittest.main()
