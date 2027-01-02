# -*- coding: utf-8 -*-
from odoo import fields, models


class AccountMove(models.Model):
    _inherit = 'account.move'

    pashumitra_pet_id = fields.Many2one(
        'pashumitra.pet',
        string='Pet',
        ondelete='set null',
        index=True,
    )
    pashumitra_appointment_id = fields.Many2one(
        'pashumitra.appointment',
        string='Appointment',
        ondelete='set null',
    )
    pashumitra_boarding_id = fields.Many2one(
        'pashumitra.boarding',
        string='Boarding Reservation',
        ondelete='set null',
        index=True,
    )
    pashumitra_category = fields.Selection(
        selection=[
            ('medical', 'Medical / Consultation'),
            ('pharmacy', 'Pharmacy / Pet Food'),
            ('grooming', 'Grooming'),
            ('boarding', 'Boarding'),
            ('wellness', 'Package / Wellness'),
            ('mixed', 'Mixed Clinic Bill'),
        ],
        string='Clinic Service Category',
    )
    pashumitra_payment_method = fields.Selection(
        selection=[
            ('cash', 'Cash'),
            ('card', 'Card'),
            ('upi', 'UPI'),
            ('bank', 'Bank Transfer'),
            ('mixed', 'Split Payment'),
        ],
        string='Payment Mode',
        help='Informational mode recorded alongside standard Odoo payment registration (Cash/Card/UPI).',
    )


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    pashumitra_category = fields.Selection(
        selection=[
            ('medical', 'Medical / Consultation'),
            ('pharmacy', 'Pharmacy / Pet Food'),
            ('grooming', 'Grooming'),
            ('boarding', 'Boarding'),
            ('wellness', 'Package / Wellness'),
        ],
        string='Clinic Category',
    )
    pashumitra_discount_applied = fields.Boolean(
        string='Membership Discount Applied',
        default=False,
        readonly=True,
        copy=False,
    )
