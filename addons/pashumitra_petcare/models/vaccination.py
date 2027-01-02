# -*- coding: utf-8 -*-
from datetime import timedelta
from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class PashumitraVaccination(models.Model):
    _name = 'pashumitra.vaccination'
    _description = 'Pet Vaccination Record'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'next_due_date asc, id desc'

    name = fields.Char(
        string='Vaccination Ref',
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
    owner_id = fields.Many2one(related='pet_id.owner_id', string='Pet Parent', store=True, readonly=True)
    vaccine_product_id = fields.Many2one(
        'product.product',
        string='Vaccine',
        required=True,
        tracking=True,
    )
    dose_label = fields.Char(string='Dose / Protocol Label', help='e.g. Core Dose 1, Annual Booster')
    veterinarian_id = fields.Many2one(
        'pashumitra.staff',
        string='Administering Veterinarian',
        domain="[('role', '=', 'veterinarian'), ('active', '=', True)]",
        tracking=True,
    )
    lot_id = fields.Many2one(
        'stock.lot',
        string='Vaccine Batch / Lot',
        domain="[('product_id', '=', vaccine_product_id)]",
        tracking=True,
    )
    lot_expiration_date = fields.Datetime(
        related='lot_id.expiration_date',
        string='Batch Expiry Date',
        readonly=True,
    )
    administered_date = fields.Date(string='Date Administered', tracking=True)
    next_due_date = fields.Date(string='Next Due Date', tracking=True, index=True)
    certificate_attachment_id = fields.Many2one(
        'ir.attachment',
        string='Vaccination Certificate',
    )
    certificate_file = fields.Binary(string='Upload Certificate')
    certificate_filename = fields.Char(string='Certificate Filename')
    state = fields.Selection(
        selection=[
            ('scheduled', 'Scheduled'),
            ('administered', 'Administered'),
            ('overdue', 'Overdue'),
            ('cancelled', 'Cancelled'),
        ],
        string='Status',
        required=True,
        default='scheduled',
        tracking=True,
        index=True,
    )
    due_reminder_sent = fields.Boolean(string='Upcoming Reminder Sent', default=False, readonly=True, copy=False)
    overdue_reminder_sent = fields.Boolean(string='Overdue Alert Sent', default=False, readonly=True, copy=False)
    notes = fields.Text(string='Notes')

    _vax_name_uniq = models.Constraint(
        'UNIQUE(name)',
        'Vaccination reference must be unique!',
    )

    @api.constrains('administered_date', 'next_due_date')
    def _check_dates(self):
        for rec in self:
            if rec.administered_date and rec.next_due_date and rec.next_due_date < rec.administered_date:
                raise ValidationError(_('Next Due Date cannot be earlier than the Date Administered.'))

    @api.constrains('lot_id', 'state', 'administered_date')
    def _check_lot_not_expired(self):
        for rec in self:
            if rec.lot_id and rec.lot_id.product_id != rec.vaccine_product_id:
                raise ValidationError(_('Selected lot "%s" does not match vaccine "%s".', rec.lot_id.name, rec.vaccine_product_id.display_name))
            if rec.lot_id and rec.lot_id.expiration_date and rec.state in ('scheduled', 'administered'):
                exp_date = fields.Date.to_date(rec.lot_id.expiration_date)
                check_date = rec.administered_date or fields.Date.context_today(rec)
                if exp_date < check_date:
                    raise ValidationError(_(
                        'Cannot use expired vaccine batch "%s" (expired on %s).',
                        rec.lot_id.name, exp_date,
                    ))

    @api.constrains('veterinarian_id')
    def _check_vet_role(self):
        for rec in self:
            if rec.veterinarian_id and rec.veterinarian_id.role != 'veterinarian':
                raise ValidationError(_('Only a Veterinarian may administer vaccinations.'))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('pashumitra.vaccination') or _('New')
        return super().create(vals_list)

    def write(self, vals):
        if 'next_due_date' in vals:
            vals = dict(vals, due_reminder_sent=False, overdue_reminder_sent=False)
        return super().write(vals)

    def action_mark_administered(self):
        today = fields.Date.context_today(self)
        for rec in self:
            if not rec.veterinarian_id:
                raise UserError(_('Assign the administering Veterinarian before marking "%s" administered.', rec.name))
            rec.write({
                'administered_date': rec.administered_date or today,
                'state': 'administered',
            })

    def action_cancel(self):
        for rec in self:
            rec.state = 'cancelled'

    # ------------------------------------------------------------------
    # Idempotent Cron Alerts (Upcoming & Overdue Vaccinations)
    # ------------------------------------------------------------------
    @api.model
    def _cron_check_vaccination_due_dates(self):
        today = fields.Date.context_today(self)
        upcoming_cutoff = today + timedelta(days=7)
        template = self.env.ref('pashumitra_petcare.mail_template_vaccination_reminder', raise_if_not_found=False)

        # Upcoming vaccinations (within next 7 days)
        upcoming = self.search([
            ('state', 'in', ('scheduled', 'administered')),
            ('next_due_date', '>=', today),
            ('next_due_date', '<=', upcoming_cutoff),
            ('due_reminder_sent', '=', False),
        ])
        for vax in upcoming:
            if template and vax.owner_id.email:
                template.send_mail(vax.id, force_send=False)
            vax.message_post(
                body=_(
                    'Upcoming vaccination reminder: %s for %s is due on %s.',
                    vax.vaccine_product_id.display_name, vax.pet_id.name, vax.next_due_date,
                ),
                subtype_xmlid='mail.mt_note',
            )
            vax.due_reminder_sent = True

        # Overdue vaccinations
        overdue = self.search([
            ('state', 'in', ('scheduled', 'administered', 'overdue')),
            ('next_due_date', '<', today),
            ('overdue_reminder_sent', '=', False),
        ])
        for vax in overdue:
            if vax.state == 'scheduled':
                vax.state = 'overdue'
            if template and vax.owner_id.email:
                template.send_mail(vax.id, force_send=False)
            vax.message_post(
                body=_(
                    'OVERDUE vaccination alert: %s for %s was due on %s.',
                    vax.vaccine_product_id.display_name, vax.pet_id.name, vax.next_due_date,
                ),
                subtype_xmlid='mail.mt_note',
            )
            vax.overdue_reminder_sent = True
