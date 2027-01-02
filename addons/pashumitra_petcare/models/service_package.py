# -*- coding: utf-8 -*-
from odoo import fields, models, _


class PashumitraServicePackage(models.Model):
    _name = 'pashumitra.service.package'
    _description = 'Service Package / Wellness Plan Definition'
    _order = 'name'

    name = fields.Char(string='Package Name', required=True)
    code = fields.Char(string='Code', required=True)
    product_id = fields.Many2one(
        'product.product',
        string='Linked Billing Product',
        required=True,
    )
    package_type = fields.Selection(
        selection=[
            ('starter', 'Puppy / Kitten Starter Pack'),
            ('wellness', 'Annual Wellness Plan'),
            ('custom', 'Custom Bundle'),
        ],
        string='Package Type',
        required=True,
        default='starter',
    )
    validity_days = fields.Integer(string='Validity (Days)', default=365, required=True)
    price = fields.Float(related='product_id.lst_price', string='List Price', readonly=True)
    pharmacy_discount_percent = fields.Float(
        string='Eligible Pharmacy Discount (%)',
        default=0.0,
        help='Discount applied to eligible pharmacy items while membership is active (e.g. 10% for Annual Wellness Plan).',
    )
    unlimited_consultations = fields.Boolean(
        string='Unlimited General Consultations',
        default=False,
    )
    description = fields.Text(string='Description')
    benefit_ids = fields.One2many(
        'pashumitra.package.benefit',
        'package_id',
        string='Included Benefits',
    )
    active = fields.Boolean(default=True)

    _code_uniq = models.Constraint(
        'UNIQUE(code)',
        'Service Package code must be unique!',
    )
    _check_validity = models.Constraint(
        'CHECK(validity_days > 0)',
        'Validity days must be greater than zero.',
    )
    _check_discount_range = models.Constraint(
        'CHECK(pharmacy_discount_percent >= 0 AND pharmacy_discount_percent <= 100)',
        'Discount percentage must be between 0 and 100.',
    )


class PashumitraPackageBenefit(models.Model):
    _name = 'pashumitra.package.benefit'
    _description = 'Service Package Benefit Entitlement'
    _order = 'sequence, id'

    sequence = fields.Integer(default=10)
    package_id = fields.Many2one(
        'pashumitra.service.package',
        string='Service Package',
        required=True,
        ondelete='cascade',
    )
    name = fields.Char(string='Benefit Description', required=True)
    benefit_type = fields.Selection(
        selection=[
            ('vaccination', 'Vaccination'),
            ('deworming', 'Deworming'),
            ('checkup', 'Veterinary Check-up'),
            ('grooming', 'Grooming / Bath'),
            ('booster', 'Annual Booster Shot'),
            ('pharmacy_discount', 'Pharmacy Discount'),
        ],
        string='Benefit Type',
        required=True,
    )
    product_id = fields.Many2one('product.product', string='Related Service / Product')
    quantity_included = fields.Integer(
        string='Included Quantity',
        default=1,
        help='Set 0 for unlimited benefits such as Annual Wellness Plan general consultations.',
    )
    is_unlimited = fields.Boolean(string='Unlimited', default=False)
