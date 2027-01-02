# 01 – Problem Statement Breakdown

## Product goal
Build one unified Odoo 19 Community application for PashuMitra, an Ahmedabad pet clinic, grooming studio and boarding centre. It must connect the pet parent's journey from enquiry through care/service delivery, boarding (where applicable), inventory consumption and a clear invoice/payment record.

## Business scale and resources from the brief
- Approximately 150 pet families per month.
- 3 veterinarians; 4 groomers.
- 2 consultation rooms; 1 grooming bay.
- 12 boarding kennels: 8 dog kennels and 4 cat kennels.
- Operating window for the described appointment rush: 9:00 AM–8:00 PM.
- Veterinary consultation duration: 20 minutes.
- Grooming session duration: 60 minutes.

## Listed service packages
1. Puppy Starter Pack – ₹4,500: 3 core vaccinations, deworming, 2 vet check-ups and 1 beginner bath.
2. Full Grooming Session – ₹1,500: 60-minute bath, haircut, nail trim and ear cleaning.
3. Annual Wellness Plan – ₹8,000/year: unlimited general consultations, annual booster shots and 10% off pharmacy items.
4. Pet Boarding – ₹900/night: overnight kennel stay, 2 meals, walks and daily photo updates.

## Five end-to-end scenes
### A. Enquiry and family/pet records
Capture enquiries from calls, walk-ins and WhatsApp. Create an owner once; link multiple pets to that owner. Store each pet's species, breed, age/date of birth, weight, allergies, temperament, photo and documents. Convert an enquiry to a booking without re-entering data. Staff must find a pet and see its permitted history quickly.

### B. Appointment rush and resource scheduling
Show available slots; allow pet parents to book/reschedule and receive a day-before reminder. Never double-book the same veterinarian, groomer or consultation room. Respect the single grooming bay. Handle staff absence and emergency walk-ins without silently overwriting confirmed bookings. Only a qualified senior groomer may handle anxious/reactive pets.

### C. Consultation, prescription and vaccinations
The covering vet must see previous weight, allergies and prescriptions. Record symptoms, weight, diagnosis and prescribed medicines. Track vaccine administration and next due dates separately. Alert the front desk and pet parent before a vaccine is overdue. Provide an owner-facing digital health card with only that owner's pet information.

### D. Boarding and stock
Show dog/cat kennel availability by date; avoid overbooking and species mismatch. Record check-in/out, special diet and medication. Create daily feeding/medication/walk checklist tasks and support daily photo updates. Inventory must reflect billed/sold medicines and food. Alert the manager for low stock and expiring vaccine lots.

### E. Billing and management insight
Record consultations, grooming, boarding, wellness plans and pharmacy sales. Support cash, card and UPI payment recording. Boarding often uses 50% advance at booking and the balance at checkout. Produce clear GST invoices with medical/pharmacy items separated from grooming/boarding. Report revenue by service, outstanding balances, kennel occupancy, top-selling products and enquiry-to-paid-visit conversion for today, week and month.

## Unspecified policies – confirm or document assumptions
The brief does not state exact GST rates, exact names/schedule of the 3 core vaccines, consultation price, operating weekdays/holidays, check-in/check-out cutoff times, cancellation/refund rules, stock reorder thresholds, senior groomer identity, or reminder lead times. Do not hardcode invented tax or medical rules. Make these configurable or explicitly document a demo assumption.
