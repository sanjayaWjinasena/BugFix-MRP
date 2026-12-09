from odoo import _, api, fields, models
from odoo.exceptions import UserError

# MO header buttons hidden for now (bug sheet, Manufacturing row 7,
# 20/Oct: "Temporarily remove these buttons"). Matched by button name
# first and by label as a fallback, so a renamed core method still hides.
_HIDDEN_MO_BUTTON_NAMES = (
    "button_maintenance_req",  # Maintenance Request (mrp_maintenance)
    "action_open_label_type",  # Print Labels
    "action_open_label_layout",  # Print Labels (older name)
)
# 'Unlock' is matched by label only: the Lock button shares its method.
_HIDDEN_MO_BUTTON_LABELS = ("Maintenance Request", "Print Labels", "Unlock")


class MrpProduction(models.Model):
    _inherit = "mrp.production"

    accounting_currency_id = fields.Many2one("res.currency", string="Currency")
    mrp_current_user = fields.Many2one(
        "res.users", string="Current User", readonly=True
    )
    direct_general_cost = fields.One2many(
        "mrp_bom_general_cost",
        "prod_bom_general_cost_ids",
    )
    direct_material_cost = fields.One2many(
        "mrp_bom_material_cos",
        "prod_bom_material_cost_ids",
    )
    finished_product_location = fields.Many2one("stock.location")
    finished_products_location_updated = fields.Boolean()
    grand_total_actual_cost_1 = fields.Float(
        string="Grand Total (Actual Cost)",
        compute="_compute_grand_total_actual_cost_1",
        store=True,
        readonly=True,
    )
    grand_total_planned_cost = fields.Float(
        string="Grand Total (Planned Cost)",
        compute="_compute_grand_total_planned_cost",
        store=True,
        readonly=True,
    )
    mark_as_done_validation = fields.Text(string="Mark as Done Validation")
    mass_produced = fields.Boolean()
    melt_item = fields.Boolean(readonly=True)
    one2many_field_Fzcvl = fields.One2many(
        "mrp_bom_labour_cost",
        "prod_bom_labour_cost_ids",
        string="Direct Labour Cost",
    )
    one2many_field_vg1OS = fields.One2many(
        "mrp_bom_overhead_cos",
        "prod_bom_overhead_cost_ids",
        string="Direct Overhead Cost",
    )
    original_mo = fields.Char(string="Original MO")
    ot_applicable = fields.Boolean(
        string="OT  Applicable",
        readonly=True,
        store=False,
        compute="_compute_ot_applicable",
    )
    pro_bom_total_general_cost = fields.Float(
        string="Total General Cost",
        compute="_compute_cost_totals",
        store=True,
        readonly=True,
    )
    process_error = fields.Text()
    prod_bom_total_actual_labour_cost = fields.Float(
        string="Total Actual Labour Cost",
        compute="_compute_cost_totals",
        store=True,
        readonly=True,
    )
    prod_bom_total_actual_labour_cost_ot = fields.Float(
        string="Total Actual Labour Cost (OT)",
        compute="_compute_cost_totals",
        store=True,
        readonly=True,
    )
    prod_bom_total_actual_labour_cost_without_ot = fields.Float(
        string="Total Actual Labour Cost (Without OT)",
        compute="_compute_cost_totals",
        store=True,
        readonly=True,
    )
    prod_bom_total_actual_material_cost = fields.Float(
        string="Total  Actual Material Cost",
        compute="_compute_cost_totals",
        store=True,
        readonly=True,
    )
    prod_bom_total_actual_overhead_cost = fields.Float(
        string="Total Actual Overhead Cost",
        compute="_compute_cost_totals",
        store=True,
        readonly=True,
    )
    prod_bom_total_labour_cost = fields.Float(
        string="Total Labour Cost",
        compute="_compute_cost_totals",
        store=True,
        readonly=True,
    )
    prod_bom_total_material_cost = fields.Float(
        string="Total Material Cost",
        compute="_compute_cost_totals",
        store=True,
        readonly=True,
    )
    prod_bom_total_overhead_cost = fields.Float(
        string="Total Overhead Cost",
        compute="_compute_cost_totals",
        store=True,
        readonly=True,
    )
    quantity_validation = fields.Boolean(
        readonly=True, store=False, compute="_compute_quantity_validation"
    )
    supply_transfers_done = fields.Boolean(
        string="Component Transfers Done",
        compute="_compute_supply_transfers_done",
        help="Every transfer bringing this order's components (the moves feeding its "
        "component lines) is done or cancelled. Until then it cannot be produced: "
        "the components are brought for this order, so stock already in the "
        "components location is not consumed instead.",
    )
    report_type_m_wip = fields.Many2one(
        "sales_report_type", string="Report Type (M-WIP)"
    )
    serial_cancelled = fields.Boolean()
    source_validate = fields.Boolean(
        readonly=True,
        store=False,
        compute="_compute_source_validate",
    )
    super_user = fields.Boolean(readonly=True, store=False)
    super_user_melt_items = fields.Boolean(
        string="Super User (Melt Items)", readonly=True
    )
    temp_location = fields.Boolean(readonly=True)
    total_actual_general_cost = fields.Float(
        compute="_compute_cost_totals", store=True, readonly=True
    )
    tracked_item = fields.Boolean(
        readonly=True,
        store=False,
        compute="_compute_tracked_item",
    )

    # Ported verbatim from the Clear-DB Studio computes (same depends). Without them
    # both flags stayed False, so the "Mass Produce Serial Nos" button never showed for
    # serial-tracked products.
    @api.depends("product_id")
    def _compute_tracked_item(self):
        for rec in self:
            rec.tracked_item = rec.product_id.tracking == "serial"

    @api.depends("origin")
    def _compute_source_validate(self):
        for rec in self:
            val = False
            if rec.origin:
                if rec.origin == "MPS" or rec.origin.startswith("OP"):
                    val = True
            if rec.location_src_id.id != rec.location_dest_id.id:
                val = True
            rec.source_validate = val

    # Costing computes ported from Clear-DB Studio (one Studio compute per total,
    # merged here; the depends are the union of theirs). Without them every total
    # stayed 0, and "Work Center Costing Model - Update Journal Entries" wrote that
    # 0 into the finished-goods valuation entry of each MO.
    @api.depends(
        "direct_material_cost.total_cost",
        "direct_material_cost.total_actual_cost",
        "one2many_field_Fzcvl.total_cost",
        "one2many_field_Fzcvl.total_actual_cost",
        "one2many_field_Fzcvl.total_actual_cost_ot",
        "one2many_field_Fzcvl.total_actual_cost_without_ot",
        "one2many_field_vg1OS.total_cost",
        "one2many_field_vg1OS.total_actual_cost",
        "direct_general_cost.total_cost",
        "direct_general_cost.total_actual_cost",
    )
    def _compute_cost_totals(self):
        for rec in self:
            material = rec.direct_material_cost
            labour = rec.one2many_field_Fzcvl
            overhead = rec.one2many_field_vg1OS
            general = rec.direct_general_cost
            rec.prod_bom_total_material_cost = sum(material.mapped("total_cost"))
            rec.prod_bom_total_actual_material_cost = sum(
                material.mapped("total_actual_cost")
            )
            rec.prod_bom_total_labour_cost = sum(labour.mapped("total_cost"))
            rec.prod_bom_total_actual_labour_cost = sum(
                labour.mapped("total_actual_cost")
            )
            rec.prod_bom_total_actual_labour_cost_ot = sum(
                labour.mapped("total_actual_cost_ot")
            )
            rec.prod_bom_total_actual_labour_cost_without_ot = sum(
                labour.mapped("total_actual_cost_without_ot")
            )
            rec.prod_bom_total_overhead_cost = sum(overhead.mapped("total_cost"))
            rec.prod_bom_total_actual_overhead_cost = sum(
                overhead.mapped("total_actual_cost")
            )
            rec.pro_bom_total_general_cost = sum(general.mapped("total_cost"))
            rec.total_actual_general_cost = sum(general.mapped("total_actual_cost"))

    @api.depends(
        "prod_bom_total_actual_material_cost",
        "prod_bom_total_actual_labour_cost",
        "prod_bom_total_actual_overhead_cost",
        "total_actual_general_cost",
    )
    def _compute_grand_total_actual_cost_1(self):
        for rec in self:
            rec.grand_total_actual_cost_1 = (
                rec.prod_bom_total_actual_material_cost
                + rec.prod_bom_total_actual_labour_cost
                + rec.prod_bom_total_actual_overhead_cost
                + rec.total_actual_general_cost
            )

    @api.depends(
        "prod_bom_total_material_cost",
        "prod_bom_total_labour_cost",
        "prod_bom_total_overhead_cost",
        "pro_bom_total_general_cost",
    )
    def _compute_grand_total_planned_cost(self):
        for rec in self:
            rec.grand_total_planned_cost = (
                rec.prod_bom_total_material_cost
                + rec.prod_bom_total_labour_cost
                + rec.prod_bom_total_overhead_cost
                + rec.pro_bom_total_general_cost
            )

    @api.depends("workorder_ids")
    def _compute_ot_applicable(self):
        for rec in self:
            rec.ot_applicable = any(rec.workorder_ids.mapped("ot_applicable"))

    @api.depends("qty_producing")
    def _compute_quantity_validation(self):
        for rec in self:
            rec.quantity_validation = rec.qty_producing == 0

    def _pending_supply_moves(self):
        """Moves feeding the component lines that are not done or cancelled."""
        return self.move_raw_ids.move_orig_ids.filtered(
            lambda m: m.state not in ("done", "cancel")
        )

    @api.depends("move_raw_ids.move_orig_ids.state")
    def _compute_supply_transfers_done(self):
        for rec in self:
            rec.supply_transfers_done = not rec._pending_supply_moves()

    def button_mark_done(self):
        for rec in self:
            pending = rec._pending_supply_moves()
            if pending:
                transfers = ", ".join(
                    sorted(set(pending.picking_id.mapped("name")))
                ) or ", ".join(pending.mapped("reference"))
                raise UserError(
                    _(
                        "%(mo)s cannot be produced yet: its components are still "
                        "on the way. Validate these transfers first: %(transfers)s",
                        mo=rec.name,
                        transfers=transfers,
                    )
                )
        return super().button_mark_done()

    @api.model
    def _get_view(self, view_id=None, view_type="form", **options):
        arch, view = super()._get_view(view_id, view_type, **options)
        if view_type == "form":
            for btn in arch.xpath("//header//button"):
                if (
                    btn.get("name") in _HIDDEN_MO_BUTTON_NAMES
                    or btn.get("string") in _HIDDEN_MO_BUTTON_LABELS
                ):
                    btn.set("invisible", "1")
        return arch, view
