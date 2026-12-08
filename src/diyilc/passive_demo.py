"""Physical installation examples, with direct conductive leads and fixed passive bodies."""
from .model import Project,Terminal,catalog


def installation_demo(kind):
    definitions=catalog();p=Project(name='Passive installation: '+kind)
    def add(key,x,y):return p.add(key,definitions[key],x,y)
    def terminal(part,pin):return Terminal(component_id=part.id,terminal_id=pin)
    pot=add('pot.standard.single_gang',0,0)
    if kind=='pot_case':
        key='capacitor.wima.mks2c022201a00';first=terminal(pot,'wiper');second=terminal(pot,'case_ground')
    elif kind=='between_pots':
        other=add('pot.standard.single_gang',80,0)
        key='capacitor.generic.polyester_film';first=terminal(pot,'wiper');second=terminal(other,'lug_3')
    elif kind=='switch_ground':
        switch=add('switch.generic.dpdt_on_on',60,0)
        key='resistor.generic.metal_film';first=terminal(switch,'a_common');second=terminal(pot,'case_ground')
    else:raise ValueError('Unknown installation scenario')
    passive=p.install_passive(key,definitions[key],first,second)
    passive.name={'pot_case':'Capacitor on pot housing','between_pots':'Capacitor between pots','switch_ground':'Resistor from switch to case'}[kind]
    passive.position=(12,4,18) if kind=='pot_case' else (*passive.position[:2],20)
    pin=next(iter(passive.passive_leads));route=p.passive_lead_path(passive,pin)
    a,b=route[-2:];passive.passive_leads[pin].controls=[((a[0]+b[0])/2,(a[1]+b[1])/2+8,22)]
    return p
