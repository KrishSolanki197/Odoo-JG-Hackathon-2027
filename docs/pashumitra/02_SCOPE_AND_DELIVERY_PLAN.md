# 02 – Scope and Delivery Plan

## Recommended delivery strategy
The brief is broad for an eight-hour virtual round. Build a coherent, demonstrable minimum viable system first. Prefer fewer connected workflows that really work over many disconnected menus. Add enhancements only after core data, security and end-to-end flows are stable.

## P0 – Core demonstrable scope
1. Owner/contact and multi-pet registry.
2. Enquiry capture and conversion to appointment.
3. Appointment booking with staff/room/grooming-bay conflict validation and service duration.
4. Vet consultation record, weight history, prescription and vaccination schedule.
5. Kennel master, date-based boarding reservation and dog/cat capacity protection.
6. Boarding care checklist for feeding, medication and walks.
7. Pharmacy/service products using native Odoo products; invoice/payment integration using native Accounting; stock/lot tracking using native Inventory where installed.
8. Owner dashboard with real figures from records.

## P1 – Important completion
- Pet-parent portal for own pets, bookings and health card.
- Appointment reschedule/cancel workflow and reminders.
- Vaccine due/overdue reminders.
- Low-stock and lot-expiry alerts.
- Wellness membership eligibility and 10% pharmacy discount.
- Boarding advance/balance tracking and checkout flow.
- GST invoice category presentation and payment method reporting.

## P2 – Enhancements if time remains
- Daily boarding photo updates.
- Advanced charts and conversion funnel.
- Additional PDF/Excel reports.
- More advanced calendar presentation and portal polish.

## Suggested eight-hour execution window (adapt to live portal milestones)
- 09:00–09:20: read announced statement, identify constraints and split work.
- 09:20–09:45: freeze architecture, model contracts, file ownership and MVP scope.
- Before 10:00: team leader submits repository link in the portal as instructed by the organiser.
- 09:45–10:15: scaffold module, manifest dependencies, imports, install smoke test.
- 10:15–12:00: owner/pet/enquiry plus appointment/resources.
- 12:00–13:00: consultation, weight history and vaccination.
- 13:00–14:00: kennel/boarding/care tasks.
- 14:00–14:45: inventory/accounting integration and billing.
- 14:45–15:20: dashboard, reminders and essential portal views.
- 15:20–16:00: integration tests, conflict/security tests, repair critical failures; code freeze target.
- 16:00–17:00: full demo rehearsal, final commits/pushes, requested video/submission and buffer, following portal deadlines.

The schedule is a team plan, not an organiser-issued schedule. Follow the live milestone timeline and submission cutoffs shown in the portal/email. If implementation is behind, cut P2 first; do not sacrifice installability, security or core workflow integrity.
