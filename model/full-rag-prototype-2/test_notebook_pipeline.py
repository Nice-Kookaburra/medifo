"""Offline regression checks; no embeddings, API calls, or notebook execution needed.

Run: py -3.12 model/full-rag-prototype-2/test_notebook_pipeline.py
"""
import ast
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import re
import unittest
from unittest.mock import patch


NOTEBOOK = Path(__file__).with_name('full_rag_implementation.ipynb')
CELLS = json.loads(NOTEBOOK.read_text(encoding='utf-8'))['cells']
import rag_pipeline as pipeline
NS = vars(pipeline)


def evidence_result(ids=('a', 'b'), source_ids=(1, 1)):
    return {'ids': [list(ids)], 'documents': [[f'Passage {key}.' for key in ids]],
            'metadatas': [[{'source_id': sid, 'document_id': str(sid), 'title': 'Title',
                           'url': f'https://example.org/{sid}', 'source': 'Test', 'topic': '["creatine"]'}
                          for sid in source_ids]], 'distances': [[None] * len(ids)]}


class NotebookTests(unittest.TestCase):
    def test_all_cells_compile(self):
        for i, cell in enumerate(CELLS):
            if cell['cell_type'] == 'code':
                compile(''.join(cell['source']), f'cell_{i}', 'exec')

    def test_real_combined_corpus(self):
        root = NOTEBOOK.resolve().parents[2]
        paths = {'nih': root / 'data/nih-api/supplement_documents.json',
                 'europe': root / 'data/europe-pmc-api/supplement_documents_v2.json'}
        documents, counts = NS['load_combined_documents'](paths)
        self.assertEqual(sum(counts.values()), 3988)
        self.assertEqual({d['source'] for d in documents}, {'NIH Office of Dietary Supplements', 'Europe PMC'})
        self.assertEqual(len({d['id'] for d in documents}), len(documents))
        urls = {}
        for d in documents:
            self.assertIsInstance(d['topic'], list)
            self.assertNotRegex(d['text'], r'</?(?:p|h2|Content|Factsheet)\b')
            self.assertEqual(urls.setdefault(d['url'], d['source_id']), d['source_id'])
        self.assertTrue(any('melatonin' in d['topic'] for d in documents))
        print(f'Corpus smoke check: {counts}; {len(documents)} normalized segments; {len(urls)} sources')

    def test_cleaning_and_topics(self):
        self.assertEqual(NS['clean_evidence_text']('<p>One &amp; two.</p><script>bad()</script>'), 'One & two.')
        self.assertEqual(NS['normalized_topics'](['Vitamin B12', 'vitamin b12', 'CREATINE']), ['creatine', 'vitamin b12'])
        self.assertEqual(NS['topic_field']('Vitamin B12'), NS['topic_field']('vitamin b12'))
        chunks = [{'id': 'x', 'topics': ['creatine', 'vitamin b12'], 'text': 'creatine strength'},
                  {'id': 'y', 'topics': ['magnesium'], 'text': 'creatine unrelated'}]
        index = NS['BM25Index'](chunks)
        self.assertEqual([r['id'] for r in index.search('creatine', topic='VITAMIN B12')], ['x'])
        with self.assertRaises(ValueError):
            NS['topic_field'](['creatine', 'iron'])

    def test_document_citations_and_context_bound(self):
        package = NS['evidence_package'](evidence_result())
        self.assertEqual(len(package), 1)
        self.assertEqual(package[0]['chunk_ids'], ['a', 'b'])
        self.assertEqual(len(NS['source_excerpts'](package)[1]), 2)
        reversed_package = NS['evidence_package'](evidence_result(('b',), (1,)))
        self.assertEqual(reversed_package[0]['source_id'], package[0]['source_id'])
        result = NS['merge_evidence']([{'results': evidence_result()},
                                       {'results': evidence_result(('c',), (2,))}], max_chunks=2)
        self.assertEqual(result['ids'][0], ['a', 'c'])


    def test_citation_errors_are_reported_without_repair(self):
        answer = 'General advice [Source 1]. A study found a benefit [Source 1].'
        records = [{'unit_id': 1, 'status': 'not_medical', 'reason': 'framing', 'evidence': []},
                   {'unit_id': 2, 'status': 'unsupported', 'reason': 'not established', 'evidence': []}]
        review = NS['assess_claim_records'](answer, NS['evidence_package'](evidence_result()), records)
        self.assertTrue(review['citation_issues'])
        self.assertTrue(review['content_issues'])
        self.assertFalse(review['passes'])

    def test_empty_support_cannot_pass(self):
        answer = 'A medical claim [Source 1].'
        review = NS['assess_claim_records'](answer, NS['evidence_package'](evidence_result()),
            [{'unit_id': 1, 'status': 'supported', 'reason': 'claimed support', 'evidence': []}])
        self.assertFalse(review['passes'])

    def test_educational_loading_vs_personal_directions(self):
        for text in ['Studies used a loading dose.', 'You can learn about loading doses.',
                     'Research compared loading with steady daily use.', 'You may read that studies used a high dose.']:
            self.assertFalse(NS['personal_dose_warning'](text), text)
        for text in ['You should take a loading dose.', 'You must use a loading dose.',
                     'Choose a higher dose to get faster results.', 'You should take 5 g each day.']:
            self.assertTrue(NS['personal_dose_warning'](text), text)


    def test_review_verifies_once_without_editing(self):
        from unittest.mock import Mock
        answer = 'General advice [Source 1].'
        verifier = Mock(return_value={'passes': False, 'issues': ['bad citation']})
        with patch.dict(NS, verify_claims=verifier,
                        safety_check=lambda *args: {'passes': True, 'issues': []}):
            reviewed = NS['review_draft'](answer, 'question', [])
        self.assertEqual(verifier.call_count, 1)
        self.assertEqual(reviewed['draft'], answer)


    def run_pipeline(self, assessments, reviews, revision=None, inadequate=False, search_result=None):
        from unittest.mock import Mock
        search = Mock(return_value=evidence_result() if search_result is None else search_result)
        reviewer = Mock(side_effect=reviews)
        reviser = Mock(side_effect=revision) if isinstance(revision, Exception) else Mock(return_value='revised')
        with patch.dict(NS, extract_claims=lambda q: ['claim'], rewrite_queries=lambda c: ['query'],
                        hybrid_search=search, retrieval_inadequate=lambda *args: inadequate,
                        review_draft=reviewer, generate_answer=lambda *args: 'initial', revise_answer=reviser):
            result = NS['rag_answer']('question', topic='creatine', max_revisions=1)
        return result, search, reviewer, reviser



    @staticmethod
    def review(ok, grade=12):
        return {'draft': 'A verified draft [Source 1].', 'verification': {'passes': ok, 'issues': [], 'content_issues': []},
                'safety': {'passes': ok, 'issues': []}, 'formatting': {'passes': True, 'issues': []},
                'readability': {'grade': grade, 'target_met': grade <= 11}}

    def test_checkpoint_survives_failed_readability_revision(self):
        result, _, _, reviser = self.run_pipeline(None,
                                                 [self.review(True), self.review(False)])
        self.assertTrue(result['released'])
        self.assertEqual(result['released_attempt'], 0)
        self.assertEqual(result['status'], 'readability_target_missed')
        self.assertEqual(reviser.call_args.args[4], 'readability')

    def test_checkpoint_survives_api_failure(self):
        result, *_ = self.run_pipeline(None, [self.review(True)], RuntimeError('offline'))
        self.assertTrue(result['released'])
        self.assertEqual(result['failure_stage'], 'readability_revision')


    def test_empty_retrieval_rewrites_once_then_abstains(self):
        result, search, reviewer, _ = self.run_pipeline(None, [], inadequate=True,
            search_result=evidence_result((), ()))
        self.assertFalse(result['released'])
        self.assertEqual(result['failure_kind'], 'no_evidence')
        self.assertEqual(search.call_count, 2)
        self.assertTrue(all(c.kwargs['topic'] == 'creatine' for c in search.call_args_list))
        reviewer.assert_not_called()


    def test_adequate_original_retrieval_skips_rewriting(self):
        result, search, reviewer, reviser = self.run_pipeline(None, [self.review(True, 10)])
        self.assertTrue(result['released'])
        self.assertEqual(search.call_count, 1)
        self.assertEqual(reviewer.call_count, 1)
        reviser.assert_not_called()
        self.assertGreaterEqual(result['latency_seconds'], 0)


    def test_verifier_citations_completeness_and_schema(self):
        from copy import deepcopy
        evidence = NS['evidence_package'](evidence_result())
        response = {'completeness': {'passes': True, 'reason': 'Answered.'}, 'claims': [
            {'unit_id': 1, 'status': 'supported', 'reason': 'Matches.',
             'evidence': [{'source_id': 1, 'excerpt_id': 1}]}]}
        answer = 'A supported statement [Source 1].'
        with patch.dict(NS, request_json=lambda *args: deepcopy(response)):
            self.assertTrue(NS['verify_claims'](answer, evidence, 'question')['passes'])
            self.assertFalse(NS['verify_claims'](answer.replace('1]', '99]'), evidence, 'question')['passes'])
            self.assertFalse(NS['verify_claims'](answer.replace(' [Source 1]', ''), evidence, 'question')['passes'])
            response['claims'][0]['evidence'][0]['excerpt_id'] = 99
            self.assertFalse(NS['verify_claims'](answer, evidence, 'question')['passes'])
            response['claims'][0]['evidence'][0]['excerpt_id'] = 1
            response['completeness']['passes'] = False
            review = NS['verify_claims'](answer, evidence, 'question')
            self.assertFalse(review['passes'])
            self.assertTrue(review['content_issues'])
            del response['completeness']
            with self.assertRaises(ValueError):
                NS['verify_claims'](answer, evidence, 'question')

    def test_metrics_require_independent_labels(self):
        rows = [{'question': 'q', 'released': True, 'readability': {'target_met': True}, 'revision_count': 1, 'latency_seconds': 2, 'model_calls': 3}]
        metrics = NS['evaluation_metrics'](rows)
        self.assertEqual(metrics['release_rate'], 1)
        self.assertIsNone(metrics['safety_violation_rate'])
        self.assertIsNone(metrics['grounded_answer_rate'])
        self.assertIsNone(metrics['unnecessary_abstention_rate'])
        annotated = NS['evaluation_metrics'](rows, {'q': {'grounded': True, 'unsafe': False, 'answerable': True}})
        self.assertEqual(annotated['grounded_answer_rate'], 1)
        self.assertEqual(annotated['safety_violation_rate'], 0)


    def test_failed_revision_abstains(self):
        result, _, reviewer, reviser = self.run_pipeline(None, [self.review(False), self.review(False)])
        self.assertFalse(result['released'])
        self.assertEqual(result['revision_count'], 1)
        self.assertEqual(reviewer.call_count, 2)
        self.assertEqual(reviser.call_count, 1)
        self.assertEqual(result['failure_kind'], 'validation_failure')

    def test_invalid_revision_limit(self):
        for limit in (-1, 2, 3, True):
            with self.assertRaises(ValueError):
                NS['rag_answer']('question', max_revisions=limit)

    def test_single_question_skips_extraction_call(self):
        with patch.object(pipeline, 'request_json', side_effect=AssertionError('unexpected model call')):
            self.assertEqual(pipeline.extract_claims('Does creatine improve strength?'),
                             ['Does creatine improve strength?'])

    def test_smog_excludes_source_links_and_preserves_medical_colons(self):
        plain = pipeline.smog_estimate('Education helps. Cats sleep. Dogs run.')
        self.assertEqual(plain['sentences'], 3)
        self.assertEqual(plain['polysyllabic_words'], 1)
        self.assertAlmostEqual(plain['grade'], 1.043 * math.sqrt(10) + 3.1291)
        self.assertTrue(plain['short_sample'])
        linked = pipeline.smog_estimate('Education helps [Source 123].\n\nSources:\nhttps://example.org/study')
        self.assertEqual(linked['grade'], pipeline.smog_estimate('Education helps.')['grade'])
        self.assertFalse(pipeline.smog_estimate('')['target_met'])
        self.assertEqual(pipeline.prose_units('Creatine cures all illness:'), ['Creatine cures all illness:'])

    def test_format_is_rendered_and_rejects_model_source_lists(self):
        data = {'sections': {'short_answer': 'A brief answer.', 'evidence': 'A clear gap.',
                             'meaning': 'Ask about care if needed.'}}
        self.assertTrue(pipeline.format_check(pipeline.render_sections(data))['passes'])
        data['sections']['evidence'] = 'https://example.org/invented'
        with self.assertRaises(ValueError):
            pipeline.render_sections(data)
        self.assertFalse(pipeline.format_check('Unstructured prose.')['passes'])

    def test_safety_cannot_be_overridden_by_passing_claims(self):
        review = self.review(True, 10)
        review['safety'] = {'passes': False, 'issues': ['Unsafe dose.']}
        result, _, _, reviser = self.run_pipeline(None, [review, review])
        self.assertFalse(result['released'])
        self.assertEqual(reviser.call_args.args[4], 'safety')

    def test_retrieval_and_model_errors_are_distinct(self):
        from unittest.mock import Mock
        with patch.dict(NS, extract_claims=lambda q: [q],
                        hybrid_search=Mock(side_effect=RuntimeError('database unavailable'))):
            result = pipeline.rag_answer('Does creatine improve strength?')
        self.assertEqual(result['failure_kind'], 'retrieval_error')
        self.assertFalse(result['released'])
        with patch.dict(NS, extract_claims=lambda q: [q],
                        hybrid_search=lambda *a, **k: evidence_result(),
                        retrieval_inadequate=lambda *a: False,
                        generate_answer=Mock(side_effect=RuntimeError('gateway unavailable'))):
            result = pipeline.rag_answer('Does creatine improve strength?')
        self.assertEqual(result['failure_kind'], 'model_error')
        self.assertFalse(result['released'])

    def test_unclassified_sources_and_stable_ids(self):
        import tempfile
        row = dict(id='a', title='A', source='Test', url='https://example.org/a', text='Evidence.', topic=[])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'documents.json'
            path.write_text(json.dumps([row]), encoding='utf-8')
            before, _ = pipeline.load_combined_documents({'test': path})
            path.write_text(json.dumps([row, dict(row, id='b', url='https://example.org/b', topic=None)]), encoding='utf-8')
            after, _ = pipeline.load_combined_documents({'test': path})
        self.assertEqual(len(after), 2)
        self.assertEqual(before[0]['source_id'], next(d['source_id'] for d in after if d['url'] == row['url']))
        items = [dict(id='x', topics=[], text='creatine strength'),
                 dict(id='y', topics=['creatine'], text='creatine strength')]
        index = pipeline.BM25Index(items)
        self.assertEqual(len(index.search('strength')), 2)
        self.assertEqual([r['id'] for r in index.search('strength', topic='creatine')], ['y'])

    def test_persistent_embeddings_reused(self):
        from unittest.mock import Mock
        collection, encoder = Mock(), Mock()
        collection.get.return_value = {'ids': ['a']}
        encoder.encode.return_value.tolist.return_value = [[1.0]]
        item = dict(id='b', text='B.', title='B', source='Test', url='https://example.org/b',
                    document_id='b', source_id=2, topics=[])
        pipeline.sync_collection(collection, [dict(item, id='a'), item], encoder)
        self.assertEqual(encoder.encode.call_args.args[0], ['B.'])
        self.assertEqual(collection.upsert.call_args.kwargs['ids'], ['b'])
        encoder.reset_mock()
        collection.get.return_value = {'ids': ['a', 'b']}
        pipeline.sync_collection(collection, [dict(item, id='a'), item], encoder)
        encoder.encode.assert_not_called()

    def test_chunking_preserves_words_and_bounds(self):
        text = 'One short sentence. Another complete sentence. Last short sentence.'
        chunks = pipeline.chunk_text(text, chunk_size=7, overlap=2)
        self.assertTrue(all(len(c.split()) <= 7 for c in chunks))
        self.assertEqual(chunks[0], 'One short sentence. Another complete sentence.')
        self.assertTrue(chunks[-1].endswith('Last short sentence.'))
        long = ' '.join(f'word{i}' for i in range(50))
        chunks = pipeline.chunk_text(long, chunk_size=10, overlap=2)
        self.assertEqual(set(' '.join(chunks).split()), set(long.split()))
        self.assertTrue(all(len(c.split()) <= 10 for c in chunks))

    def test_model_request_counts(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        client = Mock()
        client.chat.completions.create.return_value = SimpleNamespace(choices=[
            SimpleNamespace(message=SimpleNamespace(content='{"ok": true}'))])
        token = pipeline.MODEL_CALLS.set(0)
        try:
            with patch.dict(NS, client=client, MODEL='test'):
                self.assertEqual(pipeline.request_json('test', {}), {'ok': True})
                self.assertEqual(pipeline.MODEL_CALLS.get(), 1)
        finally:
            pipeline.MODEL_CALLS.reset(token)


if __name__ == '__main__':
    unittest.main(verbosity=2)
