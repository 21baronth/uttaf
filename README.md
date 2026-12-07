# Baron's Under the Tweaks and Fixes v1.23.1

## Tweak settings

The 64 switches cover gameplay fixes, garage features, engine and vehicle handling profiles, launch torque, tires, and spoiler collision. Switches default to on, and existing selections carry forward.

The installer creates `UnderTheSandREDUX\Saved\Config\BaronsTweaksSettings.json` inside the Steam game folder. Set any value under `tweaks` to `false` or `true`. Close the game, rerun `Install.cmd`, then launch the game to apply the changes. Turning off a tweak restores the original behavior for future play. Settings changes do not rewrite saves, so past tunnel records, battery charges, and positions of items already saved remain in the save.

From the extracted installer folder, use these commands to discover, read or save settings. The first command needs no game installation. The other commands accept `--game "D:\SteamLibrary\steamapps\common\UNDER the SAND"` when Steam detection is unavailable.

```bat
py -3 Build_Barons_Under_The_Tweaks_And_Fixes.py --list-tweaks
py -3 Build_Barons_Under_The_Tweaks_And_Fixes.py --show-tweaks
py -3 Build_Barons_Under_The_Tweaks_And_Fixes.py --set-tweak cobra_launch_torque=off --set-tweak trailer_test_spawn=off
```

The JSON catalog provides stable IDs, labels, categories and defaults for a future in-game menu. `--show-tweaks` prints the effective choices. `--set-tweak` saves choices for the next installation. Any omitted setting uses its default. This release applies changes by rebuilding the PAKs while the game is closed.

## Rhino first-person camera

The Rhino's driver camera sits 6 cm farther back from the factory position, at the factory height and lateral alignment. Set `rhino_first_person_camera` to `false` to restore the factory viewpoint. This setting is independent of Rhino handling.

## Vehicle launch torque

Each profile scales the installed engine's forward-gear torque from its launch setting at rest to 100% at the listed road speed. Torque increases linearly between those points. Utility vehicles keep more torque available at low speed for hills and loaded starts. Each vehicle has a separate launch torque switch, independent of its suspension and steering settings.

| Vehicle | Torque at launch | Full torque |
|---|---:|---:|
| Badger | 65% | 42 mph |
| Buffalo | 78% | 35 mph |
| Rhino | 82% | 30 mph |
| C0-BR4 | 35% | 65 mph |
| Varan | 58% | 50 mph |
| Sparrow | 55% | 48 mph |
| Bear | 88% | 30 mph |
| Hamster | 74% | 38 mph |
| SIERRA ’98 | 80% | 38 mph |
| SIERRA ’99 | 76% | 42 mph |

The SIERRA profiles are included in the compatibility PAK. The C0-BR4 keeps its existing curve. Reverse torque and the engine gearing targets, including the SATAMA 600's 160 mph target, retain their existing settings. The new curves are initial values checked offline. Launch feel and acceleration require an in-game drive.

## Vehicle battery system

The battery inspection and held-item readouts use a **0–14 charge scale**. The original charge units stay in the saved battery, so existing values carry forward. Only an installed battery drains or recharges. Loot, loose batteries in the garage, and batteries carried inside vehicles retain their charge.

| Installed battery load | Charge percentage points per minute |
|---|---:|
| Flat discharge | −0.25 |
| Headlights | −1.75 |
| Auxiliary lights | −2.00 |
| Factory cabin light | −0.25 |
| Hazards | −0.15 |
| Brake and reverse lights | −0.10 each |

The engine provides +1.00 percentage point per minute at idle, +2.00 at 1,500 RPM, +4.00 at 2,500 RPM, and up to +5.00 at 3,000 RPM. The installer reports the live RPM field it resolves. When the field cannot be identified, the running engine uses the idle rate. With the engine off and headlights on, charge falls by 2 percentage points per minute of active gameplay. At zero the game’s ignition check prevents starting.

## Loot battery charge

Newly generated loot batteries receive one roll for starting charge. There is a 10% chance of a low charge (1–3 out of 14), a 65% chance of a midrange charge (4–10 out of 14), and a 25% chance of a high charge (11–14 out of 14). Charge is stored in the game's original units. Save reloads restore the stored value. Starter batteries and the separate shop generation path use their factory logic.

## Dashboard warnings

On vehicles using the game's dashboard warning actor, the oil, battery, coolant and engine-condition lights flash in their existing colors above zero and below 20%. A depleted or missing part gives a solid light. At 20% or above the warning turns off. Set `dashboard_warnings` to `false` in the settings to use the game's original dashboard behavior.

## Trailer Stability

Includes Trailer Stability v0.2.0. The small trailer uses the donor mod’s chassis and suspension settings. Held items recognize contact with trailers through the game’s existing vehicle-contact logic. Trailer Carryover still handles returning the trailer to the garage and transferring its cargo.

The hitch allows the trailer to pivot left and right after attachment. The joint disables its angular motor and retains its factory pitch and roll limits.

## Cassette name

The display name for **Late Night Luxury Part 1** now credits **The Top One Percent**, matching the cassette's printed label.

## Hamster parking

The Hamster has its own outdoor bay between the SIERRA bays and the trailer drop-off. It faces away from the fence, in the same direction as the SIERRAs. When you return home with the Hamster as your last-driven vehicle, the game parks it inside the garage.

## Spoiler collision

Nine stock spoiler meshes now use fitted sets of simple collision boxes. The boxes follow the blades, bends, mounts and end plates, with open space under the raised wings. The new shapes are used for regular physics and simple traces. Complex traces use the stock triangle meshes.

| Spoiler mesh | Simple boxes |
|---|---:|
| #03 Badger variant | 7 |
| #04 | 8 |
| #05 | 5 |
| #07 | 5 |
| #08 | 4 |
| #09 | 7 |
| #10 | 7 |
| #11 | 11 |
| #12 | 9 |

## Installed mods at the main menu

Baron's installer adds an **Installed Mods** list above **Update #35 - Improvements**. The panel expands upward from the lower-right corner and leaves more space between the list and the update heading. The installer reads names and versions from installed PAK filenames. Files without a version show **version unknown**. Run `Install.cmd` after changing your mod setup to refresh the list.

The installer applies the menu change when it finds the update heading in a supported text field. If it cannot match the heading, it still installs the gameplay tweaks and creates `UnderTheSand_MainMenuAssets.zip` beside the installer when the menu assets can be read. The display position still needs in-game verification.

## Home garage workshop

- **Engine hoist.** Hold an engine and click the green preview at the crane to mount it. Hold Interact on the mounted engine to take it down. The load hooks restore mounted engines and recognize positions used by the older hoist releases.
- **Steering-wheel display.** Mount up to 14 wheels on the wooden display in rows of five, four and five. Hold a wheel to see the available green previews. Aim at a mounted wheel and click or hold Interact to remove it with a free inventory slot.
- **Tire storage.** Store up to 45 upright tires on three blue racks, with three levels of five positions on each rack. The frames are 42% taller for clearance. Mounted tires use pickup collision and stay in place with physics simulation disabled. The first three upright starter tires move to the left rack's middle row, including starter tires found at their old positions when loading a save.
- **Appearance editor.** Interact with the framed picture between the cassette and the water bottle on the bedside table. The live preview starts with the current character's appearance. Use Enter or Done to apply gender, head, hair, eyebrows and beard, or Esc to cancel. Use the **Gear** arrows to try outfits, including Trader, and select **Done** to apply the outfit. In the garage editor, Gear takes the place of the Skin Color row. The Head selector is still available. The game saves the new appearance at its next save. New-game character creation keeps its stock options.

  Set `garage_appearance_gear` to `false` to use the stock Skin Color row in the garage editor. Gear requires `garage_appearance`. On upgrade, the installer backs up the former standalone Tweaks Appearance Outfits PAK.

## Trailer Carryover

Hitch a trailer and choose **Finish Trip**. The trailer returns beside the blue container before the trip autosave. The mod collects loose items from the trailer bed and places them and the trunk cargo inside the container. Trips without a trailer use the stock trunk-cargo placement.

`Ctrl+F6` spawns a test trailer beside the player. With the SIERRA compatibility PAK installed, SIERRA's regular `F6` binding still selects the truck.

## Start the engine with Backward

S, Down Arrow and the controller's left trigger now have direct ignition bindings. They use the same start event as Forward and still reach the normal driving controls. Custom controls can also request a start through the mapped throttle axis when the game sends reverse input with the engine off.

## Road and Offroad tires

| Tire | Asphalt friction | Asphalt wear | Loose-surface friction | Loose-surface wear |
|---|---:|---:|---:|---:|
| Road Tire | +8% | −10% | −12% | +15% |
| Offroad Tire | −5% | +10% | +10% | −10% |

Values are relative to stock. Each wheel checks its own latest ground contact on the game's one-second tire timer. The pavement profile uses the game's default surface category, and the loose profile uses its sand and dirt category. Ice and other explicitly tagged surfaces use stock settings. The tire friction values feed the game's physics, which also accounts for the road surface. Tire size, purchase price and maximum durability match stock.

The installer generates four physics materials from the game's stock tire material. The package and behavior were checked offline. Actual traction and the surface mapping still need confirmation in the game.

## Flashlight

Pick up a flashlight normally and keep spares in the toolbar or store them as loose items. Select a flashlight and press **F** to consume it, clear its toolbar slot and start or refill the camera-following beam to five minutes. Press **L** to switch the beam off or on, either on foot or in a vehicle. Time runs while the beam is on. A saved game retains the remaining time and whether the beam was on. Press **Ctrl+T** on foot to spawn a flashlight for testing. Unused flashlights save like regular items. Older releases did not record the remaining time, so an already-consumed flashlight from one of those saves may need to be replaced.

When roadside loot or a trader slot rolls the flare category, the odds are **10% flashlight, 30% blue flare, 30% green flare and 30% red flare**. A fresh flashlight's base price is **4,000**, eight times the **500** base price of a regular flare. Prices use the game's normal trader rules.

The default-on `flashlight` setting controls the item, controls and loot together. The installer backs up recognized standalone Flashlight PAKs on upgrade.

## Tire Patching Kit

The integrated Tire Patching Kit v1.1.1 has its own dull-yellow case. Pick it up and press **E** while aiming at a tire to restore up to one durability point per use, spending one unit from the kit. Eligible tires have at least 1 durability and less than 70. A repair caps the tire at 70/100.

Both trader layouts stock one Tire Patching Kit alongside one Repair Tools kit. Eligible roadside Repair Tools spawns have a 50% chance of becoming a Tire Patching Kit. Press **Ctrl+R** on foot to spawn a kit for testing. The **Tire Patching Kit** switch controls the item, its trader and roadside placement, and the shortcut together. Existing saves from standalone Tire Patching Kit v1.1.1 use the same item class.

## Door-activated cabin lights

Open a fitted cabin door on the Badger or Buffalo to turn on its factory ceiling light. The light goes out when all cabin doors are closed unless you switched it on by hand. Hoods and cargo doors operate independently. This release removes the fixtures the mod added to the Rhino, Varan, Sparrow, Bear and Hamster.

## Vehicle handling

The Hamster gets the largest change to address rear lift under hard braking. Its center of mass moves 35 cm rearward and 13 cm down. Its front springs are firmer, rear damping increases, and rear suspension travel drops from 12 to 9 cm compared with v1.18.0.

In v1.19.1, the Hamster has its own steering curve to address high-speed rollover. It matches the original steering response at low speed and progressively reduces the amount of steering available at higher speeds. The same Hamster handling switch controls both the chassis and steering changes.

| Vehicle | Springs, front / rear | Damping, front / rear | Brake pressure, front / rear | Travel, front / rear (cm) | Center of mass, rearward / down (cm) |
|---|---:|---:|---:|---:|---:|
| Badger | 76 / 72 | 4 / 4 | 94 / 73 | 10 / 10 | 0 / 4 |
| Buffalo | 156 / 153 | 8 / 8 | 64 / 33 | 12 / 12 | 8 / 6 |
| Rhino | 124 / 115 | 9 / 8 | 92 / 68 | 15 / 15 | 0 / 8 |
| C0-BR4 | 116 / 112 | 9 / 9 | 98 / 72 | 12 / 12 | 0 / 2 |
| Varan | 180 / 170 | 9 / 9 | 95 / 72 | 10 / 10 | 0 / 4 |
| Sparrow | 158 / 152 | 9 / 8 | 94 / 68 | 9 / 9 | 12 / 7 |
| Bear | 150 / 140 | 8 / 8 | 95 / 73 | 10 / 11 | 12 / 8 |
| Hamster | 180 / 165 | 10 / 11 | 88 / 70 | 11 / 9 | 35 / 13 |
| SIERRA ’98 | 145 / 140 | 8.5 / 8.3 | 63 / 28 | 11 / 12 | 5 / 3 |
| SIERRA ’99 | 149 / 148 | 8.5 / 8.6 | 65 / 31 | 11 / 11 | 7 / 4 |

Springs, damping, and brake pressure are in game units. Center-of-mass adjustments are relative to factory settings or the detected SIERRA package. The Buffalo and Sparrow retain their revised steering curves, and the Bear retains its 18° front steering limit. Each handling profile has its own switch, independent of launch torque. SIERRA handling is applied by the compatibility PAK when the corresponding vehicle Blueprint is supported.

The installer and cooked vehicle values were checked offline. High-speed rollover, stopping distances, rear lift, and full-compression clearance still need driving tests.

## Engine balance

Seven factory engines have distinct profiles. The SATAMA 400 keeps its factory tuning.

| Engine | Power | Accel | Endurance | Fuel use | Oil use | Target MPH | Best fit |
|---|---:|---:|---:|---:|---:|---:|---|
| VRUM-421 | 0.95 | 0.85 | 1.02 | 0.80 | 0.88 | 110 | Light trips and fuel economy |
| VRUM-470 | 1.04 | 0.94 | 1.07 | 0.92 | 0.80 | 120 | Long-distance touring |
| VRUM-550 | 1.18 | 0.87 | 1.18 | 1.08 | 0.98 | 115 | Durable workhorse |
| VRUM-550M | 1.13 | 1.10 | 0.91 | 1.02 | 1.03 | 135 | Responsive highway cruiser |
| SATAMA 300 | 1.23 | 1.16 | 0.81 | 1.22 | 1.16 | 128 | Quick launches |
| SATAMA 500 | 1.40 | 1.01 | 0.96 | 1.33 | 1.15 | 140 | Heavy, fast hauling |
| SATAMA 600 | 1.47 | 1.05 | 0.79 | 1.50 | 1.32 | 160 | Top-speed builds |

Target speeds guide the gear ranges. Actual speeds depend on the vehicle and driving conditions. The game rounds oil drain to whole units per update, so similar oil multipliers can drain at the same rate. Endurance affects collision damage, and each engine retains its factory durability capacity.

## Tunnel records

The pause menu shows the current trip's tunnel count and the highest count reached on any single trip in the save slot. Returning to the garage resets the trip counter and preserves the record. Loading an existing save also considers its active trip count when updating the record. Recovering a previous record overwritten by the game requires an older save that still contains it.

## Install

1. Close the game and extract this ZIP to a folder.
2. With Python 3.9 or later installed, run `Install.cmd`. The installer locates the Steam library and builds `UnderTheSand_BaronsUnderTheTweaksAndFixes_v1.23.1_1_P.pak` from your selected tweaks and game files.

If Steam detection fails, drag the `UNDER the SAND` game folder onto `Install.cmd`, or pass it as the first argument from Command Prompt. The installer checks the original cooked asset hashes for Windows Steam build `24481784`.

Baron's main PAK works on its own. If the installer detects SIERRA, it builds a separate compatibility PAK when needed for the selected features. That PAK can also restore the stock trailer behavior for SIERRA packages built with Trailer Carryover already included. Rerun `Install.cmd` after installing, updating or removing SIERRA to refresh or retire the compatibility PAK.

### Prebuilt PAKs

Keep the original filenames to preserve load priority. Use the compatibility PAK built for the installed SIERRA release.

| Playing with | PAKs to use |
|---|---|
| Baron's only | Baron's `v1.23.1_1_P.pak` |
| SIERRA only | The SIERRA vehicle PAK |
| Both mods | Both main PAKs and the `SIERRA_Compat` PAK when generated |

To export the standalone Baron PAK and the matching compatibility PAK to the current directory, install SIERRA and run this from the extracted installer folder.

```bat
py -3 Build_Barons_Under_The_Tweaks_And_Fixes.py --sierra-compat
```

Omit `--sierra-compat` to export only the standalone Baron PAK. Both export commands leave the game's PAK folder intact. Use `Install.cmd` on the player's machine to include their local mod list in Baron's PAK.

## Upgrade and uninstall

The installer moves recognized standalone Garage Workshop, hoist, garage display, Trailer Carryover, Trailer Stability, Dashboard Warnings, Tunnel Record Fix, Tire Patching Kit and Flashlight PAKs and previous Baron releases to `UnderTheSandREDUX\Content\BaronsUnderTheTweaksAndFixesBackups`. It also backs up the old Main Menu Mod List preview PAK, recognized standalone Mod Menu PAKs and the known `UnderTheSandModMenu.exe` overlay if present in the game root. The rebuilt main-menu list reflects the remaining PAKs. Turning every switch off retires the main PAK. A SIERRA compatibility PAK may still be required to disable trailer behavior built into SIERRA. If you still use Trailer Carryover's Lua edition, move its folder out of the UE4SS `Mods` directory before starting the game.

To uninstall Baron's, close the game and remove its main PAK and any `SIERRA_Compat` PAK from `UnderTheSandREDUX\Content\Paks`. If you remove SIERRA and keep Baron's, remove the compatibility PAK as well or rerun `Install.cmd`.

Built with AI assistance and the existing UNDER the SAND PAK tooling. UNDER the SAND is developed by IndieMax.

