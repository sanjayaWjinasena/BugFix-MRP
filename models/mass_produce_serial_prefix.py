"""Batch serial popup (Mass Produce Serial Nos): the serial prefix.

The user types the prefix in Serial No Prefix:
- a prefix this company already used (letters compared ignoring case, no wildcards)
  continues its numbering: Starting Serial No = its highest number + 1, read-only;
  the prefix is written as already used (same spelling as the existing serials);
- a new prefix starts at the Starting Serial No the user enters (1, 10, 100, ...).

Replaces the Studio automation "Mass Produce Serial Nos - Find Last", which matched
prefixes with =ilike ("_" is a wildcard there, so JMC_ also matched JMC-).
"""

from odoo import _, api, models
from odoo.exceptions import UserError

DEFAULT_SEQUENCE_SIZE = 4


class MassProduceSerial(models.Model):
    _inherit = "mass_produce_serial"

    # ------------------------------------------------------------------ prefixes
    @api.model
    def _jin_prefix_variants(self, company):
        """{prefix in lower case: [its spellings on the serial numbers]} of the
        company's serial numbers."""
        lot = self.env["stock.lot"]
        if "serial_no_prefix" not in lot._fields:
            return {}
        groups = lot.sudo().read_group(
            [("serial_no_prefix", "!=", False), ("company_id", "=", company.id)],
            ["serial_no_prefix"],
            ["serial_no_prefix"],
        )
        variants = {}
        for group in groups:
            spelling = group["serial_no_prefix"] or ""
            if spelling.strip():
                variants.setdefault(spelling.strip().lower(), []).append(spelling)
        return variants

    def _jin_company(self):
        self.ensure_one()
        return self.accounting_company_id or self.env.company

    def _jin_last_serial(self, company, prefix):
        """The company's serial number with this prefix and the highest number
        (letters compared ignoring case, no wildcards), or an empty recordset: an
        existing prefix continues after it, so numbering never goes backwards."""
        spellings = self._jin_prefix_variants(company).get(prefix.strip().lower())
        if not spellings:
            return self.env["stock.lot"]
        return (
            self.env["stock.lot"]
            .sudo()
            .search(
                [
                    ("serial_no_prefix", "in", spellings),
                    ("company_id", "=", company.id),
                ],
                order="starting_serial_no desc, id desc",
                limit=1,
            )
        )

    def _jin_apply_prefix(self):
        """Prefix Status, Sequence Size, Starting Serial No and Last Used Serial No
        from the typed prefix. An existing prefix continues after its highest number
        (and takes the existing spelling); a new prefix keeps the Starting Serial No
        the user entered."""
        for rec in self:
            company = rec._jin_company()
            vals = {
                "accounting_company_id": company.id,
                "prefix_status": False,
                "sequence_size": rec.sequence_size or DEFAULT_SEQUENCE_SIZE,
                "last_serial_no_id": False,
            }
            prefix = (rec.serial_no_prefix or "").strip()
            last = rec._jin_last_serial(company, prefix) if prefix else False
            if last:
                vals.update(
                    prefix_status="Existing",
                    sequence_size=last.sequence_size or DEFAULT_SEQUENCE_SIZE,
                    starting_serial_no=last.starting_serial_no + 1,
                    last_serial_no_id=last.id,
                )
                if rec.serial_no_prefix != last.serial_no_prefix:
                    vals["serial_no_prefix"] = last.serial_no_prefix
            elif prefix:
                vals.update(
                    prefix_status="New",
                    sequence_size=DEFAULT_SEQUENCE_SIZE,
                    starting_serial_no=(
                        rec.starting_serial_no
                        if rec.prefix_status == "New" and rec.starting_serial_no > 0
                        else 1
                    ),
                )
            else:
                vals["starting_serial_no"] = 1
            rec.update(vals)

    @api.onchange("serial_no_prefix")
    def _onchange_jin_serial_no_prefix(self):
        self._jin_apply_prefix()

    # ------------------------------------------------------------------ Generate
    def _jin_check_prefix(self):
        """Called by the Generate button before the serials are made: an existing
        prefix is brought up to its current highest number + 1 (serials may have been
        made since the popup opened); a new prefix needs a Starting Serial No of 1 or
        more."""
        for rec in self:
            if not (rec.serial_no_prefix or "").strip():
                raise UserError(_("Enter the Serial No Prefix."))
            if rec._jin_last_serial(rec._jin_company(), rec.serial_no_prefix):
                rec._jin_apply_prefix()
            elif rec.starting_serial_no < 1:
                raise UserError(_("Starting Serial No must be 1 or more."))
