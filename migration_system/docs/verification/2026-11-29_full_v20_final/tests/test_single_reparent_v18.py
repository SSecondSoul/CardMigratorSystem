"""Move one unchanged, unique native subtree only with complete source proof."""
import unittest

from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.structure import compare_styles

BLOCK_VUE = '''<section v-if="visible" :class="issues.length ? 'flag bad' : 'flag good'"><h3>{{issues.length ? 'issues' : 'ready'}}</h3><ul><li v-for="issue in issues" :key="issue">{{issue}}</li></ul></section>'''
BLOCK_SAN = '''<section s-if="visible" class="{{issues.length ? 'flag bad' : 'flag good'}}"><h3>{{issues.length ? 'issues' : 'ready'}}</h3><ul><li s-for="issue in issues trackby issue">{{issue}}</li></ul></section>'''
SOURCE = '<template><section class="layout"><button @click="reveal">show</button><div class="work"><aside>left</aside><main><p>fixed</p>' + BLOCK_VUE + '</main><aside>right</aside></div></section></template><script>export default {data(){return {visible:false,issues:["one","two"]}},methods:{reveal(){this.visible=true}}}</script><style>.work main>.flag{padding:9px;color:rgb(140,20,30)}</style>'
TARGET = '<template><section class="layout"><button on-click="reveal">show</button><div class="work"><aside>left</aside><main><p>fixed</p></main><aside>right</aside></div>' + BLOCK_SAN + '</section></template><script>const san=require("san");module.exports=san.defineComponent({initData(){return {visible:false,issues:["one","two"]}},reveal(){this.data.set("visible",true)}})</script><style>.work main>.flag{padding:9px;color:rgb(140,20,30)}</style>'
RULE = 'source_proven_single_subtree_reparent_v18'


class SingleReparentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.settings = load_settings(project_root=PROJECT, environ={})

    def norm(self, source=SOURCE, target=TARGET):
        return target_syntax(self.settings, source, target, normalize=True)

    def test_unique_subtree_moves_unchanged_bytes_to_source_parent(self):
        result = self.norm()
        self.assertIn(RULE, [c['rule'] for c in result['changes']])
        self.assertIn('<p>fixed</p>' + BLOCK_SAN + '</main>', result['code'])
        self.assertEqual(result['code'].count(BLOCK_SAN), 1)
        self.assertEqual(result['code'].split('<script>')[1], TARGET.split('<script>')[1])
        following = self.norm(target=result['code'])
        self.assertNotIn(RULE, [c['rule'] for c in following['changes']])
        self.assertEqual(self.norm(target=following['code'])['changes'], [])
        renamed = self.norm(SOURCE.replace('visible', 'expanded').replace('issues', 'warnings'),
                            TARGET.replace('visible', 'expanded').replace('issues', 'warnings'))
        self.assertIn(RULE, [c['rule'] for c in renamed['changes']])

    def test_insert_before_the_proven_next_sibling_not_always_parent_end(self):
        source = SOURCE.replace(BLOCK_VUE + '</main>', BLOCK_VUE + '<footer>after</footer></main>')
        target = TARGET.replace('<p>fixed</p></main>', '<p>fixed</p><footer>after</footer></main>')
        result = self.norm(source, target)
        self.assertIn(RULE, [c['rule'] for c in result['changes']])
        self.assertIn(BLOCK_SAN + '<footer>after</footer>', result['code'])

    def test_different_condition_text_or_binding_never_reuses_source_subtree(self):
        for target in (TARGET.replace('s-if="visible"', 's-if="other"'),
                       TARGET.replace("'ready'", "'lost'"),
                       TARGET.replace('trackby issue', 'trackby issue.id'),
                       TARGET.replace("'flag bad'", "'flag wrong'")):
            with self.subTest(target=target):
                self.assertNotIn(RULE, [c['rule'] for c in self.norm(target=target)['changes']])

    def test_events_custom_nodes_loop_or_conditional_ancestors_are_out_of_scope(self):
        pairs = (
            (SOURCE.replace('<h3>', '<h3 @click="reveal">'), TARGET.replace('<h3>', '<h3 on-click="reveal">')),
            (SOURCE.replace('<h3>', '<custom-box>').replace('</h3>', '</custom-box>'),
             TARGET.replace('<h3>', '<custom-box>').replace('</h3>', '</custom-box>')),
            (SOURCE.replace('<main>', '<main v-for="group in issues">'),
             TARGET.replace('<main>', '<main s-for="group in issues">')),
            (SOURCE.replace('<main>', '<main v-if="visible">'),
             TARGET.replace('<main>', '<main s-if="visible">')),
            (SOURCE.replace('<main>', '<main @click="reveal">'),
             TARGET.replace('<main>', '<main on-click="reveal">')),
        )
        for source, target in pairs:
            with self.subTest(source=source):
                self.assertNotIn(RULE, [c['rule'] for c in self.norm(source, target)['changes']])

    def test_ambiguous_blocks_mixed_text_wrong_parent_or_malformed_tags_are_refused(self):
        pairs = (
            (SOURCE.replace(BLOCK_VUE, BLOCK_VUE + BLOCK_VUE), TARGET.replace(BLOCK_SAN, BLOCK_SAN + BLOCK_SAN)),
            (SOURCE.replace('<p>fixed</p>', 'prefix<p>fixed</p>'),
             TARGET.replace('<p>fixed</p>', 'prefix<p>fixed</p>')),
            (SOURCE, TARGET.replace('<main>', '<main class="foreign">')),
            (SOURCE, TARGET.replace('</main>', '')),
        )
        for source, target in pairs:
            with self.subTest(target=target):
                self.assertNotIn(RULE, [c['rule'] for c in self.norm(source, target)['changes']])

    def test_hidden_block_is_checked_after_showing_with_real_dom_and_styles(self):
        result = self.norm()
        self.assertIn(RULE, [c['rule'] for c in result['changes']])
        observed = BrowserEvaluator(self.settings, profile(self.settings)).evaluate(SOURCE, result['code'], {}, [
            {'name': 'reveal', 'type': 'click', 'selector': 'button'}])
        self.assertFalse(observed['san']['errors'], observed['san']['errors'])
        for left, right in zip(observed['vue']['snapshots'], observed['san']['snapshots']):
            self.assertEqual(left['dom'], right['dom'])
            self.assertEqual(compare_styles(left['styles'], right['styles'])['similarity'], 1)
        self.assertIn('one', str(observed['san']['snapshots'][-1]['dom']))


if __name__ == '__main__':
    unittest.main()
