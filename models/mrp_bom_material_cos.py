from odoo import api, fields, models


class XMrpBomMaterialCos(models.Model):
    """Studio custom model mrp_bom_material_cos (24-char truncated 'cost').
    Direct material cost line for BOM + production order costing.
    Referenced by mrp.bom O2M one2many_field_4rhw9 and
    mrp.production O2M direct_material_cost."""

    _name = "mrp_bom_material_cos"
    _inherit = ["mail.activity.mixin"]
    _description = "mrp.bom.material.cost"
    _rec_name = "name"
    _order = "sequence asc, id asc"

    active = fields.Boolean(default=True)
    name = fields.Char()
    actual_qty = fields.Float()
    bom_line_id = fields.Many2one(
        "mrp.bom.line", string="BOM Line", ondelete="set null"
    )
    bom_material_cost_ids = fields.Many2one(
        "mrp.bom", string="BOM Material Cost", ondelete="set null"
    )
    cost = fields.Float(
        string="Cost/Unit", compute="_compute_cost", store=True, readonly=True
    )
    accounting_currency_id = fields.Many2one("res.currency", string="Currency")
    line_id = fields.Many2one("mrp.bom.line", string="BOM Line ID", ondelete="cascade")
    operation_id = fields.Many2one("mrp.routing.workcenter", ondelete="set null")
    planned_qty = fields.Float()
    prod_bom_line_id = fields.Many2one(
        "stock.move", string="Prod. BOM Line ID", ondelete="cascade"
    )
    prod_bom_material_cost_ids = fields.Many2one(
        "mrp.production", string="Prod. BOM Material Cost", ondelete="set null"
    )
    product_id = fields.Many2one("product.product", ondelete="set null")
    sequence = fields.Integer()
    total_actual_cost = fields.Float(
        compute="_compute_total_actual_cost", store=True, readonly=True
    )
    total_cost = fields.Float(compute="_compute_total_cost", store=True, readonly=True)
    uom_id = fields.Many2one("uom.uom", string="UOM", ondelete="set null")

    # Ported from the Clear-DB Studio computes (same depends). Without them the
    # costs stayed 0, so the MO material totals and the finished-goods valuation
    # entry written by "Work Center Costing Model - Update Journal Entries" were 0.
    @api.depends("product_id")
    def _compute_cost(self):
        for rec in self:
            rec.cost = rec.product_id.standard_price

    @api.depends("actual_qty", "cost")
    def _compute_total_actual_cost(self):
        for rec in self:
            rec.total_actual_cost = rec.actual_qty * rec.cost

    @api.depends("planned_qty", "cost")
    def _compute_total_cost(self):
        for rec in self:
            rec.total_cost = rec.planned_qty * rec.cost


class XMrpBomMaterialCosGap(models.Model):
    _inherit = "mrp_bom_material_cos"
    _rec_name = "name"  # Clear-DB Studio model: records are named by name

    active = fields.Boolean()
    name = fields.Char()
