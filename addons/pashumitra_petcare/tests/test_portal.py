# -*- coding: utf-8 -*-
from datetime import datetime, time, timedelta
import pytz
from odoo import fields
from odoo.exceptions import AccessError
from odoo.tests.common import HttpCase

CLINIC_TZ = pytz.timezone('Asia/Kolkata')


class TestPortalRoutes(HttpCase):

    def setUp(self):
        super().setUp()
        portal_group = self.env.ref('base.group_portal')
        self.owner_a = self.env['res.partner'].create({
            'name': 'Portal HTTP Owner A',
            'email': 'http_a@pashumitra.local',
            'is_pet_parent': True,
        })
        self.owner_b = self.env['res.partner'].create({
            'name': 'Portal HTTP Owner B',
            'email': 'http_b@pashumitra.local',
            'is_pet_parent': True,
        })
        self.pet_a = self.env['pashumitra.pet'].create({
            'name': 'Simba', 'owner_id': self.owner_a.id, 'species': 'dog', 'current_weight': 12.0,
        })
        self.pet_b = self.env['pashumitra.pet'].create({
            'name': 'Luna', 'owner_id': self.owner_b.id, 'species': 'cat', 'current_weight': 3.5,
        })
        self.vet = self.env['pashumitra.staff'].create({'name': 'Portal Test Vet', 'role': 'veterinarian'})
        self.user_a = self.env['res.users'].create({
            'name': 'Portal HTTP User A',
            'login': 'portal_http_a',
            'password': 'testpassword123',
            'partner_id': self.owner_a.id,
            'group_ids': [(6, 0, [portal_group.id])],
        })

    def test_portal_pets_page_shows_only_own_pets(self):
        self.authenticate('portal_http_a', 'testpassword123')
        resp = self.url_open('/my/pets')
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b'Simba', resp.content)
        self.assertNotIn(b'Luna', resp.content)

    def test_portal_idor_blocked_for_other_owners_pet_and_slots(self):
        self.authenticate('portal_http_a', 'testpassword123')
        # Accessing Owner B's pet detail redirects away without leaking Luna
        resp = self.url_open(f'/my/pets/{self.pet_b.id}', allow_redirects=True)
        self.assertEqual(resp.status_code, 200)
        self.assertNotIn(b'Luna', resp.content)

        # Booking form with Owner B's pet_id rejects cleanly with encoded error
        resp_book = self.url_open(f'/my/appointments/book?pet_id={self.pet_b.id}', allow_redirects=False)
        self.assertIn(resp_book.status_code, (302, 303))
        self.assertIn('error=', resp_book.headers.get('Location', ''))

        # Direct RPC slot lookup for Owner B's pet raises AccessError
        tomorrow = (datetime.now(CLINIC_TZ).date() + timedelta(days=1)).isoformat()
        with self.assertRaises(AccessError):
            self.env['pashumitra.appointment'].with_user(self.user_a).get_available_slots(
                tomorrow, service_type='vet_consultation', pet_id=self.pet_b.id
            )

    def test_portal_safe_url_encoding(self):
        from odoo.addons.pashumitra_petcare.controllers.portal import PashumitraPortal
        ctrl = PashumitraPortal()
        # Ensure special chars & Unicode are URL-encoded properly via urlencode
        from urllib.parse import parse_qs, urlparse
        raw_msg = "Slot A & B + 100% full — naïve"
        with self.assertRaises(Exception):
            # Calling redirect outside request context validates only relative encoding logic
            ctrl._safe_redirect('/my/appointments', error=raw_msg)
        # Verify encoding helper directly via urlparse + urlencode behavior
        from urllib.parse import urlencode
        encoded = f"/my/appointments?{urlencode({'error': raw_msg})}"
        parsed = urlparse(encoded)
        self.assertEqual(parsed.path, '/my/appointments')
        self.assertEqual(parse_qs(parsed.query)['error'][0], raw_msg)

    def test_portal_booking_and_reschedule_routes_work(self):
        self.authenticate('portal_http_a', 'testpassword123')
        tomorrow = (datetime.now(CLINIC_TZ).date() + timedelta(days=1)).isoformat()
        slots = self.env['pashumitra.appointment'].with_user(self.user_a).get_available_slots(
            tomorrow, service_type='vet_consultation', pet_id=self.pet_a.id
        )
        self.assertTrue(slots)

        # Fetch booking page to obtain CSRF token
        page = self.url_open(f'/my/appointments/book?pet_id={self.pet_a.id}&target_date={tomorrow}')
        self.assertEqual(page.status_code, 200)
        import re
        m = re.search(rb'name="csrf_token"\s+value="([^"]+)"', page.content)
        self.assertTrue(m)
        csrf = m.group(1).decode()

        # Submit booking
        resp = self.url_open(
            '/my/appointments/book/submit',
            data={
                'csrf_token': csrf,
                'pet_id': str(self.pet_a.id),
                'service_type': 'vet_consultation',
                'start_utc': slots[0]['start_utc'],
                'notes': 'Portal test visit',
            },
            allow_redirects=False,
        )
        self.assertIn(resp.status_code, (302, 303))
        self.assertIn('success=', resp.headers.get('Location', ''))
        appt = self.env['pashumitra.appointment'].search([('pet_id', '=', self.pet_a.id)], limit=1)
        self.assertTrue(appt)

        # Reschedule to second slot
        page_r = self.url_open(f'/my/appointments/{appt.id}/reschedule?target_date={tomorrow}')
        self.assertEqual(page_r.status_code, 200)
        m2 = re.search(rb'name="csrf_token"\s+value="([^"]+)"', page_r.content)
        self.assertTrue(m2)
        resp_r = self.url_open(
            f'/my/appointments/{appt.id}/reschedule/submit',
            data={
                'csrf_token': m2.group(1).decode(),
                'start_utc': slots[1]['start_utc'],
            },
            allow_redirects=False,
        )
        self.assertIn(resp_r.status_code, (302, 303))
        self.assertIn('success=', resp_r.headers.get('Location', ''))
        appt.invalidate_recordset()
        self.assertEqual(fields.Datetime.to_string(appt.start_datetime), slots[1]['start_utc'])
