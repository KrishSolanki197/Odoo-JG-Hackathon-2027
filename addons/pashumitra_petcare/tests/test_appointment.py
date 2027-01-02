# -*- coding: utf-8 -*-
from datetime import timedelta
from odoo import fields
from odoo.exceptions import ValidationError
from .common import PashumitraTestCommon


class TestAppointmentScheduling(PashumitraTestCommon):

    def test_operating_hours_enforced(self):
        # 08:30 AM IST (before 9 AM)
        with self.assertRaises(ValidationError):
            self.env['pashumitra.appointment'].create({
                'pet_id': self.dog_calm.id,
                'owner_id': self.owner_a.id,
                'service_type': 'vet_consultation',
                'start_datetime': self.ist_to_utc(1, 8, 30),
                'veterinarian_id': self.vet_1.id,
                'resource_id': self.room_1.id,
            })
        # 19:50 IST vet consult ends at 20:10 IST (after 8 PM)
        with self.assertRaises(ValidationError):
            self.env['pashumitra.appointment'].create({
                'pet_id': self.dog_calm.id,
                'owner_id': self.owner_a.id,
                'service_type': 'vet_consultation',
                'start_datetime': self.ist_to_utc(1, 19, 50),
                'veterinarian_id': self.vet_1.id,
                'resource_id': self.room_1.id,
            })

    def test_vet_and_room_overlap_blocked_and_cancel_releases(self):
        slot = self.ist_to_utc(2, 11, 0)
        ap1 = self.env['pashumitra.appointment'].create({
            'pet_id': self.dog_calm.id,
            'owner_id': self.owner_a.id,
            'service_type': 'vet_consultation',
            'start_datetime': slot,
            'veterinarian_id': self.vet_1.id,
            'resource_id': self.room_1.id,
        })
        ap1.action_confirm()
        self.assertEqual(ap1.duration_minutes, 20)

        # Same vet overlapping (different pet & room)
        with self.assertRaises(ValidationError):
            self.env['pashumitra.appointment'].create({
                'pet_id': self.cat_b.id,
                'owner_id': self.owner_b.id,
                'service_type': 'vet_consultation',
                'start_datetime': slot + timedelta(minutes=10),
                'veterinarian_id': self.vet_1.id,
                'resource_id': self.room_2.id,
            })

        # Same room overlapping (different vet)
        with self.assertRaises(ValidationError):
            self.env['pashumitra.appointment'].create({
                'pet_id': self.cat_b.id,
                'owner_id': self.owner_b.id,
                'service_type': 'vet_consultation',
                'start_datetime': slot + timedelta(minutes=10),
                'veterinarian_id': self.vet_2.id,
                'resource_id': self.room_1.id,
            })

        # Cancel releases availability
        ap1.action_cancel()
        ap2 = self.env['pashumitra.appointment'].create({
            'pet_id': self.cat_b.id,
            'owner_id': self.owner_b.id,
            'service_type': 'vet_consultation',
            'start_datetime': slot,
            'veterinarian_id': self.vet_1.id,
            'resource_id': self.room_1.id,
        })
        self.assertEqual(ap2.state, 'draft')

    def test_reactive_dog_requires_senior_groomer(self):
        slot = self.ist_to_utc(3, 14, 0)
        with self.assertRaises(ValidationError):
            self.env['pashumitra.appointment'].create({
                'pet_id': self.dog_reactive.id,
                'owner_id': self.owner_a.id,
                'service_type': 'grooming',
                'start_datetime': slot,
                'groomer_id': self.junior_groomer.id,
                'resource_id': self.groom_bay.id,
            })
        ap = self.env['pashumitra.appointment'].create({
            'pet_id': self.dog_reactive.id,
            'owner_id': self.owner_a.id,
            'service_type': 'grooming',
            'start_datetime': slot,
            'groomer_id': self.senior_groomer.id,
            'resource_id': self.groom_bay.id,
        })
        self.assertEqual(ap.duration_minutes, 60)

    def test_staff_unavailability_and_idempotent_reminder(self):
        unavail_start = self.ist_to_utc(4, 9, 0)
        unavail_end = self.ist_to_utc(4, 13, 0)
        self.env['pashumitra.staff.unavailability'].create({
            'staff_id': self.vet_2.id,
            'reason_type': 'leave',
            'start_datetime': unavail_start,
            'end_datetime': unavail_end,
        })
        with self.assertRaises(ValidationError):
            self.env['pashumitra.appointment'].create({
                'pet_id': self.dog_calm.id,
                'owner_id': self.owner_a.id,
                'service_type': 'vet_consultation',
                'start_datetime': self.ist_to_utc(4, 10, 0),
                'veterinarian_id': self.vet_2.id,
                'resource_id': self.room_1.id,
            })

        # 1-day-before reminder idempotency
        target = fields.Datetime.now() + timedelta(hours=24)
        # Snap to valid clinic hour (12:00 IST next day)
        ap = self.env['pashumitra.appointment'].create({
            'pet_id': self.dog_calm.id,
            'owner_id': self.owner_a.id,
            'service_type': 'vet_consultation',
            'start_datetime': self.ist_to_utc(1, 12, 0),
            'veterinarian_id': self.vet_1.id,
            'resource_id': self.room_1.id,
        })
        ap.action_confirm()
        self.env['pashumitra.appointment']._cron_send_appointment_reminders()
        if target:
            first_msgs = len(ap.message_ids)
            self.env['pashumitra.appointment']._cron_send_appointment_reminders()
            self.assertEqual(len(ap.message_ids), first_msgs)

    def test_reschedule_via_write_resets_reminder_sent(self):
        ap = self.env['pashumitra.appointment'].create({
            'pet_id': self.dog_calm.id,
            'owner_id': self.owner_a.id,
            'service_type': 'vet_consultation',
            'start_datetime': self.ist_to_utc(5, 11, 0),
            'veterinarian_id': self.vet_1.id,
            'resource_id': self.room_1.id,
        })
        ap.write({'reminder_sent': True})
        self.assertTrue(ap.reminder_sent)
        # Reschedule with start_datetime only (omitting end_datetime)
        ap.write({'start_datetime': self.ist_to_utc(5, 14, 0)})
        self.assertFalse(ap.reminder_sent)
