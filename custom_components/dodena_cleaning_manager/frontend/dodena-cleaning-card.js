/* DODENA KATHARCH — compact, read-only Lovelace timeline. */
const SCHEMA = 'dodena_cleaning_plan_v1';
const HOUR = 3600000;
const TEXT = {
  de: {
    usage: 'Nutzung', maximum: 'Maximal fällig', usageUnavailable: 'Nutzungssensoren nicht verfügbar', usagePartial: 'Nutzungssensoren teilweise verfügbar', usageSuspended: 'Nutzungserfassung pausiert',
    title: 'Reinigungsplanung', normal: 'Normal', due: 'Fällig', overdue: 'Überfällig',
    waiting: 'Wartet', active: 'Im Sammelauftrag', cleaning: 'Wird gerade gereinigt', reported_complete: 'Raumabschluss gemeldet', reported_skipped: 'Überspringen gemeldet', station: 'Stationsaktivität',
    interrupting: 'Wiederherstellung', review: 'Prüfung nötig', immediate: 'Sofort', manualDrain: 'Manuell vorgemerkt', paused: 'Pausiert',
    disabled: 'Ohne Intervall', unknown: 'Fällig ohne Historie', autoOff: 'Automatik aus',
    last: 'Letzte', next: 'Fällig', earliest: 'Zeitlich frühestens', now: 'Jetzt',
    interval: 'Intervall', lastMarker: 'Letzte Reinigung', dueMarker: 'Fälligkeit',
    earliestMarker: 'Zeitliche Startfreigabe', noData: 'Kein verfügbarer DODENA-Planungssensor gefunden.',
    empty: 'Keine Räume konfiguriert.', open: 'Offen', failed: 'Letzte Reinigung fehlgeschlagen', unconfirmed: 'Abschluss nicht bestätigt',
    nextCheck: 'Nächste automatische Prüfung', lastCheck: 'Letzte automatische Prüfung',
    door_open: 'Türfreigabe erteilt', door_closed: 'Wartet auf Türöffnung', door_sensor_unavailable: 'Türsensor nicht verfügbar',
    startBlock: 'Start blockiert', startCheck: 'Letzte Startprüfung', collectionCheck: 'Letzte Sammelprüfung',
    health_advisory: 'Wartungshinweis', health_blocking: 'Betriebsstörung', health_unknown: 'Fehlerstatus unbekannt',
    clean_mop_pad: 'Wischpad / Waschbrett reinigen', station_clean_water: 'Frischwassertank prüfen',
    station_dirty_water: 'Schmutzwassertank prüfen', station_low_water_warning: 'Wasserversorgung prüfen',
    station_dust_bag_status: 'Staubbeutel prüfen', station_detergent: 'Reinigungsmittel prüfen',
    vacuum: 'Saugen fällig', mop: 'Wischen fällig', anchor: 'Intervallbeginn',
    forecast: 'Zeitlich frühestens = Kalenderfreigabe, kein Startversprechen. Blockierungen und Sammelbedingungen können den Start verschieben.',
    learning: 'Lernphase', areaQuality: 'Flächenqualität', geometry: 'Kartenfläche', calibrated: 'Kalibrierte Schätzung', measured: 'Gemessen', learned: 'Gelernt', estimatedArea: 'Geschätzte Fläche', learnedArea: 'Gelernte Fläche', configuredArea: 'Hinterlegte Fläche',
    samples: 'Lernmessungen', lastSample: 'Letzte Lernmessung', minutes: 'Min.',
    learningIssue: 'Lernhinweis', unverified_completion: 'Abschluss nicht bestätigt',
    missing_history: 'Passender Verlauf fehlt', unverified_history: 'Verlauf nicht eindeutig erfolgreich',
    missing_area: 'Flächenwert fehlt', unattributed_batch: 'Sammelfläche nicht eindeutig aufteilbar',
    missing_mapping_or_profile: 'Raumzuordnung oder Profil fehlt',
    sweeping: 'Saugen', mopping: 'Wischen', sweeping_and_mopping: 'Saugen + Wischen', mopping_after_sweeping: 'Saugen, dann Wischen',
    maintenance: 'Wartung', detergent: 'Reinigungsmittel', replace: 'Austausch erforderlich', check: 'Prüfen', unknownLevel: 'Unbekannt',
    main_brush: 'Hauptbürste', side_brush: 'Seitenbürste', filter: 'Filter', dust_bag: 'Staubbeutel',
    hours: 'h', noDate: '–', earlier: 'Vor dem sichtbaren Zeitraum', later: 'Nach dem sichtbaren Zeitraum',
  },
  en: {
    usage: 'Usage', maximum: 'Maximum due date', usageUnavailable: 'Usage sensors unavailable', usagePartial: 'Some usage sensors unavailable', usageSuspended: 'Usage tracking paused',
    title: 'Cleaning plan', normal: 'Normal', due: 'Due', overdue: 'Overdue',
    waiting: 'Waiting', active: 'In active batch', cleaning: 'Cleaning now', reported_complete: 'Room completion reported', reported_skipped: 'Room skip reported', station: 'Station activity',
    interrupting: 'Recovery', review: 'Review required', immediate: 'Priority', manualDrain: 'Manual queue', paused: 'Paused',
    disabled: 'No interval', unknown: 'Due without history', autoOff: 'Automatic off',
    last: 'Last', next: 'Due', earliest: 'Earliest calendar slot', now: 'Now',
    interval: 'Interval', lastMarker: 'Last cleaning', dueMarker: 'Due date',
    earliestMarker: 'Earliest calendar slot', noData: 'No available DODENA planning sensor found.',
    empty: 'No rooms configured.', open: 'Open', failed: 'Last cleaning failed', unconfirmed: 'Completion unconfirmed',
    nextCheck: 'Next automatic check', lastCheck: 'Last automatic check',
    door_open: 'Door access granted', door_closed: 'Waiting for door to open', door_sensor_unavailable: 'Door sensor unavailable',
    startBlock: 'Start blocked', startCheck: 'Last start check', collectionCheck: 'Last collection check',
    health_advisory: 'Maintenance advisory', health_blocking: 'Operational problem', health_unknown: 'Unknown fault status',
    clean_mop_pad: 'Clean mop pad / washboard', station_clean_water: 'Check clean water tank',
    station_dirty_water: 'Check dirty water tank', station_low_water_warning: 'Check water supply',
    station_dust_bag_status: 'Check dust bag', station_detergent: 'Check detergent',
    vacuum: 'Vacuum due', mop: 'Mop due', anchor: 'Interval start',
    forecast: 'Earliest calendar slot is not a promised start. Blockers and collection conditions may delay cleaning.',
    learning: 'Learning', areaQuality: 'Area quality', geometry: 'Map geometry', calibrated: 'Calibrated estimate', measured: 'Measured', learned: 'Learned', estimatedArea: 'Estimated area', learnedArea: 'Learned area', configuredArea: 'Configured area',
    samples: 'Learning samples', lastSample: 'Last observation', minutes: 'min',
    learningIssue: 'Learning detail', unverified_completion: 'Completion not verified',
    missing_history: 'Matching history missing', unverified_history: 'History not confirmed successful',
    missing_area: 'Area measurement missing', unattributed_batch: 'Batch area cannot be attributed',
    missing_mapping_or_profile: 'Room mapping or profile missing',
    sweeping: 'Vacuuming', mopping: 'Mopping', sweeping_and_mopping: 'Vacuum + mop', mopping_after_sweeping: 'Vacuum then mop',
    maintenance: 'Maintenance', detergent: 'Detergent', replace: 'Replacement required', check: 'Check', unknownLevel: 'Unknown',
    main_brush: 'Main brush', side_brush: 'Side brush', filter: 'Filter', dust_bag: 'Dust bag',
    hours: 'h', noDate: '–', earlier: 'Before visible range', later: 'After visible range',
  },
};

function time(value) {
  if (typeof value !== 'string' || !value) return null;
  const result = Date.parse(value);
  return Number.isFinite(result) ? result : null;
}
function clamp(value, min, max) { return Math.min(max, Math.max(min, value)); }
function position(value, range) { return (value - range.start) / (range.end - range.start) * 100; }
function boundedHours(value, fallback) {
  return typeof value === 'number' && Number.isFinite(value) ? clamp(value, 6, 720) : fallback;
}
function configFor(config) {
  if (config.entity !== undefined && (typeof config.entity !== 'string' || !/^sensor\.[a-z0-9_]+$/.test(config.entity))) {
    throw new Error('entity must be a sensor entity ID');
  }
  if (config.sort !== undefined && !['urgency', 'name'].includes(config.sort)) {
    throw new Error('sort must be urgency or name');
  }
  return {...config, past_hours: boundedHours(config.past_hours, 72),
    future_hours: boundedHours(config.future_hours, 48), sort: config.sort || 'urgency'};
}
function timing(row, now) {
  const due = time(row.due);
  const overdue = due === null ? 0 : Math.max(0, (now - due) / HOUR);
  const kind = !row.interval_enabled ? 'disabled' : row.due_unknown || due === null ? 'unknown'
    : overdue >= 1 / 60 ? 'overdue' : due <= now ? 'due' : 'normal';
  const open = Boolean(row.pending || row.immediate || row.activity || ['due','overdue','unknown'].includes(kind));
  return {due, overdue, kind, open};
}
function ordered(rows, now, sort, locale) {
  const score = row => row.activity === 'review' ? 0 : row.immediate ? 1 : row.activity ? 2
    : row.paused ? 7 : timing(row, now).kind === 'overdue' ? 3 : row.pending ? 4
    : timing(row, now).open ? 5 : 6;
  const nameOrder = (a,b) => a.name.localeCompare(b.name, locale);
  return [...rows].sort((a,b) => sort === 'name' ? nameOrder(a,b) : score(a)-score(b)
    || timing(b,now).overdue-timing(a,now).overdue
    || (time(a.due) ?? Infinity)-(time(b.due) ?? Infinity) || nameOrder(a,b));
}
function readRows(hass, config) {
  const states = hass?.states || {};
  const sources = config.entity ? [[config.entity, states[config.entity]]] : Object.entries(states);
  let found = false;
  const rows = [], resources = [], health = [], checks = [];
  for (const [id, state] of sources) {
    if (!id.startsWith('sensor.') || !state || ['unknown','unavailable'].includes(state.state)
        || state.attributes?.schema !== SCHEMA || !Array.isArray(state.attributes.rooms)) continue;
    found = true;
    if (Array.isArray(state.attributes.robot_health)) health.push(...state.attributes.robot_health.filter(r=>r && typeof r.label==='string'));
    checks.push({next:time(state.attributes.next_check),last:time(state.attributes.last_check)});
    if (Array.isArray(state.attributes.resources)) resources.push(...state.attributes.resources.filter(r=>r && typeof r.robot==='string'));
    for (const room of state.attributes.rooms) {
      if (!room || typeof room.name !== 'string' || typeof room.id !== 'string') continue;
      rows.push({...room, source: id, rowId: `${id}:${room.id}`});
    }
  }
  return {found, rows, resources, health, checks};
}

const CSS = `
:host{display:block;--normal:#229768;--overdue:#d34444;--due:#d5a31b;--active:#3887d6;--earliest:#ed8b2f}
ha-card{padding:14px 12px;box-sizing:border-box;color:var(--primary-text-color);overflow:hidden}
.header{font-size:18px;font-weight:600;margin:0 0 8px;line-height:1.3}
.summary,.legend{display:flex;flex-wrap:wrap;gap:5px 12px;font-size:12px;color:var(--secondary-text-color);margin:7px 0}
.summary b{color:var(--primary-text-color)}
.grid{--label-width:clamp(112px,33%,210px);display:grid;grid-template-columns:var(--label-width) minmax(0,1fr);align-items:stretch}
.axis{height:31px;position:relative;margin:0 2px;font-size:10px;color:var(--secondary-text-color)}
.tick{position:absolute;top:0;white-space:nowrap;transform:translateX(-50%);line-height:1.2;text-align:center}
.tick.first{transform:none;text-align:left}.tick.last{transform:translateX(-100%);text-align:right}
.tick.now{font-weight:bold;color:var(--active)}
.room,.chart-cell{border-top:1px solid var(--divider-color,rgba(127,127,127,.23));min-width:0;box-sizing:border-box}
.room{padding:6px 6px 5px 0;display:flex;flex-direction:column;justify-content:center;gap:2px;text-align:left;background:none;color:inherit;font:inherit;border-left:0;border-right:0;border-bottom:0;cursor:pointer}
.room:focus-visible{outline:2px solid var(--primary-color);outline-offset:-2px}
.name{font-size:12px;font-weight:600;line-height:1.25;overflow-wrap:anywhere}
.status{font-size:10px;line-height:1.3;overflow-wrap:anywhere;color:var(--secondary-text-color)}
.status.overdue{color:var(--error-color,#d34444);font-weight:600}
.status.active{color:var(--earliest)}
.status.cleaning{color:var(--active);font-weight:700}
.status.reported_complete{color:var(--normal)}
.status.reported_skipped,.status.review{color:var(--error-color,#d34444);font-weight:600}
.chart-cell{padding:5px 2px 3px;display:flex;flex-direction:column;justify-content:center;gap:3px}
.plot{position:relative;height:19px;border-radius:3px;background:var(--secondary-background-color,rgba(127,127,127,.09));overflow:hidden}
.gridline,.nowline{position:absolute;top:0;bottom:0;border-left:1px solid var(--divider-color,rgba(127,127,127,.25));pointer-events:none}
.nowline{border-left:2px solid var(--active);z-index:5}
.bar{position:absolute;top:4px;height:11px;border-radius:2px;background:var(--normal)}
.bar.overdue{background:var(--overdue)}.bar.paused{opacity:.42}
.marker{position:absolute;top:3px;width:3px;height:13px;border-radius:1px;transform:translateX(-50%);z-index:3;background:var(--normal)}
.marker.due{background:var(--due)}.marker.earliest{background:var(--earliest);width:5px;height:5px;top:1px;transform:translateX(-50%) rotate(45deg)}
.marker.last-cleaning{width:7px;height:7px;border-radius:50%;top:6px;background:var(--primary-text-color)}
.marker.clipped{opacity:.55;outline:1px dashed var(--primary-text-color)}
.times{display:flex;justify-content:space-between;gap:4px;flex-wrap:wrap;font-size:10px;line-height:1.25;color:var(--secondary-text-color)}
.details{grid-column:1/-1;padding:6px 8px 8px;border-top:1px dashed var(--divider-color);font-size:11px;color:var(--secondary-text-color);display:flex;flex-wrap:wrap;gap:4px 14px}
.details span{overflow-wrap:anywhere}.legend{margin-top:12px}.legend i{display:inline-block;width:9px;height:9px;border-radius:2px;margin-right:4px}
.maintenance-section{margin-top:10px;padding-top:8px;border-top:1px solid var(--divider-color)}
.maintenance-title{font-size:12px;font-weight:600;margin:5px 0}.maintenance-section .status{margin:4px 0}
.level-track{height:5px;background:var(--secondary-background-color,rgba(127,127,127,.15));border-radius:4px;overflow:hidden}.level{height:100%;background:var(--normal)}
.note{font-size:10px;color:var(--secondary-text-color);line-height:1.4;margin-top:3px}
@media(max-width:420px){ha-card{padding:10px 8px}.grid{--label-width:clamp(94px,34%,132px)}.tick{font-size:9px}.name{font-size:11px}.times{font-size:9px}.summary,.legend{gap:4px 8px}}
`;
function el(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== undefined) element.textContent = text;
  return element;
}
function add(parent, tag, className, text) {
  const node = el(tag, className, text); parent.append(node); return node;
}
function formatters(locale, zone) {
  const opts = {day:'2-digit', month:'2-digit', hour:'2-digit', minute:'2-digit', hourCycle:'h23'};
  let fmt;
  try { fmt = new Intl.DateTimeFormat(locale, {...opts, timeZone:zone}); }
  catch { fmt = new Intl.DateTimeFormat('en-GB',opts); }
  return value => value === null ? '–' : fmt.format(value);
}
function bar(plot, start, end, range, cls) {
  if (start === null || end === null || end <= start || end <= range.start || start >= range.end) return;
  const left = clamp(position(start,range),0,100), right = clamp(position(end,range),0,100);
  const node = add(plot,'span',`bar ${cls}`);
  node.style.left = `${left}%`; node.style.width = `${right-left}%`;
}
function marker(plot, value, range, cls, label, fmt, text) {
  if (value === null) return;
  const pos = position(value,range);
  const node = add(plot,'span',`marker ${cls}${pos<0||pos>100?' clipped':''}`);
  node.style.left = `${clamp(pos,1,99)}%`;
  node.title = `${label}: ${fmt(value)}${pos<0?' · '+text.earlier:pos>100?' · '+text.later:''}`;
}
function vertical(plot, pos, cls) {
  const node = add(plot,'span',cls); node.style.left = `${pos}%`;
}

class DodenaCleaningCard extends HTMLElement {
  constructor() {
    super(); this.attachShadow({mode:'open'}); this._expanded = new Set();
  }
  static getStubConfig() { return {past_hours:72,future_hours:48,sort:'urgency'}; }
  setConfig(config) { this._config = configFor(config); this.render(); }
  set hass(value) {
    const old = this._hass;
    this._hass = value;
    // HA publishes unrelated state changes frequently. Avoid replacing rows
    // (and keyboard focus) unless the planning sources or locale changed.
    const sources = state => Object.entries(state?.states || {}).filter(([id, entity]) =>
      (this._config?.entity ? id === this._config.entity : entity.attributes?.schema === SCHEMA));
    const before = sources(old), after = sources(value);
    if (!old || old.locale?.language !== value.locale?.language || old.language !== value.language
        || old.config?.time_zone !== value.config?.time_zone || before.length !== after.length
        || before.some(([id, entity], index) => id !== after[index][0] || entity !== after[index][1])) this.render();
  }
  getCardSize() { return Math.max(3, Math.ceil(((this._rowCount || 0)*45+120)/50)); }
  getGridOptions() { return {columns:12, min_columns:4, rows:'auto'}; }
  connectedCallback() {
    if (!this._timer) this._timer = setInterval(()=>this.render(),60000);
    this.render();
  }
  disconnectedCallback() { clearInterval(this._timer); this._timer = null; }
  render() {
    if (!this._config || !this._hass) return;
    const config=this._config, hass=this._hass, now=Date.now();
    const locale=(hass.locale?.language || hass.language || 'en').startsWith('de')?'de':'en';
    const text=TEXT[locale], fmt=formatters(locale,hass.config?.time_zone);
    const {found,rows,resources,health,checks}=readRows(hass,config);
    const measure=(value,unit)=>typeof value==='number' && Number.isFinite(value) && value>=0
      ? `${value.toLocaleString(locale,{maximumFractionDigits:1})} ${unit}` : text.noDate;
    this._rowCount=rows.length;
    const root=this.shadowRoot;
    // All dynamic data is inserted as text, never interpreted as HTML.
    const focusedId=root.activeElement?.dataset?.rowId;
    const style=el('style','',CSS), card=el('ha-card');
    add(card,'div','header',typeof config.title==='string'?config.title:text.title);
    if (!found || !rows.length) {
      add(card,'div','note',found?text.empty:text.noData); root.replaceChildren(style,card); return;
    }
    const counts={normal:0,open:0,overdue:0};
    for (const row of rows) {
      const t=timing(row,now);
      if(t.kind==='normal' && !t.open && !row.paused) counts.normal++;
      if(t.open) counts.open++;
      if(t.kind==='overdue') counts.overdue++;
    }
    const summary=add(card,'div','summary');
    for(const k of ['normal','open','overdue']) {
      const item=add(summary,'span'); add(item,'b','',String(counts[k])); item.append(` ${text[k]}`);
    }
    const upcoming=checks.map(c=>c.next).filter(v=>v!==null);
    const previous=checks.map(c=>c.last).filter(v=>v!==null);
    if(upcoming.length) add(card,'div','note',`${text.nextCheck}: ${fmt(Math.min(...upcoming))}`);
    if(previous.length) add(card,'div','note',`${text.lastCheck}: ${fmt(Math.max(...previous))}`);
    for(const robot of health) {
      if(robot.category==='blocking' || robot.category==='unknown') {
        const reason=text['station_'+robot.station_issue] || (typeof robot.error==='string' && robot.error!=='no_error' ? robot.error : typeof robot.problem_code==='string' ? robot.problem_code : '');
        add(card,'div','status review',`${robot.label}: ${text['health_'+robot.category]}${reason?' · '+reason:''}`);
      }
      if(robot.advisory && Object.hasOwn(text,robot.advisory))
        add(card,'div','status active',`${robot.label}: ${text.health_advisory} · ${text[robot.advisory]}`);
    }
    const range={start:now-config.past_hours*HOUR,end:now+config.future_hours*HOUR};
    const nowPos=position(now,range);
    // Three equally spaced time labels, plus a separate now line in each row.
    const ticks=[0,50,100];
    const grid=add(card,'div','grid'); add(grid,'div');
    const axis=add(grid,'div','axis');
    for(const p of ticks) {
      const node=add(axis,'span',`tick ${p===0?'first':p===100?'last':''}`,fmt(range.start+(range.end-range.start)*p/100));
      node.style.left=`${p}%`;
    }
    const nowLabel=add(axis,'span','tick now',text.now); nowLabel.style.left=`${nowPos}%`; nowLabel.style.top='16px';
    const liveIds=new Set(rows.map(r=>r.rowId));
    for(const key of this._expanded) if(!liveIds.has(key)) this._expanded.delete(key);
    for(const row of ordered(rows,now,config.sort,locale)) {
      const t=timing(row,now), last=time(row.last_cleaning), anchor=time(row.interval_start), earliest=time(row.earliest_start);
      const statuses=[text[t.kind]];
      if(t.kind==='overdue') statuses[0]=`${text.overdue} +${t.overdue.toLocaleString(locale,{maximumFractionDigits:1,minimumFractionDigits:1})} ${text.hours}`;
      const usage=row.usage;
      if(usage && typeof usage==='object') {
        const progress=Object.values(usage.accounts || {}).map(value=>value?.percent).filter(Number.isFinite);
        if(progress.length) statuses.push(`${text.usage}: ${Math.max(...progress).toLocaleString(locale)} %`);
        const usageStatus={unavailable:text.usageUnavailable,partial:text.usagePartial,suspended:text.usageSuspended};
        if(usageStatus[usage.status]) statuses.push(usageStatus[usage.status]);
      }
      if(row.paused) statuses.push(text.paused);
      if(row.pending) statuses.push(text.waiting);
      if(row.immediate) statuses.push(text.immediate);
      if(row.manual_drain) statuses.push(text.manualDrain);
      if(row.activity && text[row.activity]) statuses.push(text[row.activity]);
      if(row.automatic_enabled===false) statuses.push(text.autoOff);
      if(row.last_result==='failed') statuses.push(row.last_result_code==='completion_unconfirmed'?text.unconfirmed:text.failed);
      const blockers=Array.isArray(row.blockers)?row.blockers.filter(v=>typeof v==='string'):[];
      const access = ['open','door_closed','door_sensor_unavailable'].includes(row.door_access)
        ? text[row.door_access === 'open' ? 'door_open' : row.door_access] : null;
      const accessInBlockers = row.pending && ['door_closed','door_sensor_unavailable'].includes(row.door_access)
        && blockers.length > 0;
      if(access && !accessInBlockers && !row.activity) statuses.push(access);
      if(row.activity==='review' && typeof row.review_message==='string') statuses.push(row.review_message);
      else if(blockers.length) statuses.push(`${text.startBlock}: ${blockers[0]}${blockers.length>1?' (+'+(blockers.length-1)+')':''}`);
      else if(row.pending && typeof row.queue_message==='string') statuses.push(row.queue_message);
      const button=add(grid,'button','room'); button.type='button';
      button.setAttribute('aria-expanded',String(this._expanded.has(row.rowId)));
      add(button,'span','name',row.name);
      const activityClass = ['cleaning','reported_complete','reported_skipped','review'].includes(row.activity)
        ? row.activity : row.activity ? 'active' : t.kind==='overdue' ? 'overdue' : '';
      add(button,'span',`status ${activityClass}`,statuses.join(' · '));
      const learning=row.learning;
      if (learning && typeof learning==='object') {
        const values=[];
        if(typeof learning.area==='number' && Number.isFinite(learning.area)) values.push(measure(learning.area,'m²'));
        else if(typeof learning.area_estimate==='number' && Number.isFinite(learning.area_estimate)) values.push(`≈ ${measure(learning.area_estimate,'m²')}`);
        if(typeof learning.minutes==='number' && Number.isFinite(learning.minutes)) values.push(measure(learning.minutes,text.minutes));
        add(button,'span','status learning',values.length?values.join(' · '):text.learning);
      }
      button.addEventListener('click',()=>{
        if(this._expanded.has(row.rowId)) this._expanded.delete(row.rowId); else this._expanded.add(row.rowId);
        this.render();
        // Re-render replaces buttons; restore keyboard focus to the selected row.
        for(const candidate of this.shadowRoot.querySelectorAll('button.room')) {
          if(candidate.dataset.rowId===row.rowId) {candidate.focus();break;}
        }
      });
      button.dataset.rowId=row.rowId;
      const cell=add(grid,'div','chart-cell'), plot=add(cell,'div','plot');
      plot.setAttribute('role','img'); plot.setAttribute('aria-label',`${row.name}: ${text.last} ${fmt(last)}, ${text.next} ${fmt(t.due)}, ${text.earliest} ${fmt(earliest)}. ${statuses.join(', ')}`);
      for(const p of ticks) vertical(plot,p,'gridline');
      bar(plot,anchor,t.due,range,row.paused?'paused':'');
      if(t.due!==null && t.due<now) bar(plot,t.due,now,range,'overdue');
      marker(plot,last,range,'last-cleaning',text.lastMarker,fmt,text);
      marker(plot,t.due,range,'due',text.dueMarker,fmt,text);
      marker(plot,earliest,range,'earliest',text.earliestMarker,fmt,text);
      vertical(plot,nowPos,'nowline');
      const dates=add(cell,'div','times');
      add(dates,'span','',`${text.last}: ${fmt(last)}`);
      add(dates,'span','',`${text.next}: ${fmt(t.due)}`);
      if (earliest !== null) add(dates,'span','',`${text.earliest}: ${fmt(earliest)}`);
      if(this._expanded.has(row.rowId)) {
        const details=add(grid,'div','details');
        for(const [label,value] of [['earliest',earliest],['anchor',anchor],['vacuum',time(row.vacuum_due)],['mop',time(row.mop_due)]]) {
          add(details,'span','',`${text[label]}: ${fmt(value)}`);
        }
        if(usage && typeof usage==='object') {
          add(details,'span','',`${text.maximum}: ${fmt(time(row.maximum_due))}`);
          for(const [task,data] of Object.entries(usage.accounts || {})) {
            if(!['general','vacuum','mop'].includes(task) || !Number.isFinite(data?.percent)) continue;
            const label=task==='general'?text.usage:`${text.usage} · ${text[task]}`;
            add(details,'span','',`${label}: ${data.sessions}/${usage.session_limit} · ${data.radar_minutes}/${usage.radar_minute_limit} ${text.minutes}`);
          }
        }
        if(access && !accessInBlockers) add(details,'span','',access);
        if(blockers.length) add(details,'span','',`${text.startBlock}: ${blockers.join(' · ')}`);
        if(typeof row.last_collection_check==='string') add(details,'span','',`${text.collectionCheck}: ${fmt(time(row.last_collection_check))}`);
        if(row.last_start_issue && typeof row.last_start_issue.message==='string')
          add(details,'span','',`${text.startCheck} (${fmt(time(row.last_start_issue.at))}): ${row.last_start_issue.message}`);
        if(learning && typeof learning==='object') {
          add(details,'span','',`${text.learnedArea}: ${measure(learning.area,'m²')}`);
          if(typeof learning.area_estimate==='number' && Number.isFinite(learning.area_estimate))
            add(details,'span','',`${text.estimatedArea}: ≈ ${measure(learning.area_estimate,'m²')}`);
          if (typeof learning.area_quality === 'string' && Object.hasOwn(text, learning.area_quality))
            add(details,'span','',`${text.areaQuality}: ${text[learning.area_quality]}`);
          add(details,'span','',`${text.configuredArea}: ${measure(learning.configured_area,'m²')}`);
          for(const mode of ['sweeping','mopping','sweeping_and_mopping','mopping_after_sweeping'])
            add(details,'span','',`${text[mode]}: ${measure(learning.durations?.[mode],text.minutes)}`);
          add(details,'span','',`${text.samples}: ${Number.isInteger(learning.samples)?learning.samples:0}`);
          add(details,'span','',`${text.lastSample}: ${fmt(time(learning.last_sample))}`);
          if (typeof learning.issue === 'string' && Object.hasOwn(text, learning.issue))
            add(details,'span','',`${text.learningIssue}: ${text[learning.issue]}`);
        }
      }
    }
    const legend=add(card,'div','legend');
    for(const [key,color] of [['interval','--normal'],['overdue','--overdue'],['dueMarker','--due'],['earliestMarker','--earliest'],['lastMarker','--primary-text-color'],['now','--active']]) {
      const item=add(legend,'span'); const swatch=add(item,'i'); swatch.style.backgroundColor=`var(${color})`; item.append(text[key]);
    }
    add(card,'div','note',text.forecast);
    for(const resource of resources) {
      const channels=resource.detergent_channels || {};
      const replacement=resource.replacement || {};
      const items=Object.entries(replacement).filter(([key,item])=>['main_brush','side_brush','filter','dust_bag'].includes(key) && item && (item.required || (Array.isArray(item.warnings) && item.warnings.length)));
      if(!items.length && !Object.keys(channels).length) continue;
      const section=add(card,'div','maintenance-section');
      const rawName = resource.label || hass.states?.[resource.robot]?.attributes?.friendly_name || resource.robot;
      const name = typeof rawName === 'string' ? rawName : resource.robot;
      const words = name.trim().split(/\s+/);
      const half = words.length / 2;
      const label = Number.isInteger(half) && words.slice(0, half).join(' ').toLocaleLowerCase() === words.slice(half).join(' ').toLocaleLowerCase()
        ? words.slice(0, half).join(' ') : name;
      add(section,'div','maintenance-title',`${text.maintenance} · ${label}`);
      for(const [key,item] of items) add(section,'div',`status ${item.required?'overdue':''}`,`${text[key]}: ${item.required?text.replace:text.check}`);
      if(Object.keys(channels).length) add(section,'div','maintenance-title',text.detergent);
      for(const key of ['detergent_a','detergent_b','detergent_c']) {
        const item=channels[key]; if(!item || typeof item.name!=='string') continue;
        const known=typeof item.percent==='number' && Number.isFinite(item.percent) && item.percent>=0 && item.percent<=100;
        const label=`${item.name}: ${known?measure(item.percent,'%')+' · '+measure(item.remaining_ml,'ml'):text.unknownLevel}`;
        add(section,'div','status',label);
        if(known) { const track=add(section,'div','level-track'); const level=add(track,'div','level'); level.style.width=`${item.percent}%`; }
      }
    }
    root.replaceChildren(style,card);
    if(focusedId) for(const candidate of root.querySelectorAll('button.room')) {
      if(candidate.dataset.rowId===focusedId) {candidate.focus({preventScroll:true});break;}
    }
  }
}
if (!customElements.get('dodena-cleaning-card')) customElements.define('dodena-cleaning-card',DodenaCleaningCard);
window.customCards=window.customCards||[];
if(!window.customCards.some(card=>card.type==='dodena-cleaning-card')) window.customCards.push({
  type:'dodena-cleaning-card',name:'DODENA KATHARCH – Cleaning plan',description:'Compact room cleaning timeline',preview:true,
});
