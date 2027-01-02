# -*- coding: utf-8 -*-
from odoo import fields, models


class PashumitraKennel(models.Model):
    _name = 'pashumitra.kennel'
    _description = 'Boarding Kennel'
    _order = 'species_type desc, code asc'

    name = fields.Char(string='Kennel Name', required=True)
    code = fields.Char(string='Kennel Code', required=True)
    species_type = fields.Selection(
        selection=[
            ('dog', 'Dog Kennel'),
            ('cat', 'Cat Kennel'),
        ],
        string='Allowed Species',
        required=True,
        default='dog',
        index=True,
    )
    capacity = fields.Integer(string='Capacity (Pets)', default=1, required=True)
    active = fields.Boolean(string='Active', default=True)
    notes = fields.Text(string='Amenities / Notes')
    boarding_ids = fields.One2many('pashumitra.boarding', 'kennel_id', string='Reservations')
    current_status = fields.Selection(
        selection=[
            ('available', 'Available'),
            ('occupied', 'Occupied'),
            ('reserved', 'Reserved Today'),
        ],
        string='Current Status',
        compute='_compute_current_status',
    )

    _code_uniq = models.Constraint(
        'UNIQUE(code)',
        'Kennel code must be unique!',
    )
    _check_capacity_positive = models.Constraint(
        'CHECK(capacity >= 1)',
        'Kennel capacity must be at least 1.',
    )

    def _compute_current_status(self):
        today = fields.Date.context_today(self)
        Boarding = self.env['pashumitra.boarding']
        for kennel in self:
            checked_in = Boarding.search_count([
                ('kennel_id', '=', kennel.id),
                ('state', '=', 'checked_in'),
            ])
            if checked_in:
                kennel.current_status = 'occupied'
                continue
            reserved_today = Boarding.search_count([
                ('kennel_id', '=', kennel.id),
                ('state', '=', 'confirmed'),
                ('check_in_date', '<=', today),
                ('check_out_date', '>', today),
            ])
            kennel.current_status = 'reserved' if reserved_today else 'available'
