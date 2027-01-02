# -*- coding: utf-8 -*-
{
    'name': 'PashuMitra Pet Care',
    'version': '19.0.1.0.0',
    'category': 'Services/Healthcare',
    'summary': 'Pet Care & Veterinary Clinic Management System for Ahmedabad Clinic Operations',
    'description': """
PashuMitra – Pet Care & Veterinary Clinic Management System
===========================================================
Complete Odoo 19 Community application for managing:
- Pet parents (res.partner extension), pets, weight history, documents & digital health cards
- Multi-channel enquiries (Call, Walk-in, WhatsApp) with duplicate-free conversion
- Conflict-free appointment scheduling (20-min vet consults, 60-min grooming, 9 AM–8 PM IST)
- Staff roster, unavailability windows, and senior-groomer routing for anxious/reactive dogs
- Clinic resources (2 consultation rooms, 1 grooming bay)
- Veterinary consultations, prescriptions, and independent vaccination due-date tracking
- Service packages (Puppy Starter Pack, Annual Wellness Plan) & memberships (10% pharmacy discount)
- Separate dog (D-01–D-08) and cat (C-01–C-04) boarding kennels with daily care checklists
- Standard Odoo inventory & lot expiry alerts (reusing product_expiry)
- Standard Odoo sales, invoicing, GST taxes, cash/card/UPI payments & 50% boarding advance
- Live management dashboard & authenticated pet-parent portal
    """,
    'author': 'PashuMitra Team – Odoo x JG University Hackathon 2027',
    'website': 'https://github.com/KrishSolanki197/Odoo-JG-Hackathon-2027',
    'license': 'LGPL-3',
    'depends': [
        'base',
        'web',
        'contacts',
        'mail',
        'crm', 
        'product',
        'stock',
        'product_expiry',
        'account',
        'sale_management',
        'sale_stock',
        'portal',
        'l10n_in', 
    ],
    'data': [
        # Security (groups -> ACLs -> record rules)
        'security/pashumitra_groups.xml',
        'security/ir.model.access.csv',
        'security/pashumitra_record_rules.xml',

        # Master & reference data
        'data/sequence_data.xml',
        'data/clinic_resources.xml',
        'data/service_products.xml',
        'data/mail_templates.xml',
        'data/scheduled_actions.xml',

        # Wizards (referenced by actions/buttons in views)
        'wizard/appointment_reschedule_wizard_views.xml',
        'wizard/boarding_checkout_wizard_views.xml',

        # Reports (referenced by buttons/actions in views & portal)
        'report/pet_health_card_report.xml',
        'report/pet_health_card_templates.xml',

        # Backend views
        'views/pet_weight_views.xml',
        'views/vaccination_views.xml',
        'views/prescription_views.xml',
        'views/consultation_views.xml',
        'views/appointment_views.xml',
        'views/enquiry_views.xml',
        'views/staff_views.xml',
        'views/clinic_resource_views.xml',
        'views/service_package_views.xml',
        'views/wellness_membership_views.xml',
        'views/kennel_views.xml',
        'views/boarding_care_task_views.xml',
        'views/boarding_views.xml',
        'views/pet_views.xml',
        'views/res_partner_views.xml',
        'views/sale_order_views.xml',
        'views/account_move_views.xml',
        'views/stock_views.xml',
        'views/dashboard_views.xml',
        'views/menu_views.xml',

        # Customer portal templates
        'views/portal_templates.xml',
    ],
    'demo': [
        'demo/demo_data.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'pashumitra_petcare/static/src/scss/pashumitra_backend.scss',
        ],
    },
    'installable': True,
    'application': True,
    'auto_install': False,
}
