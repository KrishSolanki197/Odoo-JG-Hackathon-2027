# -*- coding: utf-8 -*-
from markupsafe import Markup
import pytz

from odoo import fields, models, _

from .dashboard import CLINIC_TZ


class PashuMitraDashboardExtras(models.TransientModel):
    _inherit = 'pashumitra.dashboard'

    today_schedule_html = fields.Html(compute='_compute_extras', sanitize=False)
    revenue_chart_html = fields.Html(compute='_compute_extras', sanitize=False)

    def _compute_extras(self):
        today = pytz.UTC.localize(fields.Datetime.now()).astimezone(CLINIC_TZ).date()
        start, end = self._ist_day_bounds_utc(today)
        appts = self.env['pashumitra.appointment'].search([
            ('start_datetime', '>=', start), ('start_datetime', '<=', end),
            ('state', '!=', 'cancelled'), ('company_id', 'in', self.env.companies.ids),
        ], order='start_datetime', limit=8)
        states = dict(appts._fields['state']._description_selection(self.env))
        # Markup % escapes every value, so names cannot inject HTML.
        rows = Markup('').join(
            Markup('<tr><td><b>%s</b></td><td>%s</td><td>%s</td>'
                   '<td><span class="badge rounded-pill pm_badge">%s</span></td></tr>') % (
                pytz.UTC.localize(a.start_datetime).astimezone(CLINIC_TZ).strftime('%I:%M %p'),
                a.pet_id.name, a.owner_id.name, states.get(a.state))
            for a in appts)
        schedule = (Markup('<table class="table table-hover mb-0"><tbody>%s</tbody></table>') % rows
                    if appts else Markup('<p class="text-muted mb-0">%s</p>') % _('No appointments today.'))
        for rec in self:
            items = [(_('Medical'), rec.rev_medical), (_('Pharmacy'), rec.rev_pharmacy),
                     (_('Grooming'), rec.rev_grooming), (_('Boarding'), rec.rev_boarding),
                     (_('Wellness'), rec.rev_wellness)]
            top = max([value for _label, value in items] + [1.0])
            rec.revenue_chart_html = Markup('').join(
                Markup('<div class="d-flex justify-content-between"><span>%s</span><b>%s %s</b></div>'
                       '<div class="pm_bar mb-3"><div style="width:%s%%"></div></div>') % (
                    label, rec.currency_id.symbol, '{:,.0f}'.format(value),
                    max(0, round(value * 100 / top)))
                for label, value in items)
            rec.today_schedule_html = schedule

    def _new_record_action(self, model):
        return {'type': 'ir.actions.act_window', 'res_model': model,
                'views': [(False, 'form')], 'target': 'current'}

    def action_new_enquiry(self):
        return self._new_record_action('pashumitra.enquiry')

    def action_new_appointment(self):
        return self._new_record_action('pashumitra.appointment')

    def action_new_boarding(self):
        return self._new_record_action('pashumitra.boarding')

    def action_new_pet(self):
        return self._new_record_action('pashumitra.pet')
