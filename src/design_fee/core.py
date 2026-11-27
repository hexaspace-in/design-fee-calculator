"""Fee calculator for design and project services, with a payment schedule.

A plan is a dict:
  {"fee": [{"model": "per_sqft", "rate": 150, "minimum"?: ..., "cap"?: ..., "label"?: ..., "basis"?: "estimate"|"actual"}, ...],
   "schedule": [{"label": "On signing", "pct": 20, "trigger": {"kind": "signing"}, "part"?: -1}, ...],
   "money": {"gst_pct": 18, "minimum_fee"?: ...}}
Fee components can be combined (e.g. a lump-sum design fee plus a % of cost for supervision).
"part" ties an instalment to one fee component (index); -1 = the shared fee (all non-monthly components without their own instalments).
Amounts exclude GST; GST is shown apart. Currency symbol in explanations is the Indian rupee.
"""

TYPES = {
    "design_only": "Design only", "design_visits": "Design + consultancy visits", "pmc": "PMC (project management)",
    "turnkey": "Turnkey (end to end)", "partial_turnkey": "Partial turnkey", "execution_only": "Execution only",
    "consultation": "Consultation", "corporate_retainer": "Corporate retainer", "amc": "After-care / AMC",
}
FEE_MODELS = {
    "lump_sum": "Fixed lump sum", "per_sqft": "Rate per sq ft", "percent_cost": "% of project cost", "monthly": "Monthly retainer",
    "per_visit": "Per visit", "hourly": "Per hour", "per_deliverable": "Per deliverable / room", "boq": "As per BOQ (cost + margin)",
}
TRIGGERS = {"stage_start": "When a stage starts", "stage_done": "When a stage closes", "approval": "On a client approval",
            "date": "Days after the project starts", "monthly": "Every month", "visit": "When a visit is done", "progress": "At a progress %",
            "signing": "On signing the proposal"}
APPROVALS = {"proposal": "Proposal accepted", "concept": "Concept approved", "design": "Design frozen", "boq": "BOQ signed", "handover": "Handover signed"}
STAGE_LIBRARY = {  # key: (name, default days, approval label or "")
    "brief": ("Brief and measurement", 5, "Client signs off the brief"),
    "concept": ("Concept", 10, "Client approves the concept"),
    "design": ("Design development", 15, "Client freezes the design"),
    "boq": ("BOQ / estimate", 5, "Client signs the BOQ"),
    "procurement": ("Procurement and production", 20, ""),
    "site": ("Site execution", 30, ""),
    "handover": ("Handover", 5, "Client signs the handover"),
    "kickoff": ("Kick-off", 5, ""),
    "contractors": ("Contractor selection", 10, "Client approves the contractors"),
    "consult": ("Consultation", 3, ""),
    "ongoing": ("Ongoing service", 30, ""),
}


def inr_in(v) -> str:
    """Indian grouping: 1234567 -> 12,34,567."""
    n = str(abs(round(float(v or 0))))
    head, tail = n[:-3], n[-3:]
    while len(head) > 2:
        tail, head = head[-2:] + "," + tail, head[:-2]
    return ("-" if float(v or 0) < 0 else "") + (head + "," + tail if head else tail)


def ind(text):
    """Rewrite western-grouped numbers in text to Indian grouping: '₹6,500,000' -> '₹65,00,000'."""
    import re
    return re.sub(r"(?<![\d,])\d{1,3}(?:,\d{3})+(?!,?\d)", lambda m: inr_in(int(m.group().replace(",", ""))), text) if text else text


def calculate(plan: dict, t: dict) -> dict:
    """Fee for the given project details, and the amount of each instalment. Amounts exclude GST; GST shown apart."""
    lines, fee, monthly, boq_based = [], 0.0, 0.0, False
    for c in plan["fee"]:
        m, r = c["model"], float(c.get("rate") or 0)
        amt, how = 0.0, ""
        if m == "lump_sum":
            amt, how = r, "fixed"
        elif m == "per_sqft":
            amt, how = r * t.get("area_sqft", 0), f"{t.get('area_sqft', 0):g} sq ft × ₹{r:g}"
        elif m == "percent_cost":
            amt, how = r / 100 * t.get("est_cost", 0), f"{r:g}% of ₹{t.get('est_cost', 0):,.0f} ({c.get('basis') or 'estimate'})"
        elif m == "monthly":
            n = t.get("months") or c.get("months") or 0
            monthly += r
            amt, how = r * n, f"{n} months × ₹{r:,.0f}"
        elif m in ("per_visit", "hourly", "per_deliverable"):
            n = {"per_visit": t.get("visits"), "hourly": t.get("hours"), "per_deliverable": t.get("deliverables")}[m] or c.get("count") or 0
            amt, how = r * n, f"{n:g} × ₹{r:,.0f}"
        elif m == "boq":
            boq_based = True
            amt, how = t.get("est_cost", 0), "as per BOQ (estimate entered)"
        if c.get("minimum") and amt < c["minimum"]:
            amt, how = c["minimum"], how + f" → minimum ₹{c['minimum']:,.0f}"
        elif c.get("minimum"):          # the minimum fee is always shown, not only when it applies
            how += f" · minimum fee ₹{c['minimum']:,.0f}"
        if m == "percent_cost" and c.get("basis") == "actual":
            how += ". Final fee is worked out on the actual cost of work (for PMC: the certified contractor bills)"
        if c.get("cap") and amt > c["cap"]:
            amt, how = c["cap"], how + f" → capped at ₹{c['cap']:,.0f}"
        lines.append({"model": m, "label": c.get("label") or FEE_MODELS[m], "amount": round(amt), "how": how})
        fee += amt
    mn = float((plan.get("money") or {}).get("minimum_fee") or 0)
    note = None
    if mn and fee < mn:
        first = next((n for n, c in enumerate(plan["fee"]) if c["model"] != "monthly"), None)
        if first is not None:
            lines[first]["amount"] = round(lines[first]["amount"] + mn - fee)
            lines[first]["how"] += " → raised to the plan minimum"
        note, fee = f"Raised to the plan's minimum fee ₹{mn:,.0f}", mn
    gst = float((plan.get("money") or {}).get("gst_pct", 18))
    own = {i.get("part", -1) for i in plan["schedule"] if i.get("part", -1) >= 0}
    shared_base = sum(l["amount"] for n, (l, c) in enumerate(zip(lines, plan["fee"])) if c["model"] != "monthly" and n not in own)
    part_label = lambda k: "Whole fee" if k < 0 else lines[k]["label"]
    sched = []
    for i in plan["schedule"]:
        k = i.get("part", -1)
        if i["trigger"]["kind"] == "monthly":
            amt = monthly if i.get("pct") is None and i.get("amount") is None else (i.get("amount") or monthly * (i.get("pct") or 100) / 100)
            sched.append({"label": i["label"], "amount": round(amt), "repeats": t.get("months") or 0, "trigger": i["trigger"], "part": k, "part_label": part_label(k)})
        else:
            base = shared_base if k < 0 else lines[k]["amount"]
            amt = i["amount"] if i.get("amount") is not None else base * i["pct"] / 100
            sched.append({"label": i["label"], "amount": round(amt), "pct": i.get("pct"), "trigger": i["trigger"], "part": k, "part_label": part_label(k),
                          "boq": k >= 0 and plan["fee"][k]["model"] == "boq"})
    for l in lines:
        l["how"] = ind(l["how"])
    note = ind(note)
    return {"lines": lines, "fee": round(fee), "gst_pct": gst, "gst": round(fee * gst / 100), "total": round(fee * (1 + gst / 100)),
            "schedule": sched, "boq_based": boq_based, "note": note}
