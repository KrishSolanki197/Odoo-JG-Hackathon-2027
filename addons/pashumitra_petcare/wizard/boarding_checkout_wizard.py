# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import UserError


class BoardingCheckoutWizard(models.TransientModel):
    _name = 'pashumitra.boarding.checkout.wizard'
    _description = 'Boarding Checkout & Final Billing Wizard'

    boarding_id = fields.Many2one('pashumitra.boarding', string='Boarding Reservation', required=True, readonly=True)
    pet_id = fields.Many2one(related='boarding_id.pet_id', string='Pet', readonly=True)
    owner_id = fields.Many2one(related='boarding_id.owner_id', string='Pet Parent', readonly=True)
    kennel_id = fields.Many2one(related='boarding_id.kennel_id', string='Kennel', readonly=True)
    currency_id = fields.Many2one(related='boarding_id.currency_id', readonly=True)

    nights = fields.Integer(related='boarding_id.nights', string='Booked Nights', readonly=True)
    rate_per_night = fields.Monetary(related='boarding_id.rate_per_night', currency_field='currency_id', readonly=True)
    total_stay_charge = fields.Monetary(related='boarding_id.total_amount', currency_field='currency_id', string='Total Boarding Charge', readonly=True)
    advance_received = fields.Monetary(related='boarding_id.advance_received', currency_field='currency_id', string='Advance / Payments Received', readonly=True)
    extra_charges = fields.Monetary(string='Extra Charges (Food/Extras)', currency_field='currency_id', default=0.0)
    balance_to_bill = fields.Monetary(
        string='Remaining Balance to Invoice',
        currency_field='currency_id',
        compute='_compute_balance_to_bill',
    )
    payment_mode = fields.Selection(
        selection=[
            ('cash', 'Cash'),
            ('card', 'Card'),
            ('upi', 'UPI'),
            ('bank', 'Bank Transfer'),
        ],
        string='Preferred Payment Mode',
        default='upi',
    )
    create_final_invoice = fields.Boolean(string='Create Final Invoice for Balance', default=True)
    pending_task_count = fields.Integer(string='Incomplete Care Tasks', compute='_compute_pending_tasks')
    checkout_notes = fields.Text(string='Handover / Checkout Notes')

    @api.depends('total_stay_charge', 'advance_received', 'extra_charges', 'boarding_id.invoice_ids.state')
    def _compute_balance_to_bill(self):
        for rec in self:
            total_due = (rec.total_stay_charge or 0.0) + (rec.extra_charges or 0.0)
            rec.balance_to_bill = max(0.0, total_due - (rec.advance_received or 0.0))

    @api.depends('boarding_id.care_task_ids.is_completed')
    def _compute_pending_tasks(self):
        for rec in self:
            rec.pending_task_count = len(rec.boarding_id.care_task_ids.filtered(lambda t: not t.is_completed))

    def action_confirm_checkout(self):
        self.ensure_one()
        boarding = self.boarding_id
        if boarding.state != 'checked_in':
            raise UserError(_('Only Checked In reservations can be checked out.'))
        if self.extra_charges < 0:
            raise UserError(_('Extra charges cannot be negative.'))

        # Calculate already-invoiced untaxed boarding amount to avoid double billing advance
        posted_or_draft_invs = boarding.invoice_ids.filtered(
            lambda m: m.move_type == 'out_invoice' and m.state != 'cancel'
        )
        already_invoiced_untaxed = sum(posted_or_draft_invs.mapped('amount_untaxed'))
        target_untaxed = (boarding.total_amount or 0.0) + (self.extra_charges or 0.0)
        to_invoice_amount = max(0.0, round(target_untaxed - already_invoiced_untaxed, 2))

        created_inv = False
        if self.create_final_invoice and to_invoice_amount > 0.0:
            product = boarding._get_boarding_product()
            lines = [(0, 0, {
                'product_id': product.id,
                'name': _('Boarding Final Balance – %s (%s, %s night(s))', boarding.pet_id.name, boarding.kennel_id.code, boarding.nights),
                'quantity': 1.0,
                'price_unit': max(0.0, round(boarding.total_amount - already_invoiced_untaxed, 2)) if self.extra_charges else to_invoice_amount,
                'tax_ids': [(6, 0, product.taxes_id.ids)],
                'pashumitra_category': 'boarding',
            })]
            if self.extra_charges > 0 and max(0.0, round(boarding.total_amount - already_invoiced_untaxed, 2)) >= 0:
                extra_amt = to_invoice_amount - max(0.0, round(boarding.total_amount - already_invoiced_untaxed, 2))
                if extra_amt > 0:
                    lines.append((0, 0, {
                        'product_id': product.id,
                        'name': _('Boarding Extra Care / Diet Charges – %s', boarding.pet_id.name),
                        'quantity': 1.0,
                        'price_unit': extra_amt,
                        'tax_ids': [(6, 0, product.taxes_id.ids)],
                        'pashumitra_category': 'boarding',
                    }))
            created_inv = self.env['account.move'].create({
                'move_type': 'out_invoice',
                'partner_id': boarding.owner_id.id,
                'invoice_origin': boarding.name,
                'pashumitra_pet_id': boarding.pet_id.id,
                'pashumitra_boarding_id': boarding.id,
                'pashumitra_category': 'boarding',
                'pashumitra_payment_method': self.payment_mode,
                'invoice_line_ids': lines,
            })
            boarding.final_invoice_id = created_inv

        boarding.state = 'checked_out'
        boarding.message_post(
            body=_('Checked out %s. Notes: %s', boarding.pet_id.name, self.checkout_notes or _('Completed')),
            subtype_xmlid='mail.mt_note',
        )

        if created_inv:
            return {
                'type': 'ir.actions.act_window',
                'name': _('Final Boarding Invoice'),
                'res_model': 'account.move',
                'res_id': created_inv.id,
                'view_mode': 'form',
                'target': 'current',
            }
        return {'type': 'ir.actions.act_window_close'}
