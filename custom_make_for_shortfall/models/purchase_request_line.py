from odoo import models, fields

class PurchaseRequestLine(models.Model):
    _inherit = 'purchase.request.line'

    # This field automatically gets its value from the job_order
    # on the parent purchase_request record.
    job_order = fields.Char(
        string="Job Order",
        related='request_id.job_order',
        store=True, # Makes the field searchable/filterable
        readonly=True)