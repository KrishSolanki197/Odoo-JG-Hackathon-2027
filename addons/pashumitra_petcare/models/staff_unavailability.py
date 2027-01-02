# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class PashumitraStaffUnavailability(models.Model):
    _name = 'pashumitra.staff.unavailability'
    _description = 'Staff Unavailability / Leave'
    _order = 'start_datetime desc, id desc'

    staff_id = fields.Many2one(
        'pashumitra.staff',
        string='Staff Member',
        required=True,
        ondelete='cascade',
        index=True,
    )
    reason_type = fields.Selection(
        selection=[
            ('leave', 'Planned Leave'),
            ('sick', 'Sick / Medical Absence'),
            ('emergency', 'Emergency Absence'),
            ('training', 'Training / Break'),
            ('other', 'Other'),
        ],
        string='Reason Type',
        required=True,
        default='leave',
    )
    start_datetime = fields.Datetime(string='From', required=True, index=True)
    end_datetime = fields.Datetime(string='To', required=True, index=True)
    notes = fields.Char(string='Details')
    has_conflicting_appointments = fields.Boolean(
        string='Has Existing Appointments',
        compute='_compute_conflicting_appointments',
    )
    conflicting_appointment_count = fields.Integer(
        string='Conflicting Appointments',
        compute='_compute_conflicting_appointments',
    )

    @api.depends('staff_id', 'start_datetime', 'end_datetime')
    def _compute_conflicting_appointments(self):
        Appt = self.env['pashumitra.appointment']
        for rec in self:
            if not (rec.staff_id and rec.start_datetime and rec.end_datetime):
                rec.conflicting_appointment_count = 0
                rec.has_conflicting_appointments = False
                continue
            count = Appt.search_count([
                ('state', 'in', ('draft', 'confirmed', 'checked_in', 'in_progress')),
                ('start_datetime', '<', rec.end_datetime),
                ('end_datetime', '>', rec.start_datetime),
                '|',
                ('veterinarian_id', '=', rec.staff_id.id),
                ('groomer_id', '=', rec.staff_id.id),
            ])
            rec.conflicting_appointment_count = count
            rec.has_conflicting_appointments = bool(count)

    @api.constrains('start_datetime', 'end_datetime')
    def _check_dates(self):
        for rec in self:
            if rec.start_datetime and rec.end_datetime and rec.end_datetime <= rec.start_datetime:
                raise ValidationError(_('Unavailability end time must be after the start time.'))
