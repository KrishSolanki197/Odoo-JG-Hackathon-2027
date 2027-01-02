# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class PashumitraPrescription(models.Model):
    _name = 'pashumitra.prescription'
    _description = 'Veterinary Prescription'
    _inherit = ['mail.thread']
    _order = 'prescription_date desc, id desc'

    name = fields.Char(
        string='Prescription Ref',
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _('New'),
    )
    consultation_id = fields.Many2one(
        'pashumitra.consultation',
        string='Consultation',
        ondelete='cascade',
        tracking=True,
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
    veterinarian_id = fields.Many2one(
        'pashumitra.staff',
        string='Prescribing Veterinarian',
        required=True,
        domain="[('role', '=', 'veterinarian'), ('active', '=', True)]",
        tracking=True,
    )
    prescription_date = fields.Date(
        string='Prescription Date',
        required=True,
        default=fields.Date.context_today,
    )
    notes = fields.Text(string='Pharmacist / Pet Parent Instructions')
    line_ids = fields.One2many(
        'pashumitra.prescription.line',
        'prescription_id',
        string='Prescribed Items',
    )
    sale_order_id = fields.Many2one('sale.order', string='Pharmacy Sale Order', readonly=True, copy=False)
    state = fields.Selection(
        selection=[
            ('draft', 'Draft'),
            ('confirmed', 'Issued'),
            ('cancelled', 'Cancelled'),
        ],
        string='Status',
        required=True,
        default='draft',
        tracking=True,
    )

    _rx_name_uniq = models.Constraint(
        'UNIQUE(name)',
        'Prescription reference must be unique!',
    )

    @api.constrains('veterinarian_id')
    def _check_vet(self):
        for rec in self:
            if rec.veterinarian_id and rec.veterinarian_id.role != 'veterinarian':
                raise ValidationError(_('Only a Veterinarian may issue a prescription.'))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('pashumitra.prescription') or _('New')
        return super().create(vals_list)

    def action_confirm(self):
        for rec in self:
            if not rec.line_ids:
                raise UserError(_('Add at least one medicine line before issuing prescription "%s".', rec.name))
            rec.state = 'confirmed'

    def action_cancel(self):
        for rec in self:
            rec.state = 'cancelled'

    def action_create_pharmacy_order(self):
        """Create a Sales Order for prescribed pharmacy items so stock updates via standard Delivery."""
        self.ensure_one()
        if self.state != 'confirmed':
            raise UserError(_('Issue the prescription before creating a Pharmacy Sales Order.'))
        if self.sale_order_id:
            return {
                'type': 'ir.actions.act_window',
                'name': _('Pharmacy Sales Order'),
                'res_model': 'sale.order',
                'res_id': self.sale_order_id.id,
                'view_mode': 'form',
                'target': 'current',
            }
        order_lines = []
        for line in self.line_ids:
            order_lines.append((0, 0, {
                'product_id': line.product_id.id,
                'name': f"{line.product_id.display_name} ({line.dosage or ''})".strip(),
                'product_uom_qty': line.quantity,
                'price_unit': line.product_id.lst_price,
                'pashumitra_category': 'pharmacy',
            }))
        order = self.env['sale.order'].create({
            'partner_id': self.owner_id.id,
            'pashumitra_pet_id': self.pet_id.id,
            'origin': self.name,
            'order_line': order_lines,
        })
        # Apply active wellness pharmacy discount if eligible (idempotent)
        order.action_apply_wellness_discount()
        self.sale_order_id = order
        return {
            'type': 'ir.actions.act_window',
            'name': _('Pharmacy Sales Order'),
            'res_model': 'sale.order',
            'res_id': order.id,
            'view_mode': 'form',
            'target': 'current',
        }


class PashumitraPrescriptionLine(models.Model):
    _name = 'pashumitra.prescription.line'
    _description = 'Prescription Line'

    prescription_id = fields.Many2one(
        'pashumitra.prescription',
        string='Prescription',
        required=True,
        ondelete='cascade',
    )
    product_id = fields.Many2one(
        'product.product',
        string='Medicine / Product',
        required=True,
    )
    quantity = fields.Float(string='Quantity', required=True, default=1.0)
    dosage = fields.Char(
        string='Dosage (Vet-Entered)',
        required=True,
        help='Exact dosage entered by the veterinarian.',
    )
    frequency = fields.Char(string='Frequency')
    duration = fields.Char(string='Duration')
    instructions = fields.Char(string='Administration Notes')

    _check_qty_positive = models.Constraint(
        'CHECK(quantity > 0)',
        'Prescribed quantity must be greater than zero.',
    )
