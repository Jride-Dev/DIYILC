"""Constrained placement and insulated solder-side routing over Project terminals."""
from collections import defaultdict
from heapq import heappush, heappop
from math import dist
from .assembly import JOINT,PITCH
from .electrical import pin

# Layers are depths of insulated wire below the isolated copper, not copper planes.
Z=(JOINT,-3.6,-5.2,-6.8)


def xyz(cell):
    x,y,k=cell
    return x*PITCH,y*PITCH,Z[k]


def fan(a,b):
    # Separate the two exits at a shared joint along distinct unused edges.
    return tuple(x+.82*((y>x)-(y<x)) for x,y in zip(xyz(a),xyz(b)))


def grid(point):
    x,y,z=point
    q=round(x/PITCH),round(y/PITCH),min(range(len(Z)),key=lambda i:abs(Z[i]-z))
    if dist(xyz(q),point)>.001:
        raise ValueError("A lead or wire bend misses the board grid.")
    return q


def rotate(pt,r):
    x,y=pt[:2]
    return ((x,y),(-y,x),(-x,-y),(y,-x))[r]


def envelope(d,r):
    # Include the projecting leads and the space to form their bends.
    margin=1.6 if d.shape=="resistor" else .95
    return tuple((max(d.dimensions[i]/2,max(abs(pt[i]) for pt in d.terminals.values())+.5)+margin)/PITCH
                 for i in ((1,0) if r%2 else (0,1)))


def place(project,progress):
    """Seat ICs in separate zones, then minimize weighted distances to seated pins."""
    import numpy as np
    link=project.imported_schematic
    board=project.assembly.board
    cols,rows=board.columns,board.rows
    edges=defaultdict(list)
    for net in link.ir.nets:
        for p in net.pins:
            for q in net.pins:
                if q.reference!=p.reference:
                    edges[p.reference].append((link.pin_maps[p.reference][p.pin],q.reference,
                        link.pin_maps[q.reference][q.pin],1/(len(net.pins)-1)))
    pending=set(link.component_ids)
    chips=sorted(ref for ref in pending if len(link.pin_maps[ref])==8)
    fixed={}
    boxes=[]
    while pending:
        progress("Placing parts",len(fixed),len(link.component_ids))
        def rank(ref):
            neighbors=edges[ref]
            return (ref not in chips,-sum(w for _,other,_,w in neighbors if other in fixed),
                    -len(neighbors),ref)
        ref=min(sorted(pending),key=rank)
        part=project.components[link.component_ids[ref]]
        d=project.definitions[part.definition_id]
        best=None
        for r in range(4):
            if ref in chips and r:continue
            hw,hh=envelope(d,r)
            local={p:rotate((a/PITCH,b/PITCH),r) for p,(a,b,z) in d.terminals.items()}
            dx,dy=next(iter(local.values()))
            x,y=np.meshgrid(np.arange(cols)-dx%1,np.arange(rows)-dy%1)
            valid=(x-hw>=1)&(x+hw<=cols-2)&(y-hh>=1)&(y+hh<=rows-2)
            for a,b,u,v in boxes:
                valid &= (abs(x-a)>=u+hw)|(abs(y-b)>=v+hh)
            if not valid.any():continue
            x,y=x[valid],y[valid]
            target=(cols-1)*((chips.index(ref)+.5)/len(chips) if ref in chips else .5)
            cost=(abs(x-target)+abs(y-(rows-1)/2))*(2 if ref in chips else .105)
            if d.properties["board_shape"] in ("jack","post","header","control"):
                cost+=1.4*np.minimum.reduce([x,cols-1-x,y,rows-1-y])
            for p,other,q,weight in edges[ref]:
                if other not in fixed:continue
                a,b=fixed[other][q]
                u,v=local[p]
                cost+=weight*(abs(x+u-a)+abs(y+v-b))
            i=int(cost.argmin())
            choice=(float(cost[i]),r,float(x[i]),float(y[i]),hw,hh,local)
            if best is None or choice[0]<best[0]:best=choice
        if not best:
            raise ValueError(ref+" has no clear placement. Select a larger board or a smaller measured footprint.")
        _,r,x,y,hw,hh,local=best
        part.place(x*PITCH,y*PITCH,90*r)
        boxes.append((x,y,hw,hh))
        fixed[ref]={p:(x+a,y+b) for p,(a,b) in local.items()}
        pending.remove(ref)


def occupied(project):
    board=project.assembly.board
    pads={}
    boxes=[]
    for cid,part in project.components.items():
        d=project.definition_for(part)
        x,y,z=part.position
        roll,tilt,yaw=part.orientation
        if z or roll or tilt or yaw%90:
            raise ValueError(part.name+" must sit flat in quarter turns.")
        x,y=x/PITCH,y/PITCH
        w,h=envelope(d,int(yaw//90)%4)
        if min(x-w,y-h,board.columns-1-x-w,board.rows-1-y-h)<.999:
            raise ValueError(part.name+" encroaches on the board edge clearance.")
        for a,b,u,v,name in boxes:
            if abs(a-x)<w+u-.0001 and abs(b-y)<h+v-.0001:
                raise ValueError(name+" overlaps "+part.name+" or its lead clearance.")
        boxes.append((x,y,w,h,part.name))
        for key,local in d.terminals.items():
            i,j,k=grid(part.transform(local))
            if k or (i,j) in pads:
                raise ValueError(part.name+" has a shared hole or incorrect insertion depth.")
            pads[i,j]=(cid,key)
    return pads


def path(start,end,board,used,pads,progress):
    """A* on a bounded lattice. Vertical transitions consume both lanes."""
    def estimate(a):
        return sum(abs(i-j) for i,j in zip(a,end))
    queue=[(estimate(start),0,start,None)]
    cost={start:0}
    previous={}
    while queue:
        _,g,a,direction=heappop(queue)
        if cost[a]!=g:continue
        if a==end:
            result=[a]
            while a!=start:
                a=previous[a]
                result.append(a)
            return result[::-1]
        if len(cost)%256==0:progress("Searching for clear lanes",0,0)
        x,y,z=a
        for dx,dy,dz in ((1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1)):
            b=(x+dx,y+dy,z+dz)
            i,j,k=b
            if not (1<=i<board.columns-1 and 1<=j<board.rows-1 and 1<=k<len(Z)):continue
            if (i,j) in pads and b not in (start,end):continue
            if b in used and b!=end:continue
            if frozenset((a,b)) in used:continue
            next_cost=g+1+(.5 if direction and direction!=(dx,dy,dz) else 0)+(4 if dz else k*.08)
            if cost.get(b,float("inf"))<=next_cost:continue
            cost[b]=next_cost
            previous[b]=a
            heappush(queue,(next_cost+estimate(b),next_cost,b,(dx,dy,dz)))
    raise ValueError("No insulated path available. Try a larger board or move a part.")


def chain(terminals,points):
    # Extend either end of a chain to keep a maximum of two wires per pad.
    remaining=sorted(terminals,key=lambda t:points[pin(t)])
    result=[remaining.pop(0)]
    while remaining:
        _,i,side=min((dist(points[pin(result[end])],points[pin(t)]),i,end)
                     for i,t in enumerate(remaining) for end in (0,-1))
        result.insert(0 if side==0 else len(result),remaining.pop(i))
    return result


def route(project,progress,rewire=True):
    from .model import Terminal
    link=project.imported_schematic
    pads=occupied(project)
    points={endpoint:(x,y,1) for (x,y),endpoint in pads.items()}
    if rewire:
        for net in link.ir.nets:
            terminals=[Terminal(component_id=link.component_ids[p.reference],terminal_id=link.pin_maps[p.reference][p.pin]) for p in net.pins]
            if len(terminals)<2:continue
            ordered=chain(terminals,points)
            for wid,a,b in zip(link.generated_wires[net.id],ordered,ordered[1:]):
                wire=project.wires[wid]
                wire.source,wire.destination=a,b
                wire.color={"ground":"#386799","power":"#da4641","signal":"#e6ae54"}[wire.electrical_function]
                wire.insulation_mm=.95
                wire.insulation_material="PVC"
                wire.stripped_start_mm=wire.stripped_end_mm=1.2
    def ends(w):
        return points[pin(w.source)],points[pin(w.destination)]
    ordered=sorted(project.wires.values(),key=lambda w:(dist(*ends(w)),ends(w)))
    # If a terminal gets boxed in, reserve an exit for that connection first.
    # Never apply partial routes. Bound the number of complete retries.
    for attempt in range(4):
        used=set()
        paths=[]
        for i,w in enumerate(ordered):
            progress("Routing "+(w.label or "jumper"),i,len(ordered))
            try:
                cells=path(*ends(w),project.assembly.board,used,pads,progress)
            except ValueError:
                if not i or attempt==3:raise
                ordered.insert(0,ordered.pop(i))
                break
            used.update(cells[1:-1])
            used.update(frozenset(pair) for pair in zip(cells,cells[1:]))
            paths.append((w,cells))
        else:
            break
    for w,cells in paths:
        start,end=ends(w)
        w.routing_segments=[]
        w.routing_reference_component=None
        w.controls=[xyz(q) for j,q in enumerate(cells) if not j or j==len(cells)-1 or
                    any(2*q[k]!=cells[j-1][k]+cells[j+1][k] for k in range(3))]
        w.controls[0]=fan(start,cells[1])
        w.controls[-1]=fan(end,cells[-2])
