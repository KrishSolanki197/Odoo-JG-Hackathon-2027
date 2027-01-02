# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class PashumitraStaff(models.Model):
    _name = 'pashumitra.staff'
    _description = 'Clinic Staff Member'
    _inherit = ['mail.thread']
    _order = 'role, name'

    name = fields.Char(string='Staff Name', required=True, tracking=True)
    user_id = fields.Many2one('res.users', string='Related Odoo User', tracking=True)
    partner_id = fields.Many2one('res.partner', string='Contact Record')
    role = fields.Selection(
        selection=[
            ('veterinarian', 'Veterinarian'),
            ('groomer', 'Groomer'),
            ('caretaker', 'Caretaker'),
            ('front_desk', 'Front Desk'),
            ('manager', 'Clinic Manager'),
        ],
        string='Clinic Role',
        required=True,
        tracking=True,
    )
    is_senior_groomer = fields.Boolean(
        string='Senior Groomer (Anxious / Reactive Certified)',
        default=False,
        tracking=True,
        help='Only senior groomers may be assigned grooming appointments for anxious or reactive pets.',
    )
    license_number = fields.Char(string='Veterinary License / Registration No.')
    specialization = fields.Char(string='Specialization')
    phone = fields.Char(string='Phone')
    email = fields.Char(string='Email')
    active = fields.Boolean(string='Active', default=True, tracking=True)
    image_128 = fields.Image(string='Photo', max_width=128, max_height=128)

    unavailability_ids = fields.One2many(
        'pashumitra.staff.unavailability',
        'staff_id',
        string='Unavailability / Leave',
    )
    appointment_count = fields.Integer(compute='_compute_appointment_count')

    @api.constrains('is_senior_groomer', 'role')
    def _check_senior_groomer_role(self):
        for staff in self:
            if staff.is_senior_groomer and staff.role != 'groomer':
                raise ValidationError(_('Only a staff member with the Groomer role can be flagged as a Senior Groomer.'))

    def _compute_appointment_count(self):
        for staff in self:
            staff.appointment_count = self.env['pashumitra.appointment'].search_count([
                '|', ('veterinarian_id', '=', staff.id), ('groomer_id', '=', staff.id),
            ])

    def is_available(self, start_dt, end_dt):
        """Return True if staff is active and has no overlapping unavailability."""
        self.ensure_one()
        if not self.active:
            return False
        overlap = self.env['pashumitra.staff.unavailability'].search_count([
            ('staff_id', '=', self.id),
            ('start_datetime', '<', end_dt),
            ('end_datetime', '>', start_dt),
        ])
        return overlap == 0
