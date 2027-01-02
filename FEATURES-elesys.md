# What's new on the 2015 Accord — plain English

A guide to what changed and what you'd actually notice from the driver's seat.
No code in this one.

---

## When settings are read and saved

Short answer: **the car reads its settings once at ignition, and saves what it learns every
60 seconds while you drive.**

| | when |
|---|---|
| Reads the toggles | **once**, when the car goes onroad |
| Reads the learned values | **once**, same moment |
| Saves the learned values | **every 60 seconds** while driving |
| Re-reads anything mid-drive | **never** |

What this means in practice:

- **Flipping a toggle does nothing until you restart the car.** Turn it on, then key off and
  on again. There is no live switch.
- **What it learns IS saved during the drive**, every minute. If you key off after a 20 minute
  drive you keep what it learned. You don't lose it.
- **It never reloads mid-drive.** So if you edited a value by hand while driving, nothing
  would happen until next ignition.

Think of it as: it loads its notebook when you start the car, writes to the notebook all
drive, and only ever re-reads the notebook next time you start.

---

## The two settings

**On a comma 4** (the small screen — this is the one you have): **Settings → vehicle**. That
page is new. The comma 4 runs a different UI to the comma 3/3X, and that UI has no Cruise page
and no Vehicle page at all — which is exactly why the toggle never showed up for you no matter
what was in the Cruise panel. The page has the learning toggle, what the car has learned, and
the reset.

**On a comma 3 / 3X** (the big screen): **Settings → Vehicle**, on the Honda page, or
**Settings → Cruise** near the bottom of the list.

**In the sunnylink app**, on any device: under Vehicle → Honda Settings — both settings are
there. The app renders whatever settings list the *device* publishes, so if the Honda section
shows up in the app, that is proof the device is running this code.

### 1. "Dynamic Longitudinal Learning (Alpha)" — off by default

Turns on the self-learning: the brake correction and the hill term (it no longer learns the
throttle — see "The gas pedal" below). It also switches on the stop smoothing: the gentle brake
release, the release debounce and, since October 2026, the softer last moment of a stop. It reads as "Honda Nidec Dynamic Longitudinal Learning
(Alpha)" on the Cruise page, since that page is shared with every other car.

Remember: **flipping it does nothing until the next ignition.** Turn it on while parked, key
off, key on.

### 2. "Measured Gas Pedal Law (2013-15 Accord)" — ON by default

In sunnylink only. On: the pedal uses the throttle response measured on your car. Off: the
previous pedal law, exactly. Also read once at ignition. The comma 4 card shows which one the
car will use from the next drive (`v2 next drive` = measured, `v1 next drive` = previous).
It runs whether or not the learning toggle is on.

(The old "blend the PCM gas above 30 km/h" toggle is gone — the car's cruise computer was never
shown to respond to it.)

---

## Seeing what it has learned

On the comma 4 it is the card at the front of **Settings → vehicle**:

- **gas law** — `v2` (measured) or `v1` (previous), the law the car will use from the next
  drive, then the learned brake correction as `brake x1.00` (`x1.00` until it has learned
  anything). On another Honda the gas law does nothing, so the card shows only **brake**.
- **D / ECON / S** — minutes driven with sunnypilot's longitudinal engaged in each drive mode,
  e.g. `412 / 1.4 / 1.3 min`. This is the data a future per-mode pedal table needs. It is
  counted only while the learning toggle is on.

On the big screen it is **Settings → Vehicle → Learned Values**, and in the app the read-only
rows on the Cruise page (the mode times there are in seconds).

The six "pedal gain by speed" numbers and the "aero" number that used to be here are gone:
they could not move (see below), so they were showing nothing.

The numbers refresh about once a second on screen, and the car itself saves them roughly once
a minute while you drive, so open the page after a drive to see the day's numbers.

**RESET** (slide to confirm on the comma 4) puts the brake correction back to zero. The mode
times are kept: they are a tally of the data collected, not something learned. It asks for
confirmation first, and it is only available with the car off — the
tuner keeps it in memory while driving and would just write it back over the top a minute
later.

---

## The gas pedal: now the measured law (October 2026)

**The old problem was the opposite of what it looked like.** An earlier fit said the car needed
1.3-1.75x *more* pedal, so the pedal curve was raised and a learner was added on top. Fitting
the pedal's response properly — slope and cruise offset separately, over 51 of your drives —
says that at 20-70 km/h the raised curve gave **1.4-1.7x too much** pedal per m/s² of request.
That is the "lunge, then sag" pulling away from a roll: the car shot past what the planner
asked for in the first two seconds, then openpilot's own controller backed off.

**The new law uses the measured response.** What you'd notice: a softer, steadier pull from a
roll at 20-70 km/h — for the same 1 m/s² request at 72 km/h the pedal is about 0.47 instead of
0.74. Pulling away from a stop (below 11 km/h) is **exactly** the old law, and so is the
hand-over between gas and brake below about 60 km/h. If you don't like it, switch "Measured
Gas Pedal Law" off in sunnylink and the next drive is the old law exactly.

**The throttle learner is gone.** It could never keep what it learned (every ignition threw
the drive's progress away; in six weeks it moved by less than 1%), and it was reading
openpilot's own correction as a car problem, so it would have pushed the wrong way. The "aero"
learner went with it — it wandered all over its range from drive to drive. With the learning
toggle on, that makes light braking at highway speed very slightly gentler (about 5 counts
less brake at 90 km/h).

**Max acceleration was not raised.** The 1.6 m/s² limit only ever bit during launches that
were already overshooting, so raising it would only add lunge.

---

## It learns braking too, and can now go both ways

You'd hand-set the brake strength (the "2.6 divisor") to fix severe under-braking. That was
the right call — we checked, and your value is essentially spot on. The car delivers 2.30 to
2.64 m/s² per unit of brake command against the 2.6 you assumed.

What's new is that it can now **fine-tune that live instead of you editing it**. Importantly,
it can now go **both directions** — before, it could only ever add brake, so if your value
ended up slightly too strong there was no way back except another edit.

The two directions are deliberately not equal:

- it can add up to **60% more** brake
- it can take away at most **15%**

Because over-braking is something you feel immediately and can back out of, while
under-braking is the failure that started all this. A wrong learn should be a slightly soft
stop, never a missed one.

**It never touches the brake that holds you at a stop.** That one has no feedback to learn
from, and it's the one you tuned by hand. It's now locked to exactly what you set.

---

## Stops hold with less pressure

Your car was clamping the brakes at **253 out of 255** to hold at a red light — near maximum
pressure, for minutes at a time. It doesn't need that.

That's now set to hold at about **189** instead.

**Watch for this on the first drive.** This has never run on the road — every one of your 14
logged drives used the old value. If the car ever creeps forward at a light, especially on a
hill, the fix is to raise this back toward the middle. **Don't touch the creep table.**

---

## A softer last moment of the stop (October 2026)

At the end of an openpilot stop the brake used to reach the full standing hold (189) **before** the car had actually
stopped - on your logged stops it was already at 185 when the wheels stopped, while openpilot was asking for almost
nothing. That is the little jolt at the very end.

Now, with the learning toggle on, the brake is held lower (125, a little more on a downhill) for as long as the car is
still rolling in the stopping phase. About half a second after the wheels stop it rises to the usual hold in a quarter of
a second, so **how the car holds at a light does not change**.

It gives way early - back to the old behavior - if the car is not slowing, if the wheels start turning again, or
1.9 s after the stopping phase began. A stop that starts faster than about 4 km/h (1.2 m/s) does not get it at all:
none of your logged stops did. Your brake or gas pedal removes it at once.

Each stop writes one `hondastop` line to the log, saying what happened.

**This has not been on the road yet.** Watch the last half-second of each stop, and how close you stop to the car ahead.

**Round 8 (October 2026): the hold while rolling is now 105, not 125.** Your drives of 17-19 Oct showed the 125 hold
working as built, but the car still met the stop braking at about 0.74 m/s² (target 0.6), because 125 itself was
that much brake. 105 should take that to about 0.58 and make the last roll about 0.2 s longer (the stop 0.1-0.2 m
longer). It is still above 100, so the brake pump behaves exactly as before. **Do not expect a much smaller snap at
the very end:** in the simulation the decel at the stop falls as hoped, but the jolt as the wheels stop is only about
3% smaller. One stop in about ten - one that already rolled long and slowly at 125 - will now run out of time before
the wheels stop and fall back to the older, firmer finish, marginally harsher; the `hondastop` line then says
`rise=weak` or `rise=max_roll`. If that happens often, the fix is a longer roll timer, not a higher hold.

**Round 11 (January 2027): a switch for firm stops, off by default and never driven yet.** When a stop is already firm as the
last phase begins, the brake keeps that strength until the wheels stop. With **Softer end of firm stops (testing)** on, it comes
down to the 105 hold in about the last half second, while the wheels still turn. In simulation the car then meets the stop at about
0.7 instead of 1.1 m/s², and rolls a bit further: usually about 3 cm, at most about 40 cm. The hold at the light is the same. Gentle
stops and very hard ones (over 200) are not changed. It needs the learning toggle on, sits in sunnylink under Vehicle, and applies at
the next drive. Try it on a drive with nothing else new in the braking or the speed. The `hondastop` line then ends in `letgo=`.

---

## Lifting off the gas into a braking car (round 8, October 2026)

When you press the gas while openpilot is following, openpilot keeps planning underneath you - and if the car ahead is
slowing, that plan is already braking. When you lifted off, the brake used to come straight in at that plan, which is
the jolt you felt on 141 at 15:52 and 16:18.

Now, for 1.5 s after you lift off, the braking may build up at most 1.5 m/s³, starting from what the car was doing.
In the simulation that takes the worst jolts from about -3.1 to about -2.4 m/s³ - better, but not the -1.5 to -2.0
that was hoped for. It is skipped - full braking straight away, as before - if openpilot raises a collision warning,
sees a collision course, plans harder than -2.0 m/s² now or in the next 2.5 s, or the car ahead is braking harder than
-2.0 m/s². It only works above about 11 km/h, and only after the gas: engaging openpilot (say after you braked) brakes
as before. The cost: when you lift off behind a car that is slowing, but not that hard, braking can start up to about
0.2-0.5 s later and you end up to about 1.5 m closer to it.

The first build of this checked only openpilot's own plan, which itself takes up to about a second to reach -2.0
behind a car braking hard. In a simulation of lifting off behind a car that brakes hard just then, that first build
turned 11 of 192 near-misses into collisions; with the extra checks, none.

---

## The cruise controller no longer "winds up" at full brake (round 8)

At full brake the car gives about -2.45 m/s² on the level at the old 255-count ceiling, and about -2.95 with brake320's
320 counts (below; measured on your drives, October 2026). This section first said "about -1.8 to -2.0": that was
route 143's stop, which was on a ~5% downhill. When openpilot wanted more than full brake (the stopped car on 143), its
controller kept piling up extra brake request it could never get, which would have held the brake on longer once the
danger passed. Its limit is -3.25 since brake320 (-3.2 from round 8, -4.0 before): still full brake, just without the
pile-up. Going uphill the limit moves down with the slope (to -4.0 from about 8%), because the hill compensation adds
back what the slope does: the first build of this lost about a fifth of full brake on a 10% climb, and more on steeper
ones. Nothing else changes, and on your four full-log drives only those 2.7 s on 143 were affected.

---

## It can brake harder when it has to: 320 counts (brake320, push13, October 2026)

openpilot's brake request used to stop at 255 counts - about -2.45 m/s² on the level. The car's own radar asks for up to
320 when it brakes for you, so the brakes take it: openpilot may now ask for up to 320, about -2.95 m/s² - roughly 20%
more braking, 7-22 m shorter stops from 60-100 km/h. **Only when it is needed:** an ordinary stop, and every brake up
to about -2.45 m/s², is exactly what it was; only a request harder than that earns counts above 255, and only while
openpilot is braking (not while it holds you at a stop). The panda's safety check was changed to allow it on this car
only, so the comma flashes its panda once on the first start after the update. **If the VSA shows any fault** (the
32-11 valve, or any brake or ABS warning), it goes back to 255 for the rest of the drive. When the car's own radar
warns of a collision while openpilot is braking above 255, openpilot's brake message carries the radar's warning and
chime, so you still get them. In your logs a request that hard comes about 7 times an engaged hour, a second or two
each (hard slow-downs, often downhill), and there it now brakes a little harder; the one moment where it would have
changed the outcome is route 143, the stopped car at night.

---

## A stopped car far ahead that the camera thinks is moving (round 8)

On 143 at 00:46 the radar saw the stopped car 80-90 m ahead, but the camera thought it was doing 10-16 m/s, and
openpilot's standard rule believed the camera. Now, only when openpilot has nothing but the camera's car to go on,
and the radar has a **stopped** object right where the camera's car is (within 20% of its distance and 1 m of its
position), with the camera confident, at least 50 m ahead, for 0.3 s in a row, openpilot uses the radar's stopped
object instead. On 143 that would have started the firm braking about half a second earlier.

It was tested against the 14 drives full of roadside clutter that the radar fix was tuned on, your four newest with
full logs, and 51 more drives: no new phantom brake anywhere. It now also stands back whenever the radar sees a
**moving** car near where the camera puts its car (twice in those drives a roadside return came close to counting as a
stopped car while you were following a moving one). It is off in stock ACC mode. **13e and 13f could not be tested**
(only their small logs are on disk, without radar data), so treat this one as conditional until they are. **It does
not make the car stop for that kind of hazard on its own** - full brake is still only about a quarter of a g (about
0.3 g with brake320's 320 counts) - it just starts sooner. Keep covering the brake at night.

---

## Steering learner: it can no longer learn itself so low (round 8)

The steering learner's number had sunk to its floor (0.875), mostly because a hand resting on the wheel in town makes
the car look like it needs less steering. That made the steering push too strong on the motorway. Its floor is now
1.10 (the top, 1.625, and the starting point, 1.25, are unchanged). Nothing resets: it slides up by itself over about
20 minutes of driving. In town it will now sit on the new floor; on the motorway it can still go higher. Expect the
wheel to feel a little calmer on straights and slightly slower to turn in on slow bends with a hand on.

The learner also now logs (logging only, nothing applied) how the car steers with your hands off versus resting on the
wheel, in three speed bands, so the next change can be based on that.

---

## The brake pump is quieter

You said the stock behaviour sounds like a machine gun, your fix cured that but replaced it
with a constant whine.

I found the cause, and it wasn't what I first guessed. During gentle braking the brake command
drifts upward slowly, and the old logic treated every tiny rise as "keep the pump running" —
so it stayed on more or less continuously. **Nearly half of all pump running was happening
during light braking.**

Now it needs a *bigger* rise to keep running when you're braking gently, and the same small
rise as before when you're braking hard:

- gentle braking: **23% less pump running**
- firm braking: **completely unchanged**

**One thing here was a genuine mistake, now fixed.** The version you'd been running also
deleted the rule that keeps the pump on continuously during hard braking and during a firm
stop. That quietly undid your own earlier fix for exactly that problem. Measured on your real
drives, at the hardest braking the pump went from running **100% of the time to 32%**, and the
longest it ever sat off during hard braking went from **0.16 seconds to 5.5 seconds**. That's
the same signature you'd already chased once: the brakes fading at the end of a hard stop.

That rule is back. The two things turn out to be independent — one is about hard braking, the
other about gentle braking — so you get both: full pressure when you need it, and still about
a third less pump running overall than before.

I also checked and rejected the obvious alternative of just running the pump less often on a
timer. It saves almost nothing and nearly doubles the longest gap with no pump at road speed.
That's now written into the code as a "don't do this".

**Is it overused now? No** (measured October 2026 on 57 drives): the pump runs 28% of the time
the brake is being asked for. The car's own cruise control ran it 53%.

---

## It knows what gear you're in now (it didn't before)

**Your car has been telling openpilot it was in Drive while parked.** The gear signal was on
the wire the whole time, just never read — openpilot was guessing "Drive unless the reverse
lights are on".

Now Park, Reverse, Neutral, Drive and Sport all read correctly.

**Two things change because of this:**

1. openpilot will now properly refuse to engage in Park or Neutral. It should have been doing
   this all along.
2. In Sport, the always-on driver monitoring switches off. That's normal Honda behaviour and
   the same on every other Honda that reports Sport.

**Why Sport was tricky.** The gear signal uses one value, 0, for *both* Sport *and* the moment
the lever is between positions. So it waits **1 second** — a real Sport selection lasts, a
lever passing through doesn't. The longest in-between moment ever seen in your logs was half a
second, so a full second is comfortable. Since then you've driven in S, and a second signal
turns out to say "Sport" outright (`GEAR = 26`, every time), so in practice it switches
instantly; the 1 second wait is the backup.

---

## It knows about ECON now

You found the bit, and it checks out against your logs perfectly.

**Why this matters:** ECON changes how the throttle responds — your logs show it delivering
about 0.4 m/s² less for the same pedal — and Sport holds lower gears. If the car learned in
ECON or Sport and in normal mode and mixed them together, it would end up with an average
that's wrong in all of them. So the brake learning **pauses whenever ECON is on or the lever
is in S**, and pauses again for a moment whenever you switch.

The pedal now knows which mode it is in (S, else ECON, else D) and has a separate multiplier
for each — all set to "no change" for now, because there are only about 1.5 minutes of engaged
driving in ECON and in S in a month of logs, far too little to set them from. The car now
counts that time for you (the `D / ECON / S` minutes on the comma 4 card). **To make per-mode
tuning possible, drive at least 15 minutes engaged in ECON and 15 in S**, with some gentle
accelerations at 40-80 km/h, and with the learning toggle on (the minutes are only counted
then). A change of mode fades the pedal over 2 seconds rather than
stepping it.

The reason ECON looked "dead" in the old logs is simply that you never turned it on during
those 7 hours. The bit was there, just always zero.

---

## Better detection of the car's own emergency braking

Three new signals from your bit-level work: the bit that actually fires when your car's
collision system requests braking, one for when it's actively braking, and one for when it's
switched off.

openpilot now watches the "actively braking" one as well as what it already watched. This is
so it knows to get out of the way when the factory system takes over.

**I made this deliberately over-sensitive rather than under.** A false alarm just means
openpilot backs off for a moment. A miss means openpilot fights the car's emergency braking.
Easy choice.

**None of this changes anything openpilot sends** — it's all listening, not talking.

---

## Less rolling at red lights

If the car was stopped and something briefly made openpilot think it was time to go — a car
ahead creeping, a momentary glitch — it would let go of the brakes and the car would roll
forward before catching itself.

Now it waits **0.4 seconds** before releasing, so a brief glitch gets ignored but a real
launch isn't delayed.

**Pressing the accelerator always overrides this instantly.** And it only applies with the
main toggle on.

---

## Metric/imperial on the brake message

Small one. The brake message carries a flag saying whether your dash is in km/h or mph. It's
now taken straight from the cluster rather than being worked out awkwardly. Your own DBC named
this bit the same thing, which confirms it.

---

## When a tuner or scan tool is plugged in (October 2026)

If KTuner, or any scan tool, is talking to the car while you are parked, openpilot steps aside: you see a quiet
"Diagnostic Tool Connected - openpilot paused, car is stock". The comma sends nothing, the radar stays wired straight to
the car, and ACC, CMBS and AEB are the car's own. The tool can log as long as it likes. About 10 seconds after it goes
quiet, with the car in P, openpilot is back as after a normal start (30 s, then 60 s, if the tool keeps coming back
within a couple of minutes). It never switches back while you are driving.

If the car's bus ever goes bus-off (the comma's connection to the car stops working), the car is put back to stock at
once and openpilot stays off until you turn the car off and on: one chime and "Car Bus Error - car is stock, openpilot
off until restart" (or "TAKE CONTROL IMMEDIATELY" if something was engaged, lane keeping paused on the brake while
moving included). If the gateway board had already taken
over the steering, steering stays manual until key-off; ACC, CMBS and AEB still work.

---

## The planner: three changes from comma (October 2026)

Three of comma's planner changes, taken ahead of the next upstream sync. They are on for every car, with no toggle.
(December 2026: that sync is openpilot 1.0. What it changes for you is in `docs/fork/UPSTREAM-2026-12.md`.)

**Lowering the set speed while openpilot is already braking now acts at once.** openpilot weighs three accelerations:
one for the car ahead, one for the set speed and, in experimental mode, the model's. It drives on the lowest. The
set-speed one may only change slowly, and while something else was in charge it crept up as high as +2.0 m/s². So when
you lowered the set speed, it had to come all the way back down before anything happened. On your drives that wait was
1.2 s typically, and over 2 s on one frame in seven. Route 15d at t=189 (80 → 60 at 67 km/h) would have started braking
about 28 m sooner, and the curve slow-down on 161 at t=604 would have come 1.3 s earlier. Now it starts from what the
car is already doing (comma #39127; sunnypilot doesn't have this one yet).

**A slowdown only the set speed asks for is gentler: at most -0.5 m/s², down from -1.2.** That covers lifting off the gas
above the set speed, the curve and bend slow-downs, the slow-down when openpilot is about to disengage, and speed-limit
and set-speed drops: about 1.3% of your engaged time. Braking for a car ahead, the model's own braking for stops and
turns, collision warnings, CMBS and AEB are all unchanged. The cost: an 80 → 60 speed-limit drop now takes about 11 s and
215 m instead of 5.7 s and 112 m, so for speed cameras and school zones, lower the set speed a little earlier yourself.
If bend ease is live, it now gets 0.5 m/s² instead of its 0.6. Map-based curve slowing (off on your car) still plans for
the old -1.2 and would now reach mapped curves too fast, so leave it off. (Comma #39060; upstream sunnypilot already has
it.)

**The gas boost (experimental mode only). Gone since the December 2026 update: comma removed it.** What it did: when the model is what holds the car back (it asks for noticeably less than
both the car ahead and the set speed allow) and you press the gas, openpilot learns you wanted more. Each press adds up to
0.05 m/s² to the model's acceleration, built over about 2 s of pressing, up to 0.2 in all. It lasts until openpilot
disengages, then starts again from nothing. It does nothing below 16 km/h and is at full strength from 32 km/h. It fades
out as the model brakes from -0.5 to -1.0, and it can never take the car past what the car ahead or the set speed allow.
Replaying 13 of your drives: 44% of your presses counted, the boost was there 51% of the engaged time, and where it was
it added about 0.075 m/s² on average. Chill mode is unchanged. The logs show it as `longitudinalPlan.accelBoost`.
(Comma #39015; upstream sunnypilot has it.)

These were tested by computer only (the planner run frame by frame, and every way of getting the port wrong checked
to fail a test), not yet on the car.

---

## Warnings when the brake light board stops working (October 2026)

Your car doesn't light its brake lamps when openpilot brakes; the brake light board does that. If the board fails, the
pedal still lights the lamps as stock, but openpilot's own braking would be dark to the cars behind - and until now
nothing told you. Now a warning (one short chime, then a small silent reminder every 5 minutes) says so:

- **"Brake Light Board Offline"** - the board has gone quiet for 2 s (or hasn't been heard 10 s into a drive).
- **"Brake Light Board Fault" - turn the car off and on to clear it** - the board has shut itself off until restart.
- **"Brake Lights Not Lighting"** - openpilot is braking and the board isn't lighting the lamps, or the lamps or their
  relay read dead (a fuse, the relay or its coil), or the board can't hear openpilot. A fault like that is one warning
  for the drive, not one per brake.
- **"Brake Lights Stuck On"** - the lamps have been lit for 5 s while moving with nobody braking (not counting the
  handbrake or the car's own emergency braking).

They are warnings only: they never stop openpilot engaging, never drop the cruise and never touch the brakes, and
they never cover "Take Control" or the driver-attention warnings. Your four drives with the board would have raised
none of them; with a fault faked into the same drives, each raised the right one, once. Not yet tested on the car.
If you take the board out for good, the "Offline" warning stops two weeks after it was last heard.

---

## Steering takes over straight away (November 2026)

You no longer have to let go of the wheel for openpilot to take the steering. The steering board used to treat an
ordinary turn below 51 km/h as you taking the wheel back, and then waited for your hands to come off before it would
start - up to 16 s on your drives, and sometimes not at all. Now it starts as soon as openpilot asks, hands on or off,
and gives full assist in about half a second instead of two. Once it is steering, pushing the wheel hands it back to
you exactly as before. Needs the steering board updated (Settings > gateway).

The brake light board also sends about half as much on the car's bus now - the leftover test data is gone, the lamps
work the same. It needs its own update from Settings > gateway, its first over the car's wiring.

---

## The small screen while driving (December 2026)

What the comma 4 shows on the road since openpilot 1.0, and what is ours:

- **The black panel on the left** has the driver's face at the top and the steering wheel at the bottom, as in stock openpilot.
  The car and the distance bars that openpilot draws between them are **hidden**, because your dash shows the same thing more
  clearly. **Settings → driving → car and distance bars** brings them back, also while driving.
- **A white bar across your lane is where the driving model would stop.** That is openpilot's own drawing. **It is bright only
  while openpilot is braking for that stop.** Bright means that it is braking for it now, not that it will manage the whole
  stop: be ready to brake. A faint bar means that openpilot is not braking for it: only lane centering is on, you press the
  gas, openpilot is off, or something else decides your speed. Then the stop is yours. It first appears when the stop is 8 to
  50 m ahead, and not when a car ahead is what you are stopping for. There is no distance number and no stopwatch any more.
- **The middle of the black panel is for a new speed limit and for curves.** It is empty most of the time. See the next list.
- **Top right is the confidence ball**, as in stock openpilot.
- **An orange steering wheel means take control.** At a standstill it is the only thing you see, so the road stays clear. If
  the turn is too tight for the steering, a small orange banner says so as well.

A new speed limit, in the order you see it. Example: you are set to 80 and a 60 zone is coming.

1. **60, a small arrow with the distance, and a red line that runs out.** Nothing to do. For a higher limit the arrow points
   up and the line is white.
2. **The last 50 m: 60 in a white box, 'press' and a green - key, and 'still 80' above it.** You may press now, or wait.
   80 is what you are really set to.
3. **You pressed early:** 60 flashes, here and on your dash, with a green tick and 'at sign'. It is booked, not set. At the
   sign it becomes 60.
4. **You did not press, and the 60 zone has begun:** the box is there and 60 flashes, here and on your dash, for 6 seconds at
   most. One press of - takes it.
5. **The panel is empty again.** If you pressed, MAX shows 60 for a moment. If you did not, nothing was changed.

If the last 50 m say 'now' and there is no box, there is nothing to press: you are set to that limit already, the car goes up
to it by itself, or cruise is off.

**A steady number on the dash is the speed you are set to. A flashing one is not set yet.** Sometimes the comma asks and nothing
flashes, so that the dash keeps showing your real set speed: at the first limit after you switch cruise on, when you are more
than 25 km/h above the new limit, and when you cancelled this same limit in the last 15 seconds. If you never want the dash to
ask: **Flash the Dash for a New Limit** off, in the sunnylink app with the speed limit settings. Then only an early press flashes.

**A curve** is an arrow left or right with the speed openpilot is slowing
to. A question about a limit comes before a curve; a limit still on its way waits for it. Nothing of this covers the road.

The curve, the small take-control warnings, the coming speed limit and the car and distance bars each have their own switch in
the sunnylink app, under Visuals → HUD. These switches work straight away; they do not wait for the next ignition.

---

## Keeping the set speed on an open road (January 2027)

openpilot 1.0 lets the speed decay: set to 110, the car was down at 101 after a minute and a half on an empty motorway. Now
openpilot gives more gas when the car is under the set speed, so it stays at the speed you set. It starts at 38 km/h and works in
full from 45. At 60 the car will still ease off now and then: the driving model does that where no stop follows, and the start of a
real red-light stop looks the same, so this leaves both alone.

Raise the set speed and the car drives up to it, but not while a car is less than 5 seconds ahead. Behind a car it closes up to
about 2 seconds, or 3 seconds at 50 km/h and under.

**The price:** braking begins at the same place as before, but the car can arrive at a light faster, at worst by about 10 km/h,
because it held your speed until then. So the same stop can be firmer. After a big raise it also comes up to slower cars faster. Be
ready to brake, and lower the set speed when you leave the road.

**hold set speed** on the comma 4 (Settings → driving) or **Hold the Set Speed** in the sunnylink app (Vehicle → Honda) turns it
off, also while driving.

---

## The honest summary

**Nothing here has been tested on a car.** Every number in this document comes from one of:
computer tests, replays of your recorded drives, or driving a simulated car offline. Not one
of these changes has moved a real vehicle.

The self-learning in particular has never run on the road in any form.

**Suggested first drive: leave both toggles off.** You still get the stronger throttle, the
lighter stop-hold, the quieter pump and the correct gear reading. Those four are enough to
judge on their own, and each shows up differently so you can tell them apart:

- pulls harder from about 20 km/h up → the throttle curve
- stops hold with less pressure → watch for any creep, especially on a hill
- less pump whine when braking gently → unchanged when braking hard
- shows Park when parked → it used to say Drive

**Then turn on the learning as a separate drive**, so if something feels off you know which
change caused it.

(Since then: the PCM blend toggle was removed, and the raised throttle curve was replaced by
the measured gas law — see "The gas pedal" above.)
