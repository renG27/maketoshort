from odoo import models, fields, api
import logging
_logger = logging.getLogger(__name__)

class MrpProduction(models.Model):
    _inherit = 'mrp.production'

    # == FIELDS ==
    sale_order_id = fields.Many2one('sale.order', string='Source SO', readonly=True, copy=False, index=True)
    parent_mo_id = fields.Many2one('mrp.production', string='Parent MO', copy=False, index=True)
    child_mo_ids = fields.One2many('mrp.production', 'parent_mo_id', string='Child MOs')
    child_mo_count = fields.Integer(string="Child MO Count", compute='_compute_child_mo_count')
    job_order = fields.Char(string="Job Order", copy=True)

    # == COMPUTE & ACTION METHODS (tidak berubah) ==
    @api.depends('child_mo_ids')
    def _compute_child_mo_count(self):
        for mo in self:
            mo.child_mo_count = len(mo.child_mo_ids)

    def action_view_source_so(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'sale.order', 'res_id': self.sale_order_id.id, 'view_mode': 'form', 'target': 'current'}
    def action_view_parent_mo(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'mrp.production', 'res_id': self.parent_mo_id.id, 'view_mode': 'form', 'target': 'current'}
    def action_view_child_mos(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': 'Child MOs', 'res_model': 'mrp.production', 'view_mode': 'tree,form', 'domain': [('id', 'in', self.child_mo_ids.ids)], 'context': {'default_parent_mo_id': self.id}}

    # == CORE LOGIC ==
    def _check_and_replenish_components(self):
        self.ensure_one()
        _logger.info("--- [CHAIN] Checking components for MO: %s ---", self.name)
        
        buy_route = self.env.ref('purchase_stock.route_warehouse0_buy', raise_if_not_found=False)
        
        for move in self.move_raw_ids:
            product = move.product_id
            if product.type != 'product':
                continue

            available_qty = product.free_qty
            required_qty = move.product_uom_qty
            
            _logger.info("Checking component '%s'. Required: %s, Available: %s.", product.name, required_qty, available_qty)

            if required_qty > available_qty:
                shortfall_qty = required_qty - available_qty
                
                # =================== LOGIKA KEPUTUSAN BARU ===================
                # 1. Cek dulu apakah komponen ini punya BoM.
                bom = self.env['mrp.bom']._bom_find(product, company_id=self.company_id.id, bom_type='normal')[product]
                
                if bom:
                    # Jika punya BoM, PASTI buat MO Anak.
                    _logger.info("-> Shortfall detected. Component has a BoM for '%s'. Creating Child MO.", product.name)
                    child_mo = self.env['mrp.production'].create({
                        'product_id': product.id, 'product_uom_id': move.product_uom.id, 'product_qty': shortfall_qty,
                        'bom_id': bom.id, 'picking_type_id': bom.picking_type_id.id, 'origin': self.name,
                        'company_id': self.company_id.id, 'parent_mo_id': self.id,
                        'sale_order_id': self.sale_order_id.id, 'job_order': self.job_order,
                    })
                    _logger.info("SUCCESS: Created Child MO '%s'.", child_mo.name)
                    child_mo.action_confirm()
                    _logger.info("Triggering component check for new Child MO '%s'.", child_mo.name)
                    child_mo._check_and_replenish_components() # RECURSIVE CALL
                
                elif buy_route and buy_route in product.route_ids:
                    # 2. Jika tidak punya BoM, baru cek apakah Rute-nya 'Buy'.
                    _logger.info("-> Shortfall detected. Component has 'Buy' route. Creating Purchase Request.", product.name)
                    self.env['purchase.request'].create({
                        'requested_by': self.env.user.id, 'origin': self.name, 'job_order': self.job_order, 'description': f"Component requirement for MO {self.name}",
                        'line_ids': [(0, 0, {
                            'product_id': product.id, 'product_qty': shortfall_qty,
                            'product_uom_id': move.product_uom.id, 'name': product.display_name,
                        })]
                    })
                else:
                    _logger.info("-> Shortfall detected, but component has no BoM or 'Buy' route. Skipping.", product.name)
                # ===============================================================

        _logger.info("--- [END CHAIN] Finished checking components for MO: %s ---", self.name)
        return True