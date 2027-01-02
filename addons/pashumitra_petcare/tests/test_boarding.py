# -*- coding: utf-8 -*-
from datetime import timedelta
from odoo import fields
from odoo.exceptions import ValidationError
from .common import PashumitraTestCommon


class TestBoarding(PashumitraTestCommon):

    def test_species_separation_strictly_enforced(self):
        today = fields.Date.context_today(self.env.user)
        with self.assertRaises(ValidationError):
            self.env['pashumitra.boarding'].create({
                'pet_id': self.dog_calm.id,
                'owner_id': self.owner_a.id,
                'kennel_id': self.kennel_c1.id,
                'check_in_date': today,
                'check_out_date': today + timedelta(days=2),
            })
        with self.assertRaises(ValidationError):
            self.env['pashumitra.boarding'].create({
                'pet_id': self.cat_b.id,
                'owner_id': self.owner_b.id,
                'kennel_id': self.kennel_d1.id,
                'check_in_date': today,
                'check_out_date': today + timedelta(days=2),
            })

    def test_kennel_overlap_blocked_and_consecutive_allowed(self):
        today = fields.Date.context_today(self.env.user)
        b1 = self.env['pashumitra.boarding'].create({
            'pet_id': self.dog_calm.id,
            'owner_id': self.owner_a.id,
            'kennel_id': self.kennel_d1.id,
            'check_in_date': today,
            'check_out_date': today + timedelta(days=3),
            'rate_per_night': 900.0,
            'medication_instructions': 'Morning tablet after meal',
        })
        self.assertEqual(b1.nights, 3)
        self.assertEqual(b1.total_amount, 2700.0)
        self.assertEqual(b1.advance_required, 1350.0)

        # Overlapping stay fails
        with self.assertRaises(ValidationError):
            self.env['pashumitra.boarding'].create({
                'pet_id': self.dog_reactive.id,
                'owner_id': self.owner_a.id,
                'kennel_id': self.kennel_d1.id,
                'check_in_date': today + timedelta(days=2),
                'check_out_date': today + timedelta(days=5),
            })

        # Consecutive stay (check-in == previous check-out) succeeds
        b2 = self.env['pashumitra.boarding'].create({
            'pet_id': self.dog_reactive.id,
            'owner_id': self.owner_a.id,
            'kennel_id': self.kennel_d1.id,
            'check_in_date': today + timedelta(days=3),
            'check_out_date': today + timedelta(days=5),
        })
        self.assertEqual(b2.nights, 2)

        # Confirm generates daily care checklist tasks incl. medication
        b1.action_confirm()
        self.assertTrue(b1.care_task_ids)
        self.assertTrue(b1.care_task_ids.filtered(lambda t: t.task_type == 'medication'))
        self.assertFalse(any(b1.care_task_ids.mapped('is_completed')))

    def test_exact_kennel_counts_seeded(self):
        dog_k = self.env['pashumitra.kennel'].search_count([('species_type', '=', 'dog')])
        cat_k = self.env['pashumitra.kennel'].search_count([('species_type', '=', 'cat')])
        rooms = self.env['pashumitra.clinic.resource'].search_count([('resource_type', '=', 'consultation_room')])
        bays = self.env['pashumitra.clinic.resource'].search_count([('resource_type', '=', 'grooming_bay')])
        self.assertEqual(dog_k, 8)
        self.assertEqual(cat_k, 4)
        self.assertEqual(rooms, 2)
        self.assertEqual(bays, 1)
