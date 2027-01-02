# -*- coding: utf-8 -*-
"""Enquiry assistant: keyword rules, with an optional AI model on top."""
import json
import logging
import re
from datetime import datetime, time, timedelta

import pytz
import requests

from odoo import fields, models, _
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)
CLINIC_TZ = pytz.timezone('Asia/Kolkata')

# First match wins.
SERVICE_RULES = [
    ('package', r'puppy starter|wellness|annual plan'),
    ('boarding', r'boarding|board my|overnight|kennel'),
    ('grooming', r'groom|bath|haircut|nail'),
    ('vaccination', r'vaccin|booster|rabies|7.in.1'),
    ('pharmacy', r'pet food|tick|flea|buy medicine'),
    ('vet_consultation', r'\bvet\b|doctor|check.?up|sick|fever|itch'),
]
URGENT_RULES = (r'\b(emergency|urgent|bleed|blood|not eating|vomit|poison|accident|hit by|'
                r'seizure|breathing|unconscious|collaps|injur|fracture|swollen)')


def parse_message(text, today):
    """Return (service_type or None, is_urgent, naive IST datetime or None)."""
    low = (text or '').lower()
    urgent = bool(re.search(URGENT_RULES, low))
    service = next((key for key, rx in SERVICE_RULES if re.search(rx, low)), None)
    if urgent:
        service = 'vet_consultation'
    days = None
    if 'day after tomorrow' in low:
        days = 2
    elif re.search(r'\b(tomorrow|kal)\b', low):
        days = 1
    elif re.search(r'\b(today|aaj)\b', low):
        days = 0
    slot = None
    match = re.search(r'\b(1[0-2]|0?[1-9])(?::([0-5]\d))?\s*(am|pm)\b', low)
    if days is not None and match:
        hour = int(match[1]) % 12 + (12 if match[3] == 'pm' else 0)
        slot = datetime.combine(today + timedelta(days=days), time(hour, int(match[2] or 0)))
    return service, urgent, slot


class PashumitraEnquiryAssistant(models.Model):
    _inherit = 'pashumitra.enquiry'

    message_text = fields.Text(string='Customer Message')
    is_urgent = fields.Boolean(string='Urgent', tracking=True)
    suggested_reply = fields.Text(string='Suggested Reply')
    analysis_source = fields.Char(string='Analysed By', readonly=True, copy=False)

    def _ask_ai(self, text):
        """Optional. Returns a dict, or None to rely on the keyword rules."""
        param = self.env['ir.config_parameter'].sudo().get_param
        url, model, key = (param('pashumitra.ai_%s' % n) for n in ('url', 'model', 'key'))
        if not (url and model and key):
            return None
        # Do not send phone numbers or email addresses to the outside service.
        safe = re.sub(r'\S+@\S+|\+?\d[\d \-]{7,}\d', '[hidden]', text)
        prompt = (
            'You sort messages for a pet clinic. Reply with JSON only, with keys '
            '"service_type" (one of vet_consultation, grooming, boarding, vaccination, '
            'package, pharmacy, other), "urgent" (true or false) and "reply" (a short '
            'polite reply for staff to check; no medical advice, prices or promises).')
        try:
            res = requests.post(url, timeout=15, headers={'Authorization': 'Bearer %s' % key}, json={
                'model': model,
                'messages': [{'role': 'system', 'content': prompt},
                             {'role': 'user', 'content': safe}],
            })
            res.raise_for_status()
            content = res.json()['choices'][0]['message']['content']
            data = json.loads(content[content.index('{'):content.rindex('}') + 1])
            return data if isinstance(data, dict) else None
        except (requests.RequestException, ValueError, KeyError, IndexError, TypeError):
            _logger.warning('AI analysis failed, using keyword rules', exc_info=True)
            return None

    def action_analyse_message(self):
        self.ensure_one()
        text = (self.message_text or '').strip()
        if not text:
            raise UserError(_('Paste the customer message first.'))
        today = pytz.UTC.localize(fields.Datetime.now()).astimezone(CLINIC_TZ).date()
        service, urgent, slot = parse_message(text, today)
        ai = self._ask_ai(text)
        reply = None
        if ai:
            valid = dict(self._fields['service_type'].selection)
            if ai.get('service_type') in valid:
                service = ai['service_type']
            # AI can raise urgency but never remove a keyword warning.
            urgent = urgent or ai.get('urgent') is True
            reply = ai.get('reply') if isinstance(ai.get('reply'), str) else None
        if not reply:
            name = self.contact_name or self.owner_id.name or _('there')
            if urgent:
                reply = _('Hello %s, this sounds urgent. Please call us or bring your pet to the clinic now.', name)
            else:
                reply = _('Hello %s, thank you for contacting PashuMitra. We will confirm your booking shortly.', name)
        vals = {
            'is_urgent': urgent,
            'suggested_reply': reply,
            'analysis_source': _('AI model + keyword rules') if ai else _('Keyword rules'),
        }
        if service:
            vals['service_type'] = service
        if slot:
            vals['preferred_datetime'] = CLINIC_TZ.localize(slot).astimezone(pytz.UTC).replace(tzinfo=None)
        if not self.pet_id and self.owner_id:
            pets = self.env['pashumitra.pet'].search([('owner_id', '=', self.owner_id.id)]).filtered(
                lambda p: re.search(r'\b%s\b' % re.escape(p.name), text, re.I))
            if len(pets) == 1:
                vals['pet_id'] = pets.id
        self.write(vals)
        return True
