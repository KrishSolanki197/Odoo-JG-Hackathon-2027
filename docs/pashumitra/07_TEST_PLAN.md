# 07 – Test Plan

Run tests in a disposable development database. Never run hackathon experiments against an important personal/business database.

## Installation checks
- Module is detected from the parent `addons` directory.
- Manifest parses and all declared dependencies are installed in Community edition.
- All Python packages import successfully.
- All XML files parse and load in dependency order.
- ACL CSV model IDs/groups exist.
- Every view field/button/action/External ID exists.
- Module installs and upgrades without traceback.

## Functional tests
### Owner and pet
- Create one owner and two pets.
- Confirm both pets link to the same owner.
- Confirm pet-specific allergies/weight/vaccinations remain separate.
- Confirm duplicate or invalid data is rejected appropriately.

### Enquiry and appointment
- Convert enquiry to appointment without duplicating owner/pet.
- Book two different vets at the same time: allowed if rooms differ and capacity rules allow.
- Book the same vet for overlapping time: reject.
- Book the same consultation room for overlapping time: reject.
- Book same groomer or grooming bay for overlapping time: reject.
- Confirm a 20-minute consultation and 60-minute grooming slot.
- Mark a groomer unavailable and verify new bookings cannot assign them.
- Test reactive pet with non-senior and senior groomers.

### Veterinary and vaccination
- Add a consultation and weight history.
- Confirm earlier weight records remain unchanged.
- Add vaccine administration and next due date.
- Test due/overdue reminders and duplicate-reminder prevention.
- Confirm owner portal cannot see another owner's health card.

### Boarding
- Reserve one dog kennel for a date range.
- Attempt overlapping reservation in same kennel: reject.
- Attempt cat in dog kennel: reject.
- Fill all 8 dog kennels for overlapping dates, attempt ninth: reject.
- Confirm one of four cat kennels remains independently available.
- Confirm care tasks, completion timestamps and caretaker permissions.
- Confirm check-out releases kennel and balance remains accurate.

### Inventory and accounting
- Create lot-tracked vaccine batches and expiry dates.
- Test low-stock and expiry warnings.
- Validate sale/delivery stock reduction exactly once.
- Create invoice with separately categorized lines and configured taxes.
- Register cash/card/UPI payments according to configured journals.
- Test boarding advance and outstanding balance.
- Confirm unpaid amount is not reported as collected revenue.

### Dashboard/security
- Test today/week/month filters and timezone boundaries.
- Verify revenue by service uses posted/defined accounting data.
- Verify conversion metric definition.
- Test each role's read/create/write/delete permissions.
- Attempt direct RPC/URL access to restricted data; access must still be denied.

## Release gate
Do not declare completion until module install/upgrade succeeds, critical P0 flows pass, no critical server error remains, and all team code is pushed to the shared branch.
