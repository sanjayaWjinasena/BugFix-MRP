from odoo import api, fields, models


class XMrpBomLabourCost(models.Model):
    """Studio custom model mrp_bom_labour_cost.
    Direct labour cost line for BOM + production order costing.
    Includes OT (overtime) breakdown fields.
    Referenced by mrp.bom O2M one2many_field_jPlQP and
    mrp.production O2M one2many_field_Fzcvl."""

    _name = "mrp_bom_labour_cost"
    _inherit = ["mail.activity.mixin"]
    _description = "mrp.bom.labour.cost"
    _rec_name = "name"
    _order = "sequence asc, id asc"

    active = fields.Boolean(default=True)
    name = fields.Char()
    actual_qty = fields.Float(string="Actual Hour")
    bom_labour_cost_ids = fields.Many2one(
        "mrp.bom", string="BOM Labour Cost", ondelete="set null"
    )
    cost = fields.Float(
        string="Cost/Hour", compute="_compute_costs", store=True, readonly=True
    )
    cost_ot = fields.Float(
        string="Cost/Hour(OT)", compute="_compute_costs", store=True, readonly=True
    )
    cost_without_ot = fields.Float(
        string="Cost/Hour(Labour Cost)",
        compute="_compute_costs",
        store=True,
        readonly=True,
    )
    accounting_currency_id = fields.Many2one("res.currency", string="Currency")
    operation_id = fields.Many2one("mrp.routing.workcenter", ondelete="cascade")
    planned_qty = fields.Float(string="Planned Hour")
    prod_bom_labour_cost_ids = fields.Many2one(
        "mrp.production", string="Prod. BOM Labour Cost", ondelete="set null"
    )
    prod_bom_line_id = fields.Many2one(
        "mrp.workorder", string="Prod. BOM Line ID", ondelete="cascade"
    )
    sequence = fields.Integer()
    total_actual_cost = fields.Float(
        compute="_compute_total_actual_costs", store=True, readonly=True
    )
    total_actual_cost_ot = fields.Float(
        string="Total Actual Cost (OT)",
        compute="_compute_total_actual_costs",
        store=True,
        readonly=True,
    )
    total_actual_cost_without_ot = fields.Float(
        string="Total Actual Cost (Labour Cost)",
        compute="_compute_total_actual_costs",
        store=True,
        readonly=True,
    )
    total_cost = fields.Float(compute="_compute_total_cost", store=True, readonly=True)

    # Ported from the Clear-DB Studio computes (same depends): the OT rate wins
    # when the work center has one, else the plain labour rate.
    @api.depends("operation_id")
    def _compute_costs(self):
        for rec in self:
            workcenter = rec.operation_id.workcenter_id
            rec.cost_ot = workcenter.ot_cost_per_hour
            rec.cost_without_ot = workcenter.labour_cost_hour
            if workcenter.ot_cost_per_hour > 0.0:
                rec.cost = workcenter.ot_cost_per_hour
            else:
                rec.cost = workcenter.labour_cost_hour

    @api.depends("actual_qty", "cost", "cost_ot", "cost_without_ot")
    def _compute_total_actual_costs(self):
        for rec in self:
            rec.total_actual_cost = rec.actual_qty * rec.cost
            rec.total_actual_cost_ot = rec.actual_qty * rec.cost_ot
            rec.total_actual_cost_without_ot = rec.actual_qty * rec.cost_without_ot

    @api.depends("planned_qty", "cost")
    def _compute_total_cost(self):
        for rec in self:
            rec.total_cost = rec.planned_qty * rec.cost


class XMrpBomLabourCostGap(models.Model):
    _inherit = "mrp_bom_labour_cost"
    _rec_name = "name"  # Clear-DB Studio model: records are named by name

    active = fields.Boolean()
    name = fields.Char()
