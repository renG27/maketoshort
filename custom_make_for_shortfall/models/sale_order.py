from odoo import models, fields, api
import logging
_logger = logging.getLogger(__name__)

class SaleOrder(models.Model):
    _inherit = 'sale.order'

    # == FIELDS FOR TRACEABILITY AND SMART BUTTONS ==
    production_ids = fields.One2many(
        'mrp.production', 'sale_order_id', string='Manufacturing Orders')
    
    production_count = fields.Integer(
        string='Manufacturing Orders', compute='_compute_production_count')
    
    job_order = fields.Char(string="Job Order", copy=False)

    # == COMPUTE METHODS ==
    @api.depends('production_ids')
    def _compute_production_count(self):
        for order in self:
            order.production_count = len(order.production_ids)

    # == ACTION METHODS (FOR SMART BUTTONS) ==
    def action_view_productions(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Manufacturing Orders',
            'res_model': 'mrp.production',
            'view_mode': 'tree,form',
            'domain': [('id', 'in', self.production_ids.ids)],
            'context': {'default_sale_order_id': self.id}
        }
    
    # == CORE LOGIC (TRIGGER) ==
    def action_confirm(self):
        _logger.info("--- [START] Make for Shortfall process for SO: %s ---", self.name)
        product_stock_map = {
            line.product_id: line.product_id.free_qty
            for line in self.order_line if line.product_id.type == 'product'
        }
        
        activation_level = self.company_id.shortfall_activation_level
        if not activation_level or activation_level == 'disabled':
            _logger.info("Shortfall feature is disabled in settings. Skipping.")
            return super(SaleOrder, self).action_confirm()

        res = super(SaleOrder, self).action_confirm()

        for line in self.order_line:
            product = line.product_id
            
            is_feature_active = False
            if activation_level == 'category':
                is_feature_active = product.categ_id.is_make_for_shortfall
            elif activation_level == 'product':
                is_feature_active = product.is_make_for_shortfall
            elif activation_level == 'both':
                is_feature_active = product.is_make_for_shortfall or product.categ_id.is_make_for_shortfall

            if not is_feature_active:
                _logger.info("Product '%s' is not configured for shortfall. Skipping.", product.name)
                continue

            if product in product_stock_map:
                available_qty = product_stock_map[product]
                if line.product_uom_qty > available_qty:
                    _logger.info("Shortfall detected for '%s'. Ordered: %s, Available: %s.", 
                                 product.name, line.product_uom_qty, available_qty)
                    shortfall_qty = line.product_uom_qty - available_qty
                    bom_dict = self.env['mrp.bom']._bom_find(line.product_id, company_id=self.company_id.id, bom_type='normal')
                    specific_bom = bom_dict[line.product_id]
                    if not specific_bom:
                        _logger.warning("No valid BoM found for '%s'. Cannot create MO.", product.name)
                        continue
                        
                    production_vals = {
                        'product_id': line.product_id.id,
                        'product_uom_id': line.product_uom.id,
                        'product_qty': shortfall_qty,
                        'bom_id': specific_bom.id,
                        'origin': self.name,
                        'company_id': self.company_id.id,
                        'sale_order_id': self.id,
                        'job_order': self.job_order,
                    }
                    new_mo = self.env['mrp.production'].create(production_vals)
                    _logger.info("SUCCESS: Created Parent MO '%s'.", new_mo.name)
                    
                    if new_mo:
                        _logger.info("Confirming Parent MO '%s' to generate components.", new_mo.name)
                        new_mo.action_confirm()
                        _logger.info("Triggering component check for Parent MO '%s'.", new_mo.name)
                        new_mo._check_and_replenish_components()

        _logger.info("--- [END] Make for Shortfall process for SO: %s ---", self.name)
        return res