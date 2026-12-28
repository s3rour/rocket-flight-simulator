"""Derive event times and comparison metrics from time-ordered engine samples."""

from dataclasses import dataclass


@dataclass(frozen=True)
class FlightStatistics:
    """Sampled altitude (m), upward velocity (m/s) and event times (s or None)."""
    maxAltitude: float
    peakVelocity: float
    apogeeTime: float | None
    flightDuration: float | None
    burnoutTime: float | None


def calculateStatistics(flightData):
    """Summarize a nonempty telemetry DataFrame, retaining peaks on truncated runs."""
    maxAltitude, peakTime = retrieveMaxValueAndTime(flightData, "Altitude")
    return FlightStatistics(
        maxAltitude=maxAltitude,
        peakVelocity=flightData["Velocity"].max(),
        apogeeTime=getApogeeTime(flightData, peakTime),
        flightDuration=getLandingTime(flightData),
        burnoutTime=getBurnoutTime(flightData)
    )


def percentageChange(current, baseline):
    """Return signed change in percent, or None for missing values or a zero reference."""
    if current is None or baseline is None or baseline == 0:
        return None
    return (current - baseline) / baseline * 100


def compareStatistics(current, baseline):
    """Map each card to a percentage or None when either flight lacks its event."""
    # Recorded maxima can still change while the flight is in progress.
    altitudeChange = velocityChange = None
    if current.apogeeTime is not None and baseline.apogeeTime is not None:
        altitudeChange = percentageChange(current.maxAltitude, baseline.maxAltitude)
    if current.burnoutTime is not None and baseline.burnoutTime is not None:
        velocityChange = percentageChange(current.peakVelocity, baseline.peakVelocity)

    return {
        "maxAltitude": altitudeChange,
        "peakVelocity": velocityChange,
        "apogeeTime": percentageChange(current.apogeeTime, baseline.apogeeTime),
        "flightDuration": percentageChange(current.flightDuration, baseline.flightDuration)
    }


def retrieveMaxValueAndTime(df, column):
    """Return the maximum of a numeric column and its first sample time in seconds."""
    maximum = df[column].max()
    maxIndex = df[column].idxmax()
    time = df.loc[maxIndex, "Time"]

    return maximum, time

def getBurnoutTime(df):
    """Return the first disabled-engine time in seconds, or None while still powered."""
    burnoutRows = df[df["EngineStatus"] == "Disabled"]

    if not burnoutRows.empty:
        return burnoutRows["Time"].iloc[0]

    return None

def getLandingTime(df):
    """Return final time in seconds only if ground contact ended the flight."""
    if df["FlightPhase"].iloc[-1] == "Landed":
        return df["Time"].iloc[-1]

    return None

def getApogeeTime(df, peakTime):
    """Accept the peak sample time in seconds only after observing descent."""
    if (df["FlightPhase"] == "Descent").any():
        return peakTime


def calculateTWR(dryMass, fuelMass, thrust):
    """Return thrust (N) divided by launch weight (N) for masses in kg.

    Raises ValueError for nonpositive dry mass, negative fuel or negative thrust.
    """
    if (dryMass <= 0 or fuelMass < 0 or thrust < 0):
        raise ValueError("Invalid rocket parameters")

    totalMass = dryMass + fuelMass
    twr = thrust / (totalMass * 9.81)
    return twr
