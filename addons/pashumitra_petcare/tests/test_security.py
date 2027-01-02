# -*- coding: utf-8 -*-
from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError

from .common import PashumitraTestCommon


class TestSecurityAccess(PashumitraTestCommon):

    def test_portal_user_isolated_to_own_pets(self):
        portal_group = self.env.ref("base.group_portal")

        portal_user_a = self.env["res.users"].create(
            {
                "name": "Portal Owner A",
                "login": "portal_a_test",
                "partner_id": self.owner_a.id,
                "group_ids": [(6, 0, [portal_group.id])],
            }
        )

        pets_a = self.env["pashumitra.pet"].with_user(portal_user_a).search([])

        self.assertIn(self.dog_calm, pets_a)
        self.assertNotIn(self.cat_b, pets_a)

        # Cannot read another owner's pet directly
        with self.assertRaises(AccessError):
            self.cat_b.with_user(portal_user_a).read(["name"])

    def test_portal_appointment_orm_write_create_blocked(self):
        portal_group = self.env.ref("base.group_portal")

        portal_user_a = self.env["res.users"].create(
            {
                "name": "Portal Appt Block User",
                "login": "portal_appt_blk",
                "partner_id": self.owner_a.id,
                "group_ids": [(6, 0, [portal_group.id])],
            }
        )

        ap = self.env["pashumitra.appointment"].create(
            {
                "pet_id": self.dog_calm.id,
                "owner_id": self.owner_a.id,
                "service_type": "vet_consultation",
                "start_datetime": self.ist_to_utc(2, 10, 0),
                "veterinarian_id": self.vet_1.id,
                "resource_id": self.room_1.id,
            }
        )

        with self.assertRaises(AccessError):
            ap.with_user(portal_user_a).write(
                {
                    "state": "done",
                }
            )

        with self.assertRaises(AccessError):
            self.env["pashumitra.appointment"].with_user(portal_user_a).create(
                {
                    "pet_id": self.dog_calm.id,
                    "owner_id": self.owner_a.id,
                    "service_type": "vet_consultation",
                    "start_datetime": self.ist_to_utc(2, 11, 0),
                }
            )

    def test_groomer_cannot_access_medical_consultations(self):
        groomer_group = self.env.ref("pashumitra_petcare.group_pashumitra_groomer")

        groomer_user = self.env["res.users"].create(
            {
                "name": "Groomer Test User",
                "login": "groomer_test_u",
                "group_ids": [(6, 0, [groomer_group.id])],
            }
        )

        with self.assertRaises(AccessError):
            self.env["pashumitra.consultation"].with_user(groomer_user).search([])

    def test_caretaker_can_only_update_assigned_tasks(self):

        ct_group = self.env.ref("pashumitra_petcare.group_pashumitra_caretaker")

        mgr_group = self.env.ref("pashumitra_petcare.group_pashumitra_manager")

        user_ct1 = self.env["res.users"].create(
            {
                "name": "Caretaker One",
                "login": "ct_one_test",
                "group_ids": [(6, 0, [ct_group.id])],
            }
        )

        user_ct2 = self.env["res.users"].create(
            {
                "name": "Caretaker Two",
                "login": "ct_two_test",
                "group_ids": [(6, 0, [ct_group.id])],
            }
        )

        user_mgr = self.env["res.users"].create(
            {
                "name": "Manager CT Test",
                "login": "mgr_ct_test",
                "group_ids": [(6, 0, [mgr_group.id])],
            }
        )

        staff_ct1 = self.env["pashumitra.staff"].create(
            {
                "name": "CT Staff 1",
                "role": "caretaker",
                "user_id": user_ct1.id,
            }
        )

        staff_ct2 = self.env["pashumitra.staff"].create(
            {
                "name": "CT Staff 2",
                "role": "caretaker",
                "user_id": user_ct2.id,
            }
        )

        today = fields.Date.context_today(self.env.user)

        boarding = self.env["pashumitra.boarding"].create(
            {
                "pet_id": self.dog_calm.id,
                "owner_id": self.owner_a.id,
                "kennel_id": self.kennel_d1.id,
                "check_in_date": today,
                "check_out_date": today + timedelta(days=2),
            }
        )

        task_ct1 = self.env["pashumitra.boarding.care.task"].create(
            {
                "boarding_id": boarding.id,
                "name": "Meal 1 CT1",
                "task_type": "feeding",
                "due_datetime": self.ist_to_utc(0, 9, 0),
                "caretaker_id": staff_ct1.id,
            }
        )

        task_ct2 = self.env["pashumitra.boarding.care.task"].create(
            {
                "boarding_id": boarding.id,
                "name": "Meal 2 CT2",
                "task_type": "feeding",
                "due_datetime": self.ist_to_utc(0, 18, 0),
                "caretaker_id": staff_ct2.id,
            }
        )

        # -------------------------------------------------
        # 1. Caretaker cannot modify another caretaker's task
        # -------------------------------------------------

        with self.assertRaises(AccessError):
            task_ct2.with_user(user_ct1).write(
                {
                    "notes": "Unauthorized update",
                }
            )

        with self.assertRaises(AccessError):
            task_ct2.with_user(user_ct1).action_mark_completed()

        # -------------------------------------------------
        # 2. Caretaker cannot reassign their own task
        # -------------------------------------------------

        with self.assertRaises(AccessError):
            task_ct1.with_user(user_ct1).write(
                {
                    "caretaker_id": staff_ct2.id,
                }
            )

        # -------------------------------------------------
        # 3. Caretaker can update allowed fields on own task
        # -------------------------------------------------

        task_ct1.with_user(user_ct1).write(
            {
                "notes": "Feeding completed as instructed.",
            }
        )

        self.assertEqual(
            task_ct1.notes,
            "Feeding completed as instructed.",
        )

        # -------------------------------------------------
        # 4. Direct ORM completion must be blocked
        # -------------------------------------------------

        with self.assertRaises(AccessError):
            task_ct1.with_user(user_ct1).write(
                {
                    "is_completed": True,
                }
            )

        # -------------------------------------------------
        # 5. Caretaker cannot manually modify completion time
        # -------------------------------------------------

        with self.assertRaises(AccessError):
            task_ct1.with_user(user_ct1).write(
                {
                    "completed_datetime": fields.Datetime.now(),
                }
            )

        # -------------------------------------------------
        # 6. Caretaker cannot fake completed-by user
        # -------------------------------------------------

        with self.assertRaises(AccessError):
            task_ct1.with_user(user_ct1).write(
                {
                    "completed_by_id": user_ct1.id,
                }
            )

        # -------------------------------------------------
        # 7. Caretaker cannot cancel or uncancel tasks
        # -------------------------------------------------

        with self.assertRaises(AccessError):
            task_ct1.with_user(user_ct1).write(
                {
                    "is_cancelled": True,
                }
            )

        # -------------------------------------------------
        # 8. Assigned caretaker CAN complete own task
        # -------------------------------------------------

        task_ct1.with_user(user_ct1).action_mark_completed()

        self.assertTrue(task_ct1.is_completed)

        self.assertTrue(task_ct1.completed_datetime)

        self.assertEqual(
            task_ct1.completed_by_id,
            user_ct1,
        )

        # -------------------------------------------------
        # 9. Direct ORM reopen must also be blocked
        # -------------------------------------------------

        with self.assertRaises(AccessError):
            task_ct1.with_user(user_ct1).write(
                {
                    "is_completed": False,
                }
            )

        # -------------------------------------------------
        # 10. Assigned caretaker CAN reopen own task
        # -------------------------------------------------

        task_ct1.with_user(user_ct1).action_reopen()

        self.assertFalse(task_ct1.is_completed)
        self.assertFalse(task_ct1.completed_datetime)
        self.assertFalse(task_ct1.completed_by_id)

        # -------------------------------------------------
        # 11. Clinic Manager retains full management access
        # -------------------------------------------------

        task_ct2.with_user(user_mgr).action_mark_completed()

        self.assertTrue(task_ct2.is_completed)

        self.assertTrue(task_ct2.completed_datetime)

        self.assertEqual(
            task_ct2.completed_by_id,
            user_mgr,
        )
