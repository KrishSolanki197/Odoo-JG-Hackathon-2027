# -*- coding: utf-8 -*-
from datetime import date, datetime

from odoo.addons.pashumitra_petcare.models.enquiry_assistant import parse_message
from .common import PashumitraTestCommon


class TestEnquiryAssistant(PashumitraTestCommon):

    def test_rules(self):
        today = date(2027, 1, 2)
        self.assertEqual(
            parse_message('Bath for my dog tomorrow at 4 pm', today),
            ('grooming', False, datetime(2027, 1, 3, 16, 0)))
        self.assertEqual(parse_message('He is bleeding!', today)[:2], ('vet_consultation', True))
        self.assertEqual(parse_message('Hello', today), (None, False, None))

    def test_analyse_button(self):
        enq = self.env['pashumitra.enquiry'].create({
            'owner_id': self.owner_a.id,
            'message_text': 'Need boarding for two nights',
        })
        enq.action_analyse_message()
        self.assertEqual(enq.service_type, 'boarding')
        self.assertTrue(enq.suggested_reply)
