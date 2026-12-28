/** @file
 * Fuel depletion, signed drag, vertical integration and ground contact.
 */
#include "Rocket.h"
#include <cmath>
#include <stdexcept>

Rocket::Rocket(double initialDryMass, double initialFuelMass, double initialThrust,
               double initialDragCoefficient, double initialCrossSectionalArea)
  : altitude(0),
    velocity(0),
    gravity(9.81),
    mass(initialDryMass + initialFuelMass),
    thrust(initialThrust),
    dryMass(initialDryMass),
    fuelMass(initialFuelMass),
    fuelBurnRate(0.4),
    airDensity(1.225),
    dragCoefficient(initialDragCoefficient),
    crossSectionalArea(initialCrossSectionalArea)
{
    if (initialDryMass <= 0) {
        throw std::invalid_argument("Dry mass must be positive");
    }

    if (initialFuelMass < 0) {
        throw std::invalid_argument("Fuel mass must be greater than or equal to 0");
    }

    if (initialFuelMass == 0) {
        thrust = 0;
    }

    if (initialThrust < 0) {
        throw std::invalid_argument("Thrust must be greater than or equal to 0");
    }

    if (!std::isfinite(dragCoefficient) || dragCoefficient < 0) {
        throw std::invalid_argument("Drag coefficient must be finite and nonnegative");
    }

    if (!std::isfinite(crossSectionalArea) || crossSectionalArea < 0) {
        throw std::invalid_argument("Cross-sectional area must be finite and nonnegative");
    }
}

void Rocket::setAltitude(double newAltitude) {
    if (newAltitude >= 0) {
        altitude = newAltitude;
    }
}

void Rocket::setVelocity(double newVelocity) {
    velocity = newVelocity;
}

void Rocket::update(double deltaTime) {
    // Burn before evaluating forces. A step that exhausts the tank receives
    // no partial thrust, so the step size affects the impulse near burnout.
    if (fuelMass > 0) {
        if (fuelMass <= fuelBurnRate*deltaTime) {
            fuelMass = 0;
            thrust = 0;
            mass = dryMass;
        } else {
            fuelMass = fuelMass - fuelBurnRate * deltaTime;
            mass = dryMass + fuelMass;
        }
    }

    // Squaring the incoming velocity gives magnitude only. Restore the opposing sign below.
    double dragForce = 0.5 * airDensity * dragCoefficient * crossSectionalArea * (velocity * velocity);

    dragForce = velocity > 0 ? -dragForce : dragForce;

    double acceleration = (thrust + dragForce)/mass - gravity;

    // Semi-implicit Euler advances altitude with the new velocity.
    velocity = velocity + acceleration * deltaTime;
    altitude = altitude + velocity * deltaTime;

    // Model ground contact by preventing negative altitude and bringing the rocket to an immediate stop.
    if (altitude <= 0) {
        velocity = 0;
        altitude = 0;
    }
}

FlightPhase Rocket::getFlightPhase() const {
    if (altitude <= 0) {
        return FlightPhase::Landed;
    } else if (velocity < 0) {
        return FlightPhase::Descent;
    } else if (!isEngineRunning()) {
        return FlightPhase::Coasting;
    } else {
        return FlightPhase::PoweredAscent;
    }
}
