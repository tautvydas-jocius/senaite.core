# -*- coding: utf-8 -*-
"""Test components: limits, merging and pass/fail. Pure functions,
`python3 component_rules.py` runs the checks.

A component is an interim field of a test with a role:
  sst      - system suitability, blocks result submission when failing
  raw      - raw data (areas, weights), usually without limits
  reported - additional reported value
The role is set on the test. Limits are rows of the sample's dynamic
specification with the keyword TEST.COMPONENT (matched like any other row,
e.g. per sample point); analyses freeze the limits when they are submitted.
"""

ROLES = (
    ("sst", u"System suitability"),
    ("raw", u"Raw data"),
    ("reported", u"Reported"),
)
ROLE_KEYS = [k for k, _ in ROLES]


def to_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def component_keyword(test_keyword, component):
    """Keyword of a component row in a dynamic specification"""
    return u"{}.{}".format(test_keyword, component)


def merge_limits(roles, ranges):
    """Components with their role and the limits from the specification

    :param roles: {component: role} from the test
    :param ranges: {component: {"min", "max", ...}} from the dynamic spec
    """
    out = {}
    for key, role in (roles or {}).items():
        if role not in ROLE_KEYS:
            continue
        rr = (ranges or {}).get(key) or {}
        out[key] = {"role": role, "min": rr.get("min") or u"",
                    "max": rr.get("max") or u""}
    return out


def check(value, low, high):
    """True/False within [low, high] (inclusive); None = nothing to check"""
    low, high = to_float(low), to_float(high)
    if low is None and high is None:
        return None
    number = to_float(value)
    if number is None:
        return None if value in (None, u"", "") else False
    if low is not None and number < low:
        return False
    if high is not None and number > high:
        return False
    return True


def limit_text(low, high):
    low = u"" if low in (None, u"", "") else low
    high = u"" if high in (None, u"", "") else high
    if low != u"" and high != u"":
        return u"{} - {}".format(low, high)
    if low != u"":
        return u">= {}".format(low)
    if high != u"":
        return u"<= {}".format(high)
    return u""


def status(components, roles=None):
    """'fail' if any component (of the roles) is out of limits, 'pending'
    if any is empty, 'ok' otherwise, '' when there are none"""
    comps = [c for c in components if roles is None or c["role"] in roles]
    if not comps:
        return u""
    if any(c["ok"] is False for c in comps):
        return u"fail"
    if any(c["value"] in (None, u"", "") for c in comps):
        return u"pending"
    return u"ok"


if __name__ == "__main__":
    lim = merge_limits({"RSD": "sst", "RES": "sst", "AREA": "raw", "X": ""},
                       {"RSD": {"max": "1.0"}, "RES": {"min": "2.0"}})
    assert sorted(lim) == ["AREA", "RES", "RSD"], lim
    assert lim["RSD"]["max"] == "1.0" and lim["RSD"]["min"] == u""
    assert lim["AREA"] == {"role": "raw", "min": u"", "max": u""}
    assert component_keyword("ASSAY", "RSD") == u"ASSAY.RSD"
    assert check("1.5", "", "2.0") is True
    assert check("2.0", "", "2.0") is True
    assert check("2.1", "", "2.0") is False
    assert check("1.9", "2.0", "") is False
    assert check("", "", "2.0") is None
    assert check("abc", "", "2.0") is False
    assert check("5", "", "") is None
    assert limit_text("95", "105") == u"95 - 105"
    assert limit_text("", "2.0") == u"<= 2.0"
    assert limit_text("2.0", None) == u">= 2.0"
    comps = [{"role": "sst", "value": "1.0", "ok": True},
             {"role": "raw", "value": "", "ok": None}]
    assert status(comps) == u"pending"
    assert status(comps, ["sst"]) == u"ok"
    comps[0]["ok"] = False
    assert status(comps, ["sst"]) == u"fail"
    assert status([], None) == u""
    print("component_rules: all checks passed")
