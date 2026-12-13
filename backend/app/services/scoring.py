def calculate_score(controls):
    """Controls: dictionaries with id, domain, weight, maturity, na, note."""
    missing=[c["id"] for c in controls if not c.get("na") and c.get("maturity") is None]
    if missing: raise ValueError(f"Unanswered controls: {missing}")
    invalid=[c["id"] for c in controls if c.get("na") and not c.get("note","").strip()]
    if invalid: raise ValueError(f"N/A justification required: {invalid}")
    included=[c for c in controls if not c.get("na")]
    earned=sum(c["weight"]*c["maturity"] for c in included)
    maximum=sum(c["weight"]*4 for c in included)
    domains={}
    for c in included:
        d=domains.setdefault(c["domain"],{"earned":0,"maximum":0})
        d["earned"]+=c["weight"]*c["maturity"]; d["maximum"]+=c["weight"]*4
    pct=lambda a,b: round(100*a/b,1) if b else 0.0
    return {"version":1,"overall":pct(earned,maximum),"domains":{k:{**v,"score":pct(v["earned"],v["maximum"])} for k,v in domains.items()},"breakdown":[{**c,"earned":c["weight"]*c["maturity"] if not c.get("na") else 0,"maximum":0 if c.get("na") else c["weight"]*4} for c in controls]}
