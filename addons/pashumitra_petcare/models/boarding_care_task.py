# -*- coding: utf-8 -*-
from odoo import fields, models, _
from odoo.exceptions import AccessError, UserError

CARETAKER_ALLOWED_FIELDS = {"photo", "notes"}

PROTECTED_TASK_FIELDS = {
    "is_completed",
    "completed_datetime",
    "completed_by_id",
    "is_cancelled",
}


class PashumitraBoardingCareTask(models.Model):
    _name = "pashumitra.boarding.care.task"
    _description = "Boarding Daily Care Task"
    _inherit = ["mail.thread"]
    _order = "due_datetime asc, id asc"

    name = fields.Char(string="Task", required=True)

    boarding_id = fields.Many2one(
        "pashumitra.boarding",
        string="Boarding Reservation",
        required=True,
        ondelete="cascade",
        index=True,
    )

    pet_id = fields.Many2one(
        related="boarding_id.pet_id",
        string="Pet",
        store=True,
        readonly=True,
    )

    kennel_id = fields.Many2one(
        related="boarding_id.kennel_id",
        string="Kennel",
        store=True,
        readonly=True,
    )

    owner_id = fields.Many2one(
        related="boarding_id.owner_id",
        string="Pet Parent",
        store=True,
        readonly=True,
    )

    task_type = fields.Selection(
        selection=[
            ("feeding", "Feeding"),
            ("walk", "Walk / Exercise"),
            ("medication", "Medication"),
            ("health_check", "Health Check"),
            ("photo_update", "Daily Photo Update"),
        ],
        string="Task Type",
        required=True,
        default="feeding",
    )

    due_datetime = fields.Datetime(
        string="Scheduled Time",
        required=True,
        index=True,
    )

    caretaker_id = fields.Many2one(
        "pashumitra.staff",
        string="Assigned Caretaker",
        domain="[('role', 'in', ('caretaker', 'veterinarian')), ('active', '=', True)]",
        tracking=True,
    )

    is_completed = fields.Boolean(
        string="Completed",
        default=False,
        tracking=True,
    )

    is_cancelled = fields.Boolean(
        string="Cancelled",
        default=False,
        tracking=True,
    )

    completed_datetime = fields.Datetime(
        string="Completed At",
        readonly=True,
    )

    completed_by_id = fields.Many2one(
        "res.users",
        string="Completed By",
        readonly=True,
    )

    photo = fields.Image(
        string="Daily Update Photo",
        max_width=1280,
        max_height=1280,
    )

    notes = fields.Text(string="Instructions / Care Notes")

    # ---------------------------------------------------------
    # ACCESS CONTROL
    # ---------------------------------------------------------

    def _is_manager_or_system(self):
        return (
            self.env.su
            or self.env.user.has_group("pashumitra_petcare.group_pashumitra_manager")
            or self.env.user.has_group("pashumitra_petcare.group_pashumitra_admin")
        )

    def _check_task_authorization(
        self,
        vals=None,
        allow_completion_action=False,
    ):
        """
        Enforce backend authorization.

        Caretakers can update only their assigned tasks.
        Completion audit fields are controlled by action methods.
        Managers and administrators retain full access.
        """

        if self._is_manager_or_system():
            return

        user = self.env.user

        is_caretaker = user.has_group("pashumitra_petcare.group_pashumitra_caretaker")

        is_vet = user.has_group("pashumitra_petcare.group_pashumitra_vet")

        is_front_desk = user.has_group("pashumitra_petcare.group_pashumitra_front_desk")

        for rec in self:

            assigned_to_user = bool(
                rec.caretaker_id and rec.caretaker_id.user_id == user
            )

            # Only managers and administrators can cancel tasks.
            if vals and "is_cancelled" in vals:
                raise AccessError(
                    _(
                        "Only Clinic Managers or Administrators "
                        "may cancel or uncancel care tasks."
                    )
                )

            protected_fields = PROTECTED_TASK_FIELDS - {"is_cancelled"}

            if vals and protected_fields.intersection(vals):

                # Direct ORM writes cannot change completion details.
                if not allow_completion_action:
                    raise AccessError(
                        _(
                            "Use the Complete or Reopen action "
                            "to change task completion details."
                        )
                    )

                # Completion actions are allowed to change only
                # the completion status, never audit fields directly.
                if set(vals) - {"is_completed"}:
                    raise AccessError(
                        _(
                            "Completion audit fields are "
                            "managed automatically by the system."
                        )
                    )

                if not (
                    assigned_to_user
                    or (
                        is_vet
                        and rec.task_type
                        in (
                            "medication",
                            "health_check",
                        )
                    )
                ):
                    raise AccessError(
                        _(
                            "You are not authorized to change "
                            'completion state on task "%s".',
                            rec.name,
                        )
                    )

            # Caretaker-specific restrictions.
            if is_caretaker and not (is_vet or is_front_desk):

                if not assigned_to_user:
                    raise AccessError(
                        _(
                            "You can only update or complete "
                            'care tasks assigned to you ("%s").',
                            rec.name,
                        )
                    )

                if vals:
                    allowed_fields = set(CARETAKER_ALLOWED_FIELDS)

                    if allow_completion_action:
                        allowed_fields.add("is_completed")

                    if set(vals) - allowed_fields:
                        raise AccessError(
                            _(
                                "Caretakers cannot modify task "
                                "assignment, schedule, or audit fields "
                                'on "%s".',
                                rec.name,
                            )
                        )

    # ---------------------------------------------------------
    # BOARDING VALIDATION
    # ---------------------------------------------------------

    def _check_boarding_active(self):
        for rec in self:

            if rec.is_cancelled or rec.boarding_id.state == "cancelled":
                raise UserError(
                    _(
                        'Cannot modify or complete care task "%s" '
                        "because its boarding reservation is cancelled.",
                        rec.name,
                    )
                )

    # ---------------------------------------------------------
    # WRITE PROTECTION
    # ---------------------------------------------------------

    def write(self, vals):

        self._check_task_authorization(vals=vals)

        if not self._is_manager_or_system():

            if vals.get("is_completed") or "completed_datetime" in vals:
                self._check_boarding_active()

        elif vals.get("is_completed"):

            self._check_boarding_active()

        return super().write(vals)

    # ---------------------------------------------------------
    # COMPLETE TASK
    # ---------------------------------------------------------

    def action_mark_completed(self):
        """
        Complete a task manually.

        The completion timestamp and responsible user are
        generated automatically.
        """

        self._check_task_authorization(
            vals={"is_completed": True},
            allow_completion_action=True,
        )

        self._check_boarding_active()

        now = fields.Datetime.now()

        for rec in self:

            if rec.is_completed:
                raise UserError(
                    _(
                        'Task "%s" is already marked completed.',
                        rec.name,
                    )
                )

            # Controlled internal write bypasses the public write
            # authorization override. The action has already
            # performed the authorization and boarding checks.
            super(PashumitraBoardingCareTask, rec).write(
                {
                    "is_completed": True,
                    "completed_datetime": now,
                    "completed_by_id": self.env.uid,
                }
            )

    # ---------------------------------------------------------
    # REOPEN TASK
    # ---------------------------------------------------------

    def action_reopen(self):

        self._check_task_authorization(
            vals={"is_completed": False},
            allow_completion_action=True,
        )

        self._check_boarding_active()

        for rec in self:

            super(PashumitraBoardingCareTask, rec).write(
                {
                    "is_completed": False,
                    "completed_datetime": False,
                    "completed_by_id": False,
                }
            )
