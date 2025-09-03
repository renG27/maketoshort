from odoo import models, fields

class PurchaseRequestLineMakePurchaseOrder(models.TransientModel):
    _inherit = "purchase.request.line.make.purchase.order"

    def _prepare_purchase_order(self, picking_type, group, company, origin):
        values = super()._prepare_purchase_order(picking_type, group, company, origin)
        
        job_order = False
        if self.item_ids:
            # We can just take the job order from the first line
            job_order = self.item_ids[0].line_id.job_order
        
        if job_order:
            values['job_order'] = job_order
            
        return values

# =================== ADD THIS NEW CLASS ===================
class PurchaseRequestLineMakePurchaseOrderItem(models.TransientModel):
    _inherit = "purchase.request.line.make.purchase.order.item"

    # Add a related field to show the Job Order from the source PR line
    job_order = fields.Char(
        string="Job Order",
        related="line_id.job_order",
        readonly=True
    )
# =========================================================