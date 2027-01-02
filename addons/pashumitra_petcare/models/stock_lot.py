# -*- coding: utf-8 -*-
from datetime import timedelta
from odoo import api, fields, models, _
from odoo.exceptions import UserError


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    pashumitra_category = fields.Selection(
        selection=[
            ('medical', 'Medical / Consultation'),
            ('pharmacy', 'Pharmacy / Pet Food'),
            ('grooming', 'Grooming'),
            ('boarding', 'Boarding'),
            ('wellness', 'Package / Wellness'),
        ],
        string='PashuMitra Category',
    )
    is_pharmacy_item = fields.Boolean(
        string='Pharmacy / Pet Food Item',
        default=False,
    )
    wellness_discount_eligible = fields.Boolean(
        string='Eligible for Wellness 10% Discount',
        default=False,
        help='Only products flagged eligible receive the Annual Wellness Plan pharmacy discount.',
    )
    low_stock_threshold = fields.Float(
        string='Low Stock Alert Threshold',
        default=10.0,
        help='Triggers clinic low-stock alerts when on-hand quantity falls to or below this level.',
    )
    low_stock_alert_sent = fields.Boolean(
        string='Low Stock Alert Sent',
        default=False,
        copy=False,
    )

    @api.model
    def _cron_check_low_stock_alerts(self):
        """Notify clinic managers when tracked pharmacy/pet-food items hit threshold (idempotent)."""
        items = self.search([
            ('is_pharmacy_item', '=', True),
            ('is_storable', '=', True),
            ('low_stock_threshold', '>', 0),
        ])
        for tmpl in items:
            if tmpl.qty_available <= tmpl.low_stock_threshold:
                if not tmpl.low_stock_alert_sent:
                    tmpl.message_post(
                        body=_(
                            'LOW STOCK ALERT: "%s" has %s %s on hand (threshold: %s).',
                            tmpl.name, tmpl.qty_available, tmpl.uom_id.name, tmpl.low_stock_threshold,
                        ),
                        subtype_xmlid='mail.mt_note',
                    )
                    tmpl.low_stock_alert_sent = True
            elif tmpl.low_stock_alert_sent:
                # Reset flag once replenished above threshold
                tmpl.low_stock_alert_sent = False


class StockLot(models.Model):
    """Extends stock.lot cleanly on top of Odoo 19's native product_expiry fields
    (expiration_date, alert_date, use_date, removal_date, product_expiry_alert, product_expiry_reminded).
    Does NOT duplicate any existing Odoo expiry column."""
    _inherit = 'stock.lot'

    pashumitra_is_expired = fields.Boolean(
        string='Expired Batch',
        compute='_compute_pashumitra_expiry_flags',
    )
    pashumitra_is_expiring_soon = fields.Boolean(
        string='Expiring Soon (30d)',
        compute='_compute_pashumitra_expiry_flags',
    )
    pashumitra_expiry_alert_logged = fields.Boolean(
        string='Expiry Alert Logged',
        default=False,
        copy=False,
    )

    def _compute_pashumitra_expiry_flags(self):
        now = fields.Datetime.now()
        soon = now + timedelta(days=30)
        for lot in self:
            if lot.expiration_date:
                lot.pashumitra_is_expired = lot.expiration_date < now
                lot.pashumitra_is_expiring_soon = now <= lot.expiration_date <= soon
            else:
                lot.pashumitra_is_expired = False
                lot.pashumitra_is_expiring_soon = False

    @api.model
    def _cron_check_lot_expiry_alerts(self):
        """Log clinic expiry alerts for batches expiring within 30 days or already expired (idempotent)."""
        soon = fields.Datetime.now() + timedelta(days=30)
        lots = self.search([
            ('expiration_date', '!=', False),
            ('expiration_date', '<=', soon),
            ('pashumitra_expiry_alert_logged', '=', False),
        ])
        for lot in lots:
            status = _('EXPIRED') if lot.expiration_date < fields.Datetime.now() else _('EXPIRING SOON')
            lot.message_post(
                body=_(
                    '%s BATCH ALERT: Lot "%s" of "%s" expires on %s (qty on hand: %s).',
                    status, lot.name, lot.product_id.display_name,
                    lot.expiration_date.strftime('%Y-%m-%d'), lot.product_qty,
                ),
                subtype_xmlid='mail.mt_note',
            )
            lot.pashumitra_expiry_alert_logged = True


class StockMove(models.Model):
    _inherit = 'stock.move'

    def _is_outgoing_customer_move(self):
        self.ensure_one()
        return (
            (self.picking_id and self.picking_id.picking_type_code == 'outgoing')
            or self.location_dest_id.usage == 'customer'
        )

    def _check_no_expired_outgoing_lots(self):
        """Hard-block expired lots on outgoing customer deliveries (cannot be bypassed by skip_expired)."""
        now = fields.Datetime.now()
        for move in self:
            if not move._is_outgoing_customer_move():
                continue
            for ml in move.move_line_ids:
                if ml.quantity <= 0:
                    continue
                lot = ml.lot_id
                if lot and lot.expiration_date and lot.expiration_date <= now:
                    raise UserError(_(
                        'Cannot deliver expired lot "%(lot)s" for product "%(product)s" '
                        '(expired on %(date)s). Replace with a valid non-expired batch.',
                        lot=lot.name,
                        product=ml.product_id.display_name,
                        date=lot.expiration_date.strftime('%Y-%m-%d'),
                    ))

    def _action_done(self, cancel_backorder=False):
        self._check_no_expired_outgoing_lots()
        return super()._action_done(cancel_backorder=cancel_backorder)


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    def button_validate(self):
        outgoing = self.filtered(lambda p: p.picking_type_code == 'outgoing')
        if outgoing:
            outgoing.move_ids._check_no_expired_outgoing_lots()
        return super().button_validate()
