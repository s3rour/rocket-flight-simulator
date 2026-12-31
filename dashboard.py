"""Configure a vertical flight, run the C++ engine and display its sampled results."""

import math
from tkinter import filedialog
import customtkinter as ctk
import subprocess
import sys
import pandas as pd
import matplotlib.pyplot as plt
from dataclasses import dataclass
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from pathlib import Path
from plot_flight import plotFlight, layoutGraphs, exportGraphs
from flight_analysis import FlightStatistics, calculateStatistics, compareStatistics, calculateTWR


@dataclass(frozen=True)
class SimulationParameters:
    """Snapshot of mass (kg), thrust (N), times (s), dimensionless drag and area (m^2)."""
    dryMass: float
    fuelMass: float
    thrust: float
    timeStep: float
    simulationDuration: float
    dragCoefficient: float = 0.5
    crossSectionalArea: float = 0.01


@dataclass(frozen=True)
class FlightResult:
    """Keep the inputs and statistics paired with the DataFrame from one successful run."""
    parameters: SimulationParameters
    telemetry: pd.DataFrame
    statistics: FlightStatistics


baseDir = Path(__file__).resolve().parent
currentFlight = None
baselineFlight = None
flightCursor = None

ctk.set_appearance_mode("dark")
app = ctk.CTk()
app.title("Rocket Flight Simulator")
app.geometry("1200x800")
app.minsize(800, 520)

def createStatCard(parent, title, row, column):
    """Return the value and optional comparison labels for one grid position."""
    statCard = ctk.CTkFrame(
        parent,
        corner_radius=12,
        fg_color="#292929"
    )
    statCard.grid(row=row, column=column, padx=5, pady=5, sticky="nsew")

    titleLabel = ctk.CTkLabel(
        statCard,
        text=title,
        font=("Arial", 13),
        text_color="#A0A0A0"
    )
    titleLabel.pack(pady=(10, 0))

    valueLabel = ctk.CTkLabel(
        statCard,
        text="--",
        font=("Arial",26,"bold"),
        text_color="#56D9ED",
    )
    valueLabel.pack(pady=(0, 4))

    changeLabel = ctk.CTkLabel(statCard, height=18, font=("Arial", 12))
    return valueLabel, changeLabel

sidebar = ctk.CTkFrame(app, fg_color="#292929", corner_radius=12)
sidebar.pack(side="left", fill="y", padx=(10, 0), pady=10)

footer = ctk.CTkFrame(sidebar, fg_color="transparent")
footer.pack(side="bottom", fill="x", padx=16, pady=(0, 10))

class SidebarControls(ctk.CTkScrollableFrame):
    """Allow wheel events over sliders to scroll the surrounding panel."""
    def _check_if_valid_scroll(self, widget):
        # CustomTkinter normally excludes sliders from sidebar scrolling.
        if isinstance(widget, ctk.CTkSlider):
            widget = widget.master
        return super()._check_if_valid_scroll(widget)


controls = SidebarControls(sidebar, width=252, fg_color="transparent")

graphFrame = ctk.CTkFrame(app)
graphFrame.pack(side="right", fill="both", expand=True, padx=10, pady=10)

statsFrame = ctk.CTkFrame(graphFrame)
statsFrame.pack(side="top",fill="x",padx=10,pady=10)
statsFrame.grid_columnconfigure(0, weight=1)
statsFrame.grid_columnconfigure(1, weight=1)

statCards = {
    "maxAltitude": createStatCard(statsFrame, "Maximum Altitude", 0, 0),
    "peakVelocity": createStatCard(statsFrame, "Peak Velocity", 0, 1),
    "apogeeTime": createStatCard(statsFrame, "Time to Apogee", 1, 0),
    "flightDuration": createStatCard(statsFrame, "Flight Duration", 1, 1)
}

plt.style.use("dark_background")
fig, axes = plt.subplots(3, 1, figsize=(9, 7), sharex=True)
canvas = FigureCanvasTkAgg(fig, master=graphFrame)
canvas.get_tk_widget().pack(fill="both", expand=True)
plotFlight(axes)
canvas.mpl_connect("resize_event", lambda event: layoutGraphs(fig, axes))
canvas.draw()


def updateStatistics(statistics, baseline):
    """Show recorded values and color changes by sign, independent of engineering merit."""
    values = {
        "maxAltitude": f"{statistics.maxAltitude:.2f} m",
        "peakVelocity": f"{statistics.peakVelocity:.2f} m/s",
        "apogeeTime": "Not reached" if statistics.apogeeTime is None else f"{statistics.apogeeTime:.2f} s",
        "flightDuration": "Incomplete" if statistics.flightDuration is None else f"{statistics.flightDuration:.2f} s"
    }
    changes = compareStatistics(statistics, baseline) if baseline else None
    for field, (valueLabel, changeLabel) in statCards.items():
        valueLabel.configure(text=values[field])
        if changes is None:
            changeLabel.pack_forget()
            continue

        change = changes[field]
        color = "#A0A0A0"
        if change is None:
            text = "N/A vs baseline"
        elif change == 0:
            text = "0.00% vs baseline"
        else:
            formatted = f"{change:+.2f}" if abs(change) >= 0.01 else f"{change:+.2g}"
            text = f"{formatted}% vs baseline"
            color = "#68D69B" if change > 0 else "#FF5555"
        changeLabel.configure(text=text, text_color=color)
        changeLabel.pack(pady=(0, 5))


def updateGraphs(flight, baseline):
    """Replace curves and statistics together without rereading the shared CSV."""
    global flightCursor
    if flightCursor is not None:
        # Disconnect callbacks before replacing the artists they reference.
        flightCursor.remove()
    flightCursor = plotFlight(
        axes, flight.telemetry, flight.statistics, baseline.telemetry if baseline else None
    )
    updateStatistics(flight.statistics, baseline.statistics if baseline else None)
    canvas.draw()


def saveBaseline():
    """Copy the displayed run so unsimulated edits cannot change its reference inputs."""
    global baselineFlight
    if currentFlight is None:
        return
    # Parameters and statistics are immutable. Only the DataFrame needs a deep copy.
    baselineFlight = FlightResult(
        currentFlight.parameters, currentFlight.telemetry.copy(deep=True), currentFlight.statistics
    )
    clearButton.configure(state="normal")
    updateGraphs(currentFlight, baselineFlight)


def clearBaseline():
    """Remove the reference and redraw the current flight without running the engine."""
    global baselineFlight
    baselineFlight = None
    clearButton.configure(state="disabled")
    if currentFlight is not None:
        updateGraphs(currentFlight, None)


def updateInputStatus():
    """Flag pending or incomplete edits without discarding the last successful flight."""
    try:
        changed = currentFlight is not None and retrieveGraphValues() != currentFlight.parameters
    except ValueError:
        changed = currentFlight is not None
    inputStatusLabel.configure(text="Inputs changed. Run to update." if changed else "")


def retrieveGraphValues():
    """Return active inputs or raise ValueError for invalid extended values.

    The minimum step matches CSV time precision. The sample budget limits GUI work.
    """
    if rangeSwitch.get():
        values = {}
        for field, variable in extendedValues.items():
            try:
                value = float(variable.get())
            except ValueError:
                raise ValueError("Enter a number in each field") from None
            if not math.isfinite(value) or value < 0:
                raise ValueError("Use finite, nonnegative values")
            values[field] = value
        parameters = SimulationParameters(**values)
        if parameters.dryMass == 0:
            raise ValueError("Dry mass must be positive")
        if parameters.timeStep < 0.000001:
            raise ValueError("Minimum time step is 0.000001 s")
        if parameters.simulationDuration < parameters.timeStep:
            raise ValueError("Duration must cover at least one step")
        if parameters.simulationDuration / parameters.timeStep > 500_000:
            raise ValueError("Over 500,000 steps. Increase time step.")
        return parameters

    return standardValues()


def standardValues():
    """Read standard controls, rounding aerodynamic sliders to their displayed increments."""
    return SimulationParameters(
        dryMass=massSlider.get(),
        fuelMass=fuelMassSlider.get(),
        thrust=thrustSlider.get(),
        dragCoefficient=round(dragCoefficientSlider.get(), 2),
        crossSectionalArea=round(crossSectionalAreaSlider.get(), 3),
        timeStep=timeStepSlider.get(),
        simulationDuration=simulationDurationSlider.get()
    )


def runSimulation():
    """Send the active inputs to engine.exe and load its working CSV on success.

    The child runs in the project directory. Its stdout is a human-readable log,
    while stderr provides diagnostics for failed launches.
    """
    global currentFlight
    try:
        graphValues = retrieveGraphValues()
    except ValueError:
        updateTWR()
        return

    # One number per line in main.cpp prompt order, independent of dataclass field order.
    inputs = (
        f"{graphValues.dryMass}\n"
        f"{graphValues.fuelMass}\n"
        f"{graphValues.thrust}\n"
        f"{graphValues.dragCoefficient}\n"
        f"{graphValues.crossSectionalArea}\n"
        f"{graphValues.timeStep}\n"
        f"{graphValues.simulationDuration}\n"
    )

    simulationStatusLabel.configure(
        text="Running simulation...",
        text_color="#E5AC57"
    )

    runButton.configure(state="disabled")
    app.update_idletasks()

    try:
        subprocess.run(
            [str(baseDir / "engine.exe")],
            input=inputs,
            check=True,
            text=True,
            cwd=baseDir,
            stdout=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW,
            stderr=subprocess.PIPE
        )

        telemetry = pd.read_csv(baseDir / "flight_data.csv")
        numeric = telemetry[["Time", "Altitude", "Velocity", "Mass", "Fuel", "Thrust"]]
        if numeric.isna().any().any() or numeric.isin([math.inf, -math.inf]).any().any():
            raise ValueError("Numerical overflow. Reduce inputs or time step.")
        flight = FlightResult(graphValues, telemetry, calculateStatistics(telemetry))
        updateGraphs(flight, baselineFlight)
        currentFlight = flight
        saveButton.configure(state="normal")
        csvButton.configure(state="normal")
        imageButton.configure(state="normal")
        updateInputStatus()

        simulationStatusLabel.configure(
            text="Simulation completed",
            text_color="#68D69B"
        )

    except subprocess.CalledProcessError as e:
        simulationStatusLabel.configure(
            text=f"Simulation failed:\n{e.stderr.strip()}",
            text_color="#FF5555"
        )

    except Exception as e:
        simulationStatusLabel.configure(
            text=f"Error: {e}",
            text_color="#FF5555"
        )

    finally:
        updateTWR()


defaultParameters = SimulationParameters(
    dryMass=8, fuelMass=2, thrust=200, timeStep=0.01, simulationDuration=30
)
sliderDefaults = []
extendedValues = {}
extendedInitialized = False


def setExtendedValues(parameters):
    """Populate entry variables, triggering the same callbacks as keyboard edits."""
    for field, variable in extendedValues.items():
        variable.set(str(getattr(parameters, field)))


def switchRange():
    """Seed extended mode once, then keep independent values for each panel."""
    global extendedInitialized
    if rangeSwitch.get():
        standardPanel.pack_forget()
        extendedPanel.pack(fill="x")
        if not extendedInitialized:
            setExtendedValues(standardValues())
            extendedInitialized = True
    else:
        extendedPanel.pack_forget()
        standardPanel.pack(fill="x")
    updateTWR()
    updateInputStatus()


rangeSwitch = ctk.CTkSwitch(
    sidebar, text="Extended range", command=switchRange, progress_color="#4099A6",
    font=("Arial", 14, "bold"), button_color="#EEEEEE", button_hover_color="#56D9ED"
)
rangeSwitch.pack(anchor="w", padx=16, pady=(16, 4))
controls.pack(fill="both", expand=True, pady=(8, 0))
parameterPanel = ctk.CTkFrame(controls, fg_color="transparent")
parameterPanel.pack(fill="x")
standardPanel = ctk.CTkFrame(parameterPanel, fg_color="transparent")
standardPanel.pack(fill="x")
extendedPanel = ctk.CTkFrame(parameterPanel, fg_color="transparent")


class SidebarSlider(ctk.CTkSlider):
    """Keep the wheel from changing parameters while scrolling past a slider."""
    def _mouse_scroll_event(self, event):
        # Let the wheel event reach the scrollable sidebar without changing the value.
        return None


def createExtendedSlider(field, title, maximum):
    """Link an SI input field to a logarithmic slider. Only slider travel is capped."""
    row = ctk.CTkFrame(extendedPanel, fg_color="transparent")
    row.pack(fill="x", padx=12, pady=(6, 0))
    ctk.CTkLabel(row, text=title, text_color="#D5D5D5").pack(side="left")
    variable = ctk.StringVar()
    extendedValues[field] = variable
    entry = ctk.CTkEntry(row, textvariable=variable, width=110, justify="right")
    entry.pack(side="right")

    # Logarithmic travel keeps both small and large values easy to reach.
    scale = math.log1p(maximum)
    def moveSlider(position):
        value = math.expm1(position * scale)
        variable.set(f"{value:.6g}")

    slider = SidebarSlider(
        extendedPanel, from_=0, to=1, command=moveSlider, height=16,
        border_width=5, button_length=4, fg_color="#505050", progress_color="#4099A6",
        button_color="#56D9ED", button_hover_color="#93EAF5"
    )
    slider.pack(fill="x", padx=10, pady=(4, 6))

    def editValue(*args):
        """Update the thumb without replacing typed values beyond its range."""
        try:
            value = float(variable.get())
            if math.isfinite(value) and value >= 0:
                slider.set(min(1, math.log1p(value) / scale))
        except ValueError:
            pass  # Allow partial numbers while typing.
        updateTWR()
        updateInputStatus()

    variable.trace_add("write", editValue)

createExtendedSlider("dryMass", "Dry mass (kg)", 10_000_000)
createExtendedSlider("fuelMass", "Fuel mass (kg)", 10_000_000)
createExtendedSlider("thrust", "Thrust (N)", 1_000_000_000)
createExtendedSlider("dragCoefficient", "Drag coefficient", 100)
createExtendedSlider("crossSectionalArea", "Frontal area (m?)", 10_000)
createExtendedSlider("timeStep", "Time step (s)", 10)
createExtendedSlider("simulationDuration", "Duration (s)", 86_400)

def createSection(title, parent=standardPanel):
    heading = ctk.CTkLabel(
        parent, text=title, font=("Arial", 15, "bold"), height=22
    )
    heading.pack(anchor="w", padx=12, pady=(12, 8))

def createSlider(title, minimum, maximum, default, valueFormat, steps=None, affectsTWR=False):
    """Build a standard slider and register its value and formatting for reset."""
    row = ctk.CTkFrame(standardPanel, fg_color="transparent")
    row.pack(fill="x", padx=12)
    label = ctk.CTkLabel(row, text=title, height=20, text_color="#D5D5D5")
    label.pack(side="left")
    valueLabel = ctk.CTkLabel(row, text="", height=20, font=("Arial", 13, "bold"))
    valueLabel.pack(side="right")

    def updateValue(value):
        valueLabel.configure(text=valueFormat.format(value))
        updateInputStatus()
        if affectsTWR:
            updateTWR()

    slider = SidebarSlider(
        standardPanel, from_=minimum, to=maximum, number_of_steps=steps,
        command=updateValue, height=16, border_width=5, button_length=4,
        fg_color="#505050", progress_color="#4099A6",
        button_color="#56D9ED", button_hover_color="#93EAF5"
    )
    slider.pack(fill="x", padx=10, pady=(4, 10))
    slider.set(default)
    valueLabel.configure(text=valueFormat.format(slider.get()))
    sliderDefaults.append((slider, valueLabel, default, valueFormat))
    return slider

def restoreDefaults():
    """Reset both input panels without replacing displayed telemetry or the baseline."""
    setExtendedValues(defaultParameters)
    for slider, label, default, valueFormat in sliderDefaults:
        slider.set(default)
        label.configure(text=valueFormat.format(slider.get()))
    updateTWR()
    updateInputStatus()
    simulationStatusLabel.configure(text="Defaults restored", text_color="#A0A0A0")

createSection("Rocket")
massSlider = createSlider("Dry mass", 1, 50, defaultParameters.dryMass, "{:.1f} kg", affectsTWR=True)
fuelMassSlider = createSlider("Fuel mass", 0, 20, defaultParameters.fuelMass, "{:.1f} kg", affectsTWR=True)
thrustSlider = createSlider("Thrust", 0, 1000, defaultParameters.thrust, "{:.0f} N", affectsTWR=True)

createSection("Aerodynamics")
dragCoefficientSlider = createSlider(
    "Drag coefficient", 0, 2, defaultParameters.dragCoefficient, "{:.2f}", steps=200
)
crossSectionalAreaSlider = createSlider(
    "Cross-sectional area", 0.001, 0.1, defaultParameters.crossSectionalArea, "{:.3f} m²", steps=99
)

createSection("Simulation")
timeStepSlider = createSlider("Time step", 0.001, 0.1, defaultParameters.timeStep, "{:.3f} s", steps=99)
simulationDurationSlider = createSlider("Duration", 5, 120, defaultParameters.simulationDuration, "{:.1f} s")

createSection("Flight comparison", controls)
baselineRow = ctk.CTkFrame(controls, fg_color="transparent")
baselineRow.pack(fill="x", padx=10, pady=(0, 10))

def createActionButton(parent, title, command):
    return ctk.CTkButton(
        parent, text=title, command=command, state="disabled", width=108,
        height=32, font=("Arial", 12), fg_color="transparent", hover_color="#393939",
        border_width=1, border_color="#505050", text_color="#56D9ED"
    )

saveButton = createActionButton(baselineRow, "Save as Baseline", saveBaseline)
saveButton.pack(side="left", expand=True, fill="x", padx=(0, 3))
clearButton = createActionButton(baselineRow, "Clear Baseline", clearBaseline)
clearButton.pack(side="right", expand=True, fill="x", padx=(3, 0))


def exportFlight(image):
    """Save the displayed runs as a PNG if image is true, otherwise save current CSV.

    Cancellation leaves the display unchanged. Protect the working file because
    the next simulation truncates it.
    """
    if currentFlight is None:
        return
    extension = ".png" if image else ".csv"
    path = filedialog.asksaveasfilename(
        parent=app, title="Export graphs" if image else "Export telemetry",
        initialfile="flight_telemetry" + extension, defaultextension=extension,
        filetypes=[("PNG image" if image else "CSV telemetry", "*" + extension)]
    )
    if not path:
        return
    try:
        if Path(path).resolve() == (baseDir / "flight_data.csv").resolve():
            raise ValueError("Choose a name other than the simulator's working CSV.")
        if image:
            exportGraphs(path, currentFlight.telemetry, currentFlight.statistics,
                         baselineFlight.telemetry if baselineFlight else None)
        else:
            currentFlight.telemetry.to_csv(path, index=False)
        simulationStatusLabel.configure(text="Export complete", text_color="#68D69B")
    except (OSError, ValueError) as error:
        simulationStatusLabel.configure(text=f"Export failed: {error}", text_color="#FF5555")


createSection("Export", controls)
exportRow = ctk.CTkFrame(controls, fg_color="transparent")
exportRow.pack(fill="x", padx=10, pady=(0, 12))
csvButton = createActionButton(exportRow, "Telemetry CSV", lambda: exportFlight(False))
csvButton.pack(side="left", expand=True, fill="x", padx=(0, 3))
imageButton = createActionButton(exportRow, "Graphs PNG", lambda: exportFlight(True))
imageButton.pack(side="right", expand=True, fill="x", padx=(3, 0))


def updateTWR():
    """Refresh launch eligibility from the active inputs, including partial edits."""
    try:
        graphValues = retrieveGraphValues()
    except ValueError as error:
        twrLabel.configure(text="TWR: --", text_color="#FF5555")
        statusLabel.configure(text=str(error), text_color="#FF5555")
        runButton.configure(state="disabled")
        return

    twr = calculateTWR(
        graphValues.dryMass,
        graphValues.fuelMass,
        graphValues.thrust
    )

    ratio = f"{twr:.2f}" if twr < 1000 else f"{twr:.2g}"
    twrLabel.configure(text=f"TWR: {ratio}")

    if twr > 1 and graphValues.fuelMass > 0:
        color = "#68D69B"
        status = "Ready for launch"
        runButton.configure(state = "normal")
    else:
        color = "#FF5555"
        status = "Cannot lift off"
        runButton.configure(state = "disabled")

    twrLabel.configure(text_color=color)
    statusLabel.configure(text=status, text_color=color)


divider = ctk.CTkFrame(footer, height=1, fg_color="#454545")
divider.pack(fill="x", pady=(0, 10))

launchRow = ctk.CTkFrame(footer, fg_color="transparent")
launchRow.pack(fill="x", pady=(0, 10))
twrLabel = ctk.CTkLabel(launchRow, text="TWR: --", font=("Arial", 15, "bold"))
twrLabel.pack(side="left")
statusLabel = ctk.CTkLabel(launchRow, text="Awaiting Input", wraplength=135)
statusLabel.pack(side="right")

runButton = ctk.CTkButton(
    footer, text="Run Simulation", command=runSimulation, height=38,
    font=("Arial", 14, "bold"), fg_color="#56D9ED", hover_color="#83E3F1",
    text_color="#11292D", text_color_disabled="#45676D"
)
runButton.pack(fill="x")

restoreButton = ctk.CTkButton(
    footer, text="Restore defaults", command=restoreDefaults, height=32,
    fg_color="transparent", hover_color="#393939", border_width=1, border_color="#505050"
)
restoreButton.pack(fill="x", pady=(8, 4))

simulationStatusLabel = ctk.CTkLabel(
    footer, text="Awaiting simulation", text_color="#A0A0A0", font=("Arial", 12), wraplength=220
)
simulationStatusLabel.pack()
inputStatusLabel = ctk.CTkLabel(footer, text="", height=18, font=("Arial", 12), text_color="#E5AC57")
inputStatusLabel.pack()

def closeApp():
    """Disconnect hover callbacks before closing the figure and Tk window."""
    if flightCursor is not None:
        flightCursor.remove()
    plt.close(fig)
    app.quit()
    app.destroy()

app.protocol("WM_DELETE_WINDOW", closeApp)
updateTWR()
if __name__ == "__main__":
    if sys.argv[1:] == ["--smoke-test"]:
        app.withdraw()
        runButton.invoke()
        app.update()
        success = currentFlight is not None and not currentFlight.telemetry.empty
        closeApp()
        sys.exit(0 if success else 1)
    app.mainloop()
