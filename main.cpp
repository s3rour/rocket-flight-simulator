/** @file
 * Read one flight configuration and write sampled telemetry to flight_data.csv.
 */
#include <cmath>
#include <iostream>
#include <fstream>
#include <stdexcept>
#include <string>
#include <iomanip>
#include "Rocket.h"

using namespace std;

/// Prompt on stdout and read one number from stdin.
/// @throws std::invalid_argument If numeric extraction fails.
double getNumericInput(const string& prompt, const char* error = "Invalid input") {
    double input;
    cout << prompt << endl;
    if (!(cin >> input)) {
        throw std::invalid_argument(error);
    }

    return input;
}

/// Update a running maximum and return true only for a new peak.
/// Equal samples retain the first peak time.
bool setMax(double &max, double num) {
    if (num > max) {
        max = num;
        return true;
    } else { return false; }
}

/// Return the CSV phase label consumed by flight_analysis.py.
string getPhaseName(FlightPhase phase) {
    switch(phase) {
        case FlightPhase::Coasting:
            return "Coasting";
        case FlightPhase::PoweredAscent:
            return "Powered Ascent";
        case FlightPhase::Descent:
            return "Descent";
        case FlightPhase::Landed:
            return "Landed";
        default:
            return "Unknown";
    }
}

/// Run until ground contact or the requested time limit.
/// @return 0 on completion, 1 for rejected input or failure to open the CSV.
int main() {
    try {
        // Keep the stdin order synchronized with dashboard.runSimulation.
        double initialDryMass = getNumericInput("Enter dry mass (kg): ");
        double initialFuelMass = getNumericInput("Enter fuel mass (kg): ");
        double initialThrust = getNumericInput("Enter thrust (N): ");

        double dragCoefficient = getNumericInput("Enter drag coefficient: ");
        double crossSectionalArea = getNumericInput("Enter cross-sectional area (m^2): ");

        Rocket rocket(initialDryMass, initialFuelMass, initialThrust, dragCoefficient, crossSectionalArea);

        if (rocket.getTWR() <= 1) {
            cerr << "Insufficient thrust, rocket cannot lift off" << endl;
            return 1;
        }

        const char* stepError = "Time step must be finite and positive.";
        const double deltaTime = getNumericInput("Enter time interval: (s)", stepError);
        if (!std::isfinite(deltaTime) || deltaTime <= 0) {
            throw std::invalid_argument(stepError);
        }

        const char* durationError = "Simulation duration must be finite and cover at least one time step.";
        const double simulationTime = getNumericInput("Enter simulation time: (s)", durationError);
        if (!std::isfinite(simulationTime) || simulationTime < deltaTime) {
            throw std::invalid_argument(durationError);
        }

        const double requestedSteps = simulationTime / deltaTime;
        if (!std::isfinite(requestedSteps) || requestedSteps > 500000) {
            throw std::invalid_argument("Simulation exceeds 500,000 steps. Increase the time step or shorten the duration.");
        }
        const int iterations = static_cast<int>(requestedSteps);

        double apogee = 0;
        double timeToApogee = 0;
        double flightDuration = 0;
        double maxVelocity = 0;
        double timeToMaxVelocity = 0;
        double burnOutTime = 0;

        bool hasLanded = false;
        bool hasReachedApogee = false;
        bool hasBurnedOut = false;

        ofstream flightData("flight_data.csv", ios::trunc);
        if (!flightData.is_open()) {
            cerr << "Error: Unable to open flight_data.csv" << endl;
            return 1;
        }

        flightData << "Time,Altitude,Velocity,Mass,Fuel,Thrust,EngineStatus,FlightPhase" << endl;

        flightData << fixed << setprecision(6);
        cout << fixed << setprecision(2);

        for (int i = 0; i < iterations; i++) {
            // Row zero describes the end of the first step, not the launch state.
            double elapsedTime = (1+i) * deltaTime;

            rocket.update(deltaTime);

            double currentAltitude = rocket.getAltitude();
            double currentVelocity = rocket.getVelocity();
            double currentMass = rocket.getMass();
            double currentFuel = rocket.getFuelMass();
            double currentThrust = rocket.getThrust();
            bool engineStatus = rocket.isEngineRunning();

            string currentPhase = getPhaseName(rocket.getFlightPhase());

            flightData << elapsedTime << ","
            << currentAltitude << ","
            << currentVelocity << ","
            << currentMass << ","
            << currentFuel << ","
            << currentThrust << ","
            << (engineStatus ? "Running" : "Disabled") << ","
            << currentPhase << endl;

            if (setMax(maxVelocity, currentVelocity)) {
                timeToMaxVelocity = elapsedTime;
            }

            if (!engineStatus && !hasBurnedOut) {
                hasBurnedOut = true;
                burnOutTime = elapsedTime;
            }

            if (currentVelocity < 0 && !hasReachedApogee) {
                hasReachedApogee = true;
            }

            cout << "Time: " << elapsedTime << "s"
                << " | Altitude: " << currentAltitude << "m"
                << " | Velocity: " << currentVelocity << "m/s"
                << " | Total Mass: " << currentMass << "kg"
                << " | Thrust: " << currentThrust << "N"
                << " | Remaining Fuel: " << currentFuel << "kg"
                << " | Engine Status: " << (engineStatus ? "Running" : "Disabled")
                << " | Flight Phase: " << currentPhase
                << endl;

            if (setMax(apogee, currentAltitude)) {
                timeToApogee = elapsedTime;
            } else if (currentAltitude <= 0) {
                flightDuration = elapsedTime;
                hasLanded = true;
                break;
            }
        }

        flightData.close();

        if (!hasReachedApogee) {
            cout << "Simulation ended before the rocket reached the apogee.\n"
            "Highest recorded altitude: " << apogee << "m" << endl;
        } else {
            cout << "Apogee: " << apogee << "m.\n"
            "Time to apogee: " << timeToApogee << "s" << endl;
        }

        if (!hasBurnedOut) {
            cout << "Rocket did not use up all the fuel during given simulation time." << endl;
        } else {
            cout << "Burned out at: " << burnOutTime << " s" << endl;
        }

        cout << "Max velocity: " << maxVelocity << "m/s\n"
        "Time to max velocity: " << timeToMaxVelocity << "s" << endl;

        if (!hasLanded) {
            cout << "Simulation ended before the rocket landed." << endl;
        } else {
            cout << "Flight duration: " << flightDuration << " s" << endl;
        }

    } catch (const std::invalid_argument& e) {
        cerr << e.what() << endl;
        return 1;
    }

    return 0;
}
