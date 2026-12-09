"""HTML quote encoding preserves complete expressions; no source API waiver."""
import unittest

from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.structure import compare_styles

ESCAPE = 'parsed_interpolation_quote_escape_v18'
DIRECTIVE = 'parsed_directive_quote_escape_v18'
CLOSE = 'source_owned_root_class_interpolation_close_v18'
ROOT_DATA = 'source_owned_root_class_data_path_v18'
SOURCE = r'''<template><main><quote-tile :loading="busy" :caption="caption" :rows="items"/><button @click="toggle">toggle</button></main></template><script>
const QuoteTile={name:'QuoteTile',props:['loading','caption','rows'],template:`<div class="tile" :class="{busy:loading}" :title="caption === 'on' ? 'a&quot;b' : 'no'"><span v-for="row in rows" :key="row.id">{{row.label}}</span></div>`};
export default {components:{QuoteTile},data(){return {busy:false,caption:'on',items:[{id:1,label:'first'}]}},methods:{toggle(){this.busy=!this.busy;this.caption=this.busy?'off':'on';this.items=[{id:1,label:this.busy?'second':'first'}]}}}</script><style>.busy{color:rgb(140,20,30)}</style>'''
TARGET = r'''<template><main><quote-tile loading="{{busy}}" caption="{{caption}}" rows="{{items}}"/><button on-click="toggle">toggle</button></main></template><script>
const san=require('san');const QuoteTile=san.defineComponent({name:'QuoteTile',dataTypes:{loading:san.DataTypes.bool,caption:san.DataTypes.string,rows:san.DataTypes.array},template:`<div class="tile{{this.data.get("loading") ? " busy" : ""}" title="{{caption === "on" ? 'a"b' : "no"}}"><span s-for="row in this.data.get("rows") trackby row.id">{{row.label}}</span></div>`});
module.exports=san.defineComponent({components:{'quote-tile':QuoteTile},initData(){return {busy:false,caption:'on',items:[{id:1,label:'first'}]}},toggle(){const busy=!this.data.get('busy');this.data.set('busy',busy);this.data.set('caption',busy?'off':'on');this.data.set('items',[{id:1,label:busy?'second':'first'}])}})</script><style>.busy{color:rgb(140,20,30)}</style>'''


class TemplateQuoteEncodingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.settings = load_settings(project_root=PROJECT, environ={})

    def norm(self, source=SOURCE, target=TARGET):
        return target_syntax(self.settings, source, target, normalize=True)

    @staticmethod
    def simple(template):
        return '<template>' + template + '</template><script>const san=require("san");module.exports=san.defineComponent({})</script>'

    def test_all_inline_regions_encode_quotes_and_close_only_proven_root_class(self):
        result = self.norm()
        self.assertEqual(result['after']['status'], 'pass', result)
        for rule in (ESCAPE, DIRECTIVE, CLOSE, ROOT_DATA):
            self.assertIn(rule, [c['rule'] for c in result['changes']])
        self.assertIn('row in rows trackby row.id', result['code'])
        self.assertEqual(self.norm(target=result['code'])['changes'], [])
        renamed = self.norm(SOURCE.replace('loading','waiting').replace('QuoteTile','BadgeDisplay'),
                            TARGET.replace('loading','waiting').replace('QuoteTile','BadgeDisplay'))
        self.assertEqual(renamed['after']['status'], 'pass', renamed)

    def test_html_single_quotes_and_directive_modifiers_keep_complete_operands(self):
        source = self.simple('<div>unchanged</div>')
        for raw, rule in (("<div title='{{caption === 'on' ? 'yes' : 'no'}}'></div>", ESCAPE),
                          ('<div on-click="stop:fire("picked", row)"></div>', DIRECTIVE),
                          ('<div s-if="caption === "on""></div>', DIRECTIVE)):
            with self.subTest(raw=raw):
                result = self.norm(source, self.simple(raw))
                self.assertEqual(result['after']['status'], 'pass', result)
                self.assertIn(rule, [c['rule'] for c in result['changes']])

    def test_literal_braces_and_object_literals_do_not_end_an_expression_early(self):
        for raw in ('<div title="{{caption + "}}"}}"></div>', '<div title="{{{text:"ok"}.text}}"></div>'):
            result = self.norm(self.simple('<div/>'), self.simple(raw))
            self.assertEqual(result['after']['status'], 'pass', result)
            self.assertIn(ESCAPE, [c['rule'] for c in result['changes']])

    def test_unknown_root_conditions_tokens_props_and_scopes_keep_the_missing_close(self):
        pairs = (
            (SOURCE, TARGET.replace('get("loading")', 'get("other")')),
            (SOURCE, TARGET.replace('" busy"', '" wrong"')),
            (SOURCE, TARGET.replace('" busy"', '"busy"')),
            (SOURCE, TARGET.replace('props:[', 'props:[').replace(': ""}', ': "extra"}')),
            (SOURCE.replace("'loading','caption','rows'", "'unknown','caption','rows'"), TARGET),
            (SOURCE.replace('<div class="tile"', '<div v-if="visible" class="tile"'), TARGET),
            (SOURCE.replace('<div class="tile"', '<div @click="act" class="tile"'), TARGET),
        )
        for source, target in pairs:
            with self.subTest(source=source, target=target):
                self.assertNotIn(CLOSE, [c['rule'] for c in self.norm(source, target)['changes']])

    def test_static_literals_comments_invalid_expressions_and_missing_markers_are_not_guessed(self):
        for raw in ('<div title="text "quote""></div>', '<div title="{{caption + "on" +}}"></div>',
                    '<div title="{{caption === "on" ? "yes" : "no"}"></div>',
                    '<div title="{{`contains"quote`}}"></div>'):
            with self.subTest(raw=raw):
                result = self.norm(self.simple('<div/>'), self.simple(raw))
                self.assertFalse(any(c['rule'] in (ESCAPE, DIRECTIVE, CLOSE) for c in result['changes']))
        safe = '<!-- <div title="{{"not markup"}}"> --><div>ok</div>'
        result = self.norm(self.simple('<div>ok</div>'), self.simple(safe))
        self.assertEqual(result['code'], self.simple(safe))

    def test_source_matched_props_title_class_and_loop_update_in_real_browser(self):
        result = self.norm()
        self.assertEqual(result['after']['status'], 'pass', result)
        observed = BrowserEvaluator(self.settings, profile(self.settings)).evaluate(SOURCE, result['code'], {}, [
            {'name': 'on', 'type': 'click', 'selector': 'button'},
            {'name': 'off', 'type': 'click', 'selector': 'button'}])
        self.assertFalse(observed['san']['errors'], observed['san']['errors'])
        for left, right in zip(observed['vue']['snapshots'], observed['san']['snapshots']):
            self.assertEqual(left['dom'], right['dom'])
            self.assertEqual(compare_styles(left['styles'], right['styles'])['similarity'], 1)
        self.assertIn('a"b', str(observed['san']['snapshots'][0]['dom']))
        self.assertIn('second', str(observed['san']['snapshots'][1]['dom']))


if __name__ == '__main__':
    unittest.main()
