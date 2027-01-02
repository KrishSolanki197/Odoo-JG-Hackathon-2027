# -*- coding: utf-8 -*-
from datetime import timedelta
from odoo import fields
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
