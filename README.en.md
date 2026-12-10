<h1 align="center">Filament Tracker</h1>

<p align="center">
  <b>Filament tracking for 3D printing that lives on your own server.</b>
</p>

<p align="center">
  <a href="https://github.com/dobriys/filament_tracker/releases"><img alt="Release" src="https://img.shields.io/github/v/release/dobriys/filament_tracker?style=flat-square&color=00615c&labelColor=1b1a17"></a>
  <a href="LICENSE"><img alt="License" src="https://img.shields.io/github/license/dobriys/filament_tracker?style=flat-square&color=00615c&labelColor=1b1a17"></a>
  <a href="https://demo.fmtracker.ru"><img alt="Demo" src="https://img.shields.io/badge/demo-fmtracker.ru-00615c?style=flat-square&labelColor=1b1a17"></a>
</p>

<p align="center">
  <a href="README.md">Русский</a> · <b>English</b>
</p>

---

How much is left on that spool? Will it last through the night? Where did all the
blue PETG go?

Filament Tracker answers those questions for you. It keeps your spool inventory,
tallies usage from your printer, and warns you when something is running low — before
you find out halfway through an overnight print.

Everything runs on your own hardware: home server, NAS, mini PC. Your data stays put.

**[Open the live demo →](https://demo.fmtracker.ru)** — the real interface on sample
data, no install needed. It runs entirely in the browser, edits are stored locally,
and "Reset demo" puts everything back.

![Filament Tracker dashboard](docs/screenshots/en/hero.png)

---

## Contents

- [What it does](#what-it-does)
- [A look around](#a-look-around)
- [Install](#install)
- [Updating](#updating)
- [First steps](#first-steps)
- [Telegram notifications](#telegram-notifications)
- [Home Assistant sensors](#home-assistant-sensors)
- [Backups](#backups)
- [When something breaks](#when-something-breaks)
- [FAQ](#faq)
- [Support the project](#support-the-project)

---

## What it does

### Inventory

- **Spool inventory** — material, color, remaining grams, storage location, photo.
  In the list, each spool shows a swatch of its real color and a remaining bar in the
  same color, so you spot the one you want without reading a single name.
- **Accurate remaining amount** — deduction by weight, manual corrections, full
  movement history. The "running low" threshold is measured against the spool's own
  size, so one setting fits both kilogram rolls and samples. Status keeps itself up
  to date: a spool is "new" until something is deducted from it, then "in use",
  "almost empty" and "empty".
- **Filament profiles** — brand and material templates with every temperature, so you
  don't fill in the same card twice.
- **Storage locations and printer slots** — see what's on the shelf and what's loaded.
  A slot takes its spool from a searchable list with color, material and what's left.
- **Labels and QR codes** — stickers with a live preview, printed one at a time or as
  an A4 sheet. Scanning the QR opens the spool on your phone.

### Printer

- **Moonraker and Rinkhals** — live print status on the dashboard: progress, layer,
  temperatures, time remaining and the model preview your slicer left in the gcode.
- **Print control** — pause, resume and stop right from the printer card. When the
  firmware latches a state with no job behind it, a reset shows up next to them.
- **Direct feed and multi-material** — the app sees whether filament comes from the hub
  or the external holder, and asks you to confirm spools when the feed changes.
- **Printer catalog** — 50+ Klipper/Moonraker models (Anycubic, Creality, Sovol, QIDI,
  FLSUN, ELEGOO, Prusa and more). Connection type, slot count and capabilities fill
  themselves in.
- **Print thumbnails** — the history shows what each print actually was: the
  picture comes from the gcode or straight from the printer.
- **One-click deduction** — per-extruder usage already comes from the printer; you
  just confirm which spools it came off.
- **Automatic deduction** — background polling brings finished prints in on their own,
  and when every tool matches a slot, the material is deducted without you.
- **Deduct from gcode** — no printer connected? Upload the file and the app works out
  usage per tool.

### Around the printer

- **Telegram notifications** — print finished, error, paused, drying, spool running
  low. Every event is toggled separately, and print events can carry a frame from
  the printer's camera.
- **Home Assistant sensors** — temperature and humidity from your dryer and shelves,
  shown where they matter. Above the threshold, they light up and message you.
- **Never miss a release** — when a new version lands on GitHub, the app shows a
  pop-up with a "What's new" link and sends a Telegram message with the update
  command. Works however you installed it.
- **Drying control** — on compatible hubs such as the Anycubic ACE, drying starts
  right from the app, with per-material presets.
- **Chamber light** — if the printer exposes its lamp as a power device, you switch it
  on and off from the card.

### Money

- **Print cost calculator** — the full cost of a product: filament, electricity,
  printer wear, your time, components and packaging. Plus the price that leaves
  the margin you want.
- **Rates live on the printer** — power draw, price, service life and utilisation are
  set on the printer's own card, which also shows what an hour of printing costs.
  There is no separate settings screen: the numbers sit with what they describe.
- **Estimate from a finished print** — grams and time are filled in from history,
  and the filament price is derived from what was actually written off the spools.
- **Your own currency** — roubles, dollars, euros and five more. Field labels and
  amounts follow your choice, and a saved estimate keeps the currency it was priced in.

### Your data

- **Spoolman import** — pull your inventory over the network from
  [Spoolman](https://github.com/Donkie/Spoolman) in one click.
- **Backups** — export and restore as a single JSON file: inventory, history, settings
  with integration keys, even the theme you picked.
- **Your own server** — login-based access, printer keys stored encrypted, your data
  never leaves the machine.
- **Two languages** — English and Russian, switched on the fly.
- **Works on your phone too** — light and dark themes; a sidebar on the desktop and a
  bottom bar on the phone.

---

## A look around

### Dashboard

Inventory at a glance: how many spools, what's running low, total remaining and how
many print hours that buys. Below it, a card per printer: the model being printed,
progress, pause and stop buttons, and **Deduct**, which wakes up when the print is
done. Then sensor readings, usage by month, the split by material, and a feed of
recent events.

![Dashboard](docs/screenshots/en/dashboard.png)

### Spools

The main inventory list. Each row shows a swatch of the filament's real color and a
remaining bar in that same color, while the status tells you where the spool stands:
new, in use, almost empty or empty. Filter by material, location and status, or switch
to a grid of cards. From here you can add, edit, duplicate in another color, weigh,
or print a label.

![Spools](docs/screenshots/en/spools.png)

The spool page opens with the thing you came for: how much is left. The ring shows
the remaining amount in the filament's own color, next to its length and how many
prints it's good for; you can weigh the spool or set the remainder right there. The
rest sits in tabs: Overview has the print profile, placement, drying and the QR code
for the label, followed by specifications, history and notes.

![Spool detail](docs/screenshots/en/spool-detail.png)

### Printers

Pick a model from the catalog when adding a printer and the rest fills itself in. Any
Klipper/Moonraker printer works, Anycubic on Rinkhals included: you only see what the
printer actually has.

The **Moonraker** button opens the printer panel. It reconciles what sits in the
slots against what's assigned in the app — and lets you assign or remove a spool right
there: click a slot tile, no need to visit Spools. Below that are telemetry and
lifetime stats, and the neighbouring tabs hold drying, the camera and finished jobs,
deducted with the button next to them. Deducted jobs are marked and won't be counted
twice. There's no limit on how many printers you add.

![Printers and Moonraker](docs/screenshots/en/printers.png)

### History

Every print: when, what it was, how much filament it took and what it cost. Each one
has a thumbnail of the model: the slicer embeds it in the gcode, and for prints from
the printer the app grabs the picture right away, before the temporary file is gone.
Prints that aren't deducted yet (drafts) are deducted right here, from the button in
the row — even when the job has long scrolled out of the printer's own history. Click
a row for the details: which spools it came off and how much.

![History](docs/screenshots/en/print-jobs.png)

### Filament profiles

Brand and material templates: temperatures, speeds, flow, drying parameters. The
[SpoolmanDB](https://github.com/Donkie/SpoolmanDB) catalog is bundled and works
offline, so a new spool takes a couple of clicks.

![Filament profiles](docs/screenshots/en/profiles.png)

### Storage locations

Shelves, boxes, dryers — as a tree, with nested places and editing right in the row.
If a Home Assistant sensor is bound to a location, its temperature and humidity show
there too.

![Storage locations](docs/screenshots/en/locations.png)

### Gcode upload

No printer connected — no problem. Upload a gcode file, the app breaks usage down per
tool, and you match each one to a spool.

![Gcode upload](docs/screenshots/en/gcode.png)

### Cost calculator

What it really costs to print a thing, and what to charge for it. The cost is broken
down into materials, your labour, printer wear and packaging; a saved estimate freezes
its rates, so a price you already quoted never changes behind your back. Grams and time
can be pulled from a finished print, and the filament price is then derived from the
spools actually written off. Fields that need explaining carry a question mark.

![Print cost calculator](docs/screenshots/en/cost.png)

What an hour of printing costs is set on the printer itself (the Cost button in the
printer list): price, upgrades,
maintenance, service life, utilisation, power draw and the electricity tariff. An empty
field means the default, shown as the placeholder.

![Printer rates](docs/screenshots/en/printer-cost.png)

### Settings

Three tabs — Automation, Connections and Data. Every setting is a row: what it is
and why on the left, the switch or fields on the right, and its status under the
title — whether auto-import is on, whether Telegram is set up, how many sensors you
have. Everything saves as you go, so there's no Save button to hunt for at the bottom.

![Settings](docs/screenshots/en/settings.png)

---

## Install

All you need is Docker with Docker Compose — a Linux server, NAS, mini PC, anything.

```bash
git clone https://github.com/dobriys/filament_tracker.git
cd filament_tracker
./setup.sh
```

The script writes `.env`, generates secret keys, brings the containers up and prints
the address. Open **http://‹server-address›:5173** and create the administrator
account — the app offers this on first login.

Handy afterwards:

```bash
docker compose logs -f          # follow the logs
docker compose restart backend  # restart the service
docker compose down             # stop
git pull && ./setup.sh          # update to a new version
```

<details>
<summary><b>Install via Portainer</b></summary>

<br>

Paste the compose file and hit Deploy.

1. **Stacks → Add stack → Web editor**, give it a name such as `filament-tracker`.
2. Paste the contents of [`docker-compose.yml`](docker-compose.yml).
3. Expand **Environment variables** and set `POSTGRES_PASSWORD` to your own database
   password. `SECRET_KEY` and `ENCRYPTION_KEY` are optional: leave them out and the
   app generates them on first start and stores them in the database. Set them by
   hand only if you want the keys kept outside the database.
4. **Deploy the stack**, then open `http://‹server-address›:5173`.

To update: **Stacks → your stack → Pull and redeploy**.

</details>

<details>
<summary><b>Install by hand, without the script</b></summary>

<br>

```bash
git clone https://github.com/dobriys/filament_tracker.git
cd filament_tracker
cp .env.example .env

# generate the keys and put them in .env
echo "SECRET_KEY=$(openssl rand -base64 48 | tr '+/' '-_' | tr -d '=')"
echo "ENCRYPTION_KEY=$(openssl rand -base64 32 | tr '+/' '-_')"

# edit .env, then:
docker compose up -d
```

</details>

---

## Updating

Every six hours the app compares its version with the latest release on GitHub.
When a new version is out:

- a "A new version is available" pop-up shows once, with a "What's new" link;
- the **Settings** footer keeps a note next to your version number;
- if [Telegram](#telegram-notifications) is set up, you get a message with the update
  commands — the "New version released" event, on by default.

This works however you installed the app. Update the same way you installed:

| Installed with | Update with |
| --- | --- |
| `setup.sh` script | `git pull && ./setup.sh` |
| Plain `docker compose` | `docker compose pull && docker compose up -d` |
| Portainer | **Stacks → your stack → Pull and redeploy** |
| From source, `build.sh` | `git pull && ./build.sh && docker compose up -d` |

The `latest` image is always the latest released version. To pin one, set
`FT_VERSION=1.27.0` in `.env` or in the Portainer stack variables.
`FT_VERSION=edge` gets fresh changes that haven't been released yet.

The check only asks GitHub for the latest release number; none of your data is sent.
If GitHub can't be reached, the app works as usual and tries again in an hour.

---

## First steps

1. Create the administrator account on first login.
2. Add your **storage locations** — shelves, boxes, dryers.
3. Add **spools**, either by hand or from a catalog profile so the specs fill
   themselves in.
4. Connect a **printer** by its Moonraker address under "Printers".
5. Print **labels** with QR codes and stick them on your spools.
6. Print away — then deduct from the dashboard in one click, or turn on automatic
   deduction.

---

## Telegram notifications

Create a bot with [@BotFather](https://t.me/BotFather), paste the token into settings,
send your bot a `/start` and press **Detect chat id** — the field fills itself. Then
send a test message and pick what you want:

| Event | Default |
| --- | --- |
| Print finished | On |
| Print error, with the firmware's own message | On |
| Print paused | On |
| Print started | Off |
| Print cancelled | Off |
| Drying started | Off |
| Drying finished | On |
| Printer offline or back online | Off |
| Automatic deduction failed | On |
| Spool running low, threshold configurable | On |
| Humidity above the threshold | On |
| New version released, with update commands | On |

Next to the event list you pick a **time zone**. Only messages need it: the browser
converts times to the device's zone on its own, while notification text is composed
by the server, which would otherwise use the container's zone — usually UTC. If the
“finished at” time in a message is hours behind yours, set the zone (your device's
zone is already offered in the list).

A background poller watches the printer, so messages arrive even with the app closed.
The token is stored encrypted and never handed back out. While the master switch is
off, printers aren't polled for notifications at all.

### Camera snapshot

Print events can carry a frame from the printer's camera: the picture first, the
notification text below it. A separate switch, **Attach a frame from the printer's
camera**, turns it on, and the checkboxes next to it pick the events — started,
finished, error, cancelled, paused.

The app works out the snapshot address on its own: it asks Moonraker for its camera
list (`/server/webcams/list`) and, if that comes back empty, tries the usual
`/webcam/?action=snapshot` — both on Moonraker's port and on port 80, where nginx
normally serves the camera. The address that works is remembered, so the search
doesn't repeat every time. Your own address goes into "Printers" → **Moonraker** →
**Printer camera**, where **Save and check** shows you what the camera sees. An
`?action=stream` URL works too — the first frame is taken from it.

If the camera doesn't answer, the notification still arrives, just without the
picture.

---

## Home Assistant sensors

If you run Home Assistant, the app shows your sensors where they're useful: on the
dashboard, under the printer card, and in the storage list. Enter your HA address
(for example `http://homeassistant.local:8123`) and a long-lived access token
(HA profile → "Long-lived access tokens"), then press **Load sensor list** — the
entity fields start suggesting matches. The sensor's origin doesn't matter:
zigbee2mqtt, ESPHome, Bluetooth — the app reads the ready state from HA.

Each sensor binds to a printer, to a storage location, or shows as its own card on
the dashboard. Humidity above the threshold is highlighted and, if the notification is
on, sent to Telegram.

**The threshold is set per sensor**, with the global one from settings acting as the
default. A single number for everything doesn't work: inside a hot dryer, the heat
itself pushes relative humidity down — 28 % at 46 °C holds more moisture in absolute
terms than 50 % at 22 °C. And nylon or PVA needs a far tighter limit than PLA. Rough
guide:

| Material | Threshold |
| --- | --- |
| PLA | 45–50 % |
| PETG | 40–45 % |
| ABS, ASA | 35–40 % |
| TPU | 30 % |
| PC | 25–30 % |
| PA, nylon | 20 % |
| PVA, BVOH | 15 % |

Keep consumer sensor accuracy in mind — usually ±3–5 % RH, so very tight thresholds
don't mean much.

---

## Backups

**Settings → Backup**: a full JSON export and restore from file. Worth doing before
big changes and upgrades.

---

## When something breaks

Attach the diagnostic log to your
[GitHub issue](https://github.com/dobriys/filament_tracker/issues) — with it the
problem is visible and far easier to fix:

1. **Settings → Diagnostic log** → turn on "Record actions and errors".
2. Reproduce whatever goes wrong.
3. Press **Download (.txt)** and attach the file to the issue. Describe what you did
   and what you expected.
4. Afterwards you can switch recording off and clear the log.

Secrets — passwords and keys — are stripped from the log automatically, but it's still
worth a look before you post it.

---

## FAQ

**Do I need a printer with Moonraker?**
No. Without one, keep inventory by hand and deduct usage by uploading gcode. With
Moonraker (including Rinkhals on Anycubic) deduction becomes near-automatic.

**Which printers are supported?**
Any printer with Moonraker. The catalog has 50+ models — Anycubic, Creality, Sovol,
QIDI, FLSUN, ELEGOO, Kingroon, Artillery, BIQU, Prusa and others. If yours isn't
listed, pick "Klipper / Moonraker" and capabilities are detected automatically.
Bambu Lab is not supported yet.

**Why don't I see the remaining time at the start of a print?**
The estimate appears once the print is past ~2 % progress. It's computed from elapsed
time and progress, and near-zero progress makes it unreliable — you'd get "hundreds of
hours". As soon as progress crosses the threshold, the estimate shows up on its own.

**I already track things in Spoolman. Do I re-enter everything?**
No. Under **Settings → Spoolman import** enter the address and your spools come across
on their own. Re-importing skips the ones already added.

**Does my data go to the cloud?**
No. Everything runs on your server and lives in your database. The app only reaches
out to services you connect yourself (printer, Telegram, Home Assistant) and to
GitHub, to learn the latest version number.

**I forgot the admin password.**
Reset the password hash directly in the database, or clear the `users` table if you
don't mind losing data — on the next login the app will offer to create an
administrator again.

---

## Support the project

The project is free and open source. If it's been useful, you can support development
on [Boosty](https://boosty.to/fmtracker/donate).

---

## Credits

The filament catalog used for spool autofill is a snapshot of
[SpoolmanDB](https://github.com/Donkie/SpoolmanDB), MIT licensed. Full license text
and attribution are in [NOTICE.md](NOTICE.md).

---

<p align="center">
  <sub>Self-hosted · your data stays with you · interface in English and Russian</sub>
</p>
