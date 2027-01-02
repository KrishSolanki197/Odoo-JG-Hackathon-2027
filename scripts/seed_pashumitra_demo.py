# PASHUMITRA PET CARE - DEMO DATA SEED
# Odoo 19 Community | Hackathon 2027
# Safe ORM-based demo records with duplicate checks.

from datetime import date

company = env.company
marker = "[DEMO-2027]"

def find_or_create(model, domain, values):
    Model = env[model]
    record = Model.search(domain, limit=1)
    if record:
        print("EXISTS:", model, record.id, record.display_name)
        return record
    record = Model.create(values)
    print("CREATED:", model, record.id, record.display_name)
    return record

# 1. Demo owners
Partner = env["res.partner"]

owner1 = find_or_create(
    "res.partner",
    [("email", "=", "demo.rahul2027@example.com")],
    {"name": "Rahul Demo Patel", "email": "demo.rahul2027@example.com", "phone": "+91 9000000001"}
)

owner2 = find_or_create(
    "res.partner",
    [("email", "=", "demo.priya2027@example.com")],
    {"name": "Priya Demo Shah", "email": "demo.priya2027@example.com", "phone": "+91 9000000002"}
)

owner3 = find_or_create(
    "res.partner",
    [("email", "=", "demo.amit2027@example.com")],
    {"name": "Amit Demo Desai", "email": "demo.amit2027@example.com", "phone": "+91 9000000003"}
)

# 2. Demo pets
pet1 = find_or_create(
    "pashumitra.pet",
    [("name", "=", "Max Demo"), ("owner_id", "=", owner1.id)],
    {"name": "Max Demo", "owner_id": owner1.id, "species": "dog", "temperament": "normal"}
)

pet2 = find_or_create(
    "pashumitra.pet",
    [("name", "=", "Luna Demo"), ("owner_id", "=", owner2.id)],
    {"name": "Luna Demo", "owner_id": owner2.id, "species": "cat", "temperament": "calm"}
)

pet3 = find_or_create(
    "pashumitra.pet",
    [("name", "=", "Rocky Demo"), ("owner_id", "=", owner3.id)],
    {"name": "Rocky Demo", "owner_id": owner3.id, "species": "dog", "temperament": "normal"}
)

# 3. Demo staff
vet = find_or_create(
    "pashumitra.staff",
    [("name", "=", "Dr. Meera Shah - Demo")],
    {"name": "Dr. Meera Shah - Demo", "role": "veterinarian",
     "license_number": "DEMO-VET-2027", "specialization": "General Veterinary"}
)

groomer = find_or_create(
    "pashumitra.staff",
    [("name", "=", "Aarav Patel - Demo")],
    {"name": "Aarav Patel - Demo", "role": "groomer",
     "is_senior_groomer": True, "specialization": "Pet Grooming"}
)

caretaker = find_or_create(
    "pashumitra.staff",
    [("name", "=", "Riya Desai - Demo")],
    {"name": "Riya Desai - Demo", "role": "caretaker"}
)

# 4. Existing service products and resources
consult_product = env["product.product"].search(
    [("name", "ilike", "Veterinary Consultation")], limit=1
)
groom_product = env["product.product"].search(
    [("name", "ilike", "Full Grooming")], limit=1
)
boarding_product = env["product.product"].search(
    [("name", "ilike", "Pet Boarding")], limit=1
)
rabies_product = env["product.product"].search(
    [("name", "ilike", "Rabies")], limit=1
)

consult_room = env["pashumitra.clinic.resource"].search(
    [("code", "=", "CR-01")], limit=1
)
grooming_bay = env["pashumitra.clinic.resource"].search(
    [("code", "=", "GB-01")], limit=1
)
dog_kennel = env["pashumitra.kennel"].search(
    [("code", "=", "D-02")], limit=1
)
cat_kennel = env["pashumitra.kennel"].search(
    [("code", "=", "C-01")], limit=1
)

assert consult_product and groom_product and boarding_product and rabies_product, "Required service products missing."
assert consult_room and grooming_bay and dog_kennel and cat_kennel, "Required resources or kennels missing."

# 5. Demo enquiries
enquiry1 = find_or_create(
    "pashumitra.enquiry",
    [("name", "=", marker + " Vet Consultation - Max")],
    {"name": marker + " Vet Consultation - Max", "company_id": company.id,
     "owner_id": owner1.id, "contact_name": owner1.name, "contact_phone": owner1.phone,
     "pet_id": pet1.id, "source": "whatsapp", "service_type": "vet_consultation",
     "requested_service_id": consult_product.id, "enquiry_date": date(2027, 1, 2),
     "stage": "new", "notes": marker + " Training/demo enquiry only."}
)

enquiry2 = find_or_create(
    "pashumitra.enquiry",
    [("name", "=", marker + " Grooming - Rocky")],
    {"name": marker + " Grooming - Rocky", "company_id": company.id,
     "owner_id": owner3.id, "contact_name": owner3.name, "contact_phone": owner3.phone,
     "pet_id": pet3.id, "source": "call", "service_type": "grooming",
     "requested_service_id": groom_product.id, "enquiry_date": date(2027, 1, 2),
     "stage": "contacted", "notes": marker + " Training/demo enquiry only."}
)

enquiry3 = find_or_create(
    "pashumitra.enquiry",
    [("name", "=", marker + " Boarding - Luna")],
    {"name": marker + " Boarding - Luna", "company_id": company.id,
     "owner_id": owner2.id, "contact_name": owner2.name, "contact_phone": owner2.phone,
     "pet_id": pet2.id, "source": "walk_in", "service_type": "boarding",
     "requested_service_id": boarding_product.id, "enquiry_date": date(2027, 1, 2),
     "stage": "qualified", "notes": marker + " Training/demo enquiry only."}
)

# 6. Demo appointments
# Odoo stores datetime in UTC. These are 2:00 PM and 3:30 PM IST on Jan 2.
appointment1 = find_or_create(
    "pashumitra.appointment",
    [("notes", "=", marker + " Veterinary appointment")],
    {"company_id": company.id, "pet_id": pet1.id, "owner_id": owner1.id,
     "service_type": "vet_consultation", "service_id": consult_product.id,
     "start_datetime": "2027-01-02 08:30:00",
     "veterinarian_id": vet.id, "resource_id": consult_room.id,
     "state": "draft", "notes": marker + " Veterinary appointment"}
)

appointment2 = find_or_create(
    "pashumitra.appointment",
    [("notes", "=", marker + " Grooming appointment")],
    {"company_id": company.id, "pet_id": pet3.id, "owner_id": owner3.id,
     "service_type": "grooming", "service_id": groom_product.id,
     "start_datetime": "2027-01-02 10:00:00",
     "groomer_id": groomer.id, "resource_id": grooming_bay.id,
     "state": "draft", "notes": marker + " Grooming appointment"}
)

# 7. Demo consultations - draft only
consultation = find_or_create(
    "pashumitra.consultation",
    [("symptoms", "=", marker + " Demo wellness check")],
    {"pet_id": pet1.id, "owner_id": owner1.id, "appointment_id": appointment1.id,
     "veterinarian_id": vet.id, "visit_date": "2027-01-02 08:50:00",
     "weight_kg": 14.2, "symptoms": marker + " Demo wellness check",
     "examination_notes": "Sample examination data for demonstration.",
     "diagnosis": "Demo record - no real diagnosis.",
     "treatment_notes": "No real treatment. Training record only.",
     "state": "draft"}
)

# 8. Demo scheduled vaccination - not administered
vaccination = find_or_create(
    "pashumitra.vaccination",
    [("notes", "=", marker + " Scheduled demo vaccination")],
    {"pet_id": pet3.id, "owner_id": owner3.id,
     "vaccine_product_id": rabies_product.id,
     "dose_label": "Demo dose",
     "next_due_date": date(2027, 2, 4),
     "state": "scheduled",
     "notes": marker + " Scheduled demo vaccination. Not administered."}
)

# 9. Demo boarding bookings - draft only
boarding1 = find_or_create(
    "pashumitra.boarding",
    [("special_notes", "=", marker + " Demo dog boarding")],
    {"company_id": company.id, "pet_id": pet1.id, "owner_id": owner1.id,
     "kennel_id": dog_kennel.id,
     "check_in_date": date(2027, 1, 5),
     "check_out_date": date(2027, 1, 7),
     "rate_per_night": 800.0,
     "special_diet": "Demo: regular pet food.",
     "special_notes": marker + " Demo dog boarding. Not a real reservation.",
     "state": "draft"}
)

boarding2 = find_or_create(
    "pashumitra.boarding",
    [("special_notes", "=", marker + " Demo cat boarding")],
    {"company_id": company.id, "pet_id": pet2.id, "owner_id": owner2.id,
     "kennel_id": cat_kennel.id,
     "check_in_date": date(2027, 1, 8),
     "check_out_date": date(2027, 1, 10),
     "rate_per_night": 600.0,
     "special_diet": "Demo: regular cat food.",
     "special_notes": marker + " Demo cat boarding. Not a real reservation.",
     "state": "draft"}
)

# 10. Boarding care tasks
for boarding, pet, owner, kennel, caretaker_record, prefix, due in [
    (boarding1, pet1, owner1, dog_kennel, caretaker, "Dog", "2027-01-05 05:00:00"),
    (boarding2, pet2, owner2, cat_kennel, caretaker, "Cat", "2027-01-08 05:00:00"),
]:
    for task_type, suffix in [("feeding", "Feeding"), ("health_check", "Health Check")]:
        task_name = marker + " " + prefix + " " + suffix
        find_or_create(
            "pashumitra.boarding.care.task",
            [("name", "=", task_name)],
            {"name": task_name, "boarding_id": boarding.id,
             "pet_id": pet.id, "kennel_id": kennel.id, "owner_id": owner.id,
             "task_type": task_type, "due_datetime": due,
             "caretaker_id": caretaker_record.id,
             "notes": marker + " Demo care task only."}
        )

# 11. Demo wellness memberships - draft only
package = env["pashumitra.service.package"].search(
    [("id", "=", 2)], limit=1
)
assert package, "Annual Wellness Plan package ID 2 not found."

membership1 = find_or_create(
    "pashumitra.wellness.membership",
    [("notes", "=", marker + " Max wellness membership")],
    {"company_id": company.id, "owner_id": owner1.id, "pet_id": pet1.id,
     "package_id": package.id, "start_date": date(2027, 1, 2),
     "state": "draft", "notes": marker + " Demo membership. Not activated."}
)

membership2 = find_or_create(
    "pashumitra.wellness.membership",
    [("notes", "=", marker + " Luna wellness membership")],
    {"company_id": company.id, "owner_id": owner2.id, "pet_id": pet2.id,
     "package_id": package.id, "start_date": date(2027, 1, 2),
     "state": "draft", "notes": marker + " Demo membership. Not activated."}
)

env.cr.commit()

print("\n========================================")
print("PASHUMITRA DEMO SEED FINISHED")
print("Demo marker:", marker)
print("Existing Bruno and administered Rabies record were preserved.")
print("Demo appointments, boarding and memberships remain in draft.")
print("No invoices or payments were created.")
print("========================================")
