# BMO enclosure

A printable BMO that holds every part of bmo-diy: the Raspberry Pi 3 A+ with the WM8960 Audio HAT, the Waveshare
2.4" LCD, the OV5647 camera and the HAT's two speakers. Each part has its own seat, so assembly needs only screws.

It is based on **[BMO from Adventure Time - Local AI Agent Project](https://www.printables.com/model/1582055)** by
**brenpoly** (CC BY-NC 4.0). That model was designed for a Raspberry Pi 5 with a 5" screen. Here it is kept at its
original 1:1 size and look, and changed only where the bmo-diy parts need it.

## What changed from the original

| Part | Change |
|---|---|
| Body | **10 mm deeper** (70 mm instead of 60), added as a plain band of side wall 11 mm in front of the back, where nothing else crosses. Nothing is scaled, so every feature keeps its size. The inner shelf is removed. Two **speaker cradles** sit behind the side grilles, each with end walls and stops. There are five hidden **vent slots** in the floor between the legs, and a 6 mm **power-cable channel** from the hatch to one of the back slots. |
| Hatch frame | Notch for the power cable. |
| Hatch door | Four standoffs (Ø5.6, 6 mm, pilot Ø2.2) for the **Pi + HAT**, mounted on its inner face. |
| Faceplate | Unchanged. Two new parts merge with it in the slicer: four **bosses** for the screen mask and a **camera pocket** behind the 8 × 8 camera hole. |
| Screen mask (new) | Fills the 109.5 × 65.5 face window in screen green (#E0EACD, the bmo-face background). It has a 47.6 × 35.4 opening and holds the LCD on four posts with locating ribs. |
| Button retainers (new) | Two plates that sit on the faceplate's old switch pegs and keep the d-pad and the three buttons in place. |

Left out: the original's props (heart diploma, medal, infinity box, battery). The originals are in
[`original/`](original/), in metres, in assembled pose.

## Files

| File | What |
|---|---|
| [`out/bmo_case_P1S_PETG.3mf`](out/bmo_case_P1S_PETG.3mf) | Bambu Studio project: every part in print pose on 6 plates (P1S, 0.4 nozzle, 0.20 mm, PETG, Textured PEI) |
| `out/*.stl` | Changed and new parts, mm, assembled pose (the unchanged parts are in `original/`) |
| [`out/electronics_dummies_view_only.stl`](out/electronics_dummies_view_only.stl) | Envelopes of the electronics in assembled pose, for checking only. Do not print. |
| [`out/build_report.json`](out/build_report.json) | Fit checks, part volumes and measured values |
| [`src/build_case.py`](src/build_case.py) | Builds every part from `original/` and checks the fit |
| [`src/make_bambu_project.py`](src/make_bambu_project.py) | Lays the parts out and writes the 3MF |

Rebuild:

```bash
pip install -r requirements.txt
python src/build_case.py original out
python src/make_bambu_project.py out bambu/project_settings_P1S_PETG.config out/bmo_case_P1S_PETG.3mf
```

`build_case.py` exits with an error if any electronics envelope overlaps the case. It checks the Pi with the HAT at
11 mm and at 20 mm (a taller stacking header), the Dupont plugs and their bend, the micro-USB plug and cable, the
camera flat cable, both speakers (with their corner ears), the LCD with its connector, and the camera.

## Printing

Bambu Studio 02.09.01.70 slice, Generic PETG, 0.20 mm, gyroid 15 %:

| Plate | Parts | Colour | PETG | Time |
|---|---|---|---|---|
| 1 | Body, back-down; tree supports from the bed only (under the speaker cradles' lower ends, through the hatch opening) | teal | 164 g | 4 h 41 min |
| 2 | Faceplate + bosses + camera pocket, face-down | teal | 62 g | 1 h 56 min |
| 3 | Hatch frame and door, arms, legs, side text, triangle button, button retainers | teal | 51 g | 2 h 15 min |
| 4 | Screen mask (face-down) and small circle button | screen green | 16 g | 30 min |
| 5 | D-pad | yellow | 2 g | 9 min |
| 6 | Big circle button | red | 2 g | 8 min |
| | **Total** | | **≈ 297 g** | **≈ 9 h 40 min** |

Each plate uses one colour, so no AMS is needed. Change colours in the Filament list.

## Hardware

- 4 × M2.5 × 6 self-tapping: Pi + HAT to the door standoffs (through the HAT and its spacers, if they are long enough;
  otherwise through the Pi only)
- 4 × M2.5 × 6 self-tapping: screen mask ears to the faceplate bosses
- 4 × M2.5 × 4 (or M2 × 4) self-tapping: LCD to the mask posts. They are blind holes 3.4 mm deep, so do not use
  longer screws.
- 16 × 5 × 2 mm magnets, as in the original (faceplate to body, door to frame)
- micro-USB cable with a slim plug (the channel is 6 mm wide)

## Assembly

The faceplate is held by magnets and comes off for every step and for service.

1. **Speakers.** Put a strip of double-sided foam tape on each speaker's front face (the drivers). From inside the
   body, push the speaker sideways against its side wall, between the end walls and the stops. Leave the cables free.
   There are no snap fingers, because the speaker's mounting ears may sit where the fingers would be. `build_case.py`
   checks that the box and an assumed 3 mm ear zone can slide in.
2. **Hatch.** Fit the frame into the back opening, as in the original, and fit the door from outside. The door must be in place before
   the Pi.
3. **Power cable.** Lay the micro-USB cable through the back slot and down the channel towards the top of the hatch.
4. **Pi + HAT.** Working from the front, screw the Pi to the door standoffs, turned 180°: GPIO header at the bottom,
   micro-USB at the top facing the channel. Plug in the cable. Stack the HAT.
5. **Screen.** Screw the LCD to the back of the screen mask, pins on the left as seen from the front. Fit the mask
   into the face window from behind and screw its ears to the faceplate bosses.
6. **Camera.** Slide the camera board into its pocket from above, lens into the 8.9 mm counterbore, flat cable
   pointing up. Crush ribs hold it, and the back of the pocket is open, so add a dab of glue. The camera is turned 180°, so set `BMO_CAMERA_RUOTA=180`.
7. **Buttons.** Put the d-pad and buttons into their holes from behind. Lay the retainers on the pegs. A drop of glue,
   or the tip of a soldering iron on each pin, holds them.
8. **Wiring.** Connect the LCD's Dupont wires (pins in [`docs/hardware.md`](../docs/hardware.md)),
   the camera flat cable and the speakers. Close the faceplate.

The display is mounted in landscape with the pins on the left (`BMO_SPI_MADCTL=0x28`). If the image is upside down,
use `0xE8`. The HAT's button (GPIO17) is reached by taking the faceplate off. The front buttons are decorative, as in
the original.

## Values to check before printing everything

These dimensions come from datasheets and photos, not from measuring the actual parts. Print plate 4 (the mask) first
and test-fit the LCD.

- **Speaker:** box 92 × 36 × 21 mm with mounting ears assumed at the back corners. If yours is different, change
  `SPK_*` in `build_case.py`.
- **LCD:** active-area offset from the PCB centre (`LCD_ACT_OFF`) and the hole positions.
- **Camera:** distance from the lens centre to the board edge (`CAM_LENS_FROM_EDGE`).
- **Microphones:** the HAT's mics end up about 45 mm behind the closed faceplate, with no dedicated hole. Voice
  pickup through the case is untested.
- **Height of the HAT stack:** the cases checked are 11 mm and 20 mm. There is room above both.

## Licence

The 3D files in this folder (the originals and everything derived from them) are licensed under
**[CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/)**. The original model is by brenpoly, and the
changes are described above. They are not covered by the repository's MIT License. The scripts in `src/` are MIT.
BMO and *Adventure Time* belong to Cartoon Network / Warner Bros. Discovery.
