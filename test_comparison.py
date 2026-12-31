"""Exercise comparison arithmetic and the Tk dashboard with a temporary engine copy."""

import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from flight_analysis import percentageChange, compareStatistics


class ComparisonTests(unittest.TestCase):
    """Regression checks for flight snapshots, rendering and exports."""
    def test_percentage_change(self):
        """Cover signed, zero and unavailable comparison values."""
        self.assertEqual(percentageChange(125, 100), 25)
        self.assertEqual(percentageChange(75, 100), -25)
        self.assertEqual(percentageChange(0, 100), -100)
        self.assertIsNone(percentageChange(1, 0))
        self.assertIsNone(percentageChange(None, 100))
        self.assertIsNone(percentageChange(100, None))

    def test_dashboard(self):
        """Isolate engine output from the working telemetry in the project directory."""
        import dashboard as d

        self.addCleanup(d.closeApp)
        with tempfile.TemporaryDirectory() as folder, patch.object(d, "baseDir", Path(folder)):
            shutil.copy(Path(__file__).with_name("engine.exe"), folder)
            self.exerciseDashboard(d)

    def exerciseDashboard(self, d):
        """Drive one GUI session through successive flights and mock the save dialogs."""
        from matplotlib.backend_bases import MouseEvent

        def move(slider, value):
            slider.set(value)
            slider.cget("command")(slider.get())

        def run():
            d.runButton.invoke()
            d.app.update()
            self.assertEqual(d.simulationStatusLabel.cget("text"), "Simulation completed")
            self.assertEqual(d.inputStatusLabel.cget("text"), "")
            return d.currentFlight

        d.app.update()
        self.assertEqual(d.saveButton.cget("state"), "disabled")
        self.assertEqual(d.csvButton.cget("state"), "disabled")
        self.assertEqual(d.imageButton.cget("state"), "disabled")
        self.assertEqual(d.clearButton.cget("state"), "disabled")
        first = run()
        callbacks = d.canvas.callbacks.callbacks["motion_notify_event"]
        count = len(callbacks)
        move(d.dragCoefficientSlider, 1)
        self.assertTrue(d.inputStatusLabel.cget("text"))
        d.saveButton.invoke()
        baseline = d.baselineFlight
        self.assertEqual(baseline.parameters.dragCoefficient, 0.5)
        self.assertIsNot(first.telemetry, baseline.telemetry)
        self.assertEqual(d.clearButton.cget("state"), "normal")

        changed = run()
        self.assertLess(changed.statistics.maxAltitude, first.statistics.maxAltitude)
        self.assertFalse(changed.telemetry.equals(first.telemetry))
        self.assertTrue(baseline.telemetry.equals(first.telemetry))
        self.assertEqual(d.statCards["maxAltitude"][1].cget("text_color"), "#FF5555")

        # Hover over separated points on the two altitude curves during descent.
        for line, name in zip(d.axes[0].lines[:2], ("Current", "Baseline")):
            x, y = d.axes[0].transData.transform(line.get_xydata()[1300])
            event = MouseEvent("motion_notify_event", d.canvas, x, y)
            d.canvas.callbacks.process(event.name, event)
            tooltip = d.flightCursor.selections[0].annotation.get_text()
            self.assertIn(name + " flight", tooltip)

        move(d.timeStepSlider, 0.02)
        move(d.simulationDurationSlider, 5)
        short = run()
        self.assertIsNone(short.statistics.apogeeTime)
        self.assertIsNone(short.statistics.flightDuration)
        self.assertIsNone(compareStatistics(first.statistics, short.statistics)["maxAltitude"])
        self.assertIn("N/A", d.statCards["flightDuration"][1].cget("text"))
        for ax in d.axes:
            self.assertEqual(len(ax.lines[0].get_xdata()), len(short.telemetry))
            self.assertEqual(len(ax.lines[1].get_xdata()), len(first.telemetry))

        d.restoreButton.invoke()
        self.assertTrue(d.inputStatusLabel.cget("text"))
        self.assertEqual(d.retrieveGraphValues(), first.parameters)
        self.assertIs(d.baselineFlight, baseline)
        for _ in range(3):
            identical = run()
            self.assertEqual(identical.statistics, first.statistics)
            self.assertEqual(len(callbacks), count)
            self.assertEqual(len(d.fig.legends), 1)
            self.assertEqual(len(d.flightCursor.artists), 6)
            for ax in d.axes:
                self.assertEqual(len(ax.lines), 5)
            for _, label in d.statCards.values():
                self.assertEqual(label.cget("text"), "0.00% vs baseline")
                self.assertTrue(label.winfo_ismapped())

        d.app.geometry("800x520")
        d.app.update()
        self.assertTrue(d.runButton.winfo_ismapped())
        renderer = d.canvas.get_renderer()
        labels = [ax.yaxis.label.get_window_extent(renderer) for ax in d.axes]
        self.assertFalse(labels[0].overlaps(labels[1]))
        self.assertFalse(labels[1].overlaps(labels[2]))
        d.clearButton.invoke()
        d.app.update()
        self.assertIsNone(d.baselineFlight)
        self.assertEqual(d.clearButton.cget("state"), "disabled")
        self.assertEqual(len(d.fig.legends[0].texts), 3)
        self.assertEqual(len(d.flightCursor.artists), 3)
        for ax in d.axes:
            self.assertEqual(len(ax.lines), 4)
        for _, label in d.statCards.values():
            self.assertFalse(label.winfo_ismapped())

        d.rangeSwitch.toggle()
        self.assertEqual(d.retrieveGraphValues(), first.parameters)
        for field, value in [
            ("dryMass", "nan"), ("dryMass", "0"), ("timeStep", "0"),
            ("simulationDuration", "1e9"), ("thrust", "-1"), ("fuelMass", "")
        ]:
            variable = d.extendedValues[field]
            original = variable.get()
            variable.set(value)
            self.assertEqual(d.runButton.cget("state"), "disabled")
            variable.set(original)

        d.saveButton.invoke()
        d.extendedValues["dryMass"].set("50000")
        d.extendedValues["fuelMass"].set("10000")
        d.extendedValues["thrust"].set("1.2e6")
        d.extendedValues["crossSectionalArea"].set("80")
        large = run()
        self.assertEqual(large.parameters.dryMass, 50000)
        self.assertGreater(large.statistics.maxAltitude, 0)
        d.extendedValues["thrust"].set("2e9")
        self.assertEqual(d.retrieveGraphValues().thrust, 2e9)
        csv = d.baseDir / "export.csv"
        png = d.baseDir / "export.png"
        with patch.object(d.filedialog, "asksaveasfilename", side_effect=[csv, png, ""]):
            d.csvButton.invoke()
            d.imageButton.invoke()
            d.csvButton.invoke()
        d.pd.testing.assert_frame_equal(d.pd.read_csv(csv), large.telemetry)
        self.assertEqual(d.plt.imread(png).shape[:2], (1800, 2400))
        d.rangeSwitch.toggle()
        self.assertEqual(d.retrieveGraphValues(), first.parameters)
        d.rangeSwitch.toggle()
        self.assertEqual(d.retrieveGraphValues().thrust, 2e9)
        d.restoreButton.invoke()
        self.assertAlmostEqual(d.retrieveGraphValues().timeStep, 0.01)
