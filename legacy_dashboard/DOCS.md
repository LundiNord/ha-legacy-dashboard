# Legacy Dashboard

Shows Home Assistant dashboards on tablets whose browsers are too old for the
normal frontend (for example an iPad on iOS 9 to 12, or Android 4.4).

Build the dashboard in Home Assistant as usual, then open
`http://<home-assistant>:8124/` on the tablet. The app renders the dashboard on
the server as plain HTML. Buttons are ordinary forms, and a small ES5 script
refreshes the cards when states change.

## Options

- `dashboards`: the dashboard URL paths this app may show (for example
  `dashboard-kitchen`). The first one is the default; others open with
  `/?d=<url_path>`. Only these dashboards are served.
  Not sure of the paths? Open `http://<home-assistant>:8124/setup`: it lists
  the dashboards Home Assistant has, and the option to paste. The app's log
  also names them at every start.
  Add `energy` for an Energy page with the meters from Home Assistant's energy
  settings, for today, yesterday, this week, month or year.
- `language`: language for state names and the app's own buttons (`en`, `de`,
  `pt`, ...).
- `appearance`: `auto` (default), `sun`, `dark` or `light`. `sun` is light from
  sunrise to sunset and dark at night, using Home Assistant's `sun.sun`. Restart
  the app after changing it. With `auto` the page
  follows each view's Home Assistant theme: a theme with a light background
  gives the light look, anything else the dark one. A view without a theme
  uses Home Assistant's default theme. So if an automation puts
  a day theme on the view at sunrise and a night theme after sunset, the
  tablet switches with it, without a reload by hand.
- `text_size`: size of the text in percent, from 80 to 160 (default 120; 100 is
  the size before 0.5.0). Icons and large numbers, such as clocks, keep their
  size. Restart the app after changing it.
- `auto_switch`: go to the next tab by itself after this many seconds (for
  example 30). 0 (default) turns it off, and 5 is the shortest. After a touch it
  waits at least a minute, or two minutes while a light panel is open. It
  follows the tab bar, so use `tab_dashboards` to include several dashboards.
  Restart the app after changing it.
- `return_to_first_tab`: open the first tab again after this many seconds
  without a touch (for example 60). It also closes an open light panel. 0
  (default) turns it off, and 10 is the shortest. It has no effect while
  `auto_switch` is on. Restart the app after changing it.
- `tab_icons_only`: `true` shows only the icon of every tab, also for views with
  "Show icon and title" on and for the Energy page. Views without an icon keep
  their title. `false` (default) follows each view's own setting. Restart the
  app after changing it.
- `tab_dashboards`: show the views of several dashboards in one tab bar, in
  this order (for example `dashboard-kitchen` then `dashboard-music`). Each
  must also be in `dashboards`. Empty (default): each dashboard shows only its
  own views.
  The dashboards then look alike: a view without a theme of its own takes the
  theme of the first dashboard's first view (light or dark).

## Supported cards

tile, button, entities, glance, sensor, entity, heading, markdown (templates
work), clock, weather-forecast, light, thermostat, gauge, alarm-panel,
todo-list, shopping-list, media-control, picture, picture-entity,
picture-glance, horizontal-stack, vertical-stack, grid, conditional,
entity-filter and area, plus M3 Cards' `m3-heading-card`,
`m3-chip-buttons-card` and `m3-media-card`. `maxi-media-player` works too, without its
media browser, queue and search. `diashow-card` shows its slideshow. Card `visibility` conditions on states work; screen
and user conditions are treated as visible.

Custom cards fall back to a list of their `entity`/`entities`, or a short note.
Graphs are not drawn.

## Security

There's no login: anyone who can reach port 8124 can see the listed dashboards
and press their buttons (only actions that are on those dashboards). That includes the
pictures of a `diashow-card`. Keep the
port on your LAN.
