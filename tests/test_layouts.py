"""The five synthetic layouts load, and controller starts behave with and without a networks file."""
import tempfile
from pathlib import Path

import xlights_layout

import fixtures


def _load(make):
    with tempfile.TemporaryDirectory() as d:
        show = make(Path(d))
        return show, xlights_layout.load(show)


def test_starter_house_roles_and_groups():
    with tempfile.TemporaryDirectory() as d:
        show = fixtures.starter(Path(d))
        L = xlights_layout.load(show)
        roles = {m['role'] for m in L['models'].values()}
        assert {'roofline', 'outline', 'arch'} <= roles
        assert len(L['models']) == 8
        assert {'Yard Left', 'Yard Right', 'Whole House', 'Roofline'} <= set(L['groups'])
        assert all(m['start'] for m in L['models'].values())
        assert not L['needs_networks']
        assert L['networks_file'] is None
        assert not (show / 'xlights_networks.xml').exists()


def test_matrix_tree_node_counts():
    with tempfile.TemporaryDirectory() as d:
        show = fixtures.matrix_tree(Path(d))
        L = xlights_layout.load(show)
        assert L['models']['Mega Tree']['nodes'] == 16 * 50
        assert L['models']['Mega Tree']['role'] == 'mega_tree'
        assert L['models']['Screen Left']['nodes'] == 2 * 4
        assert L['models']['Screen Left']['role'] == 'matrix'
        assert L['models']['Ribbon']['role'] == 'matrix'
        assert L['models']['Screen Right']['nodes'] == 8 * 16
        assert len(L['models']) >= 5


def test_submodel_only_and_nested_groups():
    with tempfile.TemporaryDirectory() as d:
        show = fixtures.submodel_groups(Path(d))
        L = xlights_layout.load(show)
        span = L['groups']['Span']
        assert span['models'] == ['Roof A/East', 'Wall B/Top']
        assert span['submodels'] == ['Roof A/East', 'Wall B/Top']
        assert all('/' in m for m in span['models'])
        nested = L['groups']['Nested Span']
        assert nested['models'] == ['Roof A/East', 'Wall B/Top']
        assert L['groups']['Dead Subs']['models'] == ['Tree C/Branch']
        assert L['models']['Tree C']['active'] is False
        assert L['models']['Roof A']['submodels'] == ['East', 'West']


def test_controller_starts_without_networks_file():
    with tempfile.TemporaryDirectory() as d:
        show = fixtures.controller_starts(Path(d))
        assert not (show / 'xlights_networks.xml').exists()
        L = xlights_layout.load(show)
        assert L['networks_file'] is None
        assert set(L['needs_networks']) == {'Box Prop', 'Uni Prop'}
        assert L['models']['Plain']['start'] == 1
        assert L['models']['Plain']['channels'] == 30
        assert L['models']['Chained']['start'] == 31
        assert L['models']['Box Prop']['start'] is None
        assert L['models']['Uni Prop']['start'] is None
        nets = fixtures.networks_xml(Path(d) / 'controllers.xml')
        assert nets.parent != show
        placed = xlights_layout.load(show, networks=nets)
        assert placed['models']['Box Prop']['start'] == 100
        assert placed['models']['Uni Prop']['start'] == 200
        assert placed['models']['Plain']['start'] == 1
        assert placed['models']['Chained']['start'] == 31


def test_dense_house_has_many_models_and_nested_street_groups():
    with tempfile.TemporaryDirectory() as d:
        show = fixtures.dense(Path(d))
        L = xlights_layout.load(show)
        assert len(L['models']) >= 24
        assert len(L['groups']) >= 6
        assert L['groups']['North Block']['members'] == ['A House', 'B House']
        assert 'A House' in L['groups']['All Display']['members']
        assert 'A Spare' in L['groups']['A House']['members']
        assert L['models']['A Spare']['active'] is False
        assert all(m['start'] for m in L['models'].values())
