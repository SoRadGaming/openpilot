# CHANGELOG — serial steering for HONDA_ELESYS

openpilot-side changes for the 2013–2015 Accord with the EPS-LKAS gateway board,
which translates openpilot's `0x0E4` onto the car's 9600-baud LKAS serial link.
Newest first. Routes are the owner's sunnypilot routes.

Two repositories move together: this one and `SoRadGaming/opendbc` (the
`opendbc_repo` submodule). Both land on **master**. The comma does not install
from this repo: it runs `SoRadGaming/openpilot`, branch `sunnypilot`, which a
GitHub Action there mirrors from this repo's master once master's CI build and
unit tests pass (`docs/fork/README.md`, "How the car gets updates").

The board's own history is in `S:\Software\EPS-LKAS\CHANGELOG.md`. The protocol
is `docs/SP_GATEWAY_FIRMWARE.md`.

---

## 2027-01-02 — all of it in one version: the lane change sign, the better held set speed, 'brake sooner', and a switch for softer stops (branch `next-0104`; not driven when this was written; opendbc `softstop-0103`; panda and the boards unchanged)

Four things are new against the version in the car now (`731ffebea`). Three are on, one is off. Each has its own entry below.

* **A small sign when openpilot will not change lanes. On.** It shows why: 'edge' or 'car'. The white road edge lines are gone.
* **The set speed is held better. On.** The car sags less, also in town from 38 km/h. Raise the set speed and the car drives up to
  it by itself, when no car is near.
* **Your car brakes sooner when the car ahead brakes hard. On now.** Until now it only wrote in the log what it would have done. If
  you had set it to Off, it stays Off.
* **A softer end of firm stops. Off.** This is a new switch. With it off the car stops exactly as before.

### The first drive

* **Leave "Softer end of firm stops (testing)" off.** Try it later, on a drive with nothing else new. Otherwise you cannot tell
  which change made a stop different.
* **By day, on a dry road you know.** None of this has been driven yet.
* **Keep your foot ready at the first red lights.** The car can arrive faster than before, usually by 0 to 3 km/h and at worst by
  about 10, so the braking can feel later and firmer.
* **After a big raise of the set speed, look further ahead than the car does.** It comes up to slower traffic faster. In 96
  simulated cases in which a slower car ahead then stopped hard, the cars touched in 17. With the version in your car now it is 3.
  In a second, fuller simulation it was 64 of 240, against 9. Your own foot and the car's own collision braking are in neither.
* **Do not wait for openpilot's collision warning.** It can come later than before, because the car is already braking. In
  simulations of very hard traffic it was up to about 3.5 seconds later, sometimes it came only a moment before the cars touched,
  and in 8 of 1,668 cases it did not come at all before they touched, where it would have come without 'brake sooner'.
  The car's own collision braking (CMBS) is not touched.
* **If something feels wrong, note the time and switch off that one part.**

### How to switch each part off

| part | where | when it counts |
|---|---|---|
| lane change sign | sunnylink: **Visuals > HUD > "No Lane Change Sign"** | within seconds, also while driving. The white lines and the big orange alerts come back |
| held set speed | on the comma: **Settings > driving > "hold set speed"**, or sunnylink: **Vehicle > Honda > "Hold the Set Speed"** | within a few seconds, also while driving. The older version of it is then off too |
| brake sooner | sunnylink: **Vehicle > Honda > "Brake Sooner for a Hard-Braking Car"**, Off | only with the car off, from the next drive |
| softer stops | sunnylink: **Vehicle > Honda > "Softer end of firm stops (testing)"** | it is off. Only with the car off, from the next drive |

**Before you go back to an older version, set "Brake Sooner for a Hard-Braking Car" to Off.** Live stays saved, and the older version
then brakes sooner too, but by the radar alone, without asking the camera.

### Good to know

* **Just after 'brake sooner' acted, the car can brake a little softer than without it**, by about 0.1 m/s². It began sooner, so it
  needs less.
* 'Brake sooner' helps a little with the slower traffic above: 17 of 96 with it, 21 without. That is as long as the camera sees the
  car ahead slowing. When it does not, 'brake sooner' does nothing.

### Checked with the three that are on

These figures were worked out just before the switch for softer stops was added. That switch is in another part of the program, and
with it off 1,710 simulated stops gave the same brake commands as before. Softer stops and 'brake sooner' both on was simulated
afterwards, in 240 hard stops behind a car: no new contact, and at most 18 cm nearer.

* **Recorded drives:** 870 hard situations from 130 drives, most of them with you at the wheel, worked out as if openpilot had
  driven. 'Brake sooner' acted in 465. No new contact. A collision warning came in 5 of them without it. With it the warning came
  in the same 5, at the same moment, and in 1 more. The tightest gap was 0.4 m larger on average. In 2 it was smaller, by 11 and
  12 cm.
* **600 very hard made-up scenes:** contact in 187 without 'brake sooner' and in 181 with it, none of them new.
* **A slower car first seen 90 to 130 m ahead, which then stops hard**, in two sets of made-up scenes: contact in 39 of 192
  without 'brake sooner' and in 29 with it, and in 109 of 144 and 100 in the harder set. None of them was new, and none was at a
  higher speed.
* **The two do not pull against each other.** In 299,643 plans on recorded drives they never acted at the same moment: the speed
  hold lets go of the gas before 'brake sooner' acts. With 'brake sooner' on Off or Shadow the plan is exactly that of
  `next-0103`.
* In the made-up scenes the camera sees the car ahead slowing, a little late.
* **The hints of "hold set speed" on the comma** (hold your finger on it) are new and say the same as this entry. Each fits on
  its card.

`test_lead_brake_speed_hold.py` (2 tests, new), `test_driving_settings.py` (13).

## 2027-01-02 — a switch for a softer end of firm stops, off (branch `soft-0103`, on `next-0103`; opendbc `softstop-0103`; never driven; panda and the boards unchanged)

At a red light the car often still brakes firmly when the wheels stop. That is the jolt at the very end. There is now a switch that
takes some of it away. **It is off, and with it off the car brakes exactly as before.**

### What it does when you turn it on

* In about the last half second of a firm stop the brake eases off a little while the wheels still turn. Once the car stands, the
  brake holds as hard as before.
* **The stop ends softer**: in simulation the car slowed by about 0.7 instead of 1.1 m/s² as it came to rest.
* **The price: the car rolls a bit further.** Usually about 3 cm, at most about 40 cm, and up to about 1.2 seconds longer. The
  longest ones were with weak brakes, on a level road or a slight downhill. It always came to rest.
* Gentle stops and very hard stops are not changed. Your own brake pedal and the car's own collision braking (CMBS) work as before.

### How to try it

* In sunnylink, under Vehicle with the other Honda switches: **Softer end of firm stops (testing)**. Only while the car is off; it
  applies at the next drive. It is not on the comma's own screen.
* It does nothing unless **Dynamic Longitudinal Learning** is on, and nothing in stock ACC mode.
* **Do not turn it on for the first drive with the new speed hold.** Otherwise you cannot tell which of the two made a stop
  different. First drive without it, then a drive with only this new.
* Watch how close you stop to the car ahead. This switch does not know how near that car is: in 8 of 2,840 simulated stops the car
  touched it at about 1 km/h, where it would otherwise have stopped less than 30 cm behind. If you stop too close, turn it off.

**Nothing of this has been on the road.** The numbers are from simulated stops: 1,080 on a fixed list and 2,400 random ones, with
weak and strong brakes, up and down hills, and a slope reading that is up to 1 degree wrong. With the switch off, 1,710 simulated stops
gave the same brake commands as the code before, in every frame. Details: `docs/fork/CAR-HONDA-ACCORD-9G-AU.md` 7.8.

## 2027-01-02 — the set speed is held better, also below 50 km/h (branch `hold-0102`, on `nsw-0101`; not driven when this was written; opendbc, panda and the boards unchanged)

The first version of 'hold set speed' (in the entry for `speedhold-0101` below) helped, but the car still sagged 2 to 3 km/h, and
at 60 it was more than 2 km/h too slow for half of the time. This is the second version of the same rule, with the same switch.

### What you will notice

* **The car stays closer to the speed you set.** In replays of your drives with the current driving model it is on average 2.0
  km/h under at 50 to 69, 0.6 at 70 to 89 and 1.1 at 90 to 115. The version before gave 3.1, 2.3 and 1.6, and the drives
  themselves about 5.
* **It now works in town too**, from 38 km/h, and in full from 45. Before, nothing happened below 50.
* **Raise the set speed and the car drives up to it**, also from 60 to 80 or 90. Before, it did nothing until you were within 15
  km/h. With a slower car ahead it does not: a raise only counts while no car is nearer than 5 seconds, and the rule takes you no
  nearer than that. Once that car is gone it still knows, and drives up to the speed you set. It does not count when you go up in
  single steps of 1 km/h.
* **A higher limit that the car takes over by itself** (speed limit assist, at 80 km/h and above) counts as a raise too, so the car
  then drives up to it.
* **A raise does not last for ever.** A touch of the gas ends it. So does losing 10 km/h, whatever slowed the car: an exit, a bend, a
  light, a queue, or a slower car you come up to. And so does a speed limit that falls again, under the set speed.
  After that it is as at any other time: if the car is more than 15 km/h under the set speed, it stays there until you raise the set
  speed again. You can still set 90 in an 80 zone, and a limit that is only lost ends nothing.
* **Lower the set speed when you leave the road.** If the car loses less than 10 km/h at an exit and the map shows no lower limit, it
  still drives up to your set speed there. In a simulation that was 54 to 79 in 20 seconds. It never happened in 18 hours of your
  older drives.
* **Switching cruise on is no raise**, also when it comes on at 105 while you drive 60. A press in the first quarter of a second
  after that, or after you let go of the gas, does not count either. The next raise does.
* **More gas.** Up to 0.50 m/s² on aggressive, 0.25 on standard and 0.17 on relaxed; a fifth less at 70 and under.
* **Behind a car** it closes up to about 2 seconds, and at 50 and under it stays 3 seconds away. That is about as before.
  After a small raise, up to about 15 km/h, it does the same: the 5 seconds matter only for a bigger raise.

### The price: you reach lights and slower traffic faster

**Slower traffic.** Raise the set speed a lot on a free road and the car drives up to it by itself. So it comes up to slower cars at
that speed. The version in your car now does not get up to that speed by itself. In simulations the slower car then stopped hard (3 to
5 m/s²). With the new rule the cars touched in 21 of 96 cases, and with the version in your car now in 3 of 96. In the second
simulator it was 35 of 48 against none. **This is a real price of the new rule.** It is the speed that does it: a car that already
drives that fast touches without any rule too, in 19 of 96 and in 14 of 24. openpilot then follows at about 1.8 seconds, and that is
not enough for a stop that hard. After a big raise, look further ahead than the car does.

(These figures are without 'brake sooner', the next entry. With it on Live the 21 become 17 and the 19 become 13, as long as the
camera sees the car ahead slowing.)

**Lights.** Braking begins at the same place as without the rule. But the car now really drives the speed you set until then, so it
can arrive faster, and the braking can feel later and firmer. In replays that is usually 0 to 3 km/h. At a light the worst was about
10 (69 instead of 60, 61 instead of 50). At a turn-off it was 16, just after the set speed had been raised: 80 instead of 64. At about
one slow-down in six the gas is still on shortly before the brakes. **Keep your foot ready at the first lights.** If a stop feels
late, switch it off, also while driving, and say which light.

### Found while building it

* Raise the set speed from 60 to 90 behind a car that drives 60, and the new rule closed up from 3.5 to 2 seconds. When that car
  then stopped hard, simulations ended in contacts that the version before did not have: 10 of 60, and 10 of 36 in the second
  simulator. With the 5 seconds: none.
* The same happened with that car 7 seconds ahead: the rule let go at 5 seconds, but the car rolled on with the speed it had
  gained. 9 of 120, and 22 of 96. It now also aims for 5 seconds: none.
* When the car had slowed for a bend, the rule took the end of the bend for a raised set speed and drove all the way up. That needs the
  bend rule live or Smart Cruise Control's vision on; in your car one only logs and the other is off. An older test found it. Now only the
  set speed itself counts.
* Switching cruise on could count as a raise. The car writes the new set speed, 105, a few thousandths of a second after cruise is
  on. If the planner looked in between, it saw the old 60 first and then 105, and drove up to 105 by itself: 72 after 10 seconds and
  105 after 45 in a simulation. In your logs it would have looked in between 4 times of 70. Now it only notes the set speed for the
  first quarter of a second.
* A raise was remembered for too long. Raise it from 95 to 110 behind a car at 98, take an exit two minutes later, slow to 60, and
  ten seconds after the turn signal goes off the car sped up by itself: 73 after 20 seconds, 107 after 40. Now it stays under 60.
* The same with a wrong limit in the map. On a road marked 80 the map says 110 for 4 seconds, and the car takes that over. Back at 80
  it still drove on to 110 by itself, in less than 20 seconds. Now it gets to 86, and then slowly comes back.
* You often press + before the map shows the new limit. At first only the limit at that moment was remembered, so a fall back to it at
  a side road ended nothing. Now the highest one since then counts.
* **What stays:** a wrong limit that lasts longer still takes the car up, if you leave the set speed there. That is from about 10
  seconds for 110 instead of 80, and from about 4 for 100 instead of 80. By then the car is so close to the new set speed that the
  rule holds it there, as at any other time. Press '-' when the sign on the screen asks for it.

### Checked

* The car's own planner over the recorded drives, and two simulators written independently of each other. In 523 recorded
  slow-downs the plan never reaches the point where the brakes come on later than the model asks, and is never weaker below it.
* In 18 hours of your older drives 126 raises would have counted. 21 of them now end before the car got there or you ended them: 17
  because the car had lost 10 km/h, and 4 because the limit fell. In those 4 you or the car lowered the set speed within 3 seconds
  anyway. Together the 21 take away about 35 seconds in which the rule could have given gas on a clear road.
* With the switch off the plan is that of no rule at all, frame by frame (a unit test, and 31,773 recorded frames).
* Every text says what it does now, and a test ties the numbers on the comma 4 and in sunnylink to the numbers in the rule.
* A replay is not a drive. In it the driving model does not notice that the car is faster.

`speed_hold.py`, `test_speed_hold.py` (53 tests), `test_driving_settings.py` (13). The figures are in
`docs/fork/CAR-HONDA-ACCORD-9G-AU.md`, 10.9.

## 2027-01-01 — brake sooner behind a hard-braking car, live on trial (branch `lead-0101`, on `next-0101`; not driven when this was written; opendbc, panda and the boards unchanged)

Until now this only wrote in the log what it would have done. Now it brakes.

### What you will feel

* **When the car ahead brakes hard, your car begins to brake a moment sooner.** 0.2 to 0.3 s on average; often less, now and then
  over half a second. That leaves a little more room while both cars slow: 0.2 m on average at the tightest point, 2 m at most, and
  0.7 m on average if the drives in which you took over are followed on past that moment. Once both stand still, the gap is about
  what it was.
* **Most of the time you will not notice it.** It acts about 10 times an hour. The braking asked for is clearly firmer than before
  3 or 4 times an hour.
* **Now and then the first bite is sharper**, about once in two hours. The hardest braking stays as it was in most cases; in 8 of 176
  it was clearly harder.
* **It acts only while the camera sees the car ahead slowing too.** Radar alone is not enough any more. If the camera has lost that
  car, sees another one or sees no braking, your car brakes as it did before.
* **Just after it acted, it can ask for a little less braking than without it**, because it began sooner. In the recorded drives that
  was 0.12 m/s² at most (2.65 instead of 2.78), in made-up traffic 0.22.
* **openpilot's collision warning can come later, because the car is already braking.** In 600 very hard made-up scenes a warning
  came both with and without this in 116: later in 23 of them, sooner in 35, at about the same time in 58. At worst it was 1.9 s
  later. Where the car comes up fast to one that then stops hard, it was 2.2 s at worst, and about 3.5 s in a later, wider check. In
  some scenes it then came only a moment before the cars touched, or not at all, so do not wait for it. In the recorded drives there were only 5 warnings to compare, and none came
  later. The car's own collision braking is not touched.
* **Your pedals come first.** With your foot on the gas openpilot does not brake, with this or without. If you lift off and the
  helper has seen the car ahead braking, the brake comes at once, without the usual soft start. In the recordings that happened
  about 1.4 times an hour, with up to 1.1 m/s² more braking than without the helper (openpilot's hardest braking is about 3).
* **It can be wrong now and then.** That would feel like about one second of firmer braking behind a car that is already slowing,
  and then it fades. There is one clear case in the 39 hours of recordings, in a stretch you drove yourself. If you feel one, please
  note the time.

### How to switch it off

In sunnylink, with the car off: **Vehicle > Honda > "Brake Sooner for a Hard-Braking Car"**. Off, Shadow (log only, as until now) or
Live. It counts from the next drive.

* Your comma had "Shadow" saved. The update changes that to Live. If you had it on Off, it stays Off. What you choose after that
  stays, as long as you do not go back to an older version.
* **Before going back to an older version, set it to Off.** On Live the older version would also brake, and it still goes by radar
  alone. Do not use Shadow for this: when you come back to this version, Shadow turns into Live again. Off stays Off.
* If the saved setting is ever damaged, it counts as Shadow: it only logs, and the app shows Shadow.

### Checked

* **Recorded drives: 134, 39 hours.** In the 18 hours in which openpilot drove, it acted 176 times. The car ahead really was
  braking every time, never a false alarm. No contact, no new warning.
* **Later in the same stop it can end a little closer.** Having braked sooner, the car is slower and then brakes more gently. In
  the first 8 s the gap was never smaller than without it. In 4 of the 176 the car came to rest, or nearly, 6 to 27 cm closer, 11 to
  16 s later. (Worked out with a slow brake: 6 of 176, 35 cm at most.)
* **225 more situations in which you drove yourself**, worked out as if openpilot had: 0.4 m more room on average, 6 of them 5 to
  27 cm closer at the end, no contact.
* **How strict the camera check is** was chosen on half of these drives and then tried once on the other half. It keeps 93% of the
  room that radar alone gained. Radar alone acted once on a car that was not braking; with the camera check it did not.
* **Made-up traffic, 1,560 pairs**: cut-ins, chains of cars, stop and go, radar faults, a blind camera, a foot on the gas. No new
  contact, 73 contacts fewer. With a blind camera it did nothing, and with a radar fault it did nothing as long as the camera was
  right. With a radar fault and a wrong camera at the same moment it braked firmly for a short time in 18 of 72 cases: up to
  1.4 m/s² more, for about 1.5 s, no contact.
* **Together with the held set speed, the red-light stop, the smaller queue gap and close follow:** the same drives and scenes with all
  of them on. Close follow and this never acted at the same moment, and there was no new contact. That was with the first version of
  the held set speed. With the second it was run again: see the entry for `next-0104` at the top.
* **One fault was found and fixed on the way:** a touch of the gas just after it had acted could bring the brake back 0.4 s late.
* Off and Shadow give exactly the plan of `next-0101` (176,370 plans from recorded drives).

### What is not known yet

* It has not been driven. The full recordings are from driving models older than the one you use now. With your model only the
  helper's own log lines of four drives could be used: the camera agreed in 90% of the hard braking.
* Dark is checked: it acted in 89% of the hard-braking situations at night, 92% by day. Rain is not: the logs do not say when it rained.
* It cannot do more than the brake can. If the car ahead brakes far harder than yours is able to, contact comes later and at a lower
  speed of yours. The difference in speed can still be higher then, because the other car has slowed further.

`lead_brake_assist.py` (`cam_only`, `camera_slowing`, `still_braking`), `longitudinal_planner.py`, `params_keys.h`
(`LeadBrakeAssistMode` "2", `LeadBrakeAssistModeMigrated`), `lead_brake_mode.py` (new: how the setting is read),
`params_migration.py`, `sunnylinkd.py`, `vehicle.yaml`. Tests: `test_lead_brake_assist.py` (46), `test_params_migration.py` (15).

## 2027-01-01 — a small 'no lane change there' sign, and no white road edge lines (branches `edge-0101` and `sign-0102`; not driven when this was written; opendbc, panda and the boards unchanged)

You picked the small sign from the sheet of pictures, and then asked for the left one to come out on the right of the steering
wheel. Both are built. The orange EDGE box top left and top right is gone.

* **You signal left and openpilot will not change lanes:** a small black tab comes out of the black bar, directly right of the
  steering wheel. On it a grey arrow runs into a white wall, with the small word 'edge'. With a car in the blind spot it is a
  small white car and the word 'car'.
* **You signal right:** the same sign, mirrored, on the same black tab in the bottom right corner.
* **You push the wheel anyway:** the wall flashes orange twice, with the one chime you know. It is never orange otherwise. The
  road edge on that side flashes with it.
* **Sometimes it flashes without the chime:** while openpilot asks you about a speed limit, and for up to 5 seconds after it says
  that the set speed has changed. Those messages have their own sound, and it goes before this chime. The sign stays up then.
* **The steering wheel stays, always.** The sign never covers it and never changes it. When a warning or any other alert comes, the
  sign is gone on that very picture, also in the middle of a flash.
* **No white road edge lines any more.** They were up all the time and said nothing. One is there only while the sign says
  'edge', on that side. The other case is your foot on the gas: openpilot draws its lines white then, so the green edge line
  below is white for that time, as it always was.
* **The green edge line stays.** It is there where the camera does not see the lane line next to it. It now fades in and out
  slowly, where it used to jump.
* **The sign does not flicker.** It is up for at least a second, also when the blinker was on for only a moment. When the lane
  change is allowed, it waits 0.2 seconds and then fades away in 0.2 seconds. When a lane change begins, it fades away in 0.2
  seconds, without the wait.
* **Beside the map** there is no black bar, and the wheel lies on the road picture. The left sign stands on its own black tab
  there, right of the wheel. It is where the middle of the steering arc is, so the arc is away while that sign is up.
* **On the right the sign hides the confidence ball when the ball is low.** Low means openpilot is not sure: the ball is orange
  there, or red, and red is when it is least sure. So you do not see that while the sign is up. The ball comes back after the
  sign, or before that if it climbs well clear of it. A high ball stays where it is. The close follow mark is away while the
  sign is up.

It is all behind the setting 'No Lane Change Sign' (before: 'Lane Change Block Tile'). With it off you get the white lines and
the big orange alerts of the original back. When openpilot refuses a lane change has not changed.

### Checked

* Every alert openpilot has, 189 of them, set off in the middle of the first flash: the sign is gone on that picture, but for the
  few alerts that draw nothing. One picture later the whole screen is, pixel for pixel, as if it had never been there. Five kinds
  of alert also in each of the sign's eight states, on both sides and with the map open.
* The steering wheel on every picture, from before the sign to after it: pixel for pixel the wheel without the sign, with
  openpilot steering, overridden and off, in green, white and orange.
* No road shows between the black bar and the tab, by day or by night. Apart from the white road edge line nothing else changes
  with the left sign: the speed limit question, the curve, the distance bars, the set speed, the confidence ball and the steering
  arc are as they are without it, but for the arc beside the map.
* 54 refused lane changes in your logs: the shortest was 0.05 s, the longest 7.4 s, one in five under 0.75 s. That is where the
  one second comes from. 0.2 s and 7 s are both tested as one sign that comes once and goes once.
* The green line on four drives (19 minutes of steering, older driving models): it used to come up 7 times a minute, mostly for less
  than half a second. Now it comes up twice a minute, and never in one step.
* Day and night, map open and closed, a speed limit question at the same time, and the setting off: that is the original
  picture, pixel for pixel. All of this is the real drawing code on a PC. Nobody has seen it move in the car yet.
* One fault found in a second check and fixed: if the driving model gave no number for a lane line, the screen program stopped with
  an error. Now it draws on, without a green edge line there, and the next good number is drawn as always.

`hud_lane_block.py` (`LaneBlockSign`), `hud_road_edge.py` (new), `hud_renderer.py`, `confidence_ball.py`, and small places in the two
files of upstream's, `augmented_road_view.py` and `model_renderer.py`. Tests: `test_hud_lane_block.py` (42, new for the sign),
`test_lane_block_alert.py` (16).

## 2027-01-01 — a better check for the NSW speed-zone updates (branch `nsw-0101`, on `next-0101`; in the car only a warning changes; opendbc, panda and the boards unchanged)

Once a week GitHub fetches Transport for NSW's speed zones, checks them and publishes them for the car. Since the end of October
that check has stopped every update, so the car still has the data of 11 October. It is right to stop a limit that goes up, but it
also stopped for roads that were only drawn again, and it could not see a raised limit on such a road.

### What changes

* **A road that was only drawn again no longer stops the update.** It is compared with the old road at the same place and in the
  same direction, every 20 m.
* **A raised limit on a road that was drawn again now does stop it.** One had passed: 0.88 km went from 80 to 100 in the update of
  4 October.
* **A school zone above 40 stops it too.** Nothing looked at that before.
* **Data that was held back is kept for 30 days** on the run's page, so that it can be looked at. It is never published from there.
* **The run's page lists the raised stretches and the longest new roads at 90 or more**, with their positions.

The last two need the matching change to the job itself, in `SoRadGaming/openpilot`. The others work without it.

### In the car: pressing update clears the warning

"NSW speed zones need attention" came up once the data was 60 days old. Update then answered "up to date", because GitHub had
nothing newer, and the warning stayed. Now the 60 days count from the last check that got an answer, so the warning goes within
seconds of a check, also when nothing newer exists. A check that failed (no network) does not clear it. It comes back after 60 days
without a check, and it still comes 60 days before the school calendar ends. The maps page always shows how old the data is.

### What it cannot see

* A raise shorter than 100 m on a road that was drawn again, until they add up to 5 km.
* Raises that end below 90, until they add up to 20 km.
* A road at 90 or more that was not in the old data, or was drawn more than 40 m from it: listed, and stopped above 50 km in all.

With 'force' everything in the review goes through, as before, and the data is fetched again. So look first, and publish on the
same day.

### Checked

* The job's own steps on this PC with Transport for NSW's real data of September. 2,835 km drawn again at the same limits: the old
  check stops, the new one publishes. One line of 380 m raised from 60 to 100 in it, or three school lines from 40 to 80: stopped,
  and the data is kept. A zone type nobody knows: stopped, and nothing is kept.
* Planted on the real map: one-way roads raised, 255 of 255 found; raised and turned round, 243 of 255; one carriageway of a
  divided road, 100 of 100; a second, faster line on a slow road beside a motorway, 116 of 120.
* False alarms: none when 2,835 km spread over the state moved by up to about 6 m; 0.2 to 0.6 km when whole districts did.
* Not run on GitHub yet.

## 2027-01-01 — the held set speed and the five small fixes together (branch `next-0101`, on `limit-0101`; pushed 2027-01-01, not driven yet; opendbc, panda and the boards unchanged)

`speedhold-0101` and `small-0101` joined on what the car installs since 2027-01-01 (534cfc484). The code is the sum of the two.
One thing is new when they are together:

* **At a drop of 30 km/h, such as 110 to 80, the dash stays quiet more often.** It does not flash a new number when you drive more
  than 25 km/h above it, and the car now really drives 109 to 110 there and not 105. Simulated for 110 to 80 and 90 to 60: quiet
  in 39 of 60 cases, 20 of 60 without the hold. The box on the comma asks as before, for the same key and number, and + is an
  ordinary step in these questions. Drops of 10 and 20 km/h are as before.

Slowing after a - begins at most 0.10 s later than without the hold (1,362 drops). With 'hold set speed' off the plan is exactly
that of 534cfc484 (168,519 plans from recorded drives, 176,640 simulated).

## 2027-01-01 — five small fixes from open pull requests (branch `small-0101`, on `limit-0101`; pushed 2027-01-01, not driven yet; opendbc, panda and the boards unchanged)

None of the five faults has been found in this car's logs. The code had them all, and each fix has a test that fails without it.

### What changes

* **A saved driving personality this version does not know no longer leaves you without a screen.** All settings pages are built as
  the screen starts, so one bad number was enough. The page now shows the nearest one, which is the one the car drives with, and
  the saved number stays as it is. (sunnypilot pull request 2180, by nitrobass24. It shows the default there.)
* **The chimes for a green light and for the car in front driving off come only in D, S and L.** Not in P, R or N. If you
  stop, put it in P and the road is open when you go back to D, the chime comes then. (sunnypilot pull request 2135, by TechArts.
  Its own rule would leave out L on a Honda.)
* **A bookmark made while the comma is short of room is kept.** The clean-up looked at the minute being recorded, saw no
  bookmark and never looked again, so one you set just after that could be deleted later, with the two minutes before it.
  (sunnypilot pull request 2225, by JaredReabow.)
* **The uploader no longer stops for a file that has just been deleted.** It happened only with an empty or a too large file. A
  stopped uploader is not started again, and openpilot then says "Process Not Running" and will not engage until the comma
  restarts. (sunnypilot pull request 2238, by JaredReabow.)
* **"locationd Temporary Error" is gone 10 s after a longer fault.** The count of bad pictures or sensor values had no upper end: by
  its own formula a camera fault of 5 s took over 7 minutes to clear, and one of a minute over 15. A fault that lasts still shows
  for as long as it lasts, and as early as before. (commaai/openpilot#39732, by FrogAi.) `camfix-1231` had changed the other
  count, the one for messages marked as bad.

### Checked

* All the settings that the comma 4's pages read, each saved with values that make no sense, about 450 in all: only the
  driving personality took the screen down, and now it does not. Three saved items are not numbers and still would if the file
  itself were damaged: the car's saved data, the entry for the driving model in use, and the car chosen by hand (that one only
  when the settings menu is opened).
* This car's lever through its own decoding: P, R and N give no chime, D and S do. Its gearbox message has no known code for L.
* 82 drives, 1,418 minutes: 40 chimes, 30 in D and 10 in S, none in P, R or N. So you should notice no change.
* The bookmark also through the fork's own clean-up rules (`deleter_policy.py`), driving and then parked.

`test_settings_unknown_values.py` (2), `test_e2e_alerts_helper.py` (3), `test_upload_marker.py` (1), and one or two more in
`test_uploader.py`, `test_deleter.py`, `test_deleter_policy.py`, `test_msg_validity.py` and `test_locationd_scenarios.py`.

## 2027-01-01 — + works in a question the dash is quiet about (branch `limit-0101`; pushed 2027-01-01, not driven yet; opendbc, panda and the boards unchanged)

You switched cruise on with + in a 50 and pressed + again, twice, for more. Nothing happened: the box said 'press - 50', and in
a 'press -' question + does nothing for 6 s.

* **In two of these questions + is now an ordinary step, and it ends the question**: when it is the first limit since cruise
  came on, and when you drive more than 25 km/h above the new limit as it begins. These are the ones in which the dash stays on
  your set speed. The steps are as always, short and long.
* **The question is then answered.** The box goes and does not come back for this limit. The next limit is asked for as usual.
* A + whose key went down before the box was there is a step as well. The box stays then: you had not seen it.
* **In every other 'press -' question + does nothing, as before.** There the dash flashes the lower number, and a + must not take
  you up. That also holds for a limit you cancelled a moment ago, and with the flashing switched off.
* What counts is the speed you drive, not the speed you have set: at 60 with 110 set, a new 60 flashes, and + is dead.

On the 44 recorded drives five moments change, all of them a + just after cruise was switched on: it is a step now. In one of
them the - that came next is a step too (106 to 105), where it took the 100 before: the + had ended the question.

`cruise_ext.py` (`_plus_steps`), `speed_limit_assist.py` (`QUIET_PLUS_STEPS`, `_plus_in_quiet_question`).
`test_speed_limit_question.py`: `TestPlusInAQuietQuestion` (11 tests).

## 2027-01-01 — no question for a number the map has already left (branch `limit-0101`, on top of `camfix-1231`; pushed 2027-01-01, not driven yet; opendbc, panda and the boards unchanged)

A new limit counts once the map has given it for a second. In that second the question for the old number stayed on the screen
and on the dash, and a press took it: 40 on a road that was a 50 already, and then the next question to undo it.

* **The box and the flashing go as soon as the map gives another limit.** Up to a second later the new limit is asked for,
  with its full 6 s.
* **A press in that second does nothing on the key that was asked for.** It never sets the old number, and it is no step
  either. You press for a number, and that number has just gone. With your foot on the gas a step with - would even jump *up*
  to the speed you drive. If you had the key down already as the box went, that press is over too. Press again at the new
  question.
* The other key is as in any question: - in a 'press +' question takes 1 off, + in a 'press -' question does nothing.
* **If the map goes back to the old limit within the second, the old question comes back** for the rest of its 6 s. A press
  from before does not answer it.

You will see fewer questions that last a moment, and now and then a press that has to be made again. On the 44 recorded drives
it changes one moment: a question closes 0.95 s earlier, because the map went back to the limit you had set.

`speed_limit_assist.py` (`_question_stale`), `cruise_ext.py` (the same name), `longitudinal_planner.py`,
`events.py` (no text either); `assist.askTarget` 0 with `askKey` set is the message for it. Tests:
`test_speed_limit_question.py`: `TestTheStaleQuestion` (10), and one each in `test_hud_bar.py` and
`test_speed_limit_pre_active_alert.py`.

## 2027-01-01 — a speed limit that begins as your set speed changes is asked for (branch `camfix-1231`; pushed 2027-01-01, not driven yet; opendbc, panda and the boards unchanged)

On a motorway entry a 100 was never offered. You had just taken the 50 with -, and the 100 began in the same twentieth of a
second in which openpilot saw your set speed change.

* **Openpilot now asks for a limit also when your set speed changes at that very moment**: the box, the flashing dash and its
  full 6 s. It does not matter whether your press took the limit before or was an ordinary step.
* **It never goes up by itself there.** On a slow message the set speed could go from your 70 straight on to a 100 that began
  just behind it: one press, two changes. Now the 100 is asked for.
* If your step lands on the new limit itself, there is nothing to ask, as before.

`speed_limit_assist.py` (`_set_speed_moving`); `test_speed_limit_question.py`: `TestAPressAsTheNextLimitBegins` (9 tests).
The states beside it (the question itself, the second after it, no question, cruise just on) had no such gap.

## 2027-01-01 — no red alarm for one lost camera picture (branch `camfix-1231`; pushed 2027-01-01, not driven yet; opendbc, panda and the boards unchanged)

"TAKE CONTROL IMMEDIATELY / locationd Temporary Error" came five times in two night drives, 2 s each time. openpilot kept
steering through all five, and nothing was wrong with the car or with where openpilot thought it was.

**What happened.** The wide camera was one picture (0.05 s) late. The driving model then skips one picture and marks its next
result as not to be used. locationd did not use it, which is right, and reported a fault for that one result, which is not.
0.05 s was enough for the red alarm.

### What changes

* **One or two bad messages in a row are no longer a fault. Three are.** A real fault shows 0.1 s later than before. Good and
  bad messages in turn show after 0.4 s at most. This is upstream's open pull request commaai/openpilot#39701.
* **The same rule in calibrationd, which upstream's change does not have.** calibrationd sends four times a second and passed the
  bad mark on. If the lost picture fell on that moment (one in five), its message stayed bad for 0.25 s, and the alarm came
  with upstream's change too: "Communication Issue Between Processes" first, and "locationd Temporary Error" 0.1 s later.
* **A bad message still never reaches the filter**, and the start of a drive is as before.
* A camera that keeps losing pictures still shows: "Driving Model Lagging" comes at about three in a few seconds, as before.

### The camera: the longest exposure is 2.4 % shorter

What is above is the alarm. This is for the late picture itself. **It is the likely cause, not a proven one.**

* At night the exposure nearly fills the time between two pictures. A new exposure is sent to the camera in two parts, and since
  the openpilot 1.0 update it often goes out just as the camera starts its next picture. If the start falls between the two
  parts, the camera takes half of the old number and half of the new one. That can be longer than the 0.05 s it has, and the
  camera misses its turn.
* **With 2296 lines at most, and not 2352, no mix of two exposures is that long.** It is the exposure limit of upstream's open
  commaai/openpilot#39809. Its shorter frame is left out: that part is for the first picture after the camera starts, and
  upstream has not looked at the picture quality in the dark with it.
* You should see nothing of it. In the dark the gain makes up for the 2.4 %, but for the very darkest pictures. The cabin camera
  has the same limit.
* A mix can still make one picture too bright or too dark, as before.

If 'frames out of sync' is still in the logs of a night drive with this, the cause is another one.

### Checked

* The three newest drives through the real locationd and calibrationd, old and new, rebuilt from the small logs: the five
  alarms with the old, none with the new, everything else the same. The small logs keep only a part of the messages. The rest
  is rebuilt from the alarm's own start and end, and agrees with 17,764 of the 17,767 samples that were kept.
* One minute of a full log with one bad message put in, on each of calibrationd's five moments: never an alarm with the new.
  Upstream's change alone still gives one on one of the five. Three bad messages in a row: the alarm, 0.1 s after the first.
* The camera's own driver code, built on the PC: over all 5.3 million pairs of exposures the longest mix is 2303 lines of 2360.
  With the old limit it was 2559. **The camera itself was not tried: camerad only runs on the comma.**

`test_msg_validity.py` (10 tests), `test_os04c10_exposure.py` (1). Upstream's pull request 39732, a fault that stays on for minutes
after a sensor problem, is another path and played no part here. `small-0101` has it now (above).

## 2027-01-01 — the car keeps the set speed on an open road (branch `speedhold-0101`, from `next-1227` 8e393acd6; pushed 2027-01-01, not driven yet; opendbc, panda and the boards unchanged)

You said it: the speed slowly decays on the motorway, and even more at 60. Your logs show it. On an empty, level motorway, set
to 110, the car went from 110 to 101 km/h in 99 s.

**Why.** On openpilot 1.0 the set speed is only a ceiling. The driving model decides the gas, and on an open road it asks for a
tiny bit of slowing (about -0.025 m/s²) whether the car is 1 or 9 km/h too slow. Nothing pulls it back up.

### What you will notice

* **On the motorway the car goes back to the set speed.** In replays of your drives the average shortfall on an open motorway
  goes from 4.5 to 1.5 km/h. The worst stretch, 98 s set to 110, ends at 109 instead of 100. With a car far ahead (about
  100 m) it can still sag to 104 to 106 for a while.
* **At 60 it is about a third better, not solved.** On 25 open stretches set to 50 to 90 the average shortfall goes from 4.8 to 3.2
  km/h, and 14 of them still end more than 4 km/h under, against 17 today. The rest stays on purpose, see below.
* **It is gentle.** It waits 2 s and comes in over about a second. How much depends on your personality: up to 0.30 m/s² on
  aggressive, 0.15 on standard, 0.10 on relaxed. It never asks for more than the set speed allows.
* **Braking begins at the same moment as today.** When the model asks to slow by 0.10 m/s² or more, the plan is exactly today's. The
  same, to a tenth of a second, when you lower the set speed under the car's speed, or when openpilot slows the car because you
  do not respond.
* **You can reach a light or a turn-off faster than since openpilot 1.0, at up to the set speed.** Until now the car had often lost
  a few km/h on the way there. So the same light can need firmer braking. Over all recordings with their real set speeds most are the
  same. Of 57 lights and signs one in ten is about 3 km/h faster or more, the worst 9 (53 before, 62 now, set to 63: 2.3 m/s² of
  braking needed instead of 1.7). The worst turn-off is 4.5 faster, the worst bend 6, the worst behind a car 7.
* **Behind a car further ahead than about 2 seconds, the car now closes up to about 2 seconds.** Where the gap is 2.3 to 3 s today, it
  goes from 2.7 to 2.1 s on average. Closer than that nothing changes.
* **A switch:** 'hold set speed' on the comma 4 (Settings > driving), 'Hold the Set Speed' in sunnylink (Vehicle > Honda). **On by
  default**, because it is what you asked for and it is out of the way when the car has to slow. It works while driving, within 3 s.

### What it does not do

* **At 60 the car will still ease off sometimes for no reason you can see.** The driving model does that where no stop follows, and
  the start of a real red-light stop looks just the same. So the rule keeps out of both.
* **It does not pull the car up from far under the set speed.** From 10 km/h under it fades out, from 15 it does nothing: then the car
  is usually slow for a reason. (As first built this was 15 to 25, and the car reached some bends and turn-offs up to 15 km/h faster.)
* **After a big step up in the set speed it does nothing until the car is within 15 km/h of the new speed.** After a step from 60
  to 80 it helps only from about 65 on; a short press on the gas gets it there.
* Below 50 km/h, with a car less than about 1.8 s ahead, in bends and with a turn signal on nothing changes either.

### Checked

The car's own planner, with the switch off and on, over 1,047 recorded slow-downs from 45 km/h and up (263 at lights and
signs, 247 bends and turns, 309 for a car or a queue; another 181 have no full recording). Not one starts to brake later, at any of six
strengths from 0.10 to 1.0 m/s², and none brakes weaker by more than 0.001 m/s². Upstream's own accel boost (`ElesysAccelBoost`)
was tried the same way and failed: it made 22 of the 40 slow-downs on openpilot 1.0 begin later, by up to 7 s. It stays off.

An independent check replayed it all with its own tools: 25 hours of older drives and the last four, plan by plan. That is where the
lower band (10 to 15 km/h), the figures for lights and turn-offs and the note about the car ahead come from.

A replay is not a drive. In it the driving model does not notice that the car is faster, and only the last four drives have the model
you use now. First try the open motorway, then lights at 60, foot ready.

`speed_hold.py`, `test_speed_hold.py` (23 tests). The figures are in `docs/fork/CAR-HONDA-ACCORD-9G-AU.md`, 10.9.

## 2026-12-27 — the black panel, the speed-limit question with the flashing dash, and the stop bar in one branch (`next-1227`: `bar-1227`, `limit-1227` and `stopbar-1227`; not driven when this was written; opendbc, panda and the boards unchanged)

Three pieces of work, now together: the black panel (`bar-1227`, the next entry), the speed-limit question behind it - the
buttons, the map and the dash (`limit-1227`, the entry after that) - and the white stop bar that is bright only while openpilot
brakes for it (`stopbar-1227`, in the entry 'no stopwatch, openpilot's own stop bar', the one after those two).

* **The number in the panel and the number on the dash flash together**, on the same word from the planner. In the four cases
  where the dash keeps showing your real set speed ('The dash asks too', below) the number in the box is steady as well. The
  box, the key and 'still 80' are there all the same.

And five small corrections from the last look-over of the screen, drawing and texts only:

* **Never 'still 60' above a boxed 60.** The box, or the tick, goes on the very frame your set speed is the number asked for.
  Before, it could stay a picture or two longer, if the new set speed reached the screen before the planner's next message.
* **'now' has no empty grey line under it any more.** The line goes with the last meters. ('now' instead of a box in the last
  50 m means that there is nothing to press: you are set to that limit already, the car goes up to it by itself, or cruise is
  off.)
* **The distance to a new limit goes down in steps of 50 m** from 500 m to 200 m, not of 100 m. Nearer it is in steps of 10 m,
  as before. The distance beside `camera (map)` is as it was: steps of 100 m above 200 m.
* **'45 km/h' under the curve arrow has a small gap** between number and unit. With three digits there is no room for one.
* **The text of Approaching Limit in sunnylink was not quite right.** With it off, the box at the sign needs Compact Speed
  Limit Prompts to be on. It says so now. With both off, the usual message over the road asks.

`test_hud_bar.py` has a test for each of the first four, `test_hud_cluster.py` for the text.

And one in the buttons, found by driving 65 made-up hours with random faults:

* **One press never changes the set speed twice, also when the planner has just been silent.** If the planner stops for more
  than half a second and you press in just that moment, the press is an ordinary step: 90 to 89. When the planner came back in
  the last second of the question, or right at the sign, it took the same press as the answer too: 90, 89, 60. Now it stays
  the one step. A question that is still open stays open, and the next press takes it. (Such a stop shows the red 'Communication
  Issue' warning, and cruise goes off after 3 s of it.)

`test_speed_limit_question.py`: `TestAPlanThatStops`.

## 2026-12-27 — the comma 4 screen: a new speed limit and curves in the black panel (branch `bar-1227`: `hud-1226` with the first two parts of `limit-1227`; not driven when this was written; boards unchanged)

The drawing part of the speed-limit question below, as in the picture you were shown. Drawing only: no sound, alert, button,
steering, braking, panda or board change.

### What you will notice

* **Nothing about a speed limit covers the road any more.** It is all in the middle of the black panel, between the driver
  face and the steering wheel. That place is empty most of the time and shows one thing at a time.
* **A limit on its way:** the new number, a small arrow with the distance, and a line that runs out. Red for a lower limit,
  white for a higher one. Nothing to do.
* **The last 50 m:** the number gets a white box, with 'press' and the green - or + key under it. Above it, small and grey,
  **'still 80'**: the speed you are really set to.
* **You pressed before the sign:** the number flashes, with a green tick and 'at sign'. Booked, not set.
* **You did not press and the zone has begun:** the box stays and the number flashes, together with the dash. One press takes it.
  Where the dash stays on your real set speed ('The dash asks too', next entry) the number is steady, and the box asks all the same.
* **Then the panel is empty.** Taken, the usual big MAX shows the new speed for a moment. Not taken, nothing was changed.
* **A flashing number is not set.** It is 0.4 s bright and 0.2 s dim, never quite gone. In the box before the sign it is
  steady, because there the dash is steady too.
* **The curve arrow with its speed is in the same place** now, not above the confidence ball. A question about a limit comes
  before it; a limit still on its way waits for the curve.
* **The confidence ball is exactly openpilot's own again.** Nothing pushes it down any more.
* **`camera (map)` always has the same place**, right of where MAX shows. It used to move under a wide card, or wait.
* 'Take control, turn exceeds limit' is still the small orange banner, and the wheel is still orange with it.
* **The number, 'still 80' and the distance are about a sixth larger than in the picture you were shown**, in the same places
  and the same box. In the picture's sizes 100 and 'still 80' were too small for a quick look. Please judge it on the real screen.

### Settings

* **Limit Change Style is gone from sunnylink.** It chose between two cards, and there is no card any more. What your comma
  or a sunnylink backup still has stored for it is ignored, and cleared the next time the comma starts.
* **Approaching Limit** switches the number before the sign, **Curve Speed** the curve. **Compact Speed Limit Prompts** off
  still means the full-screen messages of stock sunnypilot; the box in the panel shows as well then, unless Approaching Limit
  is off too.
* With **Car and Distance Bars** on, a new limit or a curve covers the bars while it lasts, and they are back when it goes.
  During navigation, where the panel lies over the picture, it is drawn on a small black patch. There a question takes the
  place of MAX, and anything else waits until MAX has gone.
* **The map stays up** while a limit is asked about, when the set speed has changed, and at a stop. Before, stock openpilot
  switched to the full road view for those too, about 6 s for every question. A message that is really drawn over the road
  still takes the map away while it lasts.

### Fixed on the way

* The driving-personality popup ('relaxed', 'close follow') and a lane-block tile on the right could lie on each other. The
  popup makes way now, and comes back if there is time left for it.
* The fork's README said Radar Dots is the only one of these settings that is off by default. Car and Distance Bars is too.

### Good to know

* A lane-block tile now stays up while the panel asks about a limit. The old card used to push it away. If you nudge the wheel
  again in that time the tile flashes, but there is no chime, because the question is the alert that is up.
* You pressed early for 50 and then the map settles on 60: your press is dropped at once, the panel is empty for about a
  second, and then 60 is asked about. It is the same without a press.
* The planner decides what flashes, once, for this panel and for the dash: 'The dash asks too' in the next entry.
* A car whose own cruise control keeps the set speed is asked for a speed, not for a key. That stays a banner. Not your car.
* All of this was checked on computer pictures, also over pictures from your last drive. Nobody has seen it in the car yet.

### Where

`hud_bar.py` (new) is all of the drawing; it reads the planner's answer and decides nothing itself. `hud_close_follow.py` (new)
is the small two-car mark that used to be in `hud_rail.py`, which is gone. The list is in `fork/README.md` (area HUD, 'The black
side panel'). `test_hud_bar.py` (new) draws every state, in km/h and mph, over the empty panel, the distance bars, the speed
dial and navigation, and checks that nothing touches anything else.

## 2026-12-27 — the speed-limit question (branch `limit-1227`: not driven when this was written; opendbc, panda and the boards unchanged)

One rule for the dash number: **a steady number is the speed you are set to. A flashing number is not set yet, and one
press takes it.** This is the part behind the screen: the messages, the buttons, the map and the dash. The comma's own
drawing is the entry above. Three commits, in this order, and a fourth with fixes from the review (end of parts 2 and 3).

### 1. The plan says which key and which number are being asked

* `longitudinalPlanSP.speedLimit.assist` has two new fields at the end: `askKey` (+1 for +, -1 for -, 0 nothing) and
  `askTarget` (the set speed that key gives, your offset included). They are the same before the sign ('now') and after
  it (the prompt), so the screen can show one box for both and never has to work out the number itself.
* The box in the black panel is drawn from these two. Old logs read as before.
* The new tests drive past speed signs through the real code of card, selfdrived, controlsd, the car controller and
  plannerd together, down to the byte that is the number on the dash (`speed_limit_chain.py`).

### 2. The buttons and the map

One press does one thing: **it takes the number that was showing when the key went down, or it does nothing.** The set
speed changes at most once for a press, and never without one where it needs one today.

* **The other key only cancels.** Pressed - for the coming 60 and changed your mind: + cancels the moment it goes down
  and moves nothing. It used to add 1 km/h as well.
* **The same key again does nothing for 1 s** after a limit was set, so a double press no longer ends at 59 - also when
  the first press is right at the sign, or a long one let go in the sixth second. The other key works at once.
* **The number changed under your finger:** the press does nothing. The box shows the new number; one more press takes it.
* **All 6 s are the same.** The box asked for 5 s, and for one second more a press still counted but + could already
  raise the set speed. Now the question stays for the 6 s, and + does nothing in a 'press -' question for all of them,
  short or long. - in a 'press +' question still takes 1 km/h off, as today.
* **Each limit gets its own 6 s.** A second limit inside the first one's time used to get only what was left.
* **No 'press +' where the car goes up by itself** (set speed and new limit both 80 or more, and you have not touched the
  set speed since it last matched the limit). An early + there is still held rather than counted as +1. See the next one.
* **After a - nothing goes up without a press.** Pressed + for the coming 100 and stopped it with -: the 100 came anyway,
  because the - now only cancels and so no longer counted as touching the set speed. The same with a - that did nothing
  because a limit had just been set, and with a - still held down. Now the 100 is asked for: 'press +'. A + that did
  nothing is asked for too. The car goes up by itself again once you have taken a limit or stepped onto it.
* **The map has to say a different coming number twice.** One second of 50 between two 60s no longer changes the box.
  Until the second message the first number stays, its distance running down.
* **A held press is dropped as soon as the map settles on another limit**, not 2.5 s later: nothing looks booked any
  more when the new limit is asked for. The new one is asked for as usual.
* **The press that switches cruise on can never answer the first question.** Its release counts for half a second and the
  question opens half a second after cruise comes on, so by a hair it could.
* A - pressed in the tenth of a second after a limit was set could be undone (90, 89, 90 again). Found by the new random
  drives, in the code since the confirm was built; fixed.

Cancel, brake, gas, switching cruise on, the 1 s the map must hold a new limit, and set speeds that go up by themselves are
as before. So is everything on a car whose own cruise keeps the set speed.

### 3. The dash asks too

When a new limit begins and you have not pressed yet, **the dash shows the new limit, flashing** (0.4 s on, 0.2 s blank, the
same as an early press today), for at most 6 s. Press the key the comma shows and it goes steady on the new number. Leave
it, and it goes steady on your old set speed: nothing was changed. Higher limits flash only where they are asked for today.

The dash stays on your real set speed, while the comma asks as usual (its number then steady too), when:

* it is the first limit after you switched cruise on - the dash must show the 105 the car is really set to;
* you are more than 25 km/h above the new limit as it begins;
* you cancelled this same limit in the last 15 s, also when another limit was asked for in between;
* you switched it off: **Flash the Dash for a New Limit** (sunnylink, speed limit settings; default on). An early press
  still flashes, as it does today.

Before the sign the dash does not flash until you press: about a third of those boxes came to nothing in the 44 replayed
drives. The flash also stops at once when cruise goes off or the planner stops sending.

How it works: the plan carries `flashSpeed` (what the dash flashes) and `flashQuiet` (why not, for the logs); controlsd
sends it on in the message that already carried the early press's flash. No new CAN message, no new sound, no change to
opendbc, panda or the boards. The number in the black panel goes by the same `flashSpeed`.

**44 of the owner's drives replayed through this code** (11.5 hours, 5.9 with cruise on; the real key presses, map and speed): the
dash asks 37 times and flashes a held press 31 times, together about 12 times and 36 seconds in an hour of cruising. 18 drives
have none, no drive more than 5, the longest is 6 s. The set speed never went up in a question for a lower limit and never
moved while a press was held; with the old code it did the second in 3 drives.

The set speed differs from the old code's in 12 of the 44 drives, each time because of a rule above:

* 8 drives, 9 times: the press that switched cruise on answered the question by a hair in the replay of the old code, and the
  next press took 1 off (105, 60, 59). Now the next press is the answer (105, 60), which is also what the car did.
* 2 drives: the other key cancelled an early press. Before, it also moved the set speed (60 to 61, 80 to 90).
* 1 drive: the map said another number for one second and an early press became 79 to 78. Now it is taken: 79 to 60 at the
  sign. The - that was pressed anyway, 1.3 s later, makes 59: the quiet second had just passed.
* 1 drive: + went down 0.06 s before the 80 was asked for. Before, that set 80; now it does nothing, and the box waits for
  another press. This is the price of the rule.

The fixes from the review change nothing in these 44 drives: nobody pressed that way in them. They are proven by drives made
up at random, 27 hours of them with far more key presses than a real one: the set speed went up by itself after a - 43 times
before the fixes, and a double press took 1 more 8 times. After them neither happened. A - pressed as the limit begins, not
before it, is still too late to stop it.

The replay cannot show what a driver would press who sees the new dash.

## 2026-12-27 — the comma 4 screen: no stopwatch, openpilot's own stop bar, an empty black panel (branch `hud-1226`, not driven when this was written; boards unchanged)

You looked at the drawings of 2026-12-26 and chose. Drawing only: no sound, alert, priority, steering, braking, panda or
board change.

### What you will notice

* **The stopwatch is gone.** Nothing is drawn top right but the confidence ball (and the curve, until it moved into the black
  panel, above).
* **Where the driving model would stop is a white bar across your lane**, on the road itself. That is openpilot 1.0's own
  drawing; the sync had hidden it on this car because our distance figure showed the same place. The figure is gone.
* **The white bar is bright only while openpilot is braking for that stop.** When it is not, the bar is less than half as
  strong: with only lane centering on, while you press the gas, disengaged, or when the set speed or a car ahead decides
  your speed and the model hardly brakes. **A faint bar at a red light means openpilot is not stopping for it: that stop is
  yours.** Bright means that it is braking for it now, not that it will manage the whole stop: be ready to brake. When you
  take the pedals the bar fades within 0.3 s. Openpilot's own bar looks the same whether it brakes or not. It first appears
  when the stop is 8 to 50 m ahead, and not when a car ahead is what you are stopping for.
* **Three faults of openpilot's own bar are put right.** On a bend it lay straight ahead of the car, beside the path, partly over
  the next lane; now it runs from one of your lane's lines to the other. And it could blink, or vanish for good in the last
  8 m, while the model could not quite decide on the way to a red light; now, once it is there, it stays in its place
  on the road until the model gives the stop up or you have reached it. And in the last 10 m it sank into the dark edge at the
  bottom of the picture, so that a bar openpilot was braking for looked like a faint one; now it lies on top of that edge, as
  bright there as further out.
* **The car and distance bars in the black panel are hidden**, because your dash shows them more clearly. The driver face and
  the steering wheel stay exactly where they are. To have the bars back: Settings > driving > **car and distance bars** on
  the comma, or Visuals > HUD > **Car and Distance Bars** in sunnylink. It works while driving.
* **The wheel now turns orange for 'take control' in two cases where it stayed white**: stopped with cruise on but lane
  centering off, and with your foot or hands overriding. Since 2026-12-26 the wheel is all that prompt shows, so there
  was nothing at all to see then.

### Good to know

* The settings Stop Timer and Planned Stop are gone from sunnylink. What your comma still has stored for them is ignored, and
  cleared the next time it starts.
* On a car (or in a mode) where the car's own cruise control drives the speed, openpilot shows a speed dial in the same place.
  The new setting leaves it alone. During navigation the same column lies over the left edge of the camera picture,
  and the bars are hidden there too.
* Stock openpilot's screen is now: every HUD setting off, and Car and Distance Bars on. Then it is the same pixel for pixel, with
  one exception: the white bar, which has the three corrections and is faint while openpilot is not braking for it. No setting
  turns those off.
* On 198 minutes of full recordings from older drives (and older driving models) openpilot's own rule showed the bar 29 times,
  7 of them for less than a second and 2 of them back within two seconds. Once it went out at 23 km/h and stayed out, 10 m
  before the place where the car then stood for 20 s. With the correction: 27 times, 2 and none, and it goes out about as soon as
  before when the light turns green. If the model gives up a stop it had planned, the bar can stay up to about 2 s longer.
* Openpilot 1.0 has no chill mode any more: with cruise on, it brakes for the model's stops by itself. In recordings of 121
  older drives, and with openpilot 1.0's own planner on 29 pieces of recordings, the bar's strength never flickered: it changed
  59 times on the screen, each time because the pedals changed hands. It was never faint while the car braked for the stop.
  The rule of the old figure was, for 1.6 s in all, most of it because a car well past the light asked for a little more
  braking than the model.
* Your last drive has only the small recording, so how the bar behaves with the driving model you have now is not proven. One
  full recording of a red light with nothing ahead will show it.
* When the model's own path jumps, as it sometimes does at a turn, the bar jumps with it.
* Near the end of a stop the bar slides under openpilot's grey steering arc and off the bottom of the picture. The arc is on
  top, but on a bright bar it is hard to see: for about half a second, and 1 s at most, in recordings of older drives.
* Close to a stop on a right-hand bend the bar's right end can run under the confidence ball. The ball is on top.
* The bar for a stop, or for the car ahead, can run under the speed limit card when it is far away: from about 20 m (10 m at
  walking pace) under the card that asks you to press, about 80 m under the smaller one that announces a limit. The card is
  on top. That ended with the black panel's new limit (branch `bar-1227`, above).
* 'Turn exceeds limit' is still the small orange banner.

### Where

The black panel's empty middle is `hud_panel.py` (`free_area()`); the file list is in `fork/README.md` (area HUD).
`test_hud_road.py` (new) draws the HUD with a road under it - the path, both bars and the radar dots - and checks that they
do not run into each other. The three corrections to the white bar are in `selfdrive/ui/mici/onroad/model_renderer.py`
(`STOP_HOLD_SPEED`, the path's place in `_update_lead_bars`, and `draw_stop_bar()`, which `augmented_road_view.py` calls after
it has drawn the dark edge), and so is its strength (`StopPoint.update_braking()`, `STOP_FAINT`), with their tests in the same
file.

## 2026-12-26 — the comma 4 screen after the first openpilot 1.0 drives (branch `hud-1226`, not driven when this was written; boards unchanged)

You said the driver face, the speed indicator and the steering wheel look wrong outside the black bar, and that the 'take
control' message is useless: just make the wheel orange. Both were ours. The openpilot 1.0 sync had kept the black bar on
the right on this car (decision D8), so upstream's three items for it landed on the camera picture. And every stop raises
'TAKE CONTROL / Resume Driving Manually' on this car: 66 s of a 6 minute drive, each time only because the car was stopped.
Drawing only: no sound, alert, priority, steering, braking, panda or board change.

### What you will notice

* **The black bar is on the left**, as in stock openpilot 1.0, with the face, the speed indicator and the wheel in it.
* **Your planned stop, the curve and the confidence ball are top right**, over the camera picture, with a soft dark edge so
  they read against a bright sky. The stopwatch and the close-follow mark have the same edge.
* **Stopped: only the orange wheel.** No words over the road, and no full-screen version when the car ahead moves off. The
  stopwatch stays up through the whole stop.
* **'Take control, turn exceeds limit'** - openpilot is steering as hard as it can and it is not enough - is a small orange
  banner top left and the orange wheel, with its usual sound. If you would rather have the wheel alone for this one too, it
  is one word: `STEER_LIMIT_ALERT` in `hud_model.py`, `"banner"` to `"wheel"`.
* **Nothing lies on anything else.** The stopwatch makes way while a speed limit card or the personality popup is up, the
  cards stop short of the ball, `camera (map)` goes under a card that is too wide (and waits while a wide confirm leaves no
  room at all), a lane-block tile on the right has the ball's place while it shows, and no radar dot is drawn under any of
  them. The ball now moves down before the planned stop or the curve comes in, and back up after it has gone; the close-follow
  mark is away while the ball is at the bottom (low confidence).
* The personality popup's 'close follow' is a little smaller, so it stays clear of the ball.
* The setting is still `HudStoppedBanner`. In sunnylink it is now called **Small Take Control Prompts**; off gives both
  prompts back full screen. With every HUD setting off the screen is stock openpilot, pixel for pixel.

### What has not changed

Every red alert, AEB and forward-collision warning, every 'openpilot unavailable', and every other 'take control' covers the
screen as before. The two prompts are drawn small only in the exact form they have today; anything else under the same name
is drawn stock.

### Where

The code is in `selfdrive/ui/sunnypilot/mici/onroad/hud_*.py`; how upstream's road view calls it is in `fork/README.md`
(area HUD). `test_hud_render.py` checks on every frame it draws that no two of the parts touch and that the side panel is
upstream's.

## 2026-12-23 — openpilot 1.0 (pushed, not driven; boards unchanged)

The fork is on upstream sunnypilot `3f96baee4`, which is openpilot 1.0, with opendbc `4cae2ae0`. What you will notice, what
stays as push20 had it, what to do before the first drive and how to go back are in
[fork/UPSTREAM-2026-12.md](fork/UPSTREAM-2026-12.md). For steering and the board nothing changes: `0x0E4`, `0x500` and the
stand-down `0x1A6` are byte-identical to push20 on every replayed drive, the V0 controller stays, and both boards keep
their firmware.

## 2026-11-18 — push20: pressing VSA OFF no longer sets off the alarm; lane keeping pauses and comes back, the brake ceiling comes back (boards unchanged)

You pressed VSA OFF on route 191 (Tue 17 Nov, about 1:00 am, braking for a red light) and "the car freaks out". It was
not the car: only the VSA's own state bits moved, nothing faulted, and the radar, CMBS, EPS and camera did not react.
It was openpilot and the board. Lane keeping (MADS) was on, so openpilot threw "TAKE CONTROL IMMEDIATELY / Electronic
Stability Control Disabled" with the looping alarm, and its steer-required visual made the board light Steering Required
on the dash with a chime. MADS then went off, your two LKAS presses got "refuse", and the brake ceiling dropped from 320
to 255 until you switched the car off, although VSA was back on 25 s later. You chose option A (2026-11-18): keep
upstream's rule - openpilot does not drive with VSA off - but say it calmly, pause lane keeping instead of turning it off,
and give the brake ceiling back when VSA is on; and keep the radar's stand-down frame byte-identical. **Branch `push20`
on push19 (`3249675f1`); opendbc branch `push20` on `be96a51b`. Panda, the EPS-LKAS board and the BLR unchanged. Not
driven yet.** The details are in `docs/fork/VSA-OFF-SWITCH.md`.

### What you will notice when you press VSA OFF

* **openpilot engaged:** "openpilot will disengage / VSA switched off" with **one prompt**, and after the same 3 s as
  before, **one disengage chime**. No "TAKE CONTROL IMMEDIATELY", no looping alarm, no red last half second.
  Switching VSA back on inside the 3 s keeps openpilot engaged, as before.
* **Only lane keeping engaged** (route 191): one prompt, "VSA Off / Lane keeping paused until VSA is on". Lane keeping
  **pauses** (dashed lanes) instead of switching off, and **comes back by itself** when you turn VSA back on.
  With openpilot engaged too, lane keeping pauses as openpilot disengages and comes back the same way.
* **No Steering Required lamp and no chime from the board**: no openpilot alert for VSA OFF carries a visual any more,
  so 0x500 STEERING_REQUIRED stays 0.
* **While VSA stays off**: a silent banner, "VSA Off / Turn VSA back on to use openpilot". SET or LKAS gives
  "openpilot Unavailable / VSA Off: Turn VSA On to Engage" with one refuse per press. LKAS while lane keeping is paused
  turns it off (the disengage sound, as always); LKAS while it is off arms it (paused), and it then comes back by itself
  when VSA is on. A refused SET does not arm lane keeping. openpilot itself needs SET/RES after VSA is back on, as
  always.
* **Brake ceiling**: 255 while VSA is off - entered mid-brake it steps down 320 -> 288 -> 256 -> 255, as the fault
  fallback does - and **320 again once VSA is on** (if openpilot is still braking beyond the old ceiling at that moment,
  255 until that brake eases, so the ceiling never jumps up mid-brake). No more 255 to key-off for pressing the switch.
* Nothing engaged: just the silent banner.

### What still happens exactly as in push19

* **A real VSA fault**: VSA Fault texts, the fault fallback to 255 for the rest of the drive, refusal while it is
  stored - unchanged. The calm path is only for a press push20 can **confirm** was your switch: the VSA OFF lamp bit
  (0x1A4 b3.4) rising while the SCM's VSA button bit (0x1A6 b0.4) has been held 0.25-1.5 s, after the VSA's 5 s start-up
  check, with **no VSA fault indication anywhere in the drive** (the ten fault/lamp bits, 0x1EA's inertial-invalid bit,
  BRAKE_ERROR, vsaFault, vsaStoredFault). Anything else - a fault, a lamp without a press, a press at the wrong time, a
  fault earlier in the drive - is push19's alarm and latch, frame for frame. On every edge on record the lamp came
  0.53 s into the hold (routes 06 and 191, both directions).
* **A fault indication while VSA is off by your switch** ends the calm path on that frame and gives push19's end state:
  the 255 latch to key-off, upstream's texts, and lane keeping paused by the switch switched **off** - with push19's
  "TAKE CONTROL IMMEDIATELY / Electronic Stability Control Disabled" alarm (and so the board's lamp and chime) - so it
  never comes back by itself. If openpilot is still in its 3 s soft disable, that soft disable carries on exactly as
  push19's. (The earlier frames of the episode were calm, so this is push19's end state, not push19 frame for frame.)
* **The ACC stand-down (MAIN_ON=0)**: the only change in its path is that the newly defined VSA button bit is forced to
  0 on the radar's 0x1A6, so the frame is **byte-identical to push19's**: checked on all 103,690 0x1A6 frames of routes
  06 and 191, the 161 with the button held among them. CMBS/AEB forwarding untouched; 0x1A4 still reaches the radar and
  camera untouched.
* openpilot still never drives with VSA off (upstream's rule since 2016): there is still no evidence the VSA carries out
  openpilot's brake requests with VSA off.

### How it works

* opendbc: `VSA_TOGGLE` (0x1A6 b0.4) and a logged-only `VSA_MODE_PULSE_B4_3` (0x1A4 b4.3) in the Accord's DBC
  fragments; `vsa_switch.py` (`VsaSwitchMonitor`) decides on the lamp's edge frame and sets the new
  `carStateSP.vsaOffSwitch`; brake320's `Brake320Fallback` holds 255 (`hold = "vsaOffSwitch"`) instead of latching while
  it is set and until the lamp clears; `create_scm_buttons_no_cruise()` zeroes `VSA_TOGGLE`.
* openpilot: cereal `CarStateSP.vsaOffSwitch @7` and `OnroadEventSP` `vsaOffSwitch @42`, `silentVsaOff @43`,
  `vsaOffAnnounce @44`, `vsaOffDisengaged @45`, `vsaOffFault @46`; `vsa_off_alert.py` raises them beside upstream's
  `espDisabled` (which stays, so the soft disable and the refusal are upstream's) and drops upstream's espDisabled
  alerts; MADS pauses on `silentVsaOff` like a door or a gear.
* Over every route on disk with full-rate VSA frames (210), push20's monitors find exactly the two switch edges (06,
  191) and no unconfirmed one, and every VSA fault episode (110, 112, 155, 158 live; 111, 113 stored) latches as before.

### Review fixes (2026-11-18, before any drive)

The verify stage replayed push20 against push19, reviewed it adversarially and ran the whole suite. What it found and
what changed:

* **A fault during a confirmed episode left lane keeping paused** - with a persistent "openpilot Unavailable" banner and
  a refuse nobody asked for - **and lane keeping then came back by itself** when VSA was switched on. Now the paused
  MADS is switched off on the fault frame with push19's alarm (`vsaOffFault @46`, an IMMEDIATE_DISABLE that moves only
  MADS; not raised beside accFaulted, which disables it with the VSA's own text), the calm texts come off the screen,
  and nothing calm returns until the VSA OFF lamp has cleared.
* **selfdrived could see the flag drop before the lamp** when VSA went back on while it was a few frames behind (it
  reads carState oldest-first and carStateSP newest-first): about half a second of "TAKE CONTROL IMMEDIATELY" with the
  board's lamp and chime, or - with the fix above - a false fault. selfdrived now records the carState's logMonoTime;
  while the carStateSP it holds is newer (card sends carStateSP first, so newer means a later frame), a drop of the flag
  waits for the carState it belongs to, at most 0.5 s.
* **"One prompt" held only without LKAS presses**: the AlertManager keeps an alert for its whole duration and shows it
  again when a higher-priority one ends, and the comma plays a sound whenever the alert's sound changes - so on route
  191's real input the prompt played again after the first LKAS press's disengage, and a refuse again after the last.
  The episode's one-shot alerts now come off when a new sounding alert arrives and when the episode ends; route 191's
  input gives prompt, disengage, refuse, disengage - one sound per press.
* **The brake ceiling could step 255 -> 320 in one send** if the hold ended mid-brake (VSA back on inside openpilot's
  3 s while braking beyond the old ceiling). Now 255 until that request eases below the old ceiling's (`post_hold`).
  And the hold ends only when the lamp reads clear: a 0x1A4 silence mid-episode (which restarts the VSA's 5 s start-up
  window) used to give 320 back for about 5.5 s with VSA still off; it now keeps 255 until espDisabled latches.
* **With unified engagement mode (sunnypilot's default) a refused SET armed lane keeping**, which then came on by
  itself when VSA was back on. SET no longer arms it; an LKAS press still does, as described above.
* Tests: the fault guard's bits are pinned by name (removing one used to pass every test), a second VSA OFF episode
  and the no-announcement-while-engaged rule are tested, and the test that failed at random in the CI job (another
  test file overwrote a shared event table, and the runner reuses its worker processes) restores the table itself.

### Next drive (press VSA OFF once, then ON)

* errorLogMessage: `vsaswitch: VSA OFF by the driver's switch (button held, 0.53 s ...)`, then `vsaswitch: VSA back on`;
  `hondabrake hold=vsaOffSwitch` then `hondabrake hold released`; **no** `hondabrake fallback=espDisabled`.
* carStateSP.vsaOffSwitch over the episode; customReserved14 `ceilingCounts` 255 then 320, `vsaFallback` False.
* On screen and dash: one prompt, the VSA Off banner, no "TAKE CONTROL IMMEDIATELY", no Steering Required lamp or
  board chime; MADS paused, then back on by itself.
* Bus 2 0x1A6: bit 4 always 0, MAIN_ON 0.
* If any `vsaswitch: ESP_DISABLED set, not the driver's switch` line appears, the press was not confirmed and you got
  push19's behaviour - the line says why.

### Tests

`test_vsa_switch.py` (the rule, the fault guard by name, the real frames of 06 and 191, the fault fixtures, the
stand-down identity), `test_elesys_brake320.py` (the hold, the walk-down, 320 back only to a request that earns it,
the hold kept through a VSA silence, faults still latch), `test_vsa_off_alert.py` (through selfdrived's state machine,
MADS and the AlertManager: calm sounds and texts, no visual, MADS paused and resumed, push19 frame for frame without
the flag, push19's end state after a fault, carStateSP ahead of carState, one prompt with LKAS presses, a second
episode, unified engagement mode), `test_mads_vsa_off.py`. With the review fixes (sunnypilot `977f9e169`, opendbc
`866c935a`), against push19 (`3249675f1` / `be96a51b`), same machine: the CI job (`tools/op.sh test`) 3673 passed,
45 skipped, 1 xfailed, twice (push19 3638 / 46 / 1; 3756 collected against push19's 3721: the 35 new openpilot tests;
the skip count moves with how setUpClass skips are batched); opendbc's own suite 9998 passed, 957 skipped (push19
9967 / 957: the 31 new), its Honda subset under -W error 2673 passed, 135 skipped; panda's Honda safety tests 1437
passed, 108 skipped, the DBC/CAN tests 49 and opendbc's car tests 773 passed, 38 skipped - all equal to push19;
sunnypilot selfdrived, selfdrived and MADS tests 314 (279); card, car and comma 4 HUD tests 554 (554). No failure
anywhere. Each review fix has a mutant that undoes it, and the tests kill all 13.

---

## 2026-11-11 — push19: red lights stop the way queue stops do (Fix A), and gentle queue stops finish at the normal gap (stop-gap) (boards unchanged)

You asked, after the 17f-183 report: "build 1 and 2, push when ready" - 1 being red-light Fix A, 2 the queue stop-gap
governor (v2b). **Branch `push19`, on push18 (`d510b78c9`): Fix A's planner side with the opendbc bump, the stop-gap
governor, these documents, then the review's fixes (at rest the red-light stop lets go with the model's own flag, every
stop-gap engagement logs, the tests the review asked for) and their documents, then your pick from the review
(2026-11-12): the red-light stop waits for the model's plan to come to rest - under 0.1 m/s two seconds out instead
of 0.3 - so the give-way it would have stopped at no longer stops (below). opendbc branch `push19` (two commits on
`14ec02f8`): Fix A's soft stop changes, then the review's docstring and tests. Panda and both boards unchanged. Not
driven yet.** The details are in `docs/fork/RED-LIGHT-STOPS-2026-11.md` (Fix A) and `docs/fork/DRIVES-17F-183-2026-11.md`
(sections 1 and 3); what the pre-push review found is under "Review before pushing" below.

Both are built only for this car with openpilot longitudinal, stock ACC mode off and Dynamic Tuning
(`HondaDynamicTuningEnabled`) on - the switch the soft stop is built with. With Dynamic Tuning off, in stock ACC mode
and on every other car, the planner is push18's bit for bit. The ACC stand-down (MAIN_ON=0) and the stock CMBS/AEB
forwarding are not touched.

### What you will notice

**At a red light with nothing ahead** (experimental mode, on a grade between -2.5 and +1 degrees):

* **The stop begins at about 0.8 m/s, 1.5-2.5 s before the wheels stop** - the same path a stop behind a car takes -
  instead of at 0.28 m/s with the wheels already stopping, once the model's own plan has come to rest (under 0.1 m/s
  two seconds out). Until now only the model could ask to stop there, and it asks only below 0.3 m/s; before that the
  brake dipped about 50 counts near 1 m/s, the car nearly coasted, crawled for 2.5-4.7 s and then the stop came in
  with a step ("release, then slam").
* **A shorter crawl, and on the flat most of the dip is gone.** Replayed on the five clean red-light stops on record,
  four rest 0.26-0.85 m shorter (a median 0.33 m over all five), and the deceleration as the wheels stop goes from about
  0.28 to about 0.43 m/s^2 (the median of the five; 0.48 with the design's 0.3; at most 0.59). The fifth, 161, stays
  today's stop (below).
* **Not proven:** whether the last step feels softer. The jerk cannot be simulated; that is what the next drive tests.
* **Unchanged:** the overrun that builds above 0.8 m/s (most of 17f's), any take-over, and stops on a steeper downhill
  or uphill (outside the band the stop is today's, at 0.28 m/s).
* **Give-ways: the stricter rule, your pick.** The stop is asked only once the model's own plan has come to rest - under
  0.1 m/s two seconds out, not the design's 0.3. With 0.3 the review found one give-way where the car would have stopped
  hands-off: 130, Sun 11 Oct 17:57:59, a right turn with no lead and no pedal, where the model slowed to 0.78 m/s
  meaning to creep through (its plan was 0.18 m/s two seconds out) and asked to go 1.7 s later; the car would have stood
  still for about a second where it rolled through at 0.4 m/s. With 0.1 it does not stop there, and a test now replays
  those frames. What it costs: 161 (Thu 29 Oct, a red light behind a car pulling away), whose plan stayed at 0.14-0.21
  m/s two seconds out, gets no early entry and stops as today, at 0.29 m/s - the replay had it 0.21 m shorter, with 0.41
  m/s^2 as the wheels stop instead of 0.26; and 170 enters a little later, at about 0.6 m/s instead of 0.76, which gives
  back 0.06-0.09 m of its shorter stop (below). A light that turns green during the crawl (aa, Sat 5 Sep 15:40:13) still
  becomes a short stop and relaunch: there the model did plan to come to rest (0.04 m/s two seconds out).

**Behind a stopped car, after a gentle arrival** (the model leading, a crawling queue, a short hop):

* **In the last 9 km/h the braking eases by up to 0.3 m/s^2**, the car rolls about 1-1.5 m further at walking pace,
  then gives the same soft stop as today. It rests at about **4.9-5.3 m on the radar** (4.5-4.9 m on the camera)
  instead of 6-7.4 m. The stop comes 0.1-0.3 s later at the median (1.75 s at most).
* Occasionally, after it has eased, the last meter brakes up to 0.3 m/s^2 firmer, so the stop cannot end inside 4.7 m.
* **Unchanged:** brisk arrivals (they already end at 4.5-5.5 m), normal stops, a stop that follows a hard brake (it
  waits 3 s after any hard braking, FCW or a hard-braking car), stops behind a car still creeping forward, and probably
  most hops up the queue (the radar is back for only about half of a hop).

**Pulling away does not change.** The slow acceleration behind a car and the gap growing were looked at in the same
report: the cause is the model's own acceleration, and the only version of a fix that kept the hard-brake margins never
acted (`DRIVES-17F-183-2026-11.md` section 2). Nothing about launches, the launch delay, close follow or the gap while
moving is different in push19. (The first push19 build held a red-light or queue stop 0.10-0.14 s too long on about
one launch in five - Fix A's latch read the model's smoothed accel at rest; the review caught it, and at rest the
stop now lets go with the model's own flag, as push18 does.)

### How it works

* **Fix A** (`openpilot/sunnypilot/selfdrive/controls/lib/e2e_stop.py`, `FORK(HONDA_ACCORD_9G_AU)`): the experimental
  mode candidate also asks to stop when the speed is below 0.8 m/s and the model's accel below 0.1 (the rule the MPC
  already uses behind a car), the model's own plan has come to rest - below 0.1 m/s two seconds out (the design said
  0.3, modeld's own stop speed; the review's give-way finding made it 0.1) - and the pitch is between -0.044 and
  +0.0175 rad. Once on it stays on while that rule holds, and lets go when the model asks to go or the car is back above
  0.8 m/s. At rest (below 0.1 m/s) the model's own flag decides: no new latch, and a latch lets go with that flag. modeld
  computes its flag on the unsmoothed accel but publishes the smoothed one, so its flag drops first at a green light,
  and the launch must not wait for the smoothing. It changes only that candidate's stop flag - never an accel, never
  the model's own flag - and it is checked before the candidates, after `is_e2e`.
* **Fix A, opendbc** (`opendbc/sunnypilot/car/honda/elesys_stop.py`): a red-light stop now spends 1.5-2 s rolling at
  the soft stop's ceiling, so while the wheels turn the ceiling firms up when the car slows less than 0.5 m/s^2
  (150 counts/s per m/s^2 short, at most 75 counts/s; only up, never past the command, frozen at wheel-zero), and the
  backstop timer grows with the entry speed (1.9 s up to 0.6 m/s, 2.4 s at 0.8). Queue stops: in 300 replays the rest
  point moved a median 0.000 m.
* **Stop-gap** (`openpilot/sunnypilot/selfdrive/controls/lib/stop_gap.py`, `FORK(STOP-GAP)`): below 2.5 m/s, behind a
  radar-tracked lead the camera confirms that is stopped or creeping (0.5 m/s at most), the plan may be raised by at
  most 0.30 m/s^2 toward the deceleration that brings the car to 0.77 m/s at 5.77 m, so today's stop ends near 5.2 m.
  It changes only the plan's accel, after the candidates and the re-entry ramp; the stop entry, the stopping state,
  the soft stop and every stop flag are today's. Trips end it for that stop: no radar lead or a held one, a new track
  that does not continue the old range, a range jump, the camera missing or more than 1 m closer than the radar, the
  queue moving off, a downhill steeper than -2.5 degrees, the gas, a reset, a plan under -1.0 after it has eased. The
  stop entry (the 0.8 m/s rule firing) is its normal end.
* **The rejected "hold" is gone.** The v2b design still carried, switched off, a hold that deferred the stop to 0.3 m/s
  (v1: when the queue moved off mid-hold the car never stopped). It is deleted outright - no switch, no constants, no
  branch in the planner that swaps the stop rule - so no code that defers a stop ships. With the hold off the designed
  module and the shipped one give bit-identical plans (the proof is below).

### What the routes will show

Three lines in the route's logMessage, one per engagement:

* `e2estop on v=0.79 a=-0.42 deg=-1.23 model=0` - Fix A latched: the speed, the model's accel, the grade, and whether
  the model's own stop flag was already on. Never at rest (below 0.1 m/s nothing latches), so every line is a moving
  stop entry.
* `hondastop rise=settle ... firm=N v=0.7x` - the soft stop's line (when its ceiling starts to rise) now also says how
  many counts the firm-up added and the entry speed.
* `stopgap end=entry arm_v=1.84 arm_gap=8.12 max_lift=0.30 catch=0.00` - the governor let go, once per engagement:
  where it started, the most it raised the plan and the most the catch lowered it, and why:
  * **the stop entry** (the normal end): `entry`, or the pause in force on that plan - `hazardHold`, `leadMoving`,
    `leadReversing`, `leadBraking`, `leadPulling`;
  * **rest or speed:** `standstill` - the car came to rest before the MPC's or cruise's 0.8 m/s rule fired (the model's
    flag or Fix A began the stop); `fast` - back above 9 km/h;
  * **trips:** `radar`, `nolead`, `newTrack`, `leadJump`, `camera`, `downhill`, `planBraking` (always a trip: once
    it has lifted, a plan under -1.0 trips before it can pause), `pullAway`, `gas`, `off`;
  * `error`: an exception; the plan passed through.

### Gates

On `~/sp-p19` (branch `push19`, built with scons), and the same commands on a clean push18 worktree (`d510b78c9`,
opendbc `14ec02f8`, also built):

| suite (`tools/test_runner.py -j 12`) | push18 | push19 |
|---|---|---|
| `test_e2e_stop`, `test_stop_gap`, `test_stopping_debounce`, `test_close_follow`, `test_lead_brake_close_follow` | 111 passed (the new two do not exist) | **143 passed**: +12 `test_e2e_stop`, +17 `test_stop_gap`, +3 `TestStopHelpersBuildGate` |
| opendbc `test_elesys_stop` + `test_elesys` | 173 passed | **178 passed**: `test_elesys_stop` 30 -> 35, `test_elesys` 143 on both (its `test_panda_allows_every_flashed_frame` passes on both: the build has the panda library) |
| every opendbc Honda test (`car/honda/tests`, `sunnypilot/car/honda`) | 375 passed | **380 passed** |
| `openpilot/sunnypilot` + `openpilot/selfdrive/controls` + `openpilot/selfdrive/car` | 2343 passed, 6 skipped | **2375 passed, 6 skipped** (the +32 above) |

With the review's fixes (sunnypilot `e9eb543b6`, opendbc `be96a51b`): the five suites of the first row **157 passed**
(`test_e2e_stop` 13, `test_stop_gap` 27, `test_stopping_debounce` 23 with `TestStopHelpersBuildGate` 6); opendbc
`test_elesys_stop` + `test_elesys` **181** (`test_elesys_stop` 38); every opendbc Honda test **383**; the whole
openpilot suite (`tools/test_runner.py -j 12`, CI's unit-test collection) **3637 passed, 45 skipped, 1 xfailed, 0
failed** - the first build's 3623 and the 14 new tests.

With the 0.1 m/s plan rule (sunnypilot `0bc37d7dd`, opendbc unchanged at `be96a51b`): the five suites **158 passed**
(`test_e2e_stop` 14: the constant at 0.1; a plan just under 0.1 fires, 0.1, 0.18 and 0.16 m/s two seconds out do
not; the fixture's 161 stop is now the model's own; the 130 give-way frames latch with 0.3 and not with 0.1); opendbc
`test_elesys_stop` + `test_elesys` **181**; `openpilot/sunnypilot` + `openpilot/selfdrive/controls` +
`openpilot/selfdrive/car` **2390 passed, 6 skipped**. Each threshold mutant (0.3, 0.2, 0.15, 0.05, `<=` for `<`)
fails at least one test with the constant's own pin left out.

No failure, error or collection error on either side; the same six skips. The three new suites: three runs out of
three. ruff: clean on both repos (opendbc's own config included). codespell (the repo's settings): no hits in the code
or in the lines written for push19; the copied reports carry their British spellings as written. No CRLF; no mode
change (`longitudinal_planner.py` stays 755, the new files 644). No new Params key, no cereal change, no C++.

**The hold removal changes nothing** (stop-gap with `hold_on=False` as designed against the shipped module):

* Module level: 1,896,297 frames - 9,408 point-mass stops (21 rest points x 7 decel caps x 4 gaps x 4 speeds x 4
  plant and noise variants), 144 with a creeping, reversing or moving-off lead, and 3,400 fuzz streams with every
  trip, pause, the catch, garbage inputs and the stop entry - give the same accel bit for bit (`float.hex`), the same
  state on every frame, the old hold flag always False, and log lines that differ only by the old
  `hold_t=0.00 hold_d=0.00`. Every end reason was hit (entry, camera, planBraking, pullAway, nolead, off, hazardHold,
  radar, gas, newTrack, leadJump, downhill).
* Closed loop, the v2b sim itself (real planner, MPC, radard, LongControl and opendbc CarController): the 50 logged
  queue-stop replays and the 50 logged-plan replays give identical per-frame plan hashes, CAN hashes, traces and rest
  gaps with the designed module and planner and with push19's (29 of them lifted); the designed arm reproduces the
  original v2b replay outputs byte for byte. The same for all 1,140 jobs of the v2b safety sims (launch-then-brake,
  stop-and-go, crawl-launch-brake, cut-ins on the approach and while following, creep-stop, brake to a stop): 0 of
  1,140 differ (767 of them lifted, 1,273 `stopgap` lines).

### What to check on the next drive (full rlogs needed)

**Each red-light stop with nothing ahead:**

1. The stopping state begins at 0.74-0.80 m/s, 1.5-2.5 s before the wheels read zero, with an `e2estop on` line at
   that moment, when the model's plan has come to rest by then (12b, 142). Where the plan comes to rest later the line
   comes later (170: about 0.6 m/s); where it never does (161) there is no line and the stop is today's, at 0.28 m/s.
   On a grade outside -2.5..+1 degrees it still begins at 0.28 m/s, with no `e2estop` line.
2. The `hondastop` line shows `firm=N v=0.7x`, with no `max_roll` and no `weak`.
3. On the flat, the car rests within 0.3 m of the plan's rest point at entry, and within 0.4 m of the HUD figure seen
   3 s out.
4. The brake counts do not fall between the entry and wheels-zero.
5. The grade-removed IMU deceleration at the stop is 0.4-0.65 m/s^2. Compare the jerk against the queue stops'
   3.3-7.0 m/s^3.
6. Every `e2estop` line is followed by wheels-zero within 3 s; one that is not is a give-way false positive. Look at
   the `e2estop` lines at turns and give-ways in particular: the five newest drives had no slow roll-through at all,
   so they could not measure how often it happens (the older routes: with 0.3, 3 of 8 roll-throughs latched, 1 of
   them a hands-off give-way; with 0.1 only aa does, a light that turned green during the crawl).
7. Queue stops are unchanged by Fix A.
8. Launches from a red-light stop leave the stopping state on the same plan as the model's own flag drops (no
   `e2estop` line at a standstill; the first build's 0.10-0.14 s hold is gone).

**Each queue stop:**

1. Every engagement writes a `stopgap` line, and most end at the stop entry (`entry` or a pause name, list above).
   Count the trips (`radar`, `camera`, `newTrack`, `leadJump`, `pullAway`, `planBraking`). The process replay of 182
   ended 2 of its 6 engagements at the entry, 2 on `radar` and 2 on `camera` (open loop, so only indicative): more
   trips than entries on a drive is a WATCH, not a failure.
2. Lifted stops rest at 4.9-5.6 m on the radar, none below 4.7 m. Stops it did not lift stay at a median of about
   5.0-5.4 m. The long stops left should be behind a creeping lead or after a hard brake. On lifted stops also log the
   roll after the entry: the landing assumes 0.57 m, and a lifted stop that rolls more than 0.9 m is the case to
   watch (in replay, stop-gap alone ended 6 of 360 such runs at 4.59-4.69 m; with Fix A's firm-up the same runs end
   at 4.82-4.87 m).
3. The stop entry is still at 0.75-0.79 m/s, with a 0.48-0.68 m roll.
4. On lifted stops, aTarget is never more than 0.30 above the lowest candidate, and there is no gas or brake take-over
   in the last 2 s.
5. Launches from lifted stops are no slower than today's launches from normal stops.

### Review before pushing

The report's section 4 asked, before flashing, for the safety sim with both fixes together and Fix A's give-way scan
on the newest rlogs. Both were run on the built trees, with a logged-stop replay, a code review and the test suites:

* **Safety sim, both fixes against push18** (1,140 pairs, the same seven families; plus the measured brake plant and
  close follow's own 4,160 stop pairs): **no touches, no new touch in any set.** Where push18's closest point is under
  4 m the most room lost is 0.15 m (0.02 m on the measured plant, 0.01 m in close follow's families). Fix A adds at
  most +0.10 s to a launch in the sim. One crawl run (crawl-launch-brake) rests 1.81 m short of push18's 8.53 m, at
  6.72 m: the MPC's stop request flickered at a = 0.1 and the stopping debounce never completed, so the car crept on -
  the old flicker, reached with a slightly faster arrival. On the road it would read as a `hondastop end=left` followed
  by a crawl and a second stop.
* **A correction to the stop-gap's safety line** (DRIVES section 3c): "moving intrusion at most 0.60 m, only below
  9 km/h" holds in experimental mode on the design plant. In close follow's stop-and-go family with experimental mode
  **off**, stop-gap goes up to 1.90 m further inside the aggressive target than push18 (12.4 km/h; 6 runs over 0.85 m
  with both fixes), and 0.80 m at 15 km/h on the measured plant. The closest points are no worse (4.66 -> 4.92 m) and
  nothing touches; the v2b sims had not covered experimental-off stop-and-go.
* **Give-way scan** (push19's own module on every planner frame of 114 rlog routes, 103 with a pitch, 15.6 engaged
  hours): 235 latches; 124 at rest and 53 behind a lead changed nothing; 14 red-light and short no-lead stops; 2
  roll-throughs (130 and aa, above). On 17f-183: 32 latches, 0 false, but no roll-through to test against. That scan
  used the 0.3 rule; the 0.1 rule's is the point after next.
* **Logged stops, both fixes:** every red-light number of the 0.3 build's report is reproduced; on queue stops push19
  equals stop-gap alone on 49-50 of 50 with the plant the v2b replay used. That plant ignores brake counts in the
  stopping state, so Fix A's firm-up cannot move it there; on a plant driven by the counts the firm-up moves a stop's
  rest by -0.06..+0.22 m, never brings a lifted stop closer, and every lifted stop rests at 4.82 m or more.
* **The 0.1 m/s plan rule (your pick, the review's option b).** Fix A's module with 0.1 on the same 2,764,746 planner
  frames (identical at a 2 ms lag): 110 -> 103 `e2estop` lines, and no frame asks to stop where the 0.3 build did not
  (it can only latch later or not at all). 130 113.9 (the give-way), de 518.6 (a roll-through behind a lead) and 9f
  306.4 (a right-turn stop the car made anyway, now on the model's own flag 0.9 s later) no longer latch; every other
  no-lead red light and short stop latches on the same frame, aa 437.8 too. 161 145.8 loses its early entry: the model's
  own stop at 0.29 m/s, 1.8 s later, so the replay's 0.21 m (0.14-0.26) and 0.41 m/s^2 at wheels-zero go back to today's
  (re-running the replay's sim with the entry there: 0.01 m, 0.23 m/s^2). 170 (a qlog, 2 Hz) latches one model frame
  later, at 0.61 m/s instead of 0.76; the same sim gives 0.26 m saved (0.22-0.30) and 0.43 m/s^2 at wheels-zero, against
  0.32 m and 0.50 entered at the 0.3 build's own 2 Hz latch (the report's 0.26 m and 0.51 entered at the 0.8 m/s
  crossing); a second replay, its plant fitted at each latch, gives 0.29 -> 0.20 m and 0.48 -> 0.40. So the later latch
  costs 0.06-0.09 m; the 20 Hz latch falls somewhere between the two frames. Three more latches drop: 12b 231.6 and 181
  531.1, where the MPC's rule or the model's flag already had the stop, and 20 3323.6, a queue stop on a turn on an old
  build, now on the model's own flag 1.85 s later. 30 come later, by 1-26 plans: 17 where the MPC's own rule already had
  the stop, the rest on builds before push17 except 178 1695.7, where the latch had begun a creeping-lead stop 2 plans
  before the MPC's rule (the replay's one Fix A difference on queue stops, 178_1696.9); now the MPC's rule begins it.
  The closed-loop safety sims, the logged-stop replays and the process replay of 182 in this section ran on the 0.3
  build. Re-run on the 0.1 build: no touch in the 1,140 safety-sim pairs (none with push18 either) and the same worst
  cases as the 0.3 build; the process replays of 182 and 17f give the 0.3 build's longitudinalPlan, carControl,
  controlsState and sendcan exactly; the logged-stop replays of 12b, 142 and 17f are unchanged; the CI unit-test job
  passes 3638 (46 skipped, 1 xfailed; on its first run test_params_gps and test_big_log timed out, and alone they pass 3
  of 3 here and on push18).
* **Code review**, fixed in this push: the at-rest launch hold above; stop-gap engagements that ended at a standstill
  or above 9 km/h wrote no line (now `end=standstill` / `end=fast`); the gates the tests claimed to pin but did not
  (camera probability, range jump, crash count, the queue moving off on speed, the profile cap, the catch bound, the
  hold after engaging, the except path, the constants, the reset and pitch wiring in the planner, the soft stop's
  firm-up rate). A mutation run now kills 92 of 95 mutants (57 of 90 before); the three left change nothing on this car
  or are a design choice. The soft stop's docstring now gives the bound MAX_ROLL actually sets (gone by 3.0 s after a
  0.8 m/s entry, 4.0 s at the 1.2 m/s bound).
* **Re-checked after the fixes:** the process replay of 182 (plannerd + controlsd + card, segments 11-24, where the
  four delayed launches were) now leaves and enters the stopping state on the same 10 ms frame as push18 every time
  (16 entries, 15 exits), with segments 11-15 identical to push18; what still differs is the stop-gap lifts and the
  soft stop's firm-up, as intended. Fix A's module on every planner frame of the 114 rlog routes: identical to the
  first build at or above 0.1 m/s on all 2,764,746 frames; below it the e2e stop flag is the model's own. The 1,140
  safety-sim pairs on the fixed tree: plans, CAN frames and outcomes identical to the first build on all 1,140 (the
  sim's model stand-in has no smoothing, so the at-rest rule cannot differ there), so the safety numbers above stand.
* **CI note:** under heavy load `test_hardwared_sensor_stall` failed once in four runs on push19 (a timing test push19
  does not touch). If the mirror's unit-test job goes red on it, re-run the job before treating it as a push19 failure.

### Also in this push (documents only)

* `docs/fork/DRIVES-17F-183-2026-11.md` (drives 17f-183: red lights, pull-aways, queue stops),
  `docs/fork/RED-LIGHT-STOPS-2026-11.md` (the red-light mechanism and Fix A) and `docs/fork/UPSTREAM-2026-10.md` (the
  2026-10-29 upstream review), each as written, the first two with a note at the top that their fixes shipped here.

---

## 2026-11-01 — push18: the board engages at once (`7fd409a3`), the lamp board's lean telemetry (`e8854f9e`), lamp-board warnings

You asked for the engage to stop waiting for your hands ("i hate having to let go of the wheel for engage ... i would
rather it activates immediately"), approved the board change, and left the lamp-board side to my judgment. **Branch
`brake-lamp-alert`; opendbc `14ec02f8` (layout-2 copy `00c79383`); EPS-LKAS `engage-at-once` `7fd409a` and `blr-v1`
`e8854f9`/`e50f6c8`. Both images are bundled; neither board is flashed. Not driven yet.**

### What you will notice

* **Steering takes over as soon as openpilot asks, hands on the wheel or not**, at any speed above the EPS floor
  (51 km/h), and full assist comes in about 0.6 s instead of 2.2 s. The board's driver hand-back used to run even when
  it was not steering, so an ordinary turn below the floor latched "driver override" and the engage waited until your
  hands came off: on routes 129-161, 53 of 208 floor crossings waited (p90 3.8 s, max 16.8 s) and 8 never got the
  wheel. Replayed with the new board, none wait. The override itself, once steering, is exactly as tuned. MADS no
  longer pauses when you turn the wheel below the floor or parked; at speed a hard push still hands the wheel back.
* **The brake lamp board sends about half the data** (0.48% -> 0.23% of the car bus): the debug signals are gone, the
  same lamps. Every field openpilot reads kept its place, so nothing on this side changes but the copies.
* **Warnings when the lamp board fails** - offline, latched, not lighting, stuck on - from `0355956e`, warnings only
  (`docs/fork/BRAKE-LAMP-RELAY.md`, "Onroad alerts").

### On the car

Update both boards from Settings > gateway, parked: the steering board to `7fd409a3`, the lamp board to `e8854f9e`.
The lamp board's is its **first CAN update from the comma**, and the first run of its CAN bootloader on hardware; if
it fails part-way the board waits in its bootloader with its output off (the pedal still lights the lamps) and the
button tries again. On the first drive: engage a few times at the floor with your hands on the wheel, and check the
lamps light when openpilot brakes.

### Where the details are

The board's `HANDOFF.md` 0q (the engage measurements and the change) and `blr/docs/BLR-HANDOFF.md` (layout 2);
`docs/fork/GATEWAY-UPDATE.md` (both images' rows), `docs/SP_HUD_STATUS.md` (REASON 4 and 15),
`docs/fork/LKAS-GATEWAY-PROTOCOL.md` (the 0.4 s ramp), `docs/fork/BRAKE-LAMP-RELAY.md` (layout 2). Reviewed
independently before shipping: no defect in the engage change; three low findings on layout 2, all fixed in the
firmware (a forced-OFF timeout the route report could miss, an untracked layout-1 DBC, layout notes for cabana) or in
the copies (opendbc's `test_blr.py` sizes, sunnypilot's `BOARD_CLASS` test line).

---

## 2026-10-29 — push17: the updater stops copying itself all night (board `883a3cd1` unchanged)

You asked for the overnight writer to be fixed and pushed straight away. **Branch `updater17`, two commits on push16
(`c5aec4728`): the change and its review. opendbc (`469d12c7`), panda and both boards unchanged. Not driven yet.** The
details are in `docs/fork/STORAGE.md` section 7.

### The short answer

* **What wrote about 58 GB a night while the car was parked at home was almost certainly the comma's own updater.**
  Everything measured points to it, but no per-process counter named it before push16's parked summary, so the first
  summary on push17 is also the proof. On unmetered Wi-Fi it checks for an update every 1.5 hours, and every time -
  even with nothing new - it deleted its ready-to-install copy of the software (about 2.5 GB with its git history) and
  made a fresh one: about ten copies a night, 57-61 GB of writes counted. Of the 69 checks October's logs let us count,
  2 or 3 found anything new.
* **It was not filling the storage** (retention was normal); it was wearing the flash and using power while parked.
  This is comma's own code: sunnypilot and comma's current updater do the same.
* **push17 keeps the ready copy when it already holds exactly what was just downloaded**, and makes a new one only
  when something changed. A night parked at home should come down to about 8 GB (13-14 GB on a night a push lands).

### What you will notice

* Nothing, in the car or on the screen. Updates arrive and install exactly as before: "update available", the
  software page, the version line and release notes, the install when the comma next starts.
* The first check after each drive still makes one copy, and so does the first check after the comma was offline (a
  parking with no Wi-Fi, or a Wi-Fi drop). So a night at home is about one copy, not none.
* **The updater is how every fix reaches the comma, so this was built to fail safe.** If anything about the ready copy
  is in doubt - not marked complete, another commit or branch, an extra file outside the submodules (build products
  included), a moved submodule, other git settings, a git error - it deletes and copies exactly as before. A copy a
  drive interrupted half way (Tuesday 16:53, route 158) is never taken for a complete one: only the "complete" mark
  says that, and the updater clears it at every start.
* What it trusts, as the old copy did: that nothing but the updater touches the ready copy. A change git cannot see
  without reading every file (the same size and time stamp, or a piece missing inside `.git`) is not looked for.
  Nothing on the comma does that, and the old code never checked the folder it copied from either.

### How it works

`openpilot/sunnypilot/system/updated/finalize_reuse.py`, called from two marked places in upstream's `updated.py`
(`FORK(UPDATER)`):

* Before the download, it notes whether the ready copy is marked complete and at which commit and branch. The mark is
  then cleared during the download, as before, so a power cut mid-update still installs nothing.
* After the download, if that copy was complete at the commit and branch just downloaded, it runs on it the two
  clean-up steps a fresh copy gets, checks the submodules, the git settings and that git sees no file changed or
  extra outside the submodules, ignored ones included, and puts the mark back. Otherwise: the old delete and copy.
* What the comma does at its next start is unchanged: it installs a ready copy marked complete, as before.

### What the routes will show

* Nothing new: the updater only runs parked, and nothing logged parked reaches a route. Its line ("finalized update
  already at ..., kept it") stays in the comma's own log.
* **The check is push16's `deleter parked summary`**, half a minute into the first drive after a night at home:
  `disk_written_mb` about 8 GB (13-14 if a push landed overnight) instead of about 55-60 GB.
* Whether a check kept the copy or made a new one, and why, is only in the comma's own log (`finalizing in full:
  ...` with the reason). A route cannot show it.

### The proof

* 36 new tests (`test_finalize_reuse.py`), most of them the real updater code against real git repositories with a
  submodule: kept when nothing is new, with everything the software page reads the same as after a copy; a fresh
  copy on a new commit, a branch switch (also back and forth at one commit), a rollback, a half-made copy (route 158),
  a broken or hand-changed copy, a stray build product, and after a failed download; an OS (AGNOS) update; and seven
  checks in a row that end exactly as the old code's, file for file, with 4 copies instead of 7. Against push16's
  updater the 6 tests of what is new fail and the other 30 pass.
* The review (three independent checks: trying to break it, the real updater loop on the real overlay filesystem old
  against new, and a code and document review) found nothing that could stop an update. It found two gaps, fixed in
  the second commit: a stray build product at the top of the ready copy was kept (the check now lists ignored files
  too, and untracked ones whatever git's settings say), and no real-git test held the branch alone (one now switches
  branches back and forth at one commit; a version that compared only the commit fails it).
* The same code on the real overlay filesystem the comma uses, through 15 checks with a restart, a failed check, a
  failed download and a rollback: 6 copies instead of push16's 11, and every result the same check for check. And
  the whole updater loop, old against new, through 36 checks, three installs at a restart and a drive starting
  mid-check, run again on the review's fix: 13 copies instead of 29, and everything else identical, down to what
  each install put in place.

### Also in this push (documents only)

* **The full logs of 15d and 158** (COMM-ISSUE.md 9.13). Wednesday's alert (15d): hardwared sat 4.4 s inside the
  kernel reading the 18 temperature sensors, using almost no CPU, while its other thread kept working - so not Python's
  internal lock, and not the storage. Whether a starved kernel helper on core 4 held the sensor's lock, or the sensor
  read itself was slow, is still open; push16's stall report will say on the first drive that has one. Tuesday's 8.4 s
  storage stall (158) was core 4 at 100 % for 24 s while engaged: its disk helper threads got no CPU and the disk
  writes waited. push16 covers both. Drive several minutes engaged: a short or unengaged drive cannot show core 4.
* COMM-ISSUE.md 9.2 corrected: its two path letters (now as in 9.13), 15d no longer "qlogs only", a CPU statistic that
  described an idle thread, and the sensor count (18 on the comma 4).

### Gates

On `~/sp-long`, branch `updater17`:

* The new tests: 36 of 36, three runs out of three with the other updater tests (89 at -j 6), in one process, and
  with no git config of the machine's at all.
* The full suite (`tools/test_runner.py -j 6`): **3534 passed, 45 skipped, 1 xfailed** - push16's 3498 and the 36
  new. The one skip fewer is how the runner counts, not a test: a class skipped as a whole (`test_sensord.py`'s
  `TestSensord`, comma hardware only) gets one record per batch its tests land in, and with 36 more tests its six now
  share one batch (3581 tests collected before, 3617 now).
* ruff: clean. ty: 5 diagnostics, unchanged, none in push17's files. codespell (the repo's settings): no hits in the
  lines push17 adds. No CRLF, no mode change (`updated.py` stays 755, the new files 644). No C++, no new Params key.
* `git status` on this tree shows no tracked file modified but this change's own: the repo's `* text=auto` leaves no
  file that would make the clean-tree check decline every pass.

### What to check

* The first `deleter parked summary` after a night at home on push17: `disk_written_mb` about 8 GB, not 55-60.
* If it is still about 55-60 GB, look at the same line's `writers`:
  `openpilot.syste` with about half of it means the updater <!-- codespell:ignore syste -->
  still made a new copy at every check: safe, updates still arrive, but no saving, and the reason is only in the
  comma's own log. If that name is not near the top, the writer was something else.
* The next push after this one appears as available and installs as before.

## 2026-10-28 — push16: room to breathe (board `883a3cd1` unchanged)

Your question after push15: "i got low speed storage problem again, is comma dying?? allocate more spare space if you
think [that's] worth?", and the alert on Wednesday's drive. **Branch `storage16`, eight commits on push15
(`2984df599`): the deleter and its review; then the alert's own fix - card moved to core 6, which it shares with the
camera program, then hardwared's sensor reads on threads of their own with new diagnostics - and its tests; then these
documents; then the alert fix's review; then a second review of the whole branch (three checks; COMM-ISSUE.md 9.12).
opendbc (`469d12c7`), panda and both boards unchanged. Not driven yet; not pushed.** The details are in
`docs/fork/STORAGE.md` (storage) and `docs/fork/COMM-ISSUE.md` section 9 (the alert).

### The short answer

* **The comma is not dying.** Nothing on it reports a storage fault: ext4's error count is 0 in every storage report,
  and the kernel logs of all 130 routes downloaded so far (9 July to 27 October) have no flash or I/O errors.
* **Wednesday's alert was not a storage alert.** On the 01:12 drive (route 15d) it was "TAKE CONTROL IMMEDIATELY / Low
  Communication Rate Between Processes" at 01:18:08, at 59 km/h, for 0.9 s, with no disengagement. The part of
  openpilot that reports the device's temperatures (hardwared) stopped for 4.8 s inside its temperature-sensor reads.
  The storage was idle at that moment. Sunday's alert (route 153) was the same, in the power readings.
* **What these alerts and the earlier storage stalls have in common is one CPU core running flat out.** card,
  controlsd and selfdrived share core 4; together they used about 60 % of it in July and 99.5 % on Tuesday's 01:26
  drive. Every stall since 22 October came after half a minute of that core at full load.
* **More free space would not fix the alert.** The stalls also came at 11-13 % free, and without any deletes. Giving
  core 4 room is the fix for the alert, and push16 does that too: see "The alert: one CPU core full" below.
* **What push16 does do is the part of your idea the logs support:** a bigger cushion of free space, used so that the
  comma stops deleting old drives while you drive.

### What you will notice

* **The first time the comma is parked and on with push16 for about 10 minutes, it deletes about 9 GB of your oldest
  drives**: roughly 75 minutes of driving, about the oldest two days. It waits 2 minutes after you park, then deletes
  one old minute of recording every 6 seconds. Free space then reads about 20 % instead of 10 %, and the comma keeps it
  there by deleting while parked: a few minutes after each drive.
* **The device keeps a little less history.** It reaches back about two weeks now (on Tuesday it was deleting the
  drives of 12-13 October), and about two days less after this. Every drive's qlogs and small videos are uploaded, and
  they stay in comma connect. What goes for good is what only the device had: the oldest drives' full-resolution video
  and full logs, which you can then no longer request.
* **Your bookmarked drives and the boot and crash logs are not touched** while there is room, and nothing you request
  in connect is deleted before it has been sent while there is room (above the 10 % floor; below it upstream's
  oldest-first rule applies, as before). Make the request while the comma is on and online, so it reaches the device;
  the whole drive it belongs to is then kept until 30 minutes after the comma's upload queue last listed any of it.
* **One thing worth doing in the next week:** in connect, request the full logs (rlogs) of routes 152, 153 (Sunday's
  alert), 158 and 15d (Wednesday's alert). Connect has only their qlogs. The full logs carry the kernel log, which
  names any CPU-4 kernel worker stuck 30 s or more around the alerts and the work queued behind it: thermal or power
  work there would point at core 4. A shorter wait leaves no line, so they can support or weaken the core-4
  explanation, not prove it. Once the request has reached the comma, it keeps them until they are sent.
* **While you drive it normally deletes nothing.** Before, at the 10 % floor, it deleted one minute of old recording
  (about 120 MB) for about every minute you drove: 1,453 times over the 115 drives downloaded since July. Now it
  deletes while driving only below that same floor, which takes a drive of more than about 75 minutes with no parking
  before it, and then slowly, one file every 6 seconds.
* **Nothing else in the storage part changes**: driving, alerts, settings, uploads.
* **"Low Communication Rate" from a slow sensor read, as on Sunday and Wednesday, should be gone** (below). It can
  still appear for a real fault: a reading stuck for longer than about 7-8 seconds raises it as before.

### The alert: one CPU core full since the 1 October speed cap

**What was wrong.** The comma has eight CPU cores. openpilot puts the three programs that run the car's controls on
one of them, core 4, at the highest priority there: card (talks to the car), controlsd (the steering and speed
calculations) and selfdrived (decides engaged, disengaged and the alerts). On 1 October an update capped the fast
cores at 1.69 GHz, about 40 % slower than before, and since then those three have needed nearly all of core 4: 60 % of
it in July, 99.5 % on Tuesday's 01:26 drive. A core that full leaves no time for the Linux kernel's own housekeeping
jobs that belong to it; on that drive the kernel logged one of them waiting more than two minutes. The part of
openpilot that reports the device's temperatures and power (hardwared) reads them from the kernel, and on Sunday
(3.7 s) and Wednesday (4.4 s) one of those reads waited. The report stopped for more than 3 seconds, and selfdrived
took that as "the programs are not talking to each other": TAKE CONTROL IMMEDIATELY. The full core also held the
controls back themselves: on Tuesday most steering and speed commands were built from data a frame (10 ms) older than
they should have been, because each of the three waited for the others to finish.

**What changed.**

* **card moves to core 6**, which until now only ran the camera program (about 8 % busy). Core 4 should drop from
  about 100 % to about 50 %, and core 6 rise to about 55-57 %. Same programs, same priority, same calculations: only
  where they run.
* **card does a little less work each frame**: a conversion it makes 100 times a second skips a slow step, worth
  about 2 % of a core. Its result is exactly the same, checked on every message of Tuesday's drive.
* **hardwared reads the temperature and power sensors on helper threads** and, if a read is slow, keeps reporting the
  last real readings. While the temperatures are more than 1.5 s old its overheat level can rise but not fall; once
  any reading is more than 6 s old it stops reporting, as before, so a real fault still raises the alert, a few
  seconds later than it used to.
* **hardwared now runs only on cores 0-3**, off the real-time cores 4 and 5 (core 6 is isolated, so nothing ordinary
  runs there).
* **New lines in the routes**: one for any minute in which a core's kernel housekeeping waited a second or more, one
  for the first minute and every tenth, and a whole-drive summary (repeated in the next drive's first line). If a
  sensor read is ever slow again, they say which one, for how long, and what held it.

**What you should see.**

* No "Low Communication Rate" from a slow sensor read like Sunday's or Wednesday's: on the bench a 3.7 s and a 4.8 s
  stuck read now give no alert, where push15 gave it both times.
* The steering and speed commands back on fresh data, as in July. You may not feel it.
* Nothing else: no setting, nothing different in how it steers, brakes or accelerates; the ACC stand-down and AEB are
  untouched.
* **The one risk: the camera now shares core 6 with card**, and card has the higher priority there. The numbers say it
  fits: card takes about half of core 6, in bursts of about 5 ms every 10 ms, so a camera frame can wait one burst
  (about 5 ms, 11-15 ms at worst) of the 50 ms it has. But it has not been tried in the car. If the camera program
  dropped about three frames within a few seconds, openpilot would show "TAKE CONTROL IMMEDIATELY / Driving Model
  Lagging". I will check the first drives' logs for exactly that; if you see that
  alert, or the camera stutters, tell me. The fallback (selfdrived on core 6 instead of card) is ready to go.

**What is still unknown.**

* How exactly the full core held up the sensor read on Sunday and Wednesday: one of two ways, and only those drives'
  full logs (rlogs) could say. The new lines are built to tell the next time. Requesting the rlogs of 153 and 15d in
  connect (above) would help.
* Why the stalls started on 22 October, when core 4 was already busy in September.
* **Core 5 is the next one.** It runs the screen, the planner and the radar processing, at about 90 % on the recent
  drives (about 70 % in July: the screen's program has grown). push16 does not change it, and it is now the busiest
  core. The new lines watch it; if they show it starving, the next step is to move the planner and radar processing
  to core 4, which push16 leaves about half free (controlsd and selfdrived, about 51 %).
* None of this has been driven yet.

### What it was (the storage)

On the drives since push12's storage diagnostics (153 to 15d), /data stalled for minutes on 157 and for seconds on 156,
158 and 15d, and the two alerts (153, 15d) came from hardwared's sensor reads with the disk idle. Against the storage
being the cause:

* The deletes do not line up with the stalls. 155 deleted 29 segments with no stall; 158 stalled 425 s before its
  first delete; 152, 153 and 156 never reached the floor. On 157, four of six stalls did begin 6-13 s after a delete,
  which is why deleting while driving goes anyway.
* The flash answered fast when the work reached it: inside a 157 stall a 21 MB backlog drained in 0.51 s.
* On 157 the kernel logged a worker on CPU 4 left without the CPU for at least 6 minutes, with CPU 4's disk-dispatch
  work queued behind it, while card, controlsd and selfdrived kept core 4 at 99.5 %.

### How it works

`openpilot/sunnypilot/system/deleter_policy.py`, called from upstream's `deleter.py` (`FORK(STORAGE)`):

* **Parked**: once the car has been parked 2 minutes, below 20 % free, the oldest segment whose qlog and small video
  comma's uploader has already sent (so connect has them) and whose drive connect's upload queue has not listed in the
  last 30 minutes, one every 6 seconds, until 20 %. The newest drives, not uploaded yet, wait for the uploader. The 2 minutes cover a boot straight into a drive and a short
  stop, so a drive does not begin just after a burst of deletes.
* **Driving**: nothing, unless free space is below upstream's floor (10 % or 5 GiB), which stays the floor at all times.
  Then the oldest segment, uploaded or not, as before, but one file at a time, the largest first, 6 s apart, so the
  freed space reaches the flash in small pieces instead of 120 MB at once. Below 8 % (the "Out of Storage" alert is
  below 7 %) without the wait.
* **Kept from upstream**: the oldest first, never the segment being recorded, and your bookmarked segments and the boot
  and crash logs only below the floor, last.
* **No settings and no Params writes.** "Driving" is manager's `IsOffroad`, which the uploader also reads; the upload
  queue is athenad's `AthenadUploadQueue`.

### What the routes will show

Four new things, all in the qlogs:

* `deleter deleted`, each delete: which segment, why (`routine` parked or `critical` below the floor), its size and
  files, how long it took.
* `deleter parked summary`, half a minute into each drive: how long the car was parked, what was deleted, how much the
  device wrote to /data meanwhile and **which processes wrote it**. On Monday and on Tuesday, 57-61 GB was written
  while the car was parked from the early morning to the afternoon, by something the logs do not name; this names it
  if it is one of openpilot's own processes. A root process shows only as `procs_unreadable`, with its writes in
  `disk_written_mb`, and one that comes and goes between the 5-minute samples is missed.
* In the `storage report`: the flash's own wear estimate if the kernel exposes it (`ufs`), and the CPU clusters' speed
  caps (`cpu`).
* For the alert (COMM-ISSUE.md 9.7): `sched baseline` in the first minute of each drive and every 10 minutes after
  (unless that minute is a starvation one), `sched starvation` in any minute a core's kernel housekeeping waited a
  second or more, `kthread runnable, not run`,
  `sched drive summary`; and only when a sensor read is slow, `hardwared slow sensor read`, `hardwared sensor stall
  report` (at most one per sensor group every 10 s), `deviceState masked a sensor stall`, or `deviceState held:
  sensors stale` then `deviceState resumed`.

### The proof

* 49 new tests for the deleter (`test_deleter_policy.py`; 4 of them from the second review): the thresholds, the
  2-minute wait and the pacing, uploaded-only parked deletes, upstream's order and locks, bookmarks and boot / crash
  left to the floor, connect's upload queue, file-by-file removal, the real deleter loop on a fake clock through a parking, a boot straight into a
  drive, a short stop, drives above and below the floor, an emergency, ignition on half-way, waiting for the uploader,
  and a whole parking into the next drive's parked summary. 7 more in `test_storage_diag.py` for the UFS, CPU and
  per-process readings.
* 41 deliberate breakages of the new code (deleting while driving, ignoring uploads, no pacing, a cached upload flag,
  deleting bookmarks while parked, no 2-minute wait, ignoring the upload queue, and so on): every one fails a test.
* The review found four things, all fixed with tests that failed first: parked deletes took bookmarked segments and
  the boot / crash logs before drives still waiting to upload; they ran at one a second from the first second
  parked, including the seconds after a boot just before a drive; the parked summary always said
  `waiting_for_upload: false`, because the drive's own passes reset it before the summary was written; and a file
  requested in connect could be deleted before it was sent.
* Upstream's `test_deleter.py` replaced `os.statvfs` for every later test in its worker and never put it back; it now
  patches it per test (`FORK(UPSTREAM-FIX)`).
* For the alert, 79 new tests (COMM-ISSUE.md 9.8; 4 of them from the second review), among them the real hardwared
  with a sensor read stuck in the kernel: on the bench a 3.7 s stuck read (Sunday's) and a 4.8 s one (Wednesday's)
  now give no alert, where push15
  gave the alert both times; a 10 s one still stops deviceState and raises it, as before. Its 37 deliberate
  breakages (card back on core 4, a sensor read back on hardwared's loop, no age limit, the cooler-never rule
  removed, no CPU mask, the stuck-thread detector off, and so on): 37 of 37 fail a test.
* **The alert fix's review** (two reviewers; COMM-ISSUE.md 9.11) found no fault in the steering, braking, the ACC
  stand-down or AEB, and these, each fixed or answered with a test that failed first:
  * A slow power read alone stopped the thermal status from falling, even with the temperatures normal again: in the
    bench, parked at 101 C then 40 C with the battery read stuck 5.3 s, it stayed "critical" throughout. Now only
    old temperatures hold it. (Before push16 the same slow read meant the Low Communication Rate alert instead.)
  * The stall report looked at the kernel threads of cores 4 and 5 only; card's new core 6 is in it now.
  * One new test failed at random (2 runs in 10): it read a log line a moment before the program wrote it. Fixed in
    the test, and the tests now widen that moment on purpose so they cannot pass by luck: 30 of 30 runs alone, 10 of
    10 with every CPU busy, 3 of 3 parallel runs.
  * Six of the reviewer's 20 deliberate breakages passed the tests (for example the power statistics sampled twice,
    or the starvation lines never switched on). Eight new tests: all six fail now, and so do nine breakages of the
    review's own changes.
  * Numbers corrected: card's conversion was about 2.7 % of a core, not 4 % (the saving is 1.6-1.8 points); the
    camera's core 6 ran about 8.5 %, not "2-18 %". Core 5 and the camera risk are above.
* **The second review** (three checks of the whole branch: the code and its tests, a replay against push15, and a
  first-drive check script; COMM-ISSUE.md 9.12) found nothing that makes push16 worse than push15 for steering,
  braking, the ACC stand-down or AEB: a replay of all 72 segments of routes 14d and 155 through radard, plannerd,
  selfdrived, controlsd and card matched push15 message for message (1,043,592 CAN frames sent; the 96 messages that
  differ are carParamsSP, whose steering model file's path names the replay's own folder). Fixed, each with a test
  that failed first:
  * The stall report had no rate limit: reads stuck about 2 s back to back made one every sweep, 1,800 an hour on the
    bench. Now at most one per sensor group every 10 s (360 an hour in the same run), and a read held back is reported
    later if it is still stuck, so the stall that stops deviceState still gets its report.
  * A parked delete could take a file connect had asked for while it was being sent: athenad's queue lists only the
    files still waiting, so the ones being uploaded drop out of it whenever another upload ends, and a failed upload
    is then dropped because its file is gone. Now the whole drive of anything in that queue is kept until 30 minutes
    after the queue last listed it, read on every pass, driving too.
  * Parked deletes counted a qlog as sent if sunnylink's uploader had sent it; connect is where you get your routes,
    so now only comma's uploader counts (sunnylink's uploader is off on your comma, so nothing changes today).
  * Four more tests close the gaps the deliberate breakages found (the thermal rule past the 6 s limit, the stall
    report's core 6, a later window's CPU share, a landed sweep named stale), and two timing tests now wait for what
    they check instead of sleeping (they failed with 20 ms of extra scheduling delay; now not at 100 ms).
  * The wording above was corrected in 18 places (what "on the device" meant, the camera risk, the overheat level,
    which logs can prove what), and the first-drive checks in COMM-ISSUE 9.9 were fixed: `carState.cumLagMs` cannot
    go back to July's, because since 1 October the CAN packets arrive at 99.52-99.57 a second instead of 100, so it
    grows 257-293 ms a minute whatever card does; card is judged by its short-term wobble instead.
  * Not changed: card on the camera's core 6 is still the one risk, checked on the first drives (fallback ready).
* card's new conversion is identical to the old on all 76,779 messages of Tuesday's drive, and a replay of the
  whole drive through radard, plannerd, controlsd and card gives every one of its 655,859 output messages identical
  (191,895 CAN frames sent).

### Gates

On `~/sp-long`, branch `storage16`:

* `scons -j6`: done (push16 changes no C++).
* The full suite (`tools/test_runner.py -j 6`): **3498 passed, 46 skipped, 1 xfailed**. That is push15's 3363, plus
  the 45 deleter tests and the 7 new diagnostics tests (3415 at the second commit), plus the alert's 67 (3482), plus
  its review's 8 (3490), plus the second review's 8 (4 for the deleter, 4 for the alert). The one skip more than at
  3490 is in no file push16 touches: every skip in the suite waits on something this PC lacks (comma hardware, the
  network, routes on disk, an environment variable).
* The sensor tests again and again: the guard and worker tests 20 of 20 alone and 10 of 10 beside 8 CPU-burning
  processes; the changed test files together at -j 6, 191 tests, 3 of 3.
* Process replay, route 157, all 14 segments, radard + plannerd + controlsd + card: **all 655,859 output messages of
  17 services identical** (191,895 sendcan frames), 48c366fae's `card.py` and `helpers.py` against push16's in the
  same tree and build; run again on the review commit and on the second review's, identical again. card's
  conversion: all 76,779 messages of route 157 identical to the old path.
* The 41 deliberate breakages: every one fails a test. The alert's: 37 of 37; the review's 6 survivors and 9 new
  ones: 15 of 15; the second review's 4 survivors and 13 breakages of its own changes: 17 of 17. (On the first
  commit, a first full run failed 7 of the new tests because the mutation run's last breakage, the target as 15 %, had the same length as the original and was undone
  within the same second, so Python kept its compiled copy. The mutation script deletes it since.)
* ruff: clean. ty: 5 diagnostics, push12's 4 and the one in push15's CI test fix (`test_car_stock_alert.py:543`,
  unchanged here); none in push16's files.
* codespell (with the repo's ignore list): no hits in the lines push16 adds.
* No CRLF, no mode change (`deleter.py`, `card.py` and `hardwared.py` stay 755, every new file 644).
* `compile_settings_ui.py --check`: matches (no settings change). No new Params key.

### What to check on the first drives

* The first drive after a long park: a `deleter parked summary` with about 75 routine deletes and `free_pct_now` near
  20. Later drives: a handful each, matching the minutes driven before. `waiting_for_upload: true` with
  `free_pct_now` below 20 means the uploads, not the deleter, are behind.
* No `deleter deleted` line with `onroad: true` unless the drive started below 20 % or ran past about 75 minutes.
* The summary's `writers`: who writes ~60 GB while parked (if it is a root process it shows as `procs_unreadable` and
  unattributed `disk_written_mb`).
* The `storage report`'s `ufs`: a `health_descriptor` with `life_time_estimation_a` / `_b` (0x01 = under 10 % of its
  life used) answers "is it dying" from the flash itself; `entries` instead means this kernel does not expose it.
* The drive's first sched line (a `sched baseline`, or a `sched starvation` if a CPU - most likely 5 - was flagged in
  the first minute): `caps.affinity` `[0, 1, 2, 3]`. Core loads from procLog's per-process CPU (controlsd +
  selfdrived about 51 % on core 4, card about 46-48 % and camerad 7 % on core 6) or the lines' `rt` and `run_pct`, not
  from `cpu.N.busy`, which aliases on a core that is not full (COMM-ISSUE 9.6, 9.9). No `sched starvation` for CPU 4
  or 6; one for CPU 5 is possible (it runs about 90 %) and is information, not a fault.
* The camera, which now shares core 6 with card, strictly (COMM-ISSUE 9.9): no `modeldLagging`, `cameraFrameRate` or
  `cameraMalfunction`; the maximum of `drivingModelData.frameDropPerc` 0.5 or less (0 on 157, 14d, 155); no camerad
  `frame ID skipped` / `requests skipped` lines (three `clearing and requeuing` lines as the cameras start are normal,
  one later is not); the first 10 s of each drive too. Any of them off: the fallback branch `storage16-fallback6`.
  `processingTime` more than about 1 ms over the baseline maximum (narrow 24.3, wide 24.8, cabin 30.2 ms) is a watch:
  if a second drive repeats it, the fallback.
* After the start-up phase (selfdriveInitializing plus about 20 s: every drive shows `commIssue` / `commIssueAvgFreq`
  before that, and 14d's even named deviceState, after a 2.1 s gap at 8.6 s): no `commIssue` / `commIssueAvgFreq`
  naming deviceState unless a `deviceState held: sensors stale` line came first.

## 2026-10-27 — push15: the distance button fix (board `883a3cd1` unchanged)

Your report on the drive home with push14 (route 157, the servo to home): "it does show 4 separate lengths, but it
keeps spassing out ... its not synced with comma screen, its just bad". **Branch `cfbars2`, two commits on push14
(`67c9ebae2`): the fix (`040f3e244`) and its review (below, "The review: a pick during a stall"); opendbc
(`469d12c7`), panda and both boards unchanged. Not driven yet; not pushed.**

### What you will notice

* **One press is one step, and the dash stays there.** 4 -> 3 -> 2 -> 1 -> 4 as in push14, but the bars no longer
  jump back two seconds after a press or come back later in bursts. Between presses the dash changes only when you pick
  a personality on the comma 4's settings page or in sunnylink.
* **The comma 4 and the dash agree.** The "Driving Personality" alert, the settings page while you drive (it follows
  selfdrived) and the dash all come from the same choice. At 1 bar the page shows aggressive (it has three options) and
  the alert says Close Follow.
* **Close follow goes live, and back to shadow, only with the button.** On route 157 it switched 42 times, 27 of them
  with no press. A personality you pick on the page or in sunnylink always leaves 1 bar, also when you pick it right
  after a press while `/data` is stalling.
* Not changed: holding the button (experimental mode), the switch off (4 -> 3 -> 2 -> 4), stock ACC mode, the bar
  values on the wire, and every other car.

### What it was

Not the bars: push14's four values were right on every frame. On that drive `/data` was 10 % free (9.2 of 90 GB,
mounted with `discard`, fstrim off) and stalled for minutes. hardwared's ParamsWriter logged single writes of 1.3-48.9 s,
and up to 71.5 s from request to disk. A press wrote the personality and the 1-bar flag with upstream's non-blocking
`Params.put`, which queues them. selfdrived re-reads both every 0.1 s and takes what is on disk. push14 held a press's
value against those reads for only 20 reads (2 s), or until a read showed that value. So:

* **2 s after a press, the stale disk came back.** At 109.46 s you went 2 -> 1 bar; at 111.70 it was back to 2 (21
  reads), and at 114.07 it was 1 bar again, when the write landed 4.6 s late.
* **Three presses back to a value the disk still held dropped the guard at once.** 127.64-129.04 went 1 -> 4 -> 3 -> 2,
  then at 129.60 it showed 4 bars, 0.56 s after you chose 2.
* **When the queue drained, every old step came back in turn.** 366.95-369.36: 12 changes in 2.4 s, from writes asked
  for 182-218 s earlier.

In all, 100 `HUD_DISTANCE` changes went out. 47 were the one step after each of your 47 short presses, 5 came from
your taps on the comma 4's page (427-440 s), and 48 had neither. 37 % of the frames after your first press (269 s)
showed something other than what your last press chose. Nothing else wrote the bars: the radar's own ACC_HUD never
reached the dash, and every press made exactly one step. Your experimental-mode holds waited in the same queue: the
alert showed at 178.66 and 181.82 s, but the mode changed only at 368.95 s.

### How it works

`distance_bars.py` and `params_writer.py` (`FORK(CLOSE-FOLLOW)`).

* **A press now writes through selfdrived's ParamsWriter** (push12's, which has its own thread). It makes one write
  per key with the newest value, not one per press, and logs a slow write under `selfdrived_params`.
* **The 0.1 s read keeps the press's own value for exactly as long as that write is in flight**
  (`ParamsWriter.in_flight()`). The read asks the writer before it reads the disk, so a write that lands in between is
  read back. There is no count and no guessing.
* **A setting applies on the next read** (the comma 4's page, sunnylink, a backup restore), once none of the press's
  own writes of that key is in flight.
* **A setting always leaves the 1-bar mode** (the review): the read that sees a personality no press wrote clears
  `CloseFollowOneBar` itself, through the writer (below).
* **Every other car** keeps upstream's write and read.

Left as they are:

* **A pick that lands while a press's write of the personality is still on its way** is overwritten when that write
  lands. The last write to land wins, on disk and on the dash, as everywhere in openpilot. With a healthy `/data` that
  window is milliseconds. In a stall like route 157's, a page tap made just after a press can be lost; the page then
  shows your tap while the dash shows the press. (If that tap found 1 bar already on disk, it still leaves 1 bar: the
  dash shows the press's personality without close follow.)
* **Page taps that come back to where they started inside one read** (0.1 s) are not seen as a pick. In a stall the
  page's own writes wait too and can land in a burst, so three quick taps from aggressive back to aggressive just after
  a 2 -> 1 press would leave 1 bar on.
* **The experimental-mode hold** still writes with upstream's non-blocking put. In a stall its alert shows, but the mode
  changes only when `/data` catches up.
* **The stall itself:** `/data` at 10 % free (the deleter removed one segment of route 131 every minute of that drive).
  With this fix neither the bars nor close follow depend on it, and since push12 neither does the communication alert.

### The proof

* **Tests.** `test_distance_bars.py` has 30 in `040f3e244` (35 with the review's, below). push14's `test_a_read_before_the_write_lands`, which pinned the 2 s guard,
  is replaced by `TestASlowDisk` (7). Its `SlowDisk` holds both of selfdrived's write paths (its Params handle's
  non-blocking queue, and the real ParamsWriter's thread) while reads go on. The cases:
  * 1 bar holding while its write waits;
  * three presses back to the stale value;
  * the backlog draining read by read without a flicker (at most 3 writes for 8 presses);
  * a write landing during a read;
  * a setting applying once nothing of the press's is in flight (a page pick, and sunnylink at 1 bar);
  * every other car keeping upstream's write and read;
  * **route 157 itself**: your 51 presses as carState logged them, its two stalls and your five page picks.

  Every press goes through a real ParamsWriter. `test_params_writer.py` has 17 (2 new): `in_flight()` from the request
  to the end of the write, through a newer request, a stall and a failed write.
* **Against push14.** The same tests run on `67c9ebae2`'s `distance_bars.py` and `selfdrived.py` (loaded from git, with
  the writer argument ignored). 4 of the 7 slow-disk cases fail, as on the car:
  * 1 bar shows 2 bars at 2.25 s, and 1 bar again at 4.6 s;
  * the three presses show 4 bars when relaxed lands;
  * the drain flickers;
  * route 157 shows 47 changes with no press, against the fix's 5 (the page picks).

  The 3 that pass on both pin a setting, the read order and every other car. A mutant that reads the disk before it
  asks the writer fails the landing-during-a-read test.
* **Route 157 through selfdrived's code, frame by frame.** Every logged carState goes into `CruiseHelper` and
  `distance_button()`, with a read every 0.107 s. `/data` is held to the fit's landing times for selfdrived's own
  writes, and the page picks land as fitted.
  * The fix: 47 steps, each on its press, plus the 5 picks, and nothing else.
  * `67c9ebae2`: 49 changes with no press, at the drive's own moments (111.6, 114.08 and 129.59 s, and the 367-369 s
    burst).
* **Process replay**: openpilot's harness, plannerd + controlsd + card in closed loop over all 14 segments, with the
  route's own params and `SpeedLimitMode` 0.

  | selfdrived output fed in | `HUD_DISTANCE` changes | after a press | after a page pick | after neither |
  |---|---|---|---|---|
  | the route's own (push14) | 100 | 47 | 5 | 48 |
  | the fixed selfdrived's | **52** | 47 | 5 | **0** |

  Fed the route's own output, the replay sends what the car sent, at the same moments to within 0.1 s. With the fix,
  the only values held under 0.3 s fall between your presses that came 0.1-0.2 s apart (148.79 / 149.00 / 149.18 and
  274.67 / 274.85). Close follow (`customReserved10.oneBar`) changes 26 times, each within 0.06 s of a press or a pick,
  against 42 on the car.

### The review: a pick during a stall

The review of `040f3e244` found one case it did not cover, low severity and not new in push15 (push14 ends in the same
place). The comma 4 page and sunnylink clear `CloseFollowOneBar` only when the **disk** has it set. In a stall, right
after a 2 -> 1 press, the disk still says False while the press's True waits in selfdrived's writer:

* **The page:** tapped standard, relaxed, aggressive, it cleared nothing, and `040f3e244` kept the press's True through
  the picks. The dash went 3, 4 and then **1 bar, close follow live, while the page showed aggressive**. When the True
  landed the disk held (aggressive, True).
* **sunnylink:** a standard pick left (standard, True) on disk, so an aggressive picked there later was 1 bar.

The fix (`distance_bars.py`, `toggles.py`):

* **selfdrived leaves the 1-bar mode itself.** The read that sees a personality no press wrote (not the one the last
  read or press left) with the mode set writes `CloseFollowOneBar` False through its writer. That is the newest write
  of the key, so it replaces the press's True still queued there, or lands after a True already being written. A
  press records what it chose, so its own write landing is never taken for a pick. This also covers a writer with no
  clear of its own (the comma 3X's settings page).
* **The page's clear goes on the toggle's own Params handle.** Params queues per handle (one queue and one thread
  each); the clear was on `ui_state.params` and the personality on the toggle's handle, so in a stall either could land
  first. Now the clear is queued ahead of the personality on one handle and lands first. Both stay non-blocking, so the
  UI never waits on `/data`.

Proof:

* **Tests** (`test_distance_bars.py` 35, 5 new; 4 fail on `040f3e244` for the reason above):
  * the page's three taps during the wait: 3, 4, 2 bars, and (aggressive, False) once both writes land (`040f3e244`:
    3, 4, 1);
  * sunnylink during the wait, with the True still queued behind another write: 3 bars, and the True never reaches the
    disk (`040f3e244`: (standard, True));
  * a personality written with no clear at all (healthy disk): 3 bars, the flag cleared once, aggressive afterwards 2
    bars (`040f3e244`: the flag left set);
  * the page's clear and its personality on one handle, clear first, both non-blocking (parsed; the page is never
    imported);
  * two presses landing before the next read: 1 bar, no clear (passes on both; it guards the press's record).
* **Mutants:** 7 deliberate breakages of the fix (no record on a press, none on a read, no clear, the clear not held
  while in flight, a clear without the mode set, the clear on selfdrived's own handle, the page's clear back on
  `ui_state.params`); the tests catch all 7.
* **The reviewer's replay of route 157** (real `distance_button()` / `read_personality()`, a real gated ParamsWriter;
  healthy, hardwared's stall windows, frozen to the end, 6 random): 0 changes with no cause and the disk matching
  selfdrived in every model, as for `040f3e244`. The reviewer's own scenario now gives 3, 4, 2 bars and (aggressive,
  False), and sunnylink's (standard, False).
* **A randomized stress** of the same harness: 100 runs of presses, page picks 0.25-1.2 s after them and random stalls.
  With the fix no read ever put 1 bar on the dash, every short press was one step and the disk matched selfdrived in
  all 100. The one change not equal to its pick's bars (1 run) was the case left above: a pick of the personality lost
  to the press's write, which still left 1 bar (2 bars). A read put 1 bar on the dash in 8 of the 100 runs with
  `040f3e244`'s `DistanceBars` (this finding) and in 56 with push14's.

### Gates

On `~/sp-long`, branch `cfbars2`:

* `scons -j6`: done.
* The full suite (`tools/test_runner.py -j 6`): **3356 passed**, 45 skipped, 1 xfailed. That is push14's 3348, plus the
  7 slow-disk tests and 2 writer tests, less the 1 replaced test.
* ruff: clean.
* ty: 4 diagnostics, the same files as push12's 4.
* codespell: no new hits in the 7 changed files.
* No CRLF, no mode change.
* `compile_settings_ui.py --check`: matches (no settings change).
* Params: 325 keys, no duplicates (no new key).

With the review (5 files changed on `040f3e244`): `scons -j6` done; the full suite **3361 passed** (the 5 new tests),
45 skipped, 1 xfailed; ruff clean; ty the same 4 as push12; codespell no new hits; no CRLF, no mode change; the
settings check matches; 325 keys, no new key.

### The CI failure on push15: a test that changed a shared alert (tests only)

GitHub's unit tests failed one test on push15 that passed on push14:
`test_car_stock_alert.TestBusOff.test_mads_paused_while_moving_is_disengaged_and_told_why`, with `(1, [5, 6])` - a
`warningImmediate`, then a `prompt`. Nothing that runs in the car changes, and push15's own code was not involved: the
test builds no selfdrived, no `ParamsWriter` and no `DistanceBars`, and push14 fails it the same way.

* **The cause** is upstream's `test_alertmanager.test_duration`. It picks 99 random alerts from `EVENTS` and sets each
  one's `duration` - on the alert in the table itself, one object that every later test in the same process shares.
  About 1 run in 30 it leaves controlsMismatch's "TAKE CONTROL IMMEDIATELY" at 1-9 frames instead of 400.
  `tools/test_runner.py` runs the suite in batches, and a worker takes whichever batch is next. In all 4 local full runs
  at `-j4` the batch with `test_car_stock_alert` ran right after `test_alertmanager`'s, in the same worker: that batch
  is slow (`test_car_interfaces`, about 130 s), and the other workers have taken the batches in between by then. One of
  the runs on push15 left the alert at 75 frames, long enough to pass. So roughly 1 CI run in 30 could fail this way,
  on push14 as on push15.
* **Why that test.** With the param read one frame late, upstream's controlsMismatch disengages MADS, and
  `late_alerts()` puts our "Car Bus Error: Car Is Stock" over it 10 frames later - but only while upstream's alert is
  still up. At 1-9 frames it has gone by then, so ours never shows and the bus-off announcement's chime plays after the
  disengagement. Shortened one at a time to 5 frames, no other alert in `EVENTS` breaks any `TestBusOff` test; with all
  of them shortened at once to 1-9 frames the other two disengagement tests fail too, and at 20 frames or more nothing
  in the fork's alert, MADS or state-machine tests does.
* **The numbers** (6 runs at a time beside 6 busy loops). The test alone 0/200, its file 0/200, its file through
  `tools/test_runner.py -j6` 0/100, both selfdrived test folders through the runner 0/300 - on push14 and on push15
  alike. `test_alertmanager` then `test_car_stock_alert` in one process, as a CI worker runs them: push14 13/400,
  push15 19/400, each failure that same `(1, [5, 6])`. A shortened alert alone reproduces it: 1-9 frames fail, 10 and
  over pass.

The fix, in two test files:

* `test_alertmanager.py` (upstream's, `FORK(UPSTREAM-FIX)`): `test_duration` sets the duration on a copy. The new
  `test_duration_leaves_events_alone` checks that every alert in `EVENTS` keeps every attribute; without the copy it
  fails.
* `test_car_stock_alert.py`: every scenario runs on copies of `EVENTS` and `EVENTS_SP` taken when the file is imported
  (`pin_events()`), before any test has run. Other upstream tests still leave the shared tables changed
  (`test_state_machine` replaces canError, `test_mads_state_machine` replaces lkasEnable). The new
  `TestTablesArePinned` reproduces the CI failure on the table that worker had, and passes through the pin. It fails if
  the pin is removed, does nothing, or shares the alerts instead of copying them.

After the fix: 0/400 with both files fixed, 0/400 with push15's unfixed `test_alertmanager` beside the fixed
`test_car_stock_alert`, and 0/200, 0/200, 0/100 and 0/50 for the test, its file, the runner and the folders.
Gates: the full suite (`tools/test_runner.py`) **3363 passed** (push15's 3361 and the 2 new tests), 45 skipped,
1 xfailed, at `-j4` (CI's runner) and at `-j6`; both selfdrived test folders with the close-follow and distance-bar
tests 272 passed; ruff clean; codespell no new hits; no CRLF, no mode change.

### What to check on the first drive

* Press through 4 -> 3 -> 2 -> 1 a few times, waiting between presses. The dash should hold each step, and the comma
  4's alert should match it every time.
* In the qlogs, a `params writer slow write` line with writer `selfdrived_params` and key `LongitudinalPersonality` or
  `CloseFollowOneBar` means `/data` is still stalling. The dash should hold anyway, but free some space on the device.
* Picking a personality on the comma 4's page should change the dash within a second, unless you pressed the button
  just before it during a stall (above).

## 2026-10-26 — push14: four dash bars - 4, 3, 2, and 1 bar for close follow (board `883a3cd1` unchanged)

Your request: "OP actually has 3 modes but my car has 4 supported on the dash so we could map 4 3 2 to driving modes
then 1 bar to the new setting". **Branch `cfbars`, two commits on release13 (`faa063298`, push13 as pushed): push14
itself and its review's fixes (below, "The review"); opendbc unchanged (`469d12c7`), panda and both boards unchanged.
Not driven yet; not pushed.**

### What you will notice

* **The dash's distance bars have four steps now: 4 bars relaxed, 3 standard, 2 aggressive, and 1 bar - aggressive with
  close follow.** Each press of the steering wheel's distance button steps one closer and then wraps: 4 -> 3 -> 2 -> 1
  -> 4, the order the car's own radar uses. Before, openpilot showed 3 / 2 / 1 bars for relaxed / standard / aggressive
  and never 4.
* **You keep your personality.** You drive on aggressive, which now shows **2 bars**. Your first press takes you to **1
  bar**: close follow, and the comma 4 says "Driving Personality: Close Follow". The press after that goes to 4 bars
  (relaxed).
* **Close follow only acts at 1 bar.** At 4, 3 and 2 bars it runs in shadow - it logs what it would have done and changes
  nothing: the plan and every CAN frame are as with close follow switched off. The two-car mark shows only at 1 bar,
  while it actually has openpilot following closer.
* **The Close Follow switch is now the master** (comma 4 Settings > Toggles, renamed 'close follow at 1 bar'; sunnylink
  Vehicle > Honda 'Close Follow'). Off, the button steps 4 -> 3 -> 2 -> 4 like stock and close follow never goes live.
  If you are at 1 bar and switch it off, the dash shows 2 bars, and your next press goes to 4. Switched back on with 1
  bar remembered, the dash shows 1 bar and close follow is live together, within a second. It still defaults on.
* **Holding the button** still switches experimental mode, as before. The release that ends a hold changes nothing.
* **The car remembers your step** for the next drive, like the personality. **Only the button takes you to 1 bar.**
  Picking another personality - on the comma 4's settings page or in sunnylink (Cruise > Driving Personality) - leaves
  the 1-bar mode, and so does restoring a sunnylink backup with another personality; picking the one you already have
  changes nothing. No backup carries the 1-bar mode and sunnylink cannot set it, so neither can turn close follow live.

### The bar values, from your own drives

The cluster reads the bars from ACC_HUD (`0x30C`) byte 5 bits 7:6, `HUD_DISTANCE`: 1, 2 and 3 are that many bars and 0
is four. The radar's own ACC_HUD on bus 2, in 203 routes in `S:\OP\sunny_logs` and `S:\OP\comma_logs`, shows it:

* **The order.** In 25 of your drives the radar's `HUD_DISTANCE` changed 91 times, every time down one and round:
  3 -> 2 (22), 2 -> 1 (25), 1 -> 0 (22), 0 -> 3 (22) - never any other step. One press is one step.
* **Which end is which** (as the review re-measured it - see "The review" below for why the first table was dropped).
  Only 9 of your drives are truly stock - no openpilot ACC_HUD on the bus, so the radar's own reached the dash and its
  gas and brake the car (routes 0d, 0e, 44, 45, 48, 61, 81, 82, 88):

  | evidence | `HUD_DISTANCE` 1 | 2 | 0 | 3 |
  |---|---|---|---|---|
  | route 81, the stock ACC driving, steady behind a car (radar lead within 0.5 m/s, 1 s at one setting): time gap, median | **1.22 s** (6,731 samples) | **1.60 s** (8,041) | - | - |
  | steady behind a car at 1.3-2.1 s with the radar's `ACC_ON`, all routes: the share of frames the radar's own speed request (`PCM_SPEED`) brakes - it computes it while openpilot drives too, where it never reaches the car | 5 % (4,427) | 7 % (8,481) | **60 %** (5,832; 6 of its 7 routes over 30 %) | 2 % (245) |

  So 1 is closer than 2, and at 0 the radar wants more than 2.1 s - it is the longest. With one step closer per press
  that leaves 1, 2 and 3 as that many bars and 0 as four, as upstream's `hondacan` says ("wraps to 0 at 4 bars"; the
  CAN packer masks 4 to 0). Wherever no openpilot ACC_HUD was on the bus (none within 1 s: those 9 drives, and 2 frames
  of route 0a) the radar put all four values on the dash with its ACC on - 0: 129 frames, 1: 24,209, 2: 19,627, 3: 573
  - so the dash shows every one of them; openpilot sends 1 today for aggressive.
* **What openpilot now sends**: 0 / 3 / 2 / 1 for 4 / 3 / 2 / 1 bars - the radar's own values for the same bars
  (`test_distance_bars.py`, through the real Honda CarController).

### How it works

`distance_bars.py` (`FORK(CLOSE-FOLLOW)`). selfdrived keeps the step: `LongitudinalPersonality` as before and a new
`CloseFollowOneBar` (BOOL, PERSISTENT, default off), both written only by a press (`SelfdriveD.distance_button()`, only
what changes) or a setting - never from a loop. Only a press sets `CloseFollowOneBar`; a personality picked in a setting
clears it (the comma 4's picker; sunnylink's app and a backup restore through `personality_picked()`), and it is neither
backed up nor writable from sunnylink. The mode in effect (the switch on, `CloseFollowOneBar`,
aggressive, this car with openpilot longitudinal outside stock ACC mode) goes out every frame as
`selfdriveStateSP.closeFollowOneBar`: controlsd turns it into the dash's bars, and plannerd's close follow is live only
while it is set and its own read of the switch is on - read every plan and applied on that frame (into 1 bar: from
nothing, the 1 s hold and the ramp; out: at once), the switch re-read on the plan the mode comes on. `customReserved10.oneBar` and `bar=` in its `closefollow` lines log
it. Also closed on this car: the stock race your route 14c shows at t=365.0-365.15 - a press, then aggressive, standard,
aggressive in 0.15 s - because selfdrived re-reads the personality every 0.1 s and the press's write is not blocking;
the read and the press now take a lock, and a read never undoes a press whose write has not landed. Not changed: the
stand-down (`MAIN_ON=0`), stock ACC mode (the radar owns the dash there and hears your buttons), close follow's own
limits, and every other car (upstream's three steps and bars, bit for bit).

### The proof

* **Tests** (new): `test_distance_bars.py`, 18 - the four steps and the wrap, the switch off (three steps; a remembered
  1 bar steps to 4 and is cleared), what a press writes (only what changes; the params thread's reads, nothing),
  persistence across drives, the first press after the update (2 bars -> 1), the long press unchanged, every other car,
  openpilot longitudinal off and stock ACC mode upstream's, the lock and a read before the write lands - all through
  selfdrived's own `distance_button()` / `read_personality()` and sunnypilot's `CruiseHelper`; on the wire the four
  `HUD_DISTANCE` values with every other frame (the SCM_BUTTONS stand-down among them) the same in all four modes, no
  ACC_HUD in stock ACC mode whatever the bars, and a Nidec Civic still personality + 1.
  `test_close_follow.py::TestFourDashBars`, 5 - shadow at 4, 3 and 2 bars bit for bit (every planner output and published
  plan against the planner without close follow), live at 1 bar only with the switch, the 1-bar mode applying on the
  frame both ways, a route from before push14 shadow. Five release13 tests that asserted `live` on a planner that had not
  planned yet now assert it after its first plan (shadow until the first plan reads the 1-bar mode); the settings test
  also pins the 1-bar texts, and the lead brake's merge guard runs at 1 bar.
* **Process replay** (openpilot's harness, plannerd + controlsd + card in closed loop, the route's own params; the logged
  personality set to aggressive throughout - you in 2-bar mode; route 14c itself is standard until t=365 s). The base is
  `faa063298` (push13 as pushed) in its own worktree:

  | route, run | messages compared | what differs |
  |---|---|---|
  | **0000014c, all 47 segments**, `SpeedLimitMode` 0 on both: `faa063298` close follow **off** vs cfbars **2 bars** (the switch on) | 279,767 carState, 279,461 carControl, 55,913 plans, 278,558 sendcan | **only ACC_HUD**: 27,859 frames - every one - in `HUD_DISTANCE` (1 -> 2) and its checksum nibble; `hudControl.leadDistanceBars` 1 -> 2; close follow's log `switchOn`. The plan, controlsState, carOutput and every other frame - brake `0x1FA`, gas `0x200`, steering `0xE4`, `0x500`, the SCM_BUTTONS stand-down - identical |
  | 0000014c as logged (`SpeedLimitMode` 3, Speed Limit Assist on) | segments 0-11 | not repeatable on either tree: the assist's confirm timers run on `time.monotonic()`, so where it moves the set speed the result depends on how fast the replay ran - `faa063298` against itself differs in 6,818 plans and 2,890 sendcan messages (the set speed, then the plan, gas and brake), while one cfbars 2-bar run against `faa063298`'s second run differs only in the bars. Hence `SpeedLimitMode` 0 for the full-route proof |
  | **00000014 segments 18-20** (close follow's busiest stretch in release13's 20-route replay; here its gap in 1,529 of 3,600 plans and raising the plan in 619), `SpeedLimitMode` 0: `faa063298` off vs cfbars 2 bars | 18,002 carControl, 3,600 plans, 17,975 sendcan | only ACC_HUD's `HUD_DISTANCE` (1,798 frames): at 2 bars it is shadow even where it would act |
  | 00000014 18-20: `faa063298` close follow **on** (live, as release13 runs it on aggressive) vs cfbars **1 bar** | the same | sendcan **identical** (`HUD_DISTANCE` 1 on both), the plan identical, tightening in 664 plans on both; one carControl at the replay's first frame (before the first selfdriveStateSP arrives: 2 bars) |
  | 00000014 18-20: cfbars 2 bars vs 1 bar | the same | the plan in 2,660 plans, gas (`0x200`) in 5,368 frames, brake (`0x1FA`) in 1,073, ACC_HUD 1,798: close follow live at 1 bar only |

  On 14c close follow never had a chance (19,676 of the 19,900 plans it was wanted, it was above its hand-back speed),
  so its 1-bar run planned what 2 bars did.

### The review (2026-10-26, the second commit)

Two reviews - the dash encoding from the raw logs, and the button and mode logic on the real selfdrived and in closed
loop - found nothing that changes what is sent at 4, 3, 2 or 1 bar. Each finding was reproduced, has a test that failed
before its fix, and is fixed:

* **The "which end is which" table was measured while openpilot drove.** Its value-0 row (4,032 samples, 1.86 s) came
  only from routes 08, 0a, 6c and 6d, where openpilot sent its own ACC_HUD on bus 0 (route 0a: 10,148 openpilot frames
  against the radar's 10,211), so the radar's ACC_HUD never reached the dash and its gas and brake never reached the car.
  Route 0a gave 72 % of the row: openpilot engaged 99.9 % of the time on standard, sending `HUD_DISTANCE` 2 - openpilot's
  standard gap, not the radar's four bars. The value-1 row mixed in such routes too, and the "58,754 frames" counted them.
  Re-measured on the stock drives only (above): the conclusion holds, so nothing on the wire changes. Any later gap
  measurement must leave out the times openpilot's own `0x30C` (src 128) is on the bus.
* **A personality picked in sunnylink did not leave the 1-bar mode.** At 1 bar, standard picked in sunnylink showed 3
  bars but left `CloseFollowOneBar` set, and aggressive picked there later was 1 bar again, close follow live, with no
  press - the comma 4's page already cleared it. Now sunnylink's save path (`save_param_from_base64_encoded_string()`,
  which the app's saveParams and a backup restore both use) clears it on a change of the personality, before the
  personality lands (`personality_picked()`); the same personality picked again changes nothing. And so that only the
  button ever enters the mode, `CloseFollowOneBar` is no longer backed up (as `HondaElesysStockAcc` and
  `LeadBrakeAssistMode`: a restore must never turn something live) and sunnylink cannot write it (`BLOCKED_PARAMS`).
* **Switched back on at a remembered 1 bar, the dash showed 1 bar up to 3 s before close follow went live.** selfdrived
  reads the switch every 0.1 s and sets the mode; plannerd re-read it only every 3 s. plannerd now also re-reads it on
  the plan the 1-bar mode comes on (a read, never a write), so the dash and close follow change together; switched off,
  both already went at once.

New tests: `test_distance_bars.py::TestASettingLeavesTheOneBarMode` (6: a sunnylink pick leaves the 1-bar mode and
aggressive picked there afterwards is 2 bars; the same personality again changes nothing; the flag is cleared before the
personality lands; a backup restore never enters it; sunnylink cannot write it; every other car writes nothing) and
`test_close_follow.py::TestFourDashBars::test_the_master_switched_on_at_a_remembered_1_bar` (live on the plan the 1-bar
mode comes on; never on the mode alone with the switch off), and the settings test checks the new details text. Five
of the seven failed on the first commit; the other two pin what must not change. Route 14 segments 18-20, replayed
again on the fixed tree (plannerd + controlsd + card, as above): at 1 bar and at 2 bars every service byte for byte the
first commit's runs, and 1 bar still `faa063298` close follow on in sendcan.

### Gates

| gate | result |
|---|---|
| `scons -j6` | exit 0 (both commits) |
| full suite (`tools/test_runner.py -j 6`, this tree on `PYTHONPATH`) | with the review's fixes **3,348 passed**, 45 skipped, 1 xfailed (+7 new). The first commit: 3,341 passed (release13: 3,318; +23 new), and after its ty and codespell fixes `test_distance_bars.py`, `test_close_follow.py` and `test_lead_brake_close_follow.py` again, 111 passed |
| ruff | clean |
| ty | push12's 4 diagnostics, in the same files |
| codespell | no new hits in the 17 changed files, nor in the review's 12 |
| `compile_settings_ui.py --check` | matches |
| modes / CRLF | no mode change (the three new files 644; `sunnylinkd.py` stays 755) / none |
| params | 323 keys, no duplicate (`CloseFollowOneBar` +1; PERSISTENT only since the review) |

### What to check on the first drive

* At the start the dash shows **2 bars** (aggressive). One press: **1 bar**, "Driving Personality: Close Follow", and a
  `closefollow switch` line with `mode=2 bar=True`; in a slow queue behind a car the two-car mark and `customReserved10`
  with `oneBar`, `live`. One more press: **4 bars**, then 3, then 2.
* At 2 bars in the same queue: no mark, `live` false, `oneBar` false - the shadow log only.
* Hold the button: experimental mode toggles and the bars do not move.
* Parked with the car on, at 1 bar: pick standard in sunnylink (3 bars), then aggressive there - **2 bars**, not 1; one press is 1 bar.

## 2026-10-24 — push13: close follow live, braking to 320, the lane-change floor; brake-sooner and bend ease in shadow; radar dots and camera alerts (board `883a3cd1` unchanged)

One update, as you asked ("keep it all in main"). Built on push12 (`7711de756`): push13's five features (close follow,
the bend ease, the lane-change floor, radar dots, the camera alerts), then three branches merged on top - the lead brake
assist (`leadbrake` `2946492cd`), the radar's track-slot fixes (`radartidy` `a90ec9f85`, opendbc `149a024e`) and the
320-count brake (`brake320` `b3215c1be`, opendbc `df00ddad`) - then close follow switched to live, and the push13
review's four small fixes, then the release13 review's fixes, then its verification's (round 2), then round 2's
verification (round 3). **sunnypilot `release13` (the code at `654edf325` - round 3; round 2's was `62c14aaa0`, the
review's `683ecc077` - and this entry the commit after it), opendbc `release13` at `469d12c7`. The EPS board (`883a3cd1`) and the bundled board
images do not change. The panda firmware does (brake320): the comma flashes the panda by itself on the first start. Not
driven yet; not pushed.**

**Push order: opendbc first.** opendbc `release13` fast-forwards `SoRadGaming/opendbc` `sp-master` (it is a descendant
of `b44473bf`, push12's); then sunnypilot `release13` to `master`; then start the mirror
(`gh workflow run mirror-sunnypilot.yaml -R SoRadGaming/openpilot`) and check `sunnypilot` moved.

### What you will notice

* **Close follow in queues - live, on by default.** In slow traffic, behind a car the radar tracks, openpilot now
  follows closer so cars can't cut in: **about 1 m closer than your personality's own gap at most - the gap the radar
  measures, not only the one openpilot aims for - with one exception: a car braking hard just after you pull away from
  a stop (below: up to about 2 m)** - about 1 s behind at 15 km/h on aggressive (push12 held 1.25 s; on standard and
  relaxed it is their own longer gap less up to 0.85 m), from about 7 km/h,
  and the gap grows back to your personality's by **17 km/h (aggressive), 19 (standard) or 22 (relaxed)** - sooner when
  the traffic ahead speeds up; above that nothing changes. **Stopping, standing and pulling away it keeps your
  personality's gap** (it stops where push12 stops, within about 0.1 m), and while the traffic ahead is speeding up it
  lets the gap open again. It also nudges the model's own (longer) experimental-mode gap closer, never closer than its
  own limit. It works by itself whenever openpilot drives the speed, and **steps out at once** for a car ahead braking
  (and stays out 3 s after a hard brake), a time to collision under 3 s, a downhill steeper than 3 %, any collision
  warning, a car cutting in, or your gas or brake. **While it actually has openpilot following closer than it otherwise
  would, you see a small mark of two cars, one close behind the other, at the bottom of the comma 4's right strip**; it
  goes the moment close follow steps out or you disengage, and never shows at a stop (the planned stop and the curve
  stay at the top; the confidence ball covers the mark when it comes down that far). **To switch it off:** comma 4
  **Settings > Toggles, "close follow"**, or sunnylink **Vehicle > Honda, "Close Follow"** - it takes effect within 3 s,
  also while driving; off, it only works out and logs what it would do. The mark has its own setting (sunnylink Visuals >
  HUD, "Close Follow Mark").
  *The safety limit:* its gap was sized (the skeptic's set) so that a car braking at -4 m/s² from steady following still
  leaves 2 m with a weak brake (-1.8 m/s² after 0.36 s - the old 255-count ceiling's weak end). In this update's
  closed-loop sim with the real controllers and brake: **2.21 m at the closest** (2.04 m after a VSA fallback to 255).
  *What the release13 review found, and what changed:* that sizing was for steady following. **A queue that speeds up
  from a crawl and then brakes hard** broke it: the gap closed at the crawl did not reopen while the queue pulled away,
  and close follow kept its closer gap in while the car was still accelerating - in the reviewer's sim (648 runs) it
  touched in 65 runs where push12 stopped short, 11 of them with the closer gap still in, at up to 7.7 km/h. The review
  read the closer gap at the speed the queue is heading for, capped it at 1 m under your personality's gap, and made the
  hand-back reset it.
  *What its verification found, and what changed (round 2):* the review's 1 m was the gap close follow **aimed** for,
  not the gap the car really kept. An independent sim of its own (the whole planner, radard's filter, LongControl and the
  car's controller and brake, 9,960 runs in 14 kinds of traffic, each against push12) found that **a queue pulling away
  gently** (0.6-0.8 m/s², the most common kind) kept the closer gap in at full strength while the car sped up - up to
  1.4 m less room when the car ahead then braked hard, touches at up to 5.1 km/h where push12 had kept up to 0.8 m - and
  that in **stop-and-go** the 1 m stacked up wave after wave: up to 2.7 m less room, and stops up to 2.5 m closer than
  push12. So now: close follow reads the gap the radar measures and **adds nothing once that gap is 0.9 m short of your
  personality's own** (about 1 m short of the gap push12 really keeps); **it lets go while the car ahead is speeding up**
  (over 0.3 m/s² for half a second); **under about 7 km/h it is out**; and a car cutting in close to the old one counts as
  a new car. The same 9,960 runs: **43 touches where push12 stopped short (was 92), none with the closer gap in (was 1),
  all where push12 itself stopped within 0.63 m (was 0.89), at up to 4.4 km/h (was 5.1; median 2.3)** - 30 of them the
  accelerate-then-slam case, mostly with the weak design brake or after a VSA fallback; where both stop short, **at most
  0.97 m less room when the car ahead brakes** (was 2.9), **at most 0.74 m at the closest point** (was 2.7) but for one
  case below; where both touch, at most 3.9 km/h harder (was 4.3); **stops at most 0.13 m closer than push12** (was
  2.5). Before the car ahead brakes, the gap is at most 1.03 m short of push12's at the same moment (p95 0.84; the 3 cm
  over 1 m are 14 runs on standard at 10 km/h while push12's own gap swung 0.26 m past its target).
  *And round 2's verification (round 3):* that 1.03 m - and 1.05-1.15 m in a second, independent sim, in slow
  pull-aways, a slow accordion, cut-ins and personality changes - was still over the 1 m you were told. Close follow
  now aims for at most 0.85 m closer and adds nothing once the radar gap is 0.8 m short of your personality's. Both sims
  again: **before the car ahead brakes, the gap is at most 0.91 m (the first sim, 9,960 runs) and 0.95 m (the second,
  7,996 runs in 17 kinds of traffic) shorter than push12's at the same moment** - in the second at most 0.95 m at any
  moment, but for the stop-launch-brake case below; **41 and 25 touches where push12 stopped short (43 and 27 before),
  all where push12 itself kept 0.63 / 0.41 m or less, at up to 3.9 / 4.4 km/h (median 1.8), none with the closer gap
  in**; at most 0.87 m less room when the car ahead brakes; at the closest point at most 0.63 / 0.86 m but for that
  case; stops at most 0.12 m closer than push12.
  *What it still costs:* a closer gap is less room - up to about 0.9 m when a car ahead brakes hard - and where push12
  itself only just stops (within about 0.6 m) that can be a touch at a few km/h (up to 3.9 / 4.4 in the two sims). Two cases from the review's
  sims stay: a gas push from the closer gap just before the car ahead brakes (12 km/h, a car at -4 one second after you
  lift: a 2.8 km/h touch where push12 kept 0.76 m - the review's sim, not re-run), and the stacked case - the weakest
  brake AND a VSA fallback to 255 AND a car braking at -6, at 18-20 km/h on standard or relaxed - now 1.0 / 1.2 km/h
  where push12 kept 0.35 / 0.51 m (was 1.0 / 2.3; round 3 one touch, 1.0 km/h where push12 kept 0.35 m; the other now stops 0.04 m short). **And one case that is not a meter: a hard brake just after pulling
  away from a stop.** A car that comes to rest a moment sooner also sets off a moment sooner. If close follow had you a
  little closer when the car ahead began to slow for the stop (at most about 0.4 m), you can stop a few tenths of a
  second sooner and so pull away a few tenths sooner; a hard brake 3-5 s into that launch then finds you up to **1.4 m
  closer than push12 in the first sim and 1.8 m in the second** (1,296 such runs in each: 3 / 2 touches at up to
  2.4 / 4.4 km/h where push12 kept up to 0.63 / 0.11 m; p95 0.69 / 0.54 m). That is push12's own launch, not close
  follow's - close follow is out by then: push12 against itself, moved 0.2 / 0.4 m closer as the car ahead begins to
  slow, comes up to 1.4 / 2.6 m closer at that point in the first sim and 0.9 / 1.8 m in the second. Round 3's lower
  limits barely change it (it was 2.1 / 1.8 m): the closeness left as the car ahead begins to slow is what the car had
  not yet given back, not the limit's. Holding 1 m there too means close follow almost gone below 15 km/h (tried: at
  most 0.25 m closer below 12 km/h, the full 0.85 m from 15 km/h - 0.6 m at the closest point in that case, but 73 %
  fewer frames raising the plan across the second sim's families, 10 s raising the plan instead of 27 on your 20 routes). **This is your call:
  keep it on with this promise ("about 1 m closer at most, up to about 2 m if a car brakes hard just after you pull
  away from a stop"), ask for the strict version, or switch close follow off (Toggles) - off is push12's plan
  exactly.** Details below.
  *On your routes* (the real planner with close follow live beside push12's, on 20 routes, 290 engaged minutes):
  behind a car under 22 km/h for 52 minutes (35 of them standing), **it raised the plan by 0.02 m/s² or more for
  27 s, 26 of them on route 14, a long slow queue** (31 s in round 2, 66 s on the review's code) - a
  0.56 m shorter target gap at the median (most 0.85 m) at 9-17 km/h - and the mark showed 27 s in 6 showings (30 s in 8 in round 2);
  **never while a car ahead was braking, never during any of the 76 collision-warning frames**. Plainly: it helps a
  little in long, steady queues at 9-17 km/h; at a crawl, in stop-and-go and while traffic pulls away it does nothing.
* **Harder braking when it has to: 320 counts (brake320).** openpilot's brake request used to stop at 255 counts (about
  -2.45 m/s² on the level); the car's own radar asks for up to 320 when it brakes for you, and now openpilot may too
  (about -2.95 m/s², roughly 20 % more, 7-22 m shorter stops from 60-100 km/h). Only a request harder than about -2.45
  earns it - ordinary braking and every stop are exactly as before - and only on this car with openpilot driving the
  speed. A VSA fault of any kind (the 32-11 valve, any brake or ABS warning) takes it back to 255 for the drive. When
  the car's radar warns of a collision while openpilot brakes above 255, openpilot's brake message carries the radar's
  warning and chime, so you still get them. In your logs a request that hard comes about 7 times an engaged hour, a
  second or two each (hard slow-downs, often downhill), and there it now brakes a little harder; the one moment where it
  would have changed the outcome is route 143, the stopped car at night. The panda's safety check changed with it
  (safety param 164), which is why the panda flashes.
* **No lane change starts below 52 km/h** (live, from push13). 52 km/h is where the board starts steering (it lets go
  under 51), so below it a lane change was the model asking for steering the car does not give. Below 52 the blinker
  arms nothing: no "steer to change lanes" prompt, and a nudge does nothing. A change already waiting is kept down to 51
  so a small dip does not cancel it, but it only starts at 52 or above; a change already running finishes. A blinker
  switched on below 52 and held past it gives no prompt: switch it off and on again above 52. **A merge you make by hand
  through 52 km/h with the blinker on:** openpilot gives it no lane change, and when the board starts steering at 52 it
  follows the model's lane - which may still be the old one while you are across the line - so the wheel may pull you
  back. Hold the wheel through it: pushing against the board fades it out. (Replayed over 67 routes: 174 of 438
  lane-change starts go, 171 of them below 52 km/h.)
* **Radar dots** (off by default): every track the radar reports as a small dot on the road - white a track openpilot is
  not following, cyan the car it follows (a smaller cyan dot for a second lead), a cyan ring what the clutter guard
  holds the speed back for. Switch it on under comma 4 **Settings > Toggles, "radar dots"** or sunnylink **Visuals >
  HUD, "Radar Dots"**.
* **Camera alerts** (on by default, no sound, never changes the speed): from about 400 m before a fixed speed,
  red-light or school-zone camera on your road, in your direction, a small camera, its distance and 'camera (map)' top
  left. The locations are OpenStreetMap's, carried in the weekly NSW data - they can be out of date or missing, hence
  "(map)". **Nothing shows until the weekly NSW data Action in `SoRadGaming/openpilot` is given the camera file** - a
  small edit, written and ready (the push13 report's `nswcam/workflow/`) but not made or pushed (`NSW-SPEED-ZONES.md`).
  Replayed on 126 routes: 109 alerts on 13 cameras. **Legal note:** NSW bans devices designed to detect or interfere
  with police speed-measuring equipment (Road Transport Act 2013 s 119); a map list of where cameras stand is not that -
  Transport for NSW publishes the locations and its own Speed Adviser app warns of them. This is not legal advice.
* **The radar's track slots, tidied** (radartidy, opendbc): an empty slot is only the radar's "nothing here" value
  (returns at 255-256 m were being dropped), the update waits for the radar's last track message, a reused track number
  keeps its id only when it is the same object, and a coasted (extrapolated) track is marked as such. Replayed on 69
  routes: no new phantom brake (`CHANGELOG-elesys.md` section 25).

### Shadow: logged only, for you to decide on

* **Brake sooner for a hard-braking car** (`LeadBrakeAssistMode` 1 = shadow; sunnylink **Vehicle > Honda, "Brake
  Sooner for a Hard-Braking Car"**: Off / Shadow / Live, offroad only). When the car ahead brakes hard it reads the fall
  in that car's radar speed before the radar's own smoothed estimate catches up, once the camera also sees it slowing
  (or the fall shows on two radar readings in a row). On 184 hard-braking leads from your routes the plan would reach
  -2.0 m/s² a mean 0.24 s sooner, 0.25 m more room after 4 s; 0 phantom brakes on the 83 clutter and round-8 routes.
  It logs `customReserved13` and one `leadbrake` line per episode. It and close follow never act on the same moment:
  close follow is out for any braking car before this one can start.
* **Ease off for bends** (`BendEaseMode` 1 = shadow; sunnylink **Vehicle > Honda, "Ease Off for Bends"**): a gentle
  slowdown, at most 0.6 m/s² and 15 km/h, for a motorway bend or ramp sharper than your EPS can hold (about 1.1 m/s²
  sideways), so the board's steer-required alarm is not set off; never under 55 km/h. Replayed: it would have eased 9
  of 64 alarm bends by 2 km/h or more, about 1.2 an hour. Suggested: a week in shadow, then the `customReserved11` /
  `bendease` lines before choosing Live.

### Fixed after push13's review

* **mapd: a camera-alert failure can no longer change the NSW speed limits.** Its publisher is made separately after
  the NSW setup (a failure there used to switch NSW off for the whole boot) and the camera hold has its own error
  handling that only clears the camera (a failure used to publish OSM's limit for that second). Both proven by tests
  that fail on push13's code.
* **plannerd sends `driverAssistance` (the lane-departure warning) before close follow's shadow work**, so that solve
  can never delay it.
* **The brake figures are the measured ones everywhere**: full brake is about -2.45 m/s² at 255 counts on the level
  and about -2.95 at 320; "-1.8 to -2.0" was route 143's downhill (`FEATURES-elesys.md`, `CAR-HONDA-ACCORD-9G-AU.md`
  5.3, 7.12, 7.13, 10.8 and the code comments now agree).
* **The hand-merge note above**, in plain words (also README Step 7, item 7).

### Fixed after release13's review (`683ecc077`)

Three reviews of `release13`: the integration (nothing blocking), close follow's safety, and the UI and settings. Each
finding was reproduced first; each fix has tests that fail on the reviewed code (`cd3c4bc2d`).

* **High - close follow's safe limit did not hold in a queue speeding up and then braking hard.** Reproduced bit for bit
  with the reviewer's closed-loop sim (the whole planner, radard's filter, LongControl and the car's own
  CarController with brake320; 130 of 130 runs identical). Fixed as above: read where the queue is heading, at most 1
  m under your personality's gap, and the hand-back resets it. The changelog's old claims - "never touches a car
  braking at -4, -5 or -6 while it holds the closer gap" and "the case it costs most leaves 1.64 m" - were wrong for
  this case and are gone; what holds now is in the bullet above and the sims below. **Whether close follow stays live
  by default is still yours to decide** (you chose "Live now, with a safety limit"; this is where that limit was
  weakest, and what is left is the closer gap itself).
* **Medium - the mark showed when close follow was not changing anything** (40 % of its time on your routes: the
  closer gap in, but the model's own experimental plan or cruise setting the speed). The mark now means the plan is
  raised: close follow's candidates against the plan without them, by 0.02 m/s² or more (`raised` in
  `customReserved10`; the old test is logged as `gapCloser`). Over the 20 routes the mark shows 55 s (was 124 s), never
  without the plan raised but for its 1 s hold at the end, and the `closefollow` line's `up` is now the most it raised
  the plan (it read 0 whenever close follow was live).
* **Low - the mark stayed up about 1.15 s after close follow stepped out**, and after a disengage came back alone on
  the screen. It now goes on the frame close follow drops out, the planner disengages or openpilot is not engaged.
* **Low - "6 m at a stop".** The plan still aims for 6 m, but the car stops about 1 m closer than push12 after a gentle
  stop (above); the sunnylink texts, the code's notes and the fork guide now say so.
* **Low - the replays never ran radard**, so the new radar decoder (radartidy) was never replayed together with close
  follow live. The replays below (14c, 14d, 142) now run radard too, and explain every difference.
* Not changed (a note, not a finding): `CloseFollow` is backed up with sunnylink's backup, so a restore brings back
  whatever the switch was when the backup was made.

### Fixed after release13's verification (round 2)

An independent verification of `release13` re-ran close follow in its own closed-loop sim (the whole planner, radard's
filter, LongControl and the car's own controller and brake; 9,960 pairs in 14 families, each against push12's plan with
close follow absent) and read the code. What the owner had been told - "never more than 1 m closer than your
personality's normal gap" - held for the gap close follow *aimed* for, not for the gap the car really kept. Each finding
was reproduced first; each fix has tests that fail on the verified code (`5a778e077`).

* **The gap the radar measures, not the target** (stop-and-go waves; a gentle pull-away). The 1 m cap was on the follow
  time times the speed. In stop-and-go the offset stacked up wave after wave - up to 2.7 m less room before a hard brake,
  and stops up to 2.5 m closer than push12 (5.0-5.7 m against 7.3-8.2). Close follow now reads leadOne's radar gap
  against your personality's own desired gap (what push12's planner aims for) and raises nothing once it is 0.9 m short
  - about 1 m short of the gap push12 really keeps, which sits 0.1-0.2 m past its target - fading out over the last
  0.25 m. And under about 7 km/h (in over 3.6-7.2 km/h) the closer gap is out: stopping, standing and pulling away are
  push12's. A car that comes to rest a moment sooner also sets off a moment sooner, and in the waves that alone had put
  it up to 1.8 m off push12; under 7 km/h the closer gap was worth less than a meter anyway. The 1 m cap on the target is
  now also held at the speed the queue is heading for (at a crawl's own speed, a launch was planned all the way at the
  crawl's short follow time).
* **A queue pulling away gently** (0.6-0.8 m/s², the most common kind - under the look-ahead's 0.3 m/s² dead band, so
  read at a crawl's speed): the closer gap stayed in at full strength while the car sped up, and a hard brake then
  found it up to 1.4 m short of push12 - touches at up to 5.1 km/h where push12 had kept up to 0.8 m. Now the car ahead
  accelerating over 0.3 m/s² for half a second means nothing tightens and the closer gap fades out over a second (the
  lift faster), coming back only by its hold. A smaller dead band (0.1) was tried instead: on the same runs it still
  touched at up to 3.2 km/h and cost up to 0.9 m at the closest point; this rule 1.2 km/h and 0.5 m.
* **A car cutting in close to the old one** (a slower car landing within 3 m of where the car ahead had been): the gap
  kept its authority, because only the lift counted a radar track change as a new car. The gap does too now.
* Low: **the mark showed at a standstill** behind a car creeping a few meters ahead (nothing moves closer there): never
  now, in the planner and on the screen. **After a hand-back the lift came back before the gap's 1 s hold** (it kept
  its strength): the hand-back resets it too, and a test now pins that the lift reads the same look-ahead (a mutation
  that dropped it survived the review's tests). **Under the hand-back, the close follow time dropped back to the crawl's
  in one step, at full strength, the moment the car ahead stopped accelerating**: it now shortens at most 0.1 s per
  second. **The setting said "about 1 s behind at 15 km/h"**, true on aggressive only (standard 1.2 s, relaxed 1.5 s): it
  now leads with what holds on every personality. The code's notes had the review's stop-gap numbers; they have this
  verification's now.

### Fixed after round 2's verification (round 3)

Round 2 (`62c14aaa0`) was verified twice more: once with a closed-loop sim written from scratch (its own plant - the
measured gas pedal response, a brake that only builds while the pump runs, 10 Hz radar with latency, noise, dropouts and
track ids, its own e2e follower; 7,996 pairs in 17 families against push12, the real planner, radard, LongControl and
the car's controller imported from the tree), and once by reading the code (mutation testing, the comma 4 render). No
safety bug in either. Both found that what the settings said was a little more than the sims bore out, and one of them
said close follow should not stay on by default until you confirm the corrected promise (below). Each finding was
reproduced first; the new tests fail on the verified code (`65209b69e`) or kill a mutation that survived its tests.

* **"Never more than 1 m closer" was not quite true.** In the verifier's sim the real gap ran 1.05-1.15 m short of
  push12's (the first sim: 1.03 m) at the same moment in steady following, slow pull-aways (0.15-0.25 m/s², under the pull-away rule's 0.3),
  a slow accordion, cut-ins and personality changes - no touch in any of them. Two causes: the real-gap limit (0.9 m)
  was against push12's *target*, which push12 itself overshoots by 0.1-0.2 m; and while both cars chase a queue that
  speeds up slowly, both behind their targets, that limit never acts and the closer target (1 m) pulls the car up to
  0.15 m further than its own difference. **Now the target is at most 0.85 m under your personality's gap and close
  follow adds nothing once the radar gap is 0.8 m short of it** (fading from 0.55 m). The same sim: at most
  0.95 m short of push12 at the same moment in every family but the one below (the first verifier's sim: 0.91 m before
  the brake, was 1.03); figures in the last section. Two other fixes were tried on the second sim's critical
  3,700 runs: 0.9 / 0.8 left eight runs a few mm over 1 m; a second pull-away rule (the car ahead over
  0.15 m/s² for 1.5 s) worked as well on the slow pull-aways but had the closer gap in 9 % less of the time, against
  1.5 % for the lower limits.
* **The one case that is not about 1 m: a hard brake just after a stop and a launch** (the verifier's "high", and in
  its words not a code bug but your call). The car ahead slows to a stop from 10 km/h, waits a second, pulls away hard
  and brakes hard 3-5 s later. If close follow had you 0.4 m closer when it began to slow, you stop a few tenths of a
  second sooner, pull away a few tenths sooner, and that hard brake finds you up to **1.4 m (the first verifier's sim)
  or 1.8 m (the second's)** closer than push12 at the closest point - 2.06 / 1.79 in round 2. Close follow is out by
  then (no touch with the closer gap in); it is push12's own launch timing:
  push12 against itself, moved 0.4 m closer as the car ahead begins to slow, comes 1.79 m closer there (the verifier's
  sim), 2.64 m (the earlier one). The lower limits barely change it, because the closeness left at that moment is not
  the limit's - it is what the car had not yet given back. **Holding 1 m there too** needs the closer gap almost gone
  below 15 km/h (tried: at most 0.25 m closer below 12 km/h, rising to the full 0.85 m at 15 km/h): the case then costs
  at most 0.62 m, but close follow raises the plan 73 % less often across the second sim's critical families
  (accelerate-then-brake: on 26 frames in 972 runs) and 10 s raising the plan instead of 27 on your 20 routes. Not done - **your call**: keep it on with the promise as it now stands ("about 1 m closer
  at most, up to about 2 m if a car brakes hard just after you pull away from a stop"), ask for the strict version, or
  switch it off (off is push12 exactly).
* **The settings still said "never more than 1 m closer"** and that the mark goes "the moment" the traffic ahead pulls
  away. Close Follow (Vehicle > Honda) now opens: "About 1 m closer than your personality's gap at most - the gap the
  radar measures, not only the one it aims for - but for one case - a car braking hard a few seconds after you pull away
  from a stop can find you up to about 2 m closer than without it", and says it lets go while the traffic ahead pulls
  away; the mark's text (Visuals > HUD, and the setting's details) says it goes the moment close follow steps out for a
  braking car and the rest, and within a few seconds once the traffic ahead pulls away (a pull-away is a soft trip,
  faded over up to a couple of seconds - the verifier measured 0.55-2.1 s).
* **Low - `rmax` could never show anything**: it is the filtered deficit while the gap is in, and the gap is in only
  under the limit, so it is under the limit by construction (the probe saw the raw radar deficit reach 1.13 m while the
  filtered one peaked at 0.89). The `closefollow` line now also carries **`rraw`**: the largest *unfiltered* deficit while
  the gap was in and for 1 s after, on the same car - the one to read against "about 1 m". Bounding the raw deficit
  itself was not done: radar noise (0.1 m in range, 0.15 m/s in speed) moves it by about ±0.2 m frame to frame, and the
  weight would follow it.
* **Low - tests did not pin** the deficit's vLead term, its filter, its restart for each car, the pull-away counted per
  car, a held lead leaving no deficit, the lift reading close follow's own (rate-limited) follow time, the planner's own
  standstill rule for the mark, or `rmax` (8 mutations survived all 81 tests). Seven new tests and the summary line's;
  with them every one of the second verifier's 27 close-follow mutations is killed (19 were), and 3 of round 3's own. Three standstill cases used a creeping car at aLeadK 0.3 or 0.5, which as a Float32 trips the pull-away first and never
  reached the standstill rule: 0.2 now.
* Not changed: **the benefit**, confirmed exactly by the verifier's own two-planner replay of your 20 routes - it raises
  the plan about 30 s in 290 engaged minutes, nearly all on route 14's long slow queue (27 s raising the plan, 26 of them on route 14 now).

### The brake cap, corrected (push13's finding, now acted on by brake320)

The factory radar's real brake request tops out at **320 counts**, with the pump bit on; **840 was a one-frame release
value**, never a request - the only 840 in 201 routes is drive `0000004a` (12 Jun 2026, segment 5), where the radar held
320 for about 5 s and then let go 840 → 630 → 420 → 210 → 0. There are 111 such release spikes (324-1022) on 31 routes
from May-July, all on the radar's bus with the pump bit off; the "1022 counts at -4.24 m/s²" (route 25) and "-4.88"
(route 0e) were your own pedal braking. brake320 is what that finding wanted: openpilot's ceiling at the radar's own
320, on this car only, with the panda changed in step.

### The merge, the gates, the sims and the replays

* **opendbc `release13`** = push12's `b44473bf` + radartidy + brake320, merged with no conflict (they touch the radar
  decoder and the controller/safety; only `FORK.md` was edited by both, in different places). **sunnypilot
  `release13`** = push13 + leadbrake + radartidy + brake320. Conflicts only in lists both sides add to - plannerd's
  PubMaster (`customReserved10`, `11`, and `13` where the lead brake runs), `services.py`, `params_keys.h`, the car
  doc's file table and the fork guide's rows; `custom.capnp` merged by itself (each feature has its own reserved
  struct: close follow 10, bends 11, cameras 12, lead brake 13, brake320 14). The one real decision is the one leadbrake
  prescribed: close follow's MPC is handed the lead brake's view of the car ahead, not radarState. **Every file only one
  branch touched is byte-identical to that branch's tip** at the merge (close follow's two files differ by that
  resolution alone; later commits change some on purpose).
* **Close follow live** (`b09b7a958`): the `CloseFollow` switch (BOOL, default on, replacing push13's `CloseFollowMode`,
  which no UI ever set), automatic activation, the skeptic's schedule and the three new step-out rules unchanged from the
  spec, the log's new fields (`switchOn`, `live`, `tightening`, `pitchFiltered`, `ttc`, `hardBrakeHold`; the 10 s
  `closefollow` line's `sw` and `live`), the mark, and its tests (57). LongControl, the PID floor and the brake's rise
  limit are not touched by it. The release13 review's fixes (`683ecc077`, above): the look-ahead, the 1 m cap, the
  hand-back reset, the mark's rules, `raised` / `gapCloser` / `scheduleSpeed` and a meaningful `up`; 64 tests. Its
  verification's round 2 (`62c14aaa0`, above): the real gap (`REAL_GAP_MAX` 0.9 m, `realDeficit`, `realWeight`, the
  `realGap` reason), the pull-away (`pullAway`), the fade-in over 3.6-7.2 km/h (`CF_SPEED_IN_BP`), the 1 m cap at the
  speed the queue is heading for, the 0.1 s per s fall, a radar track swap as a new car for the gap, the hand-back
  resetting the lift, no mark at a standstill (planner and screen), the summary line's `rmax`; 79 tests. Round 2's
  verification (round 3, `654edf325`, above): the limits 0.85 / 0.8 m, the summary line's `rraw`, the settings'
  texts; 86 tests.
* **Gates** (`~/sp-merge`, `release13` checked out; re-run after the release13 review on `3a29720d6`, the code at
  `683ecc077`):
  * `scons -j12` rc 0. **The panda firmware built with it, `panda_h7.bin.signed`, carries brake320's safety**: sha256
    `191d5b11144c6536836537a0b82f8169925daa69fdafb8f1b089a7b18eeaff15`, byte-identical to brake320's reviewed image
    (push12's is `631c9f66...`), with the new `honda_nidec_max_brake` in its symbol table (the review touched no C).
  * opendbc (`469d12c7`, unchanged by the review, re-run): safety suite 9342 tests OK (939 skipped), **100 % line
    coverage** (honda.h 228/228); `honda.h` mutation 254/254 killed; MISRA no violations (the cppcheck checkers list
    differs from `checkers.txt` exactly as on brake320). opendbc car + sunnypilot tests: 1195 passed, 39 skipped.
  * The full openpilot suite after the review: **3295 passed, 45 skipped, 1 xfailed, 0 failed** (`-j 8`; before the
    review 3286 / 45 / 1 at `-j 8` - 47 skipped at `-j 12`, the skip count moves with the worker count, the skipped tests
    are the same). The review added 9: close follow 7 (64 in all), the mark's rules without a window 2; the mark's render
    test grew. Before the review, against push13 (3220 / 46 / 1), test by test:
    every push13 test still passes but six of close follow's 46, rewritten for the live switch; 72 new - the lead brake
    36 + 2, close follow 17 (57 in all), brake320's log 6, cereal's per-service tests for the two new services 8, the
    NSW camera isolation 2, the mark's render 1. The skip IDs are the same 34; the runner's count of hardware-only classes
    skipped in `setUpClass` (once per worker that drew them) is one higher.
  * `ruff` clean (openpilot and opendbc); `ty check openpilot` 4, push12's 4 in the same files (leadbrake's and
    brake320's tests had 41 new ones, fixed with casts and annotations only); codespell no new hit in any changed file
    (brake320's log test named unittest's assert-in method, which codespell flags: plain asserts now);
    `compile_settings_ui --check` matches; no file mode changed; no new file over 120 KB (largest:
    `test_close_follow.py`, 72,821 bytes after the review - the three docs already over it at push12 only grew);
    `params_keys.h` 322 entries, no duplicate (`CloseFollow` default on, `CloseFollowMode` gone). After the review the
    same: ruff clean, ty push12's 4, codespell no new hit in the 54 changed files, settings match, no mode change.
* **[R] Closed-loop sim of close follow live** (the skeptic's frame - the real MPC and close follow driven as the
  planner drives them, radard's filter - with the real LongControl and the car's real CarController and brake320; the
  car's measured brake curve scaled to the design brake, -1.8 m/s² at 255 counts, -2.13 at 320; push12 here is push12's
  own 255-count brake). Re-run on the release13 review's code, and its two live columns again on round 2's (`*`: the
  rows that moved; the rest are the same to 0.01 m). Margins in m (the closest any family came, push12 vs
  this update live; `!` = contact, km/h):

  | scenario (5-22 km/h, aggressive / standard / relaxed) | push12 | release13 live | live after a VSA fallback (255) |
  |---|---|---|---|
  | lead brakes at -4 | -0.41!4.0 / 0.50 / 2.20 | 0.50 / 1.39 / 2.53 | -0.41!4.0 / 0.50 / 2.20 |
  | lead brakes at -5 | -1.00!6.3 / -0.03!1.0 / 1.71 | -0.11!1.9 / 0.88 / 2.25 | -1.00!6.3 / -0.03!1.0 / 1.71 |
  | lead brakes at -6 | -1.41!7.6 / -0.40!4.0 / 1.37 | -0.54!4.5 / 0.50 / 2.04 | -1.40!7.6 / -0.39!4.0 / 1.37 |
  | the lead's lead stops (lead at -10, 10-22 km/h) | -2.14!9.4 / -1.10!6.7 / 0.72 | -1.31!7.3 / -0.21!2.8 / 1.62 | -2.13!9.4 / -1.10!6.7 / 0.73 |
  | accelerate then slam (8→22 km/h at 1.5, then -4) `*` | 0.87 / 1.93 / 2.76 | 1.33 / 1.98 / 2.59 | 0.70 / 1.61 / 2.42 |
  | cut-in (a car lands 5 m ahead, 1 m/s slower, -4 after 1 s) `*` | -3.10!11.5 / -3.68!12.5 / -3.12!11.5 | -2.67!11.1 / -3.28!12.4 / -2.68!11.2 | -3.09!11.5 / -3.68!12.5 / -3.07!11.4 |
  | 3 % downhill, lead -4 (4 % takes it out) `*` | -1.25!6.5 / -0.33!3.3 / 1.21 | -0.01!0.5 / 0.91 / 1.64 | -1.25!6.5 / -0.33!3.3 / 0.74 |
  | weak brake (-1.5 at 255), lead -4 | -2.64!9.6 / -1.73!7.7 / -0.02!0.8 | -1.47!7.1 / -0.50!4.0 / 0.97 | -2.64!9.6 / -1.73!7.7 / -0.02!0.8 |

  **The acceptance is met as before:** with the design brake, a car braking at -4 to a stop from steady following
  leaves at least 2 m while close follow holds its closer gap - **2.21 m** at the closest (21 points), **2.04 m** after
  a VSA fallback to 255; no contact at -5 or -6 with close follow in; with the weak brake and a lead at -5, none either.
  The only contacts with the closer gap in at the moment the lead brakes are the cut-ins (a car landing 5 m ahead and
  braking a second later: contact on every build) and the stacked case above (the weak brake, a 255 fallback and a lead
  at -6: 1.0 / 2.3 km/h at 18-20 km/h, push12 0.35 / 0.51 m - unchanged by the review; 1.0 / 1.2 km/h on round 2). **The release13 review's
  family, added:** the car ahead from 5, 8 or 12 km/h at 1.0 or 1.5 m/s² to 18, 22 or 26 km/h, a 0, 1 or 3 s cruise,
  then -4 or -6 to a stop, every personality, the design and the measured brake (648 points per build): live with
  brake320 never touches where push12 (255) stopped short, and never touches with the closer gap in (it is in when the
  lead brakes only where the queue settled at 18 km/h, under standard's and relaxed's hand-back: the steady case);
  after a VSA fallback to 255, 14 touches where push12 stopped short, all where push12 kept 0.45 m or less, at up to
  4.6 km/h (round 2: 9, 0.26 m, 3.7 km/h). Two close-MPC solver resets in the 3,288 runs, both after a 19-20 km/h impact
  that every build has (the sim carries on through the car ahead; round 2: six in its 1,752 live runs, all the same).
  **The reviewer's own closed-loop sim** (the whole planner, lead brake and bend ease in shadow, radard's filter, the
  same controls and car; both builds on brake320, so it measures close follow alone; not re-run for round 2 - the
  verification's sim below covers its families and more), re-run on the review's code with the
  switch on and off (3,768 runs; the push12 runs are the reviewer's): every set it had (lead braking with several plants and both ceilings, stops, approaches, stop-go waves
  with radar noise, brake taps, radar flicker, a lead turning off, a track swap, a near cut-in, vision-only leads, gas
  override, engaging close, personality changes, downhill, experimental mode, launches with the radar blind, the
  hand-back) and the 648-run accelerating family. With the switch off every CAN frame and plan equals close follow
  absent (1,876 pairs), and its 16 mid-drive switch flips change mode without a failure. Live, against close follow
  absent: the
  accelerating family as in the bullet above (19 touches where push12 stopped short, was 65; none with the closer gap
  in, was 11; worst 4.5 km/h, was 7.7); the reviewer's earlier accelerate-then-slam set including the weak brake and
  the 255 fallback 18 (was 39), worst 4.4 km/h (was 7.3), push12 having kept at most 1.05 m; every other set no new
  touch but the gas push (2.8 km/h, push12 0.76 m) - the stacked weak-brake case and a radar-flicker case the review
  had are gone. Comfort: brake taps of -0.6 to -1.0 now jolt the plan less (rms 0.19 against 0.27 m/s³, push12 0.14),
  and in stop-go waves the closer gap is in 41 % of the time (was 48 %).
* **[R] Open loop on 20 of your routes** (the real planner live, as plannerd drives it, on the routes the close-follow
  builder used), re-run on the review's code: above. Plan raise while a car ahead brakes: **0** (the controller's own
  test); a look-ahead check that sees 0.5 s into the future, which no controller can, finds 10 frames (at most 0.12
  m/s²). The mark, with the comma 4's rules (on after 0.5 s, held 1 s, gone at once when close follow is out or
  openpilot disengaged): 55 s over the 20 routes in 26 showings (was 124 s in 37), never while not engaged or while a
  car ahead brakes, and never without the plan raised but for its 1 s hold (12 s of the 55).
* **[R] Closed-loop process replay, push12 vs this update, default params** (card + **radard** + plannerd + controlsd,
  openpilot's own harness, side by side on 4-minute chunks, routes 14c, 14d and 142, three runs each: push12, this
  update, and this update with the switch off). Re-run on the release13 review's code, now with radard - the first
  replays left it out, so the plan saw the logged `radarState` and radartidy's decoder never met close follow live.
  **Every `sendcan` difference is explained; none is a bug.** `carState`, `carOutput` and `driverAssistance` are
  identical on all three routes in all three runs; `carParams` differs only in the safety param (36 -> 164, brake320).
  `radarState` differs from push12 in 18,314 / 14,509 / 7,019 plans (radartidy: the empty slot, the update trigger, a
  reused track number, coasting) and is identical with the switch on and off. **Switch off against switch on** (what
  close follow live does): 164 `sendcan` messages on 14c (2 episodes), 130 on 14d (1) and 1,490 on 142 (8), every one
  close follow live and in at its start - at most 157 brake counts where the switch-off run sent 189. **push12 against
  the switch off** (what the rest of the update does): 14c 4,860 and 14d 7,555 messages after a radar difference (in
  every chunk the first thing that differs is `radarState`, then the plan 0.1 s later, then the controls; two 14c
  episodes start more than 15 s after their chunk's first radar difference, with the controls still apart from it, which
  the classifier's 15 s look-back could not see); 14d also 4,120 from brake320 - 320 counts where push12 sent 255, in
  stretches that are a harness artifact both trees share (the replayed card starts cold mid-route and holds a set speed
  under the logged car's, 89 km/h against 100, 105 against 110, so both plans brake at -1.2 m/s² for 15-80 s against a
  logged car that does not slow, and both controllers wind down to their floors; the one difference is brake320's
  ceiling); 142 66 - 49 radartidy (0x1FA 75 counts against 74) and 17 brake320, a real hard slow-down on a 4 % downhill,
  the request with its pitch term -2.62 m/s², 279 counts against push12's 255 for 0.3 s. The lane-change floor cannot
  show here (it changes modeld's input, and modeld is not replayed), and no radar warning came above 255 on these
  routes, so the FCW passthrough had nothing to pass.

* **Round 2 - release13's verification** (the code at `62c14aaa0`; this entry is the commit after it). The verifier's
  own harness, re-run here unchanged but for two series it now logs (the real gap every 0.25 s before the brake, the
  gap at each standstill); push12's runs are its own.
  * **Gates** on `62c14aaa0` (`~/sp-merge`, `release13`; opendbc `469d12c7` and the panda unchanged, no C touched):
    `scons -j6` rc 0; the full openpilot suite **3311 passed, 45 skipped, 1 xfailed, 0 failed** (`-j 6`; 3295 before
    - the 16 new tests: close follow 15, 79 in all, the mark 1); each new test fails on `5a778e077` (the settings-text
    test against its compiled settings), and so do the 3 it changed; `ruff` clean; `ty check openpilot` 4, push12's 4
    in the same files; codespell no new hit in the 10 changed files; `compile_settings_ui --check` matches; no file
    mode changed; `test_close_follow.py` 94,244 bytes, under the 120 KB limit.
  * **[R] The verifier's closed-loop sim** (`cfv_sim.py`: the whole planner with its own MPC and close follow's,
    radard's filter and clutter guard fed 10 Hz radar points and 20 Hz model leads, LongControl, the car's own
    CarController with brake320 or the 255 ceiling, a brake that only builds while the pump bit is on, its dead time,
    the creep, road load; push12's plan is the same planner with close follow removed). 9,960 pairs in 14 kinds of
    traffic, this code against push12, `5a778e077` in brackets:

    | kind of traffic | runs | touches where push12 stops short (with the closer gap in) | push12 kept there, m | worst such touch, km/h | both touch: harder by, km/h | less room when the car ahead brakes, m | less room at the closest point, m (p95) | real gap short of push12's before the brake, m (p95) | stops closer than push12, m |
    |---|---|---|---|---|---|---|---|---|---|
    | accelerate then brake: 5-12 to 18-26 km/h at 1.0-1.5 m/s², then -3/-4/-6 (320 and 255) | 1944 | 30 (0) [47 (0)] | 0.53 [0.54] | 4.35 [4.20] | 3.85 [3.80] | 0.86 [1.23] | 0.74 (0.45) [0.98] | 0.86 (0.84) | - |
    | the same with radar noise | 864 | 1 (0) [2 (0)] | 0.08 [0.14] | 1.35 [1.91] | 1.38 [1.50] | 0.33 [0.60] | 0.20 (0.07) [0.44] | 0.35 (0.32) | - |
    | gentle pull-aways 0.4-0.8 m/s², then -3/-4/-6 | 432 | 1 (0) [18 (0)] | 0.11 [0.80] | 0.79 [5.14] | 3.24 [4.31] | 0.79 [1.36] | 0.49 (0.34) [1.38] | 0.81 (0.77) | - |
    | short pull-away pulses, then a hard brake | 864 | 7 (0) [9 (0)] | 0.39 [0.48] | 3.39 [3.62] | 3.17 [3.21] | 0.89 [1.13] | 0.58 (0.41) [0.91] | 0.88 (0.84) | - |
    | an accordion of pull-aways, then a hard brake | 288 | 0 (0) [0 (0)] | - [-] | - [-] | 0.07 [0.14] | 0.78 [1.14] | 0.56 (0.37) [0.66] | 0.78 (0.68) | - |
    | personality change mid-queue | 192 | 0 (0) [2 (0)] | - [0.35] | - [3.01] | 2.53 [2.57] | 0.97 [1.13] | 0.61 (0.50) [0.76] | 0.94 (0.84) | - |
    | back under the hand-back in a slow decel | 648 | 0 (0) [0 (0)] | - [-] | - [-] | - [-] | 0.11 [1.58] | 0.25 (0.16) [1.02] | 0.09 (0.02) | - |
    | stop-and-go, radar noise | 432 | 0 (0) [0 (0)] | - [-] | - [-] | - [-] | 0.07 [2.76] | 0.16 (0.01) [2.56] | 0.06 (0.04) | 0.02 |
    | stop-and-go, more phases | 640 | 0 (0) [0 (0)] | - [-] | - [-] | 0.00 [0.54] | 0.18 [2.93] | 0.19 (0.00) [2.68] | 0.40 (0.03) | 0.04 |
    | cut-ins | 704 | 1 (0) [1 (1)] | 0.03 [0.03] | 0.29 [1.53] | 0.26 [1.32] | 0.83 [1.13] | 0.16 (0.08) [0.92] | 0.86 (0.86) | - |
    | steady, a car braking at -2 to -3.5 | 864 | 0 (0) [0 (0)] | - [-] | - [-] | 0.00 [0.00] | 0.90 [1.13] | 0.56 (0.38) [0.68] | 1.03 (0.89) | - |
    | steady, a car braking at -4/-5/-6 (three brakes) | 648 | 0 (0) [0 (0)] | - [-] | - [-] | 0.00 [0.00] | 0.90 [1.19] | 0.68 (0.56) [0.83] | 1.03 (0.89) | - |
    | a stop, a launch, a hard brake 3-5 s later | 1296 | 3 (0) [13 (0)] | 0.63 [0.89] | 2.40 [4.05] | 1.84 [3.40] | 0.94 [1.40] | 2.06 (0.84) [1.46] | 0.85 (0.39) | 0.13 |
    | experimental mode (the lift), accelerate then brake | 144 | 0 (0) [0 (0)] | - [-] | - [-] | - [-] | 0.83 [0.85] | 0.38 (0.29) [0.52] | 0.84 (0.84) | - |
    | **all** | 9960 | **43 (0)** [92 (1)] | 0.63 [0.89] | 4.35 [5.14] | 3.85 [4.31] | 0.97 [2.93] | 2.06 (0.45) [2.68] | 1.03 (0.84) | 0.13 [2.5] |

    So: 43 touches where push12 stopped short (92 before), none with the closer gap in (1), push12 having kept at most
    0.63 m there (0.89), at up to 4.35 km/h (5.14; median 2.3) - 30 of them accelerate-then-brake, 36 with the weak
    design brake, 16 after a 255 fallback; less room when the car ahead brakes at most 0.97 m (2.93); at the closest
    point at most 0.74 m but for the stop-launch-brake case (2.06, p95 0.84; it was 1.46 there - the next bullet); the
    real gap before the brake at most 1.03 m short of push12's at the same moment (p95 0.84; 14 runs over 1.00, all
    standard at 10 km/h, while push12's own gap swung 0.26 m past its target); stops at most 0.13 m closer than
    push12's (2.5). Across the families the closer gap is in 28 % of the live time and raises the plan in 22 % of it
    (43 % and 34 % before).
  * **[R] push12 against itself** (the same sim, push12 moved closer, against push12 unmoved): 0.2 or 0.4 m closer the
    moment the car ahead starts to slow for its stop in the stop-launch-brake family (1,296 runs each), 0.3 m closer
    early in the stop-and-go waves (640). At the closest point after the launch: up to 1.39 / 2.64 m less room, 3 / 6
    touches at up to 2.2 / 6.0 km/h where push12 kept up to 0.63 / 1.28 m. In the waves the real gap up to 2.04 m apart
    at the same moment, and stops 0.51 m apart. Close follow's car was at most 0.38 m closer at that moment, so the
    2.06 m in the table is the launch's own timing (a car at rest 0.15 s sooner sets off 0.2 s sooner; traced), not
    the closer gap.
  * **[R] Choosing the pull-away rule** (the verifier's gentle pull-aways and short pulses, 432 + 864 runs, on this
    code before the low-speed fade, with a 1.0 m real-gap limit): a 0.1 m/s² look-ahead dead band instead of the rule
    touched 8 / 7 times where push12 stopped short, at up to 3.2 / 3.8 km/h where push12 kept 0.45 / 0.39 m, and cost
    up to 0.88 m at the closest; the rule 7 / 11, at up to 1.2 / 3.9 km/h where push12 kept 0.12 / 0.48 m, and 0.48 m.
    **Choosing the low-speed fade and 0.9 m** (stop-and-go, stop-launch-brake, gentle pull-aways, 2,800 runs): with the
    closer gap in down to a standstill and a 1.0 m limit, stop-and-go put the real gap up to 1.81 m off push12's at
    the same moment and stops up to 0.18 m closer; with the fade in over 3.6-7.2 km/h, 0.40 and 0.04; the gentle
    pull-aways' touches went from 7 to 1. Steady following at 10 km/h was 1.07 m short of push12 with 1.0 m, 1.03
    with 0.9.
  * **[R] Switch off = push12.** The verifier's 1,036 switch-off runs (the accelerating family, experimental mode and
    a seventh of the attack sets) against push12's own planner modules: every plan and every CAN frame identical. And
    route 142 closed loop through openpilot's process replay with radard (card, radard, plannerd, controlsd, six
    4-segment chunks): the switch off on this code against the switch off on `5a778e077` - 1,067,168 of 1,067,169
    messages identical (close follow's own log aside: it has new fields); the one is the speed-limit assist's 'now'
    fields on one plan, where this run agrees with push12 and the earlier run did not. Against push12 the differences
    are the ones the review explained (radartidy, brake320, the new services).
  * **[R] release13's own margins sim** (the table above), its live columns re-run on this code (1,644 runs, plus the
    weak brake behind -5 and -6, 108): the acceptance unchanged - **2.21 m** at the closest with a car at -4 (2.04 m
    after a 255 fallback), no contact at -5 or -6 with close follow in; the rows that moved are marked. Its
    accelerating family: with brake320 no touch where push12 stopped short (as before); after a 255 fallback 9 (was
    14), where push12 kept at most 0.26 m (0.45), at up to 3.7 km/h (4.6). Six close-MPC solver resets in the live
    runs (two before), all after a 19-21 km/h impact every build has.
  * **[R] Open loop on 20 of your routes**, re-run (the numbers in the bullet at the top): the plan raised by 0.02
    m/s² or more for 31 s (66 s on the review's code), 30 of them on route 14; never while a car ahead brakes (the
    controller's own test, 0 frames; the look-ahead check that sees 0.5 s ahead finds 2, at most 0.007 m/s²), never
    in any of the 76 FCW frames. The mark, with the comma 4's rules: 30 s in 8 showings (55 s in 26), never while not
    engaged or while a car ahead brakes, never without the plan raised but for its 1 s hold (3 s). Why it is out,
    share of the 52 minutes with a chance: speed 68 % (standing, crawling, or past the hand-back), downhill 10 %, the
    hold 6 %, a hard-braking car 4 %, in 3 %, a braking car 2 %, pulling away 2 %, the real gap 1 %.

* **Round 3 - round 2's verification** (the code at `654edf325`; this entry is the commit after it). Both verifiers'
  harnesses re-run on this code with their own push12 runs.
  * **Gates** on `654edf325` (`~/sp-merge`, `release13`; opendbc `469d12c7` and the panda unchanged, no C touched):
    `scons -j6` rc 0; the full openpilot suite **3318 passed, 45 skipped, 1 xfailed, 0 failed** (`-j 6`; 3311
    before - the 7 new close-follow tests, 86 in all); 13 close-follow tests fail on `65209b69e` (with its compiled
    settings): 3 of the 7 new ones and the 10 changed for the new limits, `rraw` and the texts - the other 4 new ones
    pass there, they pin what round 2 did that its mutations showed unpinned, and kill those mutations; `ruff` clean;
    `ty check openpilot` push12's 4 in the same files; codespell no new hit in the changed files;
    `compile_settings_ui --check` matches; no file mode changed; `test_close_follow.py` 104,599 bytes, under the
    120 KB limit. The code at `654edf325` differs from the one the sims ran by its docstring and one `or close is
    None` (type narrowing for `ty`; `g` is 0 whenever `close` is None, so the branch is the same).
  * **[R] The second verifier's closed-loop sim** (`vsim.py`, written from scratch for that check: the real planner
    with both MPCs, radard with its clutter guard fed 10 Hz radar points with 0.1 s latency, noise, dropouts and track
    ids, LongControl with the PID floor, the car's own controller with brake320, the pump bit decoded off the wire; its
    own plant - the measured pedal response, a brake that only builds while the pump runs - and its own e2e follower).
    7,996 pairs in 17 families, this code against push12, round 2 in brackets:

    | kind of traffic | pairs | touches where push12 stops short (with the closer gap in) | push12 kept there, m | worst such touch, km/h | real gap short of push12 at the same moment: before the brake / whole run, m | less room at the closest point, m (p95) | stops closer, m |
    |---|---|---|---|---|---|---|---|
    | accelerate then brake: 5-12 to 18-26 km/h at 1.0-1.5 m/s², -3/-4/-6, 320 and 255 | 972 | 17 (0) [19 (0)] | 0.41 [0.53] | 3.59 [3.96] | 0.83 / 0.84 [1.00 / 1.01] | 0.61 (0.38) [0.72] | - |
    | the same, the measured brake | 96 | 0 [0] | - | - | 0.57 [0.69] | 0.30 (0.24) [0.36] | - |
    | gentle pull-aways 0.2-0.8 m/s² from a crawl | 1008 | 3 (0) [3 (0)] | 0.07 [0.07] | 1.73 [1.76] | 0.91 [1.07] | 0.46 (0.23) [0.55] | - |
    | the same around the pull-away threshold, radar noise | 240 | 0 [0] | - | - | 0.84 [0.99] | 0.19 (0.11) [0.23] | - |
    | slow pull-aways, 0.15-0.4 m/s² for 15-30 s | 576 | 0 [0] | - | - | 0.95 [1.12] | 0.48 (0.27) [0.57] | - |
    | stop-and-go waves, radar noise, radar blind or not to stopped cars | 384 | 0 [0] | - | - | 0.85 [0.85] | 0.63 (0.03) [0.63] | 0.20 [0.20] |
    | a stop, a launch, a hard brake 3-5 s later | 1296 | 2 (0) [2 (0)] | 0.11 [0.11] | 4.38 [4.43] | 0.94 / 2.04 [0.96 / 2.05] | 1.78 (0.54) [1.79 (0.63)] | 0.12 [0.14] |
    | cut-ins near the old lead, a new radar id or the same | 768 | 0 [0] | - | - | 0.83 / 0.90 [0.99 / 1.06] | 0.73 (0.52) [0.87] | - |
    | steady following, then a brake (design and weak brake) | 432 | 0 [0] | - | - | 0.91 [1.06] | 0.53 (0.37) [0.59] | - |
    | the same with radar noise | 108 | 0 [0] | - | - | 0.16 [0.19] | 0.07 (0.04) [0.08] | - |
    | radar range noise and dropouts | 288 | 0 [0] | - | - | 0.76 [0.89] | 0.35 (0.09) [0.40] | - |
    | a quick accordion, then a hard brake | 360 | 0 [0] | - | - | 0.88 [1.15] | 0.42 (0.25) [0.50] | - |
    | a farther car, then one cutting in | 192 | 0 [0] | - | - | 0.87 [0.97] | 0.34 (0.18) [0.39] | - |
    | personality changed mid-queue | 160 | 3 (0) [3 (0)] | 0.05 [0.05] | 1.68 [1.85] | 0.90 [1.05] | 0.43 (0.31) [0.51] | - |
    | the switch flipped mid-queue | 336 | 0 [0] | - | - | 0.90 [1.05] | 0.45 (0.39) [0.51] | - |
    | experimental mode (the lift), two e2e gaps | 300 | 0 [0] | - | - | 0.78 / 0.86 [0.89] | 0.86 (0.33) [0.78] | - |
    | a wandering queue, radar noise | 480 | 0 [0] | - | - | 0.47 [0.57] | 0.14 (0.09) [0.17] | - |
    | **all** | 7996 | **25 (0)** [27 (0)] | 0.41 [0.53] | 4.38 [4.43] | **0.95** [1.15] / 2.04 [2.05] - 0.95 but for the stop-launch-brake case [1.15] | 0.86 but for that case, 1.78 (0.36) [0.87, 1.79 (0.43)] | 0.20 [0.20] |

    No family had a close-follow failure, a frame raising the plan while a lead braked, or the filtered real deficit
    over 0.80 with the gap in. Over 1 m at any moment: 17 runs, all stop-launch-brake (389 in round 2, 27 of them that
    case). On the 324 stop-launch-brake configs push12 itself, moved 0.2 / 0.4 / 0.5 m closer as the car ahead begins
    to slow, comes 0.91 / 1.79 / 2.10 m closer at the closest point; close follow 1.78 (11 runs over 1 m; 23 in round
    2). Experimental mode is the one row that lost room at the closest point (0.86 against 0.78; the real gap before the
    brake improved, 0.78 against 0.89). Benefit in these families: the closer gap in 1.4 % fewer frames than round 2,
    raising the plan by 0.02 m/s² or more in 19 % fewer.
  * **[R] The first verifier's sim** (`cfv_sim.py`, the round 2 table above), re-run: 9,960 pairs, round 2 in brackets.
    **41 touches where push12 stops short (43), none with the closer gap in (0), push12 having kept at most 0.63 m
    there (0.63), at up to 3.86 km/h (4.35; median 1.83, 2.26)** - 28 of them accelerate-then-brake (30), 34 with the
    weak design brake, 15 after a 255 fallback; where both touch at most 3.41 km/h harder (3.85); less room when the car
    ahead brakes at most 0.87 m (0.97); at the closest point at most 0.63 m but for the stop-launch-brake case, 1.41 m
    (2.06; p95 0.69, 0.84); the real gap before the brake at most 0.91 m short of push12's (1.03; p95 0.73, 0.84; none
    over 1 m, 14 before); stops at most 0.12 m closer (0.13). Steady following (both rows) 0.91 m before the brake
    (1.03), stop-and-go 0.40 / 0.06 (0.40 / 0.06), gentle pull-aways 0.69 (0.81). The closer gap in 28 % of the live
    time (28 %), raising the plan in 20 % (22 %).
  * **[R] Choosing the limits** (the second verifier's 3,700 runs in its critical families - the slow pull-aways, the
    accordion, steady following, the cut-ins, personality changes, accelerate-then-brake and stop-launch-brake):
    0.9 / 0.8 m left 8 runs at 1.00x m (slow pull-aways, the accordion); a second pull-away rule on top (the car ahead
    over 0.15 m/s² for 1.5 s) brought those to 0.96 / 0.90; 0.85 / 0.8 m to 0.95 / 0.88. Against round 2 on those runs
    the closer gap is in 1.5 % less of the time with 0.85 / 0.8 and 9 % less with the second rule; the plan is raised by
    0.02 m/s² or more in 17 % fewer frames (a target 0.15 m less close raises the plan less) and 21 % fewer. The strict variant (at most 0.25 m closer below 12 km/h, rising to the full limits by
    15 km/h): stop-launch-brake 0.62 m at the closest point (0.77 at any moment), but 73 % fewer frames raising the
    plan on the same runs, accelerate-then-brake raising it on 26 frames in 972 runs.
  * **[R] Switch off = push12.** The second verifier's 251 switch-off runs: every plan and every CAN frame identical to
    push12's own planner modules (251 / 251). The first verifier's 1,036 switch-off runs (the accelerating family, experimental mode and a seventh of its attack sets): every plan
    and every CAN frame identical to push12's own planner modules (1,036 / 1,036).
  * **[R] release13's own margins sim** (the margins table above), its live columns re-run on this code: the acceptance unchanged - **2.21 m** at the closest with a car at -4 (2.04 m after a 255 fallback), the same 21
    points tightening at the onset; no contact at -5 or -6 with close follow in. The stacked weak-brake case: one
    touch, 1.0 km/h where push12 kept 0.35 m (round 2: 1.0 / 1.2 km/h). Its accelerating family: with brake320 no touch
    where push12 stopped short; after a 255 fallback 7 (9), push12 having kept at most 0.26 m (0.26), at up to 4.2 km/h
    (3.7) - one run (8 to 22 km/h at 1.0 m/s², then -6, standard, the median brake, the closer gap out from the onset)
    went from 1.9 to 4.2 km/h where push12 kept 0.14 m, the other eight are the same or softer. Steady following at
    12 km/h on aggressive now has the closer gap fully in at the onset (round 2 was fading it at the 0.9 m line):
    3.37 m against 3.57 at the closest, push12 3.68. Two close-MPC solver resets in the live runs (three), after
    impacts every build has.
  * **[R] Open loop on 20 of your routes** (the second verifier's replay: two real planners side by side on the logged
    inputs, close follow live and close follow absent, and the comma 4's real `CloseFollowCue`): behind a car under 22 km/h for 52 of the 290 engaged minutes, the closer gap in 89 s (90 in round 2), raising the
    plan by 0.02 m/s² or more (the mark's rule) 27 s (31), 26 of them on route 14; the mark 27 s in 6 showings (30 s in
    8); a target gap 0.56 m shorter at the median while it is in (0.65), at most 0.85 (1.00); the plan raised by a
    median 0.021 m/s² (0.024), at most 0.047. Never with the gap or the lift in while a car ahead brakes, in none of
    the 76 engaged FCW frames, nothing at a standstill, the filtered real deficit at most 0.80 with the gap in. The
    strict variant on the same routes: 10 s raising the plan, the mark 13 s in 2 showings, a 0.23 m closer target at
    the median.
  * **[R] The tests' mutations** (the second verifier's 27 mutants of `close_follow.py` - its other 2 are the HUD's,
    unchanged - rebuilt on this code, and 3 of round 3's own: `rraw` never updated, the tail kept across a new car, the
    1 m target back): against `test_close_follow.py` and `test_lead_brake_close_follow.py` all 30 are killed (round 2's tests killed 19 of the 27).

### What to check on the first drives

1. **The panda.** The first start after the update flashes it (a minute; normal). In the rlog, pandad's start-up line
   `Panda ... signature <16 hex>, expected <16 hex>`: the two match, and no "Version mismatch after flashing". push12's
   signature was `b023b54a...`; still seeing it means the old firmware. `pandaStates.safetyParam` 164.
2. **brake320** (`CAR-HONDA-ACCORD-9G-AU.md` 7.13): `customReserved14` once a second with `allowedCounts` 320,
   `ceilingCounts` 320, `vsaFallback` false. After a hard stop, `maxCountsDrive` above 255 and a `hondabrake max=`
   line. **`pandaStates.safetyTxBlocked` must not grow in any second where `maxCountsLastSecond` is above 255** - if it
   does, stop using openpilot's longitudinal and check the panda's firmware. No `BRAKE_ERROR`. A `hondabrake fallback=`
   line means the VSA took it back to 255 for that drive: look at the VSA bits first.
3. **Close follow** in a queue: the mark comes on behind a car under 17-22 km/h while it has you following closer and
   goes the moment it steps out; the gap feels closer but not uncomfortable (about 1 m closer than your personality at
   most);
   it never holds the closer gap with a car braking ahead, and when the queue speeds up it hands back early. In the
   qlog every `closefollow` line (at most one per 10 s) reads `mode=2 sw=1`, **`brk=0`** (anything else is a bug),
   `live=` the share of its chances it raised the plan, `up=` the most it raised it, and (round 3) `rraw=` the most
   the radar gap was short of your personality's own while the closer gap was in and for 1 s after - about 1 m at most;
   well over that is worth a look (`rmax=` is the same filtered, under 0.8 by construction);
   `customReserved10` carries `switchOn`, `live`, `tightening`, `raised`, `gapCloser`, `scheduleSpeed` and, since round
   2, `realDeficit`, `realWeight` and `pullAway`. No mark at a stop, and none while the queue pulls away. Switch it off
   once (Toggles) and see `mode=1` within 3 s and no mark.
4. **The lane-change floor**: below 52 km/h no lane-change prompt and no lane change; at 52 and above, as before. A merge
   you make by hand through 52: hold the wheel - the board may pull toward the old lane when it starts steering.
5. Nothing else should feel different. The shadows: `customReserved11` (bends) and `customReserved13` (brake sooner)
   with `mode` 1, `bendease` and `leadbrake` lines. Radar dots, once switched on: big enough? Camera alerts: only after
   the Action edit.

---

## 2026-10-24 — push12: the communication alert that was the storage

The owner, 2026-10-24, on the mid-drive "TAKE CONTROL IMMEDIATELY / (Low) Communication ... Between Processes"
alerts: "the only critical bug" - "the stupid alert at random of low communication speed"; and, as for every push,
updates on main, pushed when ready. push12 is push11 (`39cbb01be`) plus the fix, its diagnostics, its proof and these
docs. **opendbc (`b44473bf`), the panda (`74a0adce`), the EPS board (`883a3cd1`) and the bundled board images do not
change.** Not car-specific, not gated. **Not driven yet.** All of it is in `docs/fork/COMM-ISSUE.md`.

### What it was

* **The alert was hardwared's deviceState stopping**, not the car, the boards or the new build. On 14d (Thu 22 Oct
  20:50) it stopped 6 times for 4.4-8.0 s (7 alerts on screen; disengaged at 21:20:53.8 and 21:26:53.0, at 94 and 102
  km/h); on 152 (Sat 24 Oct 00:20) once, 4.9 s. selfdrived calls a deviceState gap over ~3 s "Low Communication Rate"
  and over 5 s "Communication Issue"; both soft-disable, which sets the cruise target to 0 - so the car braked with the
  alert, -1.1 to -1.5 m/s² at 95-110 km/h. cereal's own check, fed only 14d's deviceState receive times, puts every
  onset within 0.02 s of what the car showed.
* **What hardwared waited on: the params file lock.** Its loop took `<params>/.lock` every 0.5 s (removing an absent
  offroad alert takes it), and again on 26-30 % of loops whenever the temperature's 0.1 °C text changed, while its own
  background writer held that lock inside an fsync about 4 times a second. When /data's ext4 journal stalled, that
  fsync stalled, and deviceState with it.
* **Why /data stalled is not known yet.** The journal thread `jbd2/sda12-8` was in D state and a core's iowait reached
  21-51 % in every alerting stall - on 14d only, among 160 routes with full procLog. /data is 90 % full (8.9 GB free).
  mapd, logmessaged and the deleter were caught by the same stalls.
* **Not the build**: nothing on that path changed since push9, and the same build drove clean on 14c, 14f, 150, 151.
  managerState's slow-down was hardwared's (manager waits for deviceState); gpsLocationExternal never gapped (max
  0.27 s) and is ignored by the check anyway.

### What is in it

* **No loop selfdrived checks waits on /data any more.** hardwared hands every write of its deviceState loop to a
  `ParamsWriter` (`openpilot/sunnypilot/system/params_writer.py`), whose own thread does the waiting: the alerts on
  change only, a hidden alert's text no longer counts as a change, two flags on change (and once a minute) instead of
  every loop, and the engage, uptime, onroad-packet and cycle-request writes off the loop. The same for selfdrived's
  four mid-drive writes (the excessive-actuation alert among them, which a slow write would have delayed) and the
  driver-monitoring lockout count. What is published is unchanged; **selfdrived's checks are not loosened**; mapd is
  untouched, so its liveMapDataSP gaps still witness a stall. Every other checked publisher was audited and needed
  nothing (COMM-ISSUE.md section 4).
* **The storage's side, in every route** (errorLogMessage, so the qlogs carry it): a `storage report` 30 s into each
  drive - /data's mount and ext4 options, writeback settings, whether TRIM ever runs (the fstrim timer and its last
  run) and the device takes it, free space, the journal's statistics - a `params writer slow write` line whenever one
  of those background writes takes over 0.3 s (after the fix this is where a stall shows: the loop no longer waits for
  it), naming the write, with the disk's counters over it, and a `hardwared slow loop section` line whenever part of
  hardwared's loop itself takes over 0.3 s (each at most one line per 10 s).

### The proof

The real hardwared, push11's against push12's, with 8 s faults injected (`comm_issue/fault_injection.py`, recorded
in `comm_issue/RESULT.json`): F1 another process holding the params lock, F2 one slow journal commit (every
directory fsync held to the window's end), F3 both with two engage edges and the 60 s uptime write inside.

| | F1 | F2 | F3 |
|---|---|---|---|
| push11: deviceState's longest gap / alerts | 8.05 s / commIssue, AvgFreq | 7.55 s / commIssue, AvgFreq | 8.04 s / commIssue, AvgFreq |
| push12: deviceState's longest gap / alerts | **0.50 s / none** | **0.50 s / none** | **0.50 s / none** |
| push12: flock / fsync / blocking writes on hardware_thread | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |

The alerts come both from cereal's SubMaster run on the received stream at selfdrived's rate and from the d1024
`vf_model` replay; the two agree to 0.01 s. In the suite: the real `hardware_thread` with the lock held 4 s keeps
deviceState under 1.5 s (push11's stops 4.1 s under the same test), the writer's 15 tests, the DM lockout, the
diagnostics, and a source guard that fails if a merge brings a blocking write back into those loops. Each patched
fault also logged exactly one `params writer slow write` (IsEngaged, 5.54 s), which the run now requires.

### What to look for in the next drives

* No mid-drive "Communication Issue" or "Low Communication Rate", and in particular none on a drive where mapd's
  liveMapDataSP gaps by more than 2 s or a `params writer slow write` / `hardwared slow loop section` line appears:
  those are the stalls, and deviceState must stay under 1 s through them. Stalls hit 2 of the last ~110 routes, so
  this takes weeks.
* The first route's `storage report`: is /data `discard` and `noatime` (AGNOS's fstab says both), does `fstrim` ever
  run, does the UFS take discards (`discard_max_bytes`)? Online discard on a near-full flash device is a known cause
  of long journal commits. That decides whether to free space, trim or change the mount next - not this push.
* A `slow loop section` naming a read (`startup_params`, `athena_ping`) rather than a write would mean reads can stall
  too (COMM-ISSUE.md section 7).

### Two reviews, and what they changed

Two independent reviews of `0aabf0582`. Both agreed the fix does its job: the first re-ran the real hardwared under
longer, repeated and flapping stalls - three 12 s windows, a 12 s fsync stall across the 240-loop Uptime write
followed by a 12 s lock, and fifteen 1.5 s stalls every 2 s - and push11 alerted in all three (gaps to 12.3 s,
commIssue and AvgFreq, AvgFreq even from the flapping alone) while push12 held 0.50-0.51 s with none and the values on
disk right. The second mutated the fix 19 ways: 13 were caught, 5 passed every test and one hung the suite. What
they found, each confirmed before fixing:

* **After the fix a stall left no per-stall trace in the routes.** The loop no longer waits, so `hardwared slow loop
  section` never fired (0 lines in 82.5 s of stalls); the stall sat silently in the writer. The writer now logs
  `params writer slow write` (above).
* **The writer's flush at exit never ran under manager.** It was an `atexit` handler, and manager's children leave
  through multiprocessing's `os._exit`, which skips atexit: reproduced, a manager-style child stopped while the lock
  was held exited at 0.81 s with its write lost. The case that mattered: selfdrived at key-off with
  `Offroad_ExcessiveActuation` (which keeps the car from going onroad again) still pending. The flush is now a
  multiprocessing finalizer, which runs both ways out, and selfdrived's `run()` also flushes its writer as it ends.
* **Gaps in the tests:** GithubRunnerSufficientVoltage written every loop, a storage report run on the loop, a writer
  that moves a re-requested key to the end, and a missing exit flush all passed; a synchronous writer hung the suite
  instead of failing it. Each now fails a test (and a synchronous writer fails in seconds).
* **Stated, not changed:** the excessive-actuation param now lands when the writer gets the lock - the latch and the
  disable come at once, the param a little later; only a crash of selfdrived inside a stall could lose it
  (COMM-ISSUE.md 3.3). AGNOS mounts /data `noatime`, which retires the read-side atime worry, and `discard`, a lead
  for the stalls themselves.

### Gates

After the review fixes, on the code tip `2e36bee6d` (the docs and RESULT.json as committed on top):

* `scons -j16`: rc 0. The full suite: **3009 passed, 47 skipped, 1 xfailed, 0 failed** in 531 s - the 3001 below
  plus the 8 new tests (7 writer, 1 guard); locationd's `test_params_gps` passed.
* `ty check openpilot`: 4 diagnostics, push11's same 4 in the same files. `ruff`, codespell (no new hits),
  `compile_settings_ui --check`, the repo's lint, file modes: as below, clean.
* The fault injection: ALL PASS, now requiring the writer's line in every patched fault. The first review's harder
  stalls (S1-S3), patched: 0.50 s, no alerts. The second review's 19 mutations plus the fix round's 4: all caught,
  none hangs.

The first round, on the code tip `4ec3db74c` in `~/sp-merge` (WSL Ubuntu-24.04):

* `scons -j16`: rc 0 (push12 changes no C++).
* The full suite (`RAYLIB_BACKEND=headless python tools/test_runner.py -j 12`): **3001 passed, 47 skipped, 1 xfailed,
  0 failed** in 533 s; the same on `ab7d00788`. push12 adds 23 tests (8 writer, 5 diagnostics, 4 hardwared, 4 guards,
  2 DM). locationd's `test_params_gps`, which fails on this PC on older trees too, passed in both runs.
* `ruff check openpilot` and opendbc: clean. `ty check openpilot`: 4 diagnostics, push11's same 4 in the same files
  (the first pass found 22 in the new tests and harness, none in shipped code; fixed in `4ec3db74c`).
* codespell: no new hits in the 16 changed files, the three documents included (two words in the harness and the
  shim renamed for it). `compile_settings_ui --check`: matches. check_indentation, large files, shebangs, nomerge, conflict
  markers: pass.
* File modes: no mode change against push11 (hardwared.py and selfdrived.py stay 755); every new file 644, none with a
  shebang.
* The fault injection: ALL PASS (above). A negative control run in scratch - `test_hardwared_comm_issue.py` against
  push11's hardwared - fails, with a 4.1 s gap.

---

## 2026-10-21 — push11: the lamp board on Settings > Gateway (BLR-v1 live `42524898` bundled; board `883a3cd1` unchanged)

The owner, 2026-10-21, with the second board on his desk: "program it to work, make sure we support updating on comma
via gateway menu and bootloader supports it over CAN!", and, once it was flashed by SWD and its output had switched on
his meter: "flash the board with this" - no more bench testing planned - "as 12v, gnd and brake lmap wire works fine!".
For landing it, push10's rule still stands: everything in master ("Keep it all in main ..."), and "Push when ready". So
push11 is push10 (`183e2415f`) with branch `blr` (`3fc431b05`, built on push9 and reviewed twice on 2026-10-14) merged,
and the BLR's live image bundled. opendbc `push11` (`b44473bf`) is push10's `7f34fcde` with opendbc's `blr` (`8d6546be`)
merged. **Not driven yet.**

* **The EPS board does not change.** `eps_lkas_appslot.bin` is push10's blob: board `883a3cd1`, 49,740 bytes,
  SHA-256 `0753b9f6c4e18d1340ce0b5ce40f9ae5344ba8917caa7be557f18635a978de78`. The EPS update is unchanged on the wire:
  its frozen transcript (16 scenarios) and its 22 frozen error paths pass, both test files unmodified since they were
  captured. The panda stays `74a0adce` and is not reflashed.
* **Not edited:** the stock-ACC stand-down (`SCM_BUTTONS` `MAIN_ON = 0`) and stock ACC mode, KTuner's two guards,
  CMBS/AEB and panda safety. **Nothing the lamp board sends reaches `brakePressed`, `brakeLights`, selfdrived,
  controls, MADS or panda safety** (board design E.7): `test_blr.py` holds `CarState` byte-identical with and without
  the board's frames, and `test_blr_board.py` holds the source to it.

### What is in it

* **The lamp board on Settings > Gateway** (`docs/fork/GATEWAY-UPDATE.md` §13): its own card (`<hash> • shadow|live
  • <age>`, `board id <uid> • boot <git>`, `last drive: ok | <faults> | LATCHED <reason>`) and its own button, `lamp
  board`, beside the EPS's, both hidden until the board has spoken - with the board never seen the page is
  pixel-identical to push10's. Its own params (`BlrFlash*`), its own target in the one flasher (`0x628`-`0x62A`,
  `BLRBOOT`, board class 2 on HELLO and the ENTER ACK, marker `BLR1`, shadow or live only, never dirty, the `BLRT`
  length/CRC-32 trailer, DATA paced to 400 frames/s), its own screen words (lamp output off - brake lamps pedal-only;
  no relays, no "turn the car off, then on"). One update at a time: the other board's button says `busy`, and pandad
  runs at most one session per window, the lamp board's only if the EPS ran none. "Up to date" is the hash **and** the
  variant.
* **Its diagnostics in the routes** (`docs/fork/BRAKE-LAMP-RELAY.md`): `0x620`-`0x62F` decoded into
  `carStateSP.brakeLampRelay` (liveness-exempt, `HONDA_ELESYS` only), and card's `BlrBoardVersion`, `BlrBoardBuild`,
  `BlrBoardSeenAt` and `BlrLastDrive` for the offroad page.
* **The bundled image: `blr_appslot.bin` = BLR-v1 live `42524898`**, 23,832 bytes, SHA-256
  `a344e72b26c5a5b0223428b3d623a130fbf40dbd93dc14a0a96f89deca76f2be`, marker `BLR1`, origin `0x08004000`, flags `0x30`
  (VARIANT 3, clean). Live drives the lamp output - PB10 high, U4 sinks the brake-lamp relay's coil - from openpilot's
  own `0x1FA` `BRAKE_LIGHTS` when the board's rules allow (shadow only decides and reports). Its code is the firmware
  review round 2's (`6f9e2ec`); the path-scoped hash moved to `4252489` for one OpenOCD line. Written by the firmware's
  own `blr/tools/bundle_blr_appslot.py live` from EPS-LKAS `blr-v1` `d4b974b` (a clean tree), which re-checks the
  variant, the slot, the 120 KB limit, the trailer, the HEAD hash, the CMake cache and `verify_blr.py` on the ELF.
* Also from `blr`, already reviewed there: the update button no longer sticks at `requested` when a run ends inside
  one refresh tick, and the hook no longer lets a failing request clear or a transport's `close()` escape into
  pandad's loop (GATEWAY-UPDATE §11.2, §13.3).

### On hardware so far (2026-10-21: the firmware's `BLR-HANDOFF.md` to its output stage, then the board's console)

* **Proven, on board #1 at the owner's desk, 12 V:** its identity over SWD (`BOARD: BLR`); the bootloader `BLB1
  6f9e2ec7` installed by SWD, the board's first install (the EMPTY latch cleared from software); the bench app and its
  console (HSE + PLL at 64 MHz, the watchdog, the ADC); the output stage switching J1-5 to ground on the owner's meter,
  1.7 Ohm on and 117 kOhm off; then the live app `42524898` by SWD, whose console reports `BLR-v1 LIVE app git
  0x42524898` with its `BLR1` marker at `0x08004100` - the bundled image's commit and variant. `BLR-HANDOFF.md` at
  `d4b974b` ends before this (its table still lists the bench image in the app slot): the live install and the sense
  line below are from the board's console, and their rows are owed to that log (push11 review).
* **The sense line, with the live app running:** LAMP_SNS (J1-6) followed 12 V on and off at the owner's hand, 12.1 V
  high and under 0.1 V low; the output off throughout (`drv=0`, RELAY_SNS at most 0.31 V, no coil on J1-5); VBAT_SNS
  11.7 V. When 12 V first went on J1-6 (16:14:02-16:14:15) the console's CAN went through a bus-off to transmit-off for
  that power cycle; with no other node a bus goes error passive, not bus-off, so something on CAN_H/CAN_L disturbed it
  then. A power cycle clears it; not looked into further.
* **Not proven on hardware:** a CAN exchange with another node (that bench had none: TEC 128, nothing to ACK), and so
  the BLR's CAN bootloader path. **The first CAN update from the comma will be the first run of it on hardware**; so
  far it has run against the shipping bootloader compiled for the host (`TestBlrAgainstTheShippingBootloader`) and
  `BlrSim`. It does not come from this bundle: board #1 already runs `42524898` live, so its button reads `up to date`;
  it comes with the next BLR bundle.
* **Skipped, the owner's call:** B0.2 (+3V3 on a meter; the ST-LINK's 3.276 V stood in), B0.3 (RELAY_GATE on the
  virgin chip) and **B2.2** (RELAY_GATE below 10 mV under the BLR bootloader, which the firmware's HANDOFF makes the
  condition for putting J1-5 on a coil - the 117 kOhm off reading is U4 off under firmware, not that measurement); the
  bench's tests 1-14 (test 2, the output never blipping, among them) and B4 (the CAN update, the EPS image refused,
  power lost mid-copy, the wrong board); and the parked C2 feedback test that the firmware's own rule 5 asks for before
  a live image goes in the car. **Before J1-5 goes on the brake-lamp relay coil:** meter RELAY_GATE (U4 pin 1) to
  ground, below 10 mV, through a power-up and with the app running. The stand-down is unchanged: the shadow image by
  SWD (`blr-standdown.bat`), or a shadow bundle, which the button offers as `(shadow)` even for the same commit. The
  other way round, while live is bundled any board reporting shadow - stood down by SWD, or a second board installed
  shadow-first - is offered `to 42524898 (live)`, one slide from live without its C2 test: the owner's call.

### push11: the merge, the bundle and the gates

* **Conflicts, each side kept:** `custom.capnp` `CarStateSP`, where sla-flash's `speedLimitNow` had taken `@5`, which
  `blr` had written for `brakeLampRelay`: it takes the next free ordinal, **`@6`** (no route was ever recorded with
  it), its opendbc `structs.py` twin follows by name (opendbc's one conflict), `test_blr_board.py` pins `@6`;
  `params_keys.h` (KTuner's two keys, then the ten `Blr*`: 316 entries, no duplicate); `card.py`'s imports only
  (`params_thread` merged by itself: the board identity, `blr_board.write()`, the flash traces, KTuner's
  `write_diag_stock()`); the fork README's rows; this changelog (this entry replaces `blr`'s UNRELEASED one); the
  `opendbc_repo` gitlink (opendbc's own merge). Every other file is push10's or `blr`'s byte for byte.
* **Tests the bundle changed:** the three `TestBundledBlrImage` tests now run. Three "no image" tests (the hook's
  clean failure, the offer, the page's button) skipped once a file existed; they now point the real code at a path
  that does not exist, so they run either way. Two new twins of the EPS's: the lamp board's offer is the bundled
  image's own hash and variant, and on the page the button offers it and says `up to date` once the board reports that
  commit and variant.
* **Gates:** `scons -j16` clean. The full suite (`tools/test_runner.py -j 12`, at `d50dc1ddc`): 2974 passed, 45 skipped,
  1 xfailed, nothing failed (push10: 2882, 46, 1), so nothing to re-run alone. The BLR's own: `test_blr_flasher.py`
  37 passed, none skipped - its 3 bundled-image tests and `TestBlrAgainstTheShippingBootloader`, which compiled
  `blr_boot_main.c` from `blr-v1` `d4b974b` with gcc and ran; `test_gateway_lamp_board.py` 20; `test_eps_lkas_hook.py`
  25; `test_blr_board.py` 19; opendbc `test_blr.py` 15, `test_the_copies_are_the_firmwares_files` run against
  `d4b974b`. The EPS's frozen tests unmodified and passing: `test_eps_lkas_flasher.py` 42 (with
  `test_eps_wire_transcript_is_frozen`), `test_eps_lkas_wire_errors.py` 3. opendbc for the touched files: its honda
  tests 148 + 173, `opendbc/can` 49, `test_car_interfaces.py` 270. ruff clean on both; ty on `openpilot` push10's 4
  diagnostics in the same files (`card.py`'s three lines lower), once `test_blr_board.py`'s `CANParser` call carries
  a `ty: ignore` (`b691c0f4b`; `blr` had a fifth, the twin of push10's own in `test_gateway_board_settings.py`), on
  opendbc the same 5 as
  `7f34fcde`; codespell no new hit in any changed file; the repo's lint (ruff, indentation, large files, shebangs,
  nomerge) passes, the largest added file `test_blr_flasher.py` at 75,333 bytes and `blr_appslot.bin` 23,832 (under
  the 120 KB limit); `compile_settings_ui --check` clean; cereal: push11's schema read by push10's and push10's by
  push11's, `CarStateSP` `@0`-`@6`, `BrakeLampRelay`'s 23 fields contiguous, a round trip and card's
  `convert_to_capnp()`; no file mode changed; no `params_keys.h` duplicate; `eps_lkas_appslot.bin` the same blob as
  push10's.
* **Renders** (headless raylib at 2x, not in the repo): the page with the board never seen, pixel-identical to
  push10's; the board seen on shadow `6f9e2ec7` with the bundle offered (`to 42524898 (live)`); the press, the
  countdown and `done`; the board on `42524898` live: `up to date`.

### The push11 review

No blocking defect; the BLR update was re-proven against the firmware (constants, the knock, the real bundled image
through the shipping bootloader over shadow, over an empty slot and over itself, with injected faults), the EPS path
unchanged (push10's and push11's flasher give the same transcript on all 16 + 22 frozen scenarios), nothing lost in the
merge and the lamp board's data diagnostics-only. Four small findings:

* **A lost HELLO after the knock** (fixed, `7d24b8d5e`): the BLR bootloader says HELLO once per boot and is back
  in its app 800 ms later, so one HELLO lost on its way was 25 s of silence and then "the lamp board has no bootloader
  (it needs one SWD visit)" - about a board that cannot run an app without one. Now the gate's ignition and engine-off
  rules are read again and the knock goes once more (`Target.knock_again`, off for the EPS); with both unanswered the
  lamp board's `no HELLO` says what it can be instead (not powered or not on the bus, a knock in its first second, its
  CAN not transmitting). Reproduced before the fix and passing after it on `BlrSim` and against the shipping
  bootloader, with the real bundled image too. `test_blr_flasher.py` 41 (4 new); the EPS's frozen tests unmodified.
* **The hardware record** (docs): this entry and GATEWAY-UPDATE §13 cited the firmware's `BLR-HANDOFF.md` for the live
  install, which it does not have at `d4b974b`; they now say where each line comes from, and add the sense line.
* **B0.2, B0.3 and B2.2** (docs) were missing from the skipped list; B2.2 is the firmware's condition for a coil on
  J1-5 (above).
* **Live offered over shadow** (no change, the owner's call): stated above and in GATEWAY-UPDATE §13.

Commits: sunnypilot `12da2b2f4` (the merge), `d50dc1ddc` (the bundle), `b691c0f4b` (ty), `3c5ca856b` (docs), and
from the review `7d24b8d5e` (the second knock) and its docs commit; opendbc `b44473bf`.
`blr`'s own: `3e059dd8d` (the EPS wire transcript frozen first), `12825fedf`, `e1c4c4365`, `1809869ec`, `62ea8c6cc`
and the integration and review commits up to `3fc431b05`; opendbc `f0a5284a`, `8d6546be`.

---

## 2026-10-20 — push10: round 8, KTuner coexistence and the 'now' flash in one update (board `883a3cd1` unchanged)

The owner, 2026-10-20: "Keep it all in main btw I don't want to bother installing and testing. Different branches", and,
offered a push as soon as all three were reviewed and merged with every test passing: "Push when ready (Recommended)".
So push10 is three features in one update to master. Each was built on push9 (`nsw-live` `55d9562b6`) in a branch of
its own, reviewed there twice by independent agents and fixed: round 8 (`round8` `9e0f11e80`), KTuner (`ktuner`
`0c8f364b8`) and sla-flash (`sla-flash` `3931db219`). They are merged into `push10` in that order, round 8 (the largest)
first; opendbc `push10` (`7f34fcde`) is `dc7f1e7d` with opendbc's `round8` (`1c3e53ad`) and `sla-flash` (`f8e1dc09`)
merged. **Not driven yet.**

* **The board image does not change.** `eps_lkas_appslot.bin` is the same blob as push9's: board `883a3cd1`, 49,740
  bytes, SHA-256 `0753b9f6c4e18d1340ce0b5ce40f9ae5344ba8917caa7be557f18635a978de78`, so the gateway page has nothing to
  install. The panda stays `74a0adce` and is not reflashed. The BLR brake-lamp board (branch `blr`) is not part of it.
* **Not edited by any of the three:** the stock-ACC stand-down (`SCM_BUTTONS` `MAIN_ON = 0`) and stock ACC mode,
  CMBS/AEB and panda safety. KTuner is armed in both car modes (pandad's `ELESYS_PARAM_BITS` is bit 32 or bit 64, and
  `diag_tool_guard.armed_for()` does not exclude stock ACC mode), so while a tool talks parked, or after a car-bus
  bus-off, either mode (safety 36 or 68) is held at its start-up `elm327` or left for `noOutput`: by design, the car
  fully stock (`docs/fork/CAR-HONDA-ACCORD-9G-AU.md` 16.2). Replayed below on route 143, which has neither, in both
  modes.

### What is in it

* **Round 8** (its section below). The owner chose, on 2026-10-19, six of the analysis's ten proposals: "Ramp after gas
  lift-off", "Softer stop", "No windup at full brake", "Build it, test hard first", "Learner floor 0.875 -> 1.10" and
  "Steering logging v2".
  * The plan ramps back in, at most 1.5 m/s^3 for 1.5 s, after a gas lift-off - not after an engagement, and not behind
    a lead braking harder than -2.0 m/s^2 or a plan or MPC trajectory under -2.0. The review's closed-loop sim: 0 new
    collisions in 192 hard-braking-lead scenarios (11 as first built); open loop it binds on the same 20 lift-offs of
    13d-143, frame for frame.
  * The soft stop's cap 125 -> 105 counts: decel at the stop a median 0.70 -> 0.58 m/s^2 (closed loop), the snap only
    about 3% smaller (4.78 -> 4.64 m/s^3), one stop in ten marginally harsher (13d t=380.8).
  * The longitudinal PID's floor -4.0 -> -3.2, lowered on a climb by g*sin(pitch) and never below -4.0: full brake on
    every grade (254 counts at 0-12%). On 13d-143 only 143 t=172.04-174.69 changes (265 frames, nothing on the wire).
  * radard: where it fell back to the camera's lead, a stationary track the camera's far (>= 50 m), confident lead
    confirms for 0.3 s stands for it, unless a moving track is near the camera's lead; off in stock ACC mode and
    without openpilot longitudinal. 143: -1.5 m/s^2 0.55 s earlier; 69 routes: no new FCW. **Offered on condition:**
    13e/13f have qlogs only and could not be replayed.
  * torqued's factor floor on this car 0.875 -> 1.10 (nothing resets; it slides up over about 20 min onroad).
  * latsplit v2: torqued's fit by hands x speed, logging only (`lateralTorqueParameters` identical on 7 drives).
* **KTuner** (its section below). After routes 144, 145 and 147: "the last two where I'm parked OP errored ... it cause
  acc and cmbs ... and constantly for a split second airbag light error". The owner chose both fixes: fix 1 as "an
  on-screen note", fix 2 "openpilot off until restart", on a bus-off only.
  * Fix 1 (card): a diagnostic tool's requests on the car bus while parked keep the car stock - at key-on card holds
    its first `controls_update`, so the panda stays in its start-up `elm327`; later `DiagToolStock` makes pandad leave
    the car mode. Back by itself after 10 s of quiet in P (30 s, then 60 s, for a tool back within 2 minutes). 144,
    145 and 147 are stock from the first parked carState; 143 and b5 never; no frame qualified on 189 normal routes.
  * Fix 2 (pandad): a car-bus bus-off puts the car stock in the same poll, until the key is switched off. 144, 145,
    147, db and dc latch, 0.0-0.3 s after the first car-mode poll; 143 and 129 never; of 194 route exports only
    those five.
  * On screen: "Diagnostic Tool Connected / openpilot paused, car is stock"; "Car Bus Error / car is stock, openpilot
    off until restart" with one chime, or "TAKE CONTROL IMMEDIATELY / Car Bus Error: Car Is Stock" if engaged.
* **sla-flash** (its section below). After the push9 drives: "I don't like the speed limit how setting it changes it
  to one different of speed than it swaps once you past 50m if you press early". He chose "Hold it and flash" and
  "Comma screen and dash".
  * A press at 'now' moves nothing; the coming limit flashes on the comma card (0.4 s lit, 0.2 s dim) and in the
    cluster (openpilot's own `0x30C` `CRUISE_SPEED`, 4 frames N / 2 blank, the Elesys radar's own rhythm) until it
    comes into force, and then the set speed changes once, straight to it. An arm lasts 12 s at most.
  * Replays: all 10 'now' arms of 134, 137, 13d, 141, 142 and 143 hold and change the set speed once (141's phantom
    lapses with nothing to undo), the `0x30C` flash in the exact 4/2 pattern; without a press the new code equals the
    logged build on every set speed, SLA state and `0x30C` frame of 12 routes.

### Where the three meet

* **They share no code path.** Round 8 is the planner, controlsd's PID floor, radard, torqued and opendbc's soft stop;
  KTuner is card's guard, pandad and selfdrived's alerts; sla-flash is card's cruise, the speed-limit planner, the HUD,
  `controlsd_ext.py` and opendbc's `0x30C` send. Files two of them touch: `card.py` (KTuner's guard and sla-flash's
  report, separate hunks), `custom.capnp`, opendbc's `carcontroller.py` (round 8's comment on the crawl run, sla-flash's
  `ACC_HUD` send) and `test_elesys.py`, and the docs.
* **cereal ordinals do not collide:** KTuner takes `OnroadEventSP.EventName` `@33`-`@36`; sla-flash
  `LongitudinalPlanSP.SpeedLimit.Assist` `@5`-`@12`, `CarStateSP.speedLimitNow @5` and `CarControlSP.speedLimitNowFlash
  @6`; round 8 adds none. (`blr`'s `CarStateSP.brakeLampRelay` must now take `@6`: docs/fork/README.md.)
* **While the car is stock on purpose (KTuner) nothing of round 8 or sla-flash reaches the car:** the panda is in
  `noOutput` or its start-up `elm327`, so no openpilot frame goes out - `0x30C`'s flash and `0x1FA`'s soft stop
  included. Fix 1 only ever enters parked with nothing engaged, and a 'now' window never offers a key with openpilot
  disengaged; fix 2 at speed is a disengagement, and a disengagement disarms a held press (`armEnd` off).
* The `0x30C` flash (sla-flash) and the soft stop's cap (round 8) are different frames: in the replay below only
  `0x1FA` differs, and only in the stopping state.

### push10: the merge, the gates and the replays

* **Conflicts only in the docs, each side kept:** `CHANGELOG-elesys.md`, where all three had written a section 22
  (round 8 is 22, KTuner 23, sla-flash 24); this changelog (one entry now); the file tables of the CAR doc and the fork
  README. And the `opendbc_repo` gitlink, round8 `1c3e53ad` against sla-flash `f8e1dc09`, resolved to opendbc's own
  merge of both (no conflict there). The code merged without a conflict: after the three merges every code file was the
  branch's own byte for byte, except `card.py` and `custom.capnp`, which are exactly KTuner's with sla-flash's patch
  applied.
* **One test needed the merge:** sla-flash's `test_speed_limit_now_wiring` runs the real `Car.state_update` on a bare
  `Car`, and on push10 `state_update` also runs KTuner's guard (`'Car' object has no attribute 'diag_guard'`, 2
  errors); the rig now gives it the real `DiagToolGuard`, armed for this car (test only). opendbc `7f34fcde` drops a
  `ty: ignore` that sla-flash's new test did not need.
* **Gates:** `scons -j16` clean; the full suite (`tools/test_runner.py -j 12`) 2882 passed, 46 skipped, 1 xfailed
  (the first run, on the merges alone: 2880 passed and the 2 errors above; nothing failed under load, and locationd, the
  livestream session and logmessaged pass alone too, 65 + 4); each branch's own test files on the merge: round 8 115
  passed, KTuner 131 (with `test_native.py`'s 5: `test_car_bus_guard` and `test_pandad_stock` run, not skipped),
  sla-flash 280; opendbc's suite 10,321 tests OK (1,272 skipped); ruff clean on both; ty the same 4 diagnostics on
  `openpilot` as `nsw-live`, in the same files and at the same lines except `card.py`'s, two lines lower (132 -> 134,
  under KTuner's and sla-flash's imports; run with `PYTHONPATH` on each tree), and on opendbc the same 5 as
  `dc7f1e7d`; codespell no new hits (`scripts/lint/lint.sh`'s file set: 34 hits, the same 34 as `nsw-live`; the changed
  docs and opendbc files: none new); the repo's lint (`ruff`, indentation, files over 120 KB - none added, the largest
  added file 75,785 bytes -, shebangs, nomerge) passes; `compile_settings_ui --check` clean; no file mode changed; no
  `params_keys.h` duplicate.
* **[R] KTuner's card replay of route 143** (process replay, 90,314 `sendcan` messages), push10's `card.py` against
  `nsw-live`'s and `sla-flash`'s in the push10 tree: identical in the stand-down (safety 36: 221,271 frames, `sendcan`
  `15965bfe…`, `carState` `0a122d13…`) and in stock ACC mode (68: 99,346 frames, `ceea515c…`, `5e33815c…`) - the same
  digests KTuner recorded against `nsw-live`.
* **[R] Round 8's open-loop `CarInterface` replay of 13d, 141, 142 and 143**, push9 (`nsw-live` with opendbc
  `dc7f1e7d`) against push10 (506,468 control steps, 1,240,852 frames): every frame identical - `0x0E4`, `0x1A6` (the
  stand-down), `0x200`, `0x30C`, `0x500` - except `0x1FA` on 754 steps, all in the stopping state of the 10 stops,
  at most 20 counts lower, with the same `hondastop` reasons; stock ACC mode identical on all four (557,116 frames).
  The same numbers as round 8's own integration replay.
* **[R] sla-flash's 'now' replays** (`scratchpad/slaflash/REPLAYS.md`, closed loop on 12 routes) re-run on push10: every
  per-route result byte-identical to sla-flash's own run after its review fixes; all 10 arms PASS; unexplained
  intervals 0 on every route.

### Round 8: the lift-off ramp, a softer stop, the PID floor, a stopped car at long range, the steering floor, latsplit v2

Branch `round8` (`9e0f11e80`): sunnypilot on `55d9562b6` (push9), opendbc branch `round8` (`1c3e53ad`) on `dc7f1e7d`;
merged into push10. The board is unchanged (`883a3cd1`). From the analysis of drives 13d-143 (17-19 Oct, push9; full
rlogs for 13d, 141, 142 and 143, qlogs only for 13e and 13f). The owner chose, on 2026-10-19, six of its ten proposals: "Ramp after gas
lift-off", "Softer stop", "No windup at full brake", "Build it, test hard first" (the long-range stopped car, offered
only if it passed the clutter set), "Learner floor 0.875 -> 1.10" and "Steering logging v2". Not chosen and not built:
the S-mode engine-brake allowance, the softer launch cap, DEC, and the radar matching changes R1 and R3 on their own
(proposal 3 did not need R1, so R1 is not in it). Unchanged by all of it: the stock-ACC stand-down (`SCM_BUTTONS`
`MAIN_ON = 0`) and stock ACC mode, CMBS/AEB, panda safety, pump rule C1b, the brake learner, the D brake law and the
aero-credit ramp. Design and identifiers: `docs/fork/CAR-HONDA-ACCORD-9G-AU.md` 2.4, 5.3, 7.8, 7.12, 9.3 and 10.8.

Labels as in the analysis: [M] measured in the logs, [R] replayed on the logged inputs (open loop unless it says closed
loop), [I] inferred.

#### 1. The plan ramps in after a gas override (planner, `reentry_ramp.py`; proposal 2)

* **What.** For 1.5 s after the gas override ends (the gas pressed within the last 0.5 s; since the round 8 review an
  engagement is upstream's), the published plan may fall at most 1.5 m/s^3, from min(aEgo, 0) on the first frame back
  (starting from the last published plan would not help: it is often already -1.6 while the foot is on the gas). It
  only ever raises the plan. It ends for that re-entry, passing the plan as it is, on the planner's FCW, the MPC's
  crash flag, or an MPC plan under -2.0 - and since the review also on the MPC's trajectory under -2.0 within 2.5 s,
  on any plan under -2.0 (e2e too), or on a lead braking harder than -2.0 (aLeadK). **Added beyond the proposal:** it
  arms only at 3 m/s or faster, the range the 92 measured re-entries covered; and the review's three extra exceptions,
  without which the proposal's three let a hard-braking lead turn near-misses into collisions (below). HONDA_ELESYS
  with openpilot longitudinal only; stock ACC mode and every other car get upstream's plan. One `reentryramp end= t= v=
  a0= plan0= short= frames=` line per re-entry where it bound.
* **[R] Replay, the planner on 13d/141/142/143** (fidelity: 92-97% of frames within 0.01 of the logged plan): the 92
  re-entries of the analysis; the ramp bound on 26.
  * 141 t=207.8 (Sun 15:52:07): the plan stepped -0.18 -> -1.59 in one frame; it now ramps at 1.5 m/s^3 and meets the
    plan 0.9 s later. 141 t=206.4 (15:52:06): the steepest half-second fall -2.4 -> -1.5 m/s^3.
  * The exceptions fired as designed: an MPC plan under -2.0 at 141 t=1784.4; the driver's brake at 142 t=1243.1.
  * Untouched elsewhere (integration check, 8 routes - 13d, 141, 142, 143, 10f, 113, 120, 121 - 187,206 planner
    frames against the same planner with the ramp off, upstream's code path): every frame before each route's first
    re-entry bit-identical (86-2,866 frames per route), `fcw` and `shouldStop` identical on every frame. After a
    re-entry where it bound, the MPC is warm-started from the ramped accel: up to 0.020 m/s^2 in the 2 s after the
    window (142), and beyond that at most 0.012 (13d), 0.006 (141) and 0.002 or less on the other six routes.
  * Cost: the median braking re-entry starts braking no later; the worst 0.18 s later, at most 0.34 m further by the
    end of the window.
* **[R] Felt jerk, closed loop through the real controller and the batch-3 car model** (m/s^3):

  | re-entry | logged | sim, today | sim, with the ramp |
  |---|---|---|---|
  | 141 16:18:22 | -3.86 | -3.10 | -2.44 |
  | 141 15:52:07 | -3.62 | -3.06 | -2.42 |
  | 141 15:52:06 | -1.87 | -1.94 | -1.04 |
  | 142 17:58:04 | -0.22 | -0.05 | -0.05 |

  **Short of the hoped-for -1.5 to -2.0 on the two worst.** What is left is the PID's integrator winding against the
  brake's lag on top of the ramp. Tried for information only, not built: a 1.0 m/s^3 ramp gives about -1.7, and also
  holding the integrator during the ramp about -2.0. 142 17:58:04 was an engagement, not a lift-off: the -3.63 the
  analysis gave it was the driver's own braking at t=1243.1 (and since the review the ramp leaves engagements alone).
* **Since the round 8 review** (the numbers above still hold: open loop on the logged radarState, the fixed ramp binds
  on the same 20 lift-offs of 13d-143 frame for frame, the three worst included, and no longer on 5 engagements -
  13d t=115.2 and 370.9, 141 t=226.9 and 668.5, 142 t=1242.5): [R] closed loop, the review's sim rerun (the real
  planner, LongControl, the tuner-on CarController and the batch-3 plant; the driver on the gas until the lift-off):
  behind a lead braking at -2 to -6 m/s^2 from 0.5 s before to 0.7 s after the lift-off (192 scenarios, 12-27 m/s,
  1.0-2.0 s gaps) 0 new collisions (11 as first built, at up to 3.3 m/s), the closest approach at worst 0.44 m shorter
  (6.10); 20 stopped-lead scenarios at most 0.29 m; 60 lift-offs closing on a slower lead at constant speed no
  collision either way, the gap they settle to up to 1.6 m shorter of 10-28 m. [R] Open loop on 55 routes (13d-143 and
  the review's 51): it binds on 496 lift-offs (542 re-entries as first built), 7 of them with leadOne's aLeadK under -1.5
  (10); the trajectory floor took out 129 t=744.5 and 751.7 (28 m/s, 26 m behind a slower car, up to 1.36 m/s^2 held
  back as first built).
* 13e/13f (qlogs, the plan at 2 Hz) cannot be replayed; on the logged plan the ramp would bind on 2 and 17 re-entries,
  by at most 0.28 and 0.43 m/s^2.

#### 2. Softer stop: the soft-stop cap 125 -> 105 counts (opendbc `elesys_stop.py`; proposal 5)

* **The pump is unchanged.** 105 stays above C1b's and v5's crawl threshold (100): min(c, 105) > 100 exactly when
  c > 100, so the crawl run pumps the same frames (a test walks every command 0-255), and the rise to the 189 hold is
  still more than `ELESYS_PUMP_BIG_RISE` over the cap. [R] In the sim every crawl frame above 100 counts pumped with
  either cap, and the rise to the hold still pumps.
* **Full brake is unchanged**: the cap acts only in the stopping state (143's full-brake window: 0 brake frames differ).
* **[M/I] Decel at the stop** (the 10 logged stops): while rolling at the cap it was a median 0.82 m/s^2 on the IMU;
  at 105 about 0.58, and entry to wheel-stop 0.80 -> 0.99 s (median). [R] Closed loop: 0.08-0.22 m/s^2 lower decel at
  the stop on the five stops where only the cap changes (median 0.70 -> 0.58); three unchanged.
* **[R] The snap is only about 3% smaller, not the ~25% the analysis expected** (corrected in the round 8 review): in
  the closed loop the jerk after wheel-stop is a median 4.78 -> 4.64 m/s^3.
* **The cost: one stop in ten becomes marginally harsher.** 13d t=380.8 already rolled 1.74 s at 125 with only
  0.35 m/s^2 at the cap; at 105 it has too little decel, its escape changes from `settle` to `weak`, and the old brake
  ramp it is handed to gives 4.54 against 4.49 m/s^3. (141 t=234.7, listed with it as first written, escapes by
  `max_roll` at either cap and comes out softer: 4.56 -> 4.35, decel 0.49 -> 0.31.) Lengthening the 1.9 s escape timer
  (`SOFT_STOP_MAX_ROLL`) would be the fix; it is the owner's call and not built. Road check: the `hondastop rise=`
  reason on every stop (`weak`, or `max_roll` while rolling, is that case), decel at the IMU-confirmed stop (target
  median <= 0.6), the gap at the stop (>= 3.5 m).
* The bound: the rise from 105 to 189 takes about 0.34 s, the ceiling is gone 0.60 s after the rise starts, nothing of
  it is left 2.50 s after entry (2.42 at 125).

#### 3. No windup at full brake: the PID floor -4.0 -> -3.2 (opendbc `interface.py`; proposal 9)

* `get_pid_accel_limits()` returns -3.2 on HONDA_ELESYS outside stock ACC mode; `NIDEC_ACCEL_MIN` (-4.0) everywhere
  else. On the level -3.2 is still full brake (that starts at -2.6 net).
* **On a climb, since the round 8 review.** The tuner's pitch feedforward is added after the PID and takes braking back
  on a climb, so the flat -3.2 cut full brake from about 6%: held at the floor, the real CarController gave 234 / 224 /
  205 / 186 of 254 counts at 7 / 8 / 10 / 12% (17 m/s). controlsd now lowers the floor by the climb's g*sin(pitch),
  from the pose it hands the tuner, never below -4.0 and -4.0 without a pose: full brake as with -4.0 on every grade
  (254 at 0-12%, a test). Climbs over 6% were 0.62% of engaged time above 5 m/s on 14 routes.
* [R] The real controller on every engaged frame of 13d, 141, 142 and 143 (median error against the logged output
  0.0005 m/s^2): one stretch changes, 143 t=172.04-174.69 (265 frames; a slight downhill), where the integrator stops at
  -0.81 instead of -1.33. The brake was at full on every one of those frames either way, and the driver braked at
  174.68, so nothing changed on the wire. Not one frame changes on 13d, 141 or 142. The grade-aware floor from the logged
  pitch changes the same 265 frames and none on 13d, 141, 142, 10f, 129, 12a or 137, and on no frame of the eight brakes
  less than -4.0 with the climb's term added back.

#### 4. A stopped car at long range the camera reads as moving (radard; proposal 3) - **included, on condition: 13e/13f could not be replayed**

* **The rule** (`elesys_radar_guard.long_range_track()`, HONDA_ELESYS, leadOne only): only on a frame where radard has
  fallen back to the camera's lead, a stationary track (|vLead| < 1.5 m/s) within 20% of the camera's range and 1 m of
  its lateral position, with the camera's filtered prob >= 0.9, its range >= 50 m and the car above 5 m/s, once the same
  track has held 6 frames (0.3 s), stands for the lead; a frame where radard matched that track itself continues the
  run. It bypasses upstream's `vel_sane` and the guard's tolerance for that case only. R1 (sane-first matching) is not
  needed and is not bundled. **Since the round 8 review:** a frame with a moving track (raw vLead above 3 m/s) within
  30% of the camera's range and 1.5 m of its side takes nothing and breaks the run, and the rule runs only with
  openpilot longitudinal and stock ACC mode off (the ramp's gate).
* **[R] 143** (RadarInterface, radard and the planner, open loop): it fires at t=169.13 (Mon 00:46:04), on track 272 at
  82.6 m.

  | plan reaches | push9 | round 8 | earlier by |
  |---|---|---|---|
  | -1.0 m/s^2 | t=170.13 | t=169.73 | 0.40 s |
  | -1.5 m/s^2 | t=170.68 | t=170.13 | 0.55 s |
  | -1.8 m/s^2 | t=170.98 | t=170.88 | 0.10 s |
  | -2.0 m/s^2 | t=171.18 | t=171.28 | -0.10 s |

  At most 0.54 m/s^2 firmer. **Short of the ~0.7 s expected**: that figure assumed the radar's speed was trusted from
  t=168.3, and this rule cannot start until the camera's prob reaches 0.9 at t=168.88. **And -2.0 comes 0.10 s later**
  (left out as first written): the camera's range jitters, the run breaks twice (t=170.13, 170.58) and radard falls back
  to the camera's moving lead for 3 frames each time, the plan holding -1.55 and -1.70 to -1.74 there; from 171.2 it is
  at most 0.06 m/s^2 softer than push9, because the planner's own speed integrates its earlier, firmer plan while the
  replayed car keeps push9's speed (open loop). Holding the run through those breaks would widen the rule and is not
  built. [I] When the driver braked, the
  car would have been 0.4 m/s slower with 1.8 m more room; without him it would still have reached the stopped car, at
  about 2.7 m/s instead of about 4.5.
* **[R] The 14-route clutter set** (01, 06, 07, 08, 10, 14, c0, c8, c9, 10f, 113, 115, 120, 121; about 210 engaged
  min): **zero new engaged phantom brakes, no FCW**; plan dips per minute identical to push9 on every route. radard's
  lead changed on one route only: c0 t=254.5-256.0, engaged, 5 frames on the real stopped queue the car then stopped
  5 m behind, at most 0.10 m/s^2 firmer.
* **[R] The new drives, every firing:** 143 t=169.13-170.08, engaged, the stopped car; 141 t=1557.4, 6 frames, not
  engaged (the driver braking; a car 86-88 m ahead pulling away from a stop at 0.7-1.4 m/s, which push9 also took on
  some frames); 142 t=959.5 and 959.8, 3 frames, not engaged (a car stopped 72-77 m ahead that push9 took on alternate
  frames; it then drove off and was followed); 13d: none. **13e/13f have qlogs only, which carry no radar CAN, so
  they were not replayed** - only screened: a coarse check found 10 s and 1.8 s of engaged time where it could even
  have applied, the same range as the full-log drives (1.7-12.7 s), where it fired engaged only behind real stopped
  cars. The owner's condition named them, so the rule is offered on condition that their rlogs replay clean.
* **[R] Since the round 8 review: 69 routes** (the 14, the four, and the review's 51 - 1.42 M frames, 498 engaged min):
  with the veto radard's lead is identical, frame for frame, to the rule as first built on every route; the veto ends
  the only two engaged runs of 3 frames or more on a return the car then drove through: 0e1 t=887.18 (16 m/s, the
  car being followed 101 m ahead at 18 m/s against the camera's 79 m, a return at 74 m) and 08 t=946.0 (15 m/s, a
  return at 80 m, the moving car 26% beyond the camera's 73 m). At 6 frames each would have been a stopped car 74-80 m
  ahead: full brake. The rule fired engaged on one review route: d4 t=89.89-90.99, 22 frames, the plan at most -1.51
  for -0.98, on a vehicle crawling at 0.4-0.7 m/s 80 m ahead that then pulled away. No new FCW on any route.
* **[R] Without the fallback condition** it swapped a car it was following for a stationary return 8 times while
  engaged at 42-110 km/h; six planned -1.8 to -3.5 m/s^2 where push9 planned -1.2 to 0.0 (08 t=945.5, c8 t=615.0 and
  t=1157.8, c9 t=1104.6, 10f t=2068.2, 142 t=998.5), and c8 at 110 km/h raised an FCW. The analysis's "5-50 times per
  route" came from a prototype that also skipped the lateral check.
* Tests: 6 synthetic (each limit just inside and outside, the 0.3 s run, the fallback condition, leadTwo and other
  cars unchanged), 2 on logged frames (143's stopped car taken; c8/c9 following a moving car with a stationary return
  near it, unchanged), c0 updated for its 5 filled-in frames; a second fixture, 25.6 KB. Broken deliberately 12 ways:
  removing the fallback condition (in the guard or in radard) fails 4 tests each time, every limit change and the
  wrong lead fail too; the one edit that passed (dropping `fell_back` from the return line) changes nothing, because
  on those frames it returns the track radard already chose.

#### 5. The steering learner's floor 0.875 -> 1.10 (torqued, `torque_floor.py`; proposal 6)

* The window is 1.10-1.625 live (1.10-1.875 for the qlog estimator), the 1.25 prior unchanged. HONDA_ELESYS with
  torque tuning only; it only raises upstream's floor and never above the prior; under sunnypilot's relaxed toggle the
  0-2.5 window stands; if the module fails to import torqued keeps upstream's window.
* **Confirmed in the code: nothing resets.** The restore key is (fingerprint, tuning, friction prior, factor prior,
  `VERSION`), without the bounds, so the cache is restored as it is; a low raw estimate is clipped (`np.clip`), never
  reset (`reset()` runs only on a NaN estimate); the restored filtered value is not clipped, so it slides up at decay
  250, about 21 min of onroad time. Installed on the car's cached 0.909: about 1.00 after 13 min onroad, 1.05 after
  28, 1.09 after 61.
* **[R] The car's own raw estimates re-filtered through the new clip** (the method reproduces the logged filtered
  factor to 5e-5), installed before 13d: 13d 0.883 -> 0.997, 13e -> 1.075, 13f -> 1.095, 141 -> 1.099, 142 and 143
  1.100 (logged: 0.879, 0.876, 0.875, 0.879, 0.928, 0.909). The raw estimate was below 1.10 on every sample of all
  seven drives, so in town the factor sits on the floor; only highway driving lifts it. Through the real torqued
  (chained from 115, the cache carried between drives): 13d 0.8826 -> 0.9966, 1.0985 at the end of 143. Open loop: a
  higher factor commands less torque, which would move later points.

#### 6. latsplit v2, logging only (`lat_speed_split.py`; proposal 7)

* Points split by hands - the largest |`steeringTorque`| over torqued's own override window: off (< 300), on
  (300-1199), hard (>= 1200) - and speed (54-70, 70-90, 90+ km/h): 9 cells, each with the TLS moments, steer bins and
  the controller's integrator and roll term (only while both are fresh), all combining exactly across drives. Lines
  are tagged `commit=` `board=` `win=` and pooled by the report only within one build; v1 lines still read. The
  controller inputs come from a second, non-blocking SubMaster only this car creates; torqued's own is unchanged.
* **Proof it applies nothing:** `lateralTorqueParameters` identical with and without the shadow on every publish of 7
  replayed drives.
* [R] Pooled over 13d, 141, 142 and 143: hands-off share 11.5% / 5.1% / 6.2% (54-70 / 70-90 / 90+); factor hands-off
  against hands-on 1.261 / 0.741 at 54-70 and 1.236 / 1.052 at 70-90 (90+: 1.352 hands-on, 88 points hands-off); no
  point in `hard`. The hands-off share is above the analysis's 3-9% because torqued sees `carState` at 20 Hz and misses
  short touches.

#### Integration

* **[R] The real `CarInterface`, open loop on the logged CAN and carControl** of 13d, 141, 142 and 143 (506,468
  control steps, 1,240,852 frames), opendbc `round8` against `dc7f1e7d`: every frame identical - `0x0E4`, `0x1A6`
  (the stand-down), `0x200`, `0x30C`, `0x500` - except `0x1FA` on 754 steps, all inside the stopping state of the 10
  stops (13d 1, 141 2, 142 7), at most 20 counts lower (the cap), with the same `hondastop` reasons. **Stock ACC mode**
  (`HondaElesysStockAcc` through the real `_initialize_honda()`): every frame of all four routes identical (557,116
  frames; only `0x0E4` and `0x500` are sent). The planner's ramp is not built in stock ACC mode, and the PID floor is
  upstream's there. radard's long-range rule followed the clutter guard (HONDA_ELESYS in either mode) as first built;
  in stock ACC mode radarState reaches the CAN only through `0x500`, but the planner's FCW also reaches selfdrived's
  alert whenever openpilot is enabled, so **since the round 8 review the rule is off in stock ACC mode and without
  openpilot longitudinal** (the ramp's gate; a test replays 143 in stock ACC mode and gets the guard without the rule).
  The clutter guard itself stays on in stock ACC mode, as before round 8.
* Gates: `scons -j16`; the full sunnypilot suite (`tools/test_runner.py`, with `PYTHONPATH` on this tree) 2671 passed,
  45 skipped, 1 xfailed; opendbc's suite 10,310 tests OK (1,272 skipped); ruff clean on both; ty the same 4
  diagnostics as `nsw-live` on `openpilot` (and opendbc's own 5 as `dc7f1e7d`), at the same places; codespell no new
  hits; `compile_settings_ui --check` clean (no settings changed); the touched tests pass at every one of the round's
  commits.
* **Tests in a second worktree must run with `PYTHONPATH=$HOME/<tree>:$HOME/<tree>/opendbc_repo`**: the venv's
  editable installs map `openpilot` and `opendbc` to `~/sp-merge`, and without it `tools/test_runner.py` silently
  tests `~/sp-merge`'s code.

#### Round 8 review (2026-10-20)

Two independent safety reviews of `nsw-live..round8`; each finding was re-checked before anything changed, and every
fix has tests that fail on round 8 as first built (checked by loading the committed modules behind shims that only add
the new names). Replays and sims are the fix agent's own, with the reviewers' harnesses where they existed; the first
build's numbers were reproduced exactly before the fixes were measured.

* **The lift-off ramp delayed braking behind a hard-braking lead (review A, high) - confirmed, fixed.** Reproduced:
  11 of 192 sim near-misses became collisions. Fixed in section 1 (the lead, plan and trajectory exceptions): 0 new
  collisions. Comfort unchanged on 13d-143: with the planner in the loop the published plan differs from the first
  build only at the 5 engagements (where it is now upstream's) and in their MPC warm-start tails (at most 0.020 m/s^2);
  `fcw` and `shouldStop` identical on every frame.
* **The ramp armed on every engagement (review B) - confirmed, fixed:** only after the gas (0.5 s).
* **The PID floor cut full brake on climbs over ~6% (both) - confirmed, fixed:** grade-aware from controlsd's pitch,
  never below -4.0 (section 3).
* **"Fell back" did not mean "no radar car" (review A) - confirmed, fixed:** the moving-car veto (section 4); it ends
  the 0e1 near miss and a second one found on 08, and changes radard's lead on no frame of 69 routes against the rule
  as first built. 0e1 is a must-not-fire fixture.
* **The long-range rule ran in stock ACC mode (review A, low) - confirmed, fixed:** the ramp's gate.
* **Proposal 3's acceptance condition was only partly met (review B) - confirmed, not fixable here:** 13e/13f still have
  0 rlogs on disk (29 and 33 qlogs, checked 2026-10-20), and qlogs carry no radar CAN. The rule stays on the branch,
  documented as offered on condition that their rlogs replay clean; it is one commit plus the radard half of the review
  fix if the owner prefers it out until then.
* **The soft stop's docs overstated it (review B) - confirmed, docs fixed:** the snap is ~3% smaller (4.78 -> 4.64
  m/s^3), not ~25%; one stop in ten (13d t=380.8, settle -> weak) is marginally harsher, not two (141 t=234.7 comes out
  softer). Behavior unchanged.
* **The rule lets go of 143's car twice, and -2.0 comes 0.10 s later (review B) - confirmed, documented:** both
  reproduced exactly (section 4). Not changed: holding the run through the breaks would widen the rule, and the -2.0
  shift is an open-loop artifact of at most 0.06 m/s^2.
* **A doc splice in the CAR doc 5.3 "Test." paragraph (review B) - confirmed, fixed.**
* Review A's soft-stop residuals (info), the torqued floor and latsplit v2: no finding, nothing changed.
* Gates after the review fixes: `scons -j16` clean; the full sunnypilot suite (`tools/test_runner.py -j 12`, with
  `PYTHONPATH` on this tree) 2683 passed, 46 skipped, 1 xfailed (2671 / 45 / 1 as first built: the 12 new tests, and
  one more environment skip outside the touched tests; a second, verbose run had `test_logmessaged.test_big_log` fail
  once on log-file timing, and it passes alone); opendbc's suite 10,313 tests OK (1,272 skipped); ruff clean on both;
  ty the same 4 diagnostics on `openpilot` and 5 on opendbc as round 8 as first built, at the same places; codespell no
  new hits; `compile_settings_ui --check` clean. 18 deliberate breaks of the review fixes (8 in the ramp, 5 in the veto
  and its gate, 5 in the floor) each fail at least one test.

### KTuner and the comma together: stock while a diagnostic tool talks, stock after a car-bus bus-off

Branch `ktuner` (`0c8f364b8`, from `nsw-live` `55d9562b6`); merged into push10. KTuner changes **neither** opendbc nor
the panda: the panda stays `74a0adce` and is not reflashed by this update.

**What happened.** Routes 144, 145 and 147 (2026-10-19), parked, ignition on, KTuner datalogging the engine ECU over
the OBD port: "the last two where I'm parked OP errored ... it cause acc and cmbs ... and constantly for a split second
airbag light error". For the first 6.5-9 s of each start the panda sat in its start-up `elm327` (harness relay closed,
the comma sending nothing) and KTuner and the car shared the bus with **zero** errors. The moment it switched to
`hondaNidec` (relay open at the radar, the comma transmitting) its car-bus transmissions failed (`bit1Error`), TEC 113
at +0.19 s, bus-off at +0.29 s on 144 (on 145 the core went silent at +3.6 s), and its car-bus core stayed dead for the rest of the route:
"CAN Bus Disconnected", and the radar - which in that mode reaches the car only through the panda - cut off, hence the
ACC/CMBS lamps (the SRS flicker is inferred: the error frames of the recovery attempts). Two earlier parked sessions on
2026-09-16 are the same failure: `dc` (a scan tool) and `db`, which had no tool traffic on the bus at all. Why the
comma's frames fail with KTuner on the bus (KTuner rejecting them, stub reflections, the sample point) is not settled.

**The owner chose both fixes.** Full design and data: `docs/fork/CAR-HONDA-ACCORD-9G-AU.md` section 16.

* **Fix 1 - a diagnostic tool talking on the car bus while parked: stay stock.** card
  (`sunnypilot/selfdrive/car/diag_tool_guard.py`) watches for tester **requests** received from another node on the car
  bus (src 0 exactly: `0x18DA/0x18DB` with a tester source address, or `0x7DF`/`0x7E0-0x7E7`; never a response, never
  our own query's echo or its copy through the relay, never the board's `0x700-0x71F` or BLR's `0x620-0x62F`). Two
  within a second, parked (CAN valid, P, standstill) with nothing engaged, and the car stays stock:
  * at key-on card holds its **first** `controls_update` (no `CI.init`, no `ControlsReady`), so the panda simply stays
    in the start-up `elm327` - exactly the state KTuner coexisted with on every route;
  * later in a drive card writes `DiagToolStock` and pandad leaves the car mode for `noOutput` (relay closed);
  * it resumes **by itself** 10 s after the last request - counted only while the car bus is heard, so a dead bus is
    never "quiet" - and only in P at a standstill. The release is the normal start (`0xdf`, `0xdc`, the same 36 or 68).
    A tool that comes back within 2 minutes of a release (one that polls slowly) needs 30 s of quiet the next time,
    then 60 s, so it cannot switch the relay every few seconds.
* **Fix 2 - the car bus went bus-off: stock at once, until the key is turned off.** pandad
  (`selfdrive/pandad/car_bus_guard.h`), in the poll that sees it, on the car-side core only (2 with a flipped
  harness), while the panda is in this car's mode (hondaNidec, param bit 32 or 64): `busOffCnt` rose since the last
  poll, or `busOff` - bus-off only, as chosen. It forces `noOutput` in that same poll - relay closed, so the radar is
  back on the car's wire, and `can_init_all()` restarts the stuck core - writes `CarBusOffStock` (non-blocking), and
  stays out of the car mode until the key is switched off (the ignition off AND pandad offroad; a pandad restart
  re-reads the param, so it stays out too). db shows why it latches: the storm comes back with no tool traffic at all.
  It does not latch on a poll in which fix 1 is already taking the car out of its mode.
* **"Stock" is always a mode change, never the stand-down.** The ELESYS `SCM_BUTTONS` stand-down (MAIN_ON=0) and stock
  ACC mode (param 68) are not edited at all; while the relay is closed they are simply not what is on the wire.

**What you'll see** (selfdrived, `sunnypilot/selfdrive/selfdrived/car_stock_alert.py`; events `diagnosticToolStock
@33`, `carBusOffStock @34`, `carBusOffAnnounce @35`, `carBusOffDisengage @36`):

| | screen | sound |
|---|---|---|
| KTuner at key-on | "Diagnostic Tool Connected / openpilot paused, car is stock" | none |
| an engage press meanwhile (in D) | "Diagnostic Tool Connected / openpilot unavailable" (in P the car's own "Gear not D" may show instead - also a refusal) | refuse |
| the tool quiet for 10 s in P | the note goes; openpilot available as after any start | none |
| bus-off, parked (or stopped with MADS paused) | "Car Bus Error / car is stock, openpilot off until restart" | one chime |
| bus-off while engaged, or while moving with MADS paused (on the brake, or the board's override pause) | "TAKE CONTROL IMMEDIATELY / Car Bus Error: Car Is Stock", then the banner | one warning |

"CAN Bus Disconnected: Likely Faulty Cable" no longer appears after a bus-off. Upstream's `controlsMismatch`, which a
stock panda would otherwise raise (and which knocked a paused MADS to disabled with a critical alarm), is replaced by
the refusal `carNotReady` only while nothing is engaged, every panda is in `noOutput`/`elm327`, and there is a reason
(or a sub-second edge); any other mismatch is upstream's, unchanged. FCW and stock AEB still take the screen.

**After a bus-off at speed the board keeps steering manual until key-off** if it had already taken over (it has no
hand-back, board `HANDOFF.md` decision 2); ACC, CMBS and AEB are the car's own again. With KTuner at key-on the board
never takes over, so the car is fully stock, LKAS included.

**Evidence** (replays on the owner's routes; fixtures under 120 KB each):

* Fix 1 on every frame of the full-rate rlogs: **143** (normal start, whole 15-min drive) and **b5** (openpilot's own FW
  query): never stock. **144** (whole route), **145**, **147**: stock from the first parked carState (3.47 s, 3.18 s,
  2.57 s), 5.5-5.9 s before the logged first `controls_update`, held to the end. **dc**: stock 0.33 s before the
  logged first `controls_update`. **db**: never (it is fix 2's). On 189 normal routes (51.5 h) no frame ever qualified.
* Fix 2, the shipping C++ header driven over every 10 Hz pandaState: **143** and **129** (3551 s) never latch; **144,
  145, 147, db, dc** latch on the first poll the rule holds, 0.0-0.3 s after the first car-mode poll, and stay latched
  through the route's last (key-off) poll. Over all 194 route exports (131 with car-mode polls, 38 h) only those five
  latch.
* **Byte-identical where nothing triggers:** card replayed over all of route 143 (process replay, 90,314 `sendcan`
  messages) gives the same `sendcan` bytes and `carState` as `nsw-live`, in the stand-down (safety 36) **and** in
  stock ACC mode (68). `controls_update`, `setSafetyMode()` and `fetchCarParams()` are hash-pinned to `nsw-live`.

**Review fixes (2026-10-20, two independent reviews).**

* **Key-off after a bus-off latch put the car mode back for one poll** (both reviews; reproduced against the real
  `pandad.cc`). On the first ignition-off poll pandad is still onroad (hardwared learns the ignition from that very
  poll), the latch cleared there, and `configureSafetyMode()` sent `hondaNidec` 36 for up to 100 ms: two relay clicks,
  card's frames on the bus, a false "leaving stock" in the log, at every key-off after a latch. Now the latch clears
  only when the ignition is off **and** pandad is offroad (a one-poll ignition dropout keeps it, and pandad puts
  `CarBusOffStock` back if the manager's ignition-on edge cleared it meanwhile), and `configureSafetyMode()` never
  sets a car mode on a poll that read the ignition off - which also covers fix 1 releasing on the key-off poll and
  upstream's own key-off-while-fingerprinting edge.
* **Fix 2 no longer latches in the poll fix 1 is already acting in** (a tool plugged in mid-session while parked):
  fix 1 owns that episode, and fix 2 judges again once fix 1 has put the car mode back.
* **Bus-off only** (the owner's words): the TEC >= 128 (error-passive) term is gone. It is recoverable, still
  forwards, and caught dc and 147 only 0.1 s sooner; it would have switched the relay under a live stock ACC in stock
  ACC mode on a recoverable error.
* **Fix 1 back-off:** a tool polling every 11 s switched the relay 21 times in two minutes (1 s of car mode in every
  11, each into the tool's bus); now 3. The quiet needed grows 10 s, 30 s, 60 s for a tool back within 2 minutes of a
  release, and starts at 10 s again after that.
* **A MADS paused while moving** (on the brake, or the board's override pause) now counts as engaged for a bus-off:
  upstream's critical disengagement, with our text, instead of one chime and a refusal when the brake comes off. A
  diagnostic tool's note is unchanged (fix 1 only ever enters parked).
* Tests that would have missed these: pandad's stock sequence is now RUN, not only read - the new native
  `selfdrive/pandad/tests/test_pandad_stock` links the real `pandad.cc` and `panda_safety.cc` against a fake panda and
  drives `process_panda_safety()`, pandad_run's exact 10 Hz pass (now one function), through eleven scenarios; both
  native tests are in `test_native.py`. The fix-1 replay fixtures now keep every src-0 frame in 0x600-0x7FF and every
  29-bit frame (two per id per second), chosen without the request rule, so a detector that counted the board's ids
  or the ECUs' answers fails on route 143. A header that does not compile now fails `test_car_bus_guard.py` instead of
  skipping it. 18 mutations of the fixes, all caught.

Tests: 126 new (`test_diag_tool_guard.py` 38, `test_card_diag_hook.py` 10, `test_diag_tool_guard_replay.py` 8,
`test_car_bus_guard.py` 16, `test_stock_wiring.py` 17, `test_car_stock_alert.py` 37) plus the native
`selfdrive/pandad/tests/test_car_bus_guard` and `test_pandad_stock`. Not driven yet: the checks for the first drives
are in section 16.10 of the car document.

### sla-flash: a press at 'now' holds, flashes, and sets the limit once

Branch `sla-flash` (`3931db219`; opendbc `sla-flash` `f8e1dc09`), on `nsw-live` `55d9562b6`; merged into push10.

The owner after the push9 drives (2026-10-19): "I don't like the speed limit how setting it changes it to one different
of speed than it swaps once you past 50m if you press early". push9's press at 'now' was also its ordinary 1 km/h
step, so the set speed changed twice - the step at the press, the limit at the sign: 7 of the 10 push9 'now' windows
(13d-143), and in the 2 phantoms he undid the step by hand (13f 326.35, 141 236.62). He chose "Hold it and flash" and
"Comma screen and dash":

* **The press moves nothing.** card takes it - its first action (a short press's release, a long press's first 0.5 s
  step) on the key the planner offers at 'now' (`longitudinalPlanSP.speedLimit.assist.nowKey`, with every Speed Limit
  Assist guard push9's press had) - and reports it (`carStateSP.speedLimitNow`); the planner arms exactly what card
  reports (never a limit already in force). The rest of that press and the same key again while armed are swallowed
  too. When the limit comes into force the set speed changes once, straight to it. The other key is its ordinary step
  and disarms; a walk begun before 'now' is left alone; a phantom lapses 2.5 s after 'now' with nothing to undo.
* **The comma card flashes the coming limit's number** while the press is held - lit 0.4 s, dim (25 %) 0.2 s - with
  'sets 100 at sign' and no key; everything else on the card is solid, both styles; drawn from the planner's arm even
  after the look-ahead's hold has ended; it cross-fades into the stock MAX number at the take. The 'press - to set
  100' words now come from the planner's offer, so they show exactly when card would take the press.
* **The cluster flashes it too:** openpilot's own ACC_HUD `CRUISE_SPEED` = N for 4 frames, blank for 2 (the Elesys
  radar's own flash for a speed it is building up to), solid at the take (`CarControlSP.speedLimitNowFlash`; opendbc
  `CHANGELOG-elesys.md` 24). Only byte 3 and its checksum change; panda, carstate, the PCM, the board, the stand-down,
  stock ACC mode and CMBS/AEB are untouched.
* In 'now' the card's key no longer steps the set speed - a long press included, taken whole at its first 0.5 s step.
  A press holds until the limit is in force (0.4-4.1 s in the replays) or, for a phantom, 3 s past the sign plus
  2.5 s: about 8.5 s at 60 km/h, 11.5 s at 30 km/h, and never more than 12 s from the press (the cap, below). To slow
  more before the sign: brake, the other key, or wait. Logged for the next drive: `assist.armSeq` / `armEnd` (taken,
  lapsed, otherKey, walkedPast, off, cardOff, otherLimit, selfRaised, capped), `carControlSP.speedLimitNowFlash`,
  `sendcan 0x30C` byte 3 (`scratchpad/slaflash/nowlog.py` lists them per route).

Replays (card + selfdrived + plannerd closed loop on the logged inputs, NEW against the logged build; the old copy
reproduces the logged set speed on 13d/142/143 frame for frame, on 141 but 8 frames, on 134/137 but 6 - prompt
confirms a planner frame early or late, none at a 'now' press; `scratchpad/slaflash/REPLAYS.md`):

| route | press | NEW (sla-flash) | logged build | |
|---|---|---|---|---|
| 134 (push8) | 313.56 + | 50 held, 315.51 50->80 | 50->51, prompt, 80 | one change |
| 134 | 446.47 - | held, 447.54 ->60 | 79->78, prompt, 60 | one change |
| 134 | 716.34 + 717.66 + | held, 719.53 ->80 | 60->61->62, prompt, 80 | one change |
| 137 (push8) | 305.28 + | 61 held, 305.69 61->80 | 61->62, 305.73 80 | one change |
| 13d | 211.34 + 214.22 + | 60 held, 214.76 60->80 | 60->61->62->80 | one change |
| 13d | 601.91 - | 81 held, 602.83 81->80 | 81->80 at the press | one change, 0.9 s later |
| 141 | 231.90 -, phantom | 80 held, lapsed 235.90 | 80->79, then his walk | nothing to undo |
| 142 | 304.04 + / 479.00 - | held, 305.87 50->80 / 480.84 79->60 | a step, then the limit | one change each |
| 143 | 496.71 + | 60 held, 500.79 60->80 | 60->61->80 | one change |
| 13e, 13f (qlog) | 4 presses | listed: one change each; 13f's 326.35 - (his undo) is the other key | | listed |

In every arm the predicted 0x30C flashes from the first send after the press (about 0.1 s) to the take in the exact
4 / 2 pattern. Without a 'now' press NEW equals the logged build on every set speed, SLA state and 0x30C frame of all
12 routes (unexplained differences: 0).

Review fixes (two reviews; nothing on the wire changed):

* **The planner arms a report only on the offer it published last** - that limit on that key, an arm's own key only
  while that arm stands, never a limit in force. card's report is a frame or two behind the press, and three late
  reports armed what they should not: after a hand-over to a different limit (the cluster flashing 50 for 2.6 s on the
  prompt for a 70, or an arm for 50 under a 40 the press had confirmed), after a phantom's lapse (2.5 s more of
  flashing), and after a plannerd restart (card's old tally). Each is now a press spent with nothing moved.
* **An arm lasts at most 12 s from its press** (`ARM_MAX_S`, `armEnd` capped): at a crawl 'now' can open 15 s of
  travel before the sign, and the cluster flash would run past anything stock shows (8.6 s at most in 13 stock drives).
  'now' still open, the key is offered again; at the sign the prompt asks as before.
* **Tests that run the real hops:** card's `state_update` writing the report, plannerd's loop reading it, the planner
  publishing the arm (never the offer) as `armedSpeed`, controlsd flashing the arm only and only while the plan
  arrives, disengaging disarming, and the cluster going solid at a take that lands in the flash's dark phase. A
  mutation of each of those passed every test before.
* Known: on the stock-plus card the held set speed shows on neither display while armed (the card takes the MAX
  number's place and the cluster shows the target); the split card's MAX half shows it.

---

## 2026-10-13 — push9: the update screen, a press at 'now' sets the limit, board `883a3cd1`

After the first drives on push8 (routes 132-137) the owner asked for four things and chose each in chat:

* **The board update screen** ("countdown add that ... ign on no engine on? we can do that"). The 2026-10-12 update
  hummed: the flasher's own trace (emitted into route 134 at 3.41 s) shows the relays went to stock wiring at the knock
  and the session then held 8 s with no data - the engine's 3rd-order firing vibration in the column FELL in that hold
  (0.95 against 1.35 before) - and rose about 2.5x from the erase on, through the copy, with no data on the bus and no
  hand on the wheel. The EPS was never commanded and logged no fault. Same step as the 2026-09-23 updates. So:
  * **A gate before anything is sent:** ignition on (panda), stationary (`0x158`, as before), engine off (`0x17C`
    ENGINE_RPM median under 400 over the first second, and again at the end of the baseline). Engine running:
    "Turn the engine off - leave the ignition on - then update". No `0x17C` at all (the bench) is logged and allowed.
  * **The stages on screen** (`mici/layouts/board.py`, params `EpsLkasFlashPhase` / `EpsLkasFlashCancel`): check,
    baseline, "relays to stock wiring" (the knock), a **5-second countdown "relays in stock - updating in 5..1"** (the
    old 8 s hold, now 5 s; INFO keep-alive pings at 2 s and 4 s inside the bootloader's 10 s), erase, write %, install,
    restart, done / failed.
  * **Cancel** in check, baseline and the countdown. In the countdown it is ABORT: BEGIN was never sent, bank 2 is
    untouched, the bootloader jumps back to the image it has. No Cancel from the erase on.
  * The trace adds `0x70B` (STATE/REASON in `pre` and `post`) and the census no longer counts `0x712-0x71F` as ours.
  * **Nothing new reaches the board**: the frames on the wire are the ones every bootloader since the first one
    understands, so the board in the car updates exactly as before.
* **A press during 'now' is the confirm** (see `docs/fork/CAR-HONDA-ACCORD-9G-AU.md` 11.3 and
  `speed_limit/now_confirm.py`). 'now' meant the limit was under 50 m away, not in force; the prompt opened 4.0-4.4 s
  later and a press in between was a 1 km/h step. Now a + or - release at 'now', the coming limit's way, engaged, SLA
  active or inactive, arms exactly that limit; when it comes into force SLA goes straight to active and card sets it.
  The card says "press - to set N" (or "+") instead of 'now' while a press would count. Replays (planner re-run on
  the logged inputs, NEW against OLD):
  * 137: 1 frame differs, 305.68 (the press at 305.16 armed 80: NEW goes straight to active where OLD showed
    preActive for one frame before that press's 0.5 s hold happened to confirm it).
  * 134: 69 frames differ, all after the 'now' presses at 313.60 (80), 446.50 (60) and 716.37/717.71 (80) - SLA goes
    active with the new limit when it comes into force instead of waiting in preActive for a second press. The phantom
    'now' windows (304.52-308.52 and 674.56-678.49) had no press and set nothing; 812.76 (a '-' while disengaged)
    armed nothing.
  * 136: 0 frames differ.
* **Board `883a3cd1`** (board `HANDOFF.md` 0p):
  * **The cluster alarms when the board is pinned at its ceiling with no hand**: once per ceiling run, 1.5 s past the
    300 ms debounce, even inside the 10 s quiet period. Only an alarm that started at or after the run's own start
    counts as the run's alarm (an unrelated one already sounding - driver monitoring, `op_saturated`, LDW - cannot
    use it up), and a single 10 ms dip below 90% starts a new run, on purpose. Route 137's second curve (645.9-649.6 at 160 counts, 52 km/h,
    1.1 m drift, openpilot's own alert at 648.95) was silent because curve A's alarm had ended 6.3 s earlier. 24-route
    replay: 33 alarms -> 34 (137 at 647.57; 12a's moves from 1414.11 to 1407.10); d1's 145.26 double chime does not
    come back. `hud_test` section 14.
  * **After a knock the board is stock until the comma is heard**: the knock clears the key cycle's "K2 taken" bit, so
    the image the bootloader starts waits like a key-on instead of re-splitting K2 0.3 s after start (the window where
    route f6's column moved 1.4 deg). The update TO this image is knocked by `b5f08583`, which keeps the bit - this
    applies from the next update on (and to a cancelled or timed-out one on this image).
  * 49,740 bytes, SHA-256 `0753b9f6c4e18d1340ce0b5ce40f9ae5344ba8917caa7be557f18635a978de78`, `APL1` at `0x08004000`,
    flags `0x04`, `0x707` = `883a3cd1`. Rollback: `b5f08583` (push8, flashed and driven on 134-137 and 139). The first
    push9 bundle, `4d427d46` (49,736 bytes, `d5396d72…`), is superseded and was never flashed.
* **How to update now:** parked, **ignition on, engine off**; Settings -> Gateway; the screen counts down 5 s with the
  relays already on stock wiring, then erase / write / install / restart.

Not reviewed by an independent agent this round (the session hit its agent limit); the code was checked by the main
session, all targeted suites pass (427 tests), ruff/codespell/compile-check clean, ty has the same 4 pre-existing
diagnostics.

---


### push9 review (2026-10-14)

- **One 'now' for the card and the planner.** The planner's window was a second copy of the
  HUD's and disagreed on 4 of 22 routes: lost far out it ran the distance down for 3 s instead
  of 2 and opened 'now' with no card on screen (112 at 2170.65), it lacked the "distance only
  counts down" hysteresis (10f, 129: 'now' on the card, a plain 1 km/h step in the planner) and
  the 15 s / 500 m window (12a). The state machine is now `now_confirm.ComingLimit`; the HUD's
  `ApproachState` and the planner's `NowConfirm` both run it. Replayed over the 22 routes: 0
  differing frames (was 10f/112/129/12a); 134/136/137's now-confirm replay is unchanged.
- **The key is the target's way.** With an offset, '-'/'+' and "nothing to press" are decided on
  limit + offset (the number the card shows) on the card and in the planner alike: 100 + 10%
  with MAX at 110 asks for nothing; at 105 it is '+'.
- **Only with the card on.** With `HudApproachingLimit` off nothing arms. A press while the card
  is hidden (MAX, an alert, the lane-block tile) still counts - plannerd cannot see the screen.
- **Update screen.** A Cancel in the countdown's last instant is honored (Cancel leaves the
  screen 0.5 s before the end and is read once more right before BEGIN); "too late to cancel"
  replaces "canceling" once the erase has begun; "canceling" while starting. The engine is
  watched through the countdown (started then: ABORT, "engine on"). No `0x17C` through the
  panda is refused ("no engine data"). ABORT waits for its echo and ACK.

### push9 re-review (2026-10-14)

- **Pressed past the target disarms.** Armed 100 from 102, '-' to 101 and again to 99: the arm
  stayed, and the 100 coming into force would have RAISED the set speed back to 100 (the mirror
  image: '+' past an armed 80 would have lowered it). `NowConfirm.track()` now sees the set speed
  every frame after that frame's presses and disarms once it is past the armed target - the
  ordinary prompt then, as for any unarmed change. ON the target it stays armed: the confirm
  writes the number the set speed already is and goes straight to active, where a disarm would
  flash the prompt for a frame. 134/136/137's now-confirm replay is unchanged.
- **The countdown keeps the gate's proof.** It stopped only for the engine starting; `0x17C`
  disappearing under it (the ignition switched off or to accessory) read as "not running" and
  the erase went ahead. Now `0x17C` seen at the gate and gone for `ENGINE_LOST_S` (1 s) is
  ABORT and "no engine data", and the panda's ignition reading off is ABORT and "ignition off" -
  before BEGIN, the old image stays. The bench (no `0x17C` from the start) goes on as before.
- **Board `883a3cd1` replaces `4d427d46` in the bundle.** The no-hand pin alarm is once per
  ceiling run, and the first build let *any* alarm sounding during the run count as that run's -
  including a driver-monitoring steer_req alarm that had started before the run and was about to
  hit its own 5 s cap, after which the ceiling was never heard. Now only an alarm that started at
  or after the run's start counts (board `hud.c`, `hud_test` 14f). A 10 ms dip below 90% starts a
  new run, deliberately (no hysteresis). A steer_req onset within 10 s of a pinned alarm is
  silent, as before (the existing quiet period). The 24-route replay is unchanged (34 alarms,
  every onset identical to `4d427d46`). 4 bytes larger; board `HANDOFF.md` 0p.

## 2026-10-12 — push8: the board's lane-change cap is off (board `b5f08583`, nocap)

The owner, on hearing the board halves its torque on every indicated lane change: "On lane change remove steer
caps". He was told why it was there (S10-4 took it off, route da latched the EPS, S14-1 put it back), and chose: no
cap; the board's driver-torque fade only while he pushes against openpilot's command; hard pushes either way
still hand back. **Board only. Nothing openpilot computes or sends changes.** This entry is the bundled image
and the wording that assumed the cap. push8 is push7 (`1982fe6a1`) plus this; opendbc stays `dc7f1e7d`.

* **The image.** `eps_lkas_appslot.bin` is board `b5f08583` (branch `nocap`, on `686e4603`), 49,660 bytes,
  SHA-256 `d5b4b9d34af8d1f41a26fd33a2982637546c21f31819cff619be1f2c4fb7446c`, `APL1` at `0x08004000`, flags
  `0x04`, built with `tools/flash-incar-stage10-appslot.bat`'s flag set including `GW_WAIT_FOR_COMMA`.
  * `GW_BLINK_CEIL_PCT` goes 50 -> 100.
  * The driver fade (100 % at 20 counts to nothing at 90) is skipped while the driver nudges the way the board is
    going: openpilot's request over 10 counts his way, the wire not against him, the push under 90.
  * Against the driver, and for any push of 90 or more, the fade is 686e4603's.
  * The hand-back (110 at once, 90 for 80 ms outside the indicator), authority 160, the step limits, the floor,
    the counter rules and the lc-alarm HUD gating are unchanged.
  * Rollback: `686e4603`, SHA-256 `82fefd72…` (push7).
* **Replayed** open loop from the raw CAN over every board-engaged lane change on d9, da and 10f-130 (board
  `HANDOFF.md` 0o). On the 33 of 10f-130:
  * mean command 44.6 -> 52.6 counts against a request of 55.9;
  * frames held below the request 21 % -> 7 %;
  * about +0.45 m/s^2 at the median peak;
  * no frame over 100 counts against a push of more than 50.
  * Route da's latch (the event that put the cap back) happened under a LEFT indicator, so `686e4603` would have
    held 80 there. On the yank's frames `686e4603` gives 80, 80, 80, 80, 80, 76, 36, 8, 0 and `b5f08583` gives
    160, 160, 152, 131, 108, 76, 36, 8, 0: for the first ~40 ms nocap pushes against the driver with up to twice
    the torque of the image it replaces, and it enters the yank at da's own logged 158-160. The two agree from
    about 55 counts of driver torque up; both are at 0 by 92 and hand back at 113 (logged on da: 102, 62, then 42
    into the 141). What da did not have is the S12/S13 fade, hand-back and 40-per-frame down-step, not the cap.
  * **A light hand against the board under the indicator** (20-55 counts) now meets up to 160 counts, twice
    `686e4603`'s 80. Push harder and it fades as before.
* **openpilot.** It never saw the cap: the reported torque was always the request (section 3.6), so under the
  indicator report and wire now agree. That removes the cause of 120/121's `lac.saturated`, which `OP_SATURATED`
  no longer carries anyway (lcalert).
  * `carStateSP.linbusGateway.blinkerCapped` still decodes `0x704 INH_BLINKER`. The board still sets that bit
    under the indicator (it suspends its 80 ms hand-back and its own ceiling alarm there), so from this image
    the field reads True with nothing capped. The name is now historical; the capnp comment says so, and nothing
    acts on it.
  * opendbc's comments that still describe a ceiling are left for its next commit: `carstate_ext.py`
    `_update_linbus_gateway`, `structs.py` `blinkerCapped`, `carcontroller.py` above the reported torque, and
    `FORK.md`. This branch does not move the submodule.
* **Also in push8:** three British spellings in comments that CI's codespell flagged (`signaled`, `honored` x2),
  and the docstring of `test_latcontrol_reported_torque.py`. No code changes; `sendcan` replayed on 120 and 130 is
  identical to push7.
* **What to watch on the first drive** (board `HANDOFF.md` 0o):
  * `0x704 CMD_APPLY_STEER` above 80 under `INH_BLINKER`;
  * no EPS error state, B0.4 latch or `0x70B` REASON 8/9 in or after a lane change;
  * no `RDM_HUD` + `BEEP` 1 rising during a lane change.

---

## 2026-10-12 — push7: the MAX card and the lane-block tile together (integration)

push6 (`c8f8be771`: the lane-change alarm fix with board `686e4603`, full brake without the aero credit, the
`steeringPressed` debounce), then the MAX card in two styles (`hudstyles` `7c3296719`, the next entry but one), then the
lane-block tile (`edgetile` `80ec54c4e`, the next entry), merged in that order. opendbc stays at push6's `dc7f1e7d`:
neither branch moves the submodule. The bundled board image is push6's (`686e4603`, SHA-256 `82fefd72…`).

* **Where the two meet: the top left.** The tile's hand-over hooks were written against round 5's drawing
  (`_draw_pending_max`, `_approach_blocker`, `drawing_top_icons`); the MAX card replaced that drawing with one card
  in either style (`_draw_card`, `hud_model.MaxCard`). In the merge a LEFT tile puts the card away in both styles,
  as the tile intended: the coming limit's card goes on the tile's first frame and comes back once the tile has faded
  out (the split card opens out of its MAX half again, as after any cut); the confirm's card is hidden while the tile
  shows; the card's turn into MAX (`_done`) is never started under a left tile and is cut on the frame one comes, as
  another alert cuts it; the face stays away (the tile is a top icon). A right tile leaves the card drawn: the coming
  limit's card ends at x 272 (split card) or 194 (stock-plus) at most on the M4 frames, and the tile starts at 376.
  The confirm's prompt is an alert, which cuts the tile on its first frame, so in practice only the coming limit's
  card ever shares the screen with a tile.
* **Settings.** Ten HUD keys: nine toggles (`HudLaneBlock` new) and the `HudLimitStyle` option. `params_keys.h` has
  302 entries (`Params().all_keys()` agrees). `settings_ui.json` was recompiled from the merged `visuals.yaml`
  (byte-identical to git's own merge of it).
* **Tests.** `test_hud_lane_block.py` 25 (+3: a left tile over the coming limit's card in both styles - the card gone
  on the tile's first frame and pixel-identical to the same drive with no coming limit, back only once the tile has
  faded out; a right tile leaving it drawn and clear; the confirm's card cutting the tile). `test_hud_cluster.py`
  103, `test_hud_render.py` 51, `test_lane_change_nudge_refused.py` 18, `test_lane_block_alert.py` 15. Full runner:
  2575 passed, 45 skipped, 1 xfailed.
* **Nothing sent changes.** Replayed against push6 on routes 115, 120, 121 and 130: the closed loop (controlsd with
  this tree's CarInterface) sends 310,388 sendcan frames (760,458 CAN messages) identical to push6's, and the open loop
  (the logged carControl) 312,208, also identical. DesireHelper's state, direction, desire, lane turn and timer are
  identical on 62,366 model frames, also with RELC forced on; there `nudge_refused` rises 3 times (120 once, 121
  twice). The chime's alert has no visual alert and can only take the place of LOWER/LOWEST alerts, none of which has
  one; dropping the two block alerts could only uncover a LOW alert with a visual (`steerSaturated`, `ldw`,
  `steerTempUnavailableSilent`, `driverUnresponsive1`) that was up at the same time, and none of the four routes
  logged a block alert at all.
* **Renders.** Re-rendered on push7 and on each branch tip with the same harness: the MAX-card scenes (route 10f, both
  styles, 1x and 2x) 195 of 195 PNGs pixel-identical to `hudstyles`, with identical frame logs; the tile scenes
  (routes 120, 114, 115) 20 of 20 identical to `edgetile`. The meeting case, a left and a right block injected over
  the M4 approach and a left block during the confirm, is rendered in both styles.

---

## 2026-10-12 — a refused lane change is a tile on the blinker side (the owner's option 3)

The owner kept the refusal (lane changes toward a detected road edge stay refused; upstream PR #2049 declined) and
asked for a better display of it. Of the three mock-ups he chose option 3, the blinker-side tile. Nothing here changes
when a lane change is refused or started: RELC, `NUDGE_FIRM` and the stale-torque guard are untouched.

* **The tile (comma 4, `HudLaneBlock`, on by default; sunnylink Visuals → HUD → Lane Change Block Tile).** While the
  blinker asks for a change that a road edge or a car in the blind spot refuses, a 92 x 100 px tile sits in the top
  corner on the blinker's side - the stock green arrow's place - with the arrow dimmed and struck through in orange
  and EDGE or CAR under it. It replaces the orange road-edge alert (which filled the whole road view with three lines
  and no side) and the orange blind-spot band. It is drawn only while modelV2 says the change waits (preLaneChange)
  and the same block selfdrived acts on is set, in selfdrived's order. When the block clears, the tile goes on the
  frame the stock 'steer left / right' (or 'changing lanes') comes, and that alert's green arrow takes the same
  corner - never a struck-through arrow over the green one; with no alert to follow (the blinker off) it fades out in
  0.15 s. The turn-intent arrow over the wheel now stays up during the block (upstream hid it). Any other alert takes
  the screen at once. A left tile has the top left: the face, the stock MAX number, the coming limit and the confirm's box make
  way while it shows (`hud_lane_block.py`; hooks in `HudRendererSP`).
* **Silent until a nudge is refused.** The block no longer chimes when it appears. A nudge toward the blinker that
  would have started the change but for the block (`DesireHelper.nudge_refused`, published as
  `modelDataV2SP.laneChangeNudgeRefused @3`) flashes the tile's rim twice and plays one `prompt`
  (`laneChangeNudgeRefused @32`, size none, `Priority.LOWER`: above `steerOverride`, below every alert at LOW and
  up; the few LOWER or LOWEST banners - such as experimental mode switched, bookmark saved, startup, the EPS-latched reminder -
  it preempts for its 0.2 s). One nudge is one refusal: the flag holds until the wheel has been let go for 0.2 s
  (`NUDGE_RELEASE_FRAMES`; frames with a stale torque do not count as let go); a stale gateway torque is no nudge. And
  it rises at most once in 2 s (`NUDGE_REFUSED_GAP_FRAMES`): a nudge inside that is refused silently and must be let go
  before the next one counts. The limit is in DesireHelper, not selfdrived, so that the chime and the flash - both on
  the flag's rising edge - are always a pair. While another alert (LOW and up) is on screen a refused nudge has no answer at all:
  the chime does not play and the tile is not drawn; that alert has the screen and the sound. selfdrived drops the two
  block alerts and raises the chime only with the setting on and only on a comma 4 (`lane_block_alert.py`); the events
  are still raised and logged. With the setting off, and on the comma 3X, selfdrived is upstream; the arrow fix below
  is behind no setting and applies to every comma 4.
* **Upstream fix in passing (mici `alert_renderer.py`).** The 'changing lanes' arrow took its side from the last icon
  drawn. After a block there is no 'steer left / right' before the change, so the arrow was missing (after today's
  road-edge alert too) or on an earlier change's side. It now takes the side from `modelV2.meta.laneChangeDirection`.
* **Replayed** on the logged routes with this build's RELC (enabled) and DesireHelper and selfdrived's lane-change
  logic: route 120 t 485.6-489.25 right (refused at the median; one chime at 487.8 for the push of 487.7-488.4, which
  dips under steeringPressed for 50 ms at 488.0; the edge clears at 489.25, 'steer right' with the green arrow, the
  change starts on the next nudge at 490.15); route 114 t 773.1 left (the kerb lane, refused with a chime at 773.25);
  route 115 t 837.45 left (the blinker still on after a finished change, before a turn: the tile, silent - his
  torque points the other way - until the speed drops under 32 km/h at 840.85). Renders of the real UI are in the
  session's scratchpad (`edgetile/renders/sheet.png`).
* **Review fixes (same day).** The chime had no rate limit: replayed over all 100 logged routes with RELC forced on,
  route d8 t 452.0-457.3 chimed five times in 5.3 s, two of them 0.4 s apart from one wobble, and a hand pulsing on
  the wheel could chime 25 times in 10 s. Now at most once in 2 s (above), with route d8's wobble as a test. The tile
  stepped its fade once per caller per frame (4-6 times on the device: alpha 0.60 after the first frame instead of
  0.14); it now steps once a frame. It also faded out over the green arrow for about 9 frames when the change was
  allowed; it now goes on the frame the arrow comes. `Priority.LOWEST` -> `LOWER` for the chime, a stale torque no
  longer counts as letting go, and the notes on what happens under another alert are corrected.
* **Tests.** New `test_lane_change_nudge_refused.py` (18), `test_lane_block_alert.py` (15) and `test_hud_lane_block.py`
  (22, 9 of them in a headless window). `test_hud_cluster.py` counts nine settings. The 332 HUD renders (PNGs) of
  `test_hud_render.py` are pixel-identical to `d95ce71c3`'s.

---

## 2026-10-12 — the MAX card: two styles, D1 and D3, behind one setting; "press - to set 100"

The owner picked D1, then D3, then "do d1 and d3, I like both, allow a toggle" (the drafts of 2026-10-12). So the
coming limit and the speed-limit confirm are now one card in the stock MAX number's corner, drawn in the style a new
setting picks. Design A's dashed box and pill, its marching dashes (V3) and option C's dashed box and pill are gone.
Nothing here changes what is shown or when: the rules (`ApproachState`, the confirm's fade, cut and top-icon logic) are
round 5's. Only the drawing changes, plus two hand-overs that no longer fade through nothing.

* **Limit Change Style** (`HudLimitStyle`, sunnylink Visuals → HUD, next to Approaching Limit). It is an INT, 0 or 1,
  default 0. It is drawing only, read live like the other `Hud*` keys (at most once a second), and fine to change
  while driving.
  * **Split Card** (0, D3, the default). One black card. The MAX held now is small on the left (40 px digits, "MAX"
    under them) and the coming limit is big on the right (62 px), with a chevron and "in 300 m". A 4 px red bar along
    the top of the coming half fills as the change comes, and at "now" it is full and glows twice; the caption becomes
    a white "now" chip. While the confirm waits, the target is in a dashed outline (two flashes, then the march) and a
    footer reads "press - to set 100" with the green key. On the press the target slides into the stock MAX digits'
    place and grows to their size (81 px) over 0.3 s while the card fades, and the stock MAX number takes over where
    it lands. The draft's single 62 px MAX card is not built, nor its mini "MAX" under TAKE CONTROL (an idea only, not
    approved).
  * **Stock-plus** (1, D1). The number always sits where the stock MAX digits are. While a limit is coming, a
    see-through card with a thin outline holds the limit at 96 (69 px digits), a chevron, "in 300 m" and a 6 px bar
    that drains. At "now" the outline goes full white with one 0.2 s halo. While the confirm waits, a solid card in the
    alert's color holds the target in the stock MAX digits exactly, and "press [-] to set 100" sits on MAX's own line
    with the key in place of the "-". Its outline flashes twice, then breathes once a second (alpha 170 to 255), and
    the key never blinks below half. On the press the card and prompt dissolve round the digits while "MAX" and its
    shadow come in.
* **"press - to set 100"** replaces "press - to confirm" wherever the fork draws the prompt: the card, and the one-line
  banner it falls back to ("press + to set 55"; with no limit there is no number, so it stays "press + to confirm").
  The key is the one the alert's text names, which is the button the confirm accepts since batch 2. The number is the
  set speed that press gives (`target_speed`). sunnypilot's own full-screen alert (the setting off) keeps its own text.
* **The coming limit's card turns into the confirm's.** A confirm arriving within 0.25 s of the coming limit's card
  takes that card over, with no fade out and in. Stock-plus grows to MAX size in 0.25 s; the split card grows its
  footer. The flashes follow.
* **The card turns into the stock MAX number after the press.** Before, the confirm's box faded out with the prompt,
  and the stock MAX could only fade in after the prompt had gone. On route 10f's M4 (HYPO, press at 777.0) that left
  about 0.35 s with the digits dipping, during which the driver-monitoring face counted as free to show. Now, once the
  set speed is the card's target, the card turns into MAX over 0.3 s (`CARD_DONE_S`). It is held landed while the
  prompt finishes fading, and then the stock MAX is drawn at full for the rest of its 2.5 s. The face stays away
  throughout. Another alert, a new prompt, or the view gone for 0.25 s cut it on the frame, as before.

Kept: Approaching Limit stays the switch for the coming limit in both styles. With it off there is no coming card,
and the confirm still uses the style's card. The stock MAX 2.5 s after a manual change still holds the coming limit
back, which then comes in when MAX goes (the D3 draft's 62 → 40 shrink for this case is not needed). Banners,
critical and no-entry alerts, the stop timer and standstill are untouched.

Code: `hud_model.MaxCard` is one frame of the card (approach, waiting, done), with the clocks `CARD_ENTER_S`,
`CARD_GROW_S`, `CARD_DONE_S` and `NOW_HALO_S`, plus `box_breath()`, `confirm_prompt()` and `prompt_parts()`.
`HudRendererSP` decides the card once and draws it through `_draw_card()`, which picks the style's drawer (the 'now'
flash's rhythm, the only other thing the style decides, is picked in `_draw_approach()`). The two drawers are `hud_draw.split_card()` (with `split_layout()`) and `hud_draw.stock_plus_card()`, and they replace
`pending_max()` and `approach_max()`. The stock `_draw_set_speed()` is overridden only to skip drawing while the card
turns into MAX.

Tests: `test_hud_cluster.py` covers the key (registered INT "0", backed up, the default, the range, unknown and
unreadable values meaning the split card, read live), the sunnylink item (an option with Split Card and Stock-plus,
json in step with the yaml), the prompt wording and the breathing. `test_hud_render.py` runs every earlier state in
the default style. Its new expectations: stock-plus through the same states; stock-plus's waiting target pixel-equal
to the stock MAX digits; the outline (two flashes, then the march or the breath, with the digits never changing); the
hand-over with no fade; the card turning into MAX in 6-7 frames with no frame for the face, then pixel-equal to the
drive with no card; 20 states neither card draws, pixel-equal across the styles; and the style switched while a card
is coming, waiting and turning into MAX. The renders of the base commit `d95ce71c3` and of this build, both styles,
over route 10f (M4 110 → 100, Bringelly Rd 50 → 70, stopped, the confirm prompt held) are compared frame by frame:
every capture neither style draws a card in is pixel-identical to the base commit's (18 of 18 in each style). The
frames after the press differ by design, until about 1.5 s after it: the stock MAX is at full from the card's end,
where the base faded it in only after the prompt had gone.

Review fixes, a second commit on the same branch (the review said ship, with these findings):

* **No "MAX" while openpilot is not engaged.** The coming limit needs no engagement, and on this non-PCM car the set
  speed keeps its last value while disengaged, so the split card's left half said "110 MAX" for a speed nothing
  held. The stock MAX is only drawn while engaged; the card now follows it and shows the stock disabled char "–"
  there (`_current_text()`). The coming limit itself is unchanged. Stock-plus never drew that half. A confirm that
  is done while disengaged no longer turns into a MAX the stock HUD would not show: its card fades as before.
* **The stock-plus confirm card has a width limit.** "press - to set 110" with "limit 100 +10" made a card reaching
  x 388, over the stop timer at a standstill. The card now stops 40 px short of the road's right edge, or 14 px short of
  the timer when it is up, and squeezes its row to fit (to 0.8 wide, then smaller, as the banners do). Moving, no
  confirm needs the squeeze; stopped with the timer up, any confirm with the offset note does. The split card is
  narrower than either limit: its right edge is at x 280 in this widest case, inside even an hour-long stop's 286.
* **The turn into MAX starts where the card was.** If the prompt was already fading when the press set the speed,
  the first frame of the turn jumped back to full. It now starts at the strength the card was last drawn at and
  eases to full with the turn.
* `hud_draw` takes the stock MAX's sizes from upstream's `FONT_SIZES` instead of copies. The fork guide now lists
  the upstream `HudRenderer` internals the subclass relies on, and a test names them.

Tests: the not-engaged coming limit in both styles; the widest confirm moving, stopped and stopped past an hour,
in both styles, with the timer pixel-identical to no confirm; the turn into MAX from a prompt 1 and 2 frames into
its fade; and the upstream names.

---

## 2026-10-12 — full brake without the aero credit; `steeringPressed` debounced (push6)

The owner's two decisions of 2026-10-12, both "yes, next push": (F) no wind allowance at full braking, and (A) a
5-frame debounce on "hands on wheel", with `STEER_THRESHOLD` 600 unchanged. opendbc `push6`, sunnypilot `push6` (both
from `lcalert`). Not pushed, not flashed; no board change.

**(F) Full brake reaches the ceiling at any speed** (opendbc `carcontroller.py`, `ELESYS_FULL_BRAKE`,
`elesys_wind_credit_scale()`; car doc 7.11). The brake block sends `brake_last - wind_brake`: upstream takes the drag
the car gets for free off the brake. At full brake that only lowered the ceiling - 245 counts at 30 km/h, 236 at 60
(measured 235-236 on 121), 223 at 100, 215 at 126, against 253 standing still. Once `brake_last` sits at its ceiling
the credit is now ramped out, on `HONDA_ELESYS` only. The ceiling is 0.99, not the 1.0 the study named:
`actuator_hysteresis()` holds a rising request 0.01 under itself, so a request of 1.0 leaves `brake_last` at exactly
0.99 and `brake_last >= 1.0` is never true. Full brake is therefore `int(0.99 x gain x 256)`: **253 counts** at a
brake gain of 1.0 (not the 254 the study expected), 255 (the code's `NIDEC_BRAKE_MAX - 1` and panda's `max_brake`)
from a learned gain of 1.0062. What full braking gains is the credit, 2.6 x `wind_brake` m/s²: **about 0.08 at
30 km/h, 0.17 at 60, 0.30 at 100 and 0.39 at 126** (the curve stops growing at 35 m/s).

* **A ramp, not a step** (review follow-up). The first cut dropped the whole credit in the send where `brake_last`
  reached the ceiling: a step of up to 38 counts (0.3-0.4 m/s² at highway speed) that bypassed `brake_last`'s own
  rise limit (0.01 per frame, about 5 counts a send), and a request hovering at the ceiling switched it in and out
  whole. Now the credit is multiplied by a scale that walks toward 0 by 0.1 per 100 Hz frame while `brake_last` is at
  the ceiling and back toward 1 at the same rate below it (`ELESYS_CREDIT_RAMP`): out in 10 frames (100 ms, 5 sends),
  back in 10, at most 7.6 counts a send. It is 1.0 whenever longitudinal is not active, so every engagement starts with
  the whole credit. No extra exit hysteresis (tested, below).
* Every frame of an application that never reaches the ceiling is bit-identical (the scale stays exactly 1.0); after
  one, the credit comes back over at most 10 frames and the release limiter starts from the higher command (up to
  the credit, <= 38 counts, for <= ~8 sends). Both pump rules already run the pump continuously above 200 counts
  while moving, so the pump bit does not change. The soft stop's ceiling still applies after it. Stock AEB is
  untouched: panda forwards the CMBS `0x1FA` while its brake is >= openpilot's, and a real CMBS brake is 320-1022
  counts. (Corrected 2026-10-24, brake320 - see `docs/fork/CAR-HONDA-ACCORD-9G-AU.md` 7.11 and 7.13: the radar's real
  CMBS requests top out at 320 counts with the pump bit on, 256-320 on the CMBS brakes of 1-7 July; the 500-1022 values
  are its pump-off release step-downs, never requests.)
* **One interaction, kept:** the brake learner weights its error by the commanded fraction, which at full brake is now
  0.99 instead of 0.99 - wind. It is gated on 150 frames of a steady plan, so it rarely runs during an emergency; on
  the replays below no frame after a full-brake episode changed.

Replayed open loop (this table is the first cut, the step; the ramp's replay follows it): this tree's `CarInterface`
driven by each route's CAN, `CarController.apply()` on the LOGGED `carControl` with the route's own stored brake gain
and CarParamsSP flags; old = `lcalert`. Old reproduces the logged `COMPUTER_BRAKE` exactly on 98.4-99.6% of frames.

| route | full-brake `0x1FA` frames | where | logged / old → new | other `0x1FA` frames |
|---|---|---|---|---|
| 120 | 18 | t 114.8-115.2, 57→54 km/h, plan -3.0 to -3.1 | 237-238 → 253 (gain 0.9996) | identical (26 050) |
| 121 | 244 | t 239.9-244.7, 61→20 km/h, plan -2.5 to -4.0 (the study's t243-247 ask) | 235-248 → 252 (gain 0.9974) | identical (23 231) |
| 130 | 62 | t 47.5-48.8, 33→23 km/h, plan -2.3 to -2.6 | 248-252 → 255 (gain 1.0158, clipped) | identical (55 588) |
| 115, 12d | 0 | - | - | identical (50 913, 71 014) |

130's 77 km/h stop at about 376-390 s never reached full brake (plan -2.25 m/s² at most, `brake_last` 0.878, 208
counts) and is unchanged. The pump bit and `0x0E4` are identical on every frame of all five routes. Closed loop (the
lateral harness below, which also runs longcontrol) gives the same picture with a gain of 1.0: 120 21 frames 237-238
→ 253, 121 242 frames 235-249 → 253, 130 62 frames 245-248 → 253, nothing else in `0x1FA`.

**The ramp, replayed** (the same harnesses; step = push6's first cut, opendbc `c973ec83`; ramp = this tree). `0x1FA`
is identical to the step build on every send outside the full-brake episodes, and so are the pump bit and `0x0E4` on
every frame; inside them only the entry and exit windows differ (sends 20 ms apart):

| route | episode | step: entry / exit | ramp: entry / exit | largest step in the episode, step → ramp |
|---|---|---|---|---|
| 120 | t 114.8-115.3, 57→53 km/h, 18 sends at full | 232, 253 / 253, 234 | 232, 238, 242, 245, 248, 251, 253 / 253, 248, 245, 242, 233, 229 | +21 → +6 in, -19 → -9 out (then the request's own drop, 229 → 214; 228 → 214 in the other two builds) |
| 121 | t 239.9-244.7, 61→20 km/h, 244 sends | 234, 252 / 252, 0 | 234, 238, 242, 245, 249, 252 / 252, 0 | +18 → +4 in; out is the disengagement, 252 → 0 in both |
| 130 | t 47.5-48.9, 33→23 km/h, 62 sends | 248, 255 / 255, 244 | 248, 250, 252, 254, 255 / 255, 249, 244, 242, 241, 239 | +7 → +2 in, -11 → -6 out |

Full brake still reaches 253 / 252 / 255 (each route's stored gain). Sends differing from the step build: 10 / 4 / 8,
all in those windows; 115 and 12d never reach full brake and are identical in all three builds. Against `lcalert` the
ramp differs on 23 / 244 / 67 sends: the full-brake ones and the 5 ramp-back sends on 120 and 130, nothing after
them. Closed loop (gain 1.0): 8 / 5 / 9 sends differ from the step build, all in the entry and exit windows (largest
step 18 → 5 and 22 → 16 on 120, 18 → 4 on 121, 9 → 3 and 13 → 8 on 130); `0x0E4` and `0x500` are identical to the
step build.

The reviewer's boundary tests, through the real controller; sends stepping 10 counts or more, lcalert / step / ramp:
a request hovering at the boundary with Gaussian noise (60 and 110 km/h, 0.02-0.10 m/s², tuner on and off, 12 cases)
200 / 1020 / 267, largest step 27 / 52 / 27; the routes' own hard-braking request jitter re-centred on the boundary
(19 windows x 4 offsets, 56 128 sends) 35 / 163 / 43 at 60 km/h and 34 / 168 / 57 at 110, largest 21 / 32-38 / 21-23;
a ramped request into full brake, largest rise 6 / 39 / 8 at 126 km/h; a crude closed loop (I-only longcontrol, a
lagged car with the real aero) ramped onto the boundary at 60-126 km/h, 0 / 1-3 / 0 such sends, largest 1 / 14-35 /
3-7, with the same decel as the step. An exit band (credit kept off down to `brake_last` 0.97 / 0.95 / 0.93) on 15
hover cases with the tuner on: 332 / 332 / 231 sends against the ramp's 359, but at 0.10 m/s² of noise up to 132
against 64, and there 5-35 counts more brake on average than the request. Not taken.

**(A) `steeringPressed` is debounced** (opendbc `carstate_ext.py`, `STEERING_PRESSED_MIN_COUNT = 5`; car doc 10.2,
LKAS-GATEWAY-PROTOCOL 8.2). `_update_driver_torque_validity()` now decides `steeringPressed` once per frame from the
FINAL torque - 0x18F's, or the board's `0x700` mirror substituted for a latched 0x18F - through upstream's
`CarStateBase.update_steering_pressed(abs(torque) > STEER_THRESHOLD, 5)`, the count Hyundai, VW, Ford, Tesla and PSA
use. One counter sees every frame on both paths, so a push that spans the switch from 0x18F to the mirror is not cut.
It overwrites upstream's `carstate.py` line (no double application). A latched value with no board frame counts as not
pressed and the output is False outright, as before. The counter climbs on a pressed frame, falls on any other, is
clipped to 0..11 and reads pressed above 5: **a press registers on its 6th consecutive frame (50 ms late), a blip of
1-5 frames never does, and a press held 11 frames or more releases on its 6th clear frame.** Single dropped frames
inside a hold no longer flick the flag. Other Hondas keep upstream's single-frame flag; the threshold stays 600.

Replayed: this tree's CarState on each route's CAN (old reproduces the logged flag on 99.5-99.8% of frames). Engaged
= `latActive` above 52 km/h; "free" = engaged time 2 s or more after the last press, which is what torqued and lagd
learn on and when the "steer required" check is armed; MADS = rising/falling edges of the flag while MADS is enabled
or overriding, i.e. its `overriding` entries and exits (the logged state machine's own count in brackets).

| route | pressed old → new | onsets per engaged minute | free | MADS override entries / exits |
|---|---|---|---|---|
| 115 | 8.9 → 6.4% | 80.4 → 11.5 | 37.2 → 81.1% | 974/972 → 257/252 (976) |
| 120 | 7.3 → 4.5% | 80.5 → 8.2 | 29.1 → 78.3% | 551/550 → 100/99 (549) |
| 121 | 19.0 → 16.8% | 99.2 → 20.3 | 29.4 → 64.2% | 513/509 → 154/148 (519) |
| 12d | 49.0 → 48.9% | 55.3 → 23.8 | 17.9 → 29.5% | 596/590 → 309/304 (599) |
| 130 | 40.7 → 40.3% | 70.0 → 24.9 | 22.0 → 37.3% | 783/777 → 373/366 (783) |

As the study predicted, the night routes (blips) change most and 12d/130 (long holds) least in pressed time, but
every route loses 55-90% of its onsets.

**Lane-change nudges** (this tree's `DesireHelper` on the replayed CarState, the logged `latActive` and lane-change
probability). Route d9, 28 logged `preLaneChange` windows: the 11 that armed in the log arm old and new, 9 at the same
instant and 2 50 ms later (216.8 s, 248.3 s). Of the six that opendbc `b7d15a98` rescued (logged 0x18F peaks
600-1225): 609.7 s (937) arms 150 ms EARLIER, 768.8 and 854.5 s unchanged, 850.8 s 50 ms later, and 889.9 s (644)
and 70.8 s (1225, 32 km/h, under the lane-change speed) arm neither old nor new - at 889.9 the board's mirror shows
the push going left on a right blinker. The four with a wrong-way logged 0x18F (450.7, 460.6, 727.7, 757.7 s) arm on
the mirror, unchanged. One re-arm is lost (866.3 s, inside a window both had already armed at 860.65 s; the push
crossed 600 one model frame before the blinker went off). Routes 115/120/121/12d/130 (36 windows): every arm kept,
6 of them 50 ms later, and **12d at 833.2 s arms 0.85 s EARLIER**: a push that started at 1935 counts dipped for one frame
(1935, 1419, 129, 645, 516); the old flag dropped on the dip and reset `NUDGE_HOLD_FRAMES`, the debounced one bridged
it, and the lane change armed in the push's release tail. That is the only timing change over 50 ms in the wanted
direction.

**Closed loop, lateral** (lcalert's harness: the real controlsd lateral step against the real `CarInterface`, now fed
the replayed `steeringPressed`): the debounce changes when the integrator is frozen, so `0x0E4` moves a little through
most of the engaged time. 120: 80.2% of `0x0E4` frames differ, median 1.8, max 5.6 serial counts (of 160); 121: 63.0%,
median 1.5, max 6.4; 130: 48.8%, median 0.2, max 1.25. 94.5/92.6/79.7% of the differing frames are within 10 s of a
frame where the flag differs. Lateral error is unchanged to 4 decimals (mean |desired - actual| 0.0533 / 0.0764 /
0.0736 m/s² old and new); selfdrived `steerSaturated` 0 old and new; `lac.saturated` 53 → 72 (120), 77 → 83 (121),
0 → 0 (130). `0x500` differs only in `INTEGRATOR` and `OP_STATE`/`RELEASE_DRIVER`, which follow the flag, and
`OP_SATURATED` does not change. The board parses `OP_STATE`/`RELEASE_DRIVER` and reads neither. It **does** read
`INTEGRATOR`: the bundled board (`686e4603`, `gw_active.c` ~1975 and ~2744) refuses the first engagement of a drive
while |i x 100| > 15 (`GW_INTEG_MAX`, `0x70B` REASON 11). On the closed-loop replays the debounce moved `INTEGRATOR`
by at most 3 / 4 / 1 units (120 / 121 / 130), and only after the board's first engagement (36.6 / 25.7 / 278.9 s):
before it, 0 of 365 / 256 / 2777 frames differ, so that inhibit decides exactly as before. The ramp (above) changes
nothing in `0x500`.

**Tests.** opendbc `test_elesys.py` 106 → 130: `TestElesysFullBrakeNoWindCredit` (15: 253 at 30/60/100/126 km/h
where the old rule gave 245/236/223/215, reached within 5 sends and climbing only; with the tuner on, 0.99 x the
learned gain, 252-255; the 0.99 threshold against `actuator_hysteresis()`; a ramped request into full brake rises at
most 10 counts a send where the step rule rose 31-39 at 100-126 km/h; leaving full brake for just below it at
126 km/h drops at most 10 a send where the step dropped 32+, and is the old rule's again 10 frames later; a request
hovering at the ceiling (60-126 km/h, noise 0.02-0.05 m/s²) never steps more than 20 counts or the old rule's own
largest step + 8, and steps 10+ counts under half as often as the step rule; an application that never reaches the
ceiling bit-identical to the old rule, tuner on and off, at 15-126 km/h; every send with the scale at 1.0
bit-identical on a light/firm/full/release trace; with the tuner on only the ramp, the release limiter or the
learner carry a difference past full brake; the release limiter still bounds every drop at 32; a disengagement
resets the scale; NaN speed still sends; the pump at full brake; the scale function; the CR-V keeps upstream's
credit) and `TestElesysSteeringPressedDebounce` (9: threshold still 600; 1-5 frame blips both
signs; the 6th frame presses; release after a long and a short press; chatter inside a hold; the `0x700` path the
same; one counter across the 0x18F → mirror switch and back; latched with no board is False; other Hondas
undebounced). The 15 full-brake tests error on `lcalert` and 14 of them on the step build, neither of which has the
scale; the first cut's 13 of 19 failing on `lcalert` stands for the rest. opendbc Honda 159, sunnypilot Honda 132,
`test_car_interfaces` 270, safety Honda 1091, the integration script: all pass.

---

## 2026-10-12 — lane changes: `OP_SATURATED` is openpilot's own alert; the board's blinker ceiling stays unreported (lcalert)

The owner's decision of 2026-10-11, after the lane-change investigation: fix the alert on both sides now (this entry
is the openpilot half; the board's alarm is a board change), and raise the board's 50 % lane-change ceiling to 75 %
later, as its own image. **Nothing here changes `GW_BLINK_CEIL_PCT` or anything the board commands, and the CAN
bytes openpilot sends differ from `nsw-live`'s only in `0x500 OP_SATURATED`.** opendbc `lcalert`, sunnypilot `lcalert`
(from `nsw-live`).

**What the owner gets.** On some lane changes the dash lights the lane-departure lamp with a held chime: the board's
case (ii) escalation, `hud.c` `allow && (hard || ((op_saturated || steer_req) && solid) || ldw)`. openpilot itself
raised no steering alert on any lane change on 10f-121. Two causes, and this fixes the one openpilot owns:

* **`OP_SATURATED` was the raw timer.** While a turn signal is on, and 500 ms after, the board clamps the command to
  50 % of its authority (80 of 160 counts; `0x704 INH_BLINKER`). openpilot cannot see that, so on a lane change the
  output can pin at 1.0 (0.88 s on 120, 1.09 s on 121) and after 0.8 s `lac.saturated` sets. controlsd_ext sent
  `lac.saturated` as `0x500 OP_SATURATED`, and the board alarms on it. openpilot's own `steerSaturated` also needs no
  steering press in 2 s, desired lateral accel over 1.0 m/s² and undershooting: of 195 saturated frames on
  115/120/121, all were within 2 s of a press and none was over 1.0. 120 at 486.24 s and 121 at 330.31 s alarmed
  this way.
* Not this fix: 10f at 1318.23 s and 2047.85 s alarmed through the board's own `hard` rule (|command| at 90 % of
  authority for 300 ms) after a one-touch indicator lifted the ceiling mid-change. That is the board half, bundled
  here (below).

**`OP_SATURATED`** (sunnypilot `steer_saturated.py`, `selfdrived.py`, `controlsd_ext.py`; opendbc `hondacan.py`,
`structs.py`; `custom.capnp` `CarControlSP.LateralControl.steerSaturated @3`). selfdrived's `steerSaturated`
conditions moved, unchanged, into `SteerSaturatedAlert`; selfdrived calls it with its own `sm.frame`, and
controlsd_ext calls it with the same inputs (carState, `modelV2.action.desiredCurvature`, controlsd's curvature, the
lateral log) one frame earlier than selfdrived sees them. Its answer is `lateralControl.steerSaturated`, and that is
what `OP_SATURATED` now carries. It is the same decision as the `steerSaturated` event, not as the displayed
`STEERING_REQUIRED`: the event can be set while another alert outranks it. `saturated` is still logged as before.
Same bit, same position: the board needs no change to decode it.

**The blinker ceiling is NOT reported - tried and dropped on review.** lcalert's first commit (opendbc `3451d86c`)
also clipped carOutput's reported torque to ±0.5 while `0x704 INH_BLINKER` was set. Review found that this made the
ceiling "limited by safety" in controlsd, so `_check_saturation` counted down for as long as the blinker was on:
`lac.saturated` could not set, and neither could `steerSaturated` - openpilot's "Turn Exceeds Steering Limit" and,
from this branch on, `OP_SATURATED`. Blinker left on, or waiting for a gap in `preLaneChange`, in a highway curve,
hands off: the board gives half of what is asked, the car drifts out, and nothing would have warned. The clip also
added nothing to the alarm fix (`steerSaturated` alone is 0 on every logged lane change, below), and it was a second
copy of `GW_BLINK_CEIL_PCT` in opendbc that the 75 % image would have silently contradicted. opendbc `50509801`
removes it; the report is `last_torque` again (0 while the board is not actuating), exactly as on `nsw-live`.
`INH_BLINKER` is still decoded into `carStateSP.linbusGateway.blinkerCapped @28` (fresh frames only) and logged, so a
route shows when the cap was on; nothing acts on it. LKAS-GATEWAY-PROTOCOL.md 3.6 has the reasoning and what an
honest torque bar would need instead.

**Replayed** (closed loop: the real controlsd lateral step - `state_control`, `publish`, `run_ext` - against the real
`CarInterface` driven by the route's CAN, carOutput fed back from the simulated CarController; old = `nsw-live` /
`batch1` through the same harness, which reproduces the logged `lac.saturated` within 0-2 frames):

| route | `lac.saturated` frames | `0x500 OP_SATURATED` frames old → new (logged) | `0x0E4`, reported torque, integrator | selfdrived `steerSaturated` |
|---|---|---|---|---|
| 120 | 53, unchanged (487.14-487.69, all under `blinkerCapped`) | 5 → 0 (6) | identical on all 51 972 frames | 0 → 0 |
| 121 | 79, unchanged (330.57-331.35, all under `blinkerCapped`) | 8 → 0 (7) | identical on all 46 578 frames | 0 → 0 |
| 115 | 64, unchanged (925.57-926.21, not a lane change, wheel pressed) | 7 → 0 (7) | identical on all 100 983 frames | 0 → 0 |
| 10f | 1, unchanged | 0 → 0 (0) | identical on all 290 874 frames | 0 → 0 |

* `0x500` differs from the old code only in `OP_SATURATED` (and its checksum). Everything else openpilot computes or
  sends is bit-identical, so torqued, lagd and the torque bar see exactly what they saw on `nsw-live`.
* selfdrived's `steerSaturated`: none old or new on any of the four routes (none in the logs either), and the new
  helper agreed with a verbatim copy of the old block on every frame (45 523 + 41 050 + 89 454 + 257 246).

**Tests.** sunnypilot: new `test_steer_saturated.py` (9: each condition, the 2 s window, a 20 000-frame fuzz against
the old block, selfdrived calls the helper, controlsd_ext fills `steerSaturated` and 121 at 330.6 s does not set it);
`test_latcontrol_reported_torque.py` 11 (closed loop through the real Honda `CarController`, both torque controllers:
a railed request under the blinker ceiling still saturates exactly as without it, hands off in a curve it raises
`steerSaturated`, and `0x500 OP_SATURATED` follows it frame for frame; a raw saturation without the alert's conditions
is not sent); the seam test carries both new fields. opendbc: `test_elesys.py` 106 (`TestElesysBlinkerCeilingNotReported`,
2: report and wire under `blinkerCapped` are those of the uncapped run, not actuating still 0; and `INH_BLINKER`
through the real parser without clipping in `TestElesysReportedTorqueSeam`); the integration script's §7
(`OP_SATURATED` follows `steerSaturated`, not `saturated`) and §8 (`INH_BLINKER` decode, held inside the window,
cleared on staleness).

**The board half, bundled.** `eps_lkas_appslot.bin` is now board `686e4603` (branch `lc-alarm` on `c8221c29`, 49,664
bytes, SHA-256 `82fefd72c7e09ab43ef8c3f8b3f3388ef90b08ad03a826569c5a4e88b7f717f1`, `APL1` at `0x08004000`, flags
`0x04`). Its `hud_gw()` no longer counts `hard` while the blinker ceiling is in force (500 ms dwell included) or within
2 s of |driver torque| over 20 counts, and a gated tick restarts the 300 ms debounce; `op_saturated`, `steer_req`,
`ldw`, the command path and `GW_BLINK_CEIL_PCT` 50 are unchanged (board `HANDOFF.md` 0n). Replayed from the raw CAN
of 10f-121 it removes 10f's two lane-change `hard` alarms (and three non-lane-change ones within 0.33 s of a hand),
delays one by 0.41 s, and leaves 120/121's `op_saturated` pair to the change above. **The two halves go together:**
with `hard` gated, 115 at 925.06 s becomes a new `OP_SATURATED` edge on the old openpilot (`hard` used to stay true
across it), and this entry's `OP_SATURATED` is 0 on the whole of 115.

---

## 2026-10-09 — round 5 and the radar fix together (integration)

Round 5 (build A, the next entry down, with opendbc `b24613cf`: brake law v2 removed) and the radar fix (the two entries
below it: radard's clutter guard, and the `REL_SPEED` scale in opendbc `83c8b5b0`) are merged into one tree, with
opendbc carrying both. They touch different code. These are the places they share, and how each was checked:

* **The HUD's lead readers.** Round 5 rewrote the HUD (options A and C: the sign and next-limit settings are gone).
  The radar fix makes every `leadOne` reader except the MPC use `real_lead()`, so a held lead (`vLead` = `vEgo`,
  marked in `radarTrackId`) is not a car. Two readers survive round 5's rewrite: the right rail and the standstill
  banner's departure rule. Both still call `real_lead()`. The rail already had a held-lead test. The banner now has
  one too: a held lead moving off at 2 m/s leaves the prompt compact, and the same track without the mark brings the
  full prompt back. Swapping the banner's `real_lead()` for `present` fails it.
* **What the car is sent.** Routes 115 and 120 were replayed through the controls, with the route's settings and with
  the defaults. sendcan (251,014 and 129,327 frames), CarParams and CarParamsSP are byte-identical to the radar fix
  alone and to round 5 alone. carState is identical to the radar fix alone.
* **radard.** Routes 10f, 06 and c0 were replayed through radard and the planner. Every frame is identical to the
  radar fix alone: 58,437, 27,717 and 15,607 frames, of which 1,384, 480 and 336 have a held lead. aTarget,
  shouldStop, FCW and hasLead are included in that comparison.
* **Speed Limit Assist.** Round 5's motorway replay gives the same events, to the frame, as round 5 alone.
* **The screen.** The 191 HUD renders are pixel-identical to round 5's, and their 25 frame logs are identical. The
  logged routes carry no held lead, so the renders cannot show one. The banner's new test covers that case.

Three fixes for things CI would have refused. None of them changes what runs:

* `longitudinal_planner.py` and `tools/brake_route_check.py` have a shebang but lost their executable bit in the
  radar fix's commits, which `check_shebang_scripts_are_executable` refuses. The bit is restored. opendbc had the
  reverse problem: `test_elesys_radar.py` was executable with no shebang. That bit is now cleared.
* The radar guard's fixture `elesys_radar_guard_frames.json.gz` was 198 KB, over the 120 KB that
  `check_added_large_files` allows. It is now 104 KB and still holds the same seven windows and every frame. It is
  stored by column, with times in whole ms, the speeds and the model's leads as float32 text, and radar points as
  integers in the DBC's steps, written only on new radar updates. All 42,116 values of the 1,002 frames decode equal
  to the old file's. The guard's 26 tests pass, and every documented mutation still fails its test.
* codespell reads `assertIn` as a misspelling. The guard's odometer test now uses `assertEqual` on the whole moving
  set, which is stricter.

The test counts in `docs/fork/README.md` and the CAR doc are corrected (test_elesys 103, test_brake_route_check 28,
test_shadow_learn 31, opendbc 49 files and `FORK.md`).

## 2026-10-09 — round 5 (build A): a lower speed limit asks, sunnylink shows the NSW data, and the HUD announces the coming limit

Owner decisions 5, 3, 1, 1b, 2 and 0 (D0.1, D0.3, D0.4 and the lint hygiene) of round 5. Nothing here changes how the car follows,
brakes or steers, other than Speed Limit Assist no longer lowering the set speed by itself.

* **Speed Limit Assist: a lower limit is a prompt, never a silent rewrite (decision 5, area SL, non-PCM cruise).** With
  SLA active and the set speed at the limit, upstream asked only for a new limit below 80 km/h; 110 -> 100 and
  100 -> 90 rewrote the set speed with nothing but a 5 s chime alert, at the same two places on every M4 commute.
  `apply_confirm_speed_threshold` now also asks when `not pcm_op_long` and the new limit is below the set speed. A higher
  limit still raises the set speed by itself.
* **A new limit counts once it has held for 1 s (decision 5, every car).** `SpeedLimitChangeHold`
  (`speed_limit/change_hold.py`, fork-owned beside upstream's `speed_limit_assist.py`; upstream's unused
  `SPEED_LIMIT_CHANGED_HOLD_PERIOD`) sits between the resolver and SLA in
  plannerd, and what it holds is what `longitudinalPlanSP.speedLimit.resolver` publishes, so card (the set speed it
  writes, the button a prompt asks for), selfdrived's alert text and the UI see the same limit as SLA; otherwise card
  would rewrite on the raw change while SLA waited. Only a change from one limit to a different one waits (20 plannerd
  frames); the first limit, losing it and the same one coming back pass at once.
* **Replayed** on the logged motorway windows: the resolver output from the log -> the hold -> SLA -> card's
  `VCruiseHelperSP`, the driver's own button changes applied, everything else the replay's. On e6a18c839 the same
  harness reproduces every logged event to the frame (a check on the harness); on this build:

  | route, t | log (e6a18c839 and earlier) | this build |
  |---|---|---|
  | fc 812.94, 110 -> 100 | set speed 100, chime | prompt at 813.89, times out 818.89, set speed stays 110 |
  | fc 1337.94, 100 -> 90 | set speed 90 | prompt at 1338.89, set speed stays 100 |
  | 10f 771.07, 110 -> 100 | set speed 100 | prompt at 772.01, set speed stays 110 |
  | 10f 1172.06, 100 -> 90 | set speed 90 | prompt at 1173.01, set speed stays 100 |
  | c8 747.64, 110 -> 100 | set speed 100 | prompt at 748.59, set speed stays 110 |
  | c8 1156.65, 100 -> 90 | set speed 90 | prompt at 1157.60, set speed stays 100 |
  | dd 728.30 / 730.31 / 732.31, 110/100/110/100 | set speed 100, 110, 100 | prompt 729.25; the limit back at 110 confirms itself 731.26 (its chime); prompt 733.25; set speed stays 110 |
  | dd 1091.31, 100 -> 90 | set speed 90 | prompt at 1092.26, set speed stays 100 |
  | de 1793.69, 90 -> 100 (rising) | set speed 100 | set speed 100 at 1794.59, no prompt |
  | de 2178.68, 100 -> 110 (rising) | set speed 110 | set speed 110 at 2179.58, no prompt |

  **dd's flip-flop is not suppressed by the 1 s hold**: each value held 2.0 s, longer than the hold. What the change
  does there is keep the set speed at 110 throughout; the driver sees two prompts with a self-confirm between them. A
  hold longer than 2.0 s would suppress it; 1 s was the decision. No limit in the decoded windows flipped back within
  1 s, so on these routes the hold only delays each prompt and each rise by 1 s.
* **sunnylink: the NSW data (decision 3, area NSW).** A new param `NswZonesStatus` (PERSISTENT, STRING, not BACKUP)
  holds one line, the last check's result and the device's time, e.g. `updated to 2026-10-04 · 2026-10-09 18:02 AEDT`.
  The downloader writes it when a check ends (weekly or asked for) and when a request is refused, never for progress,
  inside a try; it bumps `ParamsVersion` after it (blocking: two reports are two bumps), and when it clears a request
  it has taken. sunnylinkd's own `ParamsVersion` bump never worked on this device - it wrote a str to the INT param and
  the `TypeError` was swallowed (routes 115, 120, 121 have no `ParamsVersion` in `initData`) - and now writes the INT
  (`FORK(NSW-ZONES)`, an upstream bug). A request while driving is refused, `offroad only`, and not queued (D3.1). In the app, Cruise
  has its own "NSW Speed Zones" section (D3.2): the mode, Update NSW Speed Zones Now, the weekly toggle, and info rows
  "Installed NSW data" (`NswZonesVersion`) and "Last NSW check" (`NswZonesStatus`), both in `BLOCKED_PARAMS`. Every
  route's `initData` now carries the last check's result. That the app re-reads on `ParamsVersion` is still to be
  confirmed on the phone; until then the app's text promises only that the switch and the result show the next time
  it loads the settings.
* **The comma 4 HUD, option A (decision 1, area HUD).** The live speed, the speed-limit sign (with its school-zone
  lamps and electronic-sign styling) and the next-lower-limit row are gone from the top right, with their five settings
  and `HudNextLimit`; the stop timer stays, in the corner where it was drawn with the sign off. Moving, the top right is
  empty: on routes mw/stopped/tunnel the new build with Approaching Limit off is pixel-identical to e6a18c839 with
  Current Speed, Speed Limit Sign and Next Lower Limit off. Nothing on screen marks a school zone now (D1.3, accepted);
  a school 40 still raises the confirm prompt. Four things the removal would have broken are kept: the standstill
  banner is told every frame what the alert renderer draws (`StandstillBanner.observe()`, now in
  `HudRendererSP._update_state`), the cluster still hands the alert renderer to the HUD renderer, and the next-limit
  data rules live on in the coming limit (below). The confirm pill's 'limit 50 +5' note and the banner's pending sign
  now always show (there is no sign elsewhere) - today's sign-off behavior. A test fails if a removed key is read
  anywhere under `openpilot/`.
* **The confirm box flashes, then its dashes march (decision 1b, V3).** From the frame the dashed box is half visible
  its outline flashes solid twice (0.18 s lit, 0.18 s dashed: 2.8 a second, under 3 Hz), then the dashes walk
  clockwise at 30 px/s while the prompt waits. Only the outline moves: in the render test the digits are identical,
  frame by frame, to a still box. `hud_draw.dashed_rrect(phase=)` and `hud_model.box_outline()`. A critical alert still
  takes the screen on its next frame, mid-flash included. A new prompt flashes again - also one raised while the last
  box is still fading out, as on route dd's flip-flop - and so does a target or key changing under one.
* **The coming limit in the MAX number's place (decision 2, option C; new setting Approaching Limit,
  `HudApproachingLimit`, BOOL "1").** A limit lower OR higher than the one in force, from mapd's published look-ahead,
  once within 15 s or 500 m: the limit in the MAX font at 64 px in a dashed box, a down or up chevron, and an
  'in 300 m' pill that drains ('Near', under 50 m, drawn 'now'; the distance only counts down, unless mapd's figure
  comes back more than a second's run-down + 10 m higher, which is news). When the look-ahead ends AT the change (the
  distance left, run down by the car's speed, within 2 s of travel or under 50 m) it is held - 'now' - until the
  resolver's limit becomes it (3 s at most), then hands over in the same place: to the confirm box, or cross-fading
  into the stock MAX number. Lost further out (a missed 1 Hz message, the window shrinking as the car slows) it stays a
  distance, running down, for 2 s at most - never a jump to 'now'. It waits while the stock MAX number shows (a 'set
  speed changed' alert holds it back only that long, 2.5 s, not the alert's 5 s), is cut on the frame by any other
  alert, and counts as a top icon, so the driver-monitoring face makes way for it (about 13 s on the M4 approach,
  762.1-774.75).
  Never at a standstill, for a car-sourced limit, or in a tunnel (dead reckoning, or GPS still lost after it).
  Rendered over route 10f: the M4 110 -> 100 is announced from 762.1 ('in 300 m') to 774.7 and hands over to MAX 100
  at 774.75 as logged; with this build's Speed Limit Assist (the 100 counting 0.95 s later, then 'press -') it is held
  'now' 774.7-775.65 and the box takes the place at 775.7 - no frame with nothing, also with the prompt reaching the
  UI 1, 2 or 3 frames after the new limit (the coming limit fades while the box comes; the face never shows). Bringelly
  Rd's 50 -> 70, never shown before, is announced from 187.8 - as soon as the stock MAX number from the earlier confirm
  has gone - with the up chevron; braking for the red light there, 'now' shows only under mapd's own 50 m and for the
  3 s hold after its look-ahead went (196.7-199.7), and mapd's 65 m at 199.7 is drawn 'in 70 m' (fix round 1: before,
  '70 now' stood from 194.2 to 202.2 for a limit that never came). The M4 East tunnel shows nothing, also with mapd made
  to publish a limit ahead there, and a held 'now' ends on the frame dead reckoning starts. School and variable zones
  ahead are phase 2 (they need two new `liveMapDataSP` fields).
* **The old full-screen confirm drawing is gone (decision 0, D0.3).** `HudConfirmLimit`, `draw_pending_limit()`,
  `pending_icon()` and the `_draw_icons` hunk in `alert_renderer.py`: with Compact Speed Limit Prompts off the confirm is
  sunnypilot's own alert, pixel for pixel.
* **Settings (sunnylink Visuals > HUD):** eight toggles now - Stop Timer, Compact Take Control Banner When Stopped,
  Approaching Limit, Compact Speed Limit Prompts, Compact Disengage Notices, Compact Turn Notices, Planned Stop, Curve
  Speed. Removed params: `HudSpeedCluster`, `HudCurrentSpeed`, `HudLimitSign`, `HudSchoolZoneCue`,
  `HudVariableLimitSign`, `HudNextLimit`, `HudConfirmLimit` (a stored value on the device is left unread).
* **Watch on the next drive:** the M4 eastbound 110 -> 100 - the 100 top left from ~400 m with the bar draining, 'now'
  at the sign, then the flashing 'press -' box (or MAX 100); that the face's absence for those ~13 s does not bother
  you; that the box's march is not distracting on a long prompt (V2, flash only, is a one-line change). And two older
  rules that now come up at every motorway drop, not only below 80 km/h: while the 'press -' box is up, **+ does
  nothing** (the whole 5 s); and a **- pressed within about a second after the box has gone still confirms** - 110 to
  100 in one press. After that second a - is an ordinary 1 km/h step.
* **Tests.** `test_speed_limit_drop_prompt.py` (new, 19: card + selfdrived + the hold + SLA; seven of them fail with
  the old rule), the `Drive` harness in `test_speed_limit_map_strict.py` now has the hold; `test_downloader.py`
  `TestSunnylinkReport`; `test_settings_changes.py` `TestMapDataControls` for the new section. HUD:
  `test_hud_cluster.py` (the timer, `ApproachState` - window, both directions, the hold only once the change is
  reached and its five ends, a gap far out as a running distance, the window shrinking, route 10f's red light second by
  second, tunnels, car-sourced limits, the count-down and the jump it takes - `box_outline()`, the frame's alert
  looked up once a frame, the eight settings, `TestRetiredKeys`, the markers) and `test_hud_render.py` (rewritten: the
  top right empty while moving, the coming limit and its hand-overs to the box and to MAX, a missed look-ahead far out,
  the outline strip against a still box, a second prompt and a new target flashing again, a critical alert
  mid-flash, every setting off = stock); `test_sunnylinkd.py` and `test_downloader.py` write `ParamsVersion` and
  `NswZonesStatus` through the real params library.
* **Brake law v2 is gone (decision 0, D0.1).** "Measured brake law (testing)" (`HondaElesysBrakeLawV2`, batch 3) failed
  acceptance and never ran in the car. Deleted: `elesys_brake.py` and its 29 tests, its three call sites in
  `carcontroller.py`, `elesys_pedal_v2_window()` and the tuner's brake-gain hold (git keeps them: opendbc `8f844a79`,
  `41993458`), with its toggle on the big UI, the mici vehicle page and sunnylink, and its place in
  `initialize_params()`, `OFFROAD_ONLY_PARAMS` and statsd. The key is no longer registered: a stored value stays on the
  device unread, and a sunnylink restore skips it. CarParamsSP flag 32 is reserved like 16 - never set, ignored by the
  controller - and the `blaw=` tag on `hondadyn`/`hondashadow` lines always says `v1`. Gas law v1 and pump v5 stay as
  switch-backs (D0.2). **Proof:** through the real `CarInterface` on routes 10f, 115 and 120, CarParams, CarParamsSP and
  every sendcan frame are byte-identical to e6a18c839 with the setting absent and with it 0 (CAR doc 7.10).
* **The comma 3X Cruise panel's Honda toggle is gone (D0.4).** `layouts/settings/cruise.py` is upstream's file again
  (four hunks, 35 lines). `HondaDynamicTuningEnabled` itself is unchanged and is still set from Settings > Vehicle >
  Honda, the mici vehicle page and sunnylink.
* **Lint (decision 0, hygiene).** `ruff check openpilot` is clean (22 findings before): `card.py`'s unused
  `import json`, unused `noqa` comments and implicit string joins in `eps_lkas_flasher.py` / `eps_lkas_hook.py`, and
  `zip(..., strict=False)`, which behaves as before. The four `time.time()` calls ruff bans are wall-clock on purpose (a
  timestamp kept across boots and compared on a later one, a file name), so they carry `# noqa: TID251` with the reason
  rather than becoming `time.monotonic()`. `board.py`'s docstring now names `stage_board_firmware()` and
  `write_board_firmware()`.
* **Tests (part 3).** `test_elesys.py` `test_the_retired_brake_law_flag_runs_todays_law` (flag 32 sends today's 0x1FA,
  with either pump rule and with the retired C1 flag; flags 32 and 64 keep their numbers - it absorbs the older
  `test_brake_law_flag_alone_leaves_the_pump_on_v5`), `shadow_learn.brake_law_tag()` a plain `'-'` / `'v1'`; `test_elesys_pump_brake_flags.py` and `test_honda_elesys_pump_brake.py` cover the one pump
  flag and both retired keys (not registered, not handed over, their files set nothing); in
  `test_honda_dynamic_settings.py`, `test_retired_keys_are_gone_everywhere` also fails on `HondaElesysBrakeLawV2`,
  `BRAKE_LAW_V2_PARAM`, `brake_law_v2` or `elesys_brake` (`carcontroller.py` included), and
  `test_the_toggle_lives_on_the_honda_panel_only` replaces the two-panel check.

## 2026-10-09 — radard's clutter guard for the true radar speed

The scale fix (next entry down) makes a stationary radar return read as stopped, and two upstream paths in radard can
make such a return the lead below about 36 km/h ("What can get worse" there). radard now has a guard against that, on
`HONDA_ELESYS` only: `CarParams.brand` is `honda` and the fingerprint is in `HONDA_ELESYS`. Every other car runs
upstream's radard unchanged. The guard is `openpilot/sunnypilot/selfdrive/controls/lib/elesys_radar_guard.py`, called
from the `FORK(HONDA_ACCORD_9G_AU)` places in `openpilot/selfdrive/controls/radard.py`. It is a separate change from
the scale fix, in four commits: the guard; its review fixes (moving tracks, the camera hysteresis, the give-ups
written down); a second review round (a track counts as moving only when its own range agrees, counted in radar
updates, and the hold); and a third (the held lead marked, so that only the MPC sees it, what the hold does at
walking pace written down, and a non-finite vEgo). Nothing has reached the car.

* **The camera match.** A radar track slower than 3 m/s may stand for the camera's lead only if the camera does not
  say that lead is faster than the track by more than a tolerance. The tolerance is 3 m/s up to 20 m of camera range,
  then grows 0.15 m/s per meter, up to upstream's 10 m/s from 67 m. Tracks at 3 m/s or more, and any track faster
  than the camera's lead, are left to upstream: the guard only removes leads that would brake harder than the camera
  asks. Disagreeing tracks are removed before radard picks its match, so a track that agrees can still be matched. If
  none agrees, the lead is the camera's.
* **The low-speed override** (below 4 m/s) takes a **moving** track exactly as upstream does. Moving is counted in
  radar updates (the radar reports at 10 Hz; radard runs at 20 Hz and sees every reading twice, so the first version's
  "5 frames" was 2.5 readings) and must be backed by the track's own range: its point in the world (range plus the
  car's travel) must move away at 0.7 m/s or more, and at least half as fast as the radar says. A track is latched as
  moving, for the rest of its life (a car that stops is still a car), once its raw speed has read 1 m/s or more for 3
  radar updates in a row and 0.5 s of its range agrees. It is moving now while its filtered speed `vLeadK` has read
  1.5 m/s and its raw speed 1 m/s for 2 updates and its range agrees; a track too new to have 0.3 s of range (a
  cut-in) is taken on its speed alone. Only moving away counts. Any other track the override takes only when radard
  has a confident camera lead and the track is within 1.5 m of that lead's distance or within 1 m/s of its speed.
  "Confident" has hysteresis: radard's filtered prob must rise above 0.55 and stays confident until it falls to
  radard's own 0.5, so a single frame just over 0.5 does not switch it on. Otherwise the lead is what the camera path
  gave: the camera's own lead, or none.
* **The hold.** When that leaves radard with no lead at all, the closest in-path track the override refused, once
  seen for 5 radar updates, still stops the plan accelerating toward it. It becomes a lead at the car's own speed,
  not accelerating, at the MPC's desired distance for that speed on its shortest time gap (6 m + 1.25 s x vEgo, from
  `long_mpc`). The planner takes the lower of the MPC and e2e, so the MPC holds the plan at about 0 (aggressive) or
  eases off slightly (standard, relaxed); it does not brake for the object as for a stopped car. Its distance is not
  the track's range, and its `modelProb` is 0, so it raises no FCW. **Below the car's stopping speed (0.8 m/s)
  holding speed is a stop**: the planner asks to stop and, from standstill, does not pull away while the track stays
  held, whatever its range (CAR doc 5.3). **A held lead is a lead for the MPC only.** It is marked (`radarTrackId` =
  -2 - the track's id, `held_lead.py`), and every other reader of `leadOne` skips it. These are DEC, `hasLead` (the
  dash's lead icon, 0x500, shadow_learn), the e2e alerts, the onroad chevrons and path, the developer UI, the comma
  4 rail and `brake_route_check.py`. So during a hold the dash shows no lead.
* **Stopped cars are kept.** A stopped car that the camera also sees as stopped or slow is matched as before, at any
  range. The camera's lag on a stopped queue far ahead is inside the tolerance. On route c0, track 809 runs from 117 m
  to 5 m while the camera reads it at 8-12 m/s beyond 65 m; every frame upstream matched to it is unchanged.

* **Why these numbers.** radard was rerun on 14 routes: 01, 06, 07, 08, 10, all of 14, c0, c8, c9, 10f, 113, 115,
  120 and 121, 479,301 frames. A stationary track counts as clutter when the car drove past its point within 5 s and
  the track never moved.
  - **Moving radar matches, camera faster than radar, 99th percentile:** 1.6 m/s within 20 m, 2.0 at 20-30 m, 2.3
    at 30-45 m, 4.2 at 45-60 m, 5.0 at 60-80 m. The tolerance is above that at every range.
  - **Clutter matches:** the camera is faster by a median 3.6 m/s at 10-20 m and 7.6-8.1 m/s at 20-45 m. There are 3
    clutter frames beyond 45 m.
  - **Stationary tracks that are not clutter, 99th percentile:** 2.4 m/s within 20 m, then 5.7-9.8 m/s at 20-80 m,
    because the camera is slow to see that traffic has stopped. That is why the tolerance grows with range and
    reaches upstream's 10 m/s. Between 20 and 67 m it deliberately stays below that 99th percentile, because the
    clutter's median is in the same place: a stopped car there that the camera still reads as fast goes to the
    camera's lagging lead, roughly as with the old half-scale decode. In the replay below that costs 0.9 s of radar
    lead on a real object engaged at 4 m/s and over (2.7 s in all), and no engaged stop brakes later than the old
    decode for it.
  - **Not "a few vStd".** On the current model (routes 10f-121) `leadsV3` `vStd` and `xStd` read up to 59874, so a
    tolerance in vStd would pass everything. The tolerance is in m/s.
  - **The override.** Without a confident camera lead it took a track on 9,056 frames, 56% of them clutter. With one,
    a track within 1.5 m of the camera lead's distance is clutter on 2-9% of frames, and one within 1 m/s of its
    speed on 2%. At 1.5-2 m/s that rises to 27%.
  - **Moving.** Of 548 tracks that latch as moving with the car under 4 m/s (third commit), the track's world speed
    over 0.75 s either side of the latch is 0.7 m/s or more on 533 and under 0.3 m/s on 5, all 30-59 m away and at
    least 1.1 m off the path. A plain per-frame `vLead >= 1` test is worse: it flickers on vehicles creeping at about
    1 m/s, and it takes noise spikes on stationary tracks. A count of speed readings alone is not enough either: route
    07 t=1128.23-1128.78, track 1796, a return that appeared 0.2 s earlier at 8.8 m, read 3.7-3.9 m/s for six radar
    updates while its point in the world stayed within 11755.0-11755.9 m, and the car later drove through that point.
    The second version latched it and the replay braked to -3.5 for 1 s (disengaged). Its range said 1.4 m/s against
    the radar's 3.9, so the half-the-radar-speed test rejects it. Route 120 t=17.7 (track 74: 0.1, then 2.0 for
    three readings, then 0.2 m/s) does not latch either.

* **Through radard** on the same routes, guard off against guard on:
  - radar leads counted as clutter: 6,186 frames → 801 (engaged 310 → 121);
  - radar leads on moving tracks handed to the camera: 214 of 213,707 frames (0.1%);
  - radar/camera switches of the lead: 6,323 → 6,102.

* **The plan replay.** Each tree's `RadarInterface`, radard and `LongitudinalPlanner` ran on the logged model and car
  state (`replay_plan.py`, the replay used for the scale fix), three ways: the old decode, the true scale without the
  guard, and the true scale with it. 13 routes (121 has almost no leads), 210 min engaged.
  - **FCW frames:** 0 / 3 (c8 t=2321.1, disengaged) / 0.
  - **Engaged episodes with `aTarget` at or below -2 and at least 1 m/s² below the old decode:** 6 without the guard,
    3 with it. The 3 left are the same with and without the guard, and all are real moving leads: route 10 t=111.2
    (4.7 m/s), route 14 t=2325.4 (6.5 m/s) and t=2906.0 (17.1 m/s). Engaged or not: 226 → 96.
  - **The named events:**

    | event | true scale, no guard | guard | logged (old decode) |
    |---|---|---|---|
    | route 14 t=194.3-195.4, 7.8 m/s | -2.75 | +0.96 to -0.42, on the camera's lead at 8 m/s | -0.2 to -2.3 |
    | route 06 t=1209.5, 3.5 m/s | -2.14 | -0.38 to +0.43 (driver on the gas at t=1210.1) | -1.4 |
    | c9 t=2379.0, 8.4 m/s | -3.34 to -3.50 | +0.39 to +0.48 | -3.0 to -3.2 |
    | c8 t=2320.8-2321.1, 7 m/s, disengaged | -3.50 and an FCW | -0.9 to +0.1 | -2.5 to -2.8 |

    c9 and c8 are false brakes that the logged plan already had, so the guard also removes phantoms the car has
    today.
  - **Moving vehicles at walking pace are kept.** Below 4 m/s, a moving radar lead that the true scale uses and the
    guard does not: 5.4 s in all, 0.45 s engaged (29.3 s and 1.5 s before the moving-track rule). The plan matches
    the true scale's on c9 t=288.8-289.3 (a car in the lane at 8.8 m doing 2.1 m/s, closer than the camera's lead:
    -1.26, it was +0.23 to -0.18), 08 t=1207.8 (a car at 3.8 m closing at 2.4 m/s: -1.85, it was -0.68) and 10f
    t=2757.2-2757.5 (a vehicle creeping 4 m ahead that the camera rates 0.4-0.5). Not taken: c8 t=2829.9, a track
    that sat still for 1.5 s, jumped 1.1 m and read 1.5 m/s for two radar frames, at a point the car then drove
    through; and the frames before a creeping vehicle has read 1 m/s for 0.25 s (below). Disengaged, the second
    version braked harder than the first in 9 episodes, 6 of them a single frame. That review said "all on a track
    that had been seen moving"; that was wrong for one of them: route 07 track 1796 (above) never moved. It, c9
    t=180.1 (track 611) and 10f t=2800.96 (track 6716) were the latched-clutter episodes the next review found.
  - **Flicker.** The camera hysteresis changes 18 frames on the 14 routes, none engaged. The one-frame dips the review
    found at route 06 t=1265.5 and t=1303.45 come from radard's own camera match (upstream's prob > 0.5, on a slow
    track the camera agrees with), and route 14 t=195.04 is the camera's own lead; the guard does not change them.
    Disengaged one-frame dips of 1.5 m/s² or more: 62 with the first version of the guard, 65 now.
  - **What the scale fix gained is kept.** The phantoms it removed at speed (route 120 t=116.6, 10f t=2065) stay
    removed. The c0 approach to a stopped queue is identical, frame for frame, except one frame at t=253.96, where
    another stationary track of the queue at 68.8 m is matched.
  - **Engaged time on a stationary radar lead at 0.3-4 m/s:** old 77 s, true scale 161 s, guard 113 s. On 98.0% of
    the guard's frames the camera has a confident lead within 3 m of it, under 1.5 m/s: these are stops behind
    stopped cars.
  - **Stops behind a car from above 3 m/s:** 88, 36 of them mostly engaged. On those 36 the plan's -0.5 and -1.0
    m/s² onsets are never later than the old decode's, and its firmest value is never more than 0.06 m/s² softer.
    That count leaves out the stop at route 06 ts=1312.4, which is the night case below: its approach was classed
    as mostly disengaged because the driver took over, but all 19 of its frames that are softer than the old decode
    were engaged, the worst by 1.41 m/s². Route 10 ts=443.0 has 12 engaged frames up to 0.48 softer; the true scale
    without the guard is the same there.
  - **Unchanged elsewhere.** Engaged `aTarget` is identical with and without the guard on 98.7% of frames. Closing on
    a slower radar lead, it is within 0.2 m/s² on 98.0%; the rest are the frames in the next bullet.

* **The third commit, replayed** the same way (13 routes, 210 min engaged; against the second version):
  - **FCW:** 0. **Engaged episodes at or below -2 and 1 below the old decode:** the same 3. Engaged or not: 96 -> 73.
  - **Route 06 t=1307.0-1309.35** (the night case below), engaged: the plan's maximum is -0.01, it was +1.00; over
    t=1306.35-1309.3 it stays at -0.53 to -0.01. **t=1309.5-1310.3**, when track 2652 starts to move: -0.17, it was
    +0.96 (the planner had been seeing no lead the frame before; now it has been seeing the held one).
  - **Engaged, the plan at +0.2 or more where the old decode brakes, by 0.5 or more**, on a radar lead the true scale
    has, below 4 m/s: on objects the car stopped short of 2.4 s -> 0.2 s; on clutter it drove through 6.45 -> 0.35 s.
    The review's count of the same (radar leads the guard dropped): 2.15 s -> 0, and its engaged episodes where the
    plan sits 0.5 or more above the old decode on such a lead: 12 -> 1 (route 06 t=1265.2, two frames, clutter).
  - **The hold** ran 44.7 s engaged: 30.7 s on clutter the car drove through, 9.85 s on objects it stopped short of,
    3.8 s on tracks that moved later. Engaged, the plan is 0.5 m/s^2 or more firmer than the second version on 7.3 s,
    never by 1 to below -1, at worst -0.83 (route 06 t=1265.5, clutter, where the old decode braked to -0.78 and the
    true scale to -1.28), and it is never 0.5 or more softer. Near standstill what decides a launch is the stop
    request (`shouldStop`), not `aTarget`, and the hold asks to stop below 0.8 m/s. Engaged, it adds 0.8 s of stop
    requests where the second version had none. These are route 07 t=1241.9-1242.0 at 0.4-0.5 m/s and route 08
    t=72.5-73.1 from 0.8 m/s down to the stop, and the old decode asked for the same stop on every one of those
    frames. At standstill, where the second version would have launched, the hold keeps the car stopped on one frame
    (0.05 s, route 08); over all 4,015 s of standstill the hold ran 0.35 s. (The figure this line
    gave before, 0 s with the plan at 0.05 or less where the second version gave over 0.2, measured `aTarget`, which
    does not gate a launch.)
  - **Moving leads:** below 4 m/s, a radar lead reading 1 m/s or more that the true scale uses and the guard does not
    take: 5.4 s -> 9.55 s, engaged 0.45 -> 0.55 s. The range test refuses more of them, not fewer. (This line said
    4.7 s and 0 before, because it counted a held lead of the same track as taken; a held lead's speed and distance
    are made up.) 5.05 s of the 9.55 are held, including all 0.55 s engaged. Part of it is intended: spike tracks such
    as 07's 1796 and 120's 74 read as moving. Engaged, the plan there is never softer than the second version's.
    Route 06 t=1209.7 plans -0.65 against +0.26 (old decode -1.1), route 120 t=17.7 +0.51 against +0.65, and the other
    three episodes are identical.
    Route 07 t=1128.2-1130.1: -0.36, it was -3.50. c9 t=180.0-180.3: -0.42, it was -2.18 (track
    611 no longer latches). 10f t=2800.8-2801.2 stays at -2.09: track 6716's own range moves
    forward 1.3 m in 1 s, so by every test here it was moving; the car then drove through its point.
  - **c9 t=288.79**, the car in the lane: taken from its second radar update, 0.1 s later than the true scale.

* **The fourth commit, replayed** the same way (13 routes, 469,942 frames, against the third commit):
  - **The plan does not change.** `aTarget`, `shouldStop`, FCW and every `leadOne` field but `radarTrackId` are
    identical on every frame. `radarTrackId` carries the mark on exactly the 7,768 held frames (388.4 s, 44.7 s
    engaged), each as -2 - the held track's id.
  - **`hasLead`** (the dash's lead icon) is off on those frames: 44.6 s less lead shown engaged. It toggles 2,705
    times (third commit 3,043, second 2,737, old decode 3,121).
  - **DEC, what-if** (sunnypilot's real `DynamicExperimentalController` over the 13 routes, fed each version's
    `leadOne`; DEC was off on every frame of them). With the third commit DEC would sit in ACC where the second
    version is blended on 26.65 s engaged. On 2.1 s of that its plan is 0.5 m/s² or more above the second version's,
    and on 0.8 s of that the second version brakes: route 08 t=71.5-71.8, an e2e stop from 4 m/s with tracks at 16-20 m
    in the path, gives +0.47 against -0.84. Closed loop, the car would roll on toward the stop at walking pace. With
    the mark DEC skips the held lead: 0 s in ACC where the second version is blended, 0 s with its plan 0.5 or more
    above the second version's, and its mode differs from the second version's on 0.25 s engaged.
  - **A non-finite `vEgo`** no longer poisons the guard's odometer. It used to stay NaN for the rest of the drive,
    and then no track latched as moving (found by the review's fuzzer).

* **What the guard gives up.** The camera is the only thing in this data that tells a stationary return from a real
  stationary object (track age, distance jumps and range-rate residual all overlap between the two). So below 4 m/s
  a stationary object that only the radar sees no longer stops the car: since the third commit the guard holds the
  plan for it (no acceleration toward it), and the stop rests on the camera, e2e and the driver. Engaged, the guard drops about as much real-object radar lead as clutter at walking pace, and **the losses
  fall mostly at night**: real objects 7.1 s per engaged hour on night routes against 3.1 s/h in daylight (clutter
  8.9 against 0.7 s/h). 9 engaged episodes plan at least 0.5 m/s² softer than the true scale on a real object.
  - **Route 06 t=1306.3-1309.8, engaged, at night, 2.6-3.4 m/s: the worst case.** Something wide and stopped in the
    path (tracks 2630, 2633 and 2634 side by side, 20 m closing to 13 m), and the camera reads junk at prob 0.03-0.45.
    The old and true-scale plans brake to -0.6; with the first two versions of the guard the plan held +0.4 to +1.0
    m/s² for about 3 s. **Once the car is actually driving on that, it is worse than the open-loop replay shows**:
    about 1 s of +1.0 takes the car from 3.4 to over 4 m/s, and above 4 m/s there is no low-speed override, so radard
    has no lead for a radar-only stationary object at all. The hold (third commit) stops that: the plan stays at -0.5
    to 0.0. It still does not stop for the vehicle. Track 2652 then starts moving off at 2 m/s and the guard takes it
    from t=1309.8. The driver stopped about 6 m behind the vehicle; the camera only found a stopped lead at 5.6 m once
    the car had stopped.
  - **Route 07 t=1240.7, 1.4 m/s.** A stationary return at 6 m, which the camera saw at the same distance with prob
    0.13-0.17. The old and the true-scale plans brake to -0.4/-0.6, and the logged car stopped. With the guard the
    plan holds +0.4 and falls to -0.27 over 1.2 s, as e2e brakes; then the driver took over.
  - **Route 06 t=1209.4-1210.0.** A car 7 m ahead that reads stationary until t=1209.7, then moves off at 2.2 m/s;
    camera prob 0.29-0.53. Old -0.5 to -1.1; with the guard -0.4 to +0.4 until it takes the moving track at
    t=1209.9. In the log, the driver pressed the gas there.
  - **In daylight, a vehicle creeping close ahead.** At walking pace this radar reads a vehicle creeping at about
    1.5 m/s as 0.3-1.2 m/s, so until a track has read 1 m/s for three radar updates, with its range agreeing, it
    counts as stationary and needs the camera. Route 10f t=2756.4-2757.2: a vehicle 4-5 m ahead, camera prob
    0.27-0.48; the true scale brakes to -1.5/-2.0, the second version had no lead (+0.6 to +0.9), the hold gives +0.3 to
    +0.45; from t=2757.25 the guard takes track 6567. Route 10f t=2851-2853 (a vehicle 5-8 m ahead reading 0.5-1.0
    m/s, which then drives off) is never taken as moving.
  - **A vehicle coming toward the car** (reversing toward it, rolling back on a hill, or oncoming in the path on a
    curve) never counts as moving; with the camera unsure it is only held, where upstream brakes. Route 14 t=145.5,
    disengaged: track 59 at 11.3 m reading -1.55 m/s, old -3.46, true scale -3.50, guard -0.97. Latching such tracks
    on the same range test was tried and dropped: it admitted clutter (route c8 t=2800.2, a return at 2.6 m that read
    -1.2 m/s for three updates as its range jumped, then sat still: -3.5 for 0.85 s, disengaged, even when limited to
    tracks closing at 2 m/s or less; without that limit, six more disengaged one-frame harsh brakes on tracks closing
    at 2.6-3.9 m/s), and it gained nothing engaged (0.1 s of engaged radar lead, with no plan change).

* **How to judge it.** On the first drive with stop-and-go traffic:
  - the firm false braking at 10-36 km/h and the FCWs in town should be gone;
  - **in night crawl and very close stop-and-go, cover the brake.** The failure to watch for is the car pulling
    forward, or not slowing, with a vehicle close ahead, most likely in the dark or when the vehicle ahead is
    creeping. With the hold the car should no longer speed up toward something only the radar sees, but it does not
    slow for it either. Brake, and note the time;
  - replay that route through `replay_plan.py`: the stationary radar lead at walking pace should come with a confident
    camera lead at the same distance, and a moving radar lead should be taken as upstream takes it.

  The scale fix's interim guidance (next entry down) still applies until such a drive: no engaged driving in car
  parks or driveways, and engaged stop-and-go and close follow are unvalidated.

* **Tests.** `openpilot/sunnypilot/selfdrive/controls/lib/tests/test_elesys_radar_guard.py` (new, 26 tests) uses
  logged frames in `fixtures/elesys_radar_guard_frames.json.gz`: 10f t=2737-2746 and t=2753-2758, c8 t=2318-2322.5,
  c0 t=249-266, c9 t=286.5-289.4, 07 t=1126-1130.2 and 06 t=1303.5-1311. Each frame says whether it carries a new
  radar update. Each window goes through radard with the guard on and off.
  - **10f, near-range returns at walking pace:** without the guard every frame of t=2740.25-2745.55 is a stationary
    radar lead, more than 40 of them under 6 m. With it, while the camera is not confident the returns are only
    held, and the 5 radar frames left agree with a slow camera lead and are farther away than it.
  - **c8, the false-FCW frames:** the camera's lead at over 5 m/s instead of the stationary tracks. The real car that
    cuts in at t=2321.19 (track 5751, 7.8-8.0 m/s) is matched with and without the guard.
  - **c0, the stop behind a stopped queue:** every frame upstream matched to track 809, from 117 m to the stop at
    5 m, is unchanged. That includes the frames where the camera lags at 8-12 m/s, and below 4 m/s through the
    low-speed override.
  - **10f, a vehicle creeping 4 m ahead:** t=2757.25-2757.47, with the camera under 0.5, the lead is moving track 6567,
    as without the guard. Also pinned: before the track has been seen moving it is only held.
  - **c9, a car in the lane closer than the camera's lead:** track 946 at 8-8.8 m doing 2.1 m/s while the camera is
    sure of a car 9-20 m ahead; from t=288.89, its second radar update, the same leadOne as without the guard.
  - **07, a speed spike on a stationary return:** t=1128.2-1129.6, track 1796 never counts as moving; it is only held.
    Without the guard it is the lead at 3.7-3.9 m/s.
  - **06 at night, the known give-up:** t=1306.35-1309.30 the held lead with the guard, a stationary radar lead without
    it; then moving track 2652 with both. If a change brings the radar's stop back here, check route 10f's near-range
    clutter too.
  - **Unit tests:** the gate (`HONDA_ACCORD_9G_AU` only, not another Honda or another brand), the constants against
    radard's, `DT_MDL` and `long_mpc`'s, the tolerance at each range, the one-sided check, the override's conditions,
    the camera hysteresis (route 06 t=1303.45's single frame at 0.53), counting in radar updates, the range-backed
    latch and its reset, a speed spike whose range does not follow (routes 07 and 120), a cut-in taken after two
    updates, a track coming toward the car (not moving), and the hold (its values, and only with no other lead).
    Fourth commit: the hold through the real MPC, on every personality at 0-3.9 m/s (within 0.05 of 0; a stop
    request exactly below 0.8 m/s); the mark; `hasLead` through the real planner's `publish()` and DEC both skipping
    a held lead; a NaN and an inf `vEgo`. `test_hud_cluster.py` (the rail's planned stop) and `test_brake_route_check.py`
    (28: a held lead is no stopped car) pin those two consumers.

  The 10f near-range and c8 tests fail with the guard off. The creeping-10f and c9 tests fail on the first version
  of the guard (no moving-track rule). The 06, 07 and both 10f windows fail without the hold; the 07 window and the
  spike unit test fail without the range test. The c0 test passes either way: it pins that the guard changes
  nothing there. Without the mark, 9 guard tests fail. Without its `real_lead()`, the DEC test, the `hasLead` test
  and the `brake_route_check` test each fail. Without the finite check, the odometer test fails.

Under the hood: no opendbc change; the submodule stays at `83c8b5b0`. The guard's thresholds and the data behind them
are in the module docstring. The mark is `openpilot/sunnypilot/selfdrive/controls/lib/held_lead.py`; its readers are
listed in CAR doc 5.3. Docs: CAR doc 4.8 and 5.3, `docs/fork/README.md`.

## 2026-10-09 — the radar's relative speed was read at half its value

The Elesys radar's track speed (`REL_SPEED`, in the hand-written `honda_accord_2015au_radar.dbc`) was decoded at
1/128 m/s. The radar sends it at 1/64 m/s. So openpilot saw every radar track closing or pulling away at half its real
speed. The same went for `vLead`, `vLeadK` and `aLeadK` of every lead that came from the radar, which is 84-97% of the
lead time while moving on the six routes below. The DBC now says 1/64 on all 13 track messages (0x410-0x417 and
0x420-0x424). Nothing else changes. Nothing has reached the car.

* **What it did on the road.** Route 000000c0 closing on a stopped queue at 15 m/s: the radar put the car ahead at
  7.4 m/s, half of the 14.7 m/s closing speed. The planner's lead model therefore had it moving away at half our speed
  while it was standing still. The model's own lead swung between 0.8 and 8 m/s until t≈256 and read 0.1-0.6 m/s
  after it; experimental mode's e2e plan did most of the braking. Replayed with the fix, the radar lead reads -0.15 to
  +0.25 m/s through the whole approach:

  | t (s) | vEgo | model lead v | logged radar vLead | fixed vLead | dRel |
  |---|---|---|---|---|---|
  | 253 | 14.7 | 7.6 | 7.36 | -0.03 | 105 m |
  | 256 | 12.0 | 6.8 | 6.04 | 0.03 | 64 m |
  | 259 | 8.4 | 0.3 | 4.35 | 0.18 | 33 m |
  | 262 | 4.6 | 0.1 | 2.49 | 0.25 | 13.5 m |
  | 264 | 1.6 | 0.1 | 0.95 | 0.16 | 6.4 m |

  t is from the first logged event; the earlier study's clock is about 2 s behind it, so its "t≈251" is this table's 253.

* **The logged CAN.** On routes 113 and 120, the bus-1 track frames were decoded through each tree's own DBC
  (`CANParser`). For each 1 s window of one track, the rate of change of `LONG_DIST` was fitted against `REL_SPEED`:

  | route | group | before: slope (median ratio) | after: slope (median ratio) | windows |
  |---|---|---|---|---|
  | 113 | A (0x410-0x417) | 2.010 (2.021) | **1.005** (1.010) | 7464 |
  | 113 | B (0x420-0x424) | 2.073 (2.009) | **1.036** (1.004) | 267 |
  | 120 | A | 2.025 (2.012) | **1.012** (1.006) | 9939 |
  | 120 | B | 2.370 (1.998) | **1.185** (0.999) | 19 |

  B has few windows: its tracks are oncoming cars, and 120's 19 windows give a loose fit, so the median ratio is the
  better measure there.
  - **Stationary objects** (windows whose range rate is -vEgo) read `REL_SPEED` = -0.498 x vEgo before and
    -0.997/-0.996 x vEgo after.
  - **On the other routes** (c0, 10f, 115, 121) the A-group slope after the fix is 0.990-1.011 and B's median ratio is
    1.002-1.011.
  - **Only the factor was wrong.** Each fixed value is exactly 2x the old one on every frame, and `LONG_DIST` is
    identical. Byte 4 bits 7:6 are never set and negative values sign-extend from bit 37, so the 14-bit signed layout
    stands. The other speed on the radar bus, `0x300 VEHICLE_SPEED`, reads 0.99 x vEgo in km/h and was already
    right.

* **Through radard.** On six routes (c0, 10f, 113, 115, 120, 121) the logged CAN was replayed through this tree's
  `RadarInterface`, and radard was run on the logged `modelV2`/`carState`, once with the fixed decode and once with
  the old one. The old-decode replay reproduces the logged `radarState.leadOne` on 95.3-99.8% of frames.
  - For radar leads, the rate of change of `dRel` against `vRel` goes from 2.01-2.04 to **1.00-1.02** (five routes;
    121 has almost no leads).
  - The radar-or-camera choice barely moves: the radar-sourced share of the lead changes by -1.4 to +0.2 points, and
    the source differs on 0-1.5% of lead frames. The camera match in radard uses `vRel`, but its speed term rarely
    changed which track it picked.

* **What changes in the car.** Every radar lead now has its real speed relative to us.
  - **Closing on slower or stopped traffic,** the longitudinal MPC sees the real closing speed and brakes earlier.
    Before, it saw about vEgo²/20 m more room than there was, 11 m at 15 m/s.
  - **Behind a lead that pulls away,** it sees the lead's real speed and follows sooner.
  - **FCW** (upstream's crash check on the MPC's lead trajectory) can now fire on a fast closing that it could not see
    before.
  - **Experimental mode hides some of the benefit, none of the harm.** e2e is the plan in about half of low-speed
    following, and the planner takes the lowest plan, so the earlier braking shows most in chill mode or wherever the
    radar lead's plan is the one that binds. For the same reason a harsher false MPC plan (below) always wins in
    either mode.
  - **The stop and the pull-off are not camera-only.** The radar reports no tracks while the car is stopped, but they
    come back at 1-5 km/h, and below 4 m/s radard's low-speed override takes the closest radar track within 1 m of the
    path and 0.75-25 m ahead without asking the camera. On six crawl-heavy routes (01, 06, 07, 08, 10 and all of 14:
    8.1 min of engaged driving at 0.3-4 m/s) the replayed lead is a stationary radar track for 120 s with the fix,
    against about 19 s with the old decode.

* **What can get worse: false hard braking on stationary returns below about 36 km/h.** A stationary radar return
  used to read as a lead doing half our speed. Now it reads as stopped, which is correct, so when radard makes it the
  lead the MPC brakes for it as for a stopped car. Two unchanged upstream paths in radard let that happen:
  - **below 4 m/s, the low-speed override** (`openpilot/selfdrive/controls/radard.py` `potential_low_speed_lead`,
    :102-105, used in `get_lead`, :173-180). It needs no camera confirmation and checks no speed;
  - **whenever the camera lead is under 10 m/s, the camera match** (`vel_sane`, :133) accepts a stationary track:
    `|vLead - camera v| < 10` passes. At speed the fix does the opposite (next bullet).

  At walking pace the near-range returns are often clutter. On 10f at t=2740-2745, tracks 0x410 and 0x414 sit at 4-6 m
  reading -2.5 to -3.0 m/s (about -vEgo); their distance closes, then jumps back. Such tracks jump by more than 0.4 m
  in 4-10% of frames, against 1% for moving tracks, and `FLAG_B21`/`FLAG_B22` (`COASTING` since 2026-10-24) do not tell them apart. Measured by
  replaying the plan with the old and the new decode, counting episodes where the new `aTarget` is at or below -2 and
  at least 1 m/s² below the old one:
  - **Nine routes** (c0, c8, c9, 10f, 113, 115, 120, 121, the first 963 s of 14): 144 episodes. 94 below 4 m/s, 93 of
    them on a stationary radar lead and 67 where the car drove past the point within 3 s (63 s of such frames in
    0.28 h of crawling, about 6%); 39 at 4-10 m/s; 11 at 10 m/s and above. Only 2 engaged.
  - **Six crawl-heavy routes** (01, 06, 07, 08, 10, all 76 min of 14; 0.59 h engaged below 10 m/s): 75 episodes, 10
    engaged, 6 of those with the gas pressed. Engaged without gas: route 14 t=194.3-195.4, -2.75 m/s² for 0.9 s
    against the old -1.17 at 7.5 m/s, on a stationary return 12.4 m ahead and 1.4 m to the side while the camera lead
    was 17.8 m ahead doing 8.2 m/s, and the car drove past it; route 06 t=1209.5, -2.14 against -1.07. (Route 10
    t=110.6 is a real slower lead.)
  - The plan can ask for -3.5 m/s², past the car's 2.6 m/s² brake ceiling. On c8 at t=2321.1 (disengaged) the same
    mechanism raises a false FCW on clutter, -3.5 for 0.8 s: the only new FCW in the replay.
  - Engaged, off the gas and at walking pace, the plan itself rarely moved: of the 120 s above, the new `aTarget` was
    below -1.5 and 0.5 under the old one for 0.7 s. The owner's gas overrides at the same spots (old plan -1.4 to
    -1.9) suggest he already overrides milder phantom braking there.

  The fix is radard's clutter guard, the next entry up, a separate commit on the same day. The guard rejects a
  camera match whose track is much slower than a confident camera lead, and it requires the camera before the
  low-speed override takes a stationary track. **Until a stop-and-go drive on the guard is judged:** no engaged driving in car
  parks or driveways, and treat engaged stop-and-go and close follow as unvalidated. Without the guard, expect
  occasional firm false braking below about 36 km/h, most of it at walking pace, and override it with the gas.

* **What it removes at speed.** When the camera lead is over 10 m/s, the same match check now rejects stationary
  returns that the old decode passed (their half-scale vLead was over 3 m/s, which `vel_sane` also accepts):
  - route 120 t=116.6, engaged at 16.5 m/s: a stationary return read at 7.55 m/s made the logged plan brake at
    -2.31; with the fix the plan is -0.10 to -0.49;
  - 10f t=2065, engaged at 22 m/s: logged -0.94 from a return read at 11.1 m/s, -0.05 with the fix.

* **Checked, and left alone: nothing was tuned on the half-scale value.**
  - `radar_interface.py` passes `REL_SPEED` straight through.
  - radard is upstream's, and its camera match and Kalman filter assume the true scale.
  - In the fork, two places read a lead's speed:
    - the HUD's standstill banner (`LEAD_DEPART_MS`, 1 m/s);
    - `brake_route_check.py`'s stopped-lead tests (`vLead` < 0.5 and < 0.1).

    Both are physical thresholds that apply at or after a stop, where the radar has no tracks. Nothing in opendbc's
    Honda code reads a lead's speed.
  - **Logs recorded before this change still carry the half-scale `vRel`/`vLead` in `radarState`.** Any analysis of
    those routes that reads the radar lead's speed (the c1weak study, `brake_route_check.py` on older routes) reads
    the old numbers. That affects nothing at the stop itself, for the reason above.

* **How to judge it.** Drive it in chill mode and in experimental mode, and replay the first route recorded on this
  build, with stop-and-go traffic in it: the radar lead's d(`dRel`)/dt against `vRel` should be about 1.0 above
  4 m/s. Watch for:
  - earlier, smoother braking toward slower and stopped traffic, and none of the phantom braking at speed above;
  - quicker following when the lead pulls away;
  - sudden braking with nothing in the path at walking pace and at 10-36 km/h, and FCW in town: the false brakes
    above. Override with the gas and note the time.

  The walking-pace numbers come from the six crawl-heavy routes: the nine-route replay holds only 1.1 min of engaged
  driving at 0.3-4 m/s. On those six routes the old-decode replay matches the logged plan within 0.1 on only 68-94%
  of engaged walking-pace frames (99-100% on 10f-121), so the magnitudes there are approximate.

* **Tests.** `opendbc/car/honda/tests/test_elesys_radar.py` (new, 4 tests) uses logged frames of route 113:
  - the signal definition on all 13 track messages;
  - a raw value;
  - a stationary object through the real `RadarInterface`, which reads -vEgo, with its `dRel` changing at `vRel`;
  - an oncoming B-group track's range rate.

  All four fail on the old DBC.

Under the hood: opendbc `83c8b5b0`, `REL_SPEED : 37|14@0- (0.015625,0) [-128|128]` with a `CM_` per track message.
Docs: CAR doc 4.8 and 5.2, `docs/fork/README.md`, opendbc `FORK.md`. The root cause was found in round 5's
close-follow study (item 4) and confirmed independently by its review. The plan replay and the low-speed false brakes
came from the fix's own review. The close-follow study's fixed-radar baseline is the logged lead with its speed
doubled, not a radard replay on the new decode, so it does not include these false obstacles.

## 2026-10-06 — the three 2026-10-06 changes together (integration)

The pump rule C1b, the screen's confirm target and fixes 4 (the MADS resume and the confirm grace, board `298727b3`)
are merged into one tree, with opendbc carrying both `grantSeq` and C1b. They touch different code; what they share
was checked:

* **The confirm grace and the box.** A press up to 1 s after the prompt timed out still confirms (fixes 4). The box
  goes with the prompt as today's banner does - the speed and the face back as the prompt ends, the box fading out
  where the banner faded - and a confirm in the grace is the stock solid MAX number, the same screen as if no prompt
  had been up. A press inside the fade (route 120's: down 0.29 s, released and confirmed 0.41 s after the timeout) fades the box out under the MAX number as a confirm inside
  the prompt does. A new render test, `test_hud_render.py`, covers both timings.
* **C1b and stock ACC mode.** Stock ACC mode still never sets the pump flag: replayed with C1b on and off, nothing it
  sends differs, and it is the same as before C1b.
* **MADS and the rest.** The MADS resume reads only `grantSeq`; neither the pump nor the screen reads or writes it.
  Route 121 replayed on the merged tree resumes at 59.30 on the first fresh `0x70B`, as on fixes 4 alone.

Nothing else changes: the same tests, routes and screens give the same results as on each change alone.

## 2026-10-06 — the brake pump: "Quiet pump at stops" (rule C1b, on) replaces "Quieter brake pump"

You felt braking was weaker on the two drives with the quieter pump (rule C1, routes 120 and 121), so the brake data
was checked (study c1weak). It does not show C1 braking weaker - the confidence is low, two drives - but it found
three places where C1 pumped less than the rule before it, and the new rule puts all three back while keeping C1's
quiet stops. Nothing has reached the car.

* **The pump runs from the first moment of every brake application again.** C1 waited until the command passed its
  deadband (about 11 counts, a median 0.12 s and up to 2.1 s late), and about a quarter of applications never pumped.
* **Every rise past the small deadband (12/6/3 counts) is pumped the moment it arrives.** C1 waited 1 s after a burst
  before the next unless the rise was big; that gap was the one part of C1 with a measurable cost (about 29% more braking left undelivered).
* **The pump runs continuously again while creeping into a stop above 100 counts** (below 9 km/h). The soft stop's
  125-count cap was sized for exactly that run; C1 had dropped it, and 120's stop was the first logged one without it.
* **Kept from C1:** no top-ups while stopped - one burst to build the hold, or to deliver the soft stop's rise to the
  full hold, and nothing more however long you wait - plus the creep guard and the continuous run above 200 counts.
* **The cost:** the pump is as busy as before while moving - replayed on the 66 routes before C1, about 21% more pump
  time and 6% more starts than the old rule (24% / 30% more than C1); on five routes run through the car's own
  code it was +25% / +13%, right at the 25% limit below. You will hear the onset burst on every brake
  application again, and the whir on the final approach. Stops stay quiet: 59 of the old rule's 60 re-pumps more than
  5 s into a stop are gone. Like C1, it has no timed refresh while braking lightly (below 100 counts): in short light
  moments it can pump a few counts later than the old rule (replayed: about 12 s of 93 braking minutes 10 or more counts
  behind it, against 223 s ahead of it; CAR doc 7.2).
* **The setting is new and on by default:** Settings > Vehicle > Honda (or the mici vehicle page, or sunnylink >
  Vehicle > Honda), "Quiet pump at stops", offroad only, read at the next car start. It is a new key
  (`HondaElesysPumpC1b`), so it starts on even though you switched "Quieter brake pump" off; that setting is gone.
  Off = the old rule (v5), exactly as before.
* **How to judge it:** same roads, alternating it off and on, at least 6 drives each way with 10 stops behind a stopped
  car each way. `python openpilot/sunnypilot/tools/brake_route_check.py <on routes> --baseline <off routes>` now prints
  a "C1b ACCEPTANCE" block: the first half-second of braking no more than 0.03 m/s² softer than the old rule (the
  study's own measure: against the planner's target, adjusted for grade and target), stops at
  least 3.5 m behind a stopped car (none under 2.2 m), the stop itself no harsher than 0.6 m/s² (median), no more
  driver brake take-overs than the old rule's ~1.4 per braking minute, pump time at most 25% over the old rule, at most
  2 late re-pumps per 100 stops, no brake error. Judge it on those numbers, not on the sound. Turn it off on any of the
  old abort criteria (a hold that rolls, a stop under 2 m, a brake error or a VSA/ABS lamp).

Under the hood: `brake_pump_c1b_elesys()` (CarParamsSP flag 64, the `hondashadow`/`hondadyn` tag `pump=c1b`) replaces
`brake_pump_c1_elesys()`. Flag 16 is kept reserved - nothing sets it, an old CarParams carrying it runs the old rule -
and the route check still reads routes 120/121 as C1. With the setting off, every CAN frame matches the build before
this change; with it on, only the pump request bit (and its checksum) differs. The rule as built matches the study's
replay on all 3.42 million frames of its routes and reproduces its table (CAR doc 7.2).

After review (fix round 1, same day): the route check's acceptance block now measures what the study measured - the
error against the planner's target rather than the brake command, adjusted for grade, target size and the error already
there (on 120/121 it now reproduces the study's numbers, and a test keeps it so), the stop distance where the car stops,
verdicts only for an on-arm that ran C1b against an off-arm that ran the old rule, and a light hold's several build
bursts no longer flagged as breaking the design. A test now reads the pump bit the controller actually sends through
the soft stop's final approach. No change to the rule or to anything the car runs.

## 2026-10-06 — the screen: the speed a confirm would set, big, where MAX goes; a Current Speed setting

From the owner's pick of four mock-ups (design A) and his request to be able to drop the speed. Drawing only:
nothing here changes what openpilot does, when an alert fires or what it sounds like.

* **"Press + (or -) to confirm speed limit" shows the speed it would set, big, top left.** With Compact Speed
  Limit Prompts on, the set speed the confirm would give you - the limit plus any offset, kept to 0.1 km/h and
  within the cruise range as the confirm stores it, then shown as MAX will show it (so a 10 km/h shared zone on a
  car whose cruise starts at 30 shows 30, and mph rounds as MAX does) - is drawn where the stock MAX number goes,
  at the same size (the same digits, pixel for pixel: about 81 px tall, against 16 px for the little sign in
  today's banner). A dashed
  box round it instead of "MAX" means "not set yet", and "press + to confirm" with the blinking green key sits
  right under it. Press it and the dashed number turns into the usual solid "50 MAX" in the same place. While it
  is up it counts as the MAX number does: the driver-monitoring face and your speed top right make way, so there
  are never two big numbers. With an offset and no sign top right (Speed Limit Sign Off, or Zones outside a zone)
  the pill also names the limit: "press + to confirm  limit 50 +5" - the "+5" is the big number less the limit, so
  the note always adds up to it (a percentage offset rounds on its own). Nothing stays on the left: the box is only
  there while the prompt is, and if you swipe away from the road view and come back after it ended, it is gone - it
  does not fade out from where it was.
* **When it falls back to the old banner:** no limit to show, a confirm text that names no button (the PCM
  "set to ... to engage" one), or a screen without sunnypilot's HUD renderer. Compact Speed Limit Prompts off is
  the stock full-screen prompt, unchanged.
* **A critical alert during the prompt takes the screen on its first frame** - the box is not faded over it, and
  your speed is back in the cluster fading out under the alert on that same frame, exactly as with no prompt
  before it - and any other alert that takes the top left (a turn or disengage banner, or the old banner when the
  limit is lost mid-prompt) removes it at once too, with your speed back top right on that frame. When the prompt
  simply ends, the box fades out where today's banner faded out, and your speed and the driver-monitoring face come
  back on the frame they come back today (the face used to wait ~0.5 s for the box). Whether the box is up is
  decided from the alert of the frame being drawn, so on the prompt's first frame your speed has already made way.
* **New setting: Current Speed** (Visuals > HUD, right under Speed and Speed Limit, on = the screen as before).
  Off, your speed is not drawn top right - it is on the car's own dash. Nothing else moves: the sign, the next
  lower limit and the stop time stay exactly where they are (with Speed Limit Sign Off they sit in the corner on
  their own), and the stop time still replaces the speed at a standstill (Stop Timer is its own setting).
* **Fixed: the offset badge on a school-zone sign.** During a confirm with a speed limit offset, the small offset
  number on the sign top right sat on the school zone's right-hand lamp. With the lamps on the sign it now sits low
  on the right of the ring, clear of the digits and of SCHOOL; without them it is where it was.
* **New param:** `HudCurrentSpeed` (BOOL, "1"), backed up with your settings. Every HUD setting off is still the
  stock screen pixel for pixel, and with today's settings every screen that is not a compact confirm prompt is
  pixel-identical to before - checked on the render tests and on 94 replays of route 10f against the unchanged
  build (batch 2's scenes, also with Current Speed set on explicitly; the motorway, tunnel, school and queue
  moments in each sign mode; "set speed changed" and "auto adjusting to speed limit"; everything off, also with
  only Current Speed on; the prompts full screen; a confirm with no limit; a critical alert's first frame and
  1.5 s in after a confirm). 62 are pixel-identical; the 32 that differ are exactly the compact confirm prompts
  and Current Speed off. A review then replayed the frames a confirm ends on (into a turn, cruise-off or critical
  alert, into the old banner when the limit drops, into no alert 1 to 40 frames on): every one is pixel-identical
  to the unchanged build from its first frame, apart from the prompt's own fade-out top left when no alert follows
  it - the box fading where the banner faded.

## 2026-10-06 — board `298727b3` bundled · `0x70B` at 10 Hz

The gateway page now offers board firmware **`298727b3`** (EPS-LKAS branch `fix-70b`). It is `d995bc95` plus one
change in `src/gw_active.c`, with the same stage configuration (LIVE, split CAN, HUD merge, HUD own, camera mute,
authority 160, EPS floor 51.5 km/h, app slot). On `d995bc95`, `0x708` and `0x70B` went straight into the 3-deep
CAN Tx FIFO in the same millisecond as `0x704`. About one `0x70B` in five found the FIFO full and was dropped, but
it was still counted as sent: 7.79 / 7.84 Hz on 120 / 121, with gaps up to 12.3 s.

Every diagnostic except `0x704` now waits its turn on the board's camera→car ring, the path the 100 Hz mirrors
already used without loss. `GRANT_COUNTER` and the other frame counters only advance when a frame is actually
queued. Nothing changes on the LIN side, in `0x0E4`, or in forwarded traffic.

What to check on the first drive: the board's `0x707` shows `0x298727b3`, and `0x70B` arrives at 10 Hz with no
gap over 0.3 s. The MADS change below does not need this image, but this image is what makes `0x70B` fresh enough
for MADS to resume on time.

Built from a clean tree at `298727b3` (`flash-incar-stage10-appslot.bat`, build and checks only) and copied by
`bundle_appslot.py`: hash == HEAD, APL1 marker, origin 0x08004000, 46,532 bytes.

## 2026-10-06 — fixes 4: MADS waits for the board to say the override is over, and a confirm press up to 1 s late still counts

From the first-drive review of routes 120 and 121 (`A_synth` §3 issue 2, and the two late presses at the
speed-limit prompt). Nothing here changes what openpilot sends to the steering, the brakes or the ACC stand-down.
It goes with the board's `fix-70b` image (`298727b3`, `S:\Software\EPS-LKAS\CHANGELOG.md`), which gets `0x70B` onto
the bus at 10 Hz, but does not need it: with the d995bc95 image still in the car it is the more useful half.

* **After you take the wheel, lateral comes back when the board says the override is over.** Until now MADS
  resumed when the board's last "driver override" frame (`0x70B` reason 4) was more than 0.5 s old - the window in
  which openpilot treats a `0x70B` frame as current. On d995bc95 about one `0x70B` frame in five never reached the
  bus (gaps up to 9.9 s on 120 and 12.3 s on 121). On 121 the last override frame arrived at 56.90, MADS resumed at
  57.40 on no news at all, and the board's next frame came at 59.30. That frame happened to say the override was
  over; it need not have. Now the pause ends only on a NEW `0x70B` frame that says anything other than driver
  override. The replay of 121 resumes at 59.30, on that frame.
* **If the board stops sending `0x70B` during an override, lateral comes back after 3 s.** Waiting for a frame that
  never comes would leave lateral paused, lanes dashed, for the rest of the drive. So after 3 s with no `0x70B` frame
  at all MADS treats the board as absent and does what it does on a car without one: the ordinary resume (a brake held
  in Pause mode still holds it). The log gets one line, "MADS: no 0x70B for 3.0 s in a driver-override pause,
  resuming". If the board speaks again and still reports the override, MADS pauses again on that frame. Why 3 s: it
  is longer than 121's 2.4 s gap, so that resume waits for the board; after the board fix a 3 s silence is 30 frames
  lost in a row, a board that has stopped rather than a busy bus; and on the older images most silences that long
  were much longer anyway (routes 102-121: 18 of the 21 gaps over 2 s after an override frame were over 3 s, the
  longest 29 s on 110), so a longer wait would only keep lateral off longer. The board stays the authority meanwhile:
  it does not steer through your hands, so resuming into an override that is in fact still on costs a paused -
  enabled - paused round trip when its next frame arrives, not torque against you.
* **A press up to 1 s after the speed-limit prompt times out still confirms it.** The "Press + (or -) to confirm"
  prompt lasts 5 s. On 120 you pressed `+` 0.29 s after it ended: the set speed went 60 -> 61 and you then held `+` up
  to 80. On 121 you pressed `-` 0.88 s after it ended and held it: the set speed walked 80 -> 70 -> 60 in long-press
  steps and stopped at the limit only because 60 is a multiple of 10. Now the button the prompt asked for still
  confirms if it went down within 1.0 s of the timeout, for the same limit: on 120 the set speed goes 60 -> 80 when
  you let go, on 121 80 -> 60 on the first long-press step, and the rest of the hold does nothing. The other button
  never confirms; a press after the 1.0 s, or after the limit changed, is an ordinary set-speed step as before; inside
  the prompt nothing changed. Non-PCM cruise (this car) only.

**What changed, for the next merge.**

* `0x70B` gets a frame count: `carStateSP.linbusGateway.grantSeq @27 :UInt32` (sunnypilot `custom.capnp`, opendbc
  `structs.py`), stepped by `carstate_ext._update_linbus_grant()` once per frame that actually arrived, never while the
  500 ms window only holds the last one. `grantValid` cannot tell the two apart. A consumer keeps the value it last
  saw, so a `carStateSP` that selfdrived misses loses nothing.
* `mads.py` (`FORK(LKAS-GATEWAY)`): the gateway block clears `_gw_paused` only on a frame whose `grantSeq` it has not
  seen that says anything but driver override, or after `GATEWAY_SILENT_RESUME_FRAMES` (300 MADS frames, 3 s) with no
  new frame (`_gw_grant_seq`, `_gw_silent`). Entering the pause is unchanged.
* The grace (`FORK(SPEED-LIMIT)`, `PRE_ACTIVE_CONFIRM_GRACE = 1.0` in `speed_limit_assist.py`). card decides
  (`cruise_ext.py`): it sees the buttons at 100 Hz, dates each press by when it went down (`cruise.py` passes the
  button timer), swallows the asked-for press that went down within 1.0 s of card seeing the prompt time out on the
  same limit, and sets the set speed to the limit; the planner then confirms on the set speed matching, as upstream
  does from inactive. The planner's own grace (`update_buttons(release_toggle, pressed)`, with `plannerd.py` passing
  `selfdriveStateSP.buttonsPressed`) is the same rule on its 20 Hz view and can only accept a subset of what card
  accepted, so a press is either swallowed and confirmed or a plain step that confirms nothing - never lost, never
  both.

**Tests.** `test_mads_gateway_pause.py` 55 (41 + 14: a normal release, override gaps of 0.3-2.99 s held, 3/5/12 s
resumed by the fallback and re-paused by the next override frame, lost release frames, a board gone silent - one log
line, no flapping - the fallback still held by the brake, and route 121's frames); 10 of the 14 fail on the previous
`mads.py` (the 0.3 s gap, the normal release, the constant and the brake case pass on both). New
`test_speed_limit_confirm_grace.py` (30): card, selfdrived's button tracker and the planner together - both directions
0-0.95 s late, a long press that confirms and never walks, after the grace, the wrong button short and held, wrong
then right, a changed limit, a new prompt, inside the prompt as before, card and planner agreeing at every 10 ms from
0.80 to 1.20 s late under three lags, the planner dating a held press, no card grace on a PCM car. opendbc
`test_dynamic_tuning_integration.py`: four `grantSeq` checks in the `0x70B` section. Full sunnypilot suite 2387
passed, 45 skipped, 1 xfailed; ruff and ty clean on the changed files.

**Replays**, closed loop through the real code: route 121 46-62 s through card's `CarInterface` and MADS - the old
`mads.py` resumes at 57.40, the new one at 59.30 on the first fresh frame, both identical everywhere else; routes 120
174-186 s and 121 62-76 s through card's `VCruiseHelper` and the planner's `SpeedLimitAssist` on the logged buttons
and resolver - with the grace switched off the replay reproduces the logged set speeds and states exactly, with it
120 confirms at 182.52 (60 -> 80) and 121 at 71.63 (80 -> 60).

**On the next drive:** after a driver override, MADS goes back to enabled only on a `0x70B` frame with reason other
than 4 (in the log: `carStateSP.linbusGateway.grantSeq` steps on that frame); no "no 0x70B for 3.0 s" line in the log
with the fix-70b board, where a 3 s silence should not happen; a confirm press just after the prompt clears confirms
without a 1 km/h step.

---

## 2026-10-05 — batch 3 after review (fix round 1): one pump change for you to confirm, the brake law is not accepted

A review of batch 3 (the entry below, corrected where it was wrong) found these. Nothing has reached the car.

* **Decide: the quieter pump now delivers the soft stop's hold.** With Dynamic Tuning on, the soft stop holds the brake
  at about 125 counts while the car rolls and raises it to the full 189 hold half a second after the wheels stop. The
  study's rule only let the pump run at a standstill to build a hold from under 100 counts, so that last rise was
  never pumped and - since braking only rises while the pump runs - the car would have sat on ~125 for the whole stop,
  never topped up. No logged stop has held that low. The rule now also runs one burst at a standstill when the brake
  rises more than 15 counts above what was delivered, as the previous rule did; a steady hold is still never topped up.
  On the 66 study routes that is one extra burst in 107 stops. Say if you would rather have the study's rule as
  written (CAR doc 7.2).
* **The measured brake law is not accepted, and the descriptions now say so.** It fails two of your acceptance
  checks, both toward less brake: the 72-90 km/h band is off by 0.076 m/s² (limit 0.05), and in the simulator
  openpilot's correction while braking misses its ±0.05 limit, slowing about 0.18 m/s² less than asked in the first
  second of braking (0.09 today). The simulator cannot judge stops, holds or the pump (its coast-down is the law's
  own, it gets the stop wrong by about 0.5 m/s², its pump model changes nothing), so "stops unchanged" was not
  evidence and is gone. The suggested fixes were tried: braking 0.05 earlier passes the correction check on the
  nominal plant (+8% brake applications) but brakes where coasting would do and still fails when the coast-down is
  0.1 off - as today's law does; the soft-toe width changes nothing. Nothing adopted; it stays off and needs your
  sign-off. "Stops are unchanged" now reads "stops use the current law with the learned correction at x1.00".
* **The learned brake gain is saved only once a minute again.** Batch 3 also saved it at every disengage and at
  ignition-off, which changes where the next drive starts - not "logging only". Now those two saves carry the
  drive-mode counters only.
* **The route check could not see a hold that rolls** - its creep verdict always read PASS: it ended a hold on the
  first moving frame. A hold now runs from the stop for as long as it is held. Also fixed: driver brake take-overs
  always read 0 (a press cancels openpilot, so those stops never counted; 115 has three); the final-approach number
  now uses pump2's own method; a one-frame burst-edge jitter no longer fails a correct rule (115 sat 0.04% above the
  line); the brake law is read from the route's own lines (the setting alone can be on without the law running);
  `--rule` no longer overrides the log; the learner verdict compares each drive's own change; each hold shows the
  brake pressure actually delivered.
* **The two settings can no longer be changed from sunnylink while driving** (the device refuses, as for stock ACC
  mode), so a later onroad cycle cannot switch the pump rule or the brake law mid-drive.
* The end-of-drive log line is attempted at ignition-off but may not reach the route (loggerd stops in the same
  pass); the saved counters are what to rely on. A sunnylink restore can bring the brake law setting back on.

## 2026-10-05 — batch 3: a quieter brake pump (on), and a measured brake law (off, for testing)

* **The brake pump runs only to build pressure** ("Quieter brake pump", `HondaElesysPumpV6`, **on by default**;
  rule C1, `CAR-HONDA-ACCORD-9G-AU.md` 7.2). Measured on this car: a rise in braking arrives only while the
  pump runs, while a steady brake, a release and a built standstill hold need nothing. So each application gets
  one short burst at about 12 counts, each further rise one more (after a 1 s gap unless it is big), firm
  braking above 9 km/h still runs it continuously, and braking at 100+ counts while moving gets a burst at
  least every 6 s - which also catches a hold that starts to roll. Gone: the 30 s top-up while stopped, the
  continuous run while creeping into a stop, and the light-braking backstop. Replayed over the 66 current
  routes: 18% fewer pump starts for 2% less pump time; at stops, no re-pump once the car is held (corrected after
  review: one burst still delivers the soft stop's rise to the hold, above). The cost:
  applications too light to matter (under about 0.1 m/s²) never pump. Turn it off to go back to the previous
  rule; pump2's abort list (7.2) says when.
* **Replayed through the real controller** on routes 10f, 113 and 115: both rules reproduce the study's table,
  the C1 code matches the study's reference rule on every frame, and the previous rule reproduces the pump bit
  the car actually sent. With both new settings off, every CAN frame is the same as before batch 3 (432,675
  control steps).
* **"Measured brake law (testing)"** (`HondaElesysBrakeLawV2`, **off by default**; `elesys_brake.py`, CAR doc 7.10).
  Today's law assumes the car coasts at almost nothing and that the first brake count already brakes; measured, the
  car coasts at 0.3-0.5 m/s² above 18 km/h and the brake does nothing for its first ~20-40 counts. So a third of
  openpilot's braking asked for slowing that coasting alone gives, at a few counts that only ran the pump. With the
  setting on, above 14 km/h in normal control the brake comes on only below the measured coast-down, starts at the
  low end of the dead zone (8-32 counts) and follows a measured slope per speed band; between the coast-down and the
  point where any pedal would end coasting, neither pedal nor brake is sent. The pedal's zero point moves with it,
  using a pedal offset re-measured after the pedal's own recalibration of 2026-09-16/17 (which also means gas law v2's
  tables want a refit on routes from 000000dd). Below 14 km/h, in the stopping state and at a standstill nothing
  changes, and the learned brake gain is held at x1.00 while the setting is on (the stored value is kept). It needs
  gas law v2 and stays off without it.
  - Fitted offline on routes up to 10f: held-out (110-115) error 0.158 m/s² against today's 0.284 (pass, <= 0.17);
    every speed band within 0.015 except 72-90 km/h at -0.076 on two routes (fails the 0.05 rule), and nothing held
    out above 90 km/h. In the closed-loop simulator: a third fewer brake applications, none of the light ones (87 ->
    0), 37% less brake time while moving, 7% fewer pump starts and 13% less pump time, overall tracking as good or
    better (worse while braking). The cost: in the first second of braking it slows 0.18 m/s² less than asked (today
    0.09), and openpilot's correction while braking misses B4's ±0.05 (corrected after review: it fails two
    acceptance checks, and the simulator cannot judge stops; above).
  - The simulator was rerun with the real controller code in the loop: on all 17 routes it reproduces the fit's
    numbers exactly (pump bit on every frame, brake count on all but 4 of 2,027,232 frames, by one count). With the
    setting off, 115 and 10f replayed through the real car code give every CAN frame and output identical to before
    (392,010 control steps, tuner on and off). 29 tests.
* Both settings are offroad only and take effect at the next drive: the car reads them once, at ignition, into
  the drive's car parameters (flags 16 and 32), so every route records which pump rule and brake law it ran.
  Never in stock ACC mode.
* **A route check for the A/B** (`openpilot/sunnypilot/tools/brake_route_check.py`, CAR doc 9.4): give it route
  folders (`S:\OP\sunny_logs\<route>`) and it prints the pump study's proof-plan metrics and a PASS / ABORT on
  each abort criterion, plus the brake law's acceptance numbers; `--baseline` takes the other arm's routes. On
  today's 10f, 113 and 115 it reproduces the study's table exactly, the logged pump bit matches today's rule on
  99.5-99.8% of braking frames, nothing aborts, and three of the comparisons wait for C1 drives. One reading
  differs from the plan: a hold counts as moved when the car's own wheel, gearbox or speed signal moves; the
  radar and camera limits only flag a hold to look at, because today's held stops already read 0.2-0.3 m of radar
  change with nothing moving.
* **Logging you can trust, no change to how the car drives** (learnaudit B1, G5, G6): every `hondashadow` line now
  says what it was measured on - commit, gas law, launch cap, pump rule, brake law, tuner on/off - and
  `shadow_learn_report.py` will not pool different builds; route 115's 0.72 launch multiplier is discarded
  (measured without the cap). The shadow learners also run with Dynamic Tuning off (logging only), the launch is
  measured from the first wheel motion, the ECON/S time counts manual driving too (`modemov`, logged only), and
  the drive's totals are saved at every disengage and at ignition-off rather than only once a minute (corrected
  after review: the counters only - the learned brake gain keeps its once-a-minute save). Replayed
  through the real controller on 115 and 10f with the tuner on and off: every CAN frame and actuator output
  identical with and without these changes, and against the pre-batch tree (392,010 control steps).

## 2026-10-04 — batch 2 after review: what changed, and two things for you to decide

A review of batch 2 (the three entries below, already corrected) found these; all fixed
before anything reached the car.

* **Decide: the launch cap reaches 3-6 m/s.** You named 0-3 m/s. Stopping it at 3 m/s would
  make the pedal jump there, so it fades into the measured law by 6 m/s instead. It only
  ever takes pedal away. It reduces the launch surge rather than removing it, and it is
  part of the "Measured Gas Pedal Law" only. Please confirm, and on the first drive check
  that pulling away behind a car does not feel sluggish.
* **Narrowed: the wrong-way button during the confirm prompt.** While the prompt
  is up, the other button is ignored only when it would RAISE the set speed ("-" under
  the gas above your set speed, as on 114, or "+" while it asks for "-"). A press that lowers
  the set speed always works, so "-", and SET under the gas below your set speed, still slow
  you down (115's 60 -> 59 happens again). Brake and cancel work as always.
* **Decide later: the brake table below 54 km/h.** It measures the brake differently from
  openpilot's own integrator, and the two only agree at highway speed (entry below).
* **Compact alerts can no longer be fooled by a new alert type.** Each listed alert is
  allowed only as the one kind it is today, and never when it says "openpilot unavailable";
  a test fails if sunnypilot ever adds another kind under a listed name. (Before, an
  "unavailable" alert under a listed name would have been drawn small, or not at all.)
* **The confirm banner.** Its green key now always matches its words (they could disagree for
  a frame at a .5 km/h set speed); with no words (set speed already the limit) nothing is
  drawn instead of an empty black box; with the sign hidden it always shows the limit, also
  with "Show the Limit in the Confirm Prompt" off, and also while the sign is still fading in.
* **The panda's heartbeat fix is now tested with CAN traffic** between its once-a-second
  checks, so a test fails if the fix were ever to switch the check off.
* **The shadow learners take cleaner data:** a full clean second after you touch a pedal or
  re-engage (your throttle was being counted as coasting), launches only with no car ahead
  and with the pedal confirmed by the engine computer, and the brake gain in force logged
  with the brake table. They can no longer take the car's controls down if their own code
  fails to load. Still nothing the car does reads them.
* **The report tool** runs in the repo's own Python (no pandas: it reads the rlogs) and no
  longer mixes up routes whose file names end alike.

---

## 2026-10-04 — batch 2, the car: lane keeping that stays on after a quick re-press, no fault at key-off, a gentler launch

From routes 114 and 115 (`A_synth` F1, F5, L2a; your decisions 1, 2 and 8).

* **A quick LKAS re-press no longer loses the steering two seconds later** (114 at 805 s:
  "TAKE CONTROL IMMEDIATELY", controls mismatch). After the panda drops lane keeping
  because openpilot turned it off, its mismatch count stays full until its next once-a-second
  check; a press inside that second was granted and then taken away by that check, before
  openpilot's own "on" could reach the panda. The grant now starts the count from zero, the way
  the panda already does for cruise. Three real mismatches in a row still turn it off. This is
  the panda's own code (`mads.h`), so it takes effect when the panda is flashed with the new
  build - pandad does that by itself at start-up when the panda's firmware differs. Replayed
  through the old and new panda code: 114's 200 blocked steering frames become 0, nothing else
  on 114 or 115 changes.
* **No "LKAS Fault" at key-off.** The EPS sends a "driver steering" status in its last frames
  as you switch off (and its first as you switch on), which openpilot read as a steering fault.
  It is now ignored only when the car is stopped AND in P; moving, or in any other gear, it is a
  fault as before.
* **A gentler launch from a stop.** At 115 t 511 the car asked for 1.6-2.0 m/s^2 and pulled
  2.4-2.7. Below 6 m/s the pedal is now capped by a line measured on 48 routes. It never adds
  pedal; demands below about 0.85 m/s^2 get exactly the pedal they got before, but above that,
  between 1 and 5 m/s, it can trim the pedal behind a car too (on about a fifth of the lead
  frames below 6 m/s in the replay). It **reduces** the over-delivery, it does not remove it:
  below ~1.4 m/s a normal launch demand is not capped at all, and the model still has 115's
  launch at 1.88 against 1.70 asked (peak 2.18, was 2.82). Over the 13 clean launches from a
  stop on 099-115 (modeled, with the same fit the cap came from): achieved/asked 1.18 -> 1.04
  with no car ahead and 1.11 -> 1.02 behind one, peak 2.32 -> 1.85 m/s^2, and 6 m/s reached no
  later (0.03-0.07 s sooner). Replaying 115 and 10f through the car code, the gas command
  changes only on 102 / 382 frames, all below 5 m/s, all less pedal. **It reaches 3-6 m/s**,
  not only the 0-3 m/s you named, so that it meets the measured law at 6 m/s instead of
  stepping off it at 3 - please confirm that is acceptable. **It is part of the measured law
  (v2) only**: with "Measured Gas Pedal Law" off the launch is uncapped, as before. First
  drive: a launch behind a car pulling away must not feel sluggish.

---

## 2026-10-04 — batch 2, learning in shadow: a brake table, a launch multiplier and a split steering factor, logged and not used

From routes 114 and 115 (`A_synth` L1, L2b, L3; your decision 9). **Nothing the car does
changes.** Three learners now watch the drives and write what they WOULD learn into the
route; no command, setting or stored value reads them. The brake and launch ones run only with
**Dynamic Tuning (learning) on** - they read its pitch and plant model - and the gas
interceptor fitted; the steering one runs on every drive. After a few drives the numbers say
whether each one is worth switching on.

* **Brakes (L1).** One brake gain cannot describe this brake: light presses deliver less
  per count than firm ones. A table now measures, per speed band and per brake strength
  (up to 60 counts, 60-100, over 100), how far the car's real deceleration is from what
  was asked for, and what it would add - only ever more braking, at most 0.5 m/s^2, and
  only from a cell with 5 s of clean data. It also measures how fast the car slows with
  neither pedal nor brake (the coasting drag), which decides where the brake should come
  on. It collects about 34 s a drive on 115 (the old gain learner took 7 s).
* **Launches (L2b).** It measures how much harder the car pulls away from a stop than it
  was told to, from 0.5 to 6 m/s, and the pedal multiplier that would cancel it - only
  ever less pedal, at most 40% less. Only launches with no car ahead and with the pedal
  confirmed by the engine computer count; launches behind a car are logged apart.
* **Clean data only.** Nothing is taken until a full second of engaged control with no pedal
  of yours: after you lift off the gas, your throttle stays in the car's acceleration for up
  to ~0.8 s (10f), and the first version counted that as the brake law's coasting.
* **Steering (L3).** It runs the same fit openpilot's steering learner does, but separately
  below and above 70 km/h, to see whether town and highway really need different factors
  (one factor swings 1.13 after town to 1.41 after highway).

**What it would have learned on your last drives** (replayed offline; 10f, 110-114 ran the
older build):

* Brakes: below 72 km/h the brakes are on target or slightly strong, so nothing would be
  added. Above 72 km/h (10f) light and medium presses are weak: it would add 0.14-0.26 m/s^2.
  Coasting slows the car 0.26-0.35 m/s^2, a little more than the brake law assumes. Checked
  against openpilot's own longitudinal integrator on the same moments: above 72 km/h the two
  agree within 0.06; below 54 km/h they do not (up to 0.18 apart, and of opposite sign at
  36-54 km/h with firm braking), so nothing below that should be applied from this table alone.
* Launches: of the six routes only one launch counts (no car ahead, pedal confirmed): 115's,
  1.4x harder than asked, so it would cut the launch pedal to 0.72. Behind a car the car pulls
  1.1-1.2x (kept apart, never used). One launch is not enough to act on. These drives ran before the launch cap (entry above), which reduces the same
  over-delivery, so from the next drive this number shows what the cap leaves. **115's launch was on a 2.7 degree downhill**: the slope gave 0.46 m/s^2 of the
  2.4-2.7 the car showed, more than half of what looked like over-acceleration there.
* Steering: on 115, 0.85 below 70 km/h and 1.00 above (few points); on 10f 1.31 below and
  2.02 above. Town and highway do separate, by about a third.

**Proven not to change anything:** routes 115, 10f and 113 replayed through the real car
code with and without the learners send the same bytes on every one of 1.05 million CAN
frames (115 and 10f again after the review fixes); the steering learner's published values are identical on six routes. Cost: about
2% of the car-control loop's time, and 1-2 KB of log a minute (more on a drive with many
disengagements: a line goes out at each).

**To read them:** `python openpilot/sunnypilot/tools/shadow_learn_report.py <route folder>
[more routes]` prints each route's tables and all of them combined. The log lines are
`hondashadow` (needs dynamic learning on) and `latsplit`. Details: `docs/fork/CAR-HONDA-ACCORD-9G-AU.md` 9.3.

---

## 2026-10-04 — batch 2, the screen: "Press +" when it means +, a wrong button cannot raise the set speed, smaller alerts, a speed limit sign setting

From routes 114 and 115 (`A_synth` F4, F4b, U1, U2). Nothing here touches steering,
braking or the ACC stand-down; the cruise change only ignores a button.

* **The confirm prompt says the right button.** "Press - to confirm speed limit"
  showed every time "+" was needed - all four such prompts on 114 and 115, and
  "Press +" never once in nine routes. The text compared your set speed (already
  km/h) converted again as if it were m/s, so 50 km/h read as 180. It now uses the
  exact comparison the confirm itself accepts, so the words say the button the confirm
  takes (a test checks every set speed from 8 to 145 km/h in 0.1 steps, km/h and mph),
  and the compact banner's green key follows the words. The bug is upstream
  sunnypilot's; worth offering them.
* **A press the wrong way while it asks cannot raise the set speed.** On 114 you
  pressed "-" while it wanted "+", with your foot on the gas: the set speed jumped
  from 50 to 72.5 (SET under the gas takes the current speed) and the prompt stayed.
  Now, while the prompt is up, a press the other way that would RAISE the set speed
  does nothing - no change, no confirm: "-" under the gas above your set speed, or "+"
  while it asks for "-". A press that lowers the set speed works as always, so you can
  always slow down: on 115, "-" while it asked for "+" took 60 to 59, and still does,
  and SET under the gas below your set speed lowers it as before. A wrong-way press
  never confirms, so the prompt stays until the right press or it times out; the right
  one confirms as before. Outside the prompt the buttons are exactly as they were.
* **Smaller alerts** (three new settings in sunnylink Visuals > HUD, all on):
  * **Compact Speed Limit Prompts.** "Auto adjusting to speed limit" and "Set speed
    changed" no longer cover the road for 5 s: nothing is drawn, the new set speed
    shows as the MAX number top left (as after any change - the full alert used to
    hide it), and your speed and sign stay. On 115 that was 57 of the 77 seconds of
    full-screen speed-limit prompts; the other 20 were the confirm prompts, now a
    one-line banner: "press + to confirm" top left with the blinking green key, and the sign top right turns dashed until you
    confirm. The sounds are unchanged.
  * **Compact Disengage Notices.** "Cruise off" (the cancel button with lane
    centering kept) and "lane centering off" (the LKAS button) are a small banner
    top left.
  * **Compact Turn Notices.** "Turning left / right" is a small one-line banner -
    these were the longest full-screen alerts on 114 (95 s).
  * **What can never be small:** anything red or orange, "take control", anything
    that wants the wheel, AEB, FCW, "openpilot unavailable", openpilot ending it by
    itself ("speed too low"), any fault. Only alerts named on a short list qualify,
    each only as the one kind it is today, and only while they are the plain black
    kind and not an "openpilot unavailable"; a test walks every alert openpilot and
    sunnypilot have and fails if that ever stops being true, or if a listed alert
    gains another kind. A critical alert during a compact one takes the screen as
    before.
* **Speed Limit Sign** (new setting, under Speed and Speed Limit): **Always** (the
  default - the screen exactly as before), **School & Variable Zones** (the sign
  only in a NSW school zone while it is on, or a variable limit zone; it stays
  ~12 s after, so the speed does not jump at every limit change - one zone on 10f
  broke up 10 times), or **Off**. Without the sign, your speed, the stop time and
  the next lower limit slide into the corner, and the confirm banner carries the
  limit it is asking about (whatever "Show the Limit in the Confirm Prompt" says). On 114 and 115 there was no school or variable zone,
  so in Zones mode the speed would have sat in the corner the whole way.
* **New params:** `HudCompactLimitPrompts`, `HudCompactDisengage`,
  `HudCompactTurn` (BOOL, "1") and `HudLimitSign` (INT, "2"), backed up with your
  settings. All HUD settings off is still the stock screen pixel for pixel.

---

## 2026-10-04 — Stock ACC mode: the car's own cruise does gas and brake, openpilot steers

**A new toggle, "Stock ACC (testing)"** (Settings > Vehicle > Honda on both screens, and sunnylink's Vehicle > Honda
Settings). Off by default, and with it off nothing changes - not one byte of what the car or the panda sees. With it
on, from the next car start:

* **The car's own ACC drives the speed.** The Elesys radar does gas and brake exactly as it does without a comma: every
  frame passes between the car and the radar, both ways (panda safety param 68). openpilot sends only its steering
  (`0x0E4`) and the board's HUD frame (`0x500`), so lateral is as before, through the board.
* **CMBS is unaffected** - the radar's brake frame always reaches the car - and the CMBS-off switch still works.
* **openpilot follows stock ACC**: it engages when you SET (stock ACC works above about 30 km/h) - that only drives
  its alerts and HUD state; steering is MADS, the LKAS button, exactly as today - and shows "Speed too
  low" when stock ACC lets go by itself at about 22 km/h. That is the normal disengage, not a take-control alarm, and
  **lateral stays on**. If stock ACC lets go by itself at speed (37.8 km/h or more: a fault), openpilot says "TAKE
  CONTROL IMMEDIATELY / Cruise Is Off", with or without MADS - gas and brake are gone. A SET below 30.6 km/h that
  openpilot does not follow shows its "drive above" alert; press SET/RES again above that speed to have it follow.
* **MADS can be switched on and off at any speed**, standstill included, also while openpilot follows stock ACC.
* **openpilot cannot cancel stock ACC.** If openpilot disengages, or refuses to engage (between 29 and 30.6 km/h, a VSA
  fault), stock ACC keeps going: cancel it with the car's CANCEL button or the brake. Keep "disengage on accelerator"
  off in this mode.
* **Your settings come back.** Experimental Mode, Dynamic Experimental Control, the custom ACC increments, Smart Cruise
  Control and Speed Limit Assist need openpilot's longitudinal and are unavailable in this mode. They are saved at the
  first stock drive and put back as they were at the first drive after you turn the mode off - also across a reboot
  or an update in between.
* **A harness relay that did not open is caught.** The panda checks for the radar's own frames on the car's side, so a
  loose cable or a failed relay is a relay malfunction (the car then runs as without a comma) instead of every frame
  being sent back onto the same wire.
* **Every stock drive says so**: "Stock ACC Mode" on screen for about 5 s at the start, `carParamsSP.flags & 8`,
  `pandaStates.safetyParam` 68, and a log line `Honda ELESYS stock ACC mode: openpilot longitudinal off, all frames
  forwarded`.

The toggle can only be changed with the car off - the device refuses it from sunnylink while driving too (it is read
once at ignition, so the mode never changes during a drive) - and it is not part of a sunnylink backup, so a restore
can never turn it on. No board change.

**First drive with it on:** `pandaStates.safetyParam` 68 and no relay malfunction; from ~2 s after the panda reports
68 until key-off, `0x1FA`/`0x30C` never with src 0 in `can` (only src 2 and the forwarded src 128; src 0 during the
~10 s start-up window and just after key-off is normal); parked, the accelerator moves `PEDAL_GAS` with `GAS_SENSOR` `STATE` 5;
only `0x0E4` and `0x500` in `sendcan`; the radar's `0x1FA` (50 Hz) and `0x30C` (10 Hz) forwarded onto bus 0; no
`ACC_PROBLEM`, `TSA_ERROR` or `BRAKE_ERROR`.
The full list is `docs/fork/CAR-HONDA-ACCORD-9G-AU.md` section 15.8; the design, section 15.

**With batch 2 (merged 2026-10-05):** in this mode the launch cap, the shadow brake and launch learners and the
speed-limit confirm prompt (with its wrong-way rule) do nothing - they all need openpilot's longitudinal - and none of
this mode's own alerts ("Speed too low", "Cruise Is Off", "drive above", the startup banner) is drawn compact. The
key-off fix and the lane-keeping re-press fix apply here too. Details: section 15.9.

---

## 2026-10-03 — the comma 4 HUD: speed and speed limit, the next lower limit, a stop timer, the planned stop and curve on the right; the gateway icon

**The comma 4 now shows your speed and the speed limit**, top right beside the
confidence ball: your speed as the Accord's own speedometer reads it
(`vEgoCluster`), ~35 px, next to a 60 px Australian speed sign (white, red ring,
condensed black digits). This is the design you picked from the mockups (Layout B,
"speed cluster"), drawn by the same code that rendered them.

* **The next lower limit.** When the next limit is LOWER and within 15 seconds or
  500 m (whichever comes first), a 36 px sign appears under the speed with the
  distance over a bar that shrinks toward it (your pick: both; sunnylink can make
  it the bar or the distance alone). Never a higher limit, never while stopped,
  and only while the limit on screen comes from the map. The distance uses
  sunnypilot's own rounding (`300 m`, `1.2 km`); the map sends it once a second,
  so in between it counts down with your speed and the bar shrinks smoothly
  instead of in 30 m steps on the motorway.
* **School zones keep the round sign.** You said the plate looked out of place:
  the sign is now the same circle as every other limit. When a NSW school zone is
  on, the 40 sign gets two amber lights on its rim that flash in turn, about once
  a second, and an amber **SCHOOL** under it (15 px, the smallest text in the
  mockups). Outside the zone's hours the lights are grey and there is no text.
* **Variable-limit zones** (motorways and tunnels with overhead signs) draw the
  sign like the electronic one: black face, red ring, white digits - a reminder
  that the overhead sign can show less.
* **At a stop** the speed becomes a stopwatch and the time stopped (`0:29`), and
  the orange "take control / resume driving manually" no longer covers the
  screen: it is a small banner top left. **When the car ahead moves off, the full
  orange prompt comes back** (once the radar has seen it moving for 0.4 s, so a
  noisy reading cannot do it) and stays until you go - that is the moment the
  prompt is for. **Every stop starts with the small banner again**, however many
  times the car ahead moved off earlier in the drive. A stop of an hour or more
  (`1:02:05`) shrinks the time to fit rather than running into the banner.
  With the banner setting off, the full prompt covers the screen at every engaged
  stop - and the stopwatch under it; the Stop Timer then shows only while you
  are stopped and not engaged.
* **"Press - to confirm speed limit" now shows which limit:** the green arrow is
  replaced by the limit itself with a dashed ring (not confirmed yet) beside the
  same green minus (or plus). The minus blinks as the arrow did. If you have a
  speed limit offset, it shows on the sign as a small black badge (`5` for +5),
  exactly as sunnypilot's own sign shows it: confirming sets limit + offset, and
  the plus or minus compares your set speed with that sum.
* **Settings > gateway** has its own icon: **B, the inline bridge** (the board on
  the harness, traffic both ways), which you picked. The update dialog keeps the
  download arrow. The icon is stored as an ordinary git file: the repository
  keeps PNGs in Git LFS on sunnypilot's server, which this fork cannot upload to,
  and an icon that never arrived would have stopped the comma 4's screen from
  starting. Should it ever fail to load anyway, the tile falls back to the old
  icon.

**Your right-side request, done as you settled it: "planned stop + curve".** At
the top of the right strip, above the confidence ball, one thing at a time:

* **Planned stop:** an arrow onto a stop line and how far ahead the driving
  model's speed plan comes to a standstill (`20 m`), when that is within the
  next 10 seconds and no car is in front of it (the radar's car inside that
  distance + 10 m means the plan stops behind a car - your dashboard shows
  that). Once a stop is showing, only a car within 5 m past it takes it away:
  a car parked a little past the line, coming and going on the radar, can no
  longer blank the countdown. **White with a solid line only while openpilot is
  driving your speed and the model's plan is the one it follows; grey with a
  dashed line when it is only the model's plan** and openpilot is not braking
  for it (disengaged, chill mode, or another target in charge). It appears after
  0.3 s and goes 0.5 s after, so it does not flicker, and it goes at once in the
  last metre and at a standstill, where the stopwatch takes over. Metres (whole
  metres under 20 m, then 5 m steps), or feet if the comma is set to imperial.
  **The number only counts down** - it goes back up only if the stop moves 5 m
  or more further away, so the plan's twenty re-calculations a second do not
  make it jitter (`9-10-9`, `6-7-8`).
* **It never says why.** Nothing on the comma - the model or any other message -
  knows whether the plan stops for a red light, a stop line, a give-way or a
  queue the radar has not picked up yet, let alone a light's colour (the
  research went through every field). So there are no light or sign icons, as
  you decided.
* **Curve:** a curve arrow, left or right (from the model's predicted path), and
  openpilot's own target speed for the curve, in 5 km/h steps as curve signs
  are (`35 km/h`), while Smart Cruise Control is slowing the car for a curve
  (vision: entering or turning; map: turning) AND it is what limits your speed
  AND its target is below your speed - it appears once the target is 2 km/h
  under it and goes once it is 3 km/h over. On the motorway, where its target
  is your own speed, it shows nothing. It goes **the moment you press the gas
  or the brake** (openpilot is no longer driving the speed), not half a second
  later. Not when your set speed is already lower.
* A planned stop comes before a curve.
* **The confidence ball keeps its size, colours and maths.** While an item shows
  it is held just under it - it moves down only if it would otherwise reach the
  item. The item fades in over 0.15 s while the ball eases down out of its way
  (it used to jump 90 px in one frame, which could read as a sudden drop in
  confidence), and fades out while the ball eases back. With both settings off
  the strip is today's, pixel for pixel.
* **On your 1 Oct drive** (49 min) it would have shown 2 planned stops and 4
  curves, nothing else. The red light on Bringelly Rd: `20 m` grey 4.4 s before
  you stopped, counting down a metre at a time to `2 m` - grey because you were
  driving; engaged on the model's plan it is white. Creeping in the Pyrmont queue
  at 13 km/h: grey `11 m` down to `6 m` (you did not stop: the plan is the
  model's intent, not a promise). The plan touching a stop for one frame 11 s
  later, engaged: ignored. The Northern Road curve: a left arrow, `50`, `45`,
  `40 km/h`, gone the moment you pressed the gas, then `40` to `30` in the
  turn. On the motorway at 84 km/h, through a lane change, where it used to
  show `87 km/h` (the target was your own speed): nothing.
* **On route 110** (before the VSA fault), engaged at a light with no car ahead:
  white `40 m`, counting down to `1 m` without a gap. Before this fix it went
  blank for 0.65 s at `7 m` - a car stopped 8-12 m past the line came and went on
  the radar.

**Everything is a setting**, in sunnylink under **Visuals → HUD** (shown for a
comma 4 only), all on by default: Speed and Speed Limit, Next Lower Limit
(Off / Bar / Distance / Both), School Zone Lights, Electronic Sign in Variable
Zones, Stop Timer, Compact Take Control Banner When Stopped, Show the Limit
in the Confirm Prompt, Planned Stop and Curve Speed. Changes show within a second
(the screen reads them once a second, never per frame). **All of them off is
today's screen, pixel for pixel** - checked over eleven real moments of your
1 Oct drive and in the tests.

* **What it never covers:** the confidence ball itself (only held under the
  right rail's item), the driver-monitor icon (except under
  the stop banner), the wheel, the lanes. The whole group fades out while any
  alert is up and comes back only once the alert has faded away, so the two never
  overlap; and the speed hides for the 2.5 s the stock "MAX" number shows after a
  set-speed change, so two big numbers are never on screen together.
* **Only what is true:** the sign is the limit sunnypilot is using (grey digits
  while it is only holding the last one, as sunnypilot's own sign does); the
  school lights and the electronic look appear only when that limit IS the NSW
  limit (NSW Speed Zones on Live, the road matched or dead-reckoned - never an
  ambiguous match); the next limit is only what the map published.
  **In a tunnel, while the position is dead-reckoned, there is no next limit:**
  mapd deliberately does not publish one there (it reported drops that never came
  on your tunnel passes). The mockup showed one, from the logged look-ahead; the
  build does not.
* **Not built, as you decided:** no left-side bar, no traffic lights or light
  colours, no stop or give-way signs (from the map or otherwise), no following
  distance, no lane-change item - the right rail is the planned stop and the
  curve, and nothing else. The car-ahead icon is dropped, as you asked. The
  mockups' "set 70" line (set speed below the limit) was not among your picks and
  is not built.
* **What does not change:** no alert's text, sound, priority or timing; nothing
  that drives the car. The screen only.
* **Tests:** 71 (the rules, the settings and their once-a-second read, the
  banner through two stops in the order the screen really calls it, the right
  rail's rules - where the plan stops, the debounce both ways, white vs grey, a
  car inside the stop and the parked car past the line, standstill, the number
  only counting down, the curve states, the curve only while the car is slowing
  for it, its 5 km/h steps, the gas and the brake, priority, each toggle, every
  message missing or stale - sunnylink, the markers, the icon - including that
  git holds the PNG itself) and 24 that draw the real onroad view in a headless
  window per state - including "every setting off = the stock pixels", "an
  alert's own setting off = that alert as stock", two stops in one drive, an
  alert fading out, an hour-long stop, the gateway icon replaced by an LFS
  pointer, the rail's item only in the ball's strip, fading in and out, the ball
  held under it and back after, and "Planned Stop and Curve Speed off = the
  stock strip".
* **New params:** `HudSpeedCluster`, `HudNextLimit`, `HudSchoolZoneCue`,
  `HudVariableLimitSign`, `HudStoppedTimer`, `HudStoppedBanner`,
  `HudConfirmLimit`, `HudPlannedStop`, `HudCurve` (backed up with your settings).
  The first start after this update rebuilds, as any `params_keys.h` change does.
* **Watch on the next drive:** the speed matches the dashboard; the next-limit
  sign appears only for drops and only in the last 15 s / 500 m; at every stop
  behind a car - the second and third too - the small banner, the timer
  counting, and the full prompt when that car moves off. A school zone in its
  hours, if your route has one. Driving yourself, at a red light with no car
  ahead: the planned stop grey and dashed, counting down. **Only once the VSA is
  repaired (DTC 32-11) and you use openpilot's speed control again - not before,
  as you decided:** engaged in experimental mode at a red light with no car
  ahead, the planned stop white and counting down; a sharp curve engaged, the
  arrow pointing the right way and the speed close to what the car slows to. The
  white stop and the curve cannot appear without openpilot driving the speed, so
  there is nothing to test there until then.

---

## 2026-10-03 — The VSA's own fault, named on screen; no engagement while the VSA holds it

**What this is for.** On 2026-10-01 the car's VSA (the ABS / stability-control
unit, the one that carries out openpilot's brake requests) faulted twice; Honda
i-HDS read DTC 32-11, "ABS solenoid valve malfunction"
(`S:/OP/incident-2026-10-01/REPORT.md`). openpilot showed "TAKE CONTROL
IMMEDIATELY / Cruise Fault: Restart the Car", and restarting is exactly what does
not clear it: the VSA keeps the fault across a key cycle and re-checks only once
the car is moving (route 113 cleared at 35.3 km/h). Until the module is repaired,
do not use openpilot cruise; this update makes openpilot say so, and refuse.

* **A live fault** (the VSA faulting while you drive): the disengagement is
  exactly what it was - upstream's `accFaulted`, from BRAKE_ERROR, still drops
  openpilot and MADS on the same frame. Only the words change: "TAKE CONTROL
  IMMEDIATELY / Stability Control (VSA) Fault", then a silent banner "VSA Fault /
  Brakes, ACC, CMBS degraded. Have VSA codes read", and a refused engagement
  reads "VSA Fault: Brakes Degraded". 30 s later the EPS escalates (it follows
  the VSA, EPS DTC 85-01); its "LKAS Fault: Restart the car" banner no longer
  replaces the VSA's for the rest of the drive. The VSA's words are there from
  the first frame of the disengagement: card now sends `carStateSP` before
  `carState`, and should the VSA's flag still reach selfdrived one frame late,
  its alert takes over upstream's "Cruise Fault: Restart the Car" from the next
  frame (no second sound).
* **A stored fault** (the lamps already on at key-on): openpilot cannot be
  engaged - neither cruise **nor MADS** - until the VSA clears it. The banner
  reads "VSA Fault Stored / Clears after driving above 35 km/h", and SET, RES or
  the LKAS button get "VSA Fault: Clears Above 35 km/h" (35 km/h is what route 113
  showed - one observation). The moment the VSA clears (half a second later on
  screen; a press inside that half second is still refused, the next one is not),
  everything is available again; nothing engages by itself, so press LKAS (or SET)
  once it has. The flag is set about half a second after openpilot's car process
  starts (about 2.6 s after key-on), well before openpilot finishes starting up
  (about 8 s on routes 111 and 113), so its first screen already names the fault.
  MADS is refused
  on purpose: the EPS refuses torque while the VSA holds the fault (and hard-faults
  30 s after key-on), and the board steers only above 51.5 km/h, well past where
  the fault clears - so there is no speed at which lateral could work with it
  stored. An already-enabled MADS is not switched off by it.
* **No "turn the car off and on" after the VSA clears.** The board reports the
  EPS latched while the VSA holds its fault (the EPS follows the VSA), and its
  0x70B can then go quiet for seconds; on route 113 the EPS-latch alert announced
  "Steering Fault / Turn the car off and on to clear it" as MADS engaged, 0.7 s
  after the EPS had cleared with the VSA. That alert is now hidden while the VSA
  fault is up and forgets any latch when it clears; a real latch afterwards is
  confirmed again from fresh frames and announced as before.
* **Sound:** one prompt per fault - "Stability Control Fault / Brakes, ACC, CMBS
  degraded" for 3.5 s - and none if the fault disengaged something, because then
  the disengagement alarm is the one sound. Banners are silent. A refused SET
  still gets upstream's refuse tone, per press.
* **In the logs:** `carStateSP.vsaFault` (faulting now) and
  `carStateSP.vsaStoredFault` (fault lamps on outside the start-up bulb check), on
  every route including qlogs; the events `vsaFault`, `vsaStoredFault` and
  `vsaFaultAnnounce` in `onroadEventsSP`; a stored fault also shows upstream's
  `carNotReady` in `onroadEvents` (that is the event that refuses the engagement).
* **The bits are provisional** (named from timing; no Honda DBC has them), so the
  rules are narrow: live = 0x1A4 byte 2 bits 2-3, or 0x1EA's inertial-invalid bit
  with BRAKE_ERROR; stored = 0x1A4 b3.3/b4.0/b6.0 (never seen in a start-up bulb
  check, nor anywhere outside routes 110-113) from the first frame, or b3.6/b3.7
  (which the bulb check lights) after a 5 s start-up window, for 0.5 s. 0x1EA's
  counter is not checked, so it can never cost openpilot `canValid`. Two lamp
  bits of this fault (b3.5, b4.1) are deliberately left out: they also sit on for minutes at a time on 45 earlier drives (June
  2026) while the VSA braked normally. Replayed over all 166 logged routes, only 110-113 set
  either flag. Nothing else on any car changes: every other Honda reads both flags
  False, and on every other car the new code adds nothing.
* **Watch:** a normal drive should never show any VSA text, and `carNotReady`
  should never appear in `onroadEvents`. If one does without the cluster's VSA
  lamps, report the route - that is a provisional bit misread.
* **Tests:** opendbc `test_vsa_fault.py` (33: real frames from routes 110, 111,
  112, 113, 10f and the other lamp state on route 69, through the real
  `CarInterface`, a stored start with card starting 2.1 s late, 10f's bulb check
  stretched past the longest seen; 0x1EA's counter; garbage and missing frames; a
  monitor that raises; other Hondas); sunnypilot `test_vsa_fault_alert.py` (47:
  the events, both state machines and MADS, the AlertManager path and its sounds,
  the onset with the VSA's flag one frame late, a live fault with CAN invalid,
  the EPS-latch alert across route 113's clear, the mici text fit, selfdrived's
  and card's wiring, the `CarStateSP` capnp/dataclass agreement). Details:
  `docs/fork/CAR-HONDA-ACCORD-9G-AU.md` 6.6 and 10.6.

---

## 2026-10-01 — Longitudinal (braking): a softer final stop; CRUISE_OVERRIDE stays 1

**The last moment of an openpilot stop should no longer grab.** Measured on the
45 stops openpilot completed by itself (routes 3e-103): the brake was already at
the full standstill hold (185 of the hold's 189 counts) when the wheels stopped,
while openpilot was asking for almost nothing (-0.16 m/s²). That is the jolt at
the end: 0.92 m/s² at the stop on average, 1.02 behind a stopped car. Now, while
the car is still rolling in the stopping phase, the brake is held at 125 counts
instead, plus about 17 per degree of downhill; 0.55 s after the wheels read zero
it rises to the usual hold in about a quarter of a second.

* **Where:** it rides on **Dynamic Longitudinal Learning** (the same toggle as
  the stop-release debounce and the gentle brake release), so with the toggle
  off nothing changes. No new setting.
* **What you will feel:** a gentler settle at the end of a stop, and a slightly
  longer final roll: about 0.1-0.2 m and 0.3-0.4 s more. That is an estimate,
  not a measurement - the next drive measures it.
* **What does not change:** the hold itself (189, byte for byte once it has
  risen), launches, all braking before the stopping phase, the brake pump (it
  still runs continuously on the final approach), the learners, and stock
  emergency braking (a lower openpilot brake can only let the car's own AEB
  through earlier). A stop that starts at a standstill gets no ceiling, and
  neither does one that starts faster than 1.2 m/s (about 4 km/h; your 45
  logged stops, and the 32 in the review replay, started at 1.08 m/s at most).
* **When it gives way early** (back to today's brake, rising 5 counts per frame):
  the wheels start turning again after reading zero; the car is not slowing
  (weaker than 0.25 m/s² for 0.4 s, counted only once the brake has sat at the
  ceiling for 0.3 s, so a stop that is still building pressure is not handed
  back); or 1.9 s after the stopping phase began, whatever the wheels are doing.
  So in the worst case it is gone 2.4 s after the stopping phase began (every
  replayed stop rose on `settle`, at most 1.82 s in). The brake pedal, the gas
  pedal and a disengage remove it at once, and the brake is 0 on the first frame
  after a disengage. If openpilot leaves the stopping phase before the car stops
  (to brake harder, say), the ceiling goes at once: it never limits that braking.
* **On your 45 logged stops** (the recorded signals replayed through the new
  code): 44 would have had the ceiling; the brake when the wheels read zero
  drops from 170 to 137 counts (median); 29 of the 44 are on a downhill, and the
  pitch the code uses matches the pitch once stopped (it is the road, not the
  car nosing down under braking); the wheel-zero signal never flickered.
* **New log line:** one per stop, `hondastop rise=<why> t= roll= still= entry=
  cap= ceil=` (`why` = `settle` normally; `moving`, `weak` or `max_roll` when it
  gave way early) or `hondastop end=left` when the stop ended first, or
  `hondastop skip=speed v=` when it started too fast to get a ceiling.
* **The pump question - answered, no change:** the pump is not overused. It runs
  28% of the time a brake command exists; stock ACC ran it 53%. Runs are short
  (median 0.66 s). A suggested "no pump below 30 counts" was dropped: light
  commands do brake the car, and it would have restarted the pump through its
  quiet period.
* **CRUISE_OVERRIDE stays 1 (you asked to remove it).** MVL *does* use it
  (`CC.longActive or CS.out.stockAeb`), and you drove that version in
  June-July. In the logs the bit makes no measurable difference to the VSA's
  braking or to BRAKE_ERROR - but sending 0 has only ever happened in short
  tails after a disengage, never during sustained braking, so removing it would
  be an untested change with nothing to gain. Every BRAKE_ERROR since June was a
  ~1 s silence on 0x1FA, not this bit: on drive 84 the panda was dropping a
  forced minimum brake (so nothing reached the car for a second); on b5-b8
  nothing was sent. The bit is now documented in the code, and a test pins it.
  (The other override bit you tried, `ACC_OVERRIDE_STOP`, was removed earlier,
  in `d9498a1a`; nothing of it is left.)
* **Also fixed:** a speed reading of NaN made the brake code raise, which would
  have meant no brake message and a BRAKE_ERROR a second later. It now holds the
  brake instead. Never seen on the road; found by tests.
* **Not in this update:** the "no coasting in the last meter" change for stops
  without a lead car waits until this one is measured, so each drive tests one
  thing.
* **Your part:** when stopping or stopped, take over with the brake or the gas,
  not the cancel button. Cancel drops the brake at once (the panda insists), and
  the car then creeps - that is the "rolls" in two of your logged cases.
* **Watch on the next drive:** deceleration at the moment the car actually stops
  (camera/IMU, not wheel speed) - target a median of 0.6 m/s² or less and 1.0
  for the worst tenth (today 0.92 and 1.53); no jerk spike in the 0.8 s after the wheels read zero; at
  least 3.5 m to a stopped car ahead (4.1 today); one `hondastop` line per stop,
  nearly all `settle`, and every `weak`/`max_roll` on a downhill or a slow brake,
  and any `skip=speed` a stop that really did start fast;
  no creep while held and no rollback at launch; no 0x1FA gap over 0.1 s; and
  BRAKE_ERROR only in the first frame after power-up. The first drive also
  carries the upstream sync's change to when the stopping phase starts (behind
  a stopped car it should now start at 0.80 m/s, about 3 km/h); no stop since
  the sync is in the logs yet.
* **Tests:** 28 new soft-stop tests (every timer, the hill term, the gate, the
  entry-speed bound, the 1.9 s bound counted from entry, random inputs, never
  raising); through the real controller it only ever lowers the brake, the hold
  is byte-for-byte today's, the learners never see it, other cars, the toggle
  off and a stop started at 1.5 m/s are bit-identical; CRUISE_OVERRIDE is 1
  on every brake message, the brake is 0 after a disengage, and at most one
  nonzero brake message follows a brake or gas press. Details:
  `docs/fork/CAR-HONDA-ACCORD-9G-AU.md` 7.7-7.8. Commits: opendbc `cf9ad7ad`
  (the NaN-`vEgo` guard), `c65d5033` (`CRUISE_OVERRIDE`), `8b00f3cc` (the soft
  final stop), `66de8d56` (`FORK.md`), `3a131bf3` (after review: the 1.9 s bound
  counted from entry, the entry-speed bound).
* **Review replay** (the real controller driven from 14 logged routes, 300 min,
  144 min engaged): no exception, no 0x1FA gap, CRUISE_OVERRIDE 1 throughout,
  brake 0 after every one of 453 disengages; the brake when the wheels read zero
  136 counts median with the ceiling against 173 without; the hold 2 s later
  189 in every stop, as today. Re-run after the review fixes: every CAN frame
  identical to the reviewed code in all five set-ups (1.8 million control
  steps), and the same 33 `hondastop` lines - no stop started above 1.2 m/s
  and none reached the 1.9 s bound.

---

## 2026-10-01 — Longitudinal (pedal): the measured gas law; the pedal and aero learners retired

**The comma pedal now asks for the throttle this car actually needs.** The old
law gave 1.4-1.7x too much pedal per m/s² at 22-72 km/h, so a request from a
roll first over-delivered (aEgo 1.34-1.42 against a target of 0.95-1.15 for the
first 2 s) and then sagged while openpilot's own controller unwound. The new
law (v2) uses the pedal response measured on 51 of your routes. It is on by
default; turn it off to get the previous law back exactly.

* **Where:** sunnylink, Vehicle → Honda Settings: **Measured Gas Pedal Law
  (2013-15 Accord)**. Offroad only; it applies at the next drive (the car reads
  it once at ignition). The comma 4's Settings → vehicle card shows which law
  the car will use (`v2`/`v1`), and the `hondadyn` log line says which one ran
  (`gaslaw=`).
* **What you will feel:** a softer, steadier pull from a roll at 20-70 km/h:
  for 1.0 m/s² at 72 km/h the pedal goes 0.742 → 0.467. The lunge-then-sag is
  what goes away; sunnypilot's controller adds whatever is really missing.
  Above about 60 km/h the cruise pedal is the measured one, a little lower than
  before (0.122 against 0.169 at 72 km/h).
* **What does not change:** every launch below 11 km/h (v2 *is* the old law
  there, to within float rounding); the hand-over between gas and brake below about 60 km/h
  (same offset, same slope through the gap - a steeper gap there would risk
  surging in stop-and-go); the point where the pedal reaches zero and where the
  brake comes on (the aero change below moves the latter slightly, with the
  learning toggle on); the brake command itself (identical under both laws); max
  accel (still 1.6 m/s² - raising it was dropped: the 1.6 clip only bound during
  launches that were already overshooting). Every other car keeps upstream's
  pedal law.
* **The self-learning pedal gain and aero factor are gone** (the "Dynamic
  Longitudinal Learning" toggle). The pedal gain could not save anything (its
  progress was reset at every ignition: six weeks moved it by 0.007) and was
  steered by openpilot's own integrator toward the wrong answer. The aero factor
  wandered 0.7-1.5 from drive to drive. **With the learning toggle on, this
  moves the brake-on point slightly:** your saved aero factor was about 0.80
  and is now 1.0, so light braking at 90 km/h gets about 5 counts less brake
  (the brake comes on at 0.27 instead of 0.21 m/s² of net decel). The brake
  learner and the hill term are unchanged.
* **Drive modes (ECON / D / S):** the car now knows which one it is in (S if
  the lever is in S, else ECON if ECON is on, else D) and has a per-mode pedal
  multiplier, all 1.0 today, so nothing changes yet. A change of mode fades the
  pedal over 2 s instead of stepping. There are only 87 s of engaged ECON and
  79 s of engaged S in a month of logs - not enough to fit anything - so the car
  now counts engaged time and steady-pedal samples per mode, in the `hondadyn`
  line (`slot=`, `modesec=`, `modeadm=`, `modetot=`) and on the comma 4 card
  (`D / ECON / S`, minutes). These are counted only while **Dynamic
  Longitudinal Learning** is on (the gas law itself runs either way). **Your
  part:** with that toggle on, drive at least 15 minutes engaged in ECON and 15
  in S, including gentle accelerations at 40-80 km/h.
* **On screen:** the comma 4 card that showed six "learned pedal gain" numbers
  (which could not move) now shows `gas law` - the law the car will use from
  the next drive, e.g. `v2 next drive` - with the brake gain, and the engaged
  minutes per mode. Another Honda (the law does nothing there) sees only the
  brake gain. sunnylink's Cruise page shows engaged seconds per mode instead of
  the pedal gains and the aero factor. **RESET** puts back the brake correction
  only; the minutes per mode are kept (they are a tally of the data, not a tune).
* **Params:** new `HondaElesysGasLawV2` (backed up, default on) and
  `HondaDynModeSecD`/`ECON`/`S`; `HondaDynPedalGain0`-`5` and
  `HondaDynWindFactor` are no longer registered (the old files stay on the
  device, unread). `parse_hondadyn.py` needs no change: the line lost `pedal=`,
  `pedalc=` and `wind=`, and the script skips missing fields.
* **Also fixed:** a fingerprint without the gearbox's `GEAR` signal made
  `CarState` raise (found by fuzzing; the real car always has it). And S is now
  confirmed: the gearbox reports `GEAR = 26` whenever S is selected (16,164
  frames on b1, dd and fc), so the comments that said it had never been seen
  are corrected.
* **Watch on the next drive:** openpilot's integrator (`uiAccelCmd`) at
  demand above 0.4 m/s² should move toward zero (it was -0.21 to -0.23 at
  43-79 km/h), and the first 2 s of a request should no longer overshoot the
  target. At cruise above 60 km/h it should average within about ±0.05; below
  60 km/h it will stay where it was (+0.06 to +0.19), because that offset was
  deliberately left alone until the brake-side work. Check that the pedal does
  not hunt at 15-55 km/h in stop-and-go, and flag any pedal command at or above
  0.9 (the highest seen was 0.761).
* **Tests:** 31 new gas-law tests (golden pedal at every breakpoint, continuity,
  monotonic, nothing below the brake-on point, identical to the old law below
  11 km/h, the gap never steeper, the 2 s fade bound, the modes, the setting,
  other cars bit-identical); the real `CarController` under both laws and with
  NaN/odd inputs (never raises, `0x1FA` every frame it should); the tuner
  checks rewritten for the retirement; 7 new settings checks. Details:
  `docs/fork/CAR-HONDA-ACCORD-9G-AU.md` 9.1-9.2. Commits: opendbc `d2d482ed`,
  `9e076b33`; sunnypilot `db3fa190f`, `d93559f21` (after review: the readout only on
  this car, "next drive" on the card, RESET keeps the minutes, `FORK(...)`
  markers).
* **Review replay** (same inputs through both laws, engaged pedal frames): below
  11 km/h identical (51,742 frames, largest difference 0); 11-22 km/h 0.75x the
  old law's mean pedal, 22-36 km/h 0.69x, 36-108 km/h 0.71-0.84x, above 108
  km/h 0.80x; the brake identical under both laws on every route. Open loop: what
  sunnypilot's own controller then adds is for the next drive to show.

---

## 2026-10-01 — lateral batch: the car's own torque numbers, an honest torque report, a 0.38 s delay fallback

**openpilot's learned steering strength was stuck on a floor borrowed from
another car.** torqued started from the 2018+ Accord's values (via
`substitute.toml`), so it could only learn a lateral-accel factor between
1.18 and 2.20, and it sat on 1.18 on every route from ed to 103. This car
is a different steering system (torque 1.0 = 2560 on `0x0E4` = 160 serial
counts at board authority 160), and torqued's own estimator sees a raw
factor of 0.67 in town to 1.47 on the highway, 0.79-1.35 filtered.

> **2026-10-03: the prior is now `[1.25, 1.25, 0.18]`** (opendbc `e49da403`),
> changed before this batch reached the car. Route 10f, a clean highway
> commute, puts the car's factor at 1.63-1.66 - the estimator from an empty
> cache, a fit on the wire and the controller's own correction agree - and
> 1.1's 1.43 ceiling pinned it there (chained after fc → fd → 103 the raw sat
> on the ceiling 63% of 10f). fc/fd/103 give 1.2-1.5, town routes 0.67-0.9.
> Highway commuting dominates the engaged steering, and a feedforward that is
> too strong at speed is the worse error, so the window now follows the
> highway: **0.875-1.625** (friction unchanged, 0.09-0.27). Town drives are
> clipped at the 0.875 floor by design.
>
> * Replay with 1.25 (the real `TorqueEstimator`, empty cache): fc → fd →
>   103 → 10f is valid 58 min in and ends 1.352 / 1.362 / 1.459, never at a
>   limit; 10f alone is valid at 18 min and ends 1.578, its raw above the
>   ceiling 69% of the time; town first (d5..e2 → fc → fd → 103 → 10f) is
>   valid at 23 min, sits on the floor through e2 and fc (0.882, 0.876) and
>   climbs back to 1.353 by the end of 10f.
> * Day one asks for about 5% *less* torque per m/s² than the 1.183 the car
>   sat on through 103 (10f ended at 1.302), not 7.5% more, so the
>   frames-at-160 estimate below (made for 1.1) should be a high bound.
> * Still one reset: the car goes from the substitute straight to 1.25.
> * Read the checks below with 1.250 / 0.875 / 1.625. A filtered factor
>   within 0.03 of 0.875 is town driving on the floor - now expected, not a
>   warning; within 0.03 of 1.625 is the highway pressing on the ceiling.
> * Details and the full replay table: `docs/fork/CAR-HONDA-ACCORD-9G-AU.md`
>   2.4.

* **Its own prior:** `[1.1, 1.1, 0.18]` in opendbc `override.toml`. torqued
  can now learn 0.77-1.43 (friction 0.09-0.27). Live learning stays on.
  That window holds every filtered value in the replays, but not every raw
  one: its floor clips up to ~24% of a town route's raw samples (d9, fc),
  its ceiling ~1% of a highway route's (fd). No ±30% window can hold
  0.67-1.47 (a ratio of 2.2 against 1.86), so 1.1 is a compromise.
  Day one asks for about 7.5% more torque per m/s² than today's 1.183; the
  board still clamps at 160.
* **One reset, on the first drive.** The new prior throws torqued's saved
  points away once, including points learned at authorities 40-200, when
  "torque 1.0" meant something else each time. Until it has enough points
  again (about 25-60 min of steering above 54 km/h in the replays) it uses
  the prior.
* **The offset survives the reset.** torqued's learned offset (-0.42 to
  -0.50 on every route) cancels about 0.4 m/s² of road crossfall. After a
  reset it restarted at 0, which would have meant a pull after every
  engagement on that drive. The car now carries -0.43 in its CarParams and
  torqued starts from it (`torqued.py`, `FORK(HONDA_ACCORD_9G_AU)`; every
  other car still starts at 0). It also survives EnforceTorqueControl and
  NNLC: their re-run of `configure_torque_tune()` would reset it to 0, and
  sunnypilot's `interfaces.py` (`FORK(HONDA_ACCORD_9G_AU)`) now keeps it.
* **Torque is reported only while the board steers.** While
  `linbusGateway.actuating` is false, `carOutput` reports 0 torque. torqued
  stops learning from frames nothing followed, no "turn exceeds limit"
  alert can fire, and the torque bar shows 0. What goes on the wire is
  unchanged (`0x0E4`, `torqueOutputCan`, the ramp).
* **Steering-delay fallback 0.58 → 0.38 s.** `steerActuatorDelay` is 0.18;
  lagd's fallback and the LagdToggle-off delay both add 0.2. lagd sat at
  0.58 for about 5 h (d7 to fd) before it relearned. Its learned 0.342 is
  kept. With LagdToggle off, Settings shows "0.18 s + 0.20 s = 0.38 s".
* **Unchanged:** full scale stays 2560 = 160 counts (nothing above 160 has
  been sent since d8), and the PID gains and friction threshold.
* **For the future:** any change to the board's `GW_LIN_AUTHORITY` or full
  scale must change the `override.toml` prior too. The prior is torqued's
  cache key, so changing it is what discards points learned at the old
  scale.
* **NNLC:** without the substitute line, its model lookup still picks
  `HONDA_ACCORD.json` (fuzzy). NNLC is off on this car.
* **Check on the next drive:**
  * `lateralTorqueParameters` starts at 1.100 / -0.43 / 0.18 with 0 points.
    It may not be valid by the end of the first drive.
  * The filtered factor within 0.03 of 0.77 (below 0.80) means town driving
    is pressing on the floor (the replays' lowest was 0.793); within 0.03 of
    1.43 the same on the highway (highest 1.347).
  * `carOutput.actuatorsOutput.torque` is 0 whenever `actuating` is false,
    and otherwise matches `carControl.actuators.torque`.
  * No pull at takeovers. The integrator should stay near +0.05 on
    straights.
  * `lateralDelay` reads 0.342 "estimated", or 0.38 if ever unestimated.
  * More frames at 160 are possible, because a lower factor asks for more
    torque: the review replay estimates 0.9-1.0% of actuating frames above
    54 km/h today, 1.0-1.6% on day one. Still nothing above 160.
* **Commits:** opendbc `d288838a` (prior + seed), `bddc6395` (report +
  comment), `1f7c50fd` (delay), `f60e7704` (review: window wording,
  sturdier tests). sunnypilot `c4a6262f7`, `7e9ffe547`, `71b071a2c`,
  `4e606d119` (the seed survives EnforceTorqueControl / NNLC).
* **Tests:** 17 new in `test_elesys.py` (prior, seed, report incl. `0x704`
  through the real CarInterface, the 2560 scale, the delay, the brake
  release step on the wire), `test_torqued_elesys.py` (11),
  `test_latcontrol_reported_torque.py` (7), `test_lagd_elesys.py` (5).
* **Replay (review):** the real CarInterface over 11 routes (4.07 h) put
  byte-identical sends on the wire to the parent commit on every frame, with
  no exceptions, no `0x1FA` gap and no nonzero brake after `longActive`
  dropped.

---

## 2026-10-01 — "restart the car" when the EPS latches; download progress; the rollback branch is gone

**When the EPS latches until key-off, the comma 4 now says so.** Once per latch,
with one short sound: **"Steering Fault"** / "Turn the car off and on to clear
it". After that, a silent **"Steering Off Until Restart"** every 5 minutes for
as long as the latch lasts.

* **Only a warning.** It drops nothing and blocks nothing: cruise keeps working,
  you can still engage, MADS stays as it was. It just tells you steering is gone
  until the key cycle.
* **Never over driver monitoring.** If the EPS latches while the orange "Pay
  Attention" / "Touch Steering Wheel" is up, that stays on screen with its sound;
  the steering fault waits its turn.
* **When it fires:** the board reports the key-cycle latch (`RETRY_IN 255`) for
  1 s of fresh frames. Not on the 3 s "no acknowledgment" hold, not on a
  transient, not when the board is silent, and never on another car.
* **Once, not twenty times.** After a real latch the board's `0x70B` frame keeps
  dropping out for 0.1-25 s at a time (fc, fd: about twenty gaps a drive), and a
  dropped frame reads as "not latched". Only fresh frames count either way, and
  it re-arms only after 3 s of fresh "not latched".
* **It waits until it can be seen:** warnings show only while openpilot or MADS
  is engaged, so a latch confirmed while you are disengaged is announced when you
  engage again.
* **Checked against your drives:** fd, fc, f2 and ed each announce once, about
  1 s after the latch; 102 and 103 raise nothing.

**Settings > software shows what a download is doing.** After you tap "download
update", and also while the comma downloads an update on its own in the
background, the button reads "downloading..." plus one of:

* **code NN%** - fetching the branch, git's own object count. Usually seconds;
  an update under 100 objects shows no number.
* **checking out** - checkout and submodules. No number, because git gives none.
* **os update NN%** - only when the update brings a new AGNOS. The share of the
  image downloaded, by size: the system image is 99% of it, so the number now
  moves with the download. MVL's version counted the seven OS partitions the
  same, so the six small ones raced it to ~91% in seconds and the system image
  crawled the rest. Still no time estimate - nothing here measures time.

Each meter's 100% is always shown, and the progress is gone before "finalizing
update..." as before. The git output still goes to the log.

**"download update" stands out** when an update has been found and is waiting
for your second tap: a green disc behind the icon, a brighter button and white
text (from MVL's branch). Only in that state, so it never mixes with the
progress text.

**The rollback branch `pre-upstream-2026-09` was deleted** from
SoRadGaming/sunnypilot and SoRadGaming/openpilot on 2026-10-01. It could not have
been installed from the device: the updater now on the car reads the AGNOS
manifest at `openpilot/system/hardware/comma/agnos.json`, and that branch is
AGNOS 18.4 with the manifest somewhere else, so the update would have failed. The
upstream sync proved good, so nothing needs it. `pre-*` snapshots still work the
same way; `docs/fork/README.md` now says to check a snapshot can install before
calling it a rollback (a moved `agnos.json` cannot install; a different AGNOS
version alone installs by downgrading AGNOS).

* **Tests:** 19 for the alert (debounce, the fc/fd gaps, deferral, reminder,
  warnings only, never over driver monitoring, the text against the comma 4's
  alert renderer with the real fonts, selfdrived's wiring), 27 for the progress
  (throttle, labels, a real `git fetch`, the AGNOS weighting through `agnos.py`,
  the real `Params`, `fetch_update()` itself), 6 that drive the real button in a
  headless window.
* **New param:** `UpdaterDownloadProgress` (cleared at every manager start).
  The first start after this update rebuilds, as any `params_keys.h` change does.

---

## 2026-09-30 — the fast-wheel takeover is now a setting

**Turning the wheel fast turns MADS steering off (not a pause), and you can now
switch that off or change how fast "fast" is.** Nothing changes unless you
change it: it is on by default at 200°/s, exactly as before.

* **Where:** sunnylink, Steering → MADS Settings: **Turn Off Steering on a Fast
  Wheel**, with **Fast Wheel Threshold** under it. On the comma 4, Settings →
  vehicle: **off on swerve** (ON means a fast wheel turns steering off) and
  **swerve at** (the threshold; tap to step through).
* **Thresholds:** 150, 200 (default), 250 or 300°/s, held for two frames
  (20 ms). In two hours of logged lane keeping on this car the wheel never went
  above 151°/s, so 150 can turn steering off on a hard curve. Any other stored
  value reads as 200.
* **Off:** a fast wheel alone never turns MADS off. The gateway's own pause on
  driver torque is unchanged - a swerve during an override just pauses and
  resumes like any other override.
* **Applies at once,** onroad or off, within 0.1 s; no reboot.
* It still applies to every car, not just this one (`docs/fork/README.md`,
  "Where the fork does not follow those conventions").
* **Tests:** 23 new MADS cases (every threshold, off, a raised threshold
  during an override, live changes, bad values) and 15 settings-agreement
  checks. `LKAS-GATEWAY-PROTOCOL.md` section 9 "Other" has the details.
  This is also the takeover's first changelog entry: it arrived with
  `35622a994` and had none.

---

## 2026-09-30 — map updates from offroad mode, and from sunnylink (`1b05c21d8`)

**Parked with the car on and the device in offroad mode, the update buttons said
"car must be parked".** They checked the ignition, not whether openpilot was
driving. Offroad, openpilot controls nothing, so:

* **Update now** (NSW zones and OSM maps) works whenever the device is
  offroad, ignition on or off. Onroad it answers "offroad only".
* A newly downloaded NSW index is loaded whenever the device is offroad.
  Going onroad cancels a check that is still running.
* **Automatic** downloads are unchanged: parked with the ignition off, on
  unmetered Wi-Fi or ethernet.
* **sunnylink**, Cruise → speed limit: **Update NSW Speed Zones Now**,
  **Update OSM Maps Now** (offroad only; the switch flips back once the
  device takes the request) and **Update OSM Maps Weekly**.
* An OSM request is checked before the download starts: refused onroad, with
  no region set, or while one is already running. A request made long after
  the weekly update was no longer dropped.
* Driving off does not stop an OSM download that has already started - mapd
  has no cancel. The docs and the sunnylink text say so.

## 2026-09-29 — NSW speed zones: the car's limit from Transport for NSW data

**In NSW the speed limit now comes from Transport for NSW's own speed-zone data**
(CC BY 4.0) instead of OpenStreetMap. It covers every public road, local streets
included, plus school zones with their real times and school days. OSM is still
used outside NSW and wherever NSW has no match. It is live by default. Switch it
with **NSW Speed Zones** in sunnylink (Cruise): Live, Log only or Off.

* **Coverage on your 25 drives:** NSW has a limit 96% of the time with GPS,
  against OSM's 70%. On roads under 60 km/h it is 93% against 46%. Where both
  have a limit they agree 95% of the time.
* **Tunnels:** the car follows the tunnel on wheel speed and heading when GPS
  drops out. City-bound through the M4 East it reads 90, then 80 on the Rozelle
  ramp. No street limit from above ever reaches the car underground.
* **Your rules:**
  * a Variable (peak) limit drawn over a fixed one gives the higher, normal speed;
  * on-ramps keep the road's own zone until the merge.
* **Data:** a weekly GitHub Action in `SoRadGaming/openpilot` builds it from
  TfNSW's files and publishes it as the `nswzones-latest` release (about 22 MB).
  The comma downloads it by itself, parked on Wi-Fi. Settings → maps shows its
  date and has an update button.
* **Checks:** a weekly build that would RAISE limits stops for a human look.

Replayed over all 25 drives: 128 prompts. With OSM only it is 72; the car
recorded 141. Most of the new prompts are real limits on streets OSM had
nothing for. The list of things to check on the road is at the end of
`docs/fork/NSW-SPEED-ZONES.md`.

## 2026-09-29 — speed limits: no carried limit, no tunnel prompts, a maps page (`2e7866503`)

**The map speed limit was wrong off motorways.** Across 25 drives there were 141
prompts:

* 43 were the previous road's limit, carried onto a road with no limit in OSM
  for the rest of the drive.
* 26 came from the M4 East, M8 and Iron Cove tunnels. GPS drops out there, and
  mapd matched the streets overhead (40 or 50 while you were doing 80).
* Behind both, the comma 4's OSM tiles had never been refreshed. It has no OSM
  screen.

Now, with **Strict Map Speed Limits** (sunnylink, cruise → speed limit; on by
default):

* **Only a real new limit prompts.** A road with no limit, or the same limit
  coming back after a junction, is not one. A carried limit is dropped after
  10 s on a road with no limit and good GPS, and engaging on such a road does
  not prompt for it.
* **Tunnels hold the limit you entered with.** It holds until the map has found
  the road again: the road name changes, or 10 s pass after GPS returns.
* **Settings → maps** shows when the OSM maps were last updated, and has an
  update button (parked only; keep the device on until it finishes). With
  **update weekly** on, which is the default, it refreshes by itself when
  parked on wi-fi. A phone hotspot counts as wi-fi unless it is marked metered.

Replayed over all 25 drives: 72 prompts instead of 141. Every prompt from the
road you were actually on is kept, none are carried over and none come from the
tunnels. Every tunnel exit prompts the correct next limit. With the setting off
the car behaves exactly as before.

Still coming: NSW's own speed-zone data (every road including local streets,
plus school zones), replacing OSM in NSW. That is being built and tested
offline first.

## 2026-09-27 — upstream sync: sunnypilot `a5f44653d`, opendbc `f95f996f`

**The fork now runs on current upstream sunnypilot (openpilot 0.11.2, sunnypilot
2026.003.000).** Merged as sunnypilot `6b6b2b31e` / `d1a14edcb` and opendbc
`8bd6e314`, plus the fixes from the review after it. The rule was: take upstream,
but keep this car's behaviour wherever upstream changed it; every other car gets
upstream's. The full list, item by item, is `docs/fork/UPSTREAM-2026-09.md`.

**First boot: do it parked, with internet.**

* The OS updates from AGNOS 18.4 to 19.7 before openpilot starts. It downloads
  first and blocks startup until it is done.
* The internal panda is reflashed (new firmware). Honda safety is unchanged.
* The first start builds the new tree, which takes a while.
* Expect the Experimental-mode confirmation page once, if you turn it on.

**Kept as it was on this car:**

* **Stopping.** Upstream now starts a stop below 0.3 m/s and ramps at 1.0 m/s³
  for every car. This car keeps 0.8 m/s and 0.8 m/s³, the tune its red-light
  holds were proven on, plus the stopping-exit debounce. The one difference: the
  0.8 m/s is now checked against the measured speed rather than the plan's.
* **Engage speed.** Upstream lets gas-interceptor Hondas engage from standstill;
  this car keeps its 19 mph minimum.
* **Lane changes.** Upstream's new lane-change logic, with the firm-or-held nudge
  on top. A brush still does not start one.
* **The gateway.** Steering commands, `0x500`, the board telemetry and the
  in-app board update are unchanged. A replay of route `00000103` sent
  byte-identical `0x0E4` and `0x500`.

**What changes for you:**

* **MADS in Pause mode:** with the brake held, lateral stays paused until you
  release it, including at a standstill and at the end of a board override
  (upstream's brake guard). Route `00000103` was recorded with "remain active",
  where this changes nothing, so check which mode the device is set to.
* **Turning MADS on while you have the wheel** during a board override now
  starts it paused. Before, it was active for one frame first.
* **Curves with vision curve slowdown on** can brake harder: up to 1.2 m/s²
  where the old planner used about 0.35–0.6. The set speed is now handled outside
  the longitudinal MPC and jerk-limited. Road-test it.
* **Steering delay:** the delay learner drops what it had learned (0.38 s),
  uses 0.58 s until it has relearned, and now learns only above 80 km/h. Accepted
  as a one-time relearn: the first stretch of highway puts it back near 0.38 s.
* **Driver monitoring:** camera alerts at 5 / 8 / 13 s (were 3 / 5 / 11), wheel
  alerts at 5 / 15 / 25 s (were 15 / 24 / 30), a new sound on the first "Pay
  Attention", and timed lockouts (1, 5, 15, 30 min) after two red alerts or one
  ignored for 5 s. The DM slowdown starts 5 s later. The right-hand-drive face
  icon is no longer mirrored.
* **Sounds:** engage, disengage and refuse are re-recorded, and the warning
  alerts play new files.
* **Screen:** a screensaver shows for 5 minutes before the display turns off
  offroad. Settings are reordered: models, vehicle, gateway, then the rest, with
  a new software tile.
* **If the screen UI crashes it no longer restarts by itself;** that needs a
  reboot.
* **Log names:** `livePose` is `deviceMotion`, `liveDelay` is `lateralDelay`,
  and so on. Old logs still decode; the parquet scripts in `S:/OP` keep working
  while `S:/OP/cereal` keeps the old schema.
* Routes start about 0.5 s sooner, and remote "Take Snapshot" is gone.

**Check on the first drive:**

* No ACC/CMBS fault on the first ignition, and Settings > gateway shows the
  board's hash.
* Stops latch at about 0.8 m/s and hold without rolling; no engagement below
  19 mph.
* During a board override (`0x70B` reason 4) MADS stays paused and
  `latActive` stays 0 on every frame.
* In Pause mode, a held brake keeps lateral paused until released.
* A brush with the blinker on does not change lanes; a firm tug or a held push
  does.
* Curve entries with vision curve slowdown: how hard it brakes.
* Steering feel before and after the first stretch above 80 km/h (the delay
  learner).
* No `*Lagging` events in the first routes (a new CPU cap applies onroad).

The fork's own code moved with upstream's layout: every sunnypilot path is now
under `openpilot/`, and the board image is
`openpilot/sunnypilot/selfdrive/pandad/eps_lkas_appslot.bin` (the firmware
repo's `bundle_appslot.py` finds either layout since `862540c`). All fork tests
are `unittest` test cases now, run with `tools/test_runner.py`, and pass with
upstream's whole suite.

## 2026-09-27 — MADS stays paused through the whole board override (`2cfcd3c6a`)

**While you had the wheel, openpilot kept asking to steer on every other frame.**
When the board hands the wheel back (`0x70B` reason 4, driver override), MADS
pauses: lanes stay dashed, lateral goes inactive. On the next frame the generic
silent-resume saw nothing holding the pause (no brake, no gear event) and
re-enabled it, and the frame after that the gateway paused it again. Route
`00000103` from t=58.5: 31 s of override with `carControl.latActive` reading
`0101…`. The steering was not affected, because the board ignores `0x0E4` while it
has let go, but openpilot's request and the board's view disagreed the whole time.

* The pause now holds for as long as the board reports the override, the same
  way a held brake holds a brake pause.
* When the board lets go, MADS resumes through the normal path, so a brake still
  held in Pause mode keeps it paused until you release it. That is also what
  upstream's new brake guard expects.
* Releasing the brake in the middle of an override no longer resumes.
* A fast-wheel emergency takeover on the same frame as the override turns MADS
  **off**, as designed. Before, the pause beside it turned "off" into "paused".

This is safe with the Stage 10 board image: its override latch is compiled out
(`GW_DRIVER_LATCH 0`), so reason 4 ends on your hands and the release dwell alone.
The board does not wait for openpilot to ask again.

Eleven tests in `sunnypilot/mads/tests/test_mads_gateway_pause.py`. Five of them
fail on the old code.

## 2026-09-27 — a lane-change nudge must be firm, or held

**Just touching the wheel with the blinker on started a lane change.** The
nudge threshold is 600 counts (lowered from 1200 on 2026-09-16 so weak
deliberate nudges at cruise work), and the lane-change logic confirmed on a
single model frame: route fc t=768.8 went on one 10 ms reading of 645.

Across 115 blinker windows on routes d9..fd, the pushes that confirmed lane
changes split two ways — **firm tugs that are often brief** (3765–4773 counts for
only 50–100 ms) and **light pushes that are held**. The brushes are the ones
that are both light and brief. So now, for this car only:

* **firm** (1500 or more in the wanted direction) confirms at once, as before;
* **light** (over 600, under 1500) must be held for 4 model frames — 150 ms.

Run through the real `desire_helper` on 92 recorded windows: 37 confirm at the
same instant, 29 later (mostly 50–150 ms, three at 0.4–0.9 s — weak pushes
hovering at the threshold), and **3 no longer confirm: peaks of 693, 740 and
903 held for one or two frames**. None confirms earlier, none confirms where the
old rule did not, and every other car keeps upstream behaviour (the rule is
keyed by fingerprint in `NUDGE_FIRM`).

`steeringPressed` stays at 600: driver monitoring and the lateral controller
should still see a light hand. Only the lane-change confirmation changed.
Eight tests in `sunnypilot/selfdrive/controls/lib/tests/test_lane_change_nudge.py`.

## 2026-09-27 — board `d995bc95` · the pothole latch

**LKAS faulting until restart after a big pothole** is the EPS's state-8 latch,
and both reported cases were the **same stretch of motorway**, 127 m apart in
opposite directions — fixed potholes on the regular route. The EPS's motor
torque swings hard against the column, it goes silent for 60–70 ms, and it comes
back refusing LKAS for the key cycle. Nothing the board or openpilot did started
it, and nothing passive clears it.

Board firmware `d995bc95` fixes the one thing the board did wrong inside every
such silence — its request counter froze while the EPS kept counting, feeding it
2–5 wrong-parity requests — as an experiment; see the board's CHANGELOG and
`docs/EPS-FAULT-STATES.md`. Every answered frame is unchanged. The next pass over
those holes with LKAS engaged is the test. **Until then, take over or hold the
wheel through that stretch.**

It goes in with the next board update, which also runs the per-phase idle
vibration measurement.

## 2026-09-24 — the update "hum" is the engine, and the next update measures it

**The trace worked.** It came out in route f6 with no SSH and said the wheel did
not move during the flash (0.6–0.7°, one 0.1° step). Together with f5 (same key
cycle, before) and a phone video of the whole update, the hum turned out to be
**engine firing vibration**, not the EPS: the V6's 3rd order (~44 Hz) and its
harmonic (~88 Hz), pitch-locked to idle rpm, **2.5× stronger after the flash**
at matched rpm and load, ~24× louder in the cabin, held until the engine was
restarted. The EPS neither makes nor amplifies it (column-to-body ratio 16.7 vs
16.5) and reports nothing. Full write-up: `docs/CAN-UPDATE.md` in the board repo.

The video puts the step **1.7 s after the knock, as the data stream begins**,
with rpm unchanged. So the update is still the suspect — as something that
knocks an engine vibration or noise control into a fallback — but which step of
it could not be told apart. **Workaround: cycle the ignition after an update.**

The flasher now makes every update answer that itself:

* **5 s baseline** before the knock, and **6 s after** the post-reboot HELLO
  through the app start and K2 re-split, which nothing recorded before.
* **An 8 s hold** with the bootloader session open and no data, between INFO and
  BEGIN — so the knock and the data stream are 8 s apart, not 1.7 s. INFO every
  2 s keeps the session alive; the board is in bypass throughout.
* **Engine rpm from `0x17C`**, and the accessory-load bit (`0x1A6` byte 2
  bit 6). Not `0x158`'s ENGINE_RPM field, which reads ~8% low in Park — the
  torque converter — and once produced "it cannot be the engine".
* **The firing-order amplitude per phase**, fitted in the column torque with its
  phase tracked from rpm, on the EPS's own 10 ms grid rebuilt from the `0x18F`
  counter. USB-batch receive times jitter ~10 ms, which would make a 44 Hz fit
  meaningless. Replayed over real f5/f6 frames it gives 2.10 and 5.02 counts
  against the independent 2.02 and 5.04.
* **Panda CAN error counters** per bus at every step.

**Confirmed by the owner: the car has active noise cancellation and VCM active
control engine mounts** — and the update left both fingerprints: structure up
2.5× (the mounts), cabin sound at 88 Hz up ~24× (ANC). So each phase also carries
a census of every car-bus ID against the pre-knock baseline: `lost` names any ID
that slowed below 80% or vanished, `new` any that appeared (something answering
our frames). On real f5→f6 traffic, 72 IDs, it reports nothing.

It arrives in the next route's `eps-lkas flash trace` line as a `phases` table:
`pre reset enter hold erase data finish copy post`, each with `rpm`, `ld`,
`o3` (and an off-order `ref`), `sd`, `ang` and error deltas `e0`/`e2`. **The
phase whose `o3` steps up is the trigger.** The update sits at 0% for ~13 s
before moving; that is the baseline and the hold.

## 2026-09-23 — board `d43b12aa` · the flash now records what it does to the steering

**A driver reported the EPS humming and the wheel moving slightly, left and
right, while the board was being reflashed over CAN in park — hands off the
wheel.** Nothing can say what happened, because nothing was watching: the
flash runs offroad, loggerd is not running, and the routes either side of it
end and begin outside the window. It is a 47.25 s hole with no data in it.

Meanwhile the panda was receiving the entire car bus for all of it — about
100,000 frames on bus 0 — and `_pump` discarded every one. The flasher now
keeps two of them:

```
0x156 STEERING_SENSORS   STEER_ANGLE (0.1 deg) + STEER_ANGLE_RATE, 100 Hz
0x18F STEER_STATUS       STEER_TORQUE_SENSOR (column torque), 100 Hz
```

kept as raw timestamped bytes — no decoding in the receive path, no opendbc
import in a module that has to load on a bench. Bounded at 24,000 frames
(~2 min of both), captured in a `finally` so a failed flash keeps its trace
too.

**And it comes out without SSH, because not everyone has it.** The first cut
wrote a CSV to `/data/eps-lkas-trace/` and stopped there, which is useless to
anyone who cannot fetch a file off the device. The trace now travels the way
everything else does:

```
flasher  decodes it into a summary + a 10 Hz series   (summarise_trace)
hook     puts that in EpsLkasFlashTrace, PERSISTENT   (survives the restart)
card     emits it to cloudlog on the next drive, once, then clears the param
```

So it lands in an ordinary route. Flash, drive, send the route — nothing else.
The CSV is still written for anyone who does have SSH.

The summary states the discriminator outright rather than leaving it to be
re-derived: `wheel did not move`, `moved, with column torque - looks like a
hand on the wheel`, or `MOVED WITH LOW COLUMN TORQUE - something drove the
column`. The decoders are cross-checked against `carState` on route f1 — 2.5°
against `steeringAngleDeg`, −74..0 against `steeringTorque` — and a test pins
both.

`EpsLkasFlashTrace` is PERSISTENT on purpose: `CLEAR_ON_MANAGER_START`, which
the other three flash params use, would throw the trace away at exactly the
wrong moment. It is written as a **dict**, not `json.dumps`, for the reason
that killed `card` once before.

Those two also separate the two candidate causes without a scope: **angle
moving while column torque stays in the low hundreds means something drove the
column; torque in the thousands leading the angle means a hand on the wheel.**
There is no third instrument available — `0x1AB STEER_MOTOR_TORQUE` does not
exist on this car, and the EPS's own motor torque is reported only over the
LKAS serial link, which the board stops mirroring the instant it enters its
bootloader.

**What is already ruled out.** The comma cannot reach the EPS: torque reaches
it only over the 12 V LKAS serial line, and the OBD-C connector carries CAN,
SBU and VBUS only. `SAFETY_ELM327` *closes* the harness relay rather than
opening it, so the stock camera stayed connected to the car bus throughout,
and the panda's relay does not click during the flash at all. And the key
cycle spans the whole window with neither EPS key-cycle latch set, so whatever
the noise was, it did not fault the EPS.

The board half of this is firmware `d43b12aa`, which also fixes a real RULE-2
exposure in the knock handler — it used to drop relay K2 while both LKAS
transmitters were still enabled. See the board's own CHANGELOG, and
`docs/EPS-FAULT-STATES.md` for why "the random LKAS error" is a different
fault from the two the code was hardened against.

## 2026-09-22 — `6a4f1f5`, board `577a723e` · the lane graphic, and how to tell whether the fix landed

**The dash lane graphic was not tracking sunnypilot.** Two rules were wanted:
the graphic follows lateral being *enabled*, and it goes solid only while the
car is actually steering. The board already implemented exactly that. The
signal it was given did not mean what the name said.

`carcontroller.py` was packing

```python
lat_ready = steering_available or CC.latActive
```

and `steering_available` is `cruiseState.available and vEgo > minSteerSpeed` —
cruise main on and moving faster than the minimum. That is true with **MADS
off**, so the graphic came up whenever the car was rolling with cruise main
lit, which is most of a drive. Now:

```python
lat_ready = CC_SP.mads.enabled or CC.latActive
```

`mads.enabled` is the MADS state machine being in one of its enabled states,
which is what "lateral is enabled" actually means. No firmware change was
needed for this — the board reads the bit in one place and the rule there was
already right.

What to expect:

| | graphic |
|---|---|
| MADS off, cruise main on, moving | blank |
| MADS on, not steering | dashed |
| board steering | solid |
| driver overrides, assist hands back | dashed, not blank |
| assist without override | stays solid |

**And a bit to prove it, because two drives could not.** The board's decision is
`op_lat = wants || (sp.has_req && fresh && sp.lat_ready)`, so everything past
the first term depends on `0x500 SP_HUD_STATUS` arriving at all. If it never
arrives, `op_lat` collapses to `latActive` and fixing `lat_ready` changes
nothing — and the two cases produce **identical logs**. Both attempts to tell
them apart from routes `ed`/`ee` came back inconclusive:

* `0x70B REASON` — the only 0x500-derived codes are `integrator_too_large` and
  `brake`, and neither occurred. Absence of a reason is not absence of a frame.
* `0x70B AUTHORITY` vs `0x707 AUTHORITY` — both 160, and they always will be:
  `hondacan.py` sends `SP_HUD_MAX_TORQUE = 0` and the board only folds
  `max_torque` when it is non-zero, so the two can never differ.

Board firmware `577a723e` adds **`GW_BUILD.BUILD_SP_FRESH`** (`0x70F` byte 0
bit 5): 0x500 is arriving and fresh, sampled when the beat is sent. Over a
drive, never-set means never arrived. `route_flatten.py` says so outright
rather than leaving it to be re-derived.

**This needs the board reflashed** — Settings → gateway → update firmware. The
card will read `to 577a723e`.

## 2026-09-18 — `ef4f294` · MADS follows the board's hand-back

When the gateway releases the wheel on driver torque, MADS now turns off, exactly
as if the LKAS button had been pressed. The driver re-arms it when they want it.

The board *has* to release — this EPS latches when it is overpowered while
commanding. But `latActive` stayed true, the command kept going out and the
cluster kept showing lateral engaged, so the driver was told the car was steering
when the wheel was theirs. On routes dd and de the board was released and
openpilot was still asking on **100% of frames above 110 counts** of driver
torque.

Trigger is `carStateSP.linbusGateway` reason 4 (driver override) with the grant
valid and not granted. Not a hair trigger: the board debounces first, and the
episodes are real — 28 on dd and 21 on de, median **7.1 s** and **8.7 s**, and
not one under a second on either drive. `granted` is false whenever `grantValid`
is, so an old or silent board can never fire it; `present` keeps it off every
other car. `selfdrived` gained `carStateSP`, published unconditionally at 100 Hz.

## 2026-09-17 — `56a4043`, `7da0d8c` · the latched torque sensor

**The EPS stops updating `STEER_TORQUE_SENSOR` (`0x18F`) while it is under LKAS
control.** The frame keeps arriving at 100 Hz with a rolling counter and a valid
checksum, but the torque bytes hold whatever the driver was doing when the
gateway engaged. Routes dd/de/df: frozen for up to **946 s** while the wheel
moved −13.5 to +7.4°, on **41–69% of each drive**, `canValid` 1.00 throughout.

Two consequences, both fixed:

* **`carStateSP.driverTorqueStale`** — true means nothing may infer driver intent
  from `steeringTorque` this frame. `desire_helper` honours it, because a latched
  value makes every lane change in whichever direction it points fire on the
  first frame of `preLaneChange`, and every lane change the other way impossible.
  Measured: 14 of 17 confirmations landed in a single 0.05 s sample, and all 10
  failures were the direction the latched sign opposed.
* **Driver torque from the board's EPS mirror.** `EPS_LIN_RAW` (`0x700`) is one
  CAN frame per serial frame — 100 Hz, the same rate as the message it stands in
  for. Conversion measured by least squares over the 30,482 samples where both
  signals were live: `0x18F = −64.52 × STEER_TORQUE`, R² **0.9991**, residual RMS
  134 CAN counts against a 600–1200 count threshold. Converting into the CAN
  domain rather than rescaling every threshold keeps `STEER_THRESHOLD`, torqued,
  driver monitoring and the lane-change nudge working unchanged.

## 2026-09-16 — `715ea5d` · lane-change nudge threshold 600

`STEER_THRESHOLD` for `HONDA_ACCORD_9G_AU`, matching the 11G Accord and six other
modern Hondas. On route d9 the eleven `preLaneChange` windows that armed a lane
change peaked at **1556–5839** counts in the wanted direction; of the ten that did
not, six peaked between 600 and 1225 — one of them **937 after nine seconds** of
trying at 60 km/h. The gap between 1225 and 1556 is empty, so 600 catches the
weak nudges without touching one that already worked.

Why this car needs it: below the EPS's 50 km/h floor the wheel is unassisted and
a nudge easily passes 1200, which is why lane changes worked at low speed and
failed at cruise. With 160 counts of assist in the wheel the same nudge lands
around 900.

## 2026-09-16 — `bcb9f95` · lateral stays armed at a stop

`steerAtStandstill` for HONDA_ELESYS. `controlsd` computes
`standstill = abs(vEgo) <= max(minSteerSpeed, 0.3) or CS.standstill` and gates
`latActive` on it, so `STEER_TORQUE_REQUEST` on `0x0E4` dropped at every red
light — which the board reads as "not armed" and blanks the lane graphic. Stock
keeps the dashed lanes up.

Nothing steers at a stop: the board holds its command at zero below 5 km/h and
reports STANDSTILL. This only keeps the *request* alive so the graphic can follow
it.

## 2026-09-14 — `39b8575`, `1da246a` · the trim, and the delay

**The steering trim is carried across a gateway hold instead of zeroed.**
`torqueState.i` is positive in all 14 lateral engagements on routes d3/d4,
settling +0.042 to +0.204 m/s² and never once negative — a real one-signed trim,
about ten serial counts of right-hand torque against a persistent left pull. The
two engagements that started from zero took **14.2 s and 14.1 s** to reach 63% of
it, and the board was actuating for only 48% / 65% of laterally-active time, so
the re-learn was paid over and over. From the driver's seat that is the car
drifting left at every takeover and correcting itself half a minute later.

Bounded two ways: clipped to 0.25 m/s² on the takeover frame and decayed with a
30 s time constant while held. The freeze is untouched, and the freeze is what
makes open-loop windup unreachable.

**`steerActuatorDelay` 0.15 → 0.38 s.** openpilot's own learner read 0.3844 s on
d3 and 0.3829 s on d4, both `estimated`, `calPerc` 100, 5 valid blocks. `lagd`
overrides it frame by frame on a warm device, so this is load-bearing only after
a boot and on a device with `LagdToggle` off.

## 2026-09-12 — `27048eb`, `98f6574` · serial steering round 1

`carStateSP.linbusGateway` — the board's state decoded from `GW_ACTIVE` (`0x704`)
and `GW_STEER_GRANT` (`0x70B`): engaged, dry run, valid, actuating, present, the
grant state and reason, EPS acknowledgement and error state, and
`latchedUntilKeyOff`. Plus the integrator gate that holds the lateral integrator
while the board is not actuating, so nothing is integrated against a car that is
not listening.

Also in opendbc: SP-PROTOCOL v3, the LDW bits on `0x0E4` byte 2 bits 5:4, and the
brake-release ramp that imitates the stock camera's 200 ms withdrawal.

---

## Things about this car worth not rediscovering

* **openpilot has no driver override.** `steeringPressed` freezes the integrator,
  suppresses the saturation warning and arms a lane change. It never stops
  commanding. Neither does panda's Honda safety, which only checks that `0x0E4`
  is zero when controls are not allowed — there is no `driver_torque_allowance`
  as on Toyota or Hyundai. The board is the only thing in the stack that
  disengages, which is why MADS has to be told.
* **The EPS will not acknowledge below 50.4 km/h.** Measured three ways: 30
  zero-torque probe windows, 21 release events across seven routes (all
  50.16–50.79), and 2,953 torque-backed frames below 49 km/h with zero
  acknowledgements.
* **160 serial counts is the EPS's ceiling.** Six consecutive frames above it and
  it latches for the key cycle.
* **`0x18F STEER_TORQUE_SENSOR` is not trustworthy while LKAS is active.** See
  2026-09-17 above.
