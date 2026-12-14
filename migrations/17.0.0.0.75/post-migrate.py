"""BugFix-MRP v17.0.0.0.75: repair Original MO values truncated by the port.

"Update Original MO in MO" lost its create_date trigger field in the port, so it
ran on every write and, once an order was mass-produced, cut the last 4
characters off its name: PW-JM/MO/00003 got Original MO "PW-JM/MO/0" and the
Lot/Serial Number dropdown (production_order = Original MO) matched nothing.

The data files of this version restore the trigger field; this script restores
the values. Only mass-produced orders whose Original MO is a strict prefix of
their name and differs from the name without its backorder suffix (-NNN) are
changed. Serials still pointing at the truncated value for such an order are
re-linked to the repaired value.
"""

import logging
import re

from odoo import SUPERUSER_ID, api

_logger = logging.getLogger(__name__)

_BACKORDER_SUFFIX = re.compile(r"-\d{3}$")


def migrate(cr, version):
    if not version:
        return
    env = api.Environment(cr, SUPERUSER_ID, {})
    productions = env["mrp.production"].search(
        [("mass_produced", "=", True), ("original_mo", "!=", False)]
    )
    Lot = env["stock.lot"]
    repaired = relinked = 0
    for production in productions:
        name = production.name or ""
        truncated = production.original_mo
        original = _BACKORDER_SUFFIX.sub("", name)
        if (
            not original
            or truncated == original
            or truncated == name
            or not name.startswith(truncated)
        ):
            continue
        lots = Lot.search(
            [
                ("production_order", "=", truncated),
                ("production_id", "=", production.id),
            ]
        )
        production.write({"original_mo": original})
        repaired += 1
        if lots:
            lots.write({"production_order": original})
            relinked += len(lots)
        _logger.info(
            "BugFix-MRP v17.0.0.0.75: %s Original MO %r -> %r "
            "(%s serial(s) re-linked).",
            name,
            truncated,
            original,
            len(lots),
        )
    _logger.info(
        "BugFix-MRP v17.0.0.0.75: repaired Original MO on %s of %s mass-produced "
        "order(s); re-linked %s serial(s).",
        repaired,
        len(productions),
        relinked,
    )
