"""No Date constructor/prototype replacement is needed to pair random inputs."""
from unittest.mock import patch
import unittest
import test_seed_epoch_inputs_v72 as previous
from test_modular_system import PROJECT
from card_migration_system.stages.dom_comparison import compare_dom

STAGE=PROJECT.parent/'experiment_runs/v86_random_only_eval_stage.mjs'


def evaluate(source,code,actions=None):
    with patch.object(previous,'STAGE',STAGE):return previous.evaluate(source,code,actions)


class RandomOnlyInputTests(unittest.TestCase):
    def test_native_date_constructor_and_prototype_identity_remain_unchanged(self):
        source=previous.SOURCE.replace('trusted:false','trusted:false,dateIdentity:new Date().constructor===Date,prototypeIdentity:Date.prototype.constructor===Date')
        target=previous.TARGET.replace('trusted:false','trusted:false,dateIdentity:new Date().constructor===Date,prototypeIdentity:Date.prototype.constructor===Date')
        source=source.replace('{{value}}|','{{dateIdentity}}|{{prototypeIdentity}}|{{value}}|')
        target=target.replace('{{value}}|','{{dateIdentity}}|{{prototypeIdentity}}|{{value}}|')
        raw=evaluate(source,target)
        for side in ('vue','san'):
            self.assertEqual(raw[side]['errors'],[],raw[side]['errors'])
            self.assertTrue(raw[side]['runtime_inputs']['date_not_replaced'])
            self.assertIn('#text:true|true|',str(raw[side]['snapshots'][0]['dom']))
        self.assertEqual(compare_dom(raw['vue']['snapshots'][0]['dom'],raw['san']['snapshots'][0]['dom'])['raw_metric']['distance'],0)

    def test_native_elapsed_timer_and_trusted_clicks_still_run(self):
        raw=evaluate(previous.SOURCE,previous.TARGET,[{'name':'draw','type':'click','selector':'button'}])
        for side in ('vue','san'):
            self.assertEqual(raw[side]['errors'],[])
            self.assertGreater(raw[side]['runtime_inputs']['clock_end_ms']-raw[side]['runtime_inputs']['clock_start_ms'],100)
            self.assertIn('|true|true',str(raw[side]['snapshots'][-1]['dom']))
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0)

    def test_an_extra_random_draw_is_a_visible_difference_not_a_normalized_away_value(self):
        target=previous.TARGET.replace('value:Math.random()','value:(Math.random(),Math.random())')
        raw=evaluate(previous.SOURCE,target)
        self.assertGreater(compare_dom(raw['vue']['snapshots'][0]['dom'],raw['san']['snapshots'][0]['dom'])['raw_metric']['distance'],0)


if __name__=='__main__':unittest.main()
