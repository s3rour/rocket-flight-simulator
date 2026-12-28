"""Render current and optional baseline telemetry on three shared-time axes."""

import mplcursors
from matplotlib.lines import Line2D
from matplotlib.figure import Figure


series = (
    ("Altitude", "m", "cyan"),
    ("Velocity", "m/s", "red"),
    ("Fuel", "kg", "#54ED88")
)
events = (
    ("burnoutTime", "Engine Burnout", "#E5AC57"),
    ("apogeeTime", "Apogee", "#B49AFF"),
    ("flightDuration", "Landing", "#68D69B")
)
baselineColor = "#A1A6AD"


def layoutGraphs(fig, axes):
    """Adapt labels and margins to the available figure size on redraw and resize."""
    # Reserve a fixed physical height for the heading and legend when resizing.
    width, height = fig.get_size_inches()
    compact = height < 4.6
    for ax, (name, unit, _) in zip(axes, series):
        ax.set_title("" if compact else f"{name} vs. Time", fontsize=10, pad=5)
        label = f"{name}\n({unit})" if compact else f"{name} ({unit})"
        ax.set_ylabel(label, fontsize=8 if compact else 9)
    fig.suptitle("Rocket Flight Telemetry", y=1 - 0.05 / height, fontsize=12)
    fig.legends[0].set_bbox_to_anchor((0.5, 1 - 0.28 / height))
    fig.subplots_adjust(
        left=min(0.28, 0.83 / width), right=0.97,
        top=1 - min(0.39, (0.59 if compact else 0.76) / height),
        bottom=min(0.3, 0.46 / height), hspace=0.23 if compact else 0.47
    )


def createEventLegend(fig, comparing=False):
    """Replace the figure legend, including line styles only during comparison."""
    for legend in list(fig.legends):
        legend.remove()
    handles = []
    if comparing:
        handles.extend([
            Line2D([], [], color="cyan", label="Current"),
            Line2D([], [], color=baselineColor, linestyle="--", label="Baseline")
        ])
    for _, title, color in events:
        handles.append(Line2D([], [], color=color, linestyle="--", label=title))
    fig.legend(
        handles=handles, loc="upper center", ncol=len(handles), frameon=False,
        fontsize=8, columnspacing=1, handlelength=1.6, handletextpad=0.4, borderaxespad=0
    )


def drawEventMarker(axes, eventTime, color):
    """Mark a current-flight event in seconds on all axes if it occurred."""
    if eventTime is not None:
        for ax in axes:
            ax.axvline(eventTime, color=color, linestyle="--", linewidth=1.2, alpha=0.7)


def exportGraphs(path, flightData, statistics, baselineData=None):
    """Write a 2400 by 1800 PNG without resizing the dashboard or exporting tooltips."""
    figure = Figure(figsize=(12, 9), dpi=200)
    axes = figure.subplots(3, 1, sharex=True)
    plotFlight(axes, flightData, statistics, baselineData, interactive=False)
    figure.savefig(path, format="png")


def plotFlight(axes, flightData=None, statistics=None, baselineData=None, interactive=True):
    """Draw each DataFrame against its own time column and mark current events.

    Return a cursor for interactive telemetry or None for empty plots and exports.
    The caller must remove the previous cursor before reusing the axes.
    """
    fig = axes[0].figure
    fig.set_facecolor("#292929")
    lines = []
    for ax, (name, _, color) in zip(axes, series):
        ax.clear()
        ax.set_facecolor("#252525")
        ax.set_axisbelow(True)
        ax.grid(True, axis="y", color="gray", alpha=0.25, linestyle="--", linewidth=0.8)
        for spine in ax.spines.values():
            spine.set_color("#474747")
        ax.tick_params(labelsize=8, colors="#CDCDCD")
        if flightData is not None:
            lines.extend(ax.plot(flightData["Time"], flightData[name], color=color, label="Current"))
        if baselineData is not None:
            lines.extend(ax.plot(
                baselineData["Time"], baselineData[name], color=baselineColor,
                linestyle="--", linewidth=1.2, label="Baseline"
            ))

    axes[-1].set_xlabel("Time (s)", fontsize=9)
    if statistics is not None:
        for field, _, color in events:
            drawEventMarker(axes, getattr(statistics, field), color)

    createEventLegend(fig, baselineData is not None)
    layoutGraphs(fig, axes)
    if not lines or not interactive:
        return None

    cursor = mplcursors.cursor(lines, hover=mplcursors.HoverMode.Transient)

    @cursor.connect("add")
    def showTooltip(selection):
        """Identify the selected series using its artist label, even for unequal sample grids."""
        x, y = selection.target
        selection.annotation.draggable(False)
        selection.annotation.set_text(
            f"{selection.artist.get_label()} flight\nTime: {x:.2f} s\nValue: {y:.2f}"
        )
        selection.annotation.get_bbox_patch().set(
            facecolor="#202830", edgecolor=selection.artist.get_color(), alpha=0.95
        )
        selection.annotation.set_color("white")

    return cursor
