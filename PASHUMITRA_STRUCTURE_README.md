# PashuMitra – Odoo 19 Community Project Structure

This ZIP contains the **folder structure and planning documents only** for the PashuMitra Pet Care & Veterinary Clinic Management System hackathon solution.

It intentionally does **not** contain application Python/XML implementation yet. The module is therefore **not installable in Odoo yet**. We will add the manifest, Python models, XML views, security rules, data files, portal and tests in the next implementation steps.

## How to use

1. Open your cloned repository: `Odoo-JG-Hackathon-2027`.
2. Extract this ZIP directly into the repository root (merge the `addons` and `docs` folders).
3. Keep the existing root `README.md` and `.gitignore`; this ZIP does not replace them.
4. Review `docs/pashumitra/` before generating code.
5. Commit the structure as a separate Git commit after checking `git status`.

## Odoo add-ons path

The custom module will be located at:

`addons/pashumitra_petcare`

When configured later, Odoo's `addons_path` must include the parent directory:

`<repository-root>/addons`

Do not add `addons/pashumitra_petcare` itself as the parent addons directory.

## Architecture principles

- One focused custom Odoo addon: `pashumitra_petcare`.
- Reuse Odoo's native Contacts, Products, Inventory, Accounting, Mail and Portal functionality where appropriate.
- Do not recreate standard Odoo invoices, products, stock quantities, lots or payments as duplicate custom systems.
- Put business rules in Python ORM models; XML is for views/actions/data/security declarations.
- Apply server-side validation and access controls, not only UI restrictions.
- Keep the solution compatible with Odoo 19 Community; verify optional module dependencies before declaring them.
- The actual dependency list belongs in `__manifest__.py` and must be finalized after confirming installed Community modules and the implemented features.

## Important scope note

The problem statement provides business requirements, but does not specify every policy (GST rates, exact vaccine schedule, consultation price, stock thresholds, cancellation policy, etc.). Document agreed assumptions before implementing them; do not invent medical or tax rules.
