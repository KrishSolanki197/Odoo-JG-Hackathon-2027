# -*- coding: utf-8 -*-
from odoo import api, fields, models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    is_pet_parent = fields.Boolean(
        string='Is Pet Parent',
        default=False,
        index=True,
        help='Marks this contact as a registered PashuMitra pet parent.',
    )
    pet_parent_type = fields.Selection(
        selection=[
            ('regular', 'Regular'),
            ('vip', 'VIP / Wellness Member'),
            ('walk_in', 'Walk-in'),
            ('rescue', 'Rescue / Foster'),
        ],
        string='Pet Parent Classification',
        default='regular',
    )
    preferred_contact_channel = fields.Selection(
        selection=[
            ('phone', 'Phone Call'),
            ('whatsapp', 'WhatsApp'),
            ('email', 'Email'),
            ('walk_in', 'Walk-in'),
        ],
        string='Preferred Contact Channel',
        default='whatsapp',
    )
    emergency_contact_name = fields.Char(string='Emergency Contact Name')
    emergency_contact_phone = fields.Char(string='Emergency Contact Phone')

    pet_ids = fields.One2many(
        'pashumitra.pet',
        'owner_id',
        string='Pets',
    )
    pet_count = fields.Integer(
        string='Pet Count',
        compute='_compute_pashumitra_counts',
    )
    enquiry_ids = fields.One2many(
        'pashumitra.enquiry',
        'owner_id',
        string='Enquiries',
    )
    enquiry_count = fields.Integer(
        string='Enquiry Count',
        compute='_compute_pashumitra_counts',
    )
    appointment_count = fields.Integer(
        string='Appointments',
        compute='_compute_pashumitra_counts',
    )
    boarding_count = fields.Integer(
        string='Boarding Stays',
        compute='_compute_pashumitra_counts',
    )
    wellness_membership_ids = fields.One2many(
        'pashumitra.wellness.membership',
        'owner_id',
        string='Wellness Memberships',
    )
    has_active_wellness = fields.Boolean(
        string='Active Wellness Plan',
        compute='_compute_has_active_wellness',
    )

    def _compute_pashumitra_counts(self):
        pet_data = self.env['pashumitra.pet']._read_group(
            [('owner_id', 'in', self.ids)], ['owner_id'], ['__count']
        )
        pet_map = {owner.id: count for owner, count in pet_data}

        enq_data = self.env['pashumitra.enquiry']._read_group(
            [('owner_id', 'in', self.ids)], ['owner_id'], ['__count']
        )
        enq_map = {owner.id: count for owner, count in enq_data}

        appt_data = self.env['pashumitra.appointment']._read_group(
            [('owner_id', 'in', self.ids)], ['owner_id'], ['__count']
        )
        appt_map = {owner.id: count for owner, count in appt_data}

        brd_data = self.env['pashumitra.boarding']._read_group(
            [('owner_id', 'in', self.ids)], ['owner_id'], ['__count']
        )
        brd_map = {owner.id: count for owner, count in brd_data}

        for partner in self:
            partner.pet_count = pet_map.get(partner.id, 0)
            partner.enquiry_count = enq_map.get(partner.id, 0)
            partner.appointment_count = appt_map.get(partner.id, 0)
            partner.boarding_count = brd_map.get(partner.id, 0)

    def _compute_has_active_wellness(self):
        today = fields.Date.context_today(self)
        active = self.env['pashumitra.wellness.membership']._read_group(
            [
                ('owner_id', 'in', self.ids),
                ('state', '=', 'active'),
                ('start_date', '<=', today),
                ('expiry_date', '>=', today),
            ],
            ['owner_id'],
            ['__count'],
        )
        active_set = {owner.id for owner, count in active if count}
        for partner in self:
            partner.has_active_wellness = partner.id in active_set

    def action_view_pets(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': f'Pets – {self.name}',
            'res_model': 'pashumitra.pet',
            'view_mode': 'list,kanban,form',
            'domain': [('owner_id', '=', self.id)],
            'context': {'default_owner_id': self.id},
        }

    def action_view_appointments(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': f'Appointments – {self.name}',
            'res_model': 'pashumitra.appointment',
            'view_mode': 'list,calendar,kanban,form',
            'domain': [('owner_id', '=', self.id)],
            'context': {'default_owner_id': self.id},
        }

    def action_view_enquiries(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': f'Enquiries – {self.name}',
            'res_model': 'pashumitra.enquiry',
            'view_mode': 'list,kanban,form',
            'domain': [('owner_id', '=', self.id)],
            'context': {'default_owner_id': self.id},
        }

    def action_view_boardings(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': f'Boarding – {self.name}',
            'res_model': 'pashumitra.boarding',
            'view_mode': 'list,calendar,form',
            'domain': [('owner_id', '=', self.id)],
            'context': {'default_owner_id': self.id},
        }
