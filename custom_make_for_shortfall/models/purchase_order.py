from odoo import models, fields

class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    job_order = fields.Char(string="Job Order", copy=False, readonly=True)