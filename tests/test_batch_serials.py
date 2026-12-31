"""Mass-produced batches: serial selection and clean-up (bug sheet, Manufacturing
rows 11 and 12)."""

from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestBatchSerials(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.product = cls.env["product.product"].create(
            {"name": "Batch Serial Product", "type": "product", "tracking": "serial"}
        )

    def _production(self, **vals):
        return self.env["mrp.production"].create(
            dict(
                product_id=self.product.id,
                product_qty=1,
                product_uom_id=self.product.uom_id.id,
                company_id=self.company.id,
                **vals,
            )
        )

    def _lot(self, name, production):
        return self.env["stock.lot"].create(
            {
                "name": name,
                "product_id": self.product.id,
                "company_id": self.company.id,
                "production_id": production.id,
                "production_order": production.original_mo,
            }
        )

    def test_original_mo_kept_when_mass_produced(self):
        """Original MO is set on create only: marking an order mass-produced no
        longer cuts 4 characters off its name."""
        production = self._production()
        self.assertEqual(production.original_mo, production.name)
        production.write({"mass_produced": True})
        self.assertEqual(production.original_mo, production.name)

    def test_original_mo_of_backorder(self):
        """Only a -NNN backorder suffix is stripped."""
        backorder = self._production(name="TEST/MO/00001-002", mass_produced=True)
        self.assertEqual(backorder.original_mo, "TEST/MO/00001")
        plain = self._production(name="TEST/MO/00003", mass_produced=True)
        self.assertEqual(plain.original_mo, "TEST/MO/00003")

    def test_batch_serials_exclude_used(self):
        first = self._production()
        first.mass_produced = True
        lot1, lot2, lot3 = (self._lot(n, first) for n in ("BS-1", "BS-2", "BS-3"))
        first.lot_producing_id = lot1
        second = self._production()
        second.write({"mass_produced": True, "original_mo": first.original_mo})
        self.assertEqual(first.jin_batch_serial_ids, lot1 | lot2 | lot3)
        # lot1 is the serial being produced by the first order
        self.assertEqual(second.jin_batch_serial_ids, lot2 | lot3)
        # a serial in stock is used too
        location = (
            self.env["stock.warehouse"]
            .search([("company_id", "=", self.company.id)], limit=1)
            .lot_stock_id
        )
        self.env["stock.quant"]._update_available_quantity(
            self.product, location, 1, lot_id=lot3
        )
        second.invalidate_recordset(["jin_batch_serial_ids"])
        self.assertEqual(second.jin_batch_serial_ids, lot2)

    def test_mark_done_refuses_serial_outside_batch(self):
        production = self._production()
        production.mass_produced = True
        self._lot("BS-10", production)
        stranger = self.env["stock.lot"].create(
            {
                "name": "OUTSIDE-1",
                "product_id": self.product.id,
                "company_id": self.company.id,
            }
        )
        production.lot_producing_id = stranger
        with self.assertRaises(UserError):
            production._jin_check_batch_serial()

    def test_unused_serials_released_when_batch_closed(self):
        first = self._production()
        first.mass_produced = True
        lots = self._lot("BS-20", first) | self._lot("BS-21", first)
        second = self._production()
        second.write({"mass_produced": True, "original_mo": first.original_mo})
        second.action_cancel()
        # the first order is still open: nothing is cancelled
        self.assertFalse(any(lots.mapped("cancelled")))
        first.action_cancel()
        # kept, marked Cancelled (bug sheet, Manufacturing, 21/Dec)
        self.assertEqual(lots.exists(), lots)
        self.assertTrue(all(lots.mapped("cancelled")))

    def test_cancel_serial_nos(self):
        production = self._production()
        production.mass_produced = True
        lots = self._lot("BS-30", production) | self._lot("BS-31", production)
        production.lot_producing_id = lots[0]
        production._jin_cancel_serial_nos()
        self.assertEqual(lots.exists(), lots)
        self.assertTrue(all(lots.mapped("cancelled")))
        self.assertTrue(production.serial_cancelled)
        self.assertFalse(production.mass_produced)

    def test_cancelled_order_cancels_its_serial(self):
        """A cancelled normal order: the serial created for it is kept, Cancelled."""
        production = self._production()
        lot = self._lot("NS-1", production)
        production.lot_producing_id = lot
        production.action_cancel()
        self.assertTrue(lot.exists())
        self.assertTrue(lot.cancelled)

    def test_cancelled_backorder_serial_not_offered_again(self):
        """A cancelled backorder of a batch cancels its serial; the batch's other
        orders are no longer offered it."""
        first = self._production()
        first.mass_produced = True
        lot1, lot2 = self._lot("BS-40", first), self._lot("BS-41", first)
        second = self._production()
        second.write({"mass_produced": True, "original_mo": first.original_mo})
        second.lot_producing_id = lot2
        second.action_cancel()
        self.assertTrue(lot2.cancelled)
        self.assertFalse(lot1.cancelled)
        first.invalidate_recordset(["jin_batch_serial_ids"])
        self.assertEqual(first.jin_batch_serial_ids, lot1)
