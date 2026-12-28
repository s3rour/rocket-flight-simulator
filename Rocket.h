/** @file
 * State and public interface for a single vertical flight.
 */
#pragma once

/// Instantaneous state inferred from altitude, velocity and thrust.
enum class FlightPhase {
    PoweredAscent,
    Coasting,
    Descent,
    Landed
};

/// Single-stage point mass in SI units. Upward motion is positive.
class Rocket {
    private:
        double altitude;
        double velocity;
        double gravity;
        double mass;
        double thrust;
        double dryMass;
        double fuelMass;
        double fuelBurnRate;
        double airDensity;
        double dragCoefficient;
        double crossSectionalArea;
    public:
        /// Initialize a stationary rocket at ground level.
        /// @param initialDryMass Structure and payload mass in kg, greater than zero.
        /// @param initialFuelMass Propellant in kg. Zero disables the engine.
        /// @param initialThrust Constant thrust in N until fuel depletion.
        /// @param initialDragCoefficient Dimensionless drag coefficient.
        /// @param initialCrossSectionalArea Reference area normal to motion in m^2.
        /// @throws std::invalid_argument For nonpositive dry mass, negative fuel or
        ///     thrust, or a negative or nonfinite aerodynamic parameter.
        Rocket(double initialDryMass, double initialFuelMass, double initialThrust,
               double initialDragCoefficient = 0.5, double initialCrossSectionalArea = 0.01);

        /// Altitude above the launch point in m.
        double getAltitude() const {return altitude;}
        /// Signed vertical velocity in m/s.
        double getVelocity() const {return velocity;}
        /// Dry mass plus remaining propellant in kg.
        double getMass() const {return mass;}
        /// Remaining propellant in kg.
        double getFuelMass() const {return fuelMass;}
        /// Current engine force in N.
        double getThrust() const {return thrust;}
        /// Current dimensionless thrust-to-weight ratio.
        double getTWR() const {return thrust/(mass*gravity);}

        /// Return Landed at ground level, including before the first update.
        FlightPhase getFlightPhase() const;

        /// Return true while thrust is positive.
        bool isEngineRunning() const {return thrust > 0;}

        /// Set height in m. Negative values leave the height unchanged.
        void setAltitude(double newAltitude);
        /// Set vertical speed in m/s, negative for descent.
        void setVelocity(double newVelocity);
        /// Advance fuel and motion by one semi-implicit Euler step.
        /// @param deltaTime Step length in seconds. The caller must supply a positive value.
        void update(double deltaTime);
};
