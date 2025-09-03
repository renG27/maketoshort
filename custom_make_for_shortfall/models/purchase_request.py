from odoo import models, fields

class PurchaseRequest(models.Model):
    _inherit = 'purchase.request'

    job_order = fields.Char(string="Job Order", copy=False, readonly=True)