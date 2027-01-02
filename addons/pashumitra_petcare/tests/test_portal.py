# -*- coding: utf-8 -*-
from odoo.tests.common import HttpCase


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
