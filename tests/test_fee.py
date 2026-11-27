from design_fee import calculate, ind, inr_in

PLAN = {"fee": [{"model": "per_sqft", "rate": 100, "minimum": 150000}, {"model": "percent_cost", "rate": 5}],
        "schedule": [{"label": "On signing", "pct": 20, "trigger": {"kind": "signing"}},
                     {"label": "Design frozen", "pct": 80, "trigger": {"kind": "approval", "on": "design"}}],
        "money": {"gst_pct": 18}}


def test_inr():
    assert inr_in(1234567) == "12,34,567" and inr_in(-999) == "-999"
    assert ind("₹6,500,000 fee") == "₹65,00,000 fee"


def test_minimum_and_percent():
    r = calculate(PLAN, {"area_sqft": 1200, "est_cost": 2000000})
    assert [l["amount"] for l in r["lines"]] == [150000, 100000]
    assert r["fee"] == 250000 and r["gst"] == 45000 and r["total"] == 295000
    assert [s["amount"] for s in r["schedule"]] == [50000, 200000]


def test_plan_minimum_and_cap():
    plan = {"fee": [{"model": "lump_sum", "rate": 50000}, {"model": "per_visit", "rate": 5000, "cap": 12000}],
            "schedule": [{"label": "Visits", "part": 1, "pct": 100, "trigger": {"kind": "visit"}},
                         {"label": "Design", "pct": 100, "trigger": {"kind": "signing"}}],
            "money": {"minimum_fee": 100000}}
    r = calculate(plan, {"visits": 4})
    assert r["lines"][1]["amount"] == 12000 and r["fee"] == 100000 and r["note"]
    assert r["schedule"][0]["amount"] == 12000 and r["schedule"][1]["amount"] == 88000


def test_monthly():
    plan = {"fee": [{"model": "monthly", "rate": 30000}], "schedule": [{"label": "Monthly", "trigger": {"kind": "monthly"}}]}
    r = calculate(plan, {"months": 6})
    assert r["fee"] == 180000 and r["schedule"][0]["amount"] == 30000 and r["schedule"][0]["repeats"] == 6
