# -*- coding: utf-8 -*-
from datetime import timedelta
from odoo import api, fields, models, _
from odoo.exceptions import UserError
from ..models.appointment import SERVICE_DURATIONS_MINUTES


class AppointmentRescheduleWizard(models.TransientModel):
    _name = 'pashumitra.appointment.reschedule.wizard'
    _description = 'Reschedule Clinic Appointment'

    appointment_id = fields.Many2one('pashumitra.appointment', string='Appointment', required=True, readonly=True)
    pet_id = fields.Many2one(related='appointment_id.pet_id', string='Pet', readonly=True)
    service_type = fields.Selection(related='appointment_id.service_type', string='Service Type', readonly=True)
    current_start = fields.Datetime(related='appointment_id.start_datetime', string='Current Start', readonly=True)
    new_start_datetime = fields.Datetime(string='New Start Date & Time', required=True)
    veterinarian_id = fields.Many2one(
        'pashumitra.staff',
        string='Veterinarian',
        domain="[('role', '=', 'veterinarian'), ('active', '=', True)]",
    )
    groomer_id = fields.Many2one(
        'pashumitra.staff',
        string='Groomer',
        domain="[('role', '=', 'groomer'), ('active', '=', True)]",
    )
    resource_id = fields.Many2one('pashumitra.clinic.resource', string='Room / Grooming Bay')
    reason = fields.Char(string='Reschedule Reason')

    def action_reschedule(self):
        self.ensure_one()
        appt = self.appointment_id
        if appt.state in ('done', 'cancelled'):
            raise UserError(_('Completed or Cancelled appointments cannot be rescheduled.'))
        duration = SERVICE_DURATIONS_MINUTES.get(appt.service_type, 20)
        new_end = self.new_start_datetime + timedelta(minutes=duration)
        vals = {
            'start_datetime': self.new_start_datetime,
            'end_datetime': new_end,
            'reminder_sent': False,
        }
        if appt.service_type == 'grooming':
            if self.groomer_id:
                vals['groomer_id'] = self.groomer_id.id
        else:
            if self.veterinarian_id:
                vals['veterinarian_id'] = self.veterinarian_id.id
        if self.resource_id:
            vals['resource_id'] = self.resource_id.id
        # Server-side constraints enforce operating hours, conflicts, unavailability & senior groomer rule
        appt.write(vals)
        appt.message_post(
            body=_('Appointment rescheduled to %s. Reason: %s', self.new_start_datetime, self.reason or _('Not specified')),
            subtype_xmlid='mail.mt_note',
        )
        return {'type': 'ir.actions.act_window_close'}
