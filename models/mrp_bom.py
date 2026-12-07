from odoo import api, fields, models


class MrpBom(models.Model):
    _inherit = "mrp.bom"

    bom_total_general_cost = fields.Float(
        string="Total General Cost",
        readonly=True,
        store=False,
        compute="_compute_bom_total_general_cost",
    )
    bom_total_labour_cost = fields.Float(
        string="Total Labour Cost",
        readonly=True,
        store=False,
        compute="_compute_bom_total_labour_cost",
    )
    bom_total_material_cost = fields.Float(
        string="Total Material Cost",
        readonly=True,
        store=True,
        compute="_compute_bom_total_material_cost",
    )
    bom_total_overhead_cost = fields.Float(
        string="Total Overhead Cost",
        readonly=True,
        store=False,
        compute="_compute_bom_total_overhead_cost",
    )
    accounting_currency_id = fields.Many2one("res.currency", string="Currency")
    direct_general_cost = fields.One2many(
        "mrp_bom_general_cost",
        "bom_general_cost_ids",
    )
    last_updated_date_cost = fields.Datetime(string="Last Updated Date (Cost)")
    one2many_field_4rhw9 = fields.One2many(
        "mrp_bom_material_cos",
        "bom_material_cost_ids",
        string="Direct Material Cost",
    )
    one2many_field_bOopH = fields.One2many(
        "mrp_bom_overhead_cos",
        "bom_overhead_cost_ids",
        string="Direct Overhead Cost",
    )
    one2many_field_jPlQP = fields.One2many(
        "mrp_bom_labour_cost",
        "bom_labour_cost_ids",
        string="Direct Labour Cost",
    )
    product_category = fields.Char(readonly=True, store=False)
    related_field_15j_1iv9vlere = fields.Char(
        string="New Related Field", readonly=True, store=False
    )

    # Ported from the Clear-DB Studio computes (same depends): planned BOM cost
    # totals are the sum of each cost line's total_cost.
    @api.depends(
        "direct_general_cost",
        "direct_general_cost.planned_qty",
        "direct_general_cost.cost",
        "direct_general_cost.total_cost",
    )
    def _compute_bom_total_general_cost(self):
        for rec in self:
            rec.bom_total_general_cost = sum(
                rec.direct_general_cost.mapped("total_cost")
            )

    @api.depends(
        "one2many_field_jPlQP",
        "one2many_field_jPlQP.planned_qty",
        "one2many_field_jPlQP.cost",
        "one2many_field_jPlQP.total_cost",
    )
    def _compute_bom_total_labour_cost(self):
        for rec in self:
            rec.bom_total_labour_cost = sum(
                rec.one2many_field_jPlQP.mapped("total_cost")
            )

    @api.depends(
        "one2many_field_4rhw9",
        "one2many_field_4rhw9.planned_qty",
        "one2many_field_4rhw9.cost",
        "one2many_field_4rhw9.total_cost",
    )
    def _compute_bom_total_material_cost(self):
        for rec in self:
            rec.bom_total_material_cost = sum(
                rec.one2many_field_4rhw9.mapped("total_cost")
            )

    @api.depends(
        "one2many_field_bOopH",
        "one2many_field_bOopH.planned_qty",
        "one2many_field_bOopH.cost",
        "one2many_field_bOopH.total_cost",
    )
    def _compute_bom_total_overhead_cost(self):
        for rec in self:
            rec.bom_total_overhead_cost = sum(
                rec.one2many_field_bOopH.mapped("total_cost")
            )
