# -*- coding: utf-8 -*-
from .common import PashumitraTestCommon


class TestDashboard(PashumitraTestCommon):

    def test_dashboard_metrics_use_live_records(self):
        dash = self.env['pashumitra.dashboard'].create({})
        self.assertEqual(dash.dog_kennels_total, 8)
        self.assertEqual(dash.cat_kennels_total, 4)
        self.assertGreaterEqual(dash.enquiry_conversion_pct, 0.0)
        self.assertLessEqual(dash.enquiry_conversion_pct, 100.0)
        self.assertTrue(dash.best_selling_summary)
