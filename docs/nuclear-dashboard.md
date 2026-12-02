# Nuclear dashboard – measured reactor generation

This optional Home Assistant `custom:button-card` displays **actual generation** for six Swedish reactors, with installed-capacity information and published outage details from Nord Pool UMM. The dashboard was introduced in v0.1.16. This version displays actual production and shows unavailable UMM capacity only during a currently reported outage.

Install [`custom:button-card`](https://github.com/custom-cards/button-card) and ensure it is available as a Home Assistant dashboard resource. This example requires Svenska kraftsystemet v0.1.16 or newer. No template sensors or helpers are required.

Actual MW readings come directly from Vattenfall (Forsmark 1–3, Ringhals 3–4) and OKG (Oskarshamn 3), refreshed every five minutes. Installed-capacity figures use validated Nord Pool UMM reports or published reference values. **Unavailability in MW appears only when a qualifying current outage is reported in UMM**; the card intentionally omits the separate available-capacity MW row. The sensor itself remains in the integration.

When no qualifying current UMM exists, the displayed capacity status remains unknown; this does not imply 0 MW available. Measured **0 MW actual production is shown as zero**, while missing production readings show `—`. The production percentage is not capped (it may exceed 100% due to published reference values), but the bar is visually capped at 100%.

Entity IDs may differ after older upgrades or user customization; adjust the YAML if needed.

Paste the following full YAML into a Home Assistant Manual card:

```yaml
type: custom:button-card
name: Svensk kärnkraft
show_name: false
show_icon: false
show_state: false
tap_action:
  action: none
hold_action:
  action: none
triggers_update: all
styles:
  card:
    - padding: 0
    - pointer-events: auto
    - border-radius: 22px
    - overflow: hidden
    - background: 'linear-gradient(140deg, #bddcf8 0%, #89b5ee 55%, #729be8 100%)'
    - border: 1px solid rgba(255,255,255,0.36)
    - box-shadow: 0 8px 28px rgba(24,63,125,0.16)
  grid:
    - grid-template-areas: '"main"'
    - grid-template-columns: 1fr
    - grid-template-rows: auto
  custom_fields:
    main:
      - width: 100%
      - text-align: left
      - white-space: normal
      - overflow: visible
      - pointer-events: auto
custom_fields:
  main: |
    [[[
      // Use the renamed entity IDs, with fallback for IDs retained in the registry.
      const getEntity = (slug, suffix) => states[`sensor.${slug}_${suffix}`]
        || states[`sensor.${slug}_${suffix}_${slug}`];
      const read = (slug, suffix) => getEntity(slug, suffix)?.state;
      const number = (value) => {
        if (value === undefined || value === null || ['unknown','unavailable','none',''].includes(String(value).toLowerCase())) return null;
        const n = Number(value);
        return Number.isFinite(n) ? n : null;
      };
      const fmt = (n) => n === null ? '—' : Math.round(n).toLocaleString('sv-SE');
      const safe = (value) => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
      const localTime = (v) => {
        if (!v) return '';
        const d = new Date(v);
        return Number.isNaN(d.getTime()) ? '' : d.toLocaleString('sv-SE', {timeZone:'Europe/Stockholm', day:'numeric', month:'short', hour:'2-digit', minute:'2-digit'});
      };
      const reactors = [
        {slug:'forsmark_1',name:'Forsmark 1',station:'Forsmark'},
        {slug:'forsmark_2',name:'Forsmark 2',station:'Forsmark'},
        {slug:'forsmark_3',name:'Forsmark 3',station:'Forsmark'},
        {slug:'ringhals_3',name:'Ringhals 3',station:'Ringhals'},
        {slug:'ringhals_4',name:'Ringhals 4',station:'Ringhals'},
        {slug:'oskarshamn_3',name:'Oskarshamn 3',station:'Oskarshamn'},
      ];
      const totalEntity = states['sensor.svensk_karnkraft_installerad_effekt_totalt']
        || states['sensor.svensk_karnkraft_karnkraft_installerad_effekt_totalt'];
      const total = number(totalEntity?.state);
      // Measured generation is independent of the Nord Pool UMM capacity feed.
      // Zero MW is a real reading; unknown/unavailable must never become zero.
      const generation = reactors.map(r => number(read(r.slug, 'aktuell_produktion')));
      const allMeasured = generation.every(v => v !== null);
      const generationTotal = allMeasured ? generation.reduce((a,b) => a+b, 0) : null;
      const generationPct = generationTotal !== null && total !== null && total > 0
        ? 100 * generationTotal / total : null;
      const cards = reactors.map(r => {
        const installed = number(read(r.slug, 'installerad_effekt'));
        const available = number(read(r.slug, 'tillganglig_effekt'));
        const unavailable = number(read(r.slug, 'otillganglig_effekt'));
        const reportedPct = number(read(r.slug, 'tillganglighet'));
        const actualEntity = getEntity(r.slug, 'aktuell_produktion');
        const actual = number(actualEntity?.state);
        const measuredAt = actual === null ? '' : localTime(actualEntity?.attributes?.measurement_time_utc);
        const actualSource = actual === null ? '' : actualEntity?.attributes?.source || '';
        const actualPct = actual !== null && installed !== null && installed > 0
          ? 100 * actual / installed : null;
        const fill = actualPct === null ? 0 : Math.max(0, Math.min(100, actualPct));
        const statusEntity = getEntity(r.slug, 'driftstatus');
        const status = statusEntity?.state || '';
        const attrs = statusEntity?.attributes || {};
        const isOutage = status.toLowerCase().includes('avbrott');
        const planned = status.toLowerCase().includes('planerat avbrott') && !status.toLowerCase().includes('oplanerat');
        const unplanned = status.toLowerCase().includes('oplanerat avbrott');
        // UMM colours describe the type of published outage, not observed output.
        const capacityUnknown = available === null || reportedPct === null;
        const severity = unplanned ? 'unplanned' : planned ? 'planned' : capacityUnknown ? 'unknown' : 'reported';
        const color = severity === 'unplanned' ? '#c62842'
          : severity === 'planned' ? '#b66b07'
          : severity === 'reported' ? '#16805e' : '#607897';
        const stateLabel = isOutage ? status : capacityUnknown ? 'Ingen aktuell kapacitetsuppgift' : 'Rapporterad tillgänglighet';
        const ends = isOutage ? localTime(attrs.event_end) : '';
        const reason = isOutage ? (attrs.reason || '') : '';
        const link = isOutage && typeof attrs.message_url === 'string' && attrs.message_url.startsWith('https://umm.nordpoolgroup.com/') ? attrs.message_url : '';
        const statusClass = isOutage ? ' np-outage' : '';
        const production = `<div class="np-reading"><strong>${fmt(actual)}</strong><span>MW faktisk produktion</span><em>${actualPct === null ? '—' : actualPct.toLocaleString('sv-SE', {maximumFractionDigits:1}) + ' %'}</em></div>
          <div class="np-bar"><div style="width:${fill}%;background:${actual === null ? '#607897' : '#2874b9'}"></div></div>
          <div class="np-smallnote">${actual === null ? 'Produktionsvärde saknas' : safe(actualSource) + (measuredAt ? ' · Mätt ' + safe(measuredAt) : '')}</div>`;
        const capacity = isOutage ? `<div class="np-minor np-unavailable">Otillgänglig effekt (UMM) <strong>${fmt(unavailable)} MW</strong></div>` : '';
        const outage = isOutage ? `<div class="np-info">${safe(reason || 'Driftmeddelande publicerat')}
            ${ends ? `<div class="np-end">Beräknat slut: ${safe(ends)}</div>` : ''}
            ${link ? `<a class="np-link" href="${safe(link)}" target="_blank" rel="noopener noreferrer" onclick="event.stopPropagation()" onmousedown="event.stopPropagation()" ontouchstart="event.stopPropagation()" ontouchend="event.stopPropagation()">Öppna Nord Pool-meddelande ↗</a>` : ''}
          </div>` : '';
        return `<div class="np-reactor${statusClass}" style="--np-accent:${color}">
          <div class="np-top"><span class="np-name">${safe(r.name)}</span><span class="np-dot" style="background:${color}"></span></div>
          <div class="np-subline"><span style="color:${color}">${safe(stateLabel)}</span><strong>${fmt(installed)} MW installerat</strong></div>
          ${production}
          ${capacity}
          ${outage}
        </div>`;
      });
      const section = (title, start, end) => `<div class="np-section"><div class="np-section-title">${title}</div><div class="np-cards">${cards.slice(start,end).join('')}</div></div>`;
      return `<div class="np-wrap">
        <style>
          .np-wrap{font-family:inherit;color:#172c4e;padding:18px;box-sizing:border-box}
          .np-header{display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap}
          .np-kicker{font-size:10px;letter-spacing:1.8px;text-transform:uppercase;color:#345780;font-weight:750;margin-bottom:4px}
          .np-heading{font-size:23px;font-weight:800;letter-spacing:-.5px;line-height:1.15}
          .np-source{font-size:10px;color:#2e527d;border:1px solid #ffffffa0;border-radius:99px;padding:6px 9px;background:#ffffff49}
          .np-total{display:flex;gap:8px;align-items:baseline;margin:12px 0 1px;flex-wrap:wrap}
          .np-total strong{font-size:33px;line-height:1.1;letter-spacing:-.8px;font-weight:800}
          .np-total span{font-size:12px;color:#304e73}
          .np-sub{font-size:11px;color:#405f84;margin-bottom:10px}
          .np-section{margin-top:12px}
          .np-section-title{font-size:11px;text-transform:uppercase;letter-spacing:1.4px;font-weight:750;color:#2c527f;padding-bottom:6px;border-bottom:1px solid #ffffff8a;margin-bottom:8px}
          .np-cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,220px),1fr));gap:9px}
          .np-reactor{background:rgba(188,216,247,0.42);border:1px solid rgba(255,255,255,0.55);border-radius:13px;padding:12px 13px;min-width:0;box-shadow:0 4px 16px rgba(38,76,132,0.09),inset 0 1px 0 rgba(255,255,255,0.28);backdrop-filter:blur(10px);-webkit-backdrop-filter:blur(10px)}
          .np-outage{background:rgba(218,235,255,0.59);border-left:3px solid var(--np-accent)}
          .np-top{display:flex;justify-content:space-between;align-items:center;gap:8px}
          .np-name{font-size:15px;font-weight:770}
          .np-dot{min-width:9px;width:9px;height:9px;border-radius:50%;box-shadow:0 0 0 3px #254c7718}
          .np-subline{display:flex;justify-content:space-between;gap:8px;align-items:baseline;margin-top:5px;font-size:10px;font-weight:650;flex-wrap:wrap}
          .np-subline strong{color:#294b75;font-size:10px;font-weight:700}
          .np-quiet{display:flex;justify-content:space-between;gap:10px;margin-top:10px;font-size:11px;color:#486484;align-items:center}
          .np-quiet strong{font-size:14px;color:#19375d}
          .np-smallnote{font-size:10px;color:#587293;margin-top:8px}
          .np-reading{display:flex;align-items:baseline;gap:6px;margin-top:13px;flex-wrap:wrap}
          .np-reading strong{font-size:27px;font-weight:800;line-height:1.05;color:#19375d}
          .np-reading span{font-size:10px;color:#526b8a}
          .np-reading em{font-size:11px;font-weight:750;font-style:normal;color:var(--np-accent);margin-left:auto}
          .np-bar{height:6px;background:#b7cbe5;border-radius:99px;overflow:hidden;margin:10px 0}
          .np-bar>div{height:100%;border-radius:99px;transition:width .3s}
          .np-minor{display:flex;justify-content:space-between;gap:8px;color:#50698a;font-size:11px}
          .np-minor strong{color:#1e3d65;font-weight:750}
          .np-unavailable{margin-top:11px;padding-top:8px;border-top:1px solid #c8d9ee}
          .np-info{border-top:1px solid #c8d9ee;margin-top:10px;padding-top:8px;font-size:11px;line-height:1.45;color:#254567}
          .np-end{color:#80500b;font-weight:700;margin-top:5px}
          .np-link{display:inline-block;color:#075caa;text-decoration:underline;text-underline-offset:2px;margin-top:5px;font-weight:700;cursor:pointer;pointer-events:auto;position:relative;z-index:2;touch-action:manipulation}
          .np-foot{font-size:10px;line-height:1.5;color:#365982;border-top:1px solid #ffffff91;padding-top:10px;margin-top:15px}
          @media(max-width:480px){.np-wrap{padding:13px}.np-heading{font-size:21px}.np-total strong{font-size:29px}}
        </style>
        <div class="np-header"><div><div class="np-kicker">Svenska kraftsystemet</div><div class="np-heading">Svensk kärnkraft ⚡</div></div><div class="np-source">Vattenfall · OKG · Nord Pool UMM</div></div>
        <div class="np-total"><strong>${fmt(generationTotal)} MW</strong><span>faktisk produktion totalt</span></div>
        <div class="np-sub">${generationPct === null ? "Samtliga sex produktionsvärden krävs för totalsumman" : generationPct.toLocaleString("sv-SE", {maximumFractionDigits:1}) + " % av " + fmt(total) + " MW installerad effekt"}</div>
        <div class="np-sub">Sex reaktorer · uppmätt produktion och rapporterad driftinformation</div>
        ${section('Forsmark',0,3)}
        ${section('Ringhals',3,5)}
        ${section('Oskarshamn',5,6)}
        <div class="np-foot">Faktisk produktion kommer från Vattenfall och OKG. Installerad effekt kommer från publicerade referensvärden eller Nord Pool UMM. Otillgänglig effekt och driftmeddelanden hämtas från Nord Pool UMM. Saknad mätning visas som — (0 MW visas som 0). Tider visas i svensk tid.</div>
      </div>`;
    ]]]
```

All readings are publicly published, possibly delayed and should not be used for safety-critical or operational decisions. The reactor measurement must satisfy the integration's 30-minute freshness validation. Nord Pool UMM is polled independently every 30 minutes.
