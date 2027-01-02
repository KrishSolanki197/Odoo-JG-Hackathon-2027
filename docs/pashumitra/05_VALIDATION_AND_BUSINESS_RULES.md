# 05 – Validation and Business Rules

Implement validation server-side. UI domains/onchange are usability aids, not security or integrity controls.

## Owner and pet
- Owner/contact is required for a pet.
- One owner may have multiple pets.
- Species must be controlled (at least dog/cat for kennel rules); breed is selected or entered consistently.
- Date of birth cannot be in the future.
- Weight must be positive and store units consistently.
- Preserve weight history; do not overwrite previous measurements.
- Protect allergy, medical and contact information with role-based access.
- Attachments/certificates must be linked to the correct pet and visible only to authorized users/owner.

## Enquiries
- Capture source (call, walk-in, WhatsApp, other), owner, optional pet, request and follow-up.
- Do not create duplicate owners blindly; search/reuse contacts responsibly.
- Conversion must link the existing enquiry, owner, pet and resulting appointment/quotation.
- Prevent duplicate conversion or invalid stage transitions.
- Track lost reason when an enquiry is marked lost, if applicable.

## Appointments and resources
- Start and end datetimes are required; end must be after start.
- Appointment must fall within configured clinic hours (the brief's rush scenario specifies 9 AM–8 PM; make working days configurable).
- Default consultation duration is 20 minutes; full grooming is 60 minutes, based on the brief.
- Prevent overlapping confirmed appointments for the same veterinarian, groomer, consultation room or grooming bay.
- Validate the relevant resource based on appointment type; do not reserve a consultation room for a grooming-only booking unless needed.
- One active groomer absence must remove that staff member from available slots.
- Reactive/anxious pets can only be assigned to a staff member explicitly marked as qualified senior groomer.
- Pet-parent reschedule/cancel must enforce allowed states and any documented notice policy.
- Emergency walk-ins need priority handling without silently deleting confirmed appointments.
- Appointment reminders should be idempotent (do not send duplicate reminders for the same event).

## Consultations and prescriptions
- A consultation must link to a pet and responsible veterinarian.
- Preserve symptoms, examination notes, diagnosis, weight and follow-up as historical records.
- Prescription lines require a product/medicine and veterinarian-entered instructions as appropriate.
- Do not generate dosage/medical recommendations automatically; clinical decisions belong to the vet.
- Restrict diagnosis and prescription changes to authorized clinical roles; log corrections where required.

## Vaccination
- Track vaccine type, pet, administration date, next due date, responsible vet and lot/batch where applicable.
- Next due date must not precede administration date.
- Do not mark a vaccine administered without an actual administration record.
- Track lot expiry and do not use expired lots according to the clinic's approved policy.
- Due/overdue alerts must be generated once per reminder event and sent/visible to the intended recipients.
- Digital health card must show the correct pet's verified vaccine records.

## Boarding and kennel capacity
- Check-in must be before check-out; date/time interval must be positive.
- Kennel species must match pet species (dog kennel for dog, cat kennel for cat).
- Prevent overlapping reservations for the same kennel.
- Enforce physical capacity: 8 dog kennels and 4 cat kennels, preferably through kennel master records rather than hard-coded counters.
- A cancelled reservation must release its kennel; checked-in/occupied reservations must not be released prematurely.
- Check-in/check-out transitions must be valid and idempotent.
- Daily care tasks must be generated for the boarding interval and applicable care plan.
- Only assigned/authorized caretakers can complete relevant tasks.
- Record special diet and morning medication instructions clearly; do not treat a note as proof that a dose was administered.
- Daily photo attachments must link to the correct boarding/pet record and be access-controlled.

## Inventory and expiry
- Reuse native Odoo products, stock moves, lots and stock transactions.
- Track vaccines by lot where needed; lot expiry data must be available in the installed Community module setup or implemented through a justified extension.
- Do not permit negative stock unless explicitly configured and approved.
- Low-stock threshold should be configurable per product/location.
- Expiry alerts should be based on lot expiry and a configurable lead-time.
- Invoice validation/stock delivery must not decrement stock twice.
- Track unit of measure and product category correctly.

## Wellness plan
- Plan validity start/end must be consistent and end after start.
- Benefits apply only while membership is active and within validity.
- Apply 10% pharmacy discount only to eligible pharmacy items; exclude unrelated services unless policy says otherwise.
- Prevent duplicate benefit application to the same invoice line.
- Define whether membership belongs to owner or individual pet; the brief does not specify this.

## Accounting and payments
- Use native Odoo accounting and taxes; do not hardcode GST rates.
- Invoice lines must preserve categories: medical, pharmacy, grooming, boarding, wellness.
- Support payment methods/categorization for cash, card and UPI according to available journals/payment configuration.
- Boarding advance target is 50% of the booking amount when that policy is used; record only money actually received.
- Outstanding = posted invoice amount less reconciled/registered payments and credits, using native accounting semantics.
- Prevent duplicate payment registration and overpayment unless a deliberate credit/refund flow is supported.
- Refund/cancellation and rounding rules must be documented.

## Dashboard and reporting
- All KPIs must derive from actual records, not hardcoded values.
- Respect the current user's record access.
- Define what counts as revenue (for example posted invoices less credit notes) and conversion (paid visit divided by qualified enquiries) before implementation.
- Support today, week and month periods with correct timezone boundaries.
- Handle empty datasets and division by zero.
