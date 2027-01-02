# -*- coding: utf-8 -*-
from odoo.exceptions import AccessError
from .common import PashumitraTestCommon


class TestSecurityAccess(PashumitraTestCommon):

    def test_portal_user_isolated_to_own_pets(self):
        portal_group = self.env.ref('base.group_portal')
        portal_user_a = self.env['res.users'].create({
            'name': 'Portal Owner A',
            'login': 'portal_a_test',
            'partner_id': self.owner_a.id,
            'group_ids': [(6, 0, [portal_group.id])],
        })
        pets_a = self.env['pashumitra.pet'].with_user(portal_user_a).search([])
        self.assertIn(self.dog_calm, pets_a)
        self.assertNotIn(self.cat_b, pets_a)

        # Cannot read another owner's pet directly
        with self.assertRaises(AccessError):
            self.cat_b.with_user(portal_user_a).read(['name'])

    def test_groomer_cannot_access_medical_consultations(self):
        groomer_group = self.env.ref('pashumitra_petcare.group_pashumitra_groomer')
        groomer_user = self.env['res.users'].create({
            'name': 'Groomer Test User',
            'login': 'groomer_test_u',
            'group_ids': [(6, 0, [groomer_group.id])],
        })
        with self.assertRaises(AccessError):
            self.env['pashumitra.consultation'].with_user(groomer_user).search([])
