# 03 – Module Architecture and File Map

## Repository layout
- `addons/pashumitra_petcare/`: the one custom Odoo addon.
- `docs/pashumitra/`: requirement analysis, model map, validations, workflow and test plans.

## Odoo addon directories
- `models/`: ORM models and extensions of native Odoo models.
- `security/`: groups, model access CSV and record rules.
- `views/`: backend form/list/kanban/calendar/search views, actions, menus and portal templates.
- `data/`: sequences, configurable service/package data, scheduled actions and mail templates.
- `demo/`: optional demo records only; never required business configuration.
- `wizard/`: short-lived assistant flows such as rescheduling or boarding checkout, only when necessary.
- `controllers/`: authenticated portal routes; keep business logic in models.
- `report/`: QWeb report actions/templates for pet health card or documents.
- `static/src/scss/`: scoped styling.
- `static/src/js/` and `static/src/xml/`: OWL/client assets only where standard views cannot meet the need.
- `static/src/img/`: project assets.
- `tests/`: backend and integration tests.

## Proposed model/file ownership map
### Core records
- `models/res_partner.py`: extend `res.partner` to flag pet-parent contacts and expose related pets, rather than duplicating owner/contact data.
- `models/pet.py`: `pashumitra.pet`; pet identity, owner, species, breed, DOB, temperament, allergies, active status and documents.
- `models/pet_weight_history.py`: append-only weight measurements linked to a pet and date.
- `models/enquiry.py`: enquiry source, owner/pet, requested service, stage, owner and conversion link.
- `models/staff_member.py`: clinic role (vet/groomer/caretaker), user/contact link, senior-groomer flag, active/availability details.
- `models/clinic_resource.py`: consultation rooms and grooming bay/resource definitions.
- `models/appointment.py`: pet, owner, service, start/end, staff, physical resource, state, source and emergency flag.

### Veterinary records
- `models/consultation.py`: visit, symptoms, exam notes, diagnosis, weight measurement, responsible vet and follow-up.
- `models/prescription.py`: prescription header and line models; use controlled product/medicine references where appropriate.
- `models/vaccination.py`: pet, vaccine product/type, administered date, next due date, batch/lot, vet and certificate attachment.

### Services and memberships
- `models/service_package.py`: service package catalogue and commercial rules if required.
- `models/service_package_line.py`: package components/quantities; avoid hardcoding medical schedules in Python.
- `models/wellness_membership.py`: plan enrollment, validity, status and benefits for a pet/owner.

### Boarding
- `models/kennel.py`: kennel code, species type, active flag and operational notes.
- `models/boarding.py`: reservation, pet, dates, assigned kennel, special diet, medication instructions, advance/balance and checkout state.
- `models/boarding_care_task.py`: dated feeding, walk, medication and health-check items with caretaker and completion timestamp.

### Native Odoo integrations
- Prefer native `res.partner` for owners, `product.template`/`product.product` for services and medicines, `stock.lot` and stock moves for tracked medicine batches/quantities, `account.move` and payment registration for invoices/payments, `mail.activity`/mail templates for internal reminders, and `portal` for authenticated pet-parent pages.
- Only add extension files (for example `models/product_template.py`, `models/stock_lot.py`, `models/account_move.py`) when a real missing field or workflow requires it.
- Avoid duplicating stock, invoice, payment or contact models.

### Supporting files to add when coding starts
- Root: `__init__.py`, `__manifest__.py`.
- `models/__init__.py` importing each model in dependency-safe order.
- `security/groups.xml`, `security/ir.model.access.csv`, `security/record_rules.xml`.
- Views: one file per functional area, plus `menu_views.xml` and portal templates if portal is in scope.
- Data: `sequences.xml`, service/product configuration, reminder cron and mail templates as required.
- Tests: `test_pet.py`, `test_enquiry.py`, `test_appointment.py`, `test_vaccination.py`, `test_boarding.py`, `test_inventory_billing.py`, `test_security.py`.

## Dependency policy
Likely native dependencies to evaluate: `base`, `contacts`, `mail`, `product`, `stock`, `account`; add `sale_management`, `portal`, `website` or any other module only if the chosen workflow actually uses it and it is available in the target Odoo 19 Community installation. Do not assume an Enterprise module. Verify each dependency before adding it to the manifest.

## File loading order
In `__manifest__.py`, load security groups before ACL/record rules that refer to them, then data/sequences, then views/actions/menus, then reports and templates as required. Verify all XML IDs exist before references are loaded. Imports in every `__init__.py` must match actual files.
