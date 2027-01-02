# 06 – Workflows and Evaluator Demo Script

## Main workflow
Enquiry → Owner/contact → Pet → Service/quotation → Appointment or Boarding → Service delivery → Inventory/medicine use → Invoice → Payment → Follow-up/reporting.

## Workflow 1: New enquiry and appointment
1. Front desk creates/reuses a pet-parent contact.
2. Register one or more pets under the same contact.
3. Record enquiry source and requested service.
4. Convert enquiry without re-entering owner/pet details.
5. Select appointment type and show available staff/resources.
6. Confirm slot only after server-side conflict checks pass.
7. Create a day-before reminder activity/notification.

## Workflow 2: Consultation and vaccine
1. Open pet profile and view allergies, weight history, previous consultations and prescriptions.
2. Create consultation and record symptoms, weight and diagnosis.
3. Add vet-approved prescription lines.
4. Record vaccine administration against correct product/lot.
5. Set next due date and generate reminder.
6. Open the pet's digital health card as the owner/authorized portal user.

## Workflow 3: Grooming and temperament
1. Open pet and confirm temperament.
2. Select grooming service (60 minutes).
3. If pet is anxious/reactive, show only eligible senior groomer(s).
4. Check groomer and grooming bay availability.
5. Confirm appointment and complete grooming service.

## Workflow 4: Boarding
1. Select pet, check-in/out and special care needs.
2. Show compatible dog/cat kennels available for the entire date range.
3. Confirm kennel reservation only after overlap/capacity validation.
4. Record 50% deposit when actually received.
5. Generate care tasks for meals, walks and medicines.
6. Caretaker completes tasks with timestamp/user.
7. Record checkout and remaining payment; release kennel.

## Workflow 5: Pharmacy, stock and billing
1. Select medicine/food product and lot where required.
2. Confirm stock availability and expiry eligibility.
3. Create invoice with clearly categorized lines and configured GST.
4. Register cash/card/UPI payment using appropriate accounting configuration.
5. Validate the stock movement exactly once.
6. Check low-stock/expiry alerts.

## Workflow 6: Owner reporting
Show actual dashboard figures for selected day/week/month: revenue by service, outstanding balances, kennel occupancy, best-selling pharmacy items and enquiry-to-paid-visit conversion.

## 5–6 minute evaluator demo suggestion
- 0:00–0:40: problem and unified dashboard.
- 0:40–1:30: owner with multiple pets and enquiry conversion.
- 1:30–2:20: appointment scheduling, resource conflict rejection and senior groomer restriction.
- 2:20–3:10: consultation, past weight/allergies, prescription and vaccine due card.
- 3:10–4:00: boarding kennel allocation and daily care checklist.
- 4:00–4:50: inventory/lot alert, GST invoice, advance/balance and payment.
- 4:50–5:30: owner KPIs and conversion/revenue dashboard.

Only demonstrate features that are genuinely implemented and verified. If a feature is not complete, do not pretend it works.
