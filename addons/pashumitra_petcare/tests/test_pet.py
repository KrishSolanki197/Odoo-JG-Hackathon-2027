# -*- coding: utf-8 -*-
from datetime import timedelta
from odoo import fields
from odoo.exceptions import UserError, ValidationError
from .common import PashumitraTestCommon


class TestPetAndEnquiry(PashumitraTestCommon):

    def test_multi_pet_owner_and_auto_flag(self):
        self.assertTrue(self.owner_a.is_pet_parent)
        self.assertEqual(self.owner_a.pet_count, 2)
        self.assertEqual(self.owner_b.pet_count, 1)

    def test_invalid_dob_and_weight_rejected(self):
        future_dob = fields.Date.context_today(self.env.user) + timedelta(days=10)
        with self.assertRaises(ValidationError):
            self.env['pashumitra.pet'].create({
                'name': 'FuturePup', 'owner_id': self.owner_a.id, 'species': 'dog', 'date_of_birth': future_dob,
            })
        with self.assertRaises(ValidationError):
            self.env['pashumitra.pet.weight'].create({
                'pet_id': self.dog_calm.id, 'weight_kg': -3.0,
            })

    def test_weight_history_preserved(self):
        initial_count = len(self.dog_calm.weight_ids)
        self.env['pashumitra.pet.weight'].create({
            'pet_id': self.dog_calm.id, 'weight_kg': 24.5, 'measured_date': fields.Date.context_today(self.env.user),
        })
        self.assertEqual(len(self.dog_calm.weight_ids), initial_count + 1)
        self.assertEqual(self.dog_calm.current_weight, 24.5)

    def test_enquiry_conversion_prevents_duplicates(self):
        enq = self.env['pashumitra.enquiry'].create({
            'owner_id': self.owner_a.id,
            'pet_id': self.dog_calm.id,
            'source': 'whatsapp',
            'service_type': 'vet_consultation',
            'preferred_datetime': self.ist_to_utc(1, 10, 0),
        })
        enq.action_convert_to_appointment()
        self.assertTrue(enq.is_converted)
        self.assertEqual(enq.stage, 'converted')
        self.assertTrue(enq.appointment_id)
        with self.assertRaises(UserError):
            enq.action_convert_to_appointment()

    def test_enquiry_rejects_wrong_or_fake_conversion(self):
        enq = self.env['pashumitra.enquiry'].create({
            'owner_id': self.owner_a.id,
            'pet_id': self.dog_calm.id,
            'service_type': 'boarding',
            'preferred_datetime': self.ist_to_utc(1, 11, 0),
        })
        with self.assertRaises(UserError):
            enq.action_convert_to_appointment()
        with self.assertRaises(ValidationError):
            enq.stage = 'converted'
