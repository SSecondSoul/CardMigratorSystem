"""Source-owned raw prop reads in an initialization-only hook need recovery."""
import unittest
from test_initialization_phase_v8 import SOURCE,TARGET
from test_semantic_comparison_v1 import inspect
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile

START=TARGET.index('inited(){');END=TARGET.index('computed:',START)
RAW=TARGET[:START]+'''inited(){this.data.set('rows',JSON.parse(JSON.stringify(this.entries)));
this.data.set('chosenId',this.entries.length?this.entries[0].id:0)},'''+TARGET[END:]


class RawPropInitializationTests(unittest.TestCase):
    def test_declared_raw_prop_reads_are_repaired_not_preserved_in_san(self):
        r=inspect(SOURCE,RAW,True)
        self.assertIn('restored_source_pure_prop_data_initialization_phase',r['changes'])
        self.assertNotIn('this.entries',r['code'])
        self.assertIn('rows:[]',r['code'])
        self.assertEqual(inspect(SOURCE,r['code'],True)['code'],r['code'])

    def test_unknown_instance_state_effects_and_mutations_are_still_rejected(self):
        for code in (
            RAW.replace('this.entries','this.unknown'),
            RAW.replace("inited(){","inited(){this.fire('loaded');"),
            RAW.replace('this.entries.length','this.entries.push(1)'),
            RAW.replace('this.entries.length','this[external].length'),
        ):
            self.assertNotIn('restored_source_pure_prop_data_initialization_phase',inspect(SOURCE,code,True)['changes'])

    def test_actual_browser_nondefault_props_and_interaction_keep_source_initialization(self):
        r=inspect(SOURCE,RAW,True);settings=load_settings(project_root=PROJECT,environ={})
        props={'entries':[{'id':8,'name':'A'},{'id':9,'name':'B'}]}
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,r['code'],props,
            [{'name':'pick','type':'click','selector':'button'}])
        self.assertFalse(raw['san']['errors'],raw['san']['errors'])
        self.assertFalse(raw['san']['warnings'],raw['san']['warnings'])
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):self.assertEqual(a['dom'],b['dom'])


if __name__=='__main__':unittest.main()
