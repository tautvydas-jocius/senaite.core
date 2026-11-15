# -*- coding: utf-8 -*-
"""Certificate result rules and issue conditions.

Pure functions (no Zope imports): `python3 cert_rules.py` runs the checks.

A rule is a dict: {"keyword": "" (all tests) or a service keyword,
                   "mode": one of MODES, "value": text}
"""

MODES = (
    ("exact", u"Exact (as formatted by SENAITE)"),
    ("below", u"Below limit: print '< value' when result < value"),
    ("decimals", u"Fixed decimals: value = number of decimals"),
    ("conformity", u"Conforms / Does not conform (against specification)"),
    ("textmap", u"Text map: value like '0=Absent;1=Present'"),
)

CONFORMS = u"Conforms"
NOT_CONFORMS = u"Does not conform"


def to_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def find_rule(rules, keyword):
    """The rule for this keyword, else the first catch-all rule, else None"""
    rules = rules or []
    for rule in rules:
        if (rule.get("keyword") or "").strip() == keyword:
            return rule
    for rule in rules:
        if not (rule.get("keyword") or "").strip():
            return rule
    return None


def apply_rule(rule, raw, formatted, in_spec):
    """Returns the text to print for one result.

    :param raw: stored result (string)
    :param formatted: SENAITE formatted result (precision, < LDL, options)
    :param in_spec: True/False, None when there is no specification
    """
    if not rule or raw in (None, ""):
        return formatted
    mode = rule.get("mode") or "exact"
    value = (rule.get("value") or "").strip()
    number = to_float(raw)

    if mode == "below":
        limit = to_float(value)
        if number is not None and limit is not None and number < limit:
            return u"< {}".format(value)
        return formatted
    if mode == "decimals":
        decimals = to_float(value)
        if number is None or decimals is None:
            return formatted
        return u"{:.{}f}".format(number, int(decimals))
    if mode == "conformity":
        if in_spec is None:
            return formatted
        return CONFORMS if in_spec else NOT_CONFORMS
    if mode == "textmap":
        mapping = {}
        for pair in value.split(";"):
            if "=" in pair:
                key, text = pair.split("=", 1)
                mapping[key.strip()] = text.strip()
        return mapping.get(str(raw).strip(), formatted)
    return formatted


CONDITION_KINDS = (
    ("verified", u"Tests must be verified"),
    ("min_in_spec", u"Minimum number of results within specification"),
    ("no_oos", u"No result out of specification"),
    ("components_ok", u"All test components within limits"),
)


def check_conditions(analyses, conditions=()):
    """Evaluates the issue conditions of a template.

    :param analyses: list of dicts with keys keyword, title, verified, in_spec
    :param conditions: rows {"kind", "tests": [keywords] (empty = all tests),
                       "value"}
    :returns: list of (label, ok, detail); issue allowed when all ok.
              The first entry is built in: reported results must be verified.
    """
    titles = dict((a["keyword"], a.get("title") or a["keyword"])
                  for a in analyses)
    names = lambda kws: u", ".join(titles.get(k, k) for k in kws)

    unverified = [a["keyword"] for a in analyses if not a.get("verified")]
    out = [(u"All reported results are verified", not unverified,
            names(unverified))]

    for row in conditions or ():
        kind = row.get("kind")
        tests = [t for t in (row.get("tests") or []) if t]
        scope = [a for a in analyses if not tests or a["keyword"] in tests]
        scope_label = names(tests) if tests else u"all tests"
        if kind == "verified":
            got = set(a["keyword"] for a in scope if a.get("verified"))
            missing = [k for k in (tests or titles.keys()) if k not in got]
            out.append((u"Must be verified: {}".format(scope_label),
                        not missing, names(missing)))
        elif kind == "min_in_spec":
            need = int(to_float(row.get("value")) or 0)
            passed = len([a for a in scope
                          if a.get("verified") and a.get("in_spec") is True])
            out.append((u"At least {} results within specification ({})"
                        .format(need, scope_label), passed >= need,
                        u"{} of {}".format(passed, len(scope))))
        elif kind == "no_oos":
            oos = [a["keyword"] for a in scope if a.get("in_spec") is False]
            out.append((u"No result out of specification ({})".format(
                scope_label), not oos, names(oos)))
        elif kind == "components_ok":
            bad = [a["keyword"] for a in scope
                   if a.get("components_status") in (u"fail", u"pending")]
            out.append((u"All components within limits ({})".format(
                scope_label), not bad, names(bad)))
    return out


if __name__ == "__main__":
    below = {"keyword": "", "mode": "below", "value": "5"}
    assert apply_rule(below, "3.2", "3.20", True) == u"< 5"
    assert apply_rule(below, "7", "7.0", True) == u"7.0"
    assert apply_rule(below, "n/a", "n/a", None) == u"n/a"
    dec = {"mode": "decimals", "value": "1"}
    assert apply_rule(dec, "99.456", "99.46", True) == u"99.5"
    conf = {"mode": "conformity"}
    assert apply_rule(conf, "1", "1", True) == CONFORMS
    assert apply_rule(conf, "1", "1", False) == NOT_CONFORMS
    assert apply_rule(conf, "1", "1", None) == u"1"
    tm = {"mode": "textmap", "value": "0=Absent; 1=Present"}
    assert apply_rule(tm, "0", "0", None) == u"Absent"
    assert apply_rule(tm, "2", "2", None) == u"2"
    assert apply_rule(None, "5", "5.00", True) == u"5.00"
    assert apply_rule(below, "", "", None) == u""

    rules = [below, {"keyword": "ASSAY", "mode": "exact"}]
    assert find_rule(rules, "ASSAY")["mode"] == "exact"
    assert find_rule(rules, "WATER") is below
    assert find_rule([], "X") is None

    an = [{"keyword": "A", "title": "Assay", "verified": True, "in_spec": True},
          {"keyword": "B", "title": "Water", "verified": True, "in_spec": False},
          {"keyword": "C", "title": "Micro", "verified": False, "in_spec": None}]
    rows = [{"kind": "verified", "tests": ["A", "D"]},
            {"kind": "min_in_spec", "tests": [], "value": "2"},
            {"kind": "no_oos", "tests": []}]
    res = check_conditions(an, rows)
    assert [ok for _, ok, _ in res] == [False, False, False, False], res
    assert res[1][2] == u"D" and res[2][2] == u"1 of 3" and res[3][2] == u"Water"
    rows = [{"kind": "verified", "tests": ["A"]},
            {"kind": "min_in_spec", "tests": ["A"], "value": "1"},
            {"kind": "no_oos", "tests": ["A"]}]
    res = check_conditions(an[:1], rows)
    assert all(ok for _, ok, _ in res), res
    assert check_conditions([], [])[0][1] is True
    an[0]["components_status"] = u"fail"
    res = check_conditions(an, [{"kind": "components_ok", "tests": []}])
    assert res[1][1] is False and res[1][2] == u"Assay", res
    print("cert_rules: all checks passed")
