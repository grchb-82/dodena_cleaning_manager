# DODENA AKUDIKO 0.7.18

## Fixed
- **Appointments on the wrong day.** If the spoken day of the week does not match the date, AKUDIKO asks for the right day before anything is entered.
- **Confirmation tone.** It is played only if something was carried out. Otherwise the sentence counts as not understood.
- **Time of day.** "Wie viel Uhr ist es?" and "Sag mir, wie spät es ist" are answered at once by voice.
- **Authorization.** Repeating the same question after "Autorisierung erforderlich" no longer counts as a wrong code; AKUDIKO asks for the code again.
- **Dates.** "7.1." is spoken as "siebter Januar", in the right case.
- **Volume in decibels.** "Lautstärke auf 0 dB" sets 80 %, "minus 27 dB" sets 35 %, as in the settings of the device. Below the quietest level AKUDIKO says so. The voice log names the new value.

## New
- **Quiet mode.** On chosen AKUDIKOs, for example in the rooms of the children, new official warnings play no tone, are not read aloud and open no page. It lasts for some hours of the day, as long as an entity is on, or both. Extreme warnings and every alert still get through. The captain and Number One can change it for all chosen devices with "Ruhemodus aus" and "Ruhemodus an".
- **Red alert for extreme warnings.** A new official warning of the highest severity is read aloud first, then the red alert starts on all devices. After the alert the warning is read once more.
- **Night mode.** Only extreme warnings are read aloud.
- **Cleaning robot.** "Welchen Auftrag hat ...?", "Was macht ... gerade?", "Wo ist ...?" and "Welche Räume müssen noch gereinigt werden?" are answered from the plan of DODENA KATHARCH, without the language model.

## Upgrade notes
1. Update the integration and restart Home Assistant. The firmware 0.7.17 stays valid.
2. For the quiet mode open the options of AKUDIKO, choose "Quiet mode", then the devices and the hours or an entity.
3. A test warning, for example on the national warning day, starts the red alert as well if it is classified as extreme.
