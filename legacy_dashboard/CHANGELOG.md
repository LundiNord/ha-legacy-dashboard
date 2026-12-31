# Changelog

## 0.1.0

- First version: renders Lovelace dashboards (sections, masonry and panel
  views) as plain HTML for old browsers, with live refresh over
  Server-Sent Events and polling as a fallback.

## 0.1.1

- Read the Supervisor token from s6-overlay's container environment, so the
  app can log in to Home Assistant.
- Use Home Assistant's own time zone.

## 0.1.2

- Tile `color` (HA colour names, hex or rgb): tints the icon, border and
  background while the entity is active, like HA does for the icon.

## 0.1.3

- Light tiles work like in HA: the icon toggles, the rest opens a light panel
  with power, brightness steps, white temperature presets and colour swatches
  (the light's favourite colours when it has them).
- Buttons wrap a styled span, because old WebKit can't lay out a `<button>` as
  a flex box; long states no longer overflow tiles.
- `<ha-alert>` in markdown cards is styled.

## 0.1.4

- Tile features `media-player-playback` (previous, play/pause, next) and
  `media-player-volume-buttons` / `media-player-volume-slider` (− and + with
  the volume in between; quick repeated taps add up).
- Media players show the current title and artist while playing.

## 0.1.5

- Links (light panel, tabs, navigation) open in the same page. In an iOS
  home-screen web app they used to open in Safari.

## 0.1.6

- App icon: home-screen icons for iPad/iPhone and Android, a favicon, and an
  icon for the app store in Home Assistant.

## 0.2.0

- `picture-elements` cards: the image with icons, state labels, badges and
  action buttons placed on it, and conditional elements.
- Sections views size their columns by the sections' total `column_span`,
  like Home Assistant.
- Icons: real MDI names win over aliases (`mdi:power` was showing the
  exponent icon, `mdi:stop` an octagon).

## 0.2.1

- New cards, drawn on the server as SVG: `history-graph` (lines per unit and
  a timeline for on/off states), `statistics-graph`, `statistic`, plus the
  sensor card's graph. Also `calendar` (next 14 days), `logbook` and
  `iframe`.
- `gauge`: a real arc, with `severity` or `segments` colours and `needle`.
- `clock`: analog clocks and `time_format`/seconds options.
- Tile features: toggle, light brightness and temperature, select options,
  numeric input, target temperature, climate/fan/humidifier/water heater
  modes, vacuum, lawn mower, alarm, cover, fan speed, lock, update and
  counter controls. Tile `state_content` too.
- `media-control` shows the artwork with previous/play/next buttons.
- `glance` honours `columns`; masonry views place cards in columns like HA
  (shortest column first); screen `visibility` conditions work; subviews
  show a Back button.
- Camera images refresh every 10 seconds; battery sensors get a level icon;
  `picture-glance` shows states with `show_state`.
- Image, button and event states show as relative times, like HA.

## 0.2.2

- Images from Home Assistant's `www` folder (`/local/...`) load again when
  the app runs on Home Assistant. The Supervisor proxy only forwards `/api/`
  paths, so these now come straight from Core.

## 0.2.3

- Tile feature buttons (brightness steps, colours, on/off) centre their
  text on old WebKit, which couldn't resolve their percentage height.

## 0.2.4

- Demo site: a sample dashboard rendered by the app on GitHub Pages, rebuilt
  on every push. `app.js` has a demo mode (no live updates; buttons explain
  that it's a demo).

## 0.3.0

- Light appearance. New `appearance` option: `auto` (default) follows the
  view's Home Assistant theme (light background gives the light look, so a
  day/night theme automation switches the tablet too), or force `dark` or
  `light`. Open pages switch by themselves when the theme changes.

## 0.3.1

- Light appearance fixes: the page class is now `theme-light`/`theme-dark`
  (`light` clashed with the light card and centred text across the page);
  selected pills and tile feature buttons keep their highlight; the iOS
  status bar uses dark text on light pages.
- Views without a theme follow Home Assistant's default theme.
- Theme colours in `rgba()`, `#rrggbbaa`, `hsl()`, `var(--...)` or the
  `rgb-...` variables are understood when picking light or dark.

## 0.4.0

- M3 Cards: `m3-heading-card`, `m3-chip-buttons-card` (icons, names, states,
  tap actions, `color` and `state_colors`) and `m3-media-card` (the room that
  plays among its `players` with cover, title, previous/play/next, shuffle and
  repeat, volume steps and which rooms are on; `volume_only` with source and
  power; `hide_when_idle`).
- New `tab_dashboards` option: one tab bar for the views of several
  dashboards.
- Markdown cards honour `show_empty: false`.
- Markdown images with a Home Assistant path (`/api/...`, `/local/...`) load
  through the app.

## 0.5.0

- New `text_size` option in percent (80 to 160). The default is 120, so text is
  bigger than before; set 100 for the old size.

## 0.6.0

- Energy page: add `energy` to the `dashboards` option. It uses Home
  Assistant's energy settings and shows the distribution, usage, solar, gas and
  water graphs, sources with costs, devices and gauges, for today, yesterday,
  this week, month or year.
- The `energy-*` cards also work on your own dashboards, where they show today.

## 0.7.0

- New `auto_switch` option: go to the next tab by itself after a number of
  seconds. It pauses after a touch, and stays on the page while the app or Home
  Assistant can't be reached. Off by default.

## 0.7.1

- The play/pause button on media cards is round again with its icon in the
  middle, the thermostat's − and + buttons have their full height, and icons on
  tile buttons are centred.
- Sensor cards with a graph no longer show an error when the sensor was
  unavailable at some point; the line skips the gap.

## 0.8.0

- Maxi Media Player (`custom:maxi-media-player`): the player with cover,
  buttons and volume, the choice of player, grouping and volumes per speaker.
  The media browser, queue and search aren't available.

## 0.9.0

- `appearance: sun`: light by day and dark by night, switching open pages at
  sunrise and sunset. `auto`, `dark` and `light` work as before.
- History bars: "Off", "Closed" and similar labels are readable on the dark grey.
- Names built from parts (entity, device, area, floor or text), as Home
  Assistant's card editor saves them, work on every card. They gave the error
  "'dict' object has no attribute 'replace'".
- The settings have names and explanations in Home Assistant, in English and
  German.

## 0.9.1

- Tile feature `trend-graph`: the small history graph under a sensor.
- Sensors without an icon of their own get Home Assistant's icon for their kind,
  such as rain, water, gas and air quality.
- With `language: en`, sensor values have thousands separators (1,535.76).
- Tile names that don't fit end in "…".

## 0.9.2

- Tabs follow the view's icon and title setting, as in Home Assistant: a view
  with an icon shows only the icon, unless `show_icon_and_title` is on.

## 0.9.3

- `tab_icons_only`: show only the icon of every tab.

## 0.10.0

- `return_to_first_tab`: open the first tab again after some seconds without a
  touch.

## 0.10.1

- History and statistics graphs have a scale beside them, grid lines and more
  times, instead of labels on top of the lines.
- Statistics graphs use one colour per sensor and shade the space between its
  lowest and highest values, as in Home Assistant.
- Statistics graphs use the names set for their sensors in the card, also when
  built from parts such as "entity" without the device.

## 0.10.2

- Gauges: colours from Home Assistant's theme, such as `light-blue` or
  `var(--info-color)`, left the arc empty. They are now drawn.
- Gauges use Home Assistant's blue when no colour is set or the value is below
  the first segment, follow the card's `color`, and show the arc with `needle`
  even without segments.
- Names under gauges are a little smaller, so that longer ones fit.

## 0.11.0

- `custom:diashow-card` (LundiNord/diashow-card) works: a slideshow of a media
  folder or a list of images, with its `interval`, `fade`, `fit`,
  `aspect_ratio`, `shuffle` and `subfolders` settings. Large photos are made
  smaller by the app, because old tablets have little memory.

## 0.11.1

- Markdown templates keep updating after Home Assistant restarts. They stayed
  frozen until the app was restarted too.
- A section whose `visibility` condition ends now leaves the open page.
- Conditions work as in Home Assistant: `not` means none of the conditions, and
  attributes, other entities as the value and the card's own entity work. A
  condition the app can't read no longer breaks the whole page.
- `entity-filter`: `!=` and the other operators work (`!=` kept everything).
- Thermostat: quick taps on − and + add up, stay within the thermostat's limits,
  and a missing temperature shows as "–".
- `calendar` keeps showing an event from an earlier day until it ends.
- Pictures chosen in Home Assistant's editor, and `image_entity`, show in
  `picture` cards.
- Titles and names that are numbers, and empty gauge limits or forecast
  temperatures, no longer turn the card into an error.
- The page's regular reload waits while the app is down.

## 0.11.2

- The volume buttons change the volume by 2% instead of 5%. Maxi Media Player's
  `volumeStepSize` is followed, and `step` of a tile's volume buttons as before.
- Quick taps on the volume buttons all count, also when the speaker is slow to
  report its new volume.

## 0.11.3

- The coloured circles and squares 🟠 🟡 🟢 🟣 🟤 🟥 🟦 🟧 🟨 🟩 🟪 🟫 show in
  cards and tabs. iOS 12 has no emoji for them and showed a striped box.

## 0.12.0

By telmocalhaco.

- The `language` option now also sets the page's own words, not just the state
  names: Back, Loading…, the light panel, the media player, the Energy page,
  relative times ("há 5 minutos") and the notes in app.js. Missing words fall
  back to English, so a language can be translated one string at a time.
- Portuguese (`pt`, and `pt-BR` until it has its own words): page strings and the
  add-on's Configuration tab.
- The page's `<html lang>` follows the option, so Safari hyphenates and reads
  dates in that language.
- The app installs on aarch64 machines (Home Assistant Green, Raspberry Pi):
  the Dockerfile's base image now covers both architectures. Before, the build
  stopped with `no match for platform in manifest`.
- A dashboard that can't be loaded (a wrong `url_path` in the `dashboards`
  option, usually) now names the dashboards Home Assistant knows, so the right
  value is on screen instead of "unknown config".
- `/setup` lists the dashboards Home Assistant has, with the `dashboards`
  option ready to paste, so the option is not set blind. The app also logs the
  list at every start, and a page whose dashboards option is empty opens
  `/setup` instead of failing.
- Text stays inside its card on a narrow screen: long names, markdown links
  and a value with a unit wrap or are clipped, a heading keeps room for its
  badges, and the `/setup` list wraps a long dashboard path.
- The weather card fits a narrow column: when there is no room next to the
  temperature, the condition moves to its own line instead of drawing over it,
  and the temperature is a little smaller.
- A glance item's name wraps to two lines before the ellipsis, so a narrow
  column shows more than "Sensor Qu…".
