# -*- coding: utf-8 -*-
from dateutil.relativedelta import relativedelta
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class PashumitraPet(models.Model):
    _name = 'pashumitra.pet'
    _description = 'Pet Profile'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'name, id'

    name = fields.Char(string='Pet Name', required=True, tracking=True)
    pet_code = fields.Char(
        string='Pet ID',
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _('New'),
    )
    owner_id = fields.Many2one(
        'res.partner',
        string='Pet Parent (Owner)',
        required=True,
        ondelete='restrict',
        tracking=True,
        index=True,
    )
    owner_phone = fields.Char(related='owner_id.phone', string='Owner Phone', readonly=True)
    owner_email = fields.Char(related='owner_id.email', string='Owner Email', readonly=True)

    species = fields.Selection(
        selection=[
            ('dog', 'Dog'),
            ('cat', 'Cat'),
            ('bird', 'Bird'),
            ('rabbit', 'Rabbit'),
            ('other', 'Other'),
        ],
        string='Species',
        required=True,
        default='dog',
        tracking=True,
    )
    breed = fields.Char(string='Breed', tracking=True)
    gender = fields.Selection(
        selection=[
            ('male', 'Male'),
            ('female', 'Female'),
            ('unknown', 'Unknown'),
        ],
        string='Gender',
        default='unknown',
    )
    is_neutered = fields.Boolean(string='Spayed / Neutered', tracking=True)
    color = fields.Char(string='Coat / Color')
    microchip_number = fields.Char(string='Microchip Number', copy=False)
    date_of_birth = fields.Date(string='Date of Birth', tracking=True)
    age_display = fields.Char(string='Age', compute='_compute_age_display')
    age_years = fields.Float(string='Age (Years)', compute='_compute_age_display')

    current_weight = fields.Float(
        string='Current Weight (kg)',
        digits=(6, 2),
        tracking=True,
        help='Automatically updated from Weight History records when new measurements are logged.',
    )
    temperament = fields.Selection(
        selection=[
            ('calm', 'Calm'),
            ('normal', 'Normal'),
            ('anxious', 'Anxious'),
            ('reactive', 'Reactive'),
        ],
        string='Temperament',
        required=True,
        default='normal',
        tracking=True,
        help='Anxious or reactive dogs require a qualified Senior Groomer for grooming bookings.',
    )
    requires_senior_groomer = fields.Boolean(
        string='Requires Senior Groomer',
        compute='_compute_requires_senior_groomer',
        store=True,
    )
    allergies = fields.Text(string='Allergies & Sensitivities', tracking=True)
    chronic_conditions = fields.Text(string='Known Conditions / Notes')
    dietary_preferences = fields.Text(string='Dietary Preferences')
    image_1920 = fields.Image(string='Photograph', max_width=1920, max_height=1920)
    active = fields.Boolean(string='Active', default=True, tracking=True)

    # Relationships
    weight_ids = fields.One2many('pashumitra.pet.weight', 'pet_id', string='Weight History')
    appointment_ids = fields.One2many('pashumitra.appointment', 'pet_id', string='Appointments')
    consultation_ids = fields.One2many('pashumitra.consultation', 'pet_id', string='Consultations')
    prescription_ids = fields.One2many('pashumitra.prescription', 'pet_id', string='Prescriptions')
    vaccination_ids = fields.One2many('pashumitra.vaccination', 'pet_id', string='Vaccinations')
    boarding_ids = fields.One2many('pashumitra.boarding', 'pet_id', string='Boarding History')
    membership_ids = fields.One2many('pashumitra.wellness.membership', 'pet_id', string='Wellness Memberships')
    document_ids = fields.Many2many(
        'ir.attachment',
        'pashumitra_pet_attachment_rel',
        'pet_id',
        'attachment_id',
        string='Medical Records & Documents',
        help='Upload vaccination certificates, lab reports, prior prescriptions, or ID documents.',
    )

    # Computed summary counts
    weight_count = fields.Integer(compute='_compute_counts')
    appointment_count = fields.Integer(compute='_compute_counts')
    consultation_count = fields.Integer(compute='_compute_counts')
    vaccination_count = fields.Integer(compute='_compute_counts')
    overdue_vaccine_count = fields.Integer(compute='_compute_counts')
    boarding_count = fields.Integer(compute='_compute_counts')
    has_active_membership = fields.Boolean(compute='_compute_has_active_membership')

    _pet_code_uniq = models.Constraint(
        'UNIQUE(pet_code)',
        'Pet ID must be unique!',
    )
    _check_current_weight = models.Constraint(
        'CHECK(current_weight >= 0)',
        'Pet weight cannot be negative.',
    )

    @api.depends('temperament', 'species')
    def _compute_requires_senior_groomer(self):
        for pet in self:
            pet.requires_senior_groomer = pet.temperament in ('anxious', 'reactive')

    @api.depends('date_of_birth')
    def _compute_age_display(self):
        today = fields.Date.context_today(self)
        for pet in self:
            if not pet.date_of_birth or pet.date_of_birth > today:
                pet.age_display = _('Unknown')
                pet.age_years = 0.0
                continue
            delta = relativedelta(today, pet.date_of_birth)
            parts = []
            if delta.years:
                parts.append(f"{delta.years} yr" if delta.years == 1 else f"{delta.years} yrs")
            if delta.months:
                parts.append(f"{delta.months} mo" if delta.months == 1 else f"{delta.months} mos")
            if not parts:
                parts.append(f"{delta.days} d")
            pet.age_display = ' '.join(parts)
            pet.age_years = round((today - pet.date_of_birth).days / 365.25, 2)

    def _compute_counts(self):
        today = fields.Date.context_today(self)
        for pet in self:
            pet.weight_count = len(pet.weight_ids)
            pet.appointment_count = len(pet.appointment_ids)
            pet.consultation_count = len(pet.consultation_ids)
            pet.vaccination_count = len(pet.vaccination_ids)
            pet.overdue_vaccine_count = len(
                pet.vaccination_ids.filtered(
                    lambda v: v.next_due_date and v.next_due_date < today and v.state in ('administered', 'scheduled', 'overdue')
                )
            )
            pet.boarding_count = len(pet.boarding_ids)

    def _compute_has_active_membership(self):
        today = fields.Date.context_today(self)
        for pet in self:
            pet.has_active_membership = bool(
                pet.membership_ids.filtered(
                    lambda m: m.state == 'active' and m.start_date <= today <= m.expiry_date
                )
            )

    @api.constrains('date_of_birth')
    def _check_date_of_birth(self):
        today = fields.Date.context_today(self)
        for pet in self:
            if pet.date_of_birth and pet.date_of_birth > today:
                raise ValidationError(_('Date of Birth for "%s" cannot be in the future.', pet.name))

    @api.constrains('current_weight')
    def _check_weight_positive(self):
        for pet in self:
            if pet.current_weight < 0:
                raise ValidationError(_('Weight for "%s" cannot be negative.', pet.name))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('pet_code', _('New')) == _('New'):
                vals['pet_code'] = self.env['ir.sequence'].next_by_code('pashumitra.pet') or _('New')
        pets = super().create(vals_list)
        # Flag owners as pet parents cleanly without duplicating contacts
        owners = pets.mapped('owner_id').filtered(lambda p: not p.is_pet_parent)
        if owners:
            owners.sudo().write({'is_pet_parent': True})
        # Record initial weight in append-only weight history when supplied
        weight_vals = []
        for pet in pets:
            if pet.current_weight > 0:
                weight_vals.append({
                    'pet_id': pet.id,
                    'weight_kg': pet.current_weight,
                    'measured_date': fields.Date.context_today(self),
                    'notes': _('Initial weight recorded on pet registration.'),
                })
        if weight_vals:
            self.env['pashumitra.pet.weight'].create(weight_vals)
        return pets

    def write(self, vals):
        res = super().write(vals)
        if 'owner_id' in vals:
            owners = self.mapped('owner_id').filtered(lambda p: not p.is_pet_parent)
            if owners:
                owners.sudo().write({'is_pet_parent': True})
        return res

    @api.depends('name', 'pet_code')
    def _compute_display_name(self):
        for pet in self:
            if pet.pet_code and pet.pet_code != _('New'):
                pet.display_name = f"[{pet.pet_code}] {pet.name}"
            else:
                pet.display_name = pet.name or ''

    def action_print_health_card(self):
        self.ensure_one()
        return self.env.ref('pashumitra_petcare.action_report_pet_health_card').report_action(self)

    def action_view_weights(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Weight History – %s', self.name),
            'res_model': 'pashumitra.pet.weight',
            'view_mode': 'list,graph,form',
            'domain': [('pet_id', '=', self.id)],
            'context': {'default_pet_id': self.id},
        }

    def action_view_appointments(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Appointments – %s', self.name),
            'res_model': 'pashumitra.appointment',
            'view_mode': 'list,calendar,form',
            'domain': [('pet_id', '=', self.id)],
            'context': {'default_pet_id': self.id, 'default_owner_id': self.owner_id.id},
        }

    def action_view_consultations(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Consultations – %s', self.name),
            'res_model': 'pashumitra.consultation',
            'view_mode': 'list,form',
            'domain': [('pet_id', '=', self.id)],
            'context': {'default_pet_id': self.id},
        }

    def action_view_vaccinations(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Vaccinations – %s', self.name),
            'res_model': 'pashumitra.vaccination',
            'view_mode': 'list,form',
            'domain': [('pet_id', '=', self.id)],
            'context': {'default_pet_id': self.id},
        }

    def action_view_boardings(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Boarding – %s', self.name),
            'res_model': 'pashumitra.boarding',
            'view_mode': 'list,calendar,form',
            'domain': [('pet_id', '=', self.id)],
            'context': {'default_pet_id': self.id, 'default_owner_id': self.owner_id.id},
        }
