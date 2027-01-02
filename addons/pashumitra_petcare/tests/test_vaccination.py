# -*- coding: utf-8 -*-
from datetime import timedelta
from odoo import fields
from odoo.exceptions import ValidationError
from .common import PashumitraTestCommon


class TestVaccination(PashumitraTestCommon):

    def test_expired_vaccine_lot_blocked(self):
        expired_lot = self.env['stock.lot'].create({
            'name': 'LOT-EXP-001',
            'product_id': self.vaccine_product.id,
            'company_id': self.env.company.id,
            'expiration_date': fields.Datetime.now() - timedelta(days=5),
        })
        with self.assertRaises(ValidationError):
            self.env['pashumitra.vaccination'].create({
                'pet_id': self.dog_calm.id,
                'vaccine_product_id': self.vaccine_product.id,
                'veterinarian_id': self.vet_1.id,
                'lot_id': expired_lot.id,
                'administered_date': fields.Date.context_today(self.env.user),
                'state': 'administered',
            })

    def test_due_date_and_idempotent_alerts(self):
        today = fields.Date.context_today(self.env.user)
        with self.assertRaises(ValidationError):
            self.env['pashumitra.vaccination'].create({
                'pet_id': self.dog_calm.id,
                'vaccine_product_id': self.vaccine_product.id,
                'administered_date': today,
                'next_due_date': today - timedelta(days=1),
            })

        vax = self.env['pashumitra.vaccination'].create({
            'pet_id': self.dog_calm.id,
            'vaccine_product_id': self.vaccine_product.id,
            'veterinarian_id': self.vet_1.id,
            'next_due_date': today - timedelta(days=2),
            'state': 'scheduled',
        })
        self.env['pashumitra.vaccination']._cron_check_vaccination_due_dates()
        self.assertEqual(vax.state, 'overdue')
        self.assertTrue(vax.overdue_reminder_sent)
        msg_count = len(vax.message_ids)
        self.env['pashumitra.vaccination']._cron_check_vaccination_due_dates()
        self.assertEqual(len(vax.message_ids), msg_count)
