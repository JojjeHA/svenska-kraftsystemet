# Example Home Assistant dashboard

An optional dashboard example using Bar Card and built-in Entities cards.

The following optional example displays all main production groups, their reported-generation shares, Sweden-wide consumption, the indicative production/consumption difference, and physical cross-border imports/exports.

It uses [Bar Card (maintained fork)](https://github.com/vogon1/bar-card) for the percentage bars, plus Home Assistant's built-in Entities cards. Install Bar Card through HACS Marketplace (add that repository as a **Dashboard** custom repository if necessary) before pasting this YAML into a **Manual card**.

The example requires no template entities, helpers, or changes to `configuration.yaml`. If your installation has customized entity IDs, adjust them to match your Home Assistant entity registry.

```yaml
type: vertical-stack
cards:
  - type: custom:bar-card
    title: ⚡ Sveriges elproduktion
    direction: right
    height: 34px
    decimal: 1
    min: 0
    max: 100
    animation:
      state: "on"
      speed: 2
    positions:
      icon: "off"
      name: outside
      value: inside
      indicator: "off"
      minmax: "off"
    entities:
      - entity: sensor.sveriges_elsystem_andel_rapporterad_produktion_karnkraft
        name: Kärnkraft
        color: "#8b7cf6"
      - entity: sensor.sveriges_elsystem_andel_rapporterad_produktion_vattenkraft
        name: Vattenkraft
        color: "#2196f3"
      - entity: sensor.sveriges_elsystem_andel_rapporterad_produktion_vindkraft
        name: Vindkraft
        color: "#42c78a"
      - entity: sensor.sveriges_elsystem_andel_rapporterad_produktion_ovrig
        name: Övrig produktion
        color: "#f4ad46"

  - type: entities
    title: 🏭 Produktion per kraftslag
    show_header_toggle: false
    entities:
      - entity: sensor.sveriges_elsystem_rapporterad_produktion_karnkraft_totalt
        name: Kärnkraft
        icon: mdi:atom
      - entity: sensor.sveriges_elsystem_rapporterad_produktion_vattenkraft_totalt
        name: Vattenkraft
        icon: mdi:hydro-power
      - entity: sensor.sveriges_elsystem_rapporterad_produktion_vindkraft_totalt
        name: Vindkraft
        icon: mdi:wind-turbine
      - entity: sensor.sveriges_elsystem_rapporterad_produktion_ovrig_totalt
        name: Övrig produktion
        icon: mdi:factory

  - type: entities
    title: 📊 Sveriges elbalans
    show_header_toggle: false
    entities:
      - entity: sensor.sveriges_elsystem_summa_rapporterad_produktion
        name: Rapporterad produktion
        icon: mdi:lightning-bolt
      - entity: sensor.sveriges_elsystem_elforbrukning_sverige
        name: Total förbrukning
        icon: mdi:home-lightning-bolt
      - entity: sensor.sveriges_elsystem_rapporterad_produktion_minus_forbrukning
        name: Produktion minus förbrukning
        icon: mdi:scale-balance

  - type: entities
    title: 🌍 Import och export
    show_header_toggle: false
    entities:
      - entity: sensor.sveriges_elsystem_import_sverige
        name: Import
        icon: mdi:arrow-collapse-right
      - entity: sensor.sveriges_elsystem_export_sverige
        name: Export
        icon: mdi:arrow-expand-right
      - entity: sensor.sveriges_elsystem_nettoexport_sverige
        name: Nettoexport
        icon: mdi:transmission-tower
```

**Reading the chart:** The four bar lengths show each group's share of *reported Swedish electricity generation*, **not** its share of installed capacity, electricity consumption, or supply including imports. The MW sensors provide the corresponding reported generation values. Generation reporting may be incomplete. These qualifications are documented here rather than adding a separate disclaimer panel to the dashboard.

## Nordic grid frequency – SVK-inspired gauge (optional)

The following stand-alone `custom:button-card` shows a needle-style gauge inspired by Svenska kraftnät's frequency meter. It is **not an official Svenska kraftnät component**.

Requirements:

- The Fingrid grid-frequency sensor (included in **v0.1.15 stable**) and an optional Fingrid API key configured under the integration's **Configure** dialog.
- [button-card](https://github.com/custom-cards/button-card) installed and registered as a Home Assistant dashboard resource.
- The correct entity ID; on new installations the expected default is `sensor.nordisk_natfrekvens`, but older or customized setups may differ.

Colors and thresholds follow the reference gauge: **green 49.9–50.1 Hz**, **yellow 49.5–49.9 and 50.1–50.5 Hz**, **red outside 49.5–50.5 Hz**. The display spans 49.3–50.7 Hz. Numeric values use **two decimals**; the needle uses the unrounded sensor value. Tapping the card opens the sensor's history/details.

```yaml
type: custom:button-card
entity: sensor.nordisk_natfrekvens
name: Nordisk nätfrekvens
show_icon: false
show_state: false
show_name: true
tap_action:
  action: more-info
styles:
  card:
    - border-radius: 18px
    - padding: 16px 10px 8px
  name:
    - font-size: 17px
    - font-weight: 600
    - padding-bottom: 4px
  grid:
    - grid-template-areas: '"n" "gauge"'
    - grid-template-columns: 1fr
    - grid-template-rows: min-content 1fr
  custom_fields:
    gauge:
      - width: 100%
custom_fields:
  gauge: |
    [[[
      const value = Number(entity.state);
      const valid = !['unknown', 'unavailable'].includes(entity.state)
        && Number.isFinite(value);

      const min = 49.3;
      const max = 50.7;
      const start = 145;
      const sweep = 250;
      const cx = 180;
      const cy = 177;
      const radius = 143;

      const angle = v => start + sweep * (v - min) / (max - min);
      const point = (r, deg) => ({
        x: cx + r * Math.cos(deg * Math.PI / 180),
        y: cy + r * Math.sin(deg * Math.PI / 180)
      });

      const arc = (from, to, color) => {
        const a = point(radius, angle(from));
        const b = point(radius, angle(to));
        return `<path d="M ${a.x} ${a.y} A ${radius} ${radius} 0 0 1 ${b.x} ${b.y}"
          stroke="${color}" stroke-width="30" fill="none"/>`;
      };

      const colors = [
        [49.3, 49.5, '#a71927'],
        [49.5, 49.9, '#f2c319'],
        [49.9, 50.1, '#168341'],
        [50.1, 50.5, '#f2c319'],
        [50.5, 50.7, '#a71927']
      ];

      const arcs = colors.map(z => arc(...z)).join('');

      const markers = [49.5, 49.9, 50.1, 50.5].map(v => {
        const a = point(14, angle(v));
        const b = point(114, angle(v));
        return `<line x1="${a.x}" y1="${a.y}"
          x2="${b.x}" y2="${b.y}"
          stroke="#5555ff" stroke-width="1"
          stroke-dasharray="3 3"/>`;
      }).join('');

      const labels = [
        ['49,5', 87, 172],
        ['49,9', 147, 87],
        ['50,1', 213, 87],
        ['50,5', 272, 172]
      ].map(([t,x,y]) =>
        `<text x="${x}" y="${y}" text-anchor="middle"
          font-size="16" font-weight="600"
          fill="#5555ff">${t}</text>`
      ).join('');

      const clamped = valid ? Math.max(min, Math.min(max, value)) : 50;
      const needle = point(142, angle(clamped));

      const display = valid
        ? value.toFixed(2).replace('.', ',')
        : '–';

      return `
        <svg viewBox="0 0 360 278" width="100%"
          xmlns="http://www.w3.org/2000/svg"
          style="display:block;overflow:visible">
          ${arcs}
          ${markers}
          ${labels}
          <line x1="${cx}" y1="${cy}"
            x2="${needle.x}" y2="${needle.y}"
            stroke="currentColor" stroke-width="4"
            stroke-linecap="round"/>
          <circle cx="${cx}" cy="${cy}" r="9"
            fill="currentColor"/>
          <text x="180" y="255" fill="currentColor"
            font-size="48" font-weight="800"
            text-anchor="middle">
            ${display}<tspan font-size="21"
              font-weight="600"> Hz</tspan>
          </text>
        </svg>`;
    ]]]
```

This dashboard gauge is visual only. Its colored bands are not alarms, and the data is **not live second-by-second frequency**. See [data sources and limitations](data-and-limitations.md).
