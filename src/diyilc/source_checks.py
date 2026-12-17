"""Explain electrical evidence in the visual workspace. Never change the source design."""
from collections import defaultdict
from .net_review import is_net
from .terminal_evidence import LM386, PASSIVE


def inspect_page(session,page):
    active = [c for c in session.candidates.values() if c.page==page and c.state!="REJECTED"]
    parts = {c.id:c for c in active if c.category=="component"}
    problems = defaultdict(list)
    nets = [c for c in active if is_net(c) and len(c.evidence.get("terminals",[]))>=2]
    membership = {}
    for net in nets:
        for key,pin in net.evidence["terminals"]:
            if key not in parts or pin not in parts[key].pins:
                problems[net.id].append("A source contact has changed. Trace this page again.")
                continue
            membership[key,pin] = net
            if net.unresolved:
                problems[key].append("Check the highlighted branch or crossing.")
            c = parts[key]
            role = c.functions.get(pin)
            if net.domain=="signal_ground" and role in ("positive_supply","positive"):
                problems[key].append("Check the positive contact on ground against the drawing.")
            if net.net_name.startswith("+") and role in ("negative","ground"):
                problems[key].append("Check this contact on the positive supply.")
    def network(c,p):
        return membership.get((c.id,p))
    def peers(c):
        for pin in c.pins:
            net = network(c,pin)
            if net:
                for key,other in net.evidence["terminals"]:
                    if key in parts and key!=c.id:
                        yield parts[key],other,net
    for c in parts.values():
        if c.state=="CONFIRMED":
            continue
        issues = list(c.unresolved)
        if not c.reference or not c.pins or set(c.functions)!=set(c.pins):
            issues.append("Identify the symbol and its contacts.")
        if c.kind in PASSIVE:
            if len(c.pins)!=2 or not c.value:
                issues.append("Check both contacts and the printed value.")
            if c.kind=="polarized_capacitor" and set(c.functions.values())!={"positive","negative"}:
                issues.append("Locate the positive plate before using this capacitor.")
        if c.kind=="potentiometer" and (len(c.pins)!=3 or list(c.functions.values()).count("wiper")!=1):
            issues.append("Check the moving contact and both track ends.")
        if c.value.upper()=="LM386":
            if c.functions!=LM386:
                issues.append("Check the eight pin numbers. Missing contacts have no assumed wires.")
            for p,role in (("4","ground"),("6","supply"),("5","output"),("2","input"),("3","input")):
                net = network(c,p)
                if not net:
                    issues.append(f"Check the {role} at pin {p}.")
                elif p=="4" and net.domain!="signal_ground":
                    issues.append("Check the ground reference at pin 4.")
                elif p=="6" and net.domain!="power":
                    issues.append("Follow pin 6 to the supply. Its rail is unlabeled.")
            if network(c,"2") and network(c,"2") is network(c,"3"):
                issues.append("Both inputs appear tied together. Check the crossing.")
            if network(c,"5") and network(c,"5").domain in ("power","signal_ground"):
                issues.append("The output appears tied to a rail. Inspect the wire at pin 5.")
        elif "speaker" in c.evidence.get("port_caption",{}).get("text","").lower():
            output = any(other.functions.get(pin)=="output" or (
                "capacitor" in other.kind and any(n is not net and neighbor.functions.get(q)=="output"
                for neighbor,q,n in peers(other))) for other,pin,net in peers(c))
            if not output:
                issues.append("Follow the speaker lead to the amplifier output. Its path is unclear.")
        elif any(not network(c,p) for p in c.pins):
            issues.append("Check the open end or missing wire.")
        if c.kind in PASSIVE|{"potentiometer"}:
            connected = [network(c,p).id for p in c.pins if network(c,p)]
            if len(connected)!=len(set(connected)):
                issues.append("Two contacts share a conductor. Check for a bypass or intentional tie.")
        if c.kind=="resistor":
            for cap,pin,net in peers(c):
                if "capacitor" not in cap.kind or len(net.evidence["terminals"])!=2:
                    continue
                ends = [network(part,p) for part in (c,cap) for p in part.pins if network(part,p) is not net]
                if len(ends)!=2 or not all(ends) or ends[0] is ends[1]:
                    issues.append("Check the outer ends of this series resistor and capacitor.")
        if issues:
            problems[c.id].extend(issues)
    return parts,nets,dict(problems)


def checked_batch(session,page):
    parts,nets,problems = inspect_page(session,page)
    ready = {c.id for c in parts.values() if c.state=="PROPOSED" and not c.corrections
             and c.evidence.get("recognition_evidence") and c.id not in problems
             and c.kind in PASSIVE and all(f in ("passive","positive","negative") for f in c.functions.values())}
    eligible = ready | {k for k,c in parts.items() if c.state=="CONFIRMED" and k not in problems}
    for n in nets:
        if n.id in problems or n.unresolved or n.state!="PROPOSED":
            continue
        if not all(k in eligible for k,p in n.evidence["terminals"]):
            continue
        paths = [session.candidates.get(k) for k in n.evidence["members"]]
        def supported(path):
            return path.evidence.get("source_segments") or (
                path.evidence.get("no_drawn_chord") and len(path.evidence.get("labels",[]))==2 and
                all(label.get("evidence",{}).get("symbol_bounds") for label in path.evidence["labels"]))
        if not paths or any(not p or p.state not in ("PROPOSED","CONFIRMED") or p.unresolved or
                            (p.state=="PROPOSED" and (p.corrections or not supported(p))) or len(p.endpoints)!=2 for p in paths):
            continue
        ready.update(p.id for p in paths if p.state=="PROPOSED")
    return ready
