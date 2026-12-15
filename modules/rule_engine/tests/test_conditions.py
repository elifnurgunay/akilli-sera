"""Interpreter + Composite: koşul ağacının kurulması, yorumlanması ve açıklanması."""
import pytest
from test_engine import RULES

from engine.conditions import (
    AndCondition,
    Comparison,
    Condition,
    NotCondition,
    OrCondition,
    compile_condition,
    parse,
)

DROUGHT = {"all": [{"sensor": "humidity", "op": "<", "value": 40},
                   {"sensor": "temperature", "op": ">", "value": 30}]}


def test_parse_builds_tree_from_json():
    tree = parse(DROUGHT)
    assert isinstance(tree, AndCondition)
    assert [type(c) for c in tree.children] == [Comparison, Comparison]
    assert (tree.children[0].sensor, tree.children[0].op, tree.children[0].value) == ("humidity", "<", 40)


def test_nested_composite_any_inside_all_inside_not():
    cond = {"not": {"all": [{"sensor": "co2", "op": ">", "value": 1000},
                            {"any": [{"sensor": "ph", "op": "<", "value": 5.5},
                                     {"sensor": "ph", "op": ">", "value": 6.5}]}]}}
    tree = parse(cond)
    assert isinstance(tree, NotCondition)
    assert isinstance(tree.child.children[1], OrCondition)
    assert tree.evaluate({"co2": 1200, "ph": 6.0}) is True    # ph normal -> iç koşul False -> NOT True
    assert tree.evaluate({"co2": 1200, "ph": 7.0}) is False


def test_every_node_shares_the_condition_interface():
    tree = parse({"not": DROUGHT})
    nodes = [tree, tree.child, *tree.child.children]
    assert all(isinstance(n, Condition) for n in nodes)


def test_comparison_all_operators_and_missing_sensor():
    v = {"temperature": 30}
    assert Comparison("temperature", "<", 31).evaluate(v)
    assert Comparison("temperature", "<=", 30).evaluate(v)
    assert Comparison("temperature", ">", 29).evaluate(v)
    assert Comparison("temperature", ">=", 30).evaluate(v)
    assert Comparison("temperature", "==", 30).evaluate(v)
    assert Comparison("temperature", "!=", 31).evaluate(v)
    assert Comparison("co2", ">", 1).evaluate(v) is False      # veri yok -> güvenli False


def test_unknown_operator_rejected():
    with pytest.raises(ValueError):
        Comparison("temperature", "~", 1)


def test_explain_text_matches_previous_format():
    v = {"humidity": 38.0, "temperature": 30.5}
    assert parse(DROUGHT).explain(v) == "humidity=38.0 < 40 AND temperature=30.5 > 30"
    assert parse({"any": DROUGHT["all"]}).explain(v) == "(humidity=38.0 < 40 OR temperature=30.5 > 30)"
    assert parse({"not": DROUGHT["all"][0]}).explain(v) == "NOT (humidity=38.0 < 40)"


def test_compile_caches_per_dict_object():
    a = {"sensor": "temperature", "op": ">", "value": 32}
    b = dict(a)                                       # aynı içerik, farklı sözlük
    assert compile_condition(a) is compile_condition(a)   # aynı sözlük -> aynı ağaç (önbellek)
    assert compile_condition(b) is not compile_condition(a)


def test_all_default_rules_parse():
    for rule in RULES:
        assert isinstance(parse(rule["when"]), Condition)
        if "release" in rule:
            assert isinstance(parse(rule["release"]), Condition)
