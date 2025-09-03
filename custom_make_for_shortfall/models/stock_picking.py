from odoo import models, fields, api

class StockPicking(models.Model):
    _inherit = 'stock.picking'

    job_order = fields.Char(
        string="Job Order",
        compute='_compute_job_order',
        store=True, # Simpan di database agar bisa dicari & difilter
    )

    # =================== PERBAIKAN DI SINI ===================
    # Menggunakan 'origin' sebagai pemicu yang lebih stabil
    @api.depends('origin')
    def _compute_job_order(self):
        """
        Mencari MO berdasarkan Source Document (origin) dan mengambil nilai Job Order.
        """
        for picking in self:
            picking.job_order = ""
            if picking.origin and 'MO' in picking.origin:
                # Cari MO yang namanya sama dengan Source Document picking ini
                mo = self.env['mrp.production'].search(
                    [('name', '=', picking.origin)], limit=1
                )
                if mo:
                    picking.job_order = mo.job_order
    # =========================================================