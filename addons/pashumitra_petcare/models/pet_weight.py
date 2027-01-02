# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class PashumitraPetWeight(models.Model):
    _name = 'pashumitra.pet.weight'
    _description = 'Pet Weight History'
    _order = 'measured_date desc, id desc'

    pet_id = fields.Many2one(
        'pashumitra.pet',
        string='Pet',
        required=True,
        ondelete='cascade',
        index=True,
    )
    owner_id = fields.Many2one(related='pet_id.owner_id', string='Owner', store=True, readonly=True)
    measured_date = fields.Date(
        string='Measurement Date',
        required=True,
        default=fields.Date.context_today,
        index=True,
    )
    weight_kg = fields.Float(string='Weight (kg)', required=True, digits=(6, 2))
    recorded_by_id = fields.Many2one(
        'res.users',
        string='Recorded By',
        default=lambda self: self.env.user,
        readonly=True,
    )
    notes = fields.Char(string='Notes')

    _check_positive_weight = models.Constraint(
        'CHECK(weight_kg > 0)',
        'Recorded weight must be greater than zero.',
    )

    @api.constrains('weight_kg', 'measured_date')
    def _check_weight_and_date(self):
        today = fields.Date.context_today(self)
        for rec in self:
            if rec.weight_kg <= 0:
                raise ValidationError(_('Weight must be greater than 0 kg.'))
            if rec.measured_date and rec.measured_date > today:
                raise ValidationError(_('Measurement date cannot be in the future.'))

    def _sync_pet_current_weight(self):
        """Keep pet.current_weight synchronized with the latest chronological entry."""
        for pet in self.mapped('pet_id'):
            latest = self.search(
                [('pet_id', '=', pet.id)],
                order='measured_date desc, id desc',
                limit=1,
            )
            if latest:
                pet.with_context(skip_weight_history_sync=True).write({
                    'current_weight': latest.weight_kg,
                })

    @api.model_create_multi
    def create(self, vals_list):
        today = fields.Date.context_today(self)
        for vals in vals_list:
            if 'weight_kg' in vals and vals['weight_kg'] <= 0:
                raise ValidationError(_('Weight must be greater than 0 kg.'))
            if vals.get('measured_date'):
                measured = fields.Date.to_date(vals['measured_date'])
                if measured > today:
                    raise ValidationError(_('Measurement date cannot be in the future.'))
        records = super().create(vals_list)
        records._sync_pet_current_weight()
        return records

    def write(self, vals):
        res = super().write(vals)
        if 'weight_kg' in vals or 'measured_date' in vals or 'pet_id' in vals:
            self._sync_pet_current_weight()
        return res
