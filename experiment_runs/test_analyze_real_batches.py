"""Analysis safeguards; synthetic records are not migration quality evidence."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import analyze_real_batches as subject
from test_analyze_real_v4 import row


class AnalysisTests(unittest.TestCase):
    def fixtures(self):
        old = [{**row(str(i), i < 48), 'batch': 'old', 'unknown_calls': 0,
                'usage_complete': True, 'missing_receipts_unknown_outcome': 0}
               for i in range(70)]
        new = [{**r, 'batch': 'new', 'passed': int(r['sample_id']) < 51} for r in old]
        protocols = {key: {field: [] for field in subject.COMPARABLE} for key in ('old', 'new')}
        return old + new, protocols

    def test_exact_pairing_keeps_versions_and_costs_separate(self):
        rows, protocols = self.fixtures()
        saved = deepcopy(rows)
        summary, pairs, remaining = subject.summarize(rows, protocols, 'old', 'new')
        self.assertEqual((summary['old_passed'], summary['new_passed']), (48, 51))
        self.assertEqual(summary['transitions'], {'kept_pass': 48, 'gained_pass': 3,
                                                'lost_pass': 0, 'still_not_passed': 19})
        self.assertEqual(summary['remaining_failure_count'], 19)
        self.assertEqual(set(summary['usage_by_batch']), {'old', 'new'})
        self.assertEqual(len(pairs), 70)
        self.assertEqual(len(remaining), 70)
        self.assertEqual(rows, saved)

    def test_changed_controls_are_disclosed_not_hidden(self):
        rows, protocols = self.fixtures()
        protocols['new']['max_repair_rounds'] = 99
        summary, _, _ = subject.summarize(rows, protocols, 'old', 'new')
        self.assertFalse(summary['controlled_configuration_equal'])
        self.assertFalse(summary['protocol_comparison']['max_repair_rounds']['same'])

    def test_changed_sources_missing_samples_and_duplicates_refuse_pairing(self):
        rows, protocols = self.fixtures()
        for variant in (rows[:-1], rows + [rows[-1]],
                        rows[:-1] + [{**rows[-1], 'source_sha256': 'changed'}]):
            with self.subTest(length=len(variant)), self.assertRaises(ValueError):
                subject.summarize(variant, protocols, 'old', 'new')

    def test_live_batch_writes_no_full_batch_analysis(self):
        with tempfile.TemporaryDirectory(prefix='cardmig-pair-test-') as directory:
            root = Path(directory)
            for key, count, state in (('old', 70, 'completed'), ('new', 47, 'running')):
                folder = root / key
                folder.mkdir()
                (folder / 'checkpoint.json').write_text(json.dumps(
                    {'status': state, 'results': {str(i): {} for i in range(count)}}), encoding='utf-8')
            with patch.object(subject.coverage, 'collect') as collect:
                result = subject.analyze(root, 'old', 'new', 'comparison')
                self.assertEqual(result['status'], 'not_ready')
                collect.assert_not_called()
            self.assertFalse((root / 'comparison').exists())

    def test_identical_batches_or_existing_output_or_escaping_paths_refuse(self):
        with tempfile.TemporaryDirectory(prefix='cardmig-pair-test-') as directory:
            root = Path(directory)
            (root / 'existing').mkdir()
            for old, new, output in (('old', 'old', 'out'), ('old', 'new', 'existing'),
                                     ('../old', 'new', 'out'), ('old', 'new', '../out')):
                with self.subTest(output=output), self.assertRaises(ValueError):
                    subject.analyze(root, old, new, output)


if __name__ == '__main__':
    unittest.main()
