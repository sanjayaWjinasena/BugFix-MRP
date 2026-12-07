from odoo import api, fields, models


class MrpWorkcenter(models.Model):
    _inherit = "mrp.workcenter"

    employee = fields.Many2one("hr.employee")
    employees = fields.Many2many(
        "hr.employee",
        "mrp_workcenter_employees_rel",
        "mrp_id",
        "hr_employee_id",
    )
    general_cost_hour = fields.Float(
        string="Equipment Actual Cost per Hour",
        readonly=True,
        store=False,
        compute="_compute_general_cost_hour",
    )
    labour_cost_hour = fields.Float(
        string="Labour Cost per Hour",
        readonly=True,
        store=False,
        compute="_compute_labour_cost_hour",
    )
    labour_idle_cost_per_hour = fields.Float(
        readonly=True, store=False, compute="_compute_labour_idle_cost_per_hour"
    )
    many2many_field_j1rG7 = fields.Many2many(
        "res.users",
        "mrp_workcenter_many2many_field_j1rg7_rel",
        "mrp_id",
        "res_users_id",
        string="Users",
    )
    ot_cost_per_hour = fields.Float(
        string="OT Cost per Hour",
        readonly=True,
        store=False,
        compute="_compute_ot_cost_per_hour",
    )
    overhead_cost_hour = fields.Float(string="Overhead Cost per Hour")

    # Hourly rates ported from the Clear-DB Studio computes. They feed the
    # labour / general cost lines of BOMs and MOs. employee_rate, ot_rate
    # (hr.employee) and ot_entry (hr.attendance) are declared in BugFix-HR, which
    # this module does not depend on, so they are read only when present.
    def _employee_rate_fields(self):
        emp_fields = self.env["hr.employee"]._fields
        return "employee_rate" in emp_fields, "ot_rate" in emp_fields

    @api.depends("equipment_ids")
    def _compute_general_cost_hour(self):
        for rec in self:
            rec.general_cost_hour = sum(
                eq.electricity + eq.water + eq.lubricant for eq in rec.equipment_ids
            )

    @api.depends("employees")
    def _compute_labour_cost_hour(self):
        has_rate = self._employee_rate_fields()[0]
        for rec in self:
            rec.labour_cost_hour = (
                sum(rec.employees.mapped("employee_rate")) if has_rate else 0.0
            )

    @api.depends("oee", "labour_cost_hour")
    def _compute_labour_idle_cost_per_hour(self):
        for rec in self:
            val = 0.0
            if rec.oee > 0.0:
                val = (1 - rec.oee / 100) * rec.labour_cost_hour
            rec.labour_idle_cost_per_hour = val

    # Studio: an employee on an OT attendance today (ot_entry) for more than an
    # hour counts at ot_rate x employee_rate, one on OT for an hour or less counts
    # 0, and an employee without an OT attendance counts at employee_rate.
    @api.depends("employees")
    def _compute_ot_cost_per_hour(self):
        has_rate, has_ot_rate = self._employee_rate_fields()
        attendance = self.env["hr.attendance"]
        if not (has_rate and has_ot_rate and "ot_entry" in attendance._fields):
            self.ot_cost_per_hour = 0.0
            return
        now = fields.Datetime.now()
        day = fields.Date.to_string(fields.Date.today())
        for rec in self:
            val = 0.0
            for emp in rec.employees:
                ot_attendance = attendance.search(
                    [
                        ("employee_id", "=", emp.id),
                        ("check_in", ">=", f"{day} 00:00:00"),
                        ("check_in", "<=", f"{day} 23:59:59"),
                        ("ot_entry", "=", True),
                    ],
                    limit=1,
                )
                if not ot_attendance:
                    val += emp.employee_rate
                elif (now - ot_attendance.check_in).total_seconds() / 3600 > 1.0:
                    val += emp.ot_rate * emp.employee_rate
            rec.ot_cost_per_hour = val
