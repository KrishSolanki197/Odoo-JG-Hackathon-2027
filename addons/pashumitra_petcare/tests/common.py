# -*- coding: utf-8 -*-
from datetime import datetime, time, timedelta
import pytz
from odoo import fields
from odoo.tests.common import TransactionCase

CLINIC_TZ = pytz.timezone('Asia/Kolkata')


class PashumitraTestCommon(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.owner_a = cls.env['res.partner'].create({
            'name': 'Owner Alpha',
            'phone': '+91 98250 99001',
            'email': 'alpha@test.pashumitra.local',
            'is_pet_parent': True,
        })
        cls.owner_b = cls.env['res.partner'].create({
            'name': 'Owner Beta',
            'phone': '+91 98250 99002',
            'email': 'beta@test.pashumitra.local',
            'is_pet_parent': True,
        })
        cls.dog_calm = cls.env['pashumitra.pet'].create({
            'name': 'Buddy',
            'owner_id': cls.owner_a.id,
            'species': 'dog',
            'breed': 'Labrador',
            'current_weight': 22.0,
            'temperament': 'calm',
        })
        cls.dog_reactive = cls.env['pashumitra.pet'].create({
            'name': 'Rex',
            'owner_id': cls.owner_a.id,
            'species': 'dog',
            'breed': 'Rottweiler',
            'current_weight': 35.0,
            'temperament': 'reactive',
        })
        cls.cat_b = cls.env['pashumitra.pet'].create({
            'name': 'Whiskers',
            'owner_id': cls.owner_b.id,
            'species': 'cat',
            'breed': 'Siamese',
            'current_weight': 4.0,
            'temperament': 'normal',
        })

        cls.vet_1 = cls.env['pashumitra.staff'].create({'name': 'Dr. Vet 1', 'role': 'veterinarian'})
        cls.vet_2 = cls.env['pashumitra.staff'].create({'name': 'Dr. Vet 2', 'role': 'veterinarian'})
        cls.senior_groomer = cls.env['pashumitra.staff'].create({
            'name': 'Senior Groomer', 'role': 'groomer', 'is_senior_groomer': True
        })
        cls.junior_groomer = cls.env['pashumitra.staff'].create({
            'name': 'Junior Groomer', 'role': 'groomer', 'is_senior_groomer': False
        })
        cls.caretaker = cls.env['pashumitra.staff'].create({'name': 'Caretaker 1', 'role': 'caretaker'})

        cls.room_1 = cls.env.ref('pashumitra_petcare.resource_consult_room_1')
        cls.room_2 = cls.env.ref('pashumitra_petcare.resource_consult_room_2')
        cls.groom_bay = cls.env.ref('pashumitra_petcare.resource_grooming_bay_1')
        cls.kennel_d1 = cls.env.ref('pashumitra_petcare.kennel_dog_01')
        cls.kennel_d2 = cls.env.ref('pashumitra_petcare.kennel_dog_02')
        cls.kennel_c1 = cls.env.ref('pashumitra_petcare.kennel_cat_01')

        cls.vaccine_product = cls.env['product.product'].create({
            'name': 'Test Core Vaccine',
            'type': 'consu',
            'is_storable': True,
            'tracking': 'lot',
            'use_expiration_date': True,
            'list_price': 600.0,
            'pashumitra_category': 'pharmacy',
            'is_pharmacy_item': True,
            'wellness_discount_eligible': True,
            'low_stock_threshold': 5.0,
        })
        cls.non_eligible_service = cls.env.ref('pashumitra_petcare.product_full_grooming')

    @staticmethod
    def ist_to_utc(day_offset, hour, minute=0):
        target_day = fields.Date.context_today(None) + timedelta(days=day_offset) if False else (
            datetime.now(CLINIC_TZ).date() + timedelta(days=day_offset)
        )
        local_dt = CLINIC_TZ.localize(datetime.combine(target_day, time(hour, minute)))
        return local_dt.astimezone(pytz.UTC).replace(tzinfo=None)
