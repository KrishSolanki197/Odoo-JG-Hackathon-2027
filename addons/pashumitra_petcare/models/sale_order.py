# -*- coding: utf-8 -*-
from odoo import api, fields, models, _


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    pashumitra_pet_id = fields.Many2one(
        'pashumitra.pet',
        string='Pet',
        ondelete='set null',
    )
    pashumitra_appointment_id = fields.Many2one(
        'pashumitra.appointment',
        string='Clinic Appointment',
        ondelete='set null',
    )
    pashumitra_boarding_id = fields.Many2one(
        'pashumitra.boarding',
        string='Boarding Reservation',
        ondelete='set null',
    )
    pashumitra_membership_id = fields.Many2one(
        'pashumitra.wellness.membership',
        string='Applied Wellness Plan',
        ondelete='set null',
        readonly=True,
    )
    pashumitra_discount_applied = fields.Boolean(
        string='Wellness Pharmacy Discount Applied',
        default=False,
        readonly=True,
        copy=False,
    )

    def _prepare_invoice(self):
        vals = super()._prepare_invoice()
        vals.update({
            'pashumitra_pet_id': self.pashumitra_pet_id.id or False,
            'pashumitra_appointment_id': self.pashumitra_appointment_id.id or False,
            'pashumitra_boarding_id': self.pashumitra_boarding_id.id or False,
        })
        # Set primary invoice category if all lines share one category
        categories = {l.pashumitra_category for l in self.order_line if l.pashumitra_category}
        if len(categories) == 1:
            vals['pashumitra_category'] = next(iter(categories))
        return vals

    def action_apply_wellness_discount(self):
        """Apply 10% (or plan-configured) discount ONLY to eligible pharmacy lines, idempotently."""
        today = fields.Date.context_today(self)
        Membership = self.env['pashumitra.wellness.membership']
        for order in self:
            domain = [
                ('company_id', '=', order.company_id.id),
                ('owner_id', '=', order.partner_id.id),
                ('state', '=', 'active'),
                ('start_date', '<=', today),
                ('expiry_date', '>=', today),
                ('package_id.pharmacy_discount_percent', '>', 0),
            ]
            if order.pashumitra_pet_id:
                domain.append(('pet_id', '=', order.pashumitra_pet_id.id))
            membership = Membership.search(domain, limit=1)
            if not membership:
                continue
            disc = membership.package_id.pharmacy_discount_percent
            applied_any = False
            for line in order.order_line:
                if line.pashumitra_discount_applied:
                    continue
                is_eligible = (
                    line.product_id.product_tmpl_id.wellness_discount_eligible
                    and (line.pashumitra_category == 'pharmacy' or line.product_id.product_tmpl_id.is_pharmacy_item)
                )
                if is_eligible and line.discount == 0.0:
                    line.write({
                        'discount': disc,
                        'pashumitra_discount_applied': True,
                    })
                    applied_any = True
            if applied_any:
                order.write({
                    'pashumitra_membership_id': membership.id,
                    'pashumitra_discount_applied': True,
                })
                if order.pashumitra_appointment_id and not order.pashumitra_appointment_id.membership_id:
                    order.pashumitra_appointment_id.write({'membership_id': membership.id})


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    pashumitra_category = fields.Selection(
        selection=[
            ('medical', 'Medical / Consultation'),
            ('pharmacy', 'Pharmacy / Pet Food'),
            ('grooming', 'Grooming'),
            ('boarding', 'Boarding'),
            ('wellness', 'Package / Wellness'),
        ],
        string='Clinic Category',
        default=False,
    )
    pashumitra_discount_applied = fields.Boolean(
        string='Membership Discount Applied',
        default=False,
        copy=False,
        readonly=True,
    )

    @api.onchange('product_id')
    def _onchange_product_id_pashumitra_cat(self):
        if self.product_id and self.product_id.product_tmpl_id.pashumitra_category:
            self.pashumitra_category = self.product_id.product_tmpl_id.pashumitra_category

    def _prepare_invoice_line(self, **optional_values):
        res = super()._prepare_invoice_line(**optional_values)
        if self.pashumitra_category:
            res['pashumitra_category'] = self.pashumitra_category
        res['pashumitra_discount_applied'] = self.pashumitra_discount_applied
        return res
