from odoo import models, fields

class PurchaseOrderLine(models.Model):
    _inherit = 'purchase.order.line'

    # Related field for easy display on PO lines
    job_order = fields.Char(
        string="Job Order",
        related='order_id.job_order',
        store=True,
        readonly=True)