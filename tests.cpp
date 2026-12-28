/** @file
 * Assertion-based model checks. Compile without NDEBUG so assertions run.
 */
#include <cassert>
#include <iostream>
#include <stdexcept>
#include <cmath>
#include <limits>
#include "Rocket.h"

using namespace std;

/// Simulate a copy for up to 30 s and return the highest sampled altitude in m.
double getMaxAltitude(Rocket rocket) {
    double maxAltitude = 0;
    for (int i = 0; i < 3000; i++) {
        rocket.update(0.01);
        if (rocket.getAltitude() > maxAltitude) {
            maxAltitude = rocket.getAltitude();
        }
        if (rocket.getFlightPhase() == FlightPhase::Landed) {
            break;
        }
    }
    return maxAltitude;
}

/// Return true if the constructor rejects the supplied coefficient or area.
bool rejectsAerodynamics(double dragCoefficient, double crossSectionalArea) {
    try {
        Rocket rocket(8.0, 2.0, 200.0, dragCoefficient, crossSectionalArea);
    } catch (const std::invalid_argument&) {
        return true;
    }
    return false;
}

int main() {
    double defaultAltitude = getMaxAltitude(Rocket(8.0, 2.0, 200.0));
    // Original dashboard flight with a 0.01 s time step.
    assert(abs(defaultAltitude - 316.676735) < 0.000001);
    assert(defaultAltitude == getMaxAltitude(Rocket(8.0, 2.0, 200.0, 0.5, 0.01)));
    assert(getMaxAltitude(Rocket(8.0, 2.0, 200.0, 1.0, 0.01)) < defaultAltitude);
    assert(getMaxAltitude(Rocket(8.0, 2.0, 200.0, 0.5, 0.02)) < defaultAltitude);

    double noDragAltitude = getMaxAltitude(Rocket(8.0, 2.0, 200.0, 0.0, 0.01));
    assert(noDragAltitude > defaultAltitude);
    assert(noDragAltitude == getMaxAltitude(Rocket(8.0, 2.0, 200.0, 0.5, 0.0)));

    for (double invalid : {-0.01, numeric_limits<double>::infinity(), numeric_limits<double>::quiet_NaN()}) {
        assert(rejectsAerodynamics(invalid, 0.01));
        assert(rejectsAerodynamics(0.5, invalid));
    }

    Rocket rocket2(8.0, 2.0, 200.0);

    assert(rocket2.getAltitude() == 0.0);
    assert(rocket2.getVelocity() == 0.0);
    assert(rocket2.getMass() == 10.0);
    assert(rocket2.getFuelMass() == 2.0);
    assert(rocket2.getThrust() == 200);
    assert(rocket2.isEngineRunning());

    rocket2.setAltitude(100);
    assert(rocket2.getAltitude() == 100.0);
    rocket2.setAltitude(-50);
    assert(rocket2.getAltitude() == 100.0);

    rocket2.setVelocity(25);
    assert(rocket2.getVelocity() == 25.0);

    rocket2.setVelocity(-25);
    assert(rocket2.getVelocity() == -25.0);

    Rocket rocket3(8.0, 2.0, 200.0);
    rocket3.update(0.1);

    assert(rocket3.getAltitude() > 0);
    assert(rocket3.getVelocity() > 0);
    assert(rocket3.getMass() < 10.0);
    assert(rocket3.getFuelMass() < 2.0);
    assert(rocket3.isEngineRunning());
    assert(rocket3.getFlightPhase() == FlightPhase::PoweredAscent);

    Rocket rocket4(8.0, 2.0, 200.0);
    for (int i = 0; i < 60; i++) {
        rocket4.update(0.1);
    }

    assert(rocket4.getThrust() == 0);
    assert(rocket4.getMass() == 8.0);
    assert(rocket4.getFuelMass() == 0);
    assert(!rocket4.isEngineRunning());
    assert(rocket4.getFlightPhase() == FlightPhase::Coasting);

    Rocket rocket5(8.0, 2.0, 200.0);
    for (int i = 0; i < 300; i++) {
        rocket5.update(0.1);
        if (rocket5.getFlightPhase() == FlightPhase::Landed) {
            break;
        }
    }

    assert(rocket5.getAltitude() == 0);
    assert(rocket5.getVelocity() == 0);
    assert(rocket5.getFuelMass() == 0);
    assert(!rocket5.isEngineRunning());
    assert(rocket5.getFlightPhase() == FlightPhase::Landed);

    bool exceptionCaught = false;

    try {
        Rocket invalidRocket(-8.0, 2.0, 200.0);
    } catch (const std::invalid_argument& e) {
        exceptionCaught = true;
    }

    assert(exceptionCaught);

    bool thrustCaught = false;

    try {
        Rocket invalidRocketThrust(10.0, 2.0, -50.0);
    } catch (const std::invalid_argument& e) {
        thrustCaught = true;
    }

    assert(thrustCaught);

    bool fuelCaught = false;

    try {
        Rocket invalidRocketThrust(10.0, -50.0, 200.0);
    } catch (const std::invalid_argument& e) {
        fuelCaught = true;
    }

    assert(fuelCaught);

    Rocket rocket6(8.0, 2.0, 200.0);
    rocket6.update(0.1);

    double expectedAcceleration = 200.0/9.96 - 9.81;
    double expectedVelocity = expectedAcceleration * 0.1;
    double expectedAltitude = expectedVelocity * 0.1;

    assert(abs(rocket6.getFuelMass() - 1.96) < 0.000001);
    assert(abs(rocket6.getMass() - (8.0+1.96)) < 0.000001);
    assert(abs(rocket6.getVelocity() - expectedVelocity) < 0.000001);
    assert(abs(rocket6.getAltitude() - expectedAltitude) < 0.000001);

    cout << "All tests passed!" << endl;
    return 0;
}
