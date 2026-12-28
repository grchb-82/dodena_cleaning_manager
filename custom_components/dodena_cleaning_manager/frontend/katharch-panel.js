/* Native Home Assistant panel for DODENA KATHARCH. No additional backend API. */
import '/dodena_cleaning_manager/dodena-cleaning-card.js?v=0.3.0-katharch';
import {mapChoices,renderMap} from '/dodena_cleaning_manager/katharch-map.js?v=0.3.0';
import {accessDraft,renderAccess} from '/dodena_cleaning_manager/katharch-access.js?v=0.3.0';

const DOMAIN = 'dodena_cleaning_manager';
const ASSETS = '/dodena_cleaning_manager';
const REVISION = '0.3.0-katharch';
const SCHEMA = 'dodena_cleaning_plan_v1';
const NAVIGATION = [
  ['overview', 'mdi:view-dashboard-outline'],
  ['rooms', 'mdi:floor-plan'],
  ['map', 'mdi:map-outline'],
  ['planning', 'mdi:chart-gantt'],
  ['maintenance', 'mdi:tools'],
  ['settings', 'mdi:cog-outline'],
];
const TEXT = {
  de: {
    overview:'Übersicht', rooms:'Räume', map:'Karte', planning:'Reinigungsplanung', maintenance:'Wartung',
    settings:'Einstellungen', menu:'Home-Assistant-Menü öffnen', roomCount:'Räume',
    waiting:'Wartende Aufträge', cleaning:'Wird gerade gereinigt', doorBlocked:'Türgesperrte Aufträge',
    current:'Aktive Reinigungsaufträge', jobs:'Offene Reinigungsaufträge', noActive:'Keine aktive Reinigung.',
    noWaiting:'Keine offenen Aufträge.', showRooms:'Räume öffnen', showPlan:'Planung öffnen',
    live:'Live', next:'Nächste automatische Prüfung', previous:'Letzte automatische Prüfung',
    noData:'Reinigungsplanung nicht verfügbar. Prüfe, ob die Integration und der Planungssensor aktiv sind.',
    noRooms:'Noch keine Räume konfiguriert.', noResources:'Keine Ressourcenüberwachung konfiguriert.', noAlerts:'Keine Wartungswarnungen gemeldet.',
    noRobots:'Keine Roboterdaten verfügbar.', unknown:'Unbekannt', last:'Letzte Reinigung',
    due:'Fällig', earliest:'Zeitlich frühestens', door:'Türfreigabe', status:'Status',
    unconfigured:'Nicht konfiguriert', open:'Offen', door_closed:'Tür geschlossen',
    door_sensor_unavailable:'Türsensor nicht verfügbar', paused:'Pausiert', idle:'Keine Anfrage',
    pending:'Wartet', active:'Im Sammelauftrag', station:'Stationsaktivität',
    review:'Prüfung nötig', reported_complete:'Raumabschluss gemeldet',
    reported_skipped:'Überspringen gemeldet', interrupting:'Wiederherstellung',
    immediate:'Sofortauftrag vorgemerkt', request:'Reinigung anfordern',
    start:'Jetzt reinigen', cancel:'Auftrag stornieren', working:'Anfrage wird übermittelt …',
    accepted:'Anfrage übermittelt. Der Live-Status zeigt die weitere Verarbeitung.',
    failed:'Anfrage fehlgeschlagen.', notAllowed:'Aktion nicht verfügbar; bitte Integration und Berechtigungen prüfen.',
    confirmStart:'Priorisierte Reinigung anfordern? Laufende Aufträge werden zuerst vollständig abgeschlossen.',
    confirmCancel:'Wartenden Auftrag stornieren? Eine bereits laufende Reinigung wird dadurch nicht gestoppt.',
    adminOnly:'Reinigungsaktionen und Konfiguration stehen Administratoren zur Verfügung.',
    trustedOnly:'Die Planung ist sichtbar. Für Reinigungsaktionen muss der zugehörige Planungssensor eindeutig registriert sein. Lade die Integration neu.',
    normal:'Kein Betriebsfehler gemeldet', advisory:'Wartungshinweis', blocking:'Betriebsstörung',
    clean_mop_pad:'Wischpad / Waschbrett reinigen', clean_water:'Frischwassertank prüfen',
    dirty_water:'Schmutzwassertank prüfen', low_water_warning:'Wasserversorgung prüfen',
    dust_bag_status:'Staubbeutel prüfen', detergent:'Reinigungsmittel',
    main_brush:'Hauptbürste', side_brush:'Seitenbürste', filter:'Filter', dust_bag:'Staubbeutel',
    replacement:'Austausch erforderlich', check:'Prüfen', resources:'Ressourcen',
    accessSettings:'Türfreigabe und NFC', doorSensors:'Türkontakte', doorHint:'Alle ausgewählten Kontakte müssen offen sein. Keine Auswahl deaktiviert die Türprüfung.',
    filterSensors:'Binärsensoren suchen', regularTag:'NFC / RFID: Reguläre Reinigung', priorityTag:'NFC / RFID: Priorisierte Reinigung',
    tagHint:'Optionale Home-Assistant-Tag-IDs. Ein Tag darf nur einer Funktion zugeordnet sein. Laufende Reinigung wird nie unterbrochen.',
    damagedAccess:'Ungültige bisherige Einstellungen. Bitte Zuordnung korrigieren.', back:'Zurück', save:'Speichern', saved:'Raumeinstellungen gespeichert.',
    selectMap:'Karte auswählen', liveMap:'Live-Karte', floor:'Etage', noMap:'Keine zugängliche Dreame-Karte gefunden.',
    noMapImage:'Kartenbild nicht verfügbar.', noMapMatch:'Keine eindeutige Raumzuordnung zu dieser Karte.',
    liveMapHint:'Roboterposition und Fahrspur stammen aus der Dreame-Kamera. Statusmarker nur bei eindeutig kalibrierten Räumen.',
    savedMapHint:'Gespeicherte Etagenkarte. Keine Live-Position auf dieser Karte.',
    usage:'Nutzung', maximum:'Maximal fällig', general:'Gesamt', vacuum:'Saugen', mop:'Wischen',
    usageAvailable:'Erfassung aktiv', usagePartial:'Sensoren teilweise verfügbar', usageUnavailable:'Sensoren nicht nutzbar – Maximalintervall', usageSuspended:'Erfassung während Roboterbetrieb pausiert',
    configure:'Integration konfigurieren', configHint:'Raumzuordnung, Intervalle, Nutzungssensoren, Reinigungsprofile, Sammeloptimierung und Wartungsparameter werden im nativen Integrationsdialog verwaltet. Türkontakte und NFC-Tags lassen sich unter Räume bearbeiten.',
  },
  en: {
    overview:'Overview', rooms:'Rooms', map:'Map', planning:'Cleaning plan', maintenance:'Maintenance',
    settings:'Settings', menu:'Open Home Assistant menu', roomCount:'Rooms',
    waiting:'Queued requests', cleaning:'Cleaning now', doorBlocked:'Door-blocked requests',
    current:'Active cleaning batches', jobs:'Pending cleaning requests', noActive:'No active cleaning.',
    noWaiting:'No pending requests.', showRooms:'Open rooms', showPlan:'Open plan',
    live:'Live', next:'Next automatic check', previous:'Last automatic check',
    noData:'Cleaning data unavailable. Check that the integration and its planning sensor are active.',
    noRooms:'No rooms configured yet.', noResources:'No resource monitoring configured.', noAlerts:'No maintenance warnings reported.',
    noRobots:'No robot data available.', unknown:'Unknown', last:'Last cleaning',
    due:'Due', earliest:'Earliest calendar slot', door:'Door access', status:'Status',
    unconfigured:'Not configured', open:'Open', door_closed:'Door closed',
    door_sensor_unavailable:'Door sensor unavailable', paused:'Paused', idle:'No request',
    pending:'Waiting', active:'In active batch', station:'Station activity',
    review:'Review required', reported_complete:'Room completion reported',
    reported_skipped:'Room skip reported', interrupting:'Recovery',
    immediate:'Priority request queued', request:'Request cleaning',
    start:'Clean now', cancel:'Cancel request', working:'Submitting request …',
    accepted:'Request submitted. The live status shows further processing.',
    failed:'Request failed.', notAllowed:'Action unavailable; check the integration and permissions.',
    confirmStart:'Request priority cleaning? Ongoing cleaning will finish first.',
    confirmCancel:'Cancel the queued request? This will not stop an already running cleaning.',
    adminOnly:'Cleaning actions and configuration are available to administrators.',
    trustedOnly:'The plan is visible. Cleaning actions require an unambiguous registered planning sensor. Reload the integration.',
    normal:'No operational fault reported', advisory:'Maintenance advisory', blocking:'Operational problem',
    clean_mop_pad:'Clean mop pad / washboard', clean_water:'Check clean water tank',
    dirty_water:'Check dirty water tank', low_water_warning:'Check water supply',
    dust_bag_status:'Check dust bag', detergent:'Detergent',
    main_brush:'Main brush', side_brush:'Side brush', filter:'Filter', dust_bag:'Dust bag',
    replacement:'Replacement required', check:'Check', resources:'Resources',
    accessSettings:'Door access and NFC', doorSensors:'Door contacts', doorHint:'All selected contacts must report open. No selection disables the door gate.',
    filterSensors:'Search binary sensors', regularTag:'NFC / RFID: Regular cleaning', priorityTag:'NFC / RFID: Priority cleaning',
    tagHint:'Optional Home Assistant tag IDs. Each tag must have one assignment. Ongoing cleaning is never interrupted.',
    damagedAccess:'Invalid stored settings. Please correct the assignment.', back:'Back', save:'Save', saved:'Room settings saved.',
    selectMap:'Select map', liveMap:'Live map', floor:'Floor', noMap:'No accessible Dreame map found.',
    noMapImage:'Map image unavailable.', noMapMatch:'No verified room assignment for this map.',
    liveMapHint:'Robot position and path come from the Dreame camera. Status markers require verified room calibration.',
    savedMapHint:'Saved floor map. It does not show a live robot position.',
    usage:'Usage', maximum:'Maximum due date', general:'Overall', vacuum:'Vacuum', mop:'Mop',
    usageAvailable:'Tracking active', usagePartial:'Some sensors unavailable', usageUnavailable:'Sensors unavailable – maximum interval', usageSuspended:'Tracking paused during robot operation',
    configure:'Configure integration', configHint:'Room mapping, intervals, usage sensors, cleaning profiles, batch optimization and maintenance settings are managed in the native integration options. Edit door contacts and NFC tags under Rooms.',
  },
};
const BLOCKED = new Set(['door_closed','door_sensor_unavailable']);
const ACTIONS = Object.freeze({request:'request_cleaning', start:'clean_room_now', cancel:'cancel_request'});

function node(tag, className='', text) {
  const result = document.createElement(tag);
  if(className) result.className=className;
  if(text!==undefined) result.textContent=String(text);
  return result;
}
function add(parent, tag, className='', text) {
  const result=node(tag,className,text);
  parent.append(result);
  return result;
}
function icon(name) {
  const element=node('ha-icon');
  element.setAttribute('icon',name);
  element.setAttribute('aria-hidden','true');
  return element;
}
function language(hass) {
  return String(hass?.locale?.language || hass?.language || 'en').toLowerCase().startsWith('de')?'de':'en';
}
function validPlan(state) {
  return state && !['unknown','unavailable'].includes(state.state)
    && state.attributes?.schema===SCHEMA && Array.isArray(state.attributes.rooms);
}
function planSource(hass, configured) {
  const states=hass?.states || {};
  const safeId=typeof configured==='string' && /^sensor\.[a-z0-9_]+$/.test(configured);
  if(safeId && validPlan(states[configured])) {
    return {id:configured,state:states[configured],trusted:true};
  }
  // Recover the read-only view after a registry rename, but do not grant
  // cleaning commands from a sensor that was not bound by the integration.
  const matches=Object.entries(states).filter(([id,value])=>id.startsWith('sensor.') && validPlan(value));
  return matches.length===1 ? {id:matches[0][0],state:matches[0][1],trusted:false} : null;
}
function roomRows(source) {
  const raw=source?.state.attributes.rooms || [];
  const counts=new Map();
  for(const row of raw) if(row && typeof row.id==='string' && row.id && typeof row.name==='string')
    counts.set(row.id,(counts.get(row.id)||0)+1);
  return raw.filter(row=>row && counts.get(row.id)===1 && typeof row.name==='string');
}
function rowStatus(row,t) {
  if(typeof row.activity==='string' && Object.hasOwn(t,row.activity)) return t[row.activity];
  if(row.paused===true) return t.paused;
  if(row.pending===true || row.immediate===true) {
    if(row.immediate===true && row.queue_status==='priority_start_failed' &&
      typeof row.queue_message==='string' && row.queue_message) return row.queue_message;
    if(BLOCKED.has(row.door_access)) return t[row.door_access];
    if(row.immediate===true) return t.immediate;
    return typeof row.queue_message==='string' && row.queue_message ? row.queue_message : t.pending;
  }
  return t.idle;
}
function statusClass(row) {
  if(row.activity==='cleaning') return 'running';
  if(row.activity==='review' || row.queue_status==='priority_start_failed' ||
    ((row.pending===true || row.immediate===true) && BLOCKED.has(row.door_access))) return 'alarm';
  return '';
}
function dateLabel(value,hass,locale) {
  if(typeof value!=='string' || !Number.isFinite(Date.parse(value))) return '—';
  const date=new Date(value);
  let options={dateStyle:'short',timeStyle:'short'};
  if(typeof hass?.config?.time_zone==='string') options.timeZone=hass.config.time_zone;
  try {return new Intl.DateTimeFormat(locale,options).format(date);}
  catch {return new Intl.DateTimeFormat(locale,{dateStyle:'short',timeStyle:'short'}).format(date);}
}
function actionAvailable(row,action) {
  if(!row) return false;
  if(action==='cancel') return row.pending===true || row.immediate===true;
  if(action==='request') return !row.paused && !row.activity && !row.pending && !row.immediate;
  if(action==='start') return !row.paused && !row.activity &&
    (!row.immediate || row.queue_status==='priority_start_failed');
  return false;
}

class KatharchPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({mode:'open'});
    this._page='overview';
    this._feedback=null;
    this._busy=false;
    this._editor=null;
    this._mapEntity=null;
  }
  set panel(value) {this._panel=value;this.sync(true);}
  set hass(value) {this._hass=value;this.sync();}
  set narrow(value) {this.toggleAttribute('narrow', Boolean(value));}
  connectedCallback() {this.sync(true);}
  get source() {return planSource(this._hass,this._panel?.config?.plan_entity);}
  get text() {return TEXT[language(this._hass)];}
  get admin() {return this._hass?.user?.is_admin===true;}

  buildShell() {
    const stylesheet=node('link');
    stylesheet.rel='stylesheet';
    stylesheet.href=ASSETS+'/katharch-panel.css?v='+REVISION;
    const header=node('header','header');
    this._menu=add(header,'button','menu');
    this._menu.type='button';
    this._menu.append(icon('mdi:menu'));
    this._menu.addEventListener('click',()=>this.dispatchEvent(new Event('hass-toggle-menu',{bubbles:true,composed:true})));
    this._logo=add(header,'img','robot-logo');
    this._logo.alt='';
    const brand=add(header,'div','brand');
    const mark=add(brand,'div','wordmark');
    add(mark,'span','','DODENA'); add(mark,'strong','','KATHARCH');
    add(brand,'div','version','v0.3.0');
    const layout=node('div','layout');
    this._nav=add(layout,'nav','nav');
    this._content=add(layout,'main','content');
    this._notice=add(this._content,'div','status-bar');
    this._message=add(this._content,'div','feedback');
    this._message.setAttribute('aria-live','polite');
    this._body=add(this._content,'div','body');
    this.shadowRoot.replaceChildren(stylesheet,header,layout);
  }

  navigate(page) {
    if(!NAVIGATION.some(([key])=>key===page)) return;
    if(this._editor?.saving) return;
    this._page=page;
    this._editor=null;
    this._card=null;
    this.sync(true);
  }

  sync(force=false) {
    if(!this.isConnected) return;
    if(!this._body) this.buildShell();
    const source=this.source, lang=language(this._hass);
    const dark=this._hass?.themes?.darkMode===true;
    const cameras=this._page==='map'?mapChoices(source,this._hass).flatMap(item=>[item.state,this._hass.states[item.robot]]):[];
    const mapsChanged=cameras.length!==(this._previous?.cameras?.length||0)
      || cameras.some((state,index)=>state!==this._previous?.cameras?.[index]);
    const editorRetained=this._editor && this.admin && source?.trusted
      && source.id===this._editor.sourceId && roomRows(source).some(row=>row.id===this._editor.key);
    if(this._editor && !editorRetained) this._editor=null;
    const keepEditor=editorRetained && !force && this._previous?.lang===lang;
    const changed=force || mapsChanged || this._previous?.state!==source?.state || this._previous?.id!==source?.id
      || this._previous?.trusted!==source?.trusted || this._previous?.lang!==lang
      || this._previous?.admin!==this.admin || this._previous?.dark!==dark
      || this._previous?.zone!==this._hass?.config?.time_zone;
    this._previous={state:source?.state,id:source?.id,trusted:source?.trusted,lang,
      admin:this.admin,dark,zone:this._hass?.config?.time_zone,cameras};
    if(!changed) return;
    this.toggleAttribute('dark',dark);
    this._logo.src=ASSETS+'/brand/'+(dark?'dark_icon.png':'icon.png');
    this._menu.setAttribute('aria-label',this.text.menu);
    const focused=this.shadowRoot.activeElement?.dataset?.focus;
    this.renderNav();
    this.renderNotice(source);
    this.renderFeedback();
    if(keepEditor) return;
    if(this._page==='planning') this.renderPlan(source);
    else {
      this._card=null;
      this._body.replaceChildren();
      add(this._body,'h1','',this.text[this._page]);
      if(this._page==='overview') this.renderOverview(source);
      if(this._page==='rooms') this.renderRooms(source);
      if(this._page==='map') this.renderMapPage(source);
      if(this._page==='maintenance') this.renderMaintenance(source);
      if(this._page==='settings') this.renderSettings();
    }
    if(focused) {
      for(const element of this.shadowRoot.querySelectorAll('[data-focus]'))
        if(element.dataset.focus===focused && !element.disabled) {element.focus({preventScroll:true});break;}
    }
  }

  renderNav() {
    this._nav.replaceChildren();
    for(const [page,glyph] of NAVIGATION) {
      const button=add(this._nav,'button');
      button.type='button';
      button.dataset.focus='nav-'+page;
      if(page===this._page) button.setAttribute('aria-current','page');
      button.append(icon(glyph),node('span','',this.text[page]));
      button.addEventListener('click',()=>this.navigate(page));
    }
  }

  renderNotice(source) {
    this._notice.replaceChildren();
    if(!source) {add(this._notice,'span','',this.text.noData);return;}
    add(this._notice,'strong','',this.text.live);
    const data=source.state.attributes;
    add(this._notice,'span','',this.text.next+': '+dateLabel(data.next_check,this._hass,language(this._hass)));
    add(this._notice,'span','',this.text.previous+': '+dateLabel(data.last_check,this._hass,language(this._hass)));
  }

  renderFeedback() {
    this._message.textContent=this._feedback?.text || '';
    this._message.className='feedback'+(this._feedback?.error?' error':'');
  }

  section(parent,title) {
    const section=add(parent,'section','section');
    add(section,'h2','',title);
    return section;
  }

  navButton(parent,page,label) {
    const button=add(parent,'button','action',label);
    button.type='button';
    button.addEventListener('click',()=>this.navigate(page));
    return button;
  }

  roomLine(parent,row) {
    const line=add(parent,'div','list-row');
    const info=add(line,'div','row-info');
    add(info,'h3','',row.name);
    if(row.pending===true && Array.isArray(row.blockers)) {
      const reasons=row.blockers.filter(value=>typeof value==='string');
      if(reasons.length) add(info,'p','',reasons.join(' · '));
    }
    if(row.queue_status==='priority_start_failed' && typeof row.last_start_issue?.message==='string')
      add(info,'p','',row.last_start_issue.message);
    add(line,'span','pill '+statusClass(row),rowStatus(row,this.text));
  }

  renderOverview(source) {
    const t=this.text, rows=roomRows(source);
    const waiting=rows.filter(row=>row.pending===true || row.immediate===true);
    const active=rows.filter(row=>typeof row.activity==='string' && row.activity);
    const counts=[rows.length,waiting.length,active.filter(row=>row.activity==='cleaning').length,
      waiting.filter(row=>BLOCKED.has(row.door_access)).length];
    const metrics=add(this._body,'div','metrics');
    [t.roomCount,t.waiting,t.cleaning,t.doorBlocked].forEach((label,index)=>{
      const tile=add(metrics,'div','metric');
      add(tile,'strong','',source?counts[index]:'—');
      add(tile,'span','',label);
    });
    if(!source) return;
    if(!rows.length) {add(this._body,'p','empty',t.noRooms);return;}
    const split=add(this._body,'div','split');
    const current=this.section(split,t.current);
    if(active.length) active.forEach(row=>this.roomLine(current,row));
    else add(current,'p','empty',t.noActive);
    const queued=this.section(split,t.jobs);
    if(waiting.length) waiting.forEach(row=>this.roomLine(queued,row));
    else add(queued,'p','empty',t.noWaiting);
    const actions=add(this._body,'div','actions');
    this.navButton(actions,'rooms',t.showRooms);
    this.navButton(actions,'planning',t.showPlan);
    this.navButton(actions,'map',t.map);
  }

  renderRooms(source) {
    const t=this.text, rows=roomRows(source);
    if(!source) return;
    if(this._editor) {
      renderAccess(this._body,this._editor,this._hass,t,()=>this.saveAccess(),()=>{this._editor=null;this.sync(true);});
      return;
    }
    if(!rows.length) {add(this._body,'p','empty',t.noRooms);return;}
    if(!this.admin) add(this._body,'p','muted',t.adminOnly);
    else if(!source.trusted) add(this._body,'p','muted',t.trustedOnly);
    const grid=add(this._body,'div','room-grid');
    for(const row of [...rows].sort((a,b)=>a.name.localeCompare(b.name,language(this._hass)))) {
      const card=add(grid,'section','section room-card');
      const heading=add(card,'div','room-head');
      add(heading,'h2','',row.name);
      add(heading,'span','pill '+statusClass(row),rowStatus(row,t));
      const facts=add(card,'dl','facts');
      for(const [label,value] of [
        [t.last,dateLabel(row.last_cleaning,this._hass,language(this._hass))],
        [t.due,dateLabel(row.due,this._hass,language(this._hass))],
        [t.earliest,dateLabel(row.earliest_start,this._hass,language(this._hass))],
        [t.door,Object.hasOwn(t,row.door_access)?t[row.door_access]:t.unknown],
      ]) {add(facts,'dt','',label);add(facts,'dd','',value);}
      if(row.usage && typeof row.usage==='object') {
        const usage=row.usage;
        const status={available:t.usageAvailable,partial:t.usagePartial,unavailable:t.usageUnavailable,suspended:t.usageSuspended};
        add(facts,'dt','',t.maximum);
        add(facts,'dd','',dateLabel(row.maximum_due,this._hass,language(this._hass)));
        for(const [task,data] of Object.entries(usage.accounts || {})) {
          if(!['general','vacuum','mop'].includes(task) || !Number.isFinite(data?.percent)) continue;
          add(facts,'dt','',t.usage+' · '+t[task]);
          add(facts,'dd','',data.percent.toLocaleString(language(this._hass))+' %');
        }
        add(card,'p','muted',status[usage.status] || t.unknown);
      }
      const reasons=Array.isArray(row.blockers)?row.blockers.filter(v=>typeof v==='string'):[];
      if(reasons.length) add(card,'p','muted',reasons.join(' · '));
      if(row.queue_status==='priority_start_failed' && typeof row.last_start_issue?.message==='string')
        add(card,'p','muted',row.last_start_issue.message);
      if(this.admin && source.trusted) {
        const actions=add(card,'div','actions');
        for(const action of ['request','start','cancel']) {
          const button=add(actions,'button','action'+(action==='start'?' primary':''),t[action]);
          button.type='button';button.dataset.focus=row.id+'-'+action;
          button.disabled=this._busy || !actionAvailable(row,action);
          button.addEventListener('click',()=>this.runAction(row.id,action));
        }
        const edit=add(actions,'button','action',t.accessSettings);
        edit.type='button';edit.disabled=this._busy;
        edit.addEventListener('click',()=>this.openAccess(row));
      }
    }
  }

  renderMapPage(source) {
    renderMap(this._body,source,this._hass,roomRows(source),this.text,this._mapEntity,
      entity=>{this._mapEntity=entity;this.sync(true);},rowStatus);
  }

  accessAllowed(key) {
    return this.admin && this.source?.trusted && roomRows(this.source).some(row=>row.id===key);
  }

  async openAccess(row) {
    if(!this.accessAllowed(row.id)||this._busy||this._editor) return;
    const editor={key:row.id,name:row.name,sourceId:this.source.id,loading:true};
    this._editor=editor;this.sync(true);
    try {
      const data=await this._hass.callWS({type:DOMAIN+'/room_access/get',room:row.id});
      if(this._editor!==editor||!this.accessAllowed(row.id)) return;
      editor.draft=accessDraft(data);
    } catch(error) {
      editor.error=this.text.failed+' '+String(error?.message||'').slice(0,240);
    } finally {editor.loading=false;if(this._editor===editor)this.sync(true);}
  }

  async saveAccess() {
    const editor=this._editor;
    if(!editor?.draft||editor.saving||!this.accessAllowed(editor.key)) return;
    const draft=editor.draft;
    editor.saving=true;editor.error=null;this.sync(true);
    try {
      await this._hass.callWS({type:DOMAIN+'/room_access/set',room:editor.key,revision:draft.revision,
        door_sensors:[...draft.doors],request_tag:draft.request_tag.trim(),priority_tag:draft.priority_tag.trim()});
      if(this._editor===editor) {
        this._editor=null;this._feedback={text:this.text.saved};
      }
    } catch(error) {
      editor.error=this.text.failed+' '+String(error?.message||'').slice(0,240);
    } finally {editor.saving=false;this.sync(true);}
  }

  async runAction(key,action) {
    if(!Object.hasOwn(ACTIONS,action) || this._busy) return;
    const permitted=()=>{
      const source=this.source;
      return this.admin && source?.trusted && actionAvailable(roomRows(source).find(row=>row.id===key),action);
    };
    if(!permitted()) {this._feedback={text:this.text.notAllowed,error:true};this.renderFeedback();return;}
    if(action==='start' && !window.confirm(this.text.confirmStart)) return;
    if(action==='cancel' && !window.confirm(this.text.confirmCancel)) return;
    if(!permitted()) {this._feedback={text:this.text.notAllowed,error:true};this.renderFeedback();return;}
    this._busy=true;this._feedback={text:this.text.working};this.sync(true);
    try {
      const data=action==='request'?{room:key,urgent:false}:{room:key};
      await this._hass.callService(DOMAIN,ACTIONS[action],data);
      this._feedback={text:this.text.accepted};
    } catch (error) {
      const message=typeof error?.message==='string'?error.message.slice(0,240):'';
      this._feedback={text:this.text.failed+(message?' '+message:''),error:true};
    } finally {this._busy=false;this.sync(true);}
  }

  renderPlan(source) {
    if(!this._card || this._cardSource!==source?.id) {
      this._body.replaceChildren();
      this._cardSource=source?.id;
      if(!source) {this._card=null;return;}
      this._card=node('dodena-cleaning-card','plan');
      this._card.setConfig({entity:source.id,past_hours:72,future_hours:48,sort:'urgency'});
      this._body.append(this._card);
    }
    if(this._card) this._card.hass=this._hass;
  }

  renderMaintenance(source) {
    if(!source) return;
    const t=this.text, data=source.state.attributes;
    const robots=Array.isArray(data.robot_health)?data.robot_health:[];
    const healthSection=this.section(this._body,t.maintenance);
    for(const robot of robots) {
      if(!robot || typeof robot.label!=='string') continue;
      const line=add(healthSection,'div','list-row');
      const info=add(line,'div','row-info');
      add(info,'h3','',robot.label);
      for(const code of [robot.station_issue,robot.advisory]) {
        if(typeof code==='string' && code) add(info,'p','',Object.hasOwn(t,code)?t[code]:code);
      }
      if(robot.category==='blocking' && !robot.station_issue && typeof robot.error==='string' && robot.error!=='no_error')
        add(info,'p','',robot.error);
      const category=['normal','advisory','blocking','unknown'].includes(robot.category)?robot.category:'unknown';
      add(line,'span','pill '+(category==='blocking'?'alarm':category==='normal'?'good':''),t[category]);
    }
    if(!healthSection.querySelector('.list-row')) add(healthSection,'p','empty',t.noRobots);
    const resources=Array.isArray(data.resources)?data.resources:[];
    if(!resources.length) {const section=this.section(this._body,t.resources);add(section,'p','empty',t.noResources);return;}
    for(const resource of resources) {
      if(!resource || typeof resource.label!=='string') continue;
      const section=this.section(this._body,resource.label+' · '+t.resources);
      for(const key of ['main_brush','side_brush','filter','dust_bag']) {
        const item=resource.replacement?.[key];
        if(!item || !(item.required===true || (Array.isArray(item.warnings) && item.warnings.length))) continue;
        const line=add(section,'div','list-row');
        add(line,'span','',t[key]);
        add(line,'span','pill '+(item.required===true?'alarm':''),item.required===true?t.replacement:t.check);
      }
      if(!section.querySelector('.list-row')) add(section,'p','empty',t.noAlerts);
      for(const key of ['detergent_a','detergent_b','detergent_c']) {
        const item=resource.detergent_channels?.[key];
        if(!item || typeof item.name!=='string') continue;
        const known=typeof item.percent==='number' && Number.isFinite(item.percent) && item.percent>=0 && item.percent<=100;
        const line=add(section,'div','list-row');
        add(line,'span','',item.name);
        add(line,'span','pill',known?item.percent.toLocaleString(language(this._hass),{maximumFractionDigits:1})+' %':t.unknown);
        if(known) {const meter=add(section,'progress');meter.max=100;meter.value=item.percent;meter.setAttribute('aria-label',item.name);}
      }
    }
  }

  renderSettings() {
    const t=this.text;
    const section=this.section(this._body,t.configure);
    add(section,'p','muted',this.admin?t.configHint:t.adminOnly);
    if(this.admin) {
      const link=add(section,'a','action primary',t.configure);
      link.href='/config/integrations/integration/'+DOMAIN;
    }
  }
}

if(!customElements.get('dodena-katharch-panel')) customElements.define('dodena-katharch-panel',KatharchPanel);
