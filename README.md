# Under the Tweaks and Fixes · v2.17.1

Unofficial community mod by 21baronth for **UNDER the SAND · Update 36 · Steam Windows build 27473603**.

**Under the Tweaks and Fixes (UTTAF)** is the recommended foundation for Baron’s mods. It fixes everyday problems in UNDER the SAND and improves how you prepare your vehicle, drive, tow and return home. You can use it on its own or alongside the rest of the collection.

[**PAK**](https://github.com/21baronth/uttaf/releases/download/v2.17.1/UnderTheSand_BaronsUnderTheTweaksAndFixes_v2.17.1_26_P.pak) · [**Windows installer**](https://github.com/21baronth/uttaf/releases/download/v2.17.1/uttaf_v2.17.1_Installer.zip) · [Mod Hub](https://21baronth.github.io/utsmods/) · [Screenshots and guide](https://21baronth.github.io/utsmods/tweaks-and-fixes.html) · [Report a bug](https://21baronth.github.io/utsmods/report.html)

Read [IndieMax’s Modding Policy](https://steamcommunity.com/sharedfiles/filedetails/?id=3857664895) and our [policy notice](MODDING_POLICY.md) before using or distributing mods. A purchased copy of the game is required.

## Vehicle Book 0.4.0 · optional add-on

[Download Vehicle Book 0.4.0 for Windows](https://github.com/21baronth/uttaf/releases/tag/vehicle-book-v0.4.0) · [Creator kit and registration instructions](https://21baronth.github.io/utsmods/#vehicle-book)

Keep the original UTTAF 2.17.1 PAK installed alongside Vehicle Book. Install the other mods first, then run **Vehicle Book for UTTAF** outside the game and select your game folder. With the game closed, replace any older Book PAK with the generated PAK. Rebuild it after changing the shared HUD, windshield or factory mods. Road Rituals 1.0.1 is optional.

On foot, press **N** to browse installed mod vehicles and trailers. Select **Spawn** near open ground or **Add to Discovered** for eligible vehicles. Stock vehicles are excluded. **B** stays with Road Rituals and **Ctrl + Shift + N** retains the original game action. Keep vehicle mods installed while a save uses them.

Authors using Vehicle Workshop 0.30.1 can choose **UTTAF + Vehicle Book** for a portable PAK. It carries the vehicle and its registration without claiming a Ctrl shortcut or replacing shared game Blueprints. Restart the game after changing portable vehicles. The menu discovers their registrations automatically.

## What changed in 2.17.1

Vehicles keep their battery charge inside the home garage and outside in the yard, even with the lights on. Each vehicle is checked separately. Normal drain resumes when it leaves the home area. A running engine can still recharge the battery.

This release follows Beta 17 and resumes semantic versioning.

## Beta 17 features

- On foot, face a parked, upright vehicle with your hands free. Hold **Shift** and press **Jump** without moving to climb onto the roof or into an open cabin.
- Press **V** near an overturned, unhitched trailer once it stops moving. Clear the area first. Loose cargo can fall out and stays where it lands.
- Store an assembled spare in the pickup bed without registering it as a driving wheel. Hold the left mouse button to remove it and press **E** to remount it.
- Missing vehicles can reappear at eligible roadside sites after discovery. The game checks occupied sites, active vehicles and saved vehicles before spawning replacements. Finding a model once does not guarantee it on the next trip.
- The Sparrow stores six spare cassettes alongside the player. Gauge lighting follows the headlights. Car radio volume has a separate setting. Simplified Chinese menus use a fallback font.

**Manual installs** need the [Kangaroo + UTTAF spare wheel PAK](https://github.com/21baronth/uttaf/releases/download/v2.17.1/UnderTheSand_Kangaroo_UTTAF17_Spare_42_P.pak) whenever UTTAF and Kangaroo are installed together. Keep it with all five mods. Update your installer from the [Mod Hub](https://21baronth.github.io/utsmods/) before adding more mods.

## Rebindable controls

Open **Settings → Keyboard and Mouse**. Use the arrow keys to highlight a binding, press **F2**, then press the new key. **Esc** cancels capture. **Backspace** outside capture resets the entire keyboard menu, including the original game controls. Choose an unused key to avoid conflicts.

- **K** stops the running engine from the driver’s seat. Use the usual ignition to restart.
- **U** resets added rotation while grabbing an object on foot.
- **V** rights a stationary, unhitched, overturned trailer within seven metres. Face it on foot, clear the area and unload loose items first.
- **I** toggles an activated flashlight on foot or while driving. **L** is reserved for hitching.

These replace the previous Ctrl+K, Ctrl+U, Ctrl+J and L bindings. Spawn shortcuts are unchanged. This release includes the controls in the main PAK. Remove the experimental `UnderTheSand_UTTAFControls_beta16_110_P.pak` if present before installing. Close the game and back up your saves. For manual upgrades, remove the previous UTTAF main PAK. Keep the required compatibility patches, even if their filenames mention earlier versions.

- **Spray cans** show the amount left. Aim at a paintable part to see how closely its color and metallic finish match the can. This percentage does not measure coverage.
- **Returning home** opens an English cargo reminder. Choose No to go back and secure loose items. The warning appears even with an empty vehicle.

UTTAF keeps the dragged-item collision fix from Beta 15.2. Close the game and back up your saves. For manual upgrades, remove the old UTTAF main PAK and any standalone GrabFix PAK. Use Road Rituals 1.0.1 for the five-mod combination. Some compatible patch filenames still mention earlier betas.

## Why start with UTTAF?

Even with the original vehicles, UTTAF gives you more control over a trip. Remap your keys, choose an engine for fuel economy or hauling, and fit tires for asphalt or sand. On the road, dashboard lights warn you when a part needs attention. You can patch a worn tire, check your battery charge and bring a hitched trailer home.

If an item gets stuck in your hand, use the Drop key to release it. Carrying a wheel is less likely to push a parked car. When you return home, the trip’s tunnel count resets and your best record stays in your save.

## How UTTAF supports other mods

With [Sierra](https://21baronth.github.io/utsmods/sierra.html) or [Wagon](https://21baronth.github.io/utsmods/wagon.html) installed, you can find their vehicles at the game’s usual roadside spawn points. UTTAF skips occupied spots and vehicles you have already discovered. Mod authors can register vehicles in 16 available slots.

The other four mods can run without UTTAF. If you use all five, the matching patches keep vehicle selection, [Kangaroo](https://21baronth.github.io/utsmods/kangaroo.html) parking and [Road Rituals](https://21baronth.github.io/utsmods/road-rituals.html) cat interactions working together. The installers choose these patches automatically.

## Installation

**In-game mod list and patch warnings** · The current installer includes the shared menu PAK and an offline repair app in `UnderTheSandREDUX/Content`. If a **PATCH WARNING** appears, choose **Exit & Fix Patches**. The app waits for the game to close, backs up conflicting patches and restores the required ones. Reopen the game after confirmation. With just the [menu PAK](https://21baronth.github.io/utsmods/downloads/UnderTheSand_BaronInstalledMods_40_P.pak), the button opens [Hub repair](https://21baronth.github.io/utsmods/?repair=1#web-install). Choose the game folder and review changes in desktop Chrome or Edge. Keep the original PAK names. Remove the menu PAK and BaronPatchRepair EXE with the last mod. The optional [Spawn Shortcuts PAK](https://21baronth.github.io/utsmods/addons/UnderTheSand_BaronSpawnShortcuts_41_P.pak) adds a guide to the pause menu. Place it in `UnderTheSandREDUX/Content/Paks`.

> **Compatibility warning** · With Kangaroo, Sierra or Wagon, add the matching patch for each. With all five, also add Combined. Missing or conflicting patches can affect pickups, returning home or cat interactions.

Close the game and back up %LOCALAPPDATA%/UnderTheSandREDUX/Saved/SaveGames. Use one method.

- **Windows installer** · Extract each ZIP to its own folder outside the game and run Install.cmd. Install the mods you want in any order. Each installer adds required patches and backs up obsolete ones offline. Never copy the entire Patches folder.
- **Manual PAK** · Move earlier versions out of UnderTheSandREDUX/Content/Paks. Copy the main PAK and only the matching files below into that folder. Keep their original filenames. [Select your mods to see every required patch](https://21baronth.github.io/utsmods/#patch-finder).
- **Changing mods** · After changing mods by hand, choose Exit & Fix Patches if a warning appears. Repair.cmd is also available in each ZIP. This updates patches without installing the parent mod. Backups go to UnderTheSandREDUX/Content/ModHubBackups. Check the console for warnings before starting the game.

Keep standalone Trailer Carryover separate from these mods.

## Manual compatibility PAKs

- [Sierra + UTTAF PAK](https://github.com/21baronth/uttaf/releases/download/v2.17.1/UnderTheSand_Sierra_v1.1.1_UTTAFbeta15_34_P.pak) · Use with Sierra and UTTAF to keep both pickups compatible with vehicle changes.
- [Wagon return · UTTAF PAK](https://github.com/21baronth/uttaf/releases/download/v2.17.1/UnderTheSand_Wagon_Return_UTTAFBeta14or15_27_P.pak) · Use with Wagon and UTTAF, even with Sierra installed.
- [All five · Combined PAK](https://github.com/21baronth/uttaf/releases/download/v2.17.1/UnderTheSand_BaronCombined_v36.1_35_P.pak) · Only for all five current mods. Keep Sierra + UTTAF and Wagon return · UTTAF. Remove the separate Wagon + Kangaroo and Road Rituals + Kangaroo patches. Keep the spare wheel patch.

## Combining all five mods

Use UTTAF 2.17.1, Sierra 1.1.1, Wagon 1.0.0, Kangaroo 0.5.1 and Road Rituals 1.0.1. Current installers handle the full set automatically. Manual installs require four compatibility files alongside the five main PAKs.

[Sierra + UTTAF PAK](https://github.com/21baronth/utssierra/releases/download/v1.1.1/UnderTheSand_Sierra_v1.1.1_UTTAFbeta15_34_P.pak) · [Wagon return · UTTAF PAK](https://github.com/21baronth/utswagon/releases/download/v1.0.0/UnderTheSand_Wagon_Return_UTTAFBeta14or15_27_P.pak) · [Kangaroo + UTTAF spare wheel PAK](https://github.com/21baronth/uttaf/releases/download/v2.17.1/UnderTheSand_Kangaroo_UTTAF17_Spare_42_P.pak) · [All five · Combined PAK](https://github.com/21baronth/uttaf/releases/download/v2.17.1/UnderTheSand_BaronCombined_v36.1_35_P.pak)

Remove Stock, Sierra104, Wagon + Kangaroo and Road Rituals + Kangaroo when using the full set. Keep the Kangaroo + UTTAF spare wheel patch. Other versions or mods that override these files may conflict.

## Features

### Control Remapping
- Open Settings → Keyboard to change your key bindings.

### Driving And Dashboard
- You can start the engine by pressing reverse. Remapped input works too.
- Opening a cabin door turns on the factory ceiling light when available. The light goes out when all cabin doors are closed, unless you switched it on manually.
- On supported dashboards, the oil, battery, coolant, and engine-condition lights blink when the value is above zero and below 20%. The light stays solid at zero or when the part is missing. It goes out at 20% or above.

### Battery System
- Batteries show their charge on a 0–14 scale.
- Vehicles keep their battery charge inside the home garage and outside in the yard, even with the lights on. Each vehicle is checked separately. Normal drain resumes when it leaves the home area. A running engine can still recharge the battery.
- Away from home, installed batteries use 0.25 percentage points per minute, including while the engine is running.
- Away from home, lights add to the base drain. Headlights add 1.75 points/min, auxiliary lights 2.00, the factory cabin light 0.25, hazards 0.15, and brake and reverse lights 0.10 each. With the engine off and headlights on, total drain is 2 points/min, or 0.28 on the 0–14 display.
- Running engines recharge at 1 point/min at idle, 2 at 1,500 RPM, 4 at 2,500 RPM, and 5 at 3,000 RPM before subtracting active loads.
- Detached batteries keep their charge.
- When the game generates a battery as loot, the starting-charge roll is 10% low (1–3/14), 65% medium (4–10/14), or 25% high (11–14/14).

### Trailers
- If you finish a trip with a trailer hitched, it comes back beside the blue container in the garage.
- Improved trailer stability and suspension.
- The hitch lets the trailer pivot left and right while keeping its original pitch and roll limits.
- Held items recognize contact with trailers.

### Home Garage
- You can use the engine hoist in the garage to display a spare engine.
- The steering-wheel display in the back stores 14 wheels.
- The tire racks hold 45 tires.
- Appearance editor. Interact with the framed picture beside the spawn bed to preview changes to gender, head, hair, eyebrows, and beard. Use the Gear arrows to try outfits, including the Trader outfit.
- When you return home, the last-driven vehicle takes the indoor bay if there is space. If another vehicle is already inside, the game tries to move it to a free outdoor bay first. If all outdoor bays are occupied, it skips the final move into the garage.
- The outdoor parking area uses the garage’s original concrete slabs, with the rear corner filled in and the patio edge extended.

### Engine Balance

Multipliers are relative to stock (1.00). Speeds are gearing targets.

| Engine | Power | Acceleration | Endurance | Fuel use | Oil use | Target (mph) | Role |
| --- | --- | --- | --- | --- | --- | --- | --- |
| VRUM-421 | 0.95 | 0.85 | 1.02 | 0.80 | 0.88 | 110 | Fuel economy and light trips. |
| VRUM-470 | 1.04 | 0.94 | 1.07 | 0.92 | 0.80 | 120 | Long-distance touring. |
| VRUM-550 | 1.18 | 0.87 | 1.18 | 1.08 | 0.98 | 115 | Durable workhorse. |
| VRUM-550M | 1.13 | 1.10 | 0.91 | 1.02 | 1.03 | 135 | Responsive highway cruiser. |
| SATAMA 300 | 1.23 | 1.16 | 0.81 | 1.22 | 1.16 | 128 | Quick launches. |
| SATAMA 500 | 1.40 | 1.01 | 0.96 | 1.33 | 1.15 | 140 | Heavy, fast hauling. |
| SATAMA 600 | 1.47 | 1.05 | 0.79 | 1.50 | 1.32 | 160 | Top-speed builds. |

### Vehicle Handling

Paired values are front/rear.

| Vehicle | Springs | Shock absorption | Brake pressure | Wheel travel (cm) | Center-of-mass offset |
| --- | --- | --- | --- | --- | --- |
| Badger | 76/72 | 4/4 | 94/73 | 10/10 | 4 cm lower |
| Buffalo | 156/153 | 8/8 | 64/33 | 12/12 | 8 cm rearward and 6 cm lower |
| Rhino | 124/115 | 9/8 | 92/68 | 15/15 | 8 cm lower |
| C0-BR4 | 116/112 | 9/9 | 98/72 | 12/12 | 2 cm lower |
| Varan | 180/170 | 9/9 | 95/72 | 10/10 | 4 cm lower |
| Sparrow | 158/152 | 9/8 | 94/68 | 9/9 | 12 cm rearward and 7 cm lower |
| Bear | 150/140 | 8/8 | 95/73 | 10/11 | 12 cm rearward and 8 cm lower |
| Hamster | 180/165 | 10/11 | 88/70 | 11/9 | 35 cm rearward and 13 cm lower |
| Sierra ’98 | 145/140 | 8.5/8.3 | 63/28 | 11/12 | 5 cm rearward and 3 cm lower |
| Sierra ’99 | 149/148 | 8.5/8.6 | 65/31 | 11/11 | 7 cm rearward and 4 cm lower |

Forward torque increases from the launch percentage to full torque at the listed speed.

| Vehicle | Launch torque | Full torque at (mph) | Handling notes |
| --- | --- | --- | --- |
| Badger | 65% | 42 | — |
| Buffalo | 78% | 35 | Steering gain 0.10 → 0.14 at the 100 speed point. |
| Rhino | 82% | 30 | — |
| C0-BR4 | 35% | 65 | — |
| Varan | 58% | 50 | — |
| Sparrow | 55% | 48 | Steering gain 0.25 → 0.20 at the 100 speed point. |
| Bear | 88% | 30 | Front steering limit 15° → 18°. |
| Hamster | 74% | 38 | to reduce rear lift under braking. Steering tapers at higher speeds to reduce rollover. |
| Sierra ’98 | 80% | 38 | — |
| Sierra ’99 | 76% | 42 | — |

### Tires

Changes are relative to stock.

| Tire | Asphalt grip | Asphalt wear | Sand/dirt grip | Sand/dirt wear |
| --- | --- | --- | --- | --- |
| Road tires | +8% | −10% | −12% | +15% |
| Off-road tires | −5% | +10% | +10% | −10% |

- New Tire Patching Kit. Hold the kit, aim at a tire with 1–69 durability, and press E. Each use spends one charge and restores one durability point, up to 70/100.
- Both trader layouts stock a Tire Patching Kit. Roadside Repair Tools spawns have a 50% chance to become a Tire Patching Kit.

### Flashlight
- Select a flashlight and press F to consume it and fill the beam timer to five minutes. Press I by default to switch it on or off, on foot or in a vehicle.
- Time only runs while the beam is on. Saving keeps the remaining time and whether the beam was on.
- When roadside loot or a trader slot rolls the flare category, the odds are 10% flashlight, 30% blue flare, 30% green flare, and 30% red flare.
- A fresh flashlight has a base price of 4,000, eight times the price of a regular flare.

### Vehicle Spawns
- The Sierra ’98, Sierra ’99, Outback, and Huntress can appear at natural vehicle spawn points. Random selection can revisit discovered models when the pool is exhausted. Active and saved vehicles are excluded.
- Before spawning a vehicle, the game checks for another vehicle within 6 metres horizontally of the spawn point. If the point is occupied or the game cannot find a collision-free placement, it skips the spawn.
- Vehicle mods can use one of 16 predefined registration slots to join the spawn pool.

### Other Fixes
- Improved the collision boxes on nine stock spoiler meshes, including their blades, mounts, and end plates.
- Fixed the tracking of both the current trip’s tunnel count and your best single-trip record for that save. Returning home resets the trip count and keeps the record.
- Fixed the cassette credit for The Top One Percent – Late Night Luxury Part 1, matching the printed label.
- If an item stays in your hand while its inventory slot is empty, press Q or your configured Drop control to release it.
- Disabled the extra wheel collision while holding a rim with a tire mounted to reduce the chance of pushing a parked vehicle.

## Testing and rollback

Installer 1.0.11 includes automatic patch selection and offline repair. The menu was checked against all 8,192 combinations of five mods and eight patches.

To roll back, close the game, move the new files out of Paks and restore the previous mods and matching save together. Avoid loading your only save without its required mods.

## SHA-256 checksums

- `UnderTheSand_BaronsUnderTheTweaksAndFixes_v2.17.1_26_P.pak` · `fdecaaf7b24e75cbb92b6cd984247a92838eeb572732a7f25c3001077d176c6e`
- `uttaf_v2.17.1_Installer.zip` · `9a4bdea954b82b96d43792d7d93b15347f79fc86494d1c6ce6b433b2c7d90ad8`
- `UnderTheSand_Sierra_v1.1.1_UTTAFbeta15_34_P.pak` · `b059f56fe335be61362e02a0c375a6058f286cdcbd3efbdb982f9317ea7f3b86`
- `UnderTheSand_Wagon_Return_UTTAFBeta14or15_27_P.pak` · `5d41ca2a6db97ecd1a2303db22609c2c9bbb6adc9826fc5907901d87c69854ec`
- `UnderTheSand_BaronCombined_v36.1_35_P.pak` · `54f835fab410074c3ef94a1732c20602977e775be56d788b42dd425c7da35ee8`

- `UnderTheSand_Kangaroo_UTTAF17_Spare_42_P.pak` · `8cb034debd82a03b8084cfdf8fc7e244345f4301973083c03dfe38f0df1a513a`

## Credits

UNDER the SAND belongs to IndieMax. Mod design by Baron, with implementation and testing assistance from OpenAI Codex (GPT-6). Third-party model and texture rights remain with their owners.
