import os
import unittest
from datetime import datetime, timezone, timedelta
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
try:
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import QCoreApplication, QEvent
    from ouman_eh203.dashboard import Dashboard, reading_state
except ImportError:
    QApplication = None

@unittest.skipIf(QApplication is None, "Install optional gui extra")
class DashboardTests(unittest.TestCase):
    def test_states(self):
        now = datetime.now(timezone.utc)
        self.assertEqual(reading_state(None, True, now), "waiting")
        self.assertEqual(reading_state((0, now.isoformat()), True, now), "live")
        self.assertEqual(reading_state((None, now.isoformat()), True, now), "missing")
        self.assertEqual(reading_state((20, now.isoformat()), False, now), "stale")
        self.assertEqual(reading_state((20, (now-timedelta(seconds=11)).isoformat()), True, now), "stale")

    def test_dashboard(self):
        app = QApplication.instance() or QApplication([])
        widget = Dashboard()
        try:
            widget.translate("fi")
            widget.begin()
            widget.update_sample(18, -4.1, datetime.now(timezone.utc).isoformat())
            self.assertEqual(widget.rows[18][1].text(), "-4.1 °C")
            self.assertEqual(widget.rows[18][2].text(), "Ajantasainen")
            self.assertEqual(widget.rows[24][2].text(), "Odottaa")
            widget.update_sample(24, 25.1, datetime.now(timezone.utc).isoformat())
            self.assertEqual(widget.rows[24][1].text(), "25.1 °C")
            self.assertEqual(widget.rows[24][2].text(), "Ajantasainen")
            for pid, value, label in ((34, 10.3, "KL paluu LS3 (T10)"), (41, 25.2, "KL paluu LS2 (T11)")):
                widget.update_sample(pid, value, datetime.now(timezone.utc).isoformat())
                self.assertEqual(widget.rows[pid][0].text(), label)
                self.assertEqual(widget.rows[pid][1].text(), f"{value:.1f} °C")
            widget.update_sample("l2_target", 51, datetime.now(timezone.utc).isoformat())
            self.assertEqual(widget.rows["l2_target"][1].text(), "51.0 °C")
            self.assertEqual(widget.rows["l2_target"][2].text(), "Ajantasainen")
            widget.update_sample("t6_free", 30.5, datetime.now(timezone.utc).isoformat())
            self.assertEqual(widget.rows["t6_free"][1].text(), "30.5 °C")
            widget.update_sample("t6_free", None, datetime.now(timezone.utc).isoformat())
            self.assertEqual(widget.rows["t6_free"][2].text(), "Ei anturia tai tuettua reititystä")
            widget.translate("en")
            self.assertEqual(widget.rows[34][0].text(), "District heating return LS3 (T10)")
            widget.translate("fi")
            widget.end()
            self.assertEqual(widget.rows[18][2].text(), "Vanhentunut")
        finally:
            widget.close()
            widget.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
            app.processEvents()
