"""Per-robot resource devices and maintenance controls."""
from datetime import datetime, timezone
from copy import deepcopy
from zoneinfo import ZoneInfo
from homeassistant.components.sensor import SensorEntity, SensorDeviceClass
from homeassistant.components.button import ButtonEntity
from homeassistant.helpers.entity import DeviceInfo
from .entity import ManagerEntity
from .const import DOMAIN
from . import resource_config as rc, resources, model, detergents


class ResourceEntity(ManagerEntity):
    def __init__(self, manager, robot, field):
        super().__init__(manager, None, field, field)
        self.robot, self.field = robot, field
        identity = f'{manager.entry.entry_id}_resource_{robot}'
        self._attr_unique_id = identity + '_' + field
        state = manager.hass.states.get(robot)
        name = getattr(state,'name',robot)
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, identity)}, name=f'{name} – DODENA Resources',
            manufacturer='DODENA', model='Resource management')

    @property
    def available(self):
        return self.manager.resources.enabled(self.robot)

    @property
    def cfg(self):
        return self.manager.resources.configs[self.robot]

    @property
    def record(self):
        return self.manager.state.get('resources',{}).get(self.robot) or resources.new_record(self.cfg)


class ResourceSensor(ResourceEntity, SensorEntity):
    def __init__(self, m, robot, field, *, item=None, metric=None, unit=None, timestamp=False, total=False):
        super().__init__(m,robot,field)
        self.item,self.metric = item,metric
        if unit:
            self._attr_native_unit_of_measurement = unit
            self._attr_suggested_display_precision = 2
        if timestamp:
            self._attr_device_class = SensorDeviceClass.TIMESTAMP
        if total:
            self._attr_state_class = 'total_increasing'

    @property
    def native_value(self):
        r=self.record
        now=datetime.now(timezone.utc)
        if self.metric=='maintenance':
            return model.room_timestamp(r['maintenance'].get(self.item,{}).get('at'))
        if self.metric=='count':
            return r['maintenance'].get(self.item,{}).get('count',0)
        if self.metric=='duration':
            item=r['maintenance'].get(self.item,{})
            count=item.get('interval_count',0)
            return round(item['interval_days']/count,2) if count else None
        if self.metric in ('percent','litres','forecast','samples','rate','used') and self.item in rc.CYCLES:
            value=resources.estimate(r,self.cfg,self.item,now)[self.metric]
            return round(value,4) if type(value) is float else value
        if self.item in rc.MATERIALS:
            item=r['vendor'].get(self.item,{})
            if not item.get('available'):
                return None
            return resources.vendor_forecast(item,now) if self.metric=='forecast' else item.get(self.metric)
        if self.metric=='total':
            if self.item=='fresh_estimated_l' and not r['totals']['fresh_estimated_jobs']:
                return None
            return round(r['totals'][self.item],3)
        if self.metric=='today':
            day=now.astimezone(ZoneInfo(self.manager.hass.config.time_zone)).date().isoformat()
            data=r['days'].get(day,{})
            if self.item=='fresh_estimated_l' and (not data.get('fresh_estimated_jobs') or data['fresh_estimated_jobs']!=data['jobs']):
                return None
            return round(data.get(self.item,0),3)
        if self.metric=='warnings':
            return len(r['warnings'])
        return None

    @property
    def extra_state_attributes(self):
        r=self.record
        if self.metric in ('maintenance','count','duration'):
            return deepcopy(r['maintenance'].get(self.item,{}))
        if self.item in rc.CYCLES:
            data=resources.estimate(r,self.cfg,self.item,datetime.now(timezone.utc))
            if data['forecast']:
                data['forecast']=data['forecast'].isoformat()
            data['capacity']=resources.capacity(self.cfg,self.item)
            return data
        if self.item in rc.MATERIALS:
            return {'source':'dreame',**deepcopy(r['vendor'].get(self.item,{}))}
        if self.metric=='warnings':
            return {'warnings':list(r['warnings']),'manufacturer_status':deepcopy(r['statuses']),
                    'maintenance':deepcopy(r['maintenance']),'history':deepcopy(r.get('maintenance_history',[])),
                    'detergent_channels':detergents.estimates(r,self.cfg)}
        return {'source':'DODENA managed jobs only','last_job':deepcopy(r['last_job']),
                'unclassified_jobs':r['totals']['unclassified_jobs'],
                'incomplete_observations':r['totals']['incomplete_observations'],
                'estimated_jobs':r['totals']['fresh_estimated_jobs'],'accounted_jobs':r['totals']['jobs']}


class MaintenanceButton(ResourceEntity, ButtonEntity):
    def __init__(self,m,robot,action):
        super().__init__(m,robot,'confirm_'+action)
        self.action=action
        self._attr_icon='mdi:nfc-variant' if action!='reset_learning' else 'mdi:restart'

    async def async_press(self):
        from homeassistant.exceptions import HomeAssistantError
        try:
            await self.manager.resources.maintenance(self.robot,self.action)
        except ValueError as exc:
            raise HomeAssistantError(str(exc)) from exc


def resource_sensors(manager):
    result=[]
    for robot in manager.resources.robots():
        def add(field, **kw):
            result.append(ResourceSensor(manager,robot,field,**kw))
        snapshot=manager.telemetry(robot)
        supported=set(snapshot.get('resource_supported',[]))
        for key in rc.CYCLES:
            for metric,unit,ts in [('percent','%',False),('forecast',None,True),('samples',None,False)]:
                add(key+'_'+metric,item=key,metric=metric,unit=unit,timestamp=ts)
            if key!='dust_bag':
                add(key+'_litres',item=key,metric='litres',unit='L')
        add('fresh_water_used',item='fresh_water',metric='used',unit='L')
        add('fresh_water_rate',item='fresh_water',metric='rate',unit='L')
        for key in rc.MATERIALS:
            if not ({key+'_left',key+'_time_left'} & (supported|set(snapshot))):
                continue
            for metric,unit,ts in [('percent','%',False),('hours','h',False),('forecast',None,True)]:
                add(key+'_'+metric,item=key,metric=metric,unit=unit,timestamp=ts)
        for key in (*rc.CYCLES,*rc.MATERIALS):
            add(key+'_maintenance',item=key,metric='maintenance',timestamp=True)
            add(key+'_count',item=key,metric='count',total=True)
            add(key+'_duration',item=key,metric='duration',unit='d')
        for key,unit in [('area','m²'),('vacuum_area','m²'),('mop_area','m²'),('washes',None),
                         ('emptyings',None),('jobs',None),('fresh_estimated_l','L')]:
            add('resource_total_'+key,item=key,metric='total',unit=unit,total=True)
            add('resource_today_'+key,item=key,metric='today',unit=unit)
        add('resource_warnings',metric='warnings')
    return result


def resource_buttons(manager):
    return [MaintenanceButton(manager,robot,action) for robot in manager.resources.robots() for action in rc.ACTIONS]
