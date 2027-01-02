# -*- coding: utf-8 -*-
from datetime import datetime, time, timedelta
import pytz
from odoo import api, fields, models, _

CLINIC_TZ = pytz.timezone('Asia/Kolkata')


class PashumitraDashboard(models.TransientModel):
    _name = 'pashumitra.dashboard'
    _description = 'PashuMitra Live Management Dashboard'

    name = fields.Char(default='PashuMitra Clinic Dashboard', readonly=True)
    currency_id = fields.Many2one(
        'res.currency',
        default=lambda self: self.env.company.currency_id,
        readonly=True,
    )

    # Financial KPIs (from posted account.move invoices minus credit notes)
    revenue_today = fields.Monetary(string='Revenue Today', compute='_compute_metrics', currency_field='currency_id')
    revenue_week = fields.Monetary(string='Revenue (This Week)', compute='_compute_metrics', currency_field='currency_id')
    revenue_month = fields.Monetary(string='Revenue (This Month)', compute='_compute_metrics', currency_field='currency_id')
    pending_payments = fields.Monetary(string='Pending Receivables', compute='_compute_metrics', currency_field='currency_id')

    # Revenue by service category (current month)
    rev_medical = fields.Monetary(string='Medical Revenue (Month)', compute='_compute_metrics', currency_field='currency_id')
    rev_pharmacy = fields.Monetary(string='Pharmacy Revenue (Month)', compute='_compute_metrics', currency_field='currency_id')
    rev_grooming = fields.Monetary(string='Grooming Revenue (Month)', compute='_compute_metrics', currency_field='currency_id')
    rev_boarding = fields.Monetary(string='Boarding Revenue (Month)', compute='_compute_metrics', currency_field='currency_id')
    rev_wellness = fields.Monetary(string='Wellness Revenue (Month)', compute='_compute_metrics', currency_field='currency_id')

    # Operational KPIs
    appointments_today = fields.Integer(string="Today's Appointments", compute='_compute_metrics')
    appointments_confirmed = fields.Integer(string='Confirmed Upcoming', compute='_compute_metrics')
    dog_kennels_occupied = fields.Integer(string='Dog Kennels Occupied', compute='_compute_metrics')
    dog_kennels_total = fields.Integer(string='Dog Kennels Total', compute='_compute_metrics')
    cat_kennels_occupied = fields.Integer(string='Cat Kennels Occupied', compute='_compute_metrics')
    cat_kennels_total = fields.Integer(string='Cat Kennels Total', compute='_compute_metrics')
    kennel_occupancy_pct = fields.Float(string='Kennel Occupancy (%)', compute='_compute_metrics', digits=(5, 1))

    # Enquiry funnel
    total_enquiries = fields.Integer(string='Total Enquiries', compute='_compute_metrics')
    converted_enquiries = fields.Integer(string='Converted Enquiries', compute='_compute_metrics')
    enquiry_conversion_pct = fields.Float(string='Enquiry Conversion (%)', compute='_compute_metrics', digits=(5, 1))

    # Alerts & Inventory
    upcoming_vaccines_count = fields.Integer(string='Vaccines Due (7 Days)', compute='_compute_metrics')
    overdue_vaccines_count = fields.Integer(string='Overdue Vaccines', compute='_compute_metrics')
    low_stock_count = fields.Integer(string='Low-Stock Items', compute='_compute_metrics')
    expiring_lots_count = fields.Integer(string='Expiring / Expired Batches', compute='_compute_metrics')
    active_memberships_count = fields.Integer(string='Active Wellness Plans', compute='_compute_metrics')
    best_selling_summary = fields.Html(string='Best-Selling Pharmacy Items', compute='_compute_metrics')

    def _ist_day_bounds_utc(self, d):
        start_ist = CLINIC_TZ.localize(datetime.combine(d, time.min))
        end_ist = CLINIC_TZ.localize(datetime.combine(d, time.max))
        return (
            start_ist.astimezone(pytz.UTC).replace(tzinfo=None),
            end_ist.astimezone(pytz.UTC).replace(tzinfo=None),
        )

    def _compute_metrics(self):
        Move = self.env['account.move']
        MoveLine = self.env['account.move.line']
        Appt = self.env['pashumitra.appointment']
        Kennel = self.env['pashumitra.kennel']
        Boarding = self.env['pashumitra.boarding']
        Enquiry = self.env['pashumitra.enquiry']
        Vax = self.env['pashumitra.vaccination']
        Lot = self.env['stock.lot']
        ProductTmpl = self.env['product.template']
        Membership = self.env['pashumitra.wellness.membership']

        now_ist = pytz.UTC.localize(fields.Datetime.now()).astimezone(CLINIC_TZ)
        today = now_ist.date()
        week_start = today - timedelta(days=today.weekday())
        month_start = today.replace(day=1)
        today_start_utc, today_end_utc = self._ist_day_bounds_utc(today)

        # Revenue helper (posted customer invoices minus credit notes)
        month_moves = Move.search([
            ('state', '=', 'posted'),
            ('move_type', 'in', ('out_invoice', 'out_refund')),
            ('invoice_date', '>=', month_start),
            ('invoice_date', '<=', today),
        ])
        rev_today = 0.0
        rev_week = 0.0
        rev_month = 0.0
        for m in month_moves:
            sign = 1.0 if m.move_type == 'out_invoice' else -1.0
            amt = m.amount_total_signed if m.currency_id == self.env.company.currency_id else sign * m.amount_total
            rev_month += amt
            if m.invoice_date and m.invoice_date >= week_start:
                rev_week += amt
            if m.invoice_date == today:
                rev_today += amt

        pending = sum(
            Move.search([
                ('state', '=', 'posted'),
                ('move_type', '=', 'out_invoice'),
                ('payment_state', 'in', ('not_paid', 'partial')),
            ]).mapped('amount_residual')
        )

        # Revenue by service category (current month posted invoice lines)
        cat_totals = {'medical': 0.0, 'pharmacy': 0.0, 'grooming': 0.0, 'boarding': 0.0, 'wellness': 0.0}
        cat_lines = MoveLine._read_group(
            [
                ('move_id.state', '=', 'posted'),
                ('move_id.move_type', 'in', ('out_invoice', 'out_refund')),
                ('move_id.invoice_date', '>=', month_start),
                ('display_type', '=', 'product'),
                ('pashumitra_category', 'in', list(cat_totals.keys())),
            ],
            ['pashumitra_category'],
            ['price_subtotal:sum'],
        )
        for cat, subtotal in cat_lines:
            if cat in cat_totals:
                cat_totals[cat] = subtotal or 0.0

        # Best-selling pharmacy items
        pharm_lines = MoveLine._read_group(
            [
                ('move_id.state', '=', 'posted'),
                ('move_id.move_type', '=', 'out_invoice'),
                ('display_type', '=', 'product'),
                ('pashumitra_category', '=', 'pharmacy'),
                ('product_id', '!=', False),
            ],
            ['product_id'],
            ['quantity:sum', 'price_subtotal:sum'],
            order='quantity:sum desc',
            limit=5,
        )
        if pharm_lines:
            rows = ''.join(
                f"<tr><td>{prod.display_name}</td>"
                f"<td class='text-end'>{qty:.0f}</td>"
                f"<td class='text-end'>{subtotal:,.2f}</td></tr>"
                for prod, qty, subtotal in pharm_lines
            )
            best_html = (
                "<table class='table table-sm table-striped mb-0'>"
                "<thead><tr><th>Product</th><th class='text-end'>Qty Sold</th><th class='text-end'>Revenue</th></tr></thead>"
                f"<tbody>{rows}</tbody></table>"
            )
        else:
            best_html = "<p class='text-muted mb-0'>No posted pharmacy sales recorded yet.</p>"

        # Appointments
        appts_today = Appt.search_count([
            ('start_datetime', '>=', today_start_utc),
            ('start_datetime', '<=', today_end_utc),
            ('state', '!=', 'cancelled'),
        ])
        appts_confirmed = Appt.search_count([('state', '=', 'confirmed')])

        # Kennel occupancy
        dog_total = Kennel.search_count([('species_type', '=', 'dog'), ('active', '=', True)])
        cat_total = Kennel.search_count([('species_type', '=', 'cat'), ('active', '=', True)])
        active_stays = Boarding.search([
            ('state', '=', 'checked_in'),
        ])
        dog_occ = len(active_stays.filtered(lambda b: b.kennel_id.species_type == 'dog').mapped('kennel_id'))
        cat_occ = len(active_stays.filtered(lambda b: b.kennel_id.species_type == 'cat').mapped('kennel_id'))
        total_k = dog_total + cat_total
        occ_pct = round(((dog_occ + cat_occ) / total_k) * 100.0, 1) if total_k else 0.0

        # Enquiry conversion
        total_enq = Enquiry.search_count([])
        conv_enq = Enquiry.search_count([('is_converted', '=', True)])
        conv_pct = round((conv_enq / total_enq) * 100.0, 1) if total_enq else 0.0

        # Vaccines, inventory & memberships
        vax_upcoming = Vax.search_count([
            ('state', 'in', ('scheduled', 'administered')),
            ('next_due_date', '>=', today),
            ('next_due_date', '<=', today + timedelta(days=7)),
        ])
        vax_overdue = Vax.search_count([
            ('state', 'in', ('scheduled', 'administered', 'overdue')),
            ('next_due_date', '<', today),
        ])
        pharm_items = ProductTmpl.search([('is_pharmacy_item', '=', True), ('is_storable', '=', True)])
        low_stock = len(pharm_items.filtered(lambda p: p.qty_available <= p.low_stock_threshold))
        expiring_lots = Lot.search_count([
            ('expiration_date', '!=', False),
            ('expiration_date', '<=', fields.Datetime.now() + timedelta(days=30)),
        ])
        active_mem = Membership.search_count([
            ('state', '=', 'active'),
            ('start_date', '<=', today),
            ('expiry_date', '>=', today),
        ])

        for rec in self:
            rec.revenue_today = rev_today
            rec.revenue_week = rev_week
            rec.revenue_month = rev_month
            rec.pending_payments = pending
            rec.rev_medical = cat_totals['medical']
            rec.rev_pharmacy = cat_totals['pharmacy']
            rec.rev_grooming = cat_totals['grooming']
            rec.rev_boarding = cat_totals['boarding']
            rec.rev_wellness = cat_totals['wellness']
            rec.appointments_today = appts_today
            rec.appointments_confirmed = appts_confirmed
            rec.dog_kennels_occupied = dog_occ
            rec.dog_kennels_total = dog_total
            rec.cat_kennels_occupied = cat_occ
            rec.cat_kennels_total = cat_total
            rec.kennel_occupancy_pct = occ_pct
            rec.total_enquiries = total_enq
            rec.converted_enquiries = conv_enq
            rec.enquiry_conversion_pct = conv_pct
            rec.upcoming_vaccines_count = vax_upcoming
            rec.overdue_vaccines_count = vax_overdue
            rec.low_stock_count = low_stock
            rec.expiring_lots_count = expiring_lots
            rec.active_memberships_count = active_mem
            rec.best_selling_summary = best_html

    def action_open_appointments(self):
        return self.env.ref('pashumitra_petcare.action_pashumitra_appointment').read()[0]

    def action_open_boardings(self):
        return self.env.ref('pashumitra_petcare.action_pashumitra_boarding').read()[0]

    def action_open_enquiries(self):
        return self.env.ref('pashumitra_petcare.action_pashumitra_enquiry').read()[0]

    def action_open_vaccinations_due(self):
        today = fields.Date.context_today(self)
        return {
            'type': 'ir.actions.act_window',
            'name': _('Upcoming & Overdue Vaccinations'),
            'res_model': 'pashumitra.vaccination',
            'view_mode': 'list,form',
            'domain': [
                ('state', 'in', ('scheduled', 'administered', 'overdue')),
                ('next_due_date', '<=', today + timedelta(days=7)),
            ],
        }

    def action_open_expiring_lots(self):
        return {
            'type': 'ir.actions.act_window',
            'name': _('Expiring / Expired Medicine Batches'),
            'res_model': 'stock.lot',
            'view_mode': 'list,form',
            'domain': [
                ('expiration_date', '!=', False),
                ('expiration_date', '<=', fields.Datetime.now() + timedelta(days=30)),
            ],
        }

    def action_open_low_stock(self):
        pharm = self.env['product.template'].search([('is_pharmacy_item', '=', True), ('is_storable', '=', True)])
        low_ids = pharm.filtered(lambda p: p.qty_available <= p.low_stock_threshold).ids
        return {
            'type': 'ir.actions.act_window',
            'name': _('Low-Stock Pharmacy & Pet Food Items'),
            'res_model': 'product.template',
            'view_mode': 'list,form',
            'domain': [('id', 'in', low_ids)],
        }
