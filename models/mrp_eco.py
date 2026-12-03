from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class MrpEco(models.Model):
    _inherit = "mrp.eco"

    item_approved = fields.Boolean(string="Approved Item")
    error = fields.Char(copy=True)
    tag_description = fields.Char(copy=True)

    eco_id_mrp_eco_bom_change_count = fields.Integer(string="Engineering Change count")

    # Only Bills of Materials that have components can be revised by an ECO.
    bom_id = fields.Many2one(
        domain="[('product_tmpl_id', '=', product_tmpl_id), "
        "('bom_line_ids', '!=', False)]"
    )

    @api.onchange("product_tmpl_id")
    def onchange_product_tmpl_id(self):
        # Odoo takes the product's first BoM even when it has no components.
        super().onchange_product_tmpl_id()
        if self.bom_id and not self.bom_id.bom_line_ids:
            self.bom_id = self.product_tmpl_id.bom_ids.filtered("bom_line_ids")[:1]

    @api.constrains("type", "bom_id")
    def _check_bom_id(self):
        for eco in self:
            if eco.type in ("bom", "both") and not eco.bom_id:
                raise ValidationError(
                    _(
                        "%(eco)s: select the Bill of Materials of %(product)s that "
                        "this ECO changes (tick Approved Item to change it). If the "
                        "product has no Bill of Materials with components yet, "
                        "create one first.",
                        eco=eco.name,
                        product=eco.product_tmpl_id.display_name or _("the product"),
                    )
                )

    def action_new_revision(self):
        # Without a BoM Odoo's revision crashes ("Expected singleton: mrp.bom()").
        for eco in self:
            if (
                eco.type == "bom"
                and not eco.bom_id
                and not eco.new_bom_id
                and not eco.production_id
            ):
                raise UserError(
                    _(
                        "%s has no Bill of Materials. Tick Approved Item, select the "
                        "Bill of Materials and save, then Start Revision.",
                        eco.name,
                    )
                )
        return super().action_new_revision()
