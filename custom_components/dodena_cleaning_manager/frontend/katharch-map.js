/* Read-only map rendering. Dreame remains the source of the map and its geometry. */
const CAMERA_ID = /^camera\.[a-z0-9_]+$/;
const VACUUM_ID = /^vacuum\.[a-z0-9_]+$/;

function element(tag, className='', text) {
  const node=document.createElement(tag);
  if(className) node.className=className;
  if(text!==undefined) node.textContent=String(text);
  return node;
}

export function mapChoices(source, hass) {
  if(!source?.trusted) return [];
  const data=source.state.attributes;
  const raw=Array.isArray(data.map_cameras)?data.map_cameras:[];
  const labels=new Map((Array.isArray(data.robot_health)?data.robot_health:[])
    .filter(row=>row && typeof row.robot==='string' && typeof row.label==='string')
    .map(row=>[row.robot,row.label]));
  const seen=new Set(), result=[];
  for(const item of raw) {
    if(!item || !CAMERA_ID.test(item.entity) || !VACUUM_ID.test(item.robot)
        || !Number.isSafeInteger(item.index) || item.index<0 || seen.has(item.entity)) continue;
    const state=hass?.states?.[item.entity];
    if(!state) continue; // Only entities visible to the signed-in HA user.
    seen.add(item.entity);
    const attrs=state.attributes || {};
    const mapName=attrs.custom_name || attrs.map_name;
    result.push({...item,state,label:labels.get(item.robot)||item.robot,
      mapName:typeof mapName==='string'?mapName:''});
  }
  return result;
}

export function cameraPicture(choice) {
  const path=choice?.state.attributes?.entity_picture;
  if(!choice || !CAMERA_ID.test(choice.entity)
      || ['unknown','unavailable'].includes(choice.state.state) || typeof path!=='string') return null;
  // Accept only this camera's local HA proxy (never a third-party image URL).
  const prefix='/api/camera_proxy/'+choice.entity+'?';
  return path.startsWith(prefix) && /^[A-Za-z0-9_=&.%+-]+$/.test(path.slice(prefix.length))
    ? path : null;
}

export function floorIdentity(choice,hass) {
  const attrs=choice.state.attributes || {};
  const numeric=value=>Number.isSafeInteger(value)&&value>0;
  if(choice.index!==0) return numeric(attrs.map_id)?attrs.map_id:null;
  const selected=hass?.states?.[choice.robot]?.attributes?.selected_map_id;
  // Live map IDs can differ from their saved floor ID. Require positive
  // agreement with the robot's selected map before labeling segments.
  const floor=numeric(attrs.saved_map_id)?attrs.saved_map_id:attrs.map_id;
  return numeric(selected) && selected===floor
    ? selected:null;
}

export function matchingRooms(rows,choice,hass) {
  const floor=floorIdentity(choice,hass);
  if(floor===null) return [];
  const result=[];
  for(const row of rows) {
    const matches=(Array.isArray(row.map_assignments)?row.map_assignments:[]).filter(
      m=>m && m.vacuum===choice.robot && m.map_id===floor && Number.isSafeInteger(m.segment) && m.segment>0);
    if(matches.length===1) {
      const assignment=row.activity_assignment;
      const sameRun=assignment?.vacuum===choice.robot && assignment.map_id===floor;
      result.push({row:row.activity&&!sameRun?{...row,activity:null}:row,segment:matches[0].segment});
    }
  }
  const counts=new Map();
  for(const {segment} of result) counts.set(segment,(counts.get(segment)||0)+1);
  return result.filter(({segment})=>counts.get(segment)===1);
}

function point(p) {return p && Number.isFinite(p.x) && Number.isFinite(p.y);}
export function projectedPoint(points,position,width,height) {
  if(!Array.isArray(points)||points.length!==3||!point(position)
      || !Number.isFinite(width)||!Number.isFinite(height)||width<=0||height<=0
      || points.some(p=>!point(p?.vacuum)||!point(p?.map))) return null;
  const [a,b,c]=points, u=b.vacuum.x-a.vacuum.x, v=b.vacuum.y-a.vacuum.y,
    w=c.vacuum.x-a.vacuum.x, z=c.vacuum.y-a.vacuum.y;
  const determinant=u*z-v*w;
  if(!Number.isFinite(determinant)||Math.abs(determinant)<1e-8) return null;
  const dx=position.x-a.vacuum.x, dy=position.y-a.vacuum.y;
  const s=(dx*z-dy*w)/determinant, t=(u*dy-v*dx)/determinant;
  const x=a.map.x+s*(b.map.x-a.map.x)+t*(c.map.x-a.map.x);
  const y=a.map.y+s*(b.map.y-a.map.y)+t*(c.map.y-a.map.y);
  if(!Number.isFinite(x)||!Number.isFinite(y)||x<0||y<0||x>width||y>height) return null;
  return {x:x/width*100,y:y/height*100};
}

function markerKind(row) {
  if(row.activity==='cleaning') return 'running';
  if(['door_closed','door_sensor_unavailable'].includes(row.door_access)) return 'alarm';
  if(row.activity==='reported_complete') return 'done';
  if(row.pending||row.immediate||row.activity==='active') return 'queued';
  return null;
}

export function renderMap(parent,source,hass,rows,text,selected,onSelect,rowStatus) {
  const choices=mapChoices(source,hass);
  if(!choices.length) {parent.append(element('p','empty',text.noMap));return;}
  const choice=choices.find(c=>c.entity===selected)||choices[0];
  const selector=element('select','access-input');
  selector.setAttribute('aria-label',text.selectMap);
  for(const item of choices) {
    const label=item.label+' · '+(item.index===0?text.liveMap:(item.mapName||text.floor+' '+item.index));
    const option=element('option','',label);
    option.value=item.entity;
    selector.append(option);
  }
  selector.value=choice.entity;
  selector.addEventListener('change',()=>onSelect(selector.value));
  parent.append(selector);
  const matched=matchingRooms(rows,choice,hass);
  const picture=cameraPicture(choice);
  if(!picture) parent.append(element('p','empty',text.noMapImage));
  else {
    const frame=element('div','map-frame');
    const image=element('img','map-image');
    image.alt=choice.label+' · '+text.map;
    image.referrerPolicy='no-referrer';
    const layer=element('div','map-markers');
    frame.append(image,layer);
    parent.append(frame);
    const attrs=choice.state.attributes || {};
    const paint=()=>{
      layer.replaceChildren();
      for(const {row,segment} of matched) {
        const kind=markerKind(row), geometry=attrs.rooms?.[String(segment)];
        if(!kind || !geometry || geometry.room_id!==segment) continue;
        const pos=projectedPoint(attrs.calibration_points,geometry,image.naturalWidth,image.naturalHeight);
        if(!pos) continue;
        const marker=element('span','map-marker '+kind,row.name);
        marker.style.left=pos.x+'%';marker.style.top=pos.y+'%';
        marker.title=kind==='alarm'?text[row.door_access]:rowStatus(row,text);
        layer.append(marker);
      }
    };
    image.addEventListener('load',paint);
    image.addEventListener('error',()=>{
      layer.replaceChildren();
      frame.replaceChildren(element('p','empty',text.noMapImage));
    });
    image.src=picture;
  }
  parent.append(element('p','muted',choice.index===0?text.liveMapHint:text.savedMapHint));
  if(!matched.length) {parent.append(element('p','empty',text.noMapMatch));return;}
  const list=element('div','map-room-list');
  for(const {row} of matched) {
    const line=element('div','list-row'), status=markerKind(row);
    line.append(element('span','',row.name),element('span','pill '+(status||''),status==='alarm'?text[row.door_access]:rowStatus(row,text)));
    list.append(line);
  }
  parent.append(list);
}
