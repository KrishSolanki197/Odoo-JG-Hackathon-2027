# -*- coding: utf-8 -*-
from datetime import timedelta
from odoo import fields
from odoo.exceptions import UserError, ValidationError
from .common import PashumitraTestCommon


class TestBillingAndWellness(PashumitraTestCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        company = cls.env.company
        cls.sale_journal = cls.env['account.journal'].search([
            ('type', '=', 'sale'), ('company_id', '=', company.id)
        ], limit=1)
        if not cls.sale_journal:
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
            cls.sale_journal = cls.env['account.journal'].create({
                'name': 'Customer Invoices',
                'type': 'sale',
                'code': 'INV',
                'default_account_id': income_acc.id,
                'company_id': company.id,
            })

        cls.bank_journal = cls.env['account.journal'].search([
            ('type', '=', 'bank'), ('company_id', '=', company.id)
        ], limit=1)
        if not cls.bank_journal:
            bank_acc = cls.env['account.account'].create({
                'name': 'Clinic Bank Test',
                'code': '101401',
                'account_type': 'asset_cash',
                'company_ids': [(4, company.id)],
            })
            cls.bank_journal = cls.env['account.journal'].create({
                'name': 'Bank Test',
                'type': 'bank',
                'code': 'BNKT',
                'default_account_id': bank_acc.id,
                'company_id': company.id,
            })

        # Ensure receivable account exists for posting invoices on bare test DBs
        rec_acc = cls.env['account.account'].search([
            ('account_type', '=', 'asset_receivable'), ('company_ids', 'in', [company.id])
        ], limit=1)
        if not rec_acc:
            rec_acc = cls.env['account.account'].create({
                'name': 'Clinic Receivable',
                'code': '121001',
                'account_type': 'asset_receivable',
                'reconcile': True,
                'company_ids': [(4, company.id)],
            })
        cls.owner_a.property_account_receivable_id = rec_acc
        cls.owner_b.property_account_receivable_id = rec_acc

    def _post_and_pay_invoice(self, invoice, amount=None):
        invoice.action_post()
        ctx = {'active_model': 'account.move', 'active_ids': invoice.ids}
        vals = {'journal_id': self.bank_journal.id}
        if amount is not None:
            vals['amount'] = amount
        wiz = self.env['account.payment.register'].with_context(**ctx).create(vals)
        wiz.action_create_payments()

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

    def test_membership_benefit_usage_security_and_limits(self):
        today = fields.Date.context_today(self.env.user)
        puppy_pkg = self.env.ref('pashumitra_petcare.package_puppy_starter')
        wellness_pkg = self.env.ref('pashumitra_petcare.package_annual_wellness')
        checkup_benefit = puppy_pkg.benefit_ids.filtered(lambda b: b.benefit_type == 'checkup')[:1]  # qty=2
        other_benefit = wellness_pkg.benefit_ids.filtered(lambda b: b.is_unlimited)[:1]

        Usage = self.env['pashumitra.wellness.benefit.usage']
        mem = self.env['pashumitra.wellness.membership'].create({
            'owner_id': self.owner_a.id,
            'pet_id': self.dog_calm.id,
            'package_id': puppy_pkg.id,
            'start_date': today,
            'expiry_date': today + timedelta(days=180),
        })

        # Draft membership blocks redemption via direct ORM create
        with self.assertRaises(ValidationError):
            Usage.create({'membership_id': mem.id, 'benefit_id': checkup_benefit.id, 'quantity_used': 1})

        mem.action_activate()

        # Zero / negative quantities rejected
        with self.assertRaises(ValidationError):
            Usage.create({'membership_id': mem.id, 'benefit_id': checkup_benefit.id, 'quantity_used': 0})
        with self.assertRaises(ValidationError):
            Usage.create({'membership_id': mem.id, 'benefit_id': checkup_benefit.id, 'quantity_used': -2})

        # Wrong package benefit rejected
        with self.assertRaises(ValidationError):
            Usage.create({'membership_id': mem.id, 'benefit_id': other_benefit.id, 'quantity_used': 1})

        # Valid consumption up to limit (2)
        u1 = mem.action_consume_benefit(checkup_benefit, quantity=1, reference='Visit 1')
        u2 = Usage.create({'membership_id': mem.id, 'benefit_id': checkup_benefit.id, 'quantity_used': 1, 'reference': 'Visit 2'})
        self.assertEqual(u1.quantity_used + u2.quantity_used, 2)

        # Exceeding limit blocked via action AND direct ORM create AND direct ORM write
        with self.assertRaises(ValidationError):
            mem.action_consume_benefit(checkup_benefit, quantity=1, reference='Visit 3')
        with self.assertRaises(ValidationError):
            Usage.create({'membership_id': mem.id, 'benefit_id': checkup_benefit.id, 'quantity_used': 1})
        with self.assertRaises(ValidationError):
            u2.write({'quantity_used': 2})

        # Reassigning benefit to wrong package blocked even for manager/admin
        with self.assertRaises(ValidationError):
            u1.write({'benefit_id': other_benefit.id})

        # Non-manager cannot reassign membership or benefit references
        fd_group = self.env.ref('pashumitra_petcare.group_pashumitra_front_desk')
        fd_user = self.env['res.users'].create({
            'name': 'Front Desk Usage Test',
            'login': 'fd_usage_test',
            'group_ids': [(6, 0, [fd_group.id])],
        })
        with self.assertRaises(UserError):
            u1.with_user(fd_user).write({'benefit_id': checkup_benefit.id})

        # Unlimited benefit remains unlimited
        wmem = self.env['pashumitra.wellness.membership'].create({
            'owner_id': self.owner_a.id,
            'pet_id': self.dog_calm.id,
            'package_id': wellness_pkg.id,
            'start_date': today,
            'expiry_date': today + timedelta(days=365),
        })
        wmem.action_activate()
        wmem.action_consume_benefit(other_benefit, quantity=5, reference='Multi consult')
        wmem.action_consume_benefit(other_benefit, quantity=10, reference='More consults')

        # Cancelled membership blocks redemption
        wmem.action_cancel()
        with self.assertRaises(ValidationError):
            wmem.action_consume_benefit(other_benefit, quantity=1)

    def test_membership_expiration_cron_reliability(self):
        today = fields.Date.context_today(self.env.user)
        pkg = self.env.ref('pashumitra_petcare.package_annual_wellness')
        past_mem = self.env['pashumitra.wellness.membership'].create({
            'owner_id': self.owner_a.id,
            'pet_id': self.dog_calm.id,
            'package_id': pkg.id,
            'start_date': today - timedelta(days=400),
            'expiry_date': today - timedelta(days=10),
        })
        past_mem.action_activate()
        future_mem = self.env['pashumitra.wellness.membership'].create({
            'owner_id': self.owner_a.id,
            'pet_id': self.dog_reactive.id,
            'package_id': pkg.id,
            'start_date': today,
            'expiry_date': today + timedelta(days=30),
        })
        future_mem.action_activate()

        self.env['pashumitra.wellness.membership']._cron_expire_memberships()
        self.assertEqual(past_mem.state, 'expired')
        self.assertEqual(future_mem.state, 'active')
        # Re-running is idempotent
        self.env['pashumitra.wellness.membership']._cron_expire_memberships()
        self.assertEqual(past_mem.state, 'expired')
        self.assertEqual(future_mem.state, 'active')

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

        # Check-in blocked before advance invoice is created & paid
        with self.assertRaises(UserError):
            b.action_check_in()

        b.action_create_advance_invoice()
        self.assertEqual(b.advance_invoice_id.amount_untaxed, 1800.0)

        # Draft advance invoice still blocks check-in
        with self.assertRaises(UserError):
            b.action_check_in()

        # Post invoice without payment still blocks check-in
        b.advance_invoice_id.action_post()
        with self.assertRaises(UserError):
            b.action_check_in()

        # Partial payment still blocks check-in
        ctx = {'active_model': 'account.move', 'active_ids': b.advance_invoice_id.ids}
        self.env['account.payment.register'].with_context(**ctx).create({
            'journal_id': self.bank_journal.id,
            'amount': 500.0,
        }).action_create_payments()
        with self.assertRaises(UserError):
            b.action_check_in()

        # Pay remaining advance -> check-in succeeds
        self.env['account.payment.register'].with_context(**ctx).create({
            'journal_id': self.bank_journal.id,
            'amount': 1300.0,
        }).action_create_payments()
        b.action_check_in()
        self.assertEqual(b.state, 'checked_in')

        wiz = self.env['pashumitra.boarding.checkout.wizard'].create({
            'boarding_id': b.id,
            'create_final_invoice': True,
            'payment_mode': 'upi',
        })
        wiz.action_confirm_checkout()
        self.assertEqual(b.state, 'checked_out')
        self.assertEqual(b.final_invoice_id.amount_untaxed, 1800.0)

    def test_boarding_taxable_advance_and_extra_charges_checkout(self):
        today = fields.Date.context_today(self.env.user)
        boarding_product = self.env.ref('pashumitra_petcare.product_pet_boarding')
        orig_taxes = boarding_product.taxes_id
        tax_18 = self.env['account.tax'].create({
            'name': 'Test GST 18%',
            'amount': 18.0,
            'amount_type': 'percent',
            'type_tax_use': 'sale',
            'company_id': self.env.company.id,
        })
        boarding_product.taxes_id = [(6, 0, [tax_18.id])]
        try:
            b = self.env['pashumitra.boarding'].create({
                'pet_id': self.dog_calm.id,
                'owner_id': self.owner_a.id,
                'kennel_id': self.kennel_d1.id,
                'check_in_date': today,
                'check_out_date': today + timedelta(days=2),
                'rate_per_night': 1000.0,
            })
            b.action_confirm()
            b.action_create_advance_invoice()
            # 50% of 2000 = 1000 untaxed + 180 tax = 1180
            self.assertEqual(b.advance_invoice_id.amount_untaxed, 1000.0)
            self.assertEqual(b.advance_invoice_id.amount_total, 1180.0)
            self._post_and_pay_invoice(b.advance_invoice_id)
            b.action_check_in()

            wiz = self.env['pashumitra.boarding.checkout.wizard'].create({
                'boarding_id': b.id,
                'extra_charges': 500.0,
                'create_final_invoice': True,
                'payment_mode': 'card',
            })
            # Remaining untaxed: 1000 + 500 = 1500; with 18% tax = 1770
            self.assertAlmostEqual(wiz.balance_to_bill, 1770.0, places=2)
            wiz.action_confirm_checkout()
            final_inv = b.final_invoice_id
            self.assertEqual(final_inv.amount_untaxed, 1500.0)
            self.assertEqual(final_inv.amount_total, 1770.0)
            # No zero-price invoice lines
            self.assertTrue(all(l.price_unit > 0 for l in final_inv.invoice_line_ids if l.display_type == 'product'))
            # Combined total equals (2000 + 500) * 1.18 = 2950
            self.assertAlmostEqual(
                b.advance_invoice_id.amount_total + final_inv.amount_total, 2950.0, places=2
            )
        finally:
            boarding_product.taxes_id = [(6, 0, orig_taxes.ids)]

    def test_boarding_cancel_cleanup_and_posted_invoice_protection(self):
        today = fields.Date.context_today(self.env.user)
        b = self.env['pashumitra.boarding'].create({
            'pet_id': self.dog_calm.id,
            'owner_id': self.owner_a.id,
            'kennel_id': self.kennel_d1.id,
            'check_in_date': today + timedelta(days=5),
            'check_out_date': today + timedelta(days=7),
            'rate_per_night': 900.0,
        })
        b.action_confirm()
        b.action_create_advance_invoice()
        self.assertTrue(b.care_task_ids)
        b.action_cancel()
        self.assertEqual(b.state, 'cancelled')
        self.assertEqual(b.advance_invoice_id.state, 'cancel')
        self.assertTrue(all(b.care_task_ids.mapped('is_cancelled')))

        # Cancelled care tasks cannot be completed
        with self.assertRaises(UserError):
            b.care_task_ids[0].action_mark_completed()

        # Posted invoice blocks silent cancellation
        b2 = self.env['pashumitra.boarding'].create({
            'pet_id': self.dog_reactive.id,
            'owner_id': self.owner_a.id,
            'kennel_id': self.kennel_d2.id,
            'check_in_date': today + timedelta(days=5),
            'check_out_date': today + timedelta(days=7),
            'rate_per_night': 900.0,
        })
        b2.action_confirm()
        b2.action_create_advance_invoice()
        b2.advance_invoice_id.action_post()
        with self.assertRaises(UserError):
            b2.action_cancel()

    def test_front_desk_can_create_boarding_advance_invoice(self):
        fd_group = self.env.ref('pashumitra_petcare.group_pashumitra_front_desk')
        self.assertIn(self.env.ref('account.group_account_invoice'), fd_group.all_implied_ids)
        fd_user = self.env['res.users'].create({
            'name': 'Front Desk Billing User',
            'login': 'fd_billing_test',
            'group_ids': [(6, 0, [fd_group.id])],
        })
        today = fields.Date.context_today(self.env.user)
        b = self.env['pashumitra.boarding'].with_user(fd_user).create({
            'pet_id': self.dog_calm.id,
            'owner_id': self.owner_a.id,
            'kennel_id': self.kennel_d1.id,
            'check_in_date': today + timedelta(days=10),
            'check_out_date': today + timedelta(days=12),
            'rate_per_night': 900.0,
        })
        b.with_user(fd_user).action_confirm()
        b.with_user(fd_user).action_create_advance_invoice()
        self.assertTrue(b.advance_invoice_id)

    def test_appointment_membership_and_invoice_linkage(self):
        today = fields.Date.context_today(self.env.user)
        pkg = self.env.ref('pashumitra_petcare.package_annual_wellness')
        mem = self.env['pashumitra.wellness.membership'].create({
            'owner_id': self.owner_a.id,
            'pet_id': self.dog_calm.id,
            'package_id': pkg.id,
            'start_date': today,
            'expiry_date': today + timedelta(days=365),
        })
        mem.action_activate()
        ap = self.env['pashumitra.appointment'].create({
            'pet_id': self.dog_calm.id,
            'owner_id': self.owner_a.id,
            'service_type': 'vet_consultation',
            'start_datetime': self.ist_to_utc(1, 15, 0),
            'veterinarian_id': self.vet_1.id,
            'resource_id': self.room_1.id,
        })
        ap.action_confirm()
        ap.action_create_sale_order()
        self.assertEqual(ap.membership_id, mem)
        self.assertEqual(ap.sale_order_id.order_line[0].price_unit, 0.0)
        self.assertEqual(len(mem.usage_ids.filtered(lambda u: u.reference == f'Appointment {ap.name}')), 1)

        # Calling redemption again is idempotent
        ap._redeem_appointment_benefit_if_needed(mem)
        self.assertEqual(len(mem.usage_ids.filtered(lambda u: u.reference == f'Appointment {ap.name}')), 1)

        # Creating invoice linked to appointment populates appointment.invoice_id
        inv = self.env['account.move'].create({
            'move_type': 'out_invoice',
            'partner_id': self.owner_a.id,
            'pashumitra_appointment_id': ap.id,
            'pashumitra_pet_id': self.dog_calm.id,
            'invoice_line_ids': [(0, 0, {
                'product_id': self.env.ref('pashumitra_petcare.product_vet_consultation').id,
                'quantity': 1.0,
                'price_unit': 0.0,
                'pashumitra_category': 'medical',
            })],
        })
        self.assertEqual(ap.invoice_id, inv)
