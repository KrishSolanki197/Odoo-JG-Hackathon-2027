
# -*- coding: utf-8 -*-
from datetime import datetime

import pytz

from odoo import fields

from .common import PashumitraTestCommon


CLINIC_TZ = pytz.timezone('Asia/Kolkata')


class TestDashboard(PashumitraTestCommon):

    def test_dashboard_metrics_use_live_records(self):
        dash = self.env['pashumitra.dashboard'].create({})

        self.assertEqual(dash.dog_kennels_total, 8)
        self.assertEqual(dash.cat_kennels_total, 4)

        self.assertGreaterEqual(
            dash.enquiry_conversion_pct,
            0.0,
        )

        self.assertLessEqual(
            dash.enquiry_conversion_pct,
            100.0,
        )

        self.assertTrue(dash.best_selling_summary)

    def _ensure_company_accounts(self, company):

        sale_j = self.env['account.journal'].search([
            ('type', '=', 'sale'),
            ('company_id', '=', company.id),
        ], limit=1)

        if not sale_j:

            inc = self.env['account.account'].search([
                ('account_type', '=', 'income'),
                ('company_ids', 'in', [company.id]),
            ], limit=1) or self.env['account.account'].create({
                'name': f'Income {company.name}',
                'code': f'40{company.id}001',
                'account_type': 'income',
                'company_ids': [(4, company.id)],
            })

            sale_j = self.env['account.journal'].create({
                'name': f'Sales {company.name}',
                'type': 'sale',
                'code': f'S{company.id}J',
                'default_account_id': inc.id,
                'company_id': company.id,
            })

        rec = self.env['account.account'].search([
            ('account_type', '=', 'asset_receivable'),
            ('company_ids', 'in', [company.id]),
        ], limit=1) or self.env['account.account'].create({
            'name': f'Receivable {company.name}',
            'code': f'12{company.id}001',
            'account_type': 'asset_receivable',
            'reconcile': True,
            'company_ids': [(4, company.id)],
        })

        return sale_j, rec

    def test_dashboard_credit_note_company_currency_and_xss(self):

        today = datetime.now(CLINIC_TZ).date()

        c1 = self.env.company

        j1, rec1 = self._ensure_company_accounts(c1)

        self.owner_a.with_company(
            c1
        ).property_account_receivable_id = rec1

        xss_prod = self.env['product.product'].create({
            'name': '<script>alert(1)</script> Vet Med',
            'type': 'service',
            'list_price': 1000.0,
            'taxes_id': [(5, 0, 0)],
            'pashumitra_category': 'pharmacy',
        })

        # Company 1 posted invoice:
        # 2 units x 500 = 1000
        # Credit note:
        # 1 unit x 300 = 300
        # Net pharmacy quantity = 1
        # Net pharmacy revenue = 700

        inv = self.env['account.move'].with_company(c1).create({
            'move_type': 'out_invoice',
            'partner_id': self.owner_a.id,
            'journal_id': j1.id,
            'invoice_date': today,
            'invoice_line_ids': [(0, 0, {
                'product_id': xss_prod.id,
                'quantity': 2.0,
                'price_unit': 500.0,
                'pashumitra_category': 'pharmacy',
            })],
        })

        inv.action_post()

        ref = self.env['account.move'].with_company(c1).create({
            'move_type': 'out_refund',
            'partner_id': self.owner_a.id,
            'journal_id': j1.id,
            'invoice_date': today,
            'invoice_line_ids': [(0, 0, {
                'product_id': xss_prod.id,
                'quantity': 1.0,
                'price_unit': 300.0,
                'pashumitra_category': 'pharmacy',
            })],
        })

        ref.action_post()

        # Foreign currency invoice in Company 1
        # EUR rate 0.5 => 100 EUR = 200 company currency

        eur = self.env.ref('base.EUR')
        eur.active = True

        self.env['res.currency.rate'].create({
            'currency_id': eur.id,
            'company_id': c1.id,
            'name': today,
            'rate': 0.5,
        })

        inv_fx = self.env['account.move'].with_company(c1).create({
            'move_type': 'out_invoice',
            'partner_id': self.owner_a.id,
            'journal_id': j1.id,
            'currency_id': eur.id,
            'invoice_date': today,
            'invoice_line_ids': [(0, 0, {
                'product_id': xss_prod.id,
                'quantity': 1.0,
                'price_unit': 100.0,
                'pashumitra_category': 'medical',
            })],
        })

        inv_fx.action_post()

        # Second company invoice must NOT leak
        # into Company 1 dashboard

        c2 = self.env['res.company'].create({
            'name': 'Other Clinic Co',
        })

        j2, rec2 = self._ensure_company_accounts(c2)

        self.owner_b.with_company(
            c2
        ).property_account_receivable_id = rec2

        inv_c2 = self.env['account.move'].with_company(c2).create({
            'move_type': 'out_invoice',
            'partner_id': self.owner_b.id,
            'journal_id': j2.id,
            'invoice_date': today,
            'invoice_line_ids': [(0, 0, {
                'product_id': xss_prod.id,
                'quantity': 1.0,
                'price_unit': 5000.0,
                'pashumitra_category': 'grooming',
            })],
        })

        inv_c2.action_post()

        # Create dashboard for Company 1

        dash = self.env['pashumitra.dashboard'].with_company(
            c1
        ).create({
            'company_id': c1.id,
        })

        # -------------------------------------------------
        # FINANCIAL KPI TESTS
        # -------------------------------------------------

        self.assertAlmostEqual(
            dash.rev_pharmacy,
            700.0,
            places=2,
        )

        self.assertAlmostEqual(
            dash.rev_medical,
            200.0,
            places=2,
        )

        self.assertAlmostEqual(
            dash.rev_grooming,
            0.0,
            places=2,
        )

        self.assertAlmostEqual(
            dash.revenue_today,
            900.0,
            places=2,
        )

        self.assertAlmostEqual(
            dash.pending_payments,
            1200.0,
            places=2,
        )

        # -------------------------------------------------
        # PHARMACY CREDIT NOTE REGRESSION TEST
        # -------------------------------------------------

        summary = str(dash.best_selling_summary)

        # Invoice quantity 2 minus refund quantity 1
        self.assertIn('>1</td>', summary)

        # Invoice revenue 1000 minus refund revenue 300
        self.assertIn('700.00', summary)

        # -------------------------------------------------
        # XSS SECURITY TEST
        # -------------------------------------------------

        self.assertNotIn(
            '<script>',
            summary,
        )

        self.assertIn(
            '&lt;script&gt;',
            summary,
        )
