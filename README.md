CURRENT UPDATE: Baron's Under the Tweaks and Fixes, v2.0 beta 14

Complete list of features on the mod so far:

CONTROL REMAPPING
- Open Settings → Keyboard to change your key bindings.

DRIVING AND DASHBOARD
- You can start the engine by pressing reverse. Remapped input works too.
- Opening a cabin door turns on the factory ceiling light when available. The light goes out when all cabin doors are closed, unless you switched it on manually.
- On supported dashboards, the oil, battery, coolant, and engine-condition lights blink when the value is above zero and below 20%. The light stays solid at zero or when the part is missing. It goes out at 20% or above.

BATTERY SYSTEM
- Batteries show their charge on a 0–14 scale.
- Installed batteries use 0.25 percentage points per minute, including while the engine is running.
- Lights add to the base drain. Headlights add 1.75 points/min, auxiliary lights 2.00, the factory cabin light 0.25, hazards 0.15, and brake and reverse lights 0.10 each. With the engine off and headlights on, total drain is 2 points/min, or 0.28 on the 0–14 display.
- Running engines recharge at 1 point/min at idle, 2 at 1,500 RPM, 4 at 2,500 RPM, and 5 at 3,000 RPM before subtracting active loads.
- Detached batteries keep their charge.
- When the game generates a battery as loot, the starting-charge roll is 10% low (1–3/14), 65% medium (4–10/14), or 25% high (11–14/14).

TRAILERS
- If you finish a trip with a trailer hitched, it comes back beside the blue container in the garage.
- Improved trailer stability and suspension.
- The hitch lets the trailer pivot left and right while keeping its original pitch and roll limits.
- Held items recognize contact with trailers.

HOME GARAGE
- You can use the engine hoist in the garage to display a spare engine.
- The steering-wheel display in the back stores 14 wheels.
- The tire racks hold 45 tires.
- Appearance editor. Interact with the framed picture beside the spawn bed to preview changes to gender, head, hair, eyebrows, and beard. Use the Gear arrows to try outfits, including the Trader outfit.
- When you return home, the last-driven vehicle takes the indoor bay if there is space. If another vehicle is already inside, the game tries to move it to a free outdoor bay first. If all outdoor bays are occupied, it skips the final move into the garage.
- The outdoor parking area uses the garage’s original concrete slabs, with the rear corner filled in and the patio edge extended.

ENGINE BALANCE
- Each engine has its own tuning profile. Power / acceleration / endurance / fuel use / oil use. Speeds are gearing targets.
VRUM-421 — 0.95 / 0.85 / 1.02 / 0.80 / 0.88 · 110 mph · Fuel economy and light trips.
VRUM-470 — 1.04 / 0.94 / 1.07 / 0.92 / 0.80 · 120 mph · Long-distance touring.
VRUM-550 — 1.18 / 0.87 / 1.18 / 1.08 / 0.98 · 115 mph · Durable workhorse.
VRUM-550M — 1.13 / 1.10 / 0.91 / 1.02 / 1.03 · 135 mph · Responsive highway cruiser.
SATAMA 300 — 1.23 / 1.16 / 0.81 / 1.22 / 1.16 · 128 mph · Quick launches.
SATAMA 500 — 1.40 / 1.01 / 0.96 / 1.33 / 1.15 · 140 mph · Heavy, fast hauling.
SATAMA 600 — 1.47 / 1.05 / 0.79 / 1.50 / 1.32 · 160 mph · Top-speed builds.

VEHICLE HANDLING
- Spring strength, shock absorption, brake pressure, and wheel travel are listed front/rear. Forward torque increases from the launch percentage to full torque at the listed speed.
Badger — Springs 76/72, shocks 4/4, brakes 94/73, travel 10/10 cm. Center of mass 4 cm lower. Launch torque 65% → full at 42 mph.
Buffalo — Springs 156/153, shocks 8/8, brakes 64/33, travel 12/12 cm. Center of mass 8 cm rearward and 6 cm lower. Steering gain 0.10 → 0.14 at the 100 speed point. Launch torque 78% → full at 35 mph.
Rhino — Springs 124/115, shocks 9/8, brakes 92/68, travel 15/15 cm. Center of mass 8 cm lower. Launch torque 82% → full at 30 mph.
C0-BR4 — Springs 116/112, shocks 9/9, brakes 98/72, travel 12/12 cm. Center of mass 2 cm lower. Launch torque 35% → full at 65 mph.
Varan — Springs 180/170, shocks 9/9, brakes 95/72, travel 10/10 cm. Center of mass 4 cm lower. Launch torque 58% → full at 50 mph.
Sparrow — Springs 158/152, shocks 9/8, brakes 94/68, travel 9/9 cm. Center of mass 12 cm rearward and 7 cm lower. Steering gain 0.25 → 0.20 at the 100 speed point. Launch torque 55% → full at 48 mph.
Bear — Springs 150/140, shocks 8/8, brakes 95/73, travel 10/11 cm. Center of mass 12 cm rearward and 8 cm lower. Front steering limit 15° → 18°. Launch torque 88% → full at 30 mph.
Hamster — Springs 180/165, shocks 10/11, brakes 88/70, travel 11/9 cm. Center of mass 35 cm rearward and 13 cm lower to reduce rear lift under braking. Steering tapers at higher speeds to reduce rollover. Launch torque 74% → full at 38 mph.
Sierra ’98 — Springs 145/140, shocks 8.5/8.3, brakes 63/28, travel 11/12 cm. Center of mass 5 cm rearward and 3 cm lower. Launch torque 80% → full at 38 mph.
Sierra ’99 — Springs 149/148, shocks 8.5/8.6, brakes 65/31, travel 11/11 cm. Center of mass 7 cm rearward and 4 cm lower. Launch torque 76% → full at 42 mph.

TIRES
Road tires — On asphalt, +8% grip and −10% wear. On sand and dirt, −12% grip and +15% wear.
Off-road tires — On asphalt, −5% grip and +10% wear. On sand and dirt, +10% grip and −10% wear.
- New Tire Patching Kit. Hold the kit, aim at a tire with 1–69 durability, and press E. Each use spends one charge and restores one durability point, up to 70/100.
- Both trader layouts stock a Tire Patching Kit. Roadside Repair Tools spawns have a 50% chance to become a Tire Patching Kit.

FLASHLIGHT
- Select a flashlight and press F to consume it and fill the beam timer to five minutes. Press L to switch it on or off, on foot or in a vehicle.
- Time only runs while the beam is on. Saving keeps the remaining time and whether the beam was on.
- When roadside loot or a trader slot rolls the flare category, the odds are 10% flashlight, 30% blue flare, 30% green flare, and 30% red flare.
- A fresh flashlight has a base price of 4,000, eight times the price of a regular flare.

VEHICLE SPAWNS
- The Sierra ’98, Sierra ’99, Outback, and Huntress can appear at natural vehicle spawn points. Random selection skips vehicles already discovered in your save and supported mod vehicles already present in the world.
- Before spawning a vehicle, the game checks for another vehicle within 6 metres horizontally of the spawn point. If the point is occupied or the game cannot find a collision-free placement, it skips the spawn.
- Vehicle mods can use one of 16 predefined registration slots to join the spawn pool.

OTHER FIXES
- Improved the collision boxes on nine stock spoiler meshes, including their blades, mounts, and end plates.
- Fixed the tracking of both the current trip’s tunnel count and your best single-trip record for that save. Returning home resets the trip count and keeps the record.
- Fixed the cassette credit for The Top One Percent – Late Night Luxury Part 1, matching the printed label.
- If an item stays in your hand while its inventory slot is empty, press Q or your configured Drop control to release it.
- Disabled the extra wheel collision while holding a rim with a tire mounted to reduce the chance of pushing a parked vehicle.

INSTALLATION
- Beta 14 comes as one UTTAF PAK. Place it in UnderTheSandREDUX\Content\Paks and keep Sierra, Wagon, and Camper Mini installed.