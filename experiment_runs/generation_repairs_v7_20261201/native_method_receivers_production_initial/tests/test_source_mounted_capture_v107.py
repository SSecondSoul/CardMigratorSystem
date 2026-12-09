"""Matching callback spelling cannot borrow an unproved module-level capture."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT

MODULE = PROJECT.parent / 'experiment_runs/v107_source_mounted_stage.cjs'


class SourceMountedCaptureTests(unittest.TestCase):
    def test_same_name_but_different_module_constant_is_not_a_complete_mounted_proof(self):
        source = '<template><p>{{width}}</p></template><script>const initialWidth=1;module.exports={data(){return {width:0}},mounted(){this.width=initialWidth},methods:{reset(){this.width=0}}}</script>'
        target = '<template><p>{{width}}</p></template><script>const san=require("san"),initialWidth=2;module.exports=san.defineComponent({initData(){return {width:0}},attached(){this.data.set("width",initialWidth)},reset(){this.data.set("width",0)}})</script>'
        proc = subprocess.run(['node', str(MODULE)], input=json.dumps({'source': source, 'code': target}).encode(),
                              capture_output=True, cwd=PROJECT, timeout=30)
        self.assertEqual(proc.returncode, 0)
        result = json.loads(proc.stdout)
        self.assertFalse(result['eligible'])
        self.assertIn('capture', result['error'])


if __name__ == '__main__':
    unittest.main()
