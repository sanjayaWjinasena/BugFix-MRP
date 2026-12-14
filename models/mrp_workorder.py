from odoo import fields, models


class MrpWorkorder(models.Model):
    _inherit = "mrp.workorder"

    original_mo = fields.Char(string="Original MO")
    ot_applicable = fields.Boolean(string="OT Applicable")
    # For the tablet view: the Serial dropdown lists only the order's batch serials
    # and the "+" (generate serial) button is hidden for mass-produced orders.
    mass_produced = fields.Boolean(related="production_id.mass_produced")
    jin_batch_serial_ids = fields.Many2many(
        related="production_id.jin_batch_serial_ids"
    )
