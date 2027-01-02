# -*- coding: utf-8 -*-
from datetime import timedelta
from odoo import fields
from odoo.exceptions import UserError
from .common import PashumitraTestCommon


class TestInventoryAndExpiry(PashumitraTestCommon):

    def test_lot_expiry_and_low_stock_alerts_idempotent(self):
        lot = self.env['stock.lot'].create({
            'name': 'LOT-SOON-001',
            'product_id': self.vaccine_product.id,
            'company_id': self.env.company.id,
            'expiration_date': fields.Datetime.now() + timedelta(days=10),
        })
        self.assertTrue(lot.pashumitra_is_expiring_soon)
        self.assertFalse(lot.pashumitra_is_expired)

        self.env['stock.lot']._cron_check_lot_expiry_alerts()
        self.assertTrue(lot.pashumitra_expiry_alert_logged)
        msgs = len(lot.message_ids)
        self.env['stock.lot']._cron_check_lot_expiry_alerts()
        self.assertEqual(len(lot.message_ids), msgs)

        # Low stock alert (on-hand is 0 <= threshold 5)
        tmpl = self.vaccine_product.product_tmpl_id
        self.env['product.template']._cron_check_low_stock_alerts()
        self.assertTrue(tmpl.low_stock_alert_sent)
        p_msgs = len(tmpl.message_ids)
        self.env['product.template']._cron_check_low_stock_alerts()
        self.assertEqual(len(tmpl.message_ids), p_msgs)

    def _create_picking(self, picking_type, src_loc, dest_loc, product, lot, qty=1.0):
        picking = self.env['stock.picking'].create({
            'picking_type_id': picking_type.id,
            'location_id': src_loc.id,
            'location_dest_id': dest_loc.id,
            'partner_id': self.owner_a.id,
        })
        move = self.env['stock.move'].create({
            'product_id': product.id,
            'product_uom_qty': qty,
            'product_uom': product.uom_id.id,
            'location_id': src_loc.id,
            'location_dest_id': dest_loc.id,
            'picking_id': picking.id,
        })
        self.env['stock.move.line'].create({
            'move_id': move.id,
            'picking_id': picking.id,
            'product_id': product.id,
            'product_uom_id': product.uom_id.id,
            'location_id': src_loc.id,
            'location_dest_id': dest_loc.id,
            'lot_id': lot.id if lot else False,
            'quantity': qty,
            'picked': True,
        })
        picking.action_confirm()
        return picking

    def test_expired_lot_blocked_on_outgoing_delivery_only(self):
        wh = self.env['stock.warehouse'].search([('company_id', '=', self.env.company.id)], limit=1)
        customer_loc = self.env.ref('stock.stock_location_customers')
        supplier_loc = self.env.ref('stock.stock_location_suppliers')

        expired_lot = self.env['stock.lot'].create({
            'name': 'LOT-OUT-EXP',
            'product_id': self.vaccine_product.id,
            'company_id': self.env.company.id,
            'expiration_date': fields.Datetime.now() - timedelta(days=3),
        })
        valid_lot = self.env['stock.lot'].create({
            'name': 'LOT-OUT-VALID',
            'product_id': self.vaccine_product.id,
            'company_id': self.env.company.id,
            'expiration_date': fields.Datetime.now() + timedelta(days=60),
        })

        # Incoming receipt of expired lot is NOT blocked by outgoing delivery guard
        receipt = self._create_picking(wh.in_type_id, supplier_loc, wh.lot_stock_id, self.vaccine_product, expired_lot, qty=2.0)
        receipt.with_context(skip_expired=True).button_validate()
        self.assertEqual(receipt.state, 'done')

        # Outgoing customer delivery of expired lot IS blocked (even with skip_expired=True)
        out_exp = self._create_picking(wh.out_type_id, wh.lot_stock_id, customer_loc, self.vaccine_product, expired_lot, qty=1.0)
        with self.assertRaises(UserError):
            out_exp.with_context(skip_expired=True).button_validate()

        # Outgoing customer delivery of valid non-expired lot succeeds
        self.env['stock.quant']._update_available_quantity(self.vaccine_product, wh.lot_stock_id, 2.0, lot_id=valid_lot)
        out_ok = self._create_picking(wh.out_type_id, wh.lot_stock_id, customer_loc, self.vaccine_product, valid_lot, qty=1.0)
        out_ok.button_validate()
        self.assertEqual(out_ok.state, 'done')
