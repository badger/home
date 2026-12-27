# Gyro Asteroids

Gyro Asteroids is a motion-controlled space shooter with tilt thrust and tumbling asteroid fields.

## Usage

Open **Gyro Asteroids** and press **Select** for guided motion setup:

1. Hold the badge still in a comfortable playing position while it measures
   gyro drift (about 1.6 seconds, including button-press settling).
2. Rotate it **clockwise 90 degrees**, like a steering wheel, and press
   **Select**. This measures the gyro scale and direction rather than assuming
   undocumented firmware units. The live gyro reading and recorded-motion time
   show that the sensor is responding; hold the quarter-turn pose when pressing
   **Select**. Waiting to read the instructions does not invalidate the turn.
3. Return to your comfortable position and press **Select** to set neutral.
4. Tip the **top edge away from you** about 25 degrees and press **Select**.
5. Test steering and tilt on the preview ship, return to neutral, and press
   **Select** to launch. Thrust percentage is displayed before gameplay starts.

During setup, **Down** restarts calibration and **Left** returns to the title.
Calibration errors remain visible until corrected or setup is restarted.
If a quarter turn is rejected, return to your starting pose and press
**Select** to arm a fresh turn without repeating the drift measurement.

During play:

- **Hold the badge rotated left/right** in its screen plane to keep turning
  counterclockwise/clockwise. Greater deflection from the calibrated neutral
  pose increases turning speed, reaching maximum speed at 45 degrees.
  Return to neutral to stop turning; a 3-degree dead zone prevents jitter.
  The gyro continues tracking your pose while paused or at game over, so
  returning to neutral there also stops steering when you resume or retry.
- **Tilt away** for proportional forward thrust. Returning to neutral cuts
  thrust; momentum remains, with light drag. Tilting toward you does not reverse.
- **Hold Select** to fire repeatedly.
- **Down** pauses. While paused, **Select/Down** resumes, **Left** returns to the
  title, and **Right** restarts motion setup (and the game).
- If motion readings drop out, play freezes. A brief dropout clears on its
  own; a longer one pauses the game so you can resume once readings return or
  restart motion setup with **Right**.
- After game over, **Select** retries, **Left** returns to the title, and
  **Right** opens motion setup.
- All in-game actions use the five physical buttons; no Back or Menu button
  is required. **Home**, where available, returns to the launcher. Screen
  auto-rotation is locked while the app is open and restored on exit.

Destroy rocks for points: large 20, medium 50, small 100. Larger rocks split
into two smaller ones. Sizes, travel directions, speeds, shapes, and tumbling
rates vary. Ships, shots, and rocks wrap at screen edges. You have three lives,
a brief respawn shield, and progressively faster waves.

## Simulator / button practice

Press **Right** on the title screen to explicitly choose **PRACTICE** mode:
**Left/Right** turn, **Up** thrusts, and **Select** fires. **Down** pauses; then
**Left** returns to the title or **Right** opens motion setup. The HUD explicitly
says **NO GYRO**: this mode does not exercise the physical motion sensor.

## Hardware and verification

Uses only the badge's onboard six-axis IMU and logical controls; no external
hardware, network, or secrets are required. Calibration is repeated on launch
and is not written to flash. Hold still during drift sampling; if setup rejects
a turn or tilt, follow its prompt or press **Down** to restart.

The simulator can validate graphics, gameplay, and injected IMU samples, but
not the physical sensor's axes or response. On a real badge, verify clockwise
and counterclockwise steering, partial/full thrust, neutral/coasting, firing
while moving, pause/recalibration, and Home/reopen. Repeat starting with the
badge inverted. Recalibrate if gyro drift becomes noticeable.
