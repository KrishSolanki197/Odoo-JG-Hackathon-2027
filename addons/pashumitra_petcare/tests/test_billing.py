# -*- coding: utf-8 -*-
from datetime import timedelta
from odoo import fields
from .common import PashumitraTestCommon


class TestBillingAndWellness(PashumitraTestCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        company = cls.env.company
        sale_journal = cls.env['account.journal'].search([
            ('type', '=', 'sale'), ('company_id', '=', company.id)
        ], limit=1)
        if not sale_journal:
            income_acc = cls.env['account.account'].search([
                ('account_type', '=', 'income'), ('company_ids', 'in', [company.id])
            ], limit=1)
            if not income_acc:
                income_acc = cls.env['account.account'].create({
                    'name': 'Clinic Sales Income',
                    'code': '400001',
                    'account_type': 'income',
                    'company_ids': [(4, company.id)],
                })
            cls.env['account.journal'].create({
                'name': 'Customer Invoices',
                'type': 'sale',
                'code': 'INV',
                'default_account_id': income_acc.id,
                'company_id': company.id,
            })

    def test_wellness_discount_only_on_eligible_pharmacy_and_idempotent(self):
        pkg = self.env.ref('pashumitra_petcare.package_annual_wellness')
        today = fields.Date.context_today(self.env.user)
        mem = self.env['pashumitra.wellness.membership'].create({
            'owner_id': self.owner_a.id,
            'pet_id': self.dog_calm.id,
            'package_id': pkg.id,
            'start_date': today,
            'expiry_date': today + timedelta(days=365),
        })
        mem.action_activate()

        order = self.env['sale.order'].create({
            'partner_id': self.owner_a.id,
            'pashumitra_pet_id': self.dog_calm.id,
            'order_line': [
                (0, 0, {
                    'product_id': self.vaccine_product.id,
                    'product_uom_qty': 2.0,
                    'price_unit': 600.0,
                    'pashumitra_category': 'pharmacy',
                }),
                (0, 0, {
                    'product_id': self.non_eligible_service.id,
                    'product_uom_qty': 1.0,
                    'price_unit': 1500.0,
                    'pashumitra_category': 'grooming',
                }),
            ],
        })
        order.action_apply_wellness_discount()
        pharm_line = order.order_line.filtered(lambda l: l.pashumitra_category == 'pharmacy')
        groom_line = order.order_line.filtered(lambda l: l.pashumitra_category == 'grooming')
        self.assertEqual(pharm_line.discount, 10.0)
        self.assertEqual(groom_line.discount, 0.0)

        # Calling again does not alter or duplicate discount
        order.action_apply_wellness_discount()
        self.assertEqual(pharm_line.discount, 10.0)

    def test_boarding_advance_and_checkout_invoice_split(self):
        today = fields.Date.context_today(self.env.user)
        b = self.env['pashumitra.boarding'].create({
            'pet_id': self.dog_calm.id,
            'owner_id': self.owner_a.id,
            'kennel_id': self.kennel_d2.id,
            'check_in_date': today,
            'check_out_date': today + timedelta(days=4),
            'rate_per_night': 900.0,
        })
        self.assertEqual(b.total_amount, 3600.0)
        self.assertEqual(b.advance_required, 1800.0)
        b.action_confirm()
        b.action_create_advance_invoice()
        self.assertEqual(b.advance_invoice_id.amount_untaxed, 1800.0)
        b.action_check_in()
        wiz = self.env['pashumitra.boarding.checkout.wizard'].create({
            'boarding_id': b.id,
            'create_final_invoice': True,
            'payment_mode': 'upi',
        })
        wiz.action_confirm_checkout()
        self.assertEqual(b.state, 'checked_out')
        self.assertEqual(b.final_invoice_id.amount_untaxed, 1800.0)
