# 04 – Database Model Map

This is the proposed logical model map. Confirm field-level details against the final implementation and native Odoo modules before coding.

| Model / native model | Key purpose | Main relationships |
|---|---|---|
| `res.partner` (extend) | Pet parent/contact | One partner → many pets, enquiries, invoices |
| `pashumitra.pet` | One animal profile | Many2one owner; one2many weights, appointments, visits, vaccines, boarding |
| `pashumitra.pet.weight` | Historical measurements | Many2one pet; date, weight, unit, recorded_by |
| `pashumitra.enquiry` | Lead/enquiry pipeline | Many2one owner, optional pet, service/package, converted appointment |
| `pashumitra.staff` | Vet/groomer/caretaker identity and capabilities | Linked to `res.users` and/or `res.partner`; roles and skills |
| `pashumitra.clinic.resource` | Consultation rooms/grooming bay | Resource type, code, active status |
| `pashumitra.appointment` | Booked service slot | Pet, owner, service, staff, optional room/bay, date/time, state |
| `pashumitra.consultation` | Clinical visit | Pet, appointment, vet, symptoms, diagnosis, follow-up |
| `pashumitra.prescription` | Prescription | Consultation, pet, vet, prescription lines |
| `pashumitra.prescription.line` | Medicine and dosage instructions | Prescription, product, dose/frequency/duration as veterinarian-entered values |
| `pashumitra.vaccination` | Vaccine administration and due tracking | Pet, vaccine/product, lot, vet, administered/due dates, certificate |
| `pashumitra.service.package` | Commercial service bundles | Package lines and products/services |
| `pashumitra.service.package.line` | Package components | Package, product/service, quantity and component category |
| `pashumitra.wellness.membership` | Annual plan enrolment | Owner/pet, plan, start/end, state and benefit tracking |
| `pashumitra.kennel` | Physical kennel master | Kennel code, species (dog/cat), active status |
| `pashumitra.boarding` | Date-range kennel stay | Pet, owner, kennel, check-in/out, advance and invoice/payment links |
| `pashumitra.boarding.care.task` | Daily care checklist | Boarding, due datetime, task type, caretaker, completion |

## Native models to reuse
- Owner/contact: `res.partner`.
- User login and permissions: `res.users` and `res.groups`.
- Products/services: `product.template` / `product.product`.
- Stock and movements: `stock.quant`, `stock.move`, `stock.picking` and related standard models.
- Vaccine batch/expiry: native lot/serial tracking (`stock.lot`) and supported expiration fields if the installed modules provide them.
- Invoices: `account.move` and invoice lines.
- Payments: native accounting/payment registration and reconciliation.
- Activities/notifications: `mail.activity`, mail templates and supported portal notifications.

## Key relationship rules
1. A pet has exactly one current owner/contact; one owner may own many pets.
2. A pet's historical weight, consultation and vaccination records must not be overwritten by a new visit.
3. An appointment belongs to one pet and one service; resource/staff assignments depend on service type.
4. A boarding reservation belongs to one pet and one compatible kennel for a date/time interval.
5. A boarding reservation can have many care tasks.
6. A consultation can have one or more prescription records/lines depending on the chosen implementation.
7. Invoices and stock moves must link to actual business operations; avoid manually changing stock quantities as a substitute for stock transactions.
8. A membership must have an active validity period and a defined beneficiary (pet or owner) consistent with policy.

## Concurrency note
Simple overlap searches are not a complete concurrency guarantee: two simultaneous requests may both pass a search before either commits. Implement resource/kennel reservation with transaction-safe protection appropriate to Odoo/PostgreSQL and test overlapping concurrent operations where feasible. Do not claim this is solved by a UI domain alone.
