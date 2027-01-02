# -*- coding: utf-8 -*-
from datetime import timedelta
import re
from urllib.parse import urlencode
from odoo import fields, http, _
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.http import request
from odoo.addons.portal.controllers.portal import CustomerPortal


class PashumitraPortal(CustomerPortal):

    def _safe_redirect(self, path, **params):
        """Construct a safe local portal redirect URL with properly encoded query parameters."""
        if not path.startswith('/my/'):
            path = '/my'
        clean = {k: str(v) for k, v in params.items() if v is not None and v != ''}
        if clean:
            return request.redirect(f'{path}?{urlencode(clean)}')
        return request.redirect(path)

    def _get_owner_partner(self):
        """Always derive owner scope strictly from the authenticated user server-side."""
        return request.env.user.partner_id.commercial_partner_id

    def _prepare_home_portal_values(self, counters):
        values = super()._prepare_home_portal_values(counters)
        owner = self._get_owner_partner()
        if 'pet_count' in counters:
            values['pet_count'] = request.env['pashumitra.pet'].search_count([
                ('owner_id', 'child_of', [owner.id]),
            ])
        if 'pashumitra_appt_count' in counters:
            values['pashumitra_appt_count'] = request.env['pashumitra.appointment'].search_count([
                ('owner_id', 'child_of', [owner.id]),
            ])
        if 'pashumitra_boarding_count' in counters:
            values['pashumitra_boarding_count'] = request.env['pashumitra.boarding'].search_count([
                ('owner_id', 'child_of', [owner.id]),
            ])
        return values

    def _check_pet_ownership(self, pet_id):
        owner = self._get_owner_partner()
        pet = request.env['pashumitra.pet'].search([
            ('id', '=', int(pet_id)),
            ('owner_id', 'child_of', [owner.id]),
        ], limit=1)
        if not pet:
            raise AccessError(_('You do not have access to this pet record.'))
        return pet

    # ------------------------------------------------------------------
    # Pets & Digital Health Card
    # ------------------------------------------------------------------
    @http.route(['/my/pets'], type='http', auth='user', website=True)
    def portal_my_pets(self, **kw):
        owner = self._get_owner_partner()
        pets = request.env['pashumitra.pet'].search([
            ('owner_id', 'child_of', [owner.id]),
        ])
        return request.render('pashumitra_petcare.portal_my_pets', {
            'pets': pets,
            'page_name': 'pets',
        })

    @http.route(['/my/pets/<int:pet_id>'], type='http', auth='user', website=True)
    def portal_pet_detail(self, pet_id, **kw):
        try:
            pet = self._check_pet_ownership(pet_id)
        except (AccessError, ValueError):
            return request.redirect('/my/pets')
        vaccinations = request.env['pashumitra.vaccination'].search([
            ('pet_id', '=', pet.id),
        ], order='next_due_date asc, id desc')
        consultations = request.env['pashumitra.consultation'].search([
            ('pet_id', '=', pet.id),
            ('state', '=', 'done'),
        ], order='visit_date desc')
        weights = request.env['pashumitra.pet.weight'].search([
            ('pet_id', '=', pet.id),
        ], order='measured_date desc')
        return request.render('pashumitra_petcare.portal_pet_detail', {
            'pet': pet,
            'vaccinations': vaccinations,
            'consultations': consultations,
            'weights': weights,
            'page_name': 'pet_detail',
        })

    @http.route(['/my/pets/<int:pet_id>/health-card'], type='http', auth='user', website=True)
    def portal_pet_health_card_pdf(self, pet_id, **kw):
        try:
            pet = self._check_pet_ownership(pet_id)
        except (AccessError, ValueError):
            return request.redirect('/my/pets')
        pdf_content, _content_type = request.env['ir.actions.report'].sudo()._render_qweb_pdf(
            'pashumitra_petcare.action_report_pet_health_card', [pet.id]
        )
        safe_code = re.sub(r'[^A-Za-z0-9_-]', '_', pet.pet_code or 'pet')
        headers = [
            ('Content-Type', 'application/pdf'),
            ('Content-Length', len(pdf_content)),
            ('Content-Disposition', f'inline; filename="HealthCard_{safe_code}.pdf"'),
        ]
        return request.make_response(pdf_content, headers=headers)

    # ------------------------------------------------------------------
    # Appointments: List, Slot Booking & Reschedule
    # ------------------------------------------------------------------
    @http.route(['/my/appointments'], type='http', auth='user', website=True)
    def portal_my_appointments(self, **kw):
        owner = self._get_owner_partner()
        appointments = request.env['pashumitra.appointment'].search([
            ('owner_id', 'child_of', [owner.id]),
        ], order='start_datetime desc')
        return request.render('pashumitra_petcare.portal_my_appointments', {
            'appointments': appointments,
            'page_name': 'appointments',
            'error': kw.get('error'),
            'success': kw.get('success'),
        })

    @http.route(['/my/appointments/book'], type='http', auth='user', methods=['GET'], website=True)
    def portal_book_appointment_form(self, pet_id=None, service_type='vet_consultation', target_date=None, **kw):
        owner = self._get_owner_partner()
        pets = request.env['pashumitra.pet'].search([('owner_id', 'child_of', [owner.id])])
        if service_type not in ('vet_consultation', 'vaccination', 'grooming'):
            service_type = 'vet_consultation'
        selected_date = target_date or fields.Date.to_string(fields.Date.context_today(request.env.user) + timedelta(days=1))
        selected_pet_id = None
        if pet_id and str(pet_id).isdigit():
            matched = pets.filtered(lambda p: p.id == int(pet_id))
            # Reject unauthorized pet_id explicitly rather than silently accepting another owner's ID
            if not matched:
                return self._safe_redirect('/my/appointments/book', error=_('You do not have access to the selected pet.'))
            selected_pet_id = matched.id
        elif pets:
            selected_pet_id = pets[0].id

        slots = []
        if selected_pet_id:
            slots = request.env['pashumitra.appointment'].get_available_slots(
                selected_date, service_type=service_type, pet_id=selected_pet_id
            )
        return request.render('pashumitra_petcare.portal_book_appointment', {
            'pets': pets,
            'selected_pet_id': selected_pet_id,
            'service_type': service_type,
            'selected_date': selected_date,
            'slots': slots,
            'error': kw.get('error'),
            'page_name': 'book_appointment',
        })

    @http.route(['/my/appointments/book/submit'], type='http', auth='user', methods=['POST'], csrf=True, website=True)
    def portal_book_appointment_submit(self, pet_id=None, service_type='vet_consultation', start_utc=None, notes='', **post):
        owner = self._get_owner_partner()
        try:
            pet = self._check_pet_ownership(pet_id)
            if service_type not in ('vet_consultation', 'vaccination', 'grooming'):
                raise ValidationError(_('Invalid service type selected.'))
            if not start_utc:
                raise ValidationError(_('Please select an available time slot.'))

            start_dt = fields.Datetime.to_datetime(start_utc)
            target_date = fields.Date.to_date(start_dt)
            slots = request.env['pashumitra.appointment'].get_available_slots(
                target_date, service_type=service_type, pet_id=pet.id
            )
            chosen = next((s for s in slots if s['start_utc'] == start_utc), None)
            if not chosen:
                raise UserError(_('Selected slot is no longer available. Please choose another slot.'))

            vals = {
                'pet_id': pet.id,
                'owner_id': owner.id,  # derived strictly server-side
                'service_type': service_type,
                'start_datetime': start_dt,
                'resource_id': chosen['resource_id'],
                'notes': (notes or '').strip(),
                'state': 'confirmed',
            }
            if service_type == 'grooming':
                vals['groomer_id'] = chosen['staff_id']
                svc = request.env.ref('pashumitra_petcare.product_full_grooming', raise_if_not_found=False)
            else:
                vals['veterinarian_id'] = chosen['staff_id']
                svc = request.env.ref('pashumitra_petcare.product_vet_consultation', raise_if_not_found=False)
            if svc:
                vals['service_id'] = svc.id

            # sudo only after server-side ownership & slot validation so portal user can assign staff/resource
            appt = request.env['pashumitra.appointment'].sudo().create(vals)
            return self._safe_redirect('/my/appointments', success=_('Booked %s', appt.name))
        except (AccessError, UserError, ValidationError, ValueError) as exc:
            return self._safe_redirect('/my/appointments/book', error=str(exc))

    @http.route(['/my/appointments/<int:appt_id>/reschedule'], type='http', auth='user', methods=['GET'], website=True)
    def portal_reschedule_appointment_form(self, appt_id, target_date=None, **kw):
        owner = self._get_owner_partner()
        appt = request.env['pashumitra.appointment'].search([
            ('id', '=', appt_id),
            ('owner_id', 'child_of', [owner.id]),
        ], limit=1)
        if not appt or appt.state not in ('draft', 'confirmed'):
            return self._safe_redirect('/my/appointments', error=_('Appointment cannot be rescheduled.'))
        selected_date = target_date or fields.Date.to_string(fields.Date.context_today(request.env.user) + timedelta(days=1))
        slots = request.env['pashumitra.appointment'].get_available_slots(
            selected_date, service_type=appt.service_type, pet_id=appt.pet_id.id
        )
        return request.render('pashumitra_petcare.portal_reschedule_appointment', {
            'appointment': appt,
            'selected_date': selected_date,
            'slots': slots,
            'page_name': 'appointments',
        })

    @http.route(['/my/appointments/<int:appt_id>/reschedule/submit'], type='http', auth='user', methods=['POST'], csrf=True, website=True)
    def portal_reschedule_appointment_submit(self, appt_id, start_utc=None, **post):
        owner = self._get_owner_partner()
        appt = request.env['pashumitra.appointment'].search([
            ('id', '=', appt_id),
            ('owner_id', 'child_of', [owner.id]),
        ], limit=1)
        if not appt or appt.state not in ('draft', 'confirmed'):
            return self._safe_redirect('/my/appointments', error=_('Appointment not found or cannot be rescheduled.'))
        try:
            start_dt = fields.Datetime.to_datetime(start_utc)
            slots = request.env['pashumitra.appointment'].get_available_slots(
                fields.Date.to_date(start_dt), service_type=appt.service_type, pet_id=appt.pet_id.id
            )
            chosen = next((s for s in slots if s['start_utc'] == start_utc), None)
            if not chosen:
                raise UserError(_('Selected slot is no longer available.'))
            vals = {'start_datetime': start_dt, 'resource_id': chosen['resource_id'], 'reminder_sent': False}
            if appt.service_type == 'grooming':
                vals['groomer_id'] = chosen['staff_id']
            else:
                vals['veterinarian_id'] = chosen['staff_id']
            # sudo justified strictly after verifying appt.owner_id belongs to logged-in commercial partner
            appt.sudo().write(vals)
            return self._safe_redirect('/my/appointments', success=_('Rescheduled %s', appt.name))
        except (UserError, ValidationError, ValueError) as exc:
            return self._safe_redirect('/my/appointments', error=str(exc))

    # ------------------------------------------------------------------
    # Boarding Stays
    # ------------------------------------------------------------------
    @http.route(['/my/boarding'], type='http', auth='user', website=True)
    def portal_my_boarding(self, **kw):
        owner = self._get_owner_partner()
        stays = request.env['pashumitra.boarding'].search([
            ('owner_id', 'child_of', [owner.id]),
        ], order='check_in_date desc')
        return request.render('pashumitra_petcare.portal_my_boarding', {
            'stays': stays,
            'page_name': 'boarding',
        })
