# -*- coding: utf-8 -*-
from datetime import datetime, time, timedelta
import pytz
from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError

CLINIC_TZ = pytz.timezone('Asia/Kolkata')
CLINIC_OPEN_HOUR = 9   # 09:00 AM IST
CLINIC_CLOSE_HOUR = 20  # 08:00 PM IST

SERVICE_DURATIONS_MINUTES = {
    'vet_consultation': 20,
    'vaccination': 20,
    'grooming': 60,
}

ACTIVE_APPOINTMENT_STATES = ('draft', 'confirmed', 'checked_in', 'in_progress')


class PashumitraAppointment(models.Model):
    _name = 'pashumitra.appointment'
    _description = 'Clinic Appointment'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'start_datetime desc, id desc'

    name = fields.Char(
        string='Appointment Reference',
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
    pet_id = fields.Many2one(
        'pashumitra.pet',
        string='Pet',
        required=True,
        ondelete='restrict',
        tracking=True,
        index=True,
    )
    owner_id = fields.Many2one(
        'res.partner',
        string='Pet Parent',
        required=True,
        ondelete='restrict',
        tracking=True,
        index=True,
    )
    pet_species = fields.Selection(related='pet_id.species', string='Species', readonly=True)
    pet_temperament = fields.Selection(
        related='pet_id.temperament',
        string='Pet Temperament',
        store=True,
        readonly=True,
    )
    requires_senior_groomer = fields.Boolean(
        related='pet_id.requires_senior_groomer',
        string='Needs Senior Groomer',
        readonly=True,
    )
    service_type = fields.Selection(
        selection=[
            ('vet_consultation', 'Veterinary Consultation (20 min)'),
            ('vaccination', 'Vaccination (20 min)'),
            ('grooming', 'Grooming Session (60 min)'),
        ],
        string='Appointment Type',
        required=True,
        default='vet_consultation',
        tracking=True,
    )
    service_id = fields.Many2one(
        'product.product',
        string='Service',
        domain="[('type', '=', 'service')]",
        tracking=True,
    )
    start_datetime = fields.Datetime(
        string='Start Date & Time',
        required=True,
        tracking=True,
        index=True,
    )
    end_datetime = fields.Datetime(
        string='End Date & Time',
        compute='_compute_end_datetime',
        store=True,
        readonly=False,
        tracking=True,
        index=True,
    )
    duration_minutes = fields.Integer(
        string='Duration (Minutes)',
        compute='_compute_duration_minutes',
        store=True,
    )
    veterinarian_id = fields.Many2one(
        'pashumitra.staff',
        string='Veterinarian',
        domain="[('role', '=', 'veterinarian'), ('active', '=', True)]",
        tracking=True,
        index=True,
    )
    groomer_id = fields.Many2one(
        'pashumitra.staff',
        string='Groomer',
        domain="[('role', '=', 'groomer'), ('active', '=', True)]",
        tracking=True,
        index=True,
    )
    resource_id = fields.Many2one(
        'pashumitra.clinic.resource',
        string='Room / Grooming Bay',
        tracking=True,
        index=True,
    )
    is_emergency = fields.Boolean(
        string='Emergency Priority',
        default=False,
        tracking=True,
        help='Flag urgent walk-ins for staff prioritization. Never overwrites confirmed appointments.',
    )
    state = fields.Selection(
        selection=[
            ('draft', 'Scheduled'),
            ('confirmed', 'Confirmed'),
            ('checked_in', 'Checked In'),
            ('in_progress', 'In Progress'),
            ('done', 'Completed'),
            ('cancelled', 'Cancelled'),
            ('no_show', 'No Show'),
        ],
        string='Status',
        required=True,
        default='draft',
        tracking=True,
        index=True,
    )
    enquiry_id = fields.Many2one('pashumitra.enquiry', string='Source Enquiry', readonly=True, copy=False)
    consultation_ids = fields.One2many('pashumitra.consultation', 'appointment_id', string='Consultations')
    sale_order_id = fields.Many2one('sale.order', string='Sales Order', readonly=True, copy=False)
    invoice_id = fields.Many2one('account.move', string='Invoice', readonly=True, copy=False)
    membership_id = fields.Many2one(
        'pashumitra.wellness.membership',
        string='Applied Wellness Plan',
        readonly=True,
        copy=False,
    )
    reminder_sent = fields.Boolean(string='1-Day Reminder Sent', default=False, copy=False, readonly=True)
    notes = fields.Text(string='Notes / Reason for Visit')
    color = fields.Integer(compute='_compute_color')

    _appt_name_uniq = models.Constraint(
        'UNIQUE(name)',
        'Appointment reference must be unique!',
    )

    @api.depends('service_type')
    def _compute_duration_minutes(self):
        for rec in self:
            rec.duration_minutes = SERVICE_DURATIONS_MINUTES.get(rec.service_type, 20)

    @api.depends('start_datetime', 'service_type')
    def _compute_end_datetime(self):
        for rec in self:
            if rec.start_datetime:
                mins = SERVICE_DURATIONS_MINUTES.get(rec.service_type, 20)
                rec.end_datetime = rec.start_datetime + timedelta(minutes=mins)
            else:
                rec.end_datetime = False

    def _compute_color(self):
        palette = {
            'draft': 0,
            'confirmed': 4,
            'checked_in': 2,
            'in_progress': 3,
            'done': 10,
            'cancelled': 1,
            'no_show': 9,
        }
        for rec in self:
            rec.color = 1 if rec.is_emergency and rec.state in ACTIVE_APPOINTMENT_STATES else palette.get(rec.state, 0)

    @api.onchange('pet_id')
    def _onchange_pet_id(self):
        if self.pet_id:
            self.owner_id = self.pet_id.owner_id

    @api.onchange('service_type')
    def _onchange_service_type(self):
        if self.service_type == 'grooming':
            self.veterinarian_id = False
            if self.resource_id and self.resource_id.resource_type != 'grooming_bay':
                self.resource_id = False
        else:
            self.groomer_id = False
            if self.resource_id and self.resource_id.resource_type != 'consultation_room':
                self.resource_id = False

    # ------------------------------------------------------------------
    # Timezone & Concurrency Helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _utc_to_ist(dt):
        if not dt:
            return None
        return pytz.UTC.localize(dt).astimezone(CLINIC_TZ)

    def _acquire_schedule_locks(self):
        """Acquire deterministic PostgreSQL transaction-scoped advisory locks
        to prevent race-condition double bookings on staff/rooms."""
        keys = set()
        for rec in self:
            if rec.veterinarian_id:
                keys.add(100000 + rec.veterinarian_id.id)
            if rec.groomer_id:
                keys.add(200000 + rec.groomer_id.id)
            if rec.resource_id:
                keys.add(300000 + rec.resource_id.id)
        for key in sorted(keys):
            self.env.cr.execute('SELECT pg_advisory_xact_lock(%s)', (key,))

    # ------------------------------------------------------------------
    # Server-Side Validations
    # ------------------------------------------------------------------
    @api.constrains('pet_id', 'owner_id')
    def _check_pet_owner_consistency(self):
        for rec in self:
            if rec.pet_id and rec.owner_id and rec.pet_id.owner_id != rec.owner_id:
                raise ValidationError(_(
                    'Selected Pet "%s" belongs to "%s", not "%s".',
                    rec.pet_id.name, rec.pet_id.owner_id.name, rec.owner_id.name,
                ))

    @api.constrains('start_datetime', 'end_datetime', 'service_type')
    def _check_timing_and_clinic_hours(self):
        for rec in self:
            if rec.state == 'cancelled':
                continue
            if not rec.start_datetime or not rec.end_datetime:
                raise ValidationError(_('Both Start and End date/time are required.'))
            if rec.end_datetime <= rec.start_datetime:
                raise ValidationError(_('End date/time must be after Start date/time.'))

            expected_mins = SERVICE_DURATIONS_MINUTES.get(rec.service_type, 20)
            actual_mins = round((rec.end_datetime - rec.start_datetime).total_seconds() / 60.0)
            if actual_mins != expected_mins:
                raise ValidationError(_(
                    'Duration for "%s" must be exactly %s minutes (got %s minutes).',
                    dict(self._fields['service_type'].selection).get(rec.service_type),
                    expected_mins,
                    actual_mins,
                ))

            start_ist = self._utc_to_ist(rec.start_datetime)
            end_ist = self._utc_to_ist(rec.end_datetime)
            if start_ist.date() != end_ist.date():
                raise ValidationError(_('Appointment cannot span across midnight (Asia/Kolkata).'))

            open_dt = start_ist.replace(hour=CLINIC_OPEN_HOUR, minute=0, second=0, microsecond=0)
            close_dt = start_ist.replace(hour=CLINIC_CLOSE_HOUR, minute=0, second=0, microsecond=0)
            if start_ist < open_dt or end_ist > close_dt:
                raise ValidationError(_(
                    'Appointments must be within clinic operating hours (9:00 AM to 8:00 PM IST). '
                    'Requested slot: %s – %s IST.',
                    start_ist.strftime('%H:%M'),
                    end_ist.strftime('%H:%M'),
                ))

    @api.constrains('service_type', 'veterinarian_id', 'groomer_id', 'resource_id', 'pet_id')
    def _check_role_resource_and_temperament(self):
        for rec in self:
            if rec.service_type == 'grooming':
                if rec.veterinarian_id:
                    raise ValidationError(_('Do not assign a Veterinarian to a Grooming appointment.'))
                if rec.groomer_id and rec.groomer_id.role != 'groomer':
                    raise ValidationError(_('Staff "%s" is not a Groomer.', rec.groomer_id.name))
                if rec.resource_id and rec.resource_id.resource_type != 'grooming_bay':
                    raise ValidationError(_('Grooming appointments must use a Grooming Bay, not a Consultation Room.'))
                if rec.groomer_id and rec.pet_id.temperament in ('anxious', 'reactive') and not rec.groomer_id.is_senior_groomer:
                    raise ValidationError(_(
                        'Pet "%s" is marked as %s. Grooming appointments for anxious or reactive pets '
                        'must be assigned to a certified Senior Groomer.',
                        rec.pet_id.name,
                        rec.pet_id.temperament,
                    ))
            else:
                if rec.groomer_id:
                    raise ValidationError(_('Do not assign a Groomer to a Veterinary/Vaccination appointment.'))
                if rec.veterinarian_id and rec.veterinarian_id.role != 'veterinarian':
                    raise ValidationError(_('Staff "%s" is not a Veterinarian.', rec.veterinarian_id.name))
                if rec.resource_id and rec.resource_id.resource_type != 'consultation_room':
                    raise ValidationError(_('Veterinary/Vaccination appointments must use a Consultation Room, not a Grooming Bay.'))

    @api.constrains(
        'start_datetime', 'end_datetime', 'veterinarian_id',
        'groomer_id', 'resource_id', 'pet_id', 'service_type', 'state',
    )
    def _check_schedule_conflicts(self):
        Unavail = self.env['pashumitra.staff.unavailability']
        # Lock staff/resource keys deterministically before overlap searches
        self._acquire_schedule_locks()

        for rec in self:
            if rec.state not in ACTIVE_APPOINTMENT_STATES:
                continue
            if not rec.start_datetime or not rec.end_datetime:
                continue

            overlap_base = [
                ('id', '!=', rec.id),
                ('state', 'in', ACTIVE_APPOINTMENT_STATES),
                ('start_datetime', '<', rec.end_datetime),
                ('end_datetime', '>', rec.start_datetime),
            ]

            # 1. Duplicate appointment for the same pet & overlapping slot
            pet_dup = self.search(overlap_base + [('pet_id', '=', rec.pet_id.id)], limit=1)
            if pet_dup:
                raise ValidationError(_(
                    'Pet "%s" already has an overlapping appointment (%s).',
                    rec.pet_id.name, pet_dup.name,
                ))

            # 2. Veterinarian overlap & unavailability
            if rec.veterinarian_id:
                vet_conflict = self.search(
                    overlap_base + [('veterinarian_id', '=', rec.veterinarian_id.id)], limit=1
                )
                if vet_conflict:
                    raise ValidationError(_(
                        'Veterinarian "%s" is already booked during this slot (%s).',
                        rec.veterinarian_id.name, vet_conflict.name,
                    ))
                vet_unavail = Unavail.search([
                    ('staff_id', '=', rec.veterinarian_id.id),
                    ('start_datetime', '<', rec.end_datetime),
                    ('end_datetime', '>', rec.start_datetime),
                ], limit=1)
                if vet_unavail:
                    raise ValidationError(_(
                        'Veterinarian "%s" is unavailable during this time (%s).',
                        rec.veterinarian_id.name,
                        dict(vet_unavail._fields['reason_type'].selection).get(vet_unavail.reason_type),
                    ))

            # 3. Groomer overlap & unavailability
            if rec.groomer_id:
                gr_conflict = self.search(
                    overlap_base + [('groomer_id', '=', rec.groomer_id.id)], limit=1
                )
                if gr_conflict:
                    raise ValidationError(_(
                        'Groomer "%s" is already booked during this slot (%s).',
                        rec.groomer_id.name, gr_conflict.name,
                    ))
                gr_unavail = Unavail.search([
                    ('staff_id', '=', rec.groomer_id.id),
                    ('start_datetime', '<', rec.end_datetime),
                    ('end_datetime', '>', rec.start_datetime),
                ], limit=1)
                if gr_unavail:
                    raise ValidationError(_(
                        'Groomer "%s" is unavailable during this time (%s).',
                        rec.groomer_id.name,
                        dict(gr_unavail._fields['reason_type'].selection).get(gr_unavail.reason_type),
                    ))

            # 4. Physical room / grooming bay overlap
            if rec.resource_id:
                res_conflict = self.search(
                    overlap_base + [('resource_id', '=', rec.resource_id.id)], limit=1
                )
                if res_conflict:
                    raise ValidationError(_(
                        'Resource "%s" is already reserved during this slot (%s).',
                        rec.resource_id.name, res_conflict.name,
                    ))

    # ------------------------------------------------------------------
    # CRUD Overrides
    # ------------------------------------------------------------------
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('pashumitra.appointment') or _('New')
            if vals.get('pet_id') and not vals.get('owner_id'):
                pet = self.env['pashumitra.pet'].browse(vals['pet_id'])
                vals['owner_id'] = pet.owner_id.id
            if vals.get('start_datetime') and not vals.get('end_datetime'):
                stype = vals.get('service_type', 'vet_consultation')
                start_dt = fields.Datetime.to_datetime(vals['start_datetime'])
                vals['end_datetime'] = start_dt + timedelta(minutes=SERVICE_DURATIONS_MINUTES.get(stype, 20))
        return super().create(vals_list)

    def write(self, vals):
        if 'start_datetime' in vals and 'end_datetime' not in vals:
            for rec in self:
                stype = vals.get('service_type', rec.service_type)
                start_dt = fields.Datetime.to_datetime(vals['start_datetime'])
                rec_vals = dict(vals, end_datetime=start_dt + timedelta(minutes=SERVICE_DURATIONS_MINUTES.get(stype, 20)), reminder_sent=False)
                super(PashumitraAppointment, rec).write(rec_vals)
            return True
        if 'start_datetime' in vals:
            vals = dict(vals, reminder_sent=False)
        return super().write(vals)

    # ------------------------------------------------------------------
    # Workflow Methods
    # ------------------------------------------------------------------
    def _ensure_required_assignments(self):
        for rec in self:
            if rec.service_type == 'grooming':
                if not rec.groomer_id:
                    raise UserError(_('Please assign a Groomer before confirming appointment "%s".', rec.name))
                if not rec.resource_id:
                    raise UserError(_('Please assign a Grooming Bay before confirming appointment "%s".', rec.name))
            else:
                if not rec.veterinarian_id:
                    raise UserError(_('Please assign a Veterinarian before confirming appointment "%s".', rec.name))
                if not rec.resource_id:
                    raise UserError(_('Please assign a Consultation Room before confirming appointment "%s".', rec.name))

    def action_confirm(self):
        for rec in self:
            if rec.state != 'draft':
                raise UserError(_('Only Scheduled appointments can be confirmed.'))
            rec._ensure_required_assignments()
            rec.state = 'confirmed'

    def action_check_in(self):
        for rec in self:
            if rec.state != 'confirmed':
                raise UserError(_('Only Confirmed appointments can be checked in.'))
            rec.state = 'checked_in'

    def action_start(self):
        for rec in self:
            if rec.state not in ('confirmed', 'checked_in'):
                raise UserError(_('Appointment must be Confirmed or Checked In before starting.'))
            rec.state = 'in_progress'

    def action_done(self):
        for rec in self:
            if rec.state not in ('checked_in', 'in_progress', 'confirmed'):
                raise UserError(_('Cannot complete an appointment in state "%s".', rec.state))
            rec.state = 'done'

    def action_cancel(self):
        for rec in self:
            if rec.state == 'done':
                raise UserError(_('Completed appointments cannot be cancelled.'))
            rec.state = 'cancelled'

    def action_no_show(self):
        for rec in self:
            if rec.state not in ('confirmed', 'draft'):
                raise UserError(_('Only Scheduled or Confirmed appointments can be marked No Show.'))
            rec.state = 'no_show'

    def action_reset_draft(self):
        for rec in self:
            if rec.state not in ('cancelled', 'no_show'):
                raise UserError(_('Only Cancelled or No Show appointments can be reset to Scheduled.'))
            rec.state = 'draft'

    def action_open_reschedule_wizard(self):
        self.ensure_one()
        if self.state in ('done', 'cancelled'):
            raise UserError(_('Completed or Cancelled appointments cannot be rescheduled.'))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Reschedule Appointment'),
            'res_model': 'pashumitra.appointment.reschedule.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_appointment_id': self.id,
                'default_new_start_datetime': self.start_datetime,
                'default_veterinarian_id': self.veterinarian_id.id,
                'default_groomer_id': self.groomer_id.id,
                'default_resource_id': self.resource_id.id,
            },
        }

    def action_create_consultation(self):
        self.ensure_one()
        if self.service_type == 'grooming':
            raise UserError(_('Veterinary consultations cannot be created from a grooming appointment.'))
        existing = self.env['pashumitra.consultation'].search([('appointment_id', '=', self.id)], limit=1)
        if existing:
            return {
                'type': 'ir.actions.act_window',
                'name': _('Consultation'),
                'res_model': 'pashumitra.consultation',
                'res_id': existing.id,
                'view_mode': 'form',
                'target': 'current',
            }
        if not self.veterinarian_id:
            raise UserError(_('Please assign a Veterinarian first.'))
        consultation = self.env['pashumitra.consultation'].create({
            'appointment_id': self.id,
            'pet_id': self.pet_id.id,
            'veterinarian_id': self.veterinarian_id.id,
            'weight_kg': self.pet_id.current_weight or 0.0,
        })
        return {
            'type': 'ir.actions.act_window',
            'name': _('New Consultation'),
            'res_model': 'pashumitra.consultation',
            'res_id': consultation.id,
            'view_mode': 'form',
            'target': 'current',
        }

    def _get_eligible_wellness_membership(self):
        """Return an active wellness membership matching pet, owner, company, and appointment date."""
        self.ensure_one()
        appt_date = (
            self._utc_to_ist(self.start_datetime).date()
            if self.start_datetime else fields.Date.context_today(self)
        )
        return self.env['pashumitra.wellness.membership'].search([
            ('company_id', '=', self.company_id.id),
            ('owner_id', '=', self.owner_id.id),
            ('pet_id', '=', self.pet_id.id),
            ('state', '=', 'active'),
            ('start_date', '<=', appt_date),
            ('expiry_date', '>=', appt_date),
        ], limit=1)

    def _redeem_appointment_benefit_if_needed(self, membership):
        """Record checkup/consultation benefit consumption once per appointment (idempotent)."""
        self.ensure_one()
        if not membership or self.service_type != 'vet_consultation':
            return False
        ref = f'Appointment {self.name}'
        Usage = self.env['pashumitra.wellness.benefit.usage']
        existing = Usage.search([
            ('membership_id', '=', membership.id),
            ('reference', '=', ref),
        ], limit=1)
        if existing:
            return existing
        checkup_benefit = membership.package_id.benefit_ids.filtered(
            lambda b: b.benefit_type == 'checkup'
        )[:1]
        if not checkup_benefit:
            return False
        # For unlimited consultations or remaining limited check-ups, consume safely via model validation
        if checkup_benefit.is_unlimited:
            return membership.action_consume_benefit(checkup_benefit, quantity=1, reference=ref)
        used = sum(
            Usage.sudo().search([
                ('membership_id', '=', membership.id),
                ('benefit_id', '=', checkup_benefit.id),
            ]).mapped('quantity_used')
        )
        if used < checkup_benefit.quantity_included:
            return membership.action_consume_benefit(checkup_benefit, quantity=1, reference=ref)
        return False

    def action_create_sale_order(self):
        self.ensure_one()
        if self.sale_order_id:
            return {
                'type': 'ir.actions.act_window',
                'name': _('Sales Order'),
                'res_model': 'sale.order',
                'res_id': self.sale_order_id.id,
                'view_mode': 'form',
                'target': 'current',
            }
        product = self.service_id
        if not product:
            xml_id = (
                'pashumitra_petcare.product_full_grooming'
                if self.service_type == 'grooming'
                else 'pashumitra_petcare.product_vet_consultation'
            )
            product = self.env.ref(xml_id, raise_if_not_found=False)
        if not product:
            raise UserError(_('Please select a Service product on this appointment before creating a Sales Order.'))

        cat = 'grooming' if self.service_type == 'grooming' else 'medical'
        membership = self.membership_id or self._get_eligible_wellness_membership()
        price_unit = product.lst_price
        line_name = product.display_name
        redeemed = False
        if membership and self.service_type == 'vet_consultation':
            if membership.unlimited_consultations:
                price_unit = 0.0
                line_name = _('%s (Covered by %s)', product.display_name, membership.name)
                redeemed = self._redeem_appointment_benefit_if_needed(membership)
            else:
                redeemed = self._redeem_appointment_benefit_if_needed(membership)
                if redeemed:
                    price_unit = 0.0
                    line_name = _('%s (Package Benefit – %s)', product.display_name, membership.name)

        order = self.env['sale.order'].create({
            'partner_id': self.owner_id.id,
            'pashumitra_pet_id': self.pet_id.id,
            'pashumitra_appointment_id': self.id,
            'pashumitra_membership_id': membership.id if membership else False,
            'origin': self.name,
            'order_line': [(0, 0, {
                'product_id': product.id,
                'name': line_name,
                'product_uom_qty': 1.0,
                'price_unit': price_unit,
                'pashumitra_category': cat,
            })],
        })
        order.action_apply_wellness_discount()
        vals = {'sale_order_id': order.id}
        if membership and (redeemed or order.pashumitra_membership_id):
            vals['membership_id'] = membership.id
        elif membership and self.service_type == 'vet_consultation' and membership.unlimited_consultations:
            vals['membership_id'] = membership.id
        self.write(vals)
        return {
            'type': 'ir.actions.act_window',
            'name': _('Sales Order'),
            'res_model': 'sale.order',
            'res_id': order.id,
            'view_mode': 'form',
            'target': 'current',
        }

    # ------------------------------------------------------------------
    # Availability Helper (used by Portal & Booking checks)
    # ------------------------------------------------------------------
    @api.model
    def get_available_slots(self, target_date, service_type='vet_consultation', pet_id=None):
        """Compute available time slots for a given date (YYYY-MM-DD) in IST."""
        if isinstance(target_date, str):
            target_date = fields.Date.from_string(target_date)
        duration = SERVICE_DURATIONS_MINUTES.get(service_type, 20)
        needs_senior = False
        if pet_id:
            # Verify caller's read access to the requested pet before reading temperament (prevents IDOR)
            pet = self.env['pashumitra.pet'].browse(int(pet_id))
            pet.check_access('read')
            if not pet.exists():
                return []
            needs_senior = pet.temperament in ('anxious', 'reactive')

        if service_type == 'grooming':
            staff_domain = [('role', '=', 'groomer'), ('active', '=', True)]
            if needs_senior:
                staff_domain.append(('is_senior_groomer', '=', True))
            staff_recs = self.env['pashumitra.staff'].sudo().search(staff_domain)
            res_recs = self.env['pashumitra.clinic.resource'].sudo().search([
                ('resource_type', '=', 'grooming_bay'), ('active', '=', True)
            ])
        else:
            staff_recs = self.env['pashumitra.staff'].sudo().search([
                ('role', '=', 'veterinarian'), ('active', '=', True)
            ])
            res_recs = self.env['pashumitra.clinic.resource'].sudo().search([
                ('resource_type', '=', 'consultation_room'), ('active', '=', True)
            ])

        if not staff_recs or not res_recs:
            return []

        day_start_ist = CLINIC_TZ.localize(datetime.combine(target_date, time(CLINIC_OPEN_HOUR, 0)))
        day_end_ist = CLINIC_TZ.localize(datetime.combine(target_date, time(CLINIC_CLOSE_HOUR, 0)))
        day_start_utc = day_start_ist.astimezone(pytz.UTC).replace(tzinfo=None)
        day_end_utc = day_end_ist.astimezone(pytz.UTC).replace(tzinfo=None)

        existing = self.sudo().search([
            ('state', 'in', ACTIVE_APPOINTMENT_STATES),
            ('start_datetime', '<', day_end_utc),
            ('end_datetime', '>', day_start_utc),
        ])
        unavails = self.env['pashumitra.staff.unavailability'].sudo().search([
            ('staff_id', 'in', staff_recs.ids),
            ('start_datetime', '<', day_end_utc),
            ('end_datetime', '>', day_start_utc),
        ])

        slots = []
        cursor_ist = day_start_ist
        now_utc = fields.Datetime.now()
        while cursor_ist + timedelta(minutes=duration) <= day_end_ist:
            slot_end_ist = cursor_ist + timedelta(minutes=duration)
            s_utc = cursor_ist.astimezone(pytz.UTC).replace(tzinfo=None)
            e_utc = slot_end_ist.astimezone(pytz.UTC).replace(tzinfo=None)

            if s_utc > now_utc:
                # Find any free staff & free resource
                busy_staff = set()
                busy_res = set()
                for ap in existing:
                    if ap.start_datetime < e_utc and ap.end_datetime > s_utc:
                        if ap.veterinarian_id:
                            busy_staff.add(ap.veterinarian_id.id)
                        if ap.groomer_id:
                            busy_staff.add(ap.groomer_id.id)
                        if ap.resource_id:
                            busy_res.add(ap.resource_id.id)
                for un in unavails:
                    if un.start_datetime < e_utc and un.end_datetime > s_utc:
                        busy_staff.add(un.staff_id.id)

                free_staff = [s for s in staff_recs if s.id not in busy_staff]
                free_res = [r for r in res_recs if r.id not in busy_res]
                if free_staff and free_res:
                    slots.append({
                        'start_utc': fields.Datetime.to_string(s_utc),
                        'end_utc': fields.Datetime.to_string(e_utc),
                        'label': f"{cursor_ist.strftime('%I:%M %p')} – {slot_end_ist.strftime('%I:%M %p')} IST",
                        'staff_id': free_staff[0].id,
                        'staff_name': free_staff[0].name,
                        'resource_id': free_res[0].id,
                        'resource_name': free_res[0].name,
                    })
            cursor_ist = slot_end_ist
        return slots

    # ------------------------------------------------------------------
    # Idempotent Scheduled Reminder (1 Day Before)
    # ------------------------------------------------------------------
    @api.model
    def _cron_send_appointment_reminders(self):
        now = fields.Datetime.now()
        window_start = now + timedelta(hours=20)
        window_end = now + timedelta(hours=28)
        candidates = self.search([
            ('state', '=', 'confirmed'),
            ('reminder_sent', '=', False),
            ('start_datetime', '>=', window_start),
            ('start_datetime', '<=', window_end),
        ])
        template = self.env.ref('pashumitra_petcare.mail_template_appointment_reminder', raise_if_not_found=False)
        for appt in candidates:
            if template and appt.owner_id.email:
                template.send_mail(appt.id, force_send=False)
            appt.message_post(
                body=_(
                    'Appointment reminder scheduled for %s (%s) on %s.',
                    appt.pet_id.name,
                    appt.service_type,
                    self._utc_to_ist(appt.start_datetime).strftime('%d %b %Y, %I:%M %p IST'),
                ),
                subtype_xmlid='mail.mt_note',
            )
            appt.reminder_sent = True
