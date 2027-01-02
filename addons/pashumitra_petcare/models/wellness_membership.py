# -*- coding: utf-8 -*-
from datetime import timedelta
from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class PashumitraWellnessMembership(models.Model):
    _name = 'pashumitra.wellness.membership'
    _description = 'Pet Wellness Membership / Package Enrollment'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'start_date desc, id desc'

    name = fields.Char(
        string='Membership Ref',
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
        string='Pet Parent',
        required=True,
        ondelete='restrict',
        tracking=True,
        index=True,
    )
    pet_id = fields.Many2one(
        'pashumitra.pet',
        string='Enrolled Pet',
        required=True,
        ondelete='restrict',
        tracking=True,
        index=True,
    )
    package_id = fields.Many2one(
        'pashumitra.service.package',
        string='Service Package / Plan',
        required=True,
        tracking=True,
    )
    pharmacy_discount_percent = fields.Float(
        related='package_id.pharmacy_discount_percent',
        string='Pharmacy Discount (%)',
        readonly=True,
    )
    unlimited_consultations = fields.Boolean(
        related='package_id.unlimited_consultations',
        string='Unlimited Consultations',
        readonly=True,
    )
    start_date = fields.Date(
        string='Start Date',
        required=True,
        default=fields.Date.context_today,
        tracking=True,
    )
    expiry_date = fields.Date(
        string='Expiry Date',
        required=True,
        tracking=True,
    )
    state = fields.Selection(
        selection=[
            ('draft', 'Draft'),
            ('active', 'Active'),
            ('expired', 'Expired'),
            ('cancelled', 'Cancelled'),
        ],
        string='Status',
        required=True,
        default='draft',
        tracking=True,
        index=True,
    )
    usage_ids = fields.One2many(
        'pashumitra.wellness.benefit.usage',
        'membership_id',
        string='Benefit Usage Log',
    )
    usage_count = fields.Integer(compute='_compute_usage_count')
    sale_order_id = fields.Many2one('sale.order', string='Enrollment Order', readonly=True, copy=False)
    notes = fields.Text(string='Notes')

    _membership_name_uniq = models.Constraint(
        'UNIQUE(name)',
        'Membership reference must be unique!',
    )

    def _compute_usage_count(self):
        for rec in self:
            rec.usage_count = len(rec.usage_ids)

    @api.onchange('pet_id')
    def _onchange_pet_id(self):
        if self.pet_id:
            self.owner_id = self.pet_id.owner_id

    @api.onchange('package_id', 'start_date')
    def _onchange_package_dates(self):
        if self.package_id and self.start_date:
            self.expiry_date = self.start_date + timedelta(days=self.package_id.validity_days)

    @api.constrains('pet_id', 'owner_id')
    def _check_pet_owner(self):
        for rec in self:
            if rec.pet_id and rec.owner_id and rec.pet_id.owner_id != rec.owner_id:
                raise ValidationError(_('Pet "%s" does not belong to owner "%s".', rec.pet_id.name, rec.owner_id.name))

    @api.constrains('start_date', 'expiry_date')
    def _check_validity_dates(self):
        for rec in self:
            if rec.start_date and rec.expiry_date and rec.expiry_date <= rec.start_date:
                raise ValidationError(_('Membership Expiry Date must be after the Start Date.'))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('pashumitra.wellness.membership') or _('New')
            if vals.get('package_id') and vals.get('start_date') and not vals.get('expiry_date'):
                pkg = self.env['pashumitra.service.package'].browse(vals['package_id'])
                start = fields.Date.from_string(vals['start_date']) if isinstance(vals['start_date'], str) else vals['start_date']
                vals['expiry_date'] = start + timedelta(days=pkg.validity_days)
        return super().create(vals_list)

    def write(self, vals):
        # Prevent mutating package/pet/owner on memberships that already have logged benefit usage
        protected_fields = {'package_id', 'pet_id', 'owner_id'}
        if protected_fields.intersection(vals):
            for rec in self:
                if rec.usage_ids:
                    if not (
                        self.env.su
                        or self.env.user.has_group('pashumitra_petcare.group_pashumitra_admin')
                    ):
                        raise UserError(_(
                            'Cannot change Package, Pet, or Owner on membership "%s" once benefits have been redeemed.',
                            rec.name,
                        ))
        return super().write(vals)

    def is_valid_on(self, target_date=None):
        self.ensure_one()
        d = target_date or fields.Date.context_today(self)
        return self.state == 'active' and self.start_date <= d <= self.expiry_date

    def action_activate(self):
        for rec in self:
            if rec.state != 'draft':
                raise UserError(_('Only Draft memberships can be activated.'))
            rec.state = 'active'
            if rec.package_id.package_type == 'wellness' and rec.owner_id.pet_parent_type == 'regular':
                rec.owner_id.sudo().write({'pet_parent_type': 'vip'})

    def action_cancel(self):
        for rec in self:
            rec.state = 'cancelled'

    def action_consume_benefit(self, benefit, quantity=1, reference=''):
        """Redeem a package benefit; all validation and locking runs in BenefitUsage.create()."""
        self.ensure_one()
        return self.env['pashumitra.wellness.benefit.usage'].create({
            'membership_id': self.id,
            'benefit_id': benefit.id,
            'usage_date': fields.Date.context_today(self),
            'quantity_used': quantity,
            'reference': reference or _('Clinic Redemption'),
        })

    def action_create_enrollment_order(self):
        self.ensure_one()
        if self.sale_order_id:
            return {
                'type': 'ir.actions.act_window',
                'name': _('Enrollment Sales Order'),
                'res_model': 'sale.order',
                'res_id': self.sale_order_id.id,
                'view_mode': 'form',
                'target': 'current',
            }
        order = self.env['sale.order'].create({
            'partner_id': self.owner_id.id,
            'pashumitra_pet_id': self.pet_id.id,
            'origin': self.name,
            'order_line': [(0, 0, {
                'product_id': self.package_id.product_id.id,
                'product_uom_qty': 1.0,
                'price_unit': self.package_id.product_id.lst_price,
                'pashumitra_category': 'wellness',
            })],
        })
        self.sale_order_id = order
        return {
            'type': 'ir.actions.act_window',
            'name': _('Enrollment Sales Order'),
            'res_model': 'sale.order',
            'res_id': order.id,
            'view_mode': 'form',
            'target': 'current',
        }

    @api.model
    def _cron_expire_memberships(self):
        """Expire all active memberships past expiry date (IST clinic timezone, batched & idempotent)."""
        today = fields.Date.context_today(self.with_context(tz='Asia/Kolkata'))
        domain = [
            ('state', '=', 'active'),
            ('expiry_date', '<', today),
        ]
        while True:
            batch = self.search(domain, limit=500)
            if not batch:
                break
            batch.write({'state': 'expired'})


class PashumitraWellnessBenefitUsage(models.Model):
    _name = 'pashumitra.wellness.benefit.usage'
    _description = 'Wellness Benefit Usage Log'
    _order = 'usage_date desc, id desc'

    membership_id = fields.Many2one(
        'pashumitra.wellness.membership',
        string='Membership',
        required=True,
        ondelete='cascade',
        index=True,
    )
    benefit_id = fields.Many2one(
        'pashumitra.package.benefit',
        string='Benefit',
        required=True,
        domain="[('package_id', '=', parent.package_id)]",
        index=True,
    )
    usage_date = fields.Date(
        string='Usage Date',
        required=True,
        default=fields.Date.context_today,
    )
    quantity_used = fields.Integer(string='Quantity Used', required=True, default=1)
    reference = fields.Char(string='Reference / Notes')
    recorded_by_id = fields.Many2one(
        'res.users',
        string='Recorded By',
        default=lambda self: self.env.user,
        readonly=True,
    )

    _check_positive_used = models.Constraint(
        'CHECK(quantity_used > 0)',
        'Quantity used must be greater than zero.',
    )

    def _acquire_membership_locks(self, membership_ids):
        """Transaction-scoped PostgreSQL advisory locks prevent concurrent over-redemption."""
        for mid in sorted({m for m in membership_ids if m}):
            self.env.cr.execute('SELECT pg_advisory_xact_lock(%s)', (500000 + mid,))

    def _validate_usage_integrity(self):
        """Model-level enforcement covering action calls, direct ORM create, and direct ORM write."""
        self._acquire_membership_locks(self.mapped('membership_id').ids)
        for rec in self:
            if rec.quantity_used <= 0:
                raise ValidationError(_('Quantity used must be greater than zero.'))
            membership = rec.membership_id
            benefit = rec.benefit_id
            if not membership or not benefit:
                raise ValidationError(_('Both Membership and Benefit are required.'))
            if membership.state != 'active':
                raise ValidationError(_(
                    'Cannot redeem benefits on membership "%s" because its status is "%s".',
                    membership.name, membership.state,
                ))
            use_date = rec.usage_date or fields.Date.context_today(rec)
            if not (membership.start_date <= use_date <= membership.expiry_date):
                raise ValidationError(_(
                    'Usage date %s is outside membership "%s" validity (%s to %s).',
                    use_date, membership.name, membership.start_date, membership.expiry_date,
                ))
            if benefit.package_id != membership.package_id:
                raise ValidationError(_(
                    'Benefit "%s" does not belong to membership package "%s".',
                    benefit.name, membership.package_id.name,
                ))
            if not benefit.is_unlimited:
                total_used = sum(
                    self.sudo().search([
                        ('membership_id', '=', membership.id),
                        ('benefit_id', '=', benefit.id),
                    ]).mapped('quantity_used')
                )
                if total_used > benefit.quantity_included:
                    raise ValidationError(_(
                        'Benefit "%s" limit exceeded (%s/%s used) on membership "%s".',
                        benefit.name, total_used, benefit.quantity_included, membership.name,
                    ))

    @api.constrains('membership_id', 'benefit_id', 'quantity_used', 'usage_date')
    def _check_usage_constraints(self):
        self._validate_usage_integrity()

    @api.model_create_multi
    def create(self, vals_list):
        mids = [v['membership_id'] for v in vals_list if v.get('membership_id')]
        self._acquire_membership_locks(mids)
        for vals in vals_list:
            if 'quantity_used' in vals and (vals['quantity_used'] is None or vals['quantity_used'] <= 0):
                raise ValidationError(_('Quantity used must be greater than zero.'))
        records = super().create(vals_list)
        records._validate_usage_integrity()
        for rec in records:
            rec.membership_id.sudo().message_post(
                body=_(
                    'Benefit redeemed: %s × %s (%s) by %s.',
                    rec.quantity_used, rec.benefit_id.name,
                    rec.reference or _('Clinic Redemption'), self.env.user.name,
                ),
                subtype_xmlid='mail.mt_note',
            )
        return records

    def write(self, vals):
        if 'membership_id' in vals or 'benefit_id' in vals:
            if not (
                self.env.su
                or self.env.user.has_group('pashumitra_petcare.group_pashumitra_manager')
            ):
                raise UserError(_('Only Clinic Managers or Administrators may reassign membership or benefit references on a usage log.'))
            # Even for managers, block cross-membership/package reassignment if it breaks the existing record
            for rec in self:
                new_mid = vals.get('membership_id', rec.membership_id.id)
                new_bid = vals.get('benefit_id', rec.benefit_id.id)
                if new_mid != rec.membership_id.id or new_bid != rec.benefit_id.id:
                    new_m = self.env['pashumitra.wellness.membership'].browse(new_mid)
                    new_b = self.env['pashumitra.package.benefit'].browse(new_bid)
                    if new_b.package_id != new_m.package_id:
                        raise ValidationError(_('Cannot reassign usage record to a benefit from a different package.'))
                    if not (
                        self.env.su
                        or self.env.user.has_group('pashumitra_petcare.group_pashumitra_admin')
                    ):
                        raise UserError(_('Reassigning membership or benefit on an existing usage record requires Clinic Administrator rights.'))
        if 'quantity_used' in vals and (vals['quantity_used'] is None or vals['quantity_used'] <= 0):
            raise ValidationError(_('Quantity used must be greater than zero.'))

        lock_ids = set(self.mapped('membership_id').ids)
        if vals.get('membership_id'):
            lock_ids.add(vals['membership_id'])
        self._acquire_membership_locks(lock_ids)

        old_snapshot = {
            rec.id: (rec.membership_id.id, rec.benefit_id.name, rec.quantity_used)
            for rec in self
        }
        res = super().write(vals)
        self._validate_usage_integrity()
        for rec in self:
            old_mid, old_bname, old_qty = old_snapshot.get(rec.id, (None, '', 0))
            if old_qty != rec.quantity_used or old_mid != rec.membership_id.id or old_bname != rec.benefit_id.name:
                rec.membership_id.sudo().message_post(
                    body=_(
                        'Benefit usage updated by %s: %s × %s (previously %s × %s).',
                        self.env.user.name, rec.quantity_used, rec.benefit_id.name, old_qty, old_bname,
                    ),
                    subtype_xmlid='mail.mt_note',
                )
        return res

    def unlink(self):
        if not (
            self.env.su
            or self.env.user.has_group('pashumitra_petcare.group_pashumitra_manager')
        ):
            raise UserError(_('Only Clinic Managers or Administrators may delete benefit usage records.'))
        for rec in self:
            rec.membership_id.sudo().message_post(
                body=_(
                    'Benefit usage deleted by %s: %s × %s (%s).',
                    self.env.user.name, rec.quantity_used, rec.benefit_id.name, rec.reference or '-',
                ),
                subtype_xmlid='mail.mt_note',
            )
        return super().unlink()
