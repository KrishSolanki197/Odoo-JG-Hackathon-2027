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

    @api.depends('total_stay_charge', 'advance_received', 'extra_charges', 'boarding_id.invoice_ids.state', 'boarding_id.invoice_ids.amount_total', 'boarding_id.invoice_ids.amount_untaxed', 'boarding_id.invoice_ids.move_type')
    def _compute_balance_to_bill(self):
        for rec in self:
            boarding = rec.boarding_id
            if not boarding:
                rec.balance_to_bill = 0.0
                continue
            target_untaxed = (rec.total_stay_charge or 0.0) + max(0.0, rec.extra_charges or 0.0)
            target_with_tax = boarding._compute_tax_included(target_untaxed)
            # Include existing posted invoices' actual taxed total minus refunds, plus tax-computed unbilled portion
            posted_invs = boarding.invoice_ids.filtered(lambda m: m.state == 'posted' and m.move_type == 'out_invoice')
            posted_refs = boarding.invoice_ids.filtered(lambda m: m.state == 'posted' and m.move_type == 'out_refund')
            invoiced_untaxed = sum(posted_invs.mapped('amount_untaxed')) - sum(posted_refs.mapped('amount_untaxed'))
            invoiced_total = sum(posted_invs.mapped('amount_total')) - sum(posted_refs.mapped('amount_total'))
            unbilled_untaxed = max(0.0, round(target_untaxed - invoiced_untaxed, 2))
            expected_total = invoiced_total + boarding._compute_tax_included(unbilled_untaxed) if posted_invs else target_with_tax
            rec.balance_to_bill = max(0.0, round(expected_total - (rec.advance_received or 0.0), 2))

    @api.depends('boarding_id.care_task_ids.is_completed', 'boarding_id.care_task_ids.is_cancelled')
    def _compute_pending_tasks(self):
        for rec in self:
            rec.pending_task_count = len(
                rec.boarding_id.care_task_ids.filtered(lambda t: not t.is_completed and not t.is_cancelled)
            )

    def action_confirm_checkout(self):
        self.ensure_one()
        boarding = self.boarding_id
        if boarding.state != 'checked_in':
            raise UserError(_('Only Checked In reservations can be checked out.'))
        if self.extra_charges < 0:
            raise UserError(_('Extra charges cannot be negative.'))

        # Net previously invoiced untaxed amount (invoices minus credit notes, excluding cancelled)
        active_invs = boarding.invoice_ids.filtered(
            lambda m: m.move_type == 'out_invoice' and m.state != 'cancel'
        )
        active_refs = boarding.invoice_ids.filtered(
            lambda m: m.move_type == 'out_refund' and m.state != 'cancel'
        )
        already_invoiced_untaxed = round(
            sum(active_invs.mapped('amount_untaxed')) - sum(active_refs.mapped('amount_untaxed')), 2
        )
        stay_total_untaxed = round(boarding.total_amount or 0.0, 2)
        extra_untaxed = round(self.extra_charges or 0.0, 2)
        target_untaxed = round(stay_total_untaxed + extra_untaxed, 2)
        to_invoice_untaxed = max(0.0, round(target_untaxed - already_invoiced_untaxed, 2))

        created_inv = False
        if self.create_final_invoice and to_invoice_untaxed > 0.0:
            product = boarding._get_boarding_product()
            taxes = product.taxes_id.filtered(lambda t: t.company_id == boarding.company_id)
            remaining_stay = max(0.0, round(stay_total_untaxed - already_invoiced_untaxed, 2))
            stay_line_amt = min(remaining_stay, to_invoice_untaxed)
            extra_line_amt = round(to_invoice_untaxed - stay_line_amt, 2)

            lines = []
            if stay_line_amt > 0.0:
                lines.append((0, 0, {
                    'product_id': product.id,
                    'name': _('Boarding Final Balance – %s (%s, %s night(s))', boarding.pet_id.name, boarding.kennel_id.code, boarding.nights),
                    'quantity': 1.0,
                    'price_unit': stay_line_amt,
                    'tax_ids': [(6, 0, taxes.ids)],
                    'pashumitra_category': 'boarding',
                }))
            if extra_line_amt > 0.0:
                lines.append((0, 0, {
                    'product_id': product.id,
                    'name': _('Boarding Extra Care / Diet Charges – %s', boarding.pet_id.name),
                    'quantity': 1.0,
                    'price_unit': extra_line_amt,
                    'tax_ids': [(6, 0, taxes.ids)],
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
