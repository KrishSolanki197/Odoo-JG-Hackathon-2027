# -*- coding: utf-8 -*-
from odoo import api, fields, models, _


class PashumitraClinicResource(models.Model):
    _name = 'pashumitra.clinic.resource'
    _description = 'Clinic Physical Resource (Room / Grooming Bay)'
    _order = 'resource_type, code, name'

    name = fields.Char(string='Resource Name', required=True)
    code = fields.Char(string='Code', required=True)
    resource_type = fields.Selection(
        selection=[
            ('consultation_room', 'Consultation Room'),
            ('grooming_bay', 'Grooming Bay'),
        ],
        string='Resource Type',
        required=True,
        default='consultation_room',
    )
    capacity = fields.Integer(string='Capacity', default=1)
    active = fields.Boolean(string='Active', default=True)
    notes = fields.Text(string='Equipment / Notes')
    appointment_count = fields.Integer(compute='_compute_appointment_count')

    _code_uniq = models.Constraint(
        'UNIQUE(code)',
        'Resource code must be unique!',
    )
    _check_capacity_positive = models.Constraint(
        'CHECK(capacity >= 1)',
        'Resource capacity must be at least 1.',
    )

    def _compute_appointment_count(self):
        data = self.env['pashumitra.appointment']._read_group(
            [('resource_id', 'in', self.ids)], ['resource_id'], ['__count']
        )
        mapping = {res.id: count for res, count in data}
        for rec in self:
            rec.appointment_count = mapping.get(rec.id, 0)
