import logging

from odoo import _, api, fields, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)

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
    jin_batch_serial_ids = fields.Many2many(
        "stock.lot",
        string="Batch Serial Numbers",
        compute="_compute_jin_batch_serial_ids",
        help="Serial numbers the Mass Produce Serial Nos wizard generated for this "
        "order's batch (same product, company and Original MO) that are not yet "
        "used: not the serial being produced by another order of the batch, not "
        "in a done stock move and not in stock.",
    )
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

    # Mass-produced batches (bug sheet, Manufacturing rows 11 and 12). The Mass Produce
    # Serial Nos wizard pre-creates the serials of a batch with production_order =
    # the order's Original MO; each backorder of the batch produces one of them.
    def _jin_batch_lots(self):
        """Serials generated for this order's batch, used or not."""
        self.ensure_one()
        if not (self.mass_produced and self.original_mo and self.product_id):
            return self.env["stock.lot"]
        return self.env["stock.lot"].search(
            [
                ("product_id", "=", self.product_id.id),
                ("company_id", "=", self.company_id.id),
                ("production_order", "=", self.original_mo),
            ]
        )

    def _jin_used_lots(self, lots, exclude_productions=None, any_move_line=False):
        """The part of ``lots`` already used: the serial being produced by a
        non-cancelled order (other than ``exclude_productions``), in a done stock
        move line (any move line with ``any_move_line``) or in stock."""
        if not lots:
            return lots
        production_domain = [
            ("lot_producing_id", "in", lots.ids),
            ("state", "!=", "cancel"),
        ]
        if exclude_productions:
            production_domain.append(("id", "not in", exclude_productions.ids))
        move_line_domain = [("lot_id", "in", lots.ids)]
        if not any_move_line:
            move_line_domain.append(("state", "=", "done"))
        quant_domain = [("lot_id", "in", lots.ids), ("quantity", ">", 0)]
        used_ids = set(
            self.env["mrp.production"]
            .sudo()
            .search(production_domain)
            .lot_producing_id.ids
            + self.env["stock.move.line"].sudo().search(move_line_domain).lot_id.ids
            + self.env["stock.quant"].sudo().search(quant_domain).lot_id.ids
        )
        return lots.filtered(lambda lot: lot.id in used_ids)

    @api.depends("mass_produced", "original_mo", "product_id", "company_id")
    def _compute_jin_batch_serial_ids(self):
        for rec in self:
            # cancelled serials are kept for their numbers but never offered again
            lots = rec._jin_batch_lots().filtered(lambda lot: not lot.cancelled)
            rec.jin_batch_serial_ids = lots - rec._jin_used_lots(
                lots, exclude_productions=rec._origin
            )

    def _jin_check_batch_serial(self):
        """A mass-produced order produces one of its batch's unused serials."""
        for rec in self:
            if not (
                rec.mass_produced
                and rec.product_id.tracking == "serial"
                and rec.lot_producing_id
            ):
                continue
            if rec.lot_producing_id not in rec.jin_batch_serial_ids:
                raise UserError(rec._jin_batch_serial_error())

    def _jin_batch_serial_error(self):
        """Why this order's serial is refused, with the serials it may use."""
        self.ensure_one()
        lot = self.lot_producing_id
        batch = self.original_mo or self.name
        if lot.cancelled:
            reason = _("it is cancelled (its manufacturing order was cancelled)")
        elif lot not in self._jin_batch_lots():
            reason = _("it was not generated for batch %(batch)s", batch=batch)
        else:
            other = (
                self.env["mrp.production"]
                .sudo()
                .search(
                    [
                        ("lot_producing_id", "=", lot.id),
                        ("state", "!=", "cancel"),
                        ("id", "!=", self._origin.id),
                    ],
                    limit=1,
                )
            )
            if other:
                reason = _("it is already the serial of %(other)s", other=other.name)
            else:
                reason = _("it is already in stock or in a done stock move")
        free = self.jin_batch_serial_ids
        if free:
            names = ", ".join(free[:5].mapped("name"))
            if len(free) > 5:
                names += ", ..."
            todo = _(
                "Select one of the %(count)s unused serial number(s) of batch "
                "%(batch)s in Lot/Serial Number (%(names)s), then mark the order as "
                "done again.",
                count=len(free),
                batch=batch,
                names=names,
            )
        else:
            todo = _(
                "Batch %(batch)s has no unused serial number left: generate more with "
                "Mass Produce Serial Nos on the original order, then mark this order "
                "as done again.",
                batch=batch,
            )
        return _(
            "%(mo)s cannot produce serial number %(lot)s: %(reason)s. A "
            "mass-produced order must produce one of its batch's unused serial "
            "numbers. %(todo)s",
            mo=self.name,
            lot=lot.name,
            reason=reason,
            todo=todo,
        )

    def _jin_release_unused_serials(self, only_closed_batches=True):
        """Cancel the batch serials nothing used once the batch is closed.

        Per mass-produced, serial-tracked order: when no order of its batch (same
        Original MO, product and company) is still open (or always, with
        ``only_closed_batches=False``), mark Cancelled the batch's serials that have
        no stock move line, no stock and are not the serial being produced by a
        non-cancelled order. They are kept, not deleted (bug sheet, Manufacturing,
        21/Dec): deleting 002 after 003 exists left a gap that could be filled again.
        Returns the number of serials cancelled.
        """
        released = 0
        seen = set()
        for rec in self:
            if not (
                rec.mass_produced
                and rec.original_mo
                and rec.product_id.tracking == "serial"
            ):
                continue
            key = (rec.original_mo, rec.product_id.id, rec.company_id.id)
            if key in seen:
                continue
            seen.add(key)
            batch = (
                self.env["mrp.production"]
                .sudo()
                .search(
                    [
                        ("original_mo", "=", rec.original_mo),
                        ("product_id", "=", rec.product_id.id),
                        ("company_id", "=", rec.company_id.id),
                    ]
                )
            )
            if only_closed_batches and batch.filtered(
                lambda mo: mo.state not in ("done", "cancel")
            ):
                continue
            lots = (
                self.env["stock.lot"]
                .sudo()
                .search(
                    [
                        ("production_order", "=", rec.original_mo),
                        ("product_id", "=", rec.product_id.id),
                        ("company_id", "=", rec.company_id.id),
                        ("production_id", "in", batch.ids),
                    ]
                )
            )
            lots = lots.filtered(lambda lot: not lot.cancelled)
            unused = lots - self._jin_used_lots(lots, any_move_line=True)
            if not unused:
                continue
            names = unused.mapped("name")
            unused._jin_mark_cancelled(
                _(
                    "Cancelled: not used when batch %(batch)s closed.",
                    batch=rec.original_mo,
                )
            )
            released += len(names)
            _logger.info(
                "BugFix-MRP: batch %s (%s): cancelled %s unused serial(s): %s",
                rec.original_mo,
                rec.product_id.display_name,
                len(names),
                ", ".join(names),
            )
        return released

    def _jin_cancel_serial_nos(self):
        """Cancel Serial Nos button: cancel (keep) the unused serials of the batch."""
        for rec in self:
            if rec.state == "draft" and rec.lot_producing_id in rec._jin_batch_lots():
                rec.lot_producing_id = False
        self._jin_release_unused_serials(only_closed_batches=False)
        for rec in self:
            vals = {"serial_cancelled": True}
            if rec.state == "draft":
                vals["mass_produced"] = False
            rec.write(vals)

    def _jin_cancel_order_serials(self):
        """Bug sheet, Manufacturing, 21/Dec: the serial of a cancelled order
        (normal or backorder, mass-produced or not) is marked Cancelled and kept,
        when nothing else used it: no done move, no stock, not produced by another
        open order. For a normal order only a serial created for it counts (Production
        Order = this order, or created after the order); a serial picked from
        existing stock-free serials keeps its state."""
        for rec in self.filtered(
            lambda mo: mo.state == "cancel" and mo.product_id.tracking == "serial"
        ):
            lot = rec.lot_producing_id
            if not lot or lot.cancelled:
                continue
            if rec.mass_produced:
                ours = lot in rec._jin_batch_lots()
            else:
                ours = lot.production_id == rec or (
                    lot.create_date
                    and rec.create_date
                    and lot.create_date >= rec.create_date
                )
            if not ours or self._jin_used_lots(lot, any_move_line=False):
                continue
            lot._jin_mark_cancelled(
                _("Cancelled: manufacturing order %(mo)s was cancelled.", mo=rec.name)
            )
            _logger.info(
                "BugFix-MRP: %s cancelled: serial %s cancelled", rec.name, lot.name
            )

    def action_cancel(self):
        res = super().action_cancel()
        self._jin_cancel_order_serials()
        self._jin_release_unused_serials()
        return res

    def button_mark_done(self):
        self._jin_check_batch_serial()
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
        res = super().button_mark_done()
        # "No Backorder" (and the last order of a batch) closes the batch: the
        # serials generated for it but never produced are deleted.
        self._jin_release_unused_serials()
        return res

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
