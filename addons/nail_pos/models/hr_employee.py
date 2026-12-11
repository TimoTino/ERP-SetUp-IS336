from odoo import api, models


class HrEmployee(models.Model):
    _inherit = "hr.employee"

    @api.model
    def _load_pos_data_fields(self, config):
        # job_title lets the POS list only technicians ("Thợ ...") in the technician picker
        return super()._load_pos_data_fields(config) + ["job_title"]
