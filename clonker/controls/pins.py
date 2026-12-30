# The Clonker 20000
# clonker/controls/pins.py
# Clonker Designed by David Jacobson

"""Zero 2 W wiring reference. Integer assignments are Linux BCM offsets.

Comments give physical 40-pin header number, printed breakout terminal
and known donor colors. Contact closure to ground is active.
"""

# System and mode controls
POWER_TOGGLE_PIN = 26           # header 37  IO26
CONFIG_SWITCH_PIN = 23          # header 16  IO23  yellow

# SERVICE / DEVICE retired, isolate
# Donor GP17 -- yellow, no Zero destination

# Room selector (three-position rotary switch)
# Each position connects one GPIO input to GND.
ROOM_SELECTOR_A_PIN = 19        # header 35  IO19  yellow, Room 1
ROOM_SELECTOR_B_PIN = 13        # header 33  IO13  green, Room 2
ROOM_SELECTOR_C_PIN = 6         # header 31  IO6   blue, Room 3

# Volume encoder (press for mute)
VOLUME_ENCODER_A_PIN = 5        # header 29  IO5   yellow
VOLUME_ENCODER_B_PIN = 11       # header 23  SCLK  green
VOLUME_ENCODER_BUTTON_PIN = 9   # header 21  MISO  blue

# Custom-action encoder (press to run)
ACTION_ENCODER_A_PIN = 10       # header 19  MOSI  yellow
ACTION_ENCODER_B_PIN = 22       # header 15  IO22  green
ACTION_ENCODER_BUTTON_PIN = 27  # header 13  IO27  blue

# Navigation buttons
UP_BUTTON_PIN = 17              # header 11  IO17
DOWN_BUTTON_PIN = 4             # header  7  IO4
LEFT_BUTTON_PIN = 18            # header 12  IO18
RIGHT_BUTTON_PIN = 24           # header 18  IO24
SELECT_BUTTON_PIN = 25          # header 22  IO25  OK

# Navigation shortcuts
BACK_BUTTON_PIN = 8             # header 24  CE0
HOME_BUTTON_PIN = 7             # header 26  CE1

# Playback buttons
SKIP_BACK_BUTTON_PIN = 12       # header 32  IO12  donor Cowbell A0 -- yellow
PLAY_PAUSE_BUTTON_PIN = 16      # header 36  IO16  donor Cowbell A1 -- yellow
SKIP_FORWARD_BUTTON_PIN = 20    # header 38  IO20  donor Cowbell A2 -- yellow

# Spare BCM14 (header 8 TXD), BCM15 (10 RXD), BCM21 (40 IO21).
# Reserve BCM0/1 for ID EEPROM. Exclude 5 V pins 2 and 4.
# Dedicated OLED ground to header 9 GND. WAGO ground buses from
# donor GP6/5 and GP2/1 ground terminals to header 25 and 39 respectively.
# Shared 3.3 V WAGO supply to header 17 3V3. OLED red stays in that WAGO.
# Leave physical pins 1 and 6 unused.

OLED_SDA_PIN = 2  # header  3  SDA
OLED_SCL_PIN = 3  # header  5  SCL
OLED_ADDRESS = 0x3C

# OLED display - I2C (SH1106, 128x64, 1.3-inch)
# Pin numbers are printed on the OLED PCB. GP numbers refer to the donor.
#
# Pin 4 -- SDA -- yellow -- GP4
# Pin 3 -- SCK -- green  -- GP5
# Pin 2 -- VCC -- red    -- 3V3
# Pin 1 -- GND -- black  -- GND
