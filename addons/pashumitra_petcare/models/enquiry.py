# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class PashumitraEnquiry(models.Model):
    _name = 'pashumitra.enquiry'
    _description = 'Customer Enquiry'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'enquiry_date desc, id desc'

    name = fields.Char(
        string='Enquiry Reference',
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _('New'),
    )
    company_id = fields.Many2one(
        'res.company',
        string='Clinic',
        required=True,
        default=lambda self: self.env.company,
    )
    owner_id = fields.Many2one(
        'res.partner',
        string='Pet Parent (Existing Contact)',
        tracking=True,
        help='Select an existing contact to avoid creating duplicates.',
    )
    contact_name = fields.Char(string='Enquirer Name', tracking=True)
    contact_phone = fields.Char(string='Phone / WhatsApp', tracking=True)
    pet_id = fields.Many2one(
        'pashumitra.pet',
        string='Pet',
        domain="[('owner_id', '=', owner_id)]",
        tracking=True,
    )
    source = fields.Selection(
        selection=[
            ('call', 'Phone Call'),
            ('walk_in', 'Walk-in'),
            ('whatsapp', 'WhatsApp'),
            ('other', 'Other'),
        ],
        string='Enquiry Source',
        required=True,
        default='call',
        tracking=True,
    )
    service_type = fields.Selection(
        selection=[
            ('vet_consultation', 'Veterinary Consultation'),
            ('grooming', 'Grooming'),
            ('boarding', 'Pet Boarding'),
            ('vaccination', 'Vaccination'),
            ('package', 'Service Package / Wellness Plan'),
            ('pharmacy', 'Pharmacy / Pet Food'),
            ('other', 'Other'),
        ],
        string='Requested Service Category',
        required=True,
        default='vet_consultation',
        tracking=True,
    )
    requested_service_id = fields.Many2one(
        'product.product',
        string='Requested Service / Product',
    )
    enquiry_date = fields.Datetime(
        string='Enquiry Date',
        required=True,
        default=fields.Datetime.now,
        tracking=True,
    )
    preferred_datetime = fields.Datetime(string='Preferred Slot')
    assigned_staff_id = fields.Many2one(
        'pashumitra.staff',
        string='Assigned Staff',
        tracking=True,
    )
    notes = fields.Text(string='Enquiry Notes')
    stage = fields.Selection(
        selection=[
            ('new', 'New'),
            ('contacted', 'Contacted'),
            ('qualified', 'Qualified'),
            ('converted', 'Converted'),
            ('lost', 'Lost'),
        ],
        string='Stage',
        required=True,
        default='new',
        tracking=True,
        index=True,
    )
    lost_reason = fields.Text(string='Lost Reason', tracking=True)
    appointment_id = fields.Many2one(
        'pashumitra.appointment',
        string='Converted Appointment',
        readonly=True,
        copy=False,
    )
    boarding_id = fields.Many2one(
        'pashumitra.boarding',
        string='Converted Boarding',
        readonly=True,
        copy=False,
    )
    is_converted = fields.Boolean(
        string='Converted',
        compute='_compute_is_converted',
        store=True,
    )

    _enquiry_name_uniq = models.Constraint(
        'UNIQUE(name)',
        'Enquiry reference must be unique!',
    )

    @api.depends('appointment_id', 'boarding_id')
    def _compute_is_converted(self):
        for rec in self:
            rec.is_converted = bool(rec.appointment_id or rec.boarding_id)

    @api.onchange('owner_id')
    def _onchange_owner_id(self):
        if self.owner_id:
            if not self.contact_name:
                self.contact_name = self.owner_id.name
            if not self.contact_phone:
                self.contact_phone = self.owner_id.phone
            if self.pet_id and self.pet_id.owner_id != self.owner_id:
                self.pet_id = False

    @api.constrains('stage', 'lost_reason')
    def _check_lost_reason(self):
        for rec in self:
            if rec.stage == 'lost' and not (rec.lost_reason or '').strip():
                raise ValidationError(_('Please provide a Lost Reason when marking an enquiry as Lost.'))

    @api.constrains('stage', 'appointment_id', 'boarding_id')
    def _check_converted_has_booking(self):
        for rec in self:
            if rec.stage == 'converted' and not (rec.appointment_id or rec.boarding_id):
                raise ValidationError(_('Use a Convert button: an enquiry is Converted only when a booking exists.'))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('pashumitra.enquiry') or _('New')
        return super().create(vals_list)

    def action_mark_contacted(self):
        for rec in self:
            if rec.stage in ('converted', 'lost'):
                raise UserError(_('Cannot move a converted or lost enquiry back to Contacted.'))
            rec.stage = 'contacted'

    def action_mark_qualified(self):
        for rec in self:
            if rec.stage in ('converted', 'lost'):
                raise UserError(_('Cannot move a converted or lost enquiry back to Qualified.'))
            rec.stage = 'qualified'

    def action_mark_lost(self):
        for rec in self:
            if rec.is_converted:
                raise UserError(_('Converted enquiry "%s" cannot be marked Lost.', rec.name))
            if not (rec.lost_reason or '').strip():
                raise ValidationError(_('Please enter a Lost Reason before marking this enquiry as Lost.'))
            rec.stage = 'lost'

    def _ensure_owner_for_conversion(self):
        self.ensure_one()
        if self.owner_id:
            return self.owner_id
        # Reuse existing contact by phone if available to prevent duplicate owners
        phone = (self.contact_phone or '').strip()
        if phone:
            existing = self.env['res.partner'].search([('phone', '=', phone)], limit=1)
            if existing:
                self.owner_id = existing
                return existing
        if not (self.contact_name or '').strip():
            raise UserError(_('Select an existing Pet Parent or enter the Enquirer Name before converting.'))
        partner = self.env['res.partner'].create({
            'name': self.contact_name.strip(),
            'phone': phone or False,
            'is_pet_parent': True,
            'preferred_contact_channel': self.source if self.source in ('call', 'whatsapp', 'walk_in') else 'phone',
        })
        self.owner_id = partner
        return partner

    def action_convert_to_appointment(self):
        self.ensure_one()
        if self.is_converted:
            raise UserError(_('Enquiry "%s" has already been converted. Duplicate conversion is not allowed.', self.name))
        if self.stage == 'lost':
            raise UserError(_('Cannot convert a lost enquiry.'))
        if self.service_type in ('boarding', 'package', 'pharmacy'):
            raise UserError(_('This service category cannot be booked as an appointment.'))
        if not self.preferred_datetime:
            raise UserError(_('Please set a Preferred Slot before converting to an appointment.'))
        owner = self._ensure_owner_for_conversion()
        if not self.pet_id:
            raise UserError(_('Please select or create the Pet on this enquiry before converting to an appointment.'))

        appt_type = 'grooming' if self.service_type == 'grooming' else 'vet_consultation'
        if self.service_type == 'vaccination':
            appt_type = 'vaccination'

        start_dt = self.preferred_datetime
        service_product = self.requested_service_id
        if not service_product:
            xml_id = (
                'pashumitra_petcare.product_full_grooming'
                if appt_type == 'grooming'
                else 'pashumitra_petcare.product_vet_consultation'
            )
            service_product = self.env.ref(xml_id, raise_if_not_found=False)

        appt = self.env['pashumitra.appointment'].create({
            'pet_id': self.pet_id.id,
            'owner_id': owner.id,
            'service_id': service_product.id if service_product else False,
            'service_type': appt_type,
            'start_datetime': start_dt,
            'enquiry_id': self.id,
            'notes': self.notes,
            'state': 'draft',
        })
        self.write({
            'appointment_id': appt.id,
            'stage': 'converted',
        })
        return {
            'type': 'ir.actions.act_window',
            'name': _('Converted Appointment'),
            'res_model': 'pashumitra.appointment',
            'res_id': appt.id,
            'view_mode': 'form',
            'target': 'current',
        }

    def action_convert_to_boarding(self):
        self.ensure_one()
        if self.is_converted:
            raise UserError(_('Enquiry "%s" has already been converted. Duplicate conversion is not allowed.', self.name))
        if self.stage == 'lost':
            raise UserError(_('Cannot convert a lost enquiry.'))
        owner = self._ensure_owner_for_conversion()
        if not self.pet_id:
            raise UserError(_('Please select or create the Pet on this enquiry before converting to a boarding booking.'))

        return {
            'type': 'ir.actions.act_window',
            'name': _('New Boarding Reservation'),
            'res_model': 'pashumitra.boarding',
            'view_mode': 'form',
            'target': 'current',
            'context': {
                'default_pet_id': self.pet_id.id,
                'default_owner_id': owner.id,
                'default_enquiry_id': self.id,
                'default_special_notes': self.notes or '',
            },
        }
