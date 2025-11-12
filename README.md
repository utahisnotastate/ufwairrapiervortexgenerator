# "Air Rapier" Vortex Generator V2.0 (Pneumatic Spectrometer)
# UFW AIR RAPIER SENSOR https://github.com/utahisnotastate/ufwairrapiertracker
This is a state-of-the-art, remote-controlled scientific instrument designed to generate and visualize a high-speed **pneumatic (air) vortex**.

This V2.0 model replaces the V1.0 "magnetic stirrer" concept (a fluidic vortex) with a true air vortex generator. It is designed to be used in a controlled experiment with the `ufwairrapiertracker` project to provide a verifiable, "ground truth" attack for sensor calibration.

## Key Scientific Features

* **Pneumatic Vortex Generation:** Uses four **Electric Ducted Fans (EDFs)** as tangential inlets to a central vortex chamber, creating a stable, high-speed, and remotely controllable air vortex.
* **Aerosol Visualization:** An onboard **ultrasonic fogger** seeds the invisible vortex with a fine water-vapor aerosol, making the fluid dynamics visible.
* **Optical Metrology:** A **laser line module** projects a horizontal "sheet" of light through the chamber. This laser scatters off the aerosol particles (Mie scattering), revealing a 2D cross-section of the vortex. This allows for visual analysis of the vortex wall, diameter, and low-pressure core.
* **Remote MQTT Control:** The device connects to your Wi-Fi hotspot (e.g., the "Specter" projector's Raspberry Pi) and is fully controlled via MQTT, allowing for remote power adjustment and activation of all systems.

## Hardware
* **MCU:** ESP32 (due to 4x PWM channels)
* **Vortex:** 4x 30mm or 40mm Electric Ducted Fans (EDFs)
* **Control:** 4x 30A Brushless Motor ESCs (Electronic Speed Controllers) to drive the EDFs.
* **Visualization:** 1x 24V Ultrasonic "Mist Maker" (fogger)
* **Measurement:** 1x 5mW Laser Line Module
* **Logic:** 2x MOSFET (or Relay) Modules (to switch the Fogger and Laser)
* **Power:**
    * 1x 5V supply (for ESP32, Laser)
    * 1x 12V-24V High-Amperage LiPo/PSU (for the EDFs and Fogger)
* **Enclosure:** 3D Printed Vortex Chamber and Mounts

## MQTT Control Topics
* **Topic:** `air_rapier/control`
* **Message (Power):** `{"power": 75}` (Sets EDF power from 0-100%)
* **Message (Fog):** `{"fog": "on"}` or `{"fog": "off"}`
* **Message (Laser):** `{"laser": "on"}` or `{"laser": "off"}`
