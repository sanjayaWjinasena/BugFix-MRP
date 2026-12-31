"""Cancelled serial numbers (bug sheet, Manufacturing, 21/Dec).

Serials of a cancelled manufacturing order (and the unused serials of a closed
mass-produced batch) are kept and marked Cancelled instead of being deleted: deleting
a number such as 002 after 003 exists left gaps that could be filled again.
A cancelled serial cannot be used on a stock move.
"""

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class StockLot(models.Model):
    _inherit = "stock.lot"

    cancelled = fields.Boolean(
        string="Cancelled",
        readonly=True,
        copy=False,
        tracking=True,
        help="Serial number of a cancelled manufacturing order (or left unused when "
        "its mass-produced batch closed). Kept so the number is not issued again; it "
        "cannot be used on a stock move.",
    )

    def _jin_mark_cancelled(self, reason):
        """Mark these serials Cancelled (kept, not deleted) and note why."""
        todo = self.filtered(lambda lot: not lot.cancelled)
        if not todo:
            return todo
        todo.write({"cancelled": True})
        for lot in todo:
            lot.message_post(body=reason)
        return todo


class StockMoveLine(models.Model):
    _inherit = "stock.move.line"

    @api.constrains("lot_id")
    def _check_jin_lot_not_cancelled(self):
        for line in self:
            if line.lot_id.cancelled and line.state != "cancel":
                raise ValidationError(
                    _(
                        "Serial number %(lot)s of %(product)s is cancelled (its "
                        "manufacturing order was cancelled) and cannot be used.",
                        lot=line.lot_id.name,
                        product=line.product_id.display_name,
                    )
                )
