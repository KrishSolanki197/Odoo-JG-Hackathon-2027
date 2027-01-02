# -*- coding: utf-8 -*-
from datetime import datetime, time, timedelta
import pytz
from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError
from odoo.tools import float_compare

CLINIC_TZ = pytz.timezone('Asia/Kolkata')
ACTIVE_BOARDING_STATES = ('draft', 'confirmed', 'checked_in')


class PashumitraBoarding(models.Model):
    _name = 'pashumitra.boarding'
    _description = 'Pet Boarding Reservation'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'check_in_date desc, id desc'

    name = fields.Char(
        string='Boarding Reference',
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
    currency_id = fields.Many2one(
        related='company_id.currency_id',
        string='Currency',
        readonly=True,
    )
    pet_id = fields.Many2one(
        'pashumitra.pet',
        string='Pet',
        required=True,
        ondelete='restrict',
        tracking=True,
        index=True,
    )
    pet_species = fields.Selection(related='pet_id.species', string='Pet Species', readonly=True)
    owner_id = fields.Many2one(
        'res.partner',
        string='Pet Parent',
        required=True,
        ondelete='restrict',
        tracking=True,
        index=True,
    )
    kennel_id = fields.Many2one(
        'pashumitra.kennel',
        string='Kennel',
        required=True,
        ondelete='restrict',
        tracking=True,
        index=True,
    )
    kennel_species = fields.Selection(related='kennel_id.species_type', string='Kennel Type', readonly=True)

    check_in_date = fields.Date(string='Check-in Date', required=True, tracking=True, index=True)
    check_out_date = fields.Date(string='Check-out Date', required=True, tracking=True, index=True)
    nights = fields.Integer(string='Number of Nights', compute='_compute_amounts', store=True)
    rate_per_night = fields.Monetary(
        string='Rate per Night',
        currency_field='currency_id',
        required=True,
        default=lambda self: self._default_rate_per_night(),
        tracking=True,
    )
    total_amount = fields.Monetary(
        string='Total Boarding Charge',
        currency_field='currency_id',
        compute='_compute_amounts',
        store=True,
    )
    advance_required = fields.Monetary(
        string='50% Advance Required',
        currency_field='currency_id',
        compute='_compute_amounts',
        store=True,
    )
    advance_received = fields.Monetary(
        string='Advance / Payments Received',
        currency_field='currency_id',
        compute='_compute_payment_totals',
        store=True,
        help='Computed strictly from reconciled/paid Odoo invoices linked to this boarding stay.',
    )
    outstanding_balance = fields.Monetary(
        string='Outstanding Balance',
        currency_field='currency_id',
        compute='_compute_payment_totals',
        store=True,
    )

    special_diet = fields.Text(string='Special Diet / Feeding Instructions')
    medication_instructions = fields.Text(
        string='Medication Instructions (Vet-Prescribed)',
        help='Enter exact veterinary instructions. Caretakers log actual administration per task; this note alone is not proof of dosing.',
    )
    special_notes = fields.Text(string='Care Notes & Emergency Info')
    enquiry_id = fields.Many2one('pashumitra.enquiry', string='Source Enquiry', readonly=True, copy=False)

    care_task_ids = fields.One2many(
        'pashumitra.boarding.care.task',
        'boarding_id',
        string='Daily Care Checklist',
    )
    care_task_count = fields.Integer(compute='_compute_care_task_count')
    completed_task_count = fields.Integer(compute='_compute_care_task_count')

    invoice_ids = fields.One2many('account.move', 'pashumitra_boarding_id', string='Linked Invoices')
    invoice_count = fields.Integer(compute='_compute_invoice_count')
    advance_invoice_id = fields.Many2one('account.move', string='Advance Invoice', readonly=True, copy=False)
    final_invoice_id = fields.Many2one('account.move', string='Final Checkout Invoice', readonly=True, copy=False)

    state = fields.Selection(
        selection=[
            ('draft', 'Draft'),
            ('confirmed', 'Confirmed'),
            ('checked_in', 'Checked In'),
            ('checked_out', 'Checked Out'),
            ('cancelled', 'Cancelled'),
        ],
        string='Status',
        required=True,
        default='draft',
        tracking=True,
        index=True,
    )

    _boarding_name_uniq = models.Constraint(
        'UNIQUE(name)',
        'Boarding reference must be unique!',
    )
    _check_rate_nonneg = models.Constraint(
        'CHECK(rate_per_night >= 0)',
        'Rate per night cannot be negative.',
    )

    @api.model
    def _default_rate_per_night(self):
        product = self.env.ref('pashumitra_petcare.product_pet_boarding', raise_if_not_found=False)
        return product.lst_price if product else 900.0

    @api.depends('check_in_date', 'check_out_date', 'rate_per_night')
    def _compute_amounts(self):
        for rec in self:
            if rec.check_in_date and rec.check_out_date and rec.check_out_date > rec.check_in_date:
                nights = (rec.check_out_date - rec.check_in_date).days
            else:
                nights = 0
            rec.nights = nights
            rec.total_amount = nights * (rec.rate_per_night or 0.0)
            rec.advance_required = round(rec.total_amount * 0.5, 2)

    def _compute_tax_included(self, untaxed_amount):
        """Compute tax-included amount using Odoo's native tax engine on the boarding product."""
        self.ensure_one()
        if not untaxed_amount:
            return 0.0
        product = self.env.ref('pashumitra_petcare.product_pet_boarding', raise_if_not_found=False)
        if not product or not product.taxes_id:
            return round(untaxed_amount, 2)
        taxes = product.taxes_id.filtered(lambda t: t.company_id == self.company_id)
        if not taxes:
            return round(untaxed_amount, 2)
        res = taxes.compute_all(
            untaxed_amount,
            currency=self.currency_id,
            quantity=1.0,
            product=product,
            partner=self.owner_id,
        )
        return res['total_included']

    @api.depends(
        'total_amount',
        'owner_id',
        'company_id',
        'invoice_ids.state',
        'invoice_ids.payment_state',
        'invoice_ids.amount_total',
        'invoice_ids.amount_residual',
        'invoice_ids.amount_untaxed',
        'invoice_ids.move_type',
    )
    def _compute_payment_totals(self):
        for rec in self:
            posted_invs = rec.invoice_ids.filtered(
                lambda m: m.state == 'posted' and m.move_type == 'out_invoice'
            )
            posted_refunds = rec.invoice_ids.filtered(
                lambda m: m.state == 'posted' and m.move_type == 'out_refund'
            )
            # Treat 'paid' and 'in_payment' invoices as received per Odoo accounting state
            paid_inv = sum(
                m.amount_total if m.payment_state in ('paid', 'in_payment')
                else (m.amount_total - m.amount_residual)
                for m in posted_invs
            )
            paid_ref = sum(
                m.amount_total if m.payment_state in ('paid', 'in_payment')
                else (m.amount_total - m.amount_residual)
                for m in posted_refunds
            )
            received = max(0.0, paid_inv - paid_ref)
            invoiced_total = sum(m.amount_total for m in posted_invs) - sum(m.amount_total for m in posted_refunds)
            invoiced_untaxed = sum(m.amount_untaxed for m in posted_invs) - sum(m.amount_untaxed for m in posted_refunds)
            unbilled_untaxed = max(0.0, round((rec.total_amount or 0.0) - invoiced_untaxed, 2))
            expected_total = invoiced_total + rec._compute_tax_included(unbilled_untaxed)
            rec.advance_received = received
            rec.outstanding_balance = max(0.0, round(expected_total - received, 2))

    def _compute_care_task_count(self):
        for rec in self:
            rec.care_task_count = len(rec.care_task_ids)
            rec.completed_task_count = len(rec.care_task_ids.filtered(lambda t: t.is_completed))

    def _compute_invoice_count(self):
        for rec in self:
            rec.invoice_count = len(rec.invoice_ids)

    @api.onchange('pet_id')
    def _onchange_pet_id(self):
        if self.pet_id:
            self.owner_id = self.pet_id.owner_id
            if not self.special_diet and self.pet_id.dietary_preferences:
                self.special_diet = self.pet_id.dietary_preferences
            if self.kennel_id and self.pet_id.species in ('dog', 'cat') and self.kennel_id.species_type != self.pet_id.species:
                self.kennel_id = False

    # ------------------------------------------------------------------
    # Server-Side Validations & Concurrency Protection
    # ------------------------------------------------------------------
    def _acquire_kennel_locks(self):
        for kennel_id in sorted({r.kennel_id.id for r in self if r.kennel_id}):
            self.env.cr.execute('SELECT pg_advisory_xact_lock(%s)', (400000 + kennel_id,))

    @api.constrains('pet_id', 'owner_id')
    def _check_pet_owner(self):
        for rec in self:
            if rec.pet_id and rec.owner_id and rec.pet_id.owner_id != rec.owner_id:
                raise ValidationError(_('Pet "%s" does not belong to owner "%s".', rec.pet_id.name, rec.owner_id.name))

    @api.constrains('check_in_date', 'check_out_date')
    def _check_dates(self):
        for rec in self:
            if rec.check_in_date and rec.check_out_date and rec.check_out_date <= rec.check_in_date:
                raise ValidationError(_('Check-out Date must be after Check-in Date (at least 1 night).'))

    @api.constrains('pet_id', 'kennel_id')
    def _check_species_kennel_match(self):
        for rec in self:
            if not rec.pet_id or not rec.kennel_id:
                continue
            if rec.pet_id.species not in ('dog', 'cat'):
                raise ValidationError(_(
                    'Only Dogs and Cats can be assigned to Dog/Cat boarding kennels. '
                    'Pet "%s" is species "%s".',
                    rec.pet_id.name, rec.pet_id.species,
                ))
            if rec.pet_id.species != rec.kennel_id.species_type:
                raise ValidationError(_(
                    'Species mismatch: Cannot place a %s ("%s") in %s kennel "%s". '
                    'Dog and cat kennels must remain strictly separate.',
                    rec.pet_id.species, rec.pet_id.name,
                    rec.kennel_id.species_type, rec.kennel_id.code,
                ))

    @api.constrains('kennel_id', 'check_in_date', 'check_out_date', 'state')
    def _check_kennel_overlap(self):
        self._acquire_kennel_locks()
        for rec in self:
            if rec.state not in ACTIVE_BOARDING_STATES:
                continue
            if not (rec.kennel_id and rec.check_in_date and rec.check_out_date):
                continue
            # Consecutive stays allowed: check_in_A < check_out_B AND check_out_A > check_in_B
            conflict = self.search([
                ('id', '!=', rec.id),
                ('kennel_id', '=', rec.kennel_id.id),
                ('state', 'in', ACTIVE_BOARDING_STATES),
                ('check_in_date', '<', rec.check_out_date),
                ('check_out_date', '>', rec.check_in_date),
            ], limit=1)
            if conflict:
                raise ValidationError(_(
                    'Kennel "%s" is already reserved from %s to %s (%s). Overbooking is not permitted.',
                    rec.kennel_id.code, conflict.check_in_date, conflict.check_out_date, conflict.name,
                ))

    # ------------------------------------------------------------------
    # CRUD & Workflows
    # ------------------------------------------------------------------
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('pashumitra.boarding') or _('New')
            if vals.get('pet_id') and not vals.get('owner_id'):
                vals['owner_id'] = self.env['pashumitra.pet'].browse(vals['pet_id']).owner_id.id
        records = super().create(vals_list)
        # Mark linked enquiry converted cleanly
        for rec in records:
            if rec.enquiry_id and not rec.enquiry_id.boarding_id:
                rec.enquiry_id.write({
                    'boarding_id': rec.id,
                    'stage': 'converted',
                })
        return records

    def action_confirm(self):
        for rec in self:
            if rec.state != 'draft':
                raise UserError(_('Only Draft reservations can be confirmed.'))
            rec.state = 'confirmed'
            if not rec.care_task_ids:
                rec.action_generate_care_tasks()

    def action_check_in(self):
        for rec in self:
            if rec.state != 'confirmed':
                raise UserError(_('Reservation "%s" must be Confirmed before check-in.', rec.name))
            rounding = rec.currency_id.rounding or 0.01
            if rec.advance_required > 0:
                if rec.advance_invoice_id and rec.advance_invoice_id.state == 'cancel':
                    raise UserError(_(
                        'Cannot check in "%s": the advance invoice %s was cancelled. '
                        'Create and collect a valid 50%% advance invoice first.',
                        rec.name, rec.advance_invoice_id.name,
                    ))
                if rec.advance_invoice_id and rec.advance_invoice_id.state != 'posted':
                    raise UserError(_(
                        'Cannot check in "%s": advance invoice %s is not posted/paid yet.',
                        rec.name, rec.advance_invoice_id.name or _('Draft'),
                    ))
                required_with_tax = (
                    rec.advance_invoice_id.amount_total
                    if rec.advance_invoice_id and rec.advance_invoice_id.state == 'posted'
                    else rec._compute_tax_included(rec.advance_required)
                )
                if float_compare(rec.advance_received, required_with_tax, precision_rounding=rounding) < 0:
                    raise UserError(_(
                        'Cannot check in "%(name)s": required 50%% advance of %(req).2f '
                        'has not been received yet (received: %(got).2f). '
                        'Please post and register payment on the advance invoice first.',
                        name=rec.name, req=required_with_tax, got=rec.advance_received,
                    ))
            rec.state = 'checked_in'
            if not rec.care_task_ids.filtered(lambda t: not t.is_cancelled):
                rec.action_generate_care_tasks()

    def action_cancel(self):
        for rec in self:
            if rec.state == 'checked_out':
                raise UserError(_('Checked-out stays cannot be cancelled.'))
            if rec.state == 'checked_in':
                raise UserError(_('Cannot cancel an active checked-in stay. Complete checkout instead.'))

            # Never silently cancel or delete posted accounting records.
            posted_invs = rec.invoice_ids.filtered(
                lambda m: m.state == 'posted' and m.move_type == 'out_invoice'
            )
            posted_refs = rec.invoice_ids.filtered(
                lambda m: m.state == 'posted' and m.move_type == 'out_refund'
            )
            net_posted = sum(posted_invs.mapped('amount_total')) - sum(posted_refs.mapped('amount_total'))
            rounding = rec.currency_id.rounding or 0.01
            if posted_invs and float_compare(net_posted, 0.0, precision_rounding=rounding) > 0:
                inv_names = ', '.join(posted_invs.mapped('name'))
                raise UserError(_(
                    'Cannot cancel boarding "%(name)s" because posted invoice(s) exist (%(invs)s) '
                    'with net amount %(amt).2f. Issue and post a Credit Note first to reverse the accounting entry.',
                    name=rec.name, invs=inv_names, amt=net_posted,
                ))

            # Safely cancel linked draft invoices
            draft_invs = rec.invoice_ids.filtered(lambda m: m.state == 'draft')
            if draft_invs:
                draft_label = _('Draft')
                draft_names = ', '.join(draft_invs.mapped(lambda m: m.name or draft_label))
                draft_invs.button_cancel()
                rec.message_post(
                    body=_('Draft invoice(s) cancelled with boarding reservation: %s.', draft_names),
                    subtype_xmlid='mail.mt_note',
                )

            # Stop pending care tasks while keeping completed tasks for audit history
            pending_tasks = rec.care_task_ids.filtered(lambda t: not t.is_completed and not t.is_cancelled)
            if pending_tasks:
                pending_tasks.sudo().write({'is_cancelled': True})
                rec.message_post(
                    body=_('%s pending care task(s) cancelled with boarding reservation.', len(pending_tasks)),
                    subtype_xmlid='mail.mt_note',
                )

            rec.state = 'cancelled'

    def action_reset_draft(self):
        for rec in self:
            if rec.state != 'cancelled':
                raise UserError(_('Only Cancelled reservations can be reset to Draft.'))
            rec.state = 'draft'

    def action_generate_care_tasks(self):
        """Generate daily feeding (2x/day), walking, photo update, and medication checklist tasks."""
        Task = self.env['pashumitra.boarding.care.task']
        default_caretaker = self.env['pashumitra.staff'].search(
            [('role', '=', 'caretaker'), ('active', '=', True)], limit=1
        )
        for rec in self:
            if rec.state in ('cancelled', 'checked_out'):
                raise UserError(_('Cannot generate care tasks for a cancelled or checked-out reservation.'))
            if rec.nights <= 0:
                continue
            created = 0
            for day_idx in range(rec.nights):
                task_day = rec.check_in_date + timedelta(days=day_idx)
                plan = [
                    ('feeding', f"Morning Meal – {rec.pet_id.name}", time(9, 0), rec.special_diet or _('Regular meal')),
                    ('walk', f"Morning Walk – {rec.pet_id.name}", time(10, 30), _('Supervised walk & exercise')),
                    ('feeding', f"Evening Meal – {rec.pet_id.name}", time(18, 0), rec.special_diet or _('Regular meal')),
                    ('photo_update', f"Daily Photo Update – {rec.pet_id.name}", time(17, 0), _('Share daily photo update with pet parent')),
                ]
                if (rec.medication_instructions or '').strip():
                    plan.append((
                        'medication',
                        f"Prescribed Medication – {rec.pet_id.name}",
                        time(9, 30),
                        rec.medication_instructions.strip(),
                    ))
                for ttype, title, local_t, notes in plan:
                    due_ist = CLINIC_TZ.localize(datetime.combine(task_day, local_t))
                    due_utc = due_ist.astimezone(pytz.UTC).replace(tzinfo=None)
                    exists = Task.search_count([
                        ('boarding_id', '=', rec.id),
                        ('task_type', '=', ttype),
                        ('due_datetime', '=', due_utc),
                    ])
                    if not exists:
                        Task.create({
                            'boarding_id': rec.id,
                            'name': title,
                            'task_type': ttype,
                            'due_datetime': due_utc,
                            'caretaker_id': default_caretaker.id if default_caretaker else False,
                            'notes': notes,
                        })
                        created += 1
        return True

    def _get_boarding_product(self):
        product = self.env.ref('pashumitra_petcare.product_pet_boarding', raise_if_not_found=False)
        if not product:
            raise UserError(_('Pet Boarding service product is missing. Please configure it in Products.'))
        return product

    def action_create_advance_invoice(self):
        """Create standard Odoo invoice for the 50% boarding advance."""
        self.ensure_one()
        if self.state in ('cancelled', 'checked_out'):
            raise UserError(_('Cannot create an advance invoice for a cancelled or checked-out boarding reservation.'))
        if self.advance_invoice_id and self.advance_invoice_id.state != 'cancel':
            return {
                'type': 'ir.actions.act_window',
                'name': _('Advance Invoice'),
                'res_model': 'account.move',
                'res_id': self.advance_invoice_id.id,
                'view_mode': 'form',
                'target': 'current',
            }
        product = self._get_boarding_product()
        invoice = self.env['account.move'].create({
            'move_type': 'out_invoice',
            'partner_id': self.owner_id.id,
            'invoice_origin': self.name,
            'pashumitra_pet_id': self.pet_id.id,
            'pashumitra_boarding_id': self.id,
            'pashumitra_category': 'boarding',
            'invoice_line_ids': [(0, 0, {
                'product_id': product.id,
                'name': _('Boarding 50%% Advance – %s (%s, %s night(s))', self.pet_id.name, self.kennel_id.code, self.nights),
                'quantity': 1.0,
                'price_unit': self.advance_required,
                'tax_ids': [(6, 0, product.taxes_id.ids)],
                'pashumitra_category': 'boarding',
            })],
        })
        self.advance_invoice_id = invoice
        return {
            'type': 'ir.actions.act_window',
            'name': _('Advance Invoice (50%)'),
            'res_model': 'account.move',
            'res_id': invoice.id,
            'view_mode': 'form',
            'target': 'current',
        }

    def action_open_checkout_wizard(self):
        self.ensure_one()
        if self.state != 'checked_in':
            raise UserError(_('Only Checked In reservations can be checked out.'))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Boarding Checkout'),
            'res_model': 'pashumitra.boarding.checkout.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_boarding_id': self.id,
            },
        }

    def action_view_invoices(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Boarding Invoices – %s', self.name),
            'res_model': 'account.move',
            'view_mode': 'list,form',
            'domain': [('pashumitra_boarding_id', '=', self.id)],
            'context': {'default_move_type': 'out_invoice', 'default_partner_id': self.owner_id.id},
        }

    def action_view_care_tasks(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Care Checklist – %s', self.name),
            'res_model': 'pashumitra.boarding.care.task',
            'view_mode': 'list,kanban,form',
            'domain': [('boarding_id', '=', self.id)],
            'context': {'default_boarding_id': self.id},
        }
