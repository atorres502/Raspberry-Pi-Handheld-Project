"""
Turns the handheld's GPIO controls into a virtual SNES-style gamepad that emulators
(RetroArch, RetroPie, etc.) see exactly like a USB controller.

It reuses Controls from controls.py to read the pins, then forwards every
press/release to Linux through the kernel's uinput module.

To use: run this file in Thonny (F5) and leave it running, then start the
emulator. See README.md for the one-time setup (python3-evdev + uinput
permissions). Press Ctrl+C in the Shell to stop.
"""

import time

from controls import Controls, POLL_RATE_HZ

try:
    from evdev import AbsInfo, UInput, ecodes
except ImportError:
    raise SystemExit(
        "evdev not found. Install it with:  sudo apt install python3-evdev\n"
        "Then in Thonny use Run > Configure interpreter and choose the default "
        "Raspberry Pi OS Python (/usr/bin/python3)."
    )

DEVICE_NAME = "Handheld Controller"

# Control name (from Controls.read()) -> Linux gamepad button code.
# Uses the standard SNES layout for the four face buttons:
#        X (north)
#   Y (west)   A (east)
#        B (south)
# L and R are the shoulder buttons (GBA and SNES).
# The d-pad is NOT listed here: it is sent as a hat (ABS_HAT0X/ABS_HAT0Y),
# like real USB pads. RetroArch numbers buttons by key code, so sending the
# d-pad as buttons made its numbers shift whenever a button was added.
BUTTON_CODES = {
    "a": ecodes.BTN_EAST,
    "b": ecodes.BTN_SOUTH,
    "x": ecodes.BTN_NORTH,
    "y": ecodes.BTN_WEST,
    "l": ecodes.BTN_TL,
    "r": ecodes.BTN_TR,
    "start": ecodes.BTN_START,
    "select": ecodes.BTN_SELECT,
}


def dpad_to_hat(state):
    """Convert up/down/left/right booleans to hat values (-1, 0 or 1)."""
    hat_x = int(state.get("right", False)) - int(state.get("left", False))
    hat_y = int(state.get("down", False)) - int(state.get("up", False))
    return hat_x, hat_y


def open_virtual_gamepad():
    hat_range = AbsInfo(value=0, min=-1, max=1, fuzz=0, flat=0, resolution=0)
    try:
        return UInput(
            {
                ecodes.EV_KEY: list(BUTTON_CODES.values()),
                ecodes.EV_ABS: [
                    (ecodes.ABS_HAT0X, hat_range),
                    (ecodes.ABS_HAT0Y, hat_range),
                ],
            },
            name=DEVICE_NAME,
        )
    except (PermissionError, OSError) as error:
        raise SystemExit(
            f"Could not create the virtual gamepad ({error}).\n"
            "Make sure the uinput module is loaded and your user can write to "
            "/dev/uinput -- see the setup steps in README.md (then reboot)."
        )


def main():
    controls = Controls()
    gamepad = open_virtual_gamepad()
    previous = {name: False for name in BUTTON_CODES}
    previous_hat = (0, 0)
    print(f'Virtual gamepad "{DEVICE_NAME}" ready. Start the emulator. '
          "Ctrl+C to quit.")
    try:
        while True:
            state = controls.read()
            changed = False
            hat = dpad_to_hat(state)
            if hat != previous_hat:
                gamepad.write(ecodes.EV_ABS, ecodes.ABS_HAT0X, hat[0])
                gamepad.write(ecodes.EV_ABS, ecodes.ABS_HAT0Y, hat[1])
                previous_hat = hat
                changed = True
            for name, code in BUTTON_CODES.items():
                pressed = state.get(name, False)
                if pressed != previous[name]:
                    gamepad.write(ecodes.EV_KEY, code, 1 if pressed else 0)
                    previous[name] = pressed
                    changed = True
            if changed:
                gamepad.syn()
            time.sleep(1 / POLL_RATE_HZ)
    except KeyboardInterrupt:
        pass
    finally:
        gamepad.close()
        controls.close()


if __name__ == "__main__":
    main()
