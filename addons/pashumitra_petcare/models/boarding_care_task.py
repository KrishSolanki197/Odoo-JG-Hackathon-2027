# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import UserError


class PashumitraBoardingCareTask(models.Model):
    _name = 'pashumitra.boarding.care.task'
    _description = 'Boarding Daily Care Task'
    _inherit = ['mail.thread']
    _order = 'due_datetime asc, id asc'

    name = fields.Char(string='Task', required=True)
    boarding_id = fields.Many2one(
        'pashumitra.boarding',
        string='Boarding Reservation',
        required=True,
        ondelete='cascade',
        index=True,
    )
    pet_id = fields.Many2one(related='boarding_id.pet_id', string='Pet', store=True, readonly=True)
    kennel_id = fields.Many2one(related='boarding_id.kennel_id', string='Kennel', store=True, readonly=True)
    owner_id = fields.Many2one(related='boarding_id.owner_id', string='Pet Parent', store=True, readonly=True)

    task_type = fields.Selection(
        selection=[
            ('feeding', 'Feeding'),
            ('walk', 'Walk / Exercise'),
            ('medication', 'Medication'),
            ('health_check', 'Health Check'),
            ('photo_update', 'Daily Photo Update'),
        ],
        string='Task Type',
        required=True,
        default='feeding',
    )
    due_datetime = fields.Datetime(string='Scheduled Time', required=True, index=True)
    caretaker_id = fields.Many2one(
        'pashumitra.staff',
        string='Assigned Caretaker',
        domain="[('role', 'in', ('caretaker', 'veterinarian')), ('active', '=', True)]",
        tracking=True,
    )
    is_completed = fields.Boolean(string='Completed', default=False, tracking=True)
    completed_datetime = fields.Datetime(string='Completed At', readonly=True)
    completed_by_id = fields.Many2one('res.users', string='Completed By', readonly=True)
    photo = fields.Image(string='Daily Update Photo', max_width=1280, max_height=1280)
    notes = fields.Text(string='Instructions / Care Notes')

    def action_mark_completed(self):
        """Explicit human completion check — never marks tasks completed automatically."""
        now = fields.Datetime.now()
        for rec in self:
            if rec.is_completed:
                raise UserError(_('Task "%s" is already marked completed.', rec.name))
            rec.write({
                'is_completed': True,
                'completed_datetime': now,
                'completed_by_id': self.env.user.id,
            })

    def action_reopen(self):
        for rec in self:
            rec.write({
                'is_completed': False,
                'completed_datetime': False,
                'completed_by_id': False,
            })
