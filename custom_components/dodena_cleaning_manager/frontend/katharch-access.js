/* Administrator-only room access editor. Values are fetched on demand. */
function node(tag, className='', text) {
  const result=document.createElement(tag);
  if(className) result.className=className;
  if(text!==undefined) result.textContent=String(text);
  return result;
}

export function accessDraft(data) {
  if(!data || typeof data.revision!=='string' || !Array.isArray(data.door_sensors)
      || data.door_sensors.some(id=>typeof id!=='string'||!/^binary_sensor\.[a-z0-9_]+$/.test(id))
      || typeof data.request_tag!=='string'||typeof data.priority_tag!=='string') throw Error('Invalid settings response');
  return {revision:data.revision, doors:new Set(data.door_sensors),
    request_tag:data.request_tag,priority_tag:data.priority_tag,damaged:data.damaged===true};
}

export function renderAccess(parent,editor,hass,t,onSave,onBack) {
  const section=node('section','section access-editor');
  section.append(node('h2','',editor.name+' · '+t.accessSettings));
  const form=node('div','access-fields');
  if(editor.loading) form.append(node('p','muted',t.working));
  if(editor.error) form.append(node('p','feedback error',editor.error));
  if(editor.draft) {
    const draft=editor.draft;
    if(draft.damaged) form.append(node('p','feedback error',t.damagedAccess));
    form.append(node('h3','',t.doorSensors),node('p','muted',t.doorHint));
    const filter=node('input','access-input');filter.type='search';filter.placeholder=t.filterSensors;
    filter.setAttribute('aria-label',t.filterSensors);
    const list=node('div','sensor-picker');
    const states=hass?.states||{};
    const ids=new Set([...Object.keys(states).filter(id=>/^binary_sensor\.[a-z0-9_]+$/.test(id)),...draft.doors]);
    const choices=[...ids].sort((a,b)=>a.localeCompare(b));
    const display=()=>{
      list.replaceChildren();
      const query=String(filter.value||'').toLowerCase();
      for(const id of choices) {
        const name=states[id]?.attributes?.friendly_name||id;
        if(!draft.doors.has(id)&&!String(name+' '+id).toLowerCase().includes(query)) continue;
        const label=node('label','sensor-choice');
        const input=node('input');input.type='checkbox';input.checked=draft.doors.has(id);
        input.disabled=editor.saving;
        input.addEventListener('change',()=>input.checked?draft.doors.add(id):draft.doors.delete(id));
        const description=node('span');description.append(node('strong','',name),node('small','',id));
        label.append(input,description);list.append(label);
      }
    };
    filter.addEventListener('input',display);
    form.append(filter,list);display();
    for(const [field,label] of [['request_tag',t.regularTag],['priority_tag',t.priorityTag]]) {
      const row=node('label','access-label',label);
      const input=node('input','access-input');input.type='text';input.maxLength=255;
      input.value=draft[field];input.disabled=editor.saving;input.autocomplete='off';
      input.addEventListener('input',()=>{draft[field]=input.value;});
      row.append(input);form.append(row);
    }
    form.append(node('p','muted',t.tagHint));
  }
  const buttons=node('div','actions');
  const back=node('button','action',t.back);back.type='button';back.disabled=editor.saving;
  back.addEventListener('click',onBack);buttons.append(back);
  if(editor.draft) {
    const save=node('button','action primary',t.save);save.type='button';save.disabled=editor.saving;
    save.addEventListener('click',onSave);buttons.append(save);
  }
  section.append(form,buttons);parent.append(section);
}
