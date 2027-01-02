# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class PashumitraConsultation(models.Model):
    _name = 'pashumitra.consultation'
    _description = 'Veterinary Consultation'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'visit_date desc, id desc'

    name = fields.Char(
        string='Consultation Ref',
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _('New'),
    )
    pet_id = fields.Many2one(
        'pashumitra.pet',
        string='Pet',
        required=True,
        ondelete='restrict',
        tracking=True,
        index=True,
    )
    owner_id = fields.Many2one(
        related='pet_id.owner_id',
        string='Pet Parent',
        store=True,
        readonly=True,
    )
    appointment_id = fields.Many2one(
        'pashumitra.appointment',
        string='Appointment',
        ondelete='set null',
        tracking=True,
    )
    veterinarian_id = fields.Many2one(
        'pashumitra.staff',
        string='Veterinarian',
        required=True,
        domain="[('role', '=', 'veterinarian'), ('active', '=', True)]",
        tracking=True,
    )
    visit_date = fields.Datetime(
        string='Visit Date',
        required=True,
        default=fields.Datetime.now,
        tracking=True,
    )
    weight_kg = fields.Float(string='Weight at Visit (kg)', digits=(6, 2), tracking=True)
    temperature_c = fields.Float(string='Temperature (°C)', digits=(4, 1))
    symptoms = fields.Text(string='Presenting Symptoms', required=True)
    examination_notes = fields.Text(string='Clinical Examination Notes')
    diagnosis = fields.Text(
        string='Diagnosis (Veterinarian Entered)',
        help='Clinical diagnosis entered exclusively by authorized veterinary staff.',
    )
    treatment_notes = fields.Text(string='Treatment Plan & Care Advice')
    internal_clinical_notes = fields.Text(
        string='Internal Veterinary Notes',
        help='Confidential notes visible only to clinical staff; excluded from pet-parent health cards.',
    )
    follow_up_date = fields.Date(string='Recommended Follow-up Date', tracking=True)
    prescription_ids = fields.One2many(
        'pashumitra.prescription',
        'consultation_id',
        string='Prescriptions',
    )
    prescription_count = fields.Integer(compute='_compute_prescription_count')
    state = fields.Selection(
        selection=[
            ('draft', 'In Progress'),
            ('done', 'Finalized'),
        ],
        string='Status',
        required=True,
        default='draft',
        tracking=True,
    )
    weight_record_id = fields.Many2one(
        'pashumitra.pet.weight',
        string='Logged Weight Record',
        readonly=True,
        copy=False,
    )

    _consult_name_uniq = models.Constraint(
        'UNIQUE(name)',
        'Consultation reference must be unique!',
    )
    _check_weight_nonneg = models.Constraint(
        'CHECK(weight_kg >= 0)',
        'Weight at visit cannot be negative.',
    )

    def _compute_prescription_count(self):
        for rec in self:
            rec.prescription_count = len(rec.prescription_ids)

    @api.constrains('veterinarian_id')
    def _check_vet_role(self):
        for rec in self:
            if rec.veterinarian_id and rec.veterinarian_id.role != 'veterinarian':
                raise ValidationError(_('Only a Veterinarian may be assigned to a medical consultation.'))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('pashumitra.consultation') or _('New')
        records = super().create(vals_list)
        records._append_weight_history_if_needed()
        return records

    def _append_weight_history_if_needed(self):
        Weight = self.env['pashumitra.pet.weight']
        for rec in self:
            if rec.weight_kg > 0 and not rec.weight_record_id:
                measured_dt = fields.Date.to_date(rec.visit_date) if rec.visit_date else fields.Date.context_today(rec)
                w = Weight.create({
                    'pet_id': rec.pet_id.id,
                    'weight_kg': rec.weight_kg,
                    'measured_date': measured_dt,
                    'notes': _('Recorded during consultation %s.', rec.name),
                })
                rec.weight_record_id = w

    def action_finalize(self):
        for rec in self:
            if not (rec.diagnosis or '').strip():
                raise UserError(_('Please enter the Veterinarian Diagnosis before finalizing consultation "%s".', rec.name))
            rec._append_weight_history_if_needed()
            rec.state = 'done'
            if rec.appointment_id and rec.appointment_id.state in ('confirmed', 'checked_in', 'in_progress'):
                rec.appointment_id.state = 'done'

    def action_create_prescription(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('New Prescription'),
            'res_model': 'pashumitra.prescription',
            'view_mode': 'form',
            'target': 'current',
            'context': {
                'default_consultation_id': self.id,
                'default_pet_id': self.pet_id.id,
                'default_veterinarian_id': self.veterinarian_id.id,
            },
        }
