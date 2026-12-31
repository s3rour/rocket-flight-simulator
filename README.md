# Rocket Flight Simulator

How much does drag change the peak altitude of a vertical flight? This project pairs a C++ point-mass simulation with a Python desktop dashboard so you can change one input, rerun a flight and compare the trajectories. It also supports numerical experiments such as checking how the integration step affects predicted burnout, apogee and landing times.

The default flight reaches **316.68 m** and returns to the launch elevation after **19.07 s**. These are simulation outputs. The model has not been validated against flight measurements.

![Rocket Flight Simulator Dashboard](dashboard.png)

## Run on 64-bit Windows

Double-click **main.exe** and select **Run Simulation**. You can share just this file. It includes the dashboard, Python libraries and simulation engine. Startup can take a few seconds while Windows unpacks the app into a temporary folder. Use **Telemetry CSV** or **Graphs PNG** to keep results before closing.

## Build from source on Windows

Git ignores executables. If you have a source checkout, create the virtual environment and install the requirements as shown below. To package the app, run these two commands after installing the requirements.

```powershell
.\.venv\Scripts\python.exe -m pip install pyinstaller==6.22.3
.\build-windows.ps1
```

The script builds the engine, packages the app and runs a default flight in the packaged dashboard before replacing `main.exe` in the project root. To distribute a build on GitHub, attach that file to a release.

The dashboard expects `engine.exe` beside `dashboard.py`. The commands below use PowerShell, Git, Python 3.13 with Tk and a C++11 compiler available as `g++` on PATH. The tested setup used Python 3.13.14 and MinGW GCC 6.3.0. A graphical desktop is required for the dashboard and its integration test.

```powershell
git clone https://github.com/s3rour/rocket-flight-simulator.git
cd rocket-flight-simulator
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
g++ -std=c++11 -Wall -Wextra main.cpp Rocket.cpp -o engine.exe
.\.venv\Scripts\python.exe dashboard.py
```

The explicit Python path keeps the packages local without requiring PowerShell activation. If the window fails to open, run `.\.venv\Scripts\python.exe -m tkinter` to check Tk. Rebuild the executable after editing C++ sources. The engine needs write access to its working directory.

## Run an experiment

1. Leave **Extended range** off and select **Restore defaults**. Check the thrust-to-weight ratio (TWR) and launch status. Launch requires fuel and an initial TWR above 1.
2. Select **Run Simulation**. Inspect altitude, velocity and remaining fuel against time. Hover over a curve to identify the flight and read its time and value. Vertical lines mark current-flight burnout, apogee and landing when observed.
3. Select **Save as Baseline**. The dashboard keeps the completed run's inputs, statistics and a copy of its telemetry in memory. Unsaved slider changes do not enter the snapshot.
4. Change only the drag coefficient from 0.50 to 1.00. The pending-input message means the graphs still show the previous run. Run again and compare the solid curves with the dashed gray baseline. Each uses its own time samples.
5. Choose **Telemetry CSV** to save the current flight's eight columns or **Graphs PNG** to save all three plots together at 2400 × 1800 pixels, including any visible baseline. Use a separate filename from `flight_data.csv`, which the engine overwrites. The CSV does not contain the baseline or input configuration.
6. **Clear Baseline** returns to one flight. Saving again replaces the reference. Closing the app discards it. **Restore defaults** resets both input panels and leaves the displayed results in place until the next run.

Comparison cards show $100(x-x_b)/x_b$ for current value $x$ and baseline $x_b$. Green means positive, red negative and gray unchanged or unavailable. A longer flight, for example, is not automatically preferable. A zero denominator or missing event gives **N/A**. Maximum altitude and apogee time require observed descent in both flights, peak velocity requires both burnouts, and duration requires both landings. The raw maximum cards still show the highest samples recorded so far.

### Inputs

| Parameter | Default | Standard slider | Extended slider upper end |
|---|---:|---:|---:|
| Dry mass (kg) | 8 | 1–50 | 10,000,000 |
| Fuel mass (kg) | 2 | 0–20 | 10,000,000 |
| Thrust (N) | 200 | 0–1,000 | 1,000,000,000 |
| Drag coefficient | 0.50 | 0–2 | 100 |
| Cross-sectional area (m²) | 0.010 | 0.001–0.1 | 10,000 |
| Time step (s) | 0.010 | 0.001–0.1 | 10 |
| Duration limit (s) | 30 | 5–120 | 86,400 |

Extended mode starts with the standard values on first use. It adds logarithmic sliders and direct numeric entry, including scientific notation and values above the slider limits. Switching back preserves each panel's settings. Scroll over a slider to move the sidebar, or click and drag to change the value.

Extended inputs must be finite and nonnegative, with positive dry mass, a step of at least 0.000001 s, duration of at least one step and at most 500,000 requested steps. Larger input ranges do not extend the physical validity of the model.

## Physics and integration

The rocket starts at rest at launch elevation. Up is positive. Gravity is constant at $g=9.81$ m/s², air density at $\rho=1.225$ kg/m³ and the fuel consumption rate at $q=0.4$ kg/s. With dry mass $m_d$, remaining fuel $f_n$ and time step $\Delta t$, the engine updates fuel **before** calculating force.

$$
f_{n+1}=\max(0,f_n-q\Delta t), \qquad m_{n+1}=m_d+f_{n+1}
$$

Thrust $T_{n+1}$ equals the input thrust while fuel remains and zero otherwise. A step that exhausts the fuel receives no partial thrust. The launch indicator uses the initial mass.

$$
\mathrm{TWR}_0=\frac{T_0}{(m_d+f_0)g}
$$

Gravity acts downward. The signed quadratic drag force uses the previous velocity $v_n$, dimensionless coefficient $C_d$ and frontal area $A$. The product $v_n|v_n|$ reverses the drag direction on descent.

$$
F_g=-m_{n+1}g, \qquad F_D=-\tfrac{1}{2}\rho C_d A v_n|v_n|
$$

$$
a_n=\frac{T_{n+1}+F_D+F_g}{m_{n+1}}
$$

**Semi-implicit Euler** updates velocity first and uses that new velocity to advance altitude $h$.

$$
v_{n+1}=v_n+a_n\Delta t, \qquad h_{n+1}=h_n+v_{n+1}\Delta t
$$

At or below ground level the engine sets both altitude and velocity to zero. It records the landed sample and stops. Otherwise it runs for the whole steps that fit within the requested duration.

## Simulation results and time-step sensitivity

The default 0.010 s run produced 1,907 samples. Initial TWR was 2.04. Peak upward velocity occurred at 4.99 s and the first disabled-engine sample at 5.00 s.

| Step (s) | Maximum altitude (m) | Peak velocity (m/s) | Apogee time (s) | Landing time (s) |
|---:|---:|---:|---:|---:|
| 0.020 | 315.53 | 60.26 | 10.84 | 19.04 |
| **0.010** | **316.68** | **60.37** | **10.87** | **19.07** |
| 0.005 | 317.25 | 60.42 | 10.88 | 19.09 |

All other inputs were held at their defaults. Successive halvings changed peak altitude by about 1.15 m and 0.57 m. The shrinking change is consistent with first-order convergence in this example. It does not establish accuracy against real flights. For a new configuration, halve the step until the quantities of interest change by less than your chosen tolerance. Check event times as well as peak values. Large steps can skip powered motion or make drag integration unstable.

## Architecture and telemetry

`dashboard.py` launches `engine.exe` synchronously with Python's `subprocess.run`. It sends seven newline-separated values in prompt order, sets the working directory to the project folder, discards the console log and reads diagnostics from stderr on failure. To reproduce the default run without the dashboard, use PowerShell from the project root.

```powershell
"8 2 200 0.5 0.01 0.01 30" | .\engine.exe | Select-Object -Last 6
```

The order is dry mass, fuel mass, thrust, drag coefficient, area, time step and duration. The C++ input stream accepts spaces or newlines. The console requires a finite, positive time step and a finite duration covering at least one step. Like the dashboard, it checks the 500,000-step limit before rounding down to whole steps. Invalid timing inputs produce a message on stderr and exit code 1 without overwriting `flight_data.csv`.

The engine writes one row per completed step, starting at $t=\Delta t$, with six decimal places for numeric columns. After a successful run, pandas loads the CSV. Python derives statistics from those samples rather than parsing the printed summary.

| CSV columns | Meaning |
|---|---|
| `Time`, `Altitude`, `Velocity` | Elapsed seconds, height above launch in m and signed velocity in m/s |
| `Mass`, `Fuel`, `Thrust` | Total mass in kg, remaining fuel in kg and engine force in N |
| `EngineStatus` | Running or Disabled |
| `FlightPhase` | Powered Ascent, Coasting, Descent or Landed |

Burnout is the first disabled sample. Apogee time is the first maximum-altitude sample once descent has been observed. Duration is available only if the final phase is Landed. Peak velocity is the largest signed value, so a fast descent does not increase it.

### Project structure

```text
rocket-flight-simulator/
├── Rocket.h             Rocket state and public interface
├── Rocket.cpp           Fuel, force, integration and phase logic
├── main.cpp             Console input, simulation loop and CSV writer
├── dashboard.py         CustomTkinter controls, process and flight state
├── flight_analysis.py   Event detection, TWR and percentage changes
├── plot_flight.py       Matplotlib curves, mplcursors tooltips and PNG export
├── tests.cpp            C++ assertion suite
├── test_comparison.py   Python unittest and dashboard integration checks
├── requirements.txt     Tested Python package versions
├── .gitignore           Local builds, environments and generated data
└── README.md            Setup, model and experiment notes
```

The build produces `engine.exe` and optionally `tests.exe`. No precomputed CSV is required. Tkinter, pathlib, subprocess and unittest come with the tested Python installation.

## Tests

Build the engine first. Run these commands from the same folder, leaving C++ assertions enabled.

```powershell
g++ -std=c++11 -Wall -Wextra tests.cpp Rocket.cpp -o tests.exe
.\tests.exe
powershell -NoProfile -File .\test_iterations.ps1
.\.venv\Scripts\python.exe -m py_compile dashboard.py flight_analysis.py plot_flight.py test_comparison.py
.\.venv\Scripts\python.exe -m unittest -v test_comparison
```

The C++ suite checks the first integration step, mass and fuel changes, phases, landing, invalid parameters, drag sensitivity and the default altitude regression. The Python tests check comparison arithmetic and drive a real dashboard session with a temporary copy of the executable. They exercise repeated runs, incomplete flights, different sampling intervals, hover events, extended inputs, resets and exports. Save dialogs are mocked. The integration test opens a window and requires a desktop.

## Scope and next steps

- Motion is vertical, with no lift, attitude, wind, horizontal velocity or staging. Extended mode cannot model airplane trajectories.
- Thrust, burn rate, drag coefficient, air density and gravity remain fixed during their applicable phases. Varying thrust does not change propellant flow. The model omits compressibility and engine performance changes.
- Event times are sampled without interpolation. Ground contact erases impact velocity in the final row. Very short burns can end before the first powered sample.
- The UI waits for the engine. Long runs can temporarily block interaction. Concurrent runs in one folder share a working CSV.

Useful next experiments include adding an altitude-dependent density model, integrating measured thrust curves with consistent propellant flow, comparing Euler against a higher-order solver with interpolated events, and adding a second spatial dimension for wind and horizontal motion.
