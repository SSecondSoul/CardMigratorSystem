"""Local analysis-only unit fixtures, never migration/model/DB evidence."""
from copy import deepcopy
from contextlib import redirect_stdout
from hashlib import sha256
import io,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import analyze_real_v4 as subject


def row(name,passed):
    return {'sample_id':name,'component':'AnyComponent'+name,'complexity':'medium',
        'source_sha256':'source-'+name,'migration_id':'job-'+name,'passed':passed,
        'status':'finished' if passed else 'failed','stop_reason':'quality_checked',
        'final_diagnostic_codes':[] if passed else ['rendered_dom_mismatch'],
        'model_calls':2,'known_tokens':42,'report':'batch/'+name+'/report.json'}


class ComparisonTests(unittest.TestCase):
    def test_unknown_usage_remains_a_lower_bound_and_versions_are_not_pooled(self):
        rows=[{'batch':'old','model_calls':2,'unknown_calls':0,'known_tokens':50,'usage_complete':True},
              {'batch':'new','model_calls':2,'unknown_calls':1,'known_tokens':20,'usage_complete':False},
              {'batch':'new','model_calls':1,'unknown_calls':0,'known_tokens':30,'usage_complete':True}]
        saved=deepcopy(rows);result=subject.usage_by_batch(rows)
        self.assertEqual(result['old']['token_interpretation'],'complete_recorded_total')
        self.assertEqual(result['new']['token_interpretation'],'known_lower_bound_not_total')
        self.assertEqual(result['new']['known_tokens'],50)
        self.assertEqual(result['new']['calls_with_receipts'],2)
        self.assertEqual(result['new']['unknown_calls'],1)
        self.assertFalse(result['new']['usage_complete'])
        self.assertEqual(rows,saved)

    def test_all_four_transitions_keep_real_sources_versions_and_costs_separate(self):
        old=[row('a',True),row('b',False),row('c',True),row('d',False)]
        new=[row('a',True),row('b',True),row('c',False),row('d',False)]
        saved=deepcopy((old,new));result=subject.compare_rows(old,new)
        self.assertEqual([r['transition'] for r in result],['kept_pass','gained_pass','lost_pass','still_not_passed'])
        self.assertEqual(result[2]['new_diagnostic_codes'],['rendered_dom_mismatch'])
        self.assertEqual(result[1]['old_model_calls'],2)
        self.assertEqual((old,new),saved)

    def test_changed_source_stratum_duplicates_or_missing_samples_cannot_be_paired(self):
        a=[row('x',False)];b=[row('x',True)]
        variants=[[],[b[0],b[0]],[{**b[0],'source_sha256':'changed'}],[{**b[0],'complexity':'simple'}]]
        for candidate in variants:
            with self.subTest(candidate=candidate),self.assertRaises(ValueError):subject.compare_rows(a,candidate)

    def test_running_batch_does_not_create_a_full_seventy_analysis(self):
        with tempfile.TemporaryDirectory(prefix='cardmig-analysis-test-') as directory:
            root=Path(directory)
            for name,count,state in ((subject.OLD,70,'completed'),(subject.NEW,28,'running')):
                path=root/name;path.mkdir();(path/'checkpoint.json').write_text(json.dumps({'status':state,'results':{str(i):{} for i in range(count)}}),encoding='utf-8')
            stream=io.StringIO()
            with patch.object(subject,'RUNS',root),patch('sys.argv',['analyze_real_v4.py']),patch.object(subject,'collect') as collect,redirect_stdout(stream):
                self.assertEqual(subject.main(),2);collect.assert_not_called()
            self.assertFalse((root/'analysis_real_v4_vs_v3_20261127').exists())
            self.assertFalse(json.loads(stream.getvalue())['analysis_written'])

    def test_operational_incident_keeps_denominator_and_requires_matching_job_and_file_hash(self):
        with tempfile.TemporaryDirectory(prefix='cardmig-incident-test-') as directory:
            root=Path(directory);batch=root/'batch';folder=batch/'operational_incidents';folder.mkdir(parents=True)
            failure=batch/'samples/x/failure.json';failure.parent.mkdir(parents=True);failure.write_text('{}',encoding='utf-8')
            value={'batch_id':'batch','sample_id':'x','migration_id':'job-x','classification':'requires_review',
                'job_observation':{'failure_file':'samples/x/failure.json','failure_file_sha256':sha256(failure.read_bytes()).hexdigest()}}
            record=folder/'incident.json';record.write_text(json.dumps(value),encoding='utf-8')
            with patch.object(subject,'RUNS',root):
                result=subject.incidents_for(batch,[row('x',False)])
                self.assertTrue(result[0]['all70_denominator_unchanged'])
                failure.write_text('{"changed":true}',encoding='utf-8')
                with self.assertRaisesRegex(ValueError,'hash_mismatch'):subject.incidents_for(batch,[row('x',False)])
                value['migration_id']='other';record.write_text(json.dumps(value),encoding='utf-8')
                with self.assertRaisesRegex(ValueError,'job_mismatch'):subject.incidents_for(batch,[row('x',False)])

    def test_resume_decision_preserves_unknown_outcome_and_checks_explicit_authority(self):
        with tempfile.TemporaryDirectory(prefix='cardmig-decision-test-') as directory:
            root=Path(directory);batch=root/'batch';folder=batch/'operational_decisions';folder.mkdir(parents=True)
            report=batch/'samples/x/report.json';report.parent.mkdir(parents=True)
            recorded={'status':'review_required','unknown_calls':1,'calls':[{'ordinal':2,'status':'unknown'}]}
            report.write_text(json.dumps(recorded),encoding='utf-8')
            manifest=report.parent/'SHA256SUMS.txt';manifest.write_text('fixture',encoding='utf-8')
            value={'batch_id':'batch','review_sample':'x','review_job_id':'job-x',
                'decision_source':'explicit_user_confirmation','user_confirmation':'continue other samples',
                'retry_unknown_call':False,'replace_old_result':False,'change_protocol_or_implementation':False,
                'keep_review_sample_in_denominator':True,'review_report_sha256':subject.hashed(report),
                'review_export_manifest_sha256':subject.hashed(manifest),'review_calls_before_resume':recorded['calls']}
            record=folder/'resume.json';record.write_text(json.dumps(value),encoding='utf-8')
            sample={**row('x',False),'report':'batch/samples/x/report.json'}
            with patch.object(subject,'RUNS',root):
                result=subject.decisions_for(batch,[sample])
                self.assertTrue(result[0]['preserved_unknown_calls'])
                self.assertTrue(result[0]['all70_denominator_unchanged'])
                for key,new in (('retry_unknown_call',True),('replace_old_result',True),
                                ('change_protocol_or_implementation',True),('user_confirmation',''),
                                ('decision_source','implicit'),('review_job_id','wrong'),
                                ('review_calls_before_resume',[]),('review_report_sha256','changed'),
                                ('review_export_manifest_sha256','changed')):
                    with self.subTest(field=key):
                        record.write_text(json.dumps({**value,key:new}),encoding='utf-8')
                        with self.assertRaises(ValueError):subject.decisions_for(batch,[sample])
                record.write_text(json.dumps(value),encoding='utf-8')
                with self.assertRaisesRegex(ValueError,'outcome_changed'):
                    subject.decisions_for(batch,[{**sample,'passed':True}])


if __name__=='__main__':unittest.main()
