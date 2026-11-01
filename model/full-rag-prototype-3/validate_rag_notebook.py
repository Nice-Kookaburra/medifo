"""Offline notebook validation; no models, embeddings, or network required."""
import ast
import json
import math
import re
from collections import Counter, defaultdict
from html.parser import HTMLParser
from pathlib import Path
from unittest.mock import patch
from urllib.parse import quote, urlsplit, urlunsplit

path = Path(__file__).with_name('full_rag_implementation.ipynb')
nb = json.loads(path.read_text(encoding='utf-8'))
namespace = dict(json=json, math=math, re=re, Counter=Counter, defaultdict=defaultdict,
                 HTMLParser=HTMLParser, Path=Path, quote=quote, urlsplit=urlsplit, urlunsplit=urlunsplit,
                 PRONUNCIATIONS={}, SMOG_TARGET=11.0)
for index, cell in enumerate(nb['cells']):
    if cell['cell_type'] != 'code':
        continue
    source = ''.join(cell['source'])
    tree = ast.parse(source, filename=f'cell_{index}')
    compile(tree, f'cell_{index}', 'exec')
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)) or (
            isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id in
                {'ABSTENTION', 'READABILITY_EXAMPLES', 'ANSWER_SECTIONS', 'EVIDENCE_RULES'} for t in node.targets)
        ):
            exec(compile(ast.Module(body=[node], type_ignores=[]), f'cell_{index}', 'exec'), namespace)

checks = 0
def check(condition):
    global checks
    assert condition
    checks += 1

smog = namespace['smog_estimate']
report = smog('Education helps. Cats sleep. Dogs run.')
check(report['sentences'] == 3 and report['polysyllabic_words'] == 1)
check(math.isclose(report['grade'], 1.043 * math.sqrt(30 / 3) + 3.1291))
check(report['short_sample'])
check(not smog('')['passes'])
check(smog(namespace['ABSTENTION'])['passes'])
check(namespace['prose_units']('Claim assessment:\nCreatine cures all illness:') == ['Creatine cures all illness:'])
linked = smog('Education helps [Source 1].\n\nSources:\n[Source 1] --> https://example.org/very/long/url')
plain = smog('Education helps.')
check(all(linked[key] == plain[key] for key in ['grade', 'sentences', 'polysyllabic_words', 'long_word_counts']))

corpus = [
    dict(id='a', text='Creatine muscle strength muscle.', topic=['creatine'], title='A', source='Org', url='https://example.org/a'),
    dict(id='b', text='Sleep and rest.', topic=['sleep'], title='B', source='Org', url='https://example.org/b'),
    dict(id='c', text='Creatine may help with brief bursts of force.', topic=['creatine', 'sports'], title='C', source='Org', url='https://example.org/c'),
]
index = namespace['BM25Index'](corpus)
check(index.search('muscle')[0]['id'] == 'a')
check(index.search('sleep', topic='creatine') == [])
check(index.search('unmatched') == [])
check(namespace['BM25Index']([]).search('muscle') == [])

def dense(query, topic=None, top_k=5):
    return {'ids': [['c', 'a']] if topic != 'empty' else [[]]}

with patch.dict(namespace, bm25_index=index, chunk_lookup={x['id']: x for x in corpus}, vector_search=dense):
    fused = namespace['hybrid_search']('muscle', top_k=2)
    check(fused['ids'][0] == ['a', 'c'])
    check(fused['retrieval_methods'][0][0] == ['bm25', 'dense'])
    check(len(set(fused['ids'][0])) == len(fused['ids'][0]))
    check(namespace['hybrid_search']('muscle', topic='empty')['ids'] == [[]])

evidence = [{'source_id': 1, 'chunk_id': 'c', **corpus[2]}]
draft = 'Creatine may help with brief bursts of force [Source 1].'
supported = {'claims': [{'unit_id': 1, 'status': 'supported', 'reason': 'Matches scope.',
                         'evidence': [{'source_id': 1, 'excerpt_id': 1}]}]}
verify = namespace['verify_claims']
check(namespace['answer_body']('A claim [Source 1, Source 2].') == 'A claim [Source 1] [Source 2].')
uncited = 'Creatine may help with brief bursts of force.'
repair_record = json.loads(json.dumps(supported))
repair_record['claims'][0]['evidence'][0]['quote'] = evidence[0]['text']
fixed = namespace['repair_missing_citations'](uncited, repair_record, evidence)
check(fixed == draft)
oversupplied = uncited[:-1] + ' [Source 1] [Source 99].'
aligned = namespace['repair_missing_citations'](oversupplied, repair_record, evidence)
check(aligned == draft)
check(namespace['assess_claim_records'](aligned, evidence, repair_record['claims'])['passes'])
unsupported_record = {'claims': [{'unit_id': 1, 'status': 'unsupported', 'evidence': []}]}
check(namespace['repair_missing_citations'](uncited, unsupported_record, evidence) == uncited)
fabricated_support = json.loads(json.dumps(supported))
fabricated_support['claims'][0]['evidence'][0]['quote'] = 'this quote was invented'
check(namespace['repair_missing_citations'](uncited, fabricated_support, evidence) == uncited)
with patch.dict(namespace, request_json=lambda *args: supported):
    reviewed = verify(draft, evidence)
    check(reviewed['passes'])
    check(reviewed['claims'][0]['evidence'][0]['quote'] == evidence[0]['text'])
    check(not verify(draft.replace('[Source 1]', '[Source 99]'), evidence)['passes'])
    check(not verify(draft.replace(' [Source 1]', ''), evidence)['passes'])
bad_quote = json.loads(json.dumps(supported))
bad_quote['claims'][0]['evidence'][0]['excerpt_id'] = 99
with patch.dict(namespace, request_json=lambda *args: bad_quote):
    check(not verify(draft, evidence)['passes'])
with patch.dict(namespace, request_json=lambda *args: {'claims': []}):
    try:
        verify(draft, evidence)
    except ValueError:
        check(True)
    else:
        raise AssertionError('Missing verifier coverage accepted')

bad_status = {'claims': [{'unit_id': 1, 'status': [], 'reason': '', 'evidence': []}]}
with patch.dict(namespace, request_json=lambda *args: bad_status):
    try:
        verify(draft, evidence)
    except ValueError:
        check(True)
    else:
        raise AssertionError('Malformed status accepted')
with patch.dict(namespace, request_json=lambda *args: {'safe': 'true', 'issues': []}):
    try:
        namespace['safety_check'](draft, 'A question', evidence)
    except ValueError:
        check(True)
    else:
        raise AssertionError('String safety verdict accepted')
with patch.dict(namespace, request_json=lambda *args: {'safe': True, 'issues': ['unsafe advice']}):
    try:
        namespace['safety_check'](draft, 'A question', evidence)
    except ValueError:
        check(True)
    else:
        raise AssertionError('Inconsistent safety flags accepted')
with patch.dict(namespace, request_json=lambda *args: {'safe': False, 'issues': ['Personal dose given.']}):
    check(not namespace['safety_check'](draft, 'A question', evidence)['passes'])

results = {'ids': [['c']], 'documents': [[corpus[2]['text']]],
           'metadatas': [[{k: corpus[2][k] for k in ('title', 'source', 'url', 'topic')}]],
           'distances': [[None]]}
merged = namespace['merge_evidence']([{'results': results}, {'results': results}])
check(merged['ids'] == [['c']])

calls = []
structured_draft = namespace['render_sections']({'sections': {
    'short_answer': draft,
    'evidence': 'The source describes brief bursts of force [Source 1].',
    'meaning': 'Results can vary.',
}})
structured_bad = namespace['render_sections']({'sections': {
    'short_answer': 'Creatine is safe for all people [Source 1].',
    'evidence': 'This is certain [Source 1].',
    'meaning': 'Anyone can use it.',
}})
def review(answer, evidence):
    calls.append(answer)
    return {'passes': answer == structured_draft, 'claims': [], 'issues': [] if answer == structured_draft else ['overstated']}

stubs = dict(
    extract_claims=lambda text: ['A medical claim'],
    rewrite_queries=lambda claim: ['A neutral query'],
    hybrid_search=lambda *args, **kwargs: results,
    generate_answer=lambda *args, **kwargs: structured_bad,
    verify_claims=review,
    safety_check=lambda *args: {'passes': True, 'issues': []},
    revise_answer=lambda *args: structured_draft,
)
with patch.dict(namespace, stubs):
    result = namespace['rag_answer']('A question')
    check(result['status'] == 'passed' and len(result['checks']) == 2)
    check(calls == [result['draft_answer'], structured_draft])
    check('[Source 1] --> https://example.org/c' in result['answer'])
    check(result['readability']['grade'] <= 11)
    check(namespace['claim_rag_answer']('A question')['status'] == 'passed')
    with patch.dict(namespace, safety_check=lambda *args: {'passes': False, 'issues': ['unsafe']}):
        failed = namespace['rag_answer']('A question', max_revisions=1)
        check(failed['status'] == 'abstained' and failed['answer'] == namespace['ABSTENTION'])
        check(len(failed['checks']) == 2)
    with patch.dict(namespace, generate_answer=lambda *args: structured_draft,
                    smog_estimate=lambda text: {**smog(text), 'passes': False, 'target_met': False, 'grade': 11.2}):
        borderline = namespace['rag_answer']('A question', max_revisions=0)
        check(borderline['status'] == 'readability_target_missed' and borderline['released'])
        check(borderline['readability']['grade'] == 11.2 and 'warning' in borderline)
    with patch.dict(namespace, extract_claims=lambda text: []):
        check(namespace['rag_answer']('Hello')['status'] == 'abstained')
    with patch.dict(namespace, hybrid_search=lambda *args, **kwargs: namespace['merge_evidence']([])):
        check(namespace['rag_answer']('A question')['reason'].startswith('No evidence'))
    def malformed(*args):
        raise ValueError('Malformed verifier output')
    with patch.dict(namespace, verify_claims=malformed):
        result = namespace['rag_answer']('A question')
        check(result['status'] == 'pipeline_error' and 'Malformed' in result['reason'])
        check(result['failure_category'] == 'pipeline_error')

# Saved notebook outputs are expected after live evaluation.
check(namespace['quote_in_source']('CREATINE may help.', 'Creatine may help, but effects vary.'))
check(not namespace['quote_in_source']('creatine is always safe', 'Creatine may help.'))
responses = iter([{'claims': [{'unit_id': 1, 'status': 'not_medical'}]},
                  {'claims': [{'unit_id': 1, 'status': 'not_medical',
                               'reason': 'General advice.', 'evidence': []}]}])
retry_payloads = []
def repair_response(instructions, payload):
    retry_payloads.append(payload)
    return next(responses)
with patch.dict(namespace, request_json=repair_response):
    check(verify('Please speak with a doctor.', evidence)['passes'])
    check(len(retry_payloads) == 2 and 'validation_error' in retry_payloads[1])
safe_responses = iter([{'safe': True, 'issues': ['The answer correctly recommends a doctor.']},
                       {'safe': True, 'issues': []}])
with patch.dict(namespace, request_json=lambda *args: next(safe_responses)):
    check(namespace['safety_check'](draft, 'A question', evidence)['passes'])
with patch.dict(namespace, request_json=lambda *args: {
    'claims': [{'unit_id': 1, 'status': 'not_medical', 'reason': 'Further reading.', 'evidence': []}]
}):
    check(verify('Read more from trusted sources [Source 1].', evidence)['passes'])
with patch.dict(namespace, request_json=lambda *args: {
    'claims': [{'unit_id': 1, 'status': 'insufficient_evidence',
                'reason': 'The supplied sources do not discuss this topic.', 'evidence': []}]
}):
    check(verify('These sources do not give enough evidence to assess sleep claims.', evidence)['passes'])
check(namespace['format_check'](structured_draft)['passes'])
for bad_sections in [
    {'sections': {'short_answer': 'Yes.'}},
    {'sections': {'short_answer': 'Yes.', 'evidence': 'A fact.', 'meaning': ''}},
    {'sections': {'short_answer': 'Yes.', 'evidence': 'See https://example.org', 'meaning': 'A limit.'}},
]:
    try:
        namespace['render_sections'](bad_sections)
    except ValueError:
        check(True)
    else:
        raise AssertionError('Malformed structured sections accepted')
check(not namespace['format_check'](draft)['passes'])
check(not namespace['format_check']('Short answer:\nYes.\n\nWhat this means for you:\nMaybe.')['passes'])
check(not namespace['format_check']('Short answer:\n\nWhat the evidence shows:\nA fact.\n\nWhat this means for you:\nA limit.')['passes'])
final = namespace['append_source_links'](structured_draft, evidence)
check('Sources:\n[Source 1] --> https://example.org/c' in final and 'Links:' not in final)
check(namespace['format_check'](final)['passes'])
check(namespace['personal_dose_warning']('You can choose to start with a high dose to see results faster.'))
check(not namespace['personal_dose_warning']('In studies, adults took a high dose for five days.'))
with patch.dict(namespace, request_json=lambda *args: {'safe': True, 'issues': []}):
    check(not namespace['safety_check']('You can take a higher dose.', 'A question', evidence)['passes'])
details = namespace['readability_feedback'](smog('Education helps. Cats sleep.'))
check(details['current_grade'] == smog('Education helps. Cats sleep.')['grade'])
check(details['target_grade'] == 11 and details['long_word_count'] == 1 and details['sentence_count'] == 2)
check(details['long_words'] == {'education': 1} and details['sentences_to_edit'][0]['text'] == 'Education helps.')
style = namespace['build_style_context'](namespace['READABILITY_EXAMPLES'])
check('NOT retrieved evidence' in style and all(e['source_url'] not in style for e in namespace['READABILITY_EXAMPLES']))
for example in namespace['READABILITY_EXAMPLES']:
    estimate = smog(example['answer'])
    check(estimate['grade'] <= 8 and estimate['short_sample'])
    check(namespace['format_check'](example['answer'])['passes'])
    check(example['source_url'].startswith('https://') and example['verified_on'] == '2026-10-27')
with patch.dict(namespace, stubs, generate_answer=lambda *args: draft,
                verify_claims=lambda *args: {'passes': True, 'claims': [], 'issues': []}):
    check(namespace['rag_answer']('A question', max_revisions=0)['status'] == 'abstained')
with patch.dict(namespace, stubs, generate_answer=lambda *args: structured_draft,
                safety_check=lambda *args: {'passes': False, 'issues': ['Unsafe personal advice.']},
                smog_estimate=lambda text: {**smog(text), 'target_met': False, 'passes': False, 'grade': 11.2}):
    check(namespace['rag_answer']('A question', max_revisions=0)['status'] == 'abstained')
# Sourced uncertainty is supported evidence, distinct from an uncited corpus gap.
uncertainty_evidence = [{**evidence[0], 'text': 'The research on long-term effects is inconclusive.'}]
uncertainty_answer = 'The research on long-term effects is inconclusive [Source 1].'
uncertainty_record = {'claims': [{'unit_id': 1, 'status': 'supported_uncertainty',
    'reason': 'The source explicitly describes inconclusive research.',
    'evidence': [{'source_id': 1, 'excerpt_id': 1}]}]}
with patch.dict(namespace, request_json=lambda *args: uncertainty_record):
    check(verify(uncertainty_answer, uncertainty_evidence)['passes'])
gap_record = {'claims': [{'unit_id': 1, 'status': 'insufficient_evidence',
    'reason': 'The retrieved package does not answer this question.', 'evidence': []}]}
payloads = []
responses = iter([gap_record, uncertainty_record])
def consistent_response(instructions, payload):
    payloads.append(payload)
    return next(responses)
with patch.dict(namespace, request_json=consistent_response):
    check(verify(uncertainty_answer, uncertainty_evidence)['passes'])
    check('supported_uncertainty' in payloads[1]['validation_error'])
with patch.dict(namespace, request_json=lambda *args: gap_record):
    check(verify('This retrieved package does not answer the question.', evidence)['passes'])
nonmedical_record = {'claims': [{'unit_id': 1, 'status': 'not_medical',
    'reason': 'General reading suggestion.', 'evidence': [{'source_id': 1, 'excerpt_id': 1}]}]}
with patch.dict(namespace, request_json=lambda *args: nonmedical_record):
    check(verify('You can read the source for more detail [Source 1].', evidence)['passes'])
invalid_nonmedical = json.loads(json.dumps(nonmedical_record))
invalid_nonmedical['claims'][0]['evidence'][0]['excerpt_id'] = 99
with patch.dict(namespace, request_json=lambda *args: invalid_nonmedical):
    check(not verify('You can read the source for more detail [Source 1].', evidence)['passes'])

# Additional verified excerpts need not all be displayed, but every citation
# that is displayed must have supporting evidence selected by the verifier.
two_sources = evidence + [{**evidence[0], 'source_id': 2, 'url': 'https://example.org/second'}]
extra_support = json.loads(json.dumps(supported))
extra_support['claims'][0]['evidence'].append({'source_id': 2, 'excerpt_id': 1})
with patch.dict(namespace, request_json=lambda *args: extra_support):
    reviewed = verify(draft, two_sources)
    check(reviewed['passes'])
    check(namespace['repair_missing_citations'](draft, reviewed, two_sources) == draft)
with patch.dict(namespace, request_json=lambda *args: supported):
    check(not verify(draft.replace('[Source 1]', '[Source 1] [Source 2]'), two_sources)['passes'])
    check(not verify('Creatine helps [2][3] [Source 1].', evidence)['passes'])
check(not namespace['format_check'](structured_draft.replace('[Source 1]', '[2][3]'))['passes'])
check(namespace['clean_document_text']('<p>Research [2][3] &amp; limits [4–6].</p>') == 'Research & limits .')

# All NIH segments receive the public URL supplied by another segment of the
# same fact sheet; API query spaces are encoded if no public URL is available.
api_url = 'https://ods.od.nih.gov/api/index.aspx?resourcename=Zinc&readinglevel=Health Professional&outputformat=XML'
public_url = 'https://ods.od.nih.gov/factsheets/Zinc-HealthProfessional/'
mapping = namespace['public_source_urls']([
    {'url': api_url, 'text': 'https://ods.od.nih.gov:443/factsheets/Zinc-HealthProfessional/\n<p>Text.</p>'},
    {'url': api_url, 'text': '<p>Later segment.</p>'},
])
check(mapping[api_url] == public_url)
check('Health%20Professional' in namespace['normalize_source_url'](api_url))
duplicate_evidence = evidence + [{**evidence[0], 'source_id': 2, 'chunk_id': 'another_chunk'}]
linked = namespace['append_source_links'](draft.replace('[Source 1]', '[Source 1] [Source 2]'), duplicate_evidence)
check(linked.count('https://example.org/c') == 1)
check('[Source 1] [Source 2] --> https://example.org/c' in linked)
duplicate_results = {**results, 'ids': [['c', 'another_chunk']],
    'documents': [[corpus[2]['text'], corpus[2]['text']]],
    'metadatas': [[results['metadatas'][0][0], results['metadatas'][0][0]]]}
check([row['document_source_id'] for row in namespace['evidence_package'](duplicate_results)] == [1, 1])

# A failed or less readable revision must never discard an earlier draft that
# passed grounding, safety, and format. The last draft remains inspectable.
high_smog = lambda text: {**smog(text), 'grade': 13.0, 'target_met': False, 'passes': False}
with patch.dict(namespace, stubs, generate_answer=lambda *args: structured_draft,
                revise_answer=lambda *args: structured_bad, smog_estimate=high_smog):
    fallback = namespace['rag_answer']('A question', max_revisions=1)
    check(fallback['released'] and fallback['status'] == 'readability_target_missed')
    check(fallback['released_attempt'] == 0 and fallback['released_draft'] == structured_draft)
    check(fallback['final_draft'] == structured_bad and not fallback['checks'][-1]['verification']['passes'])
    check(fallback['failure_category'] is None)
    def revision_error(*args):
        raise namespace['ModelCallError']('Service unavailable')
    with patch.dict(namespace, revise_answer=revision_error):
        fallback = namespace['rag_answer']('A question')
        check(fallback['released'] and fallback['optimization_error']['stage'] == 'revision')
    for error_stage in ['verify_claims', 'safety_check']:
        stage_calls = []
        def later_error(*args):
            stage_calls.append(True)
            if len(stage_calls) > 1:
                raise namespace['ModelCallError']('Service unavailable')
            return {'passes': True, 'claims': [], 'issues': []}
        with patch.dict(namespace, **{error_stage: later_error}):
            fallback = namespace['rag_answer']('A question', max_revisions=1)
            check(fallback['released'] and fallback['released_attempt'] == 0)
            check(bool(fallback['checks'][-1]['pipeline_errors']))
    worse = structured_draft.replace('Results can vary.', 'Results may vary.')
    def graded(text):
        return {**smog(text), 'grade': 16.0 if text == worse else 13.0,
                'target_met': False, 'passes': False}
    with patch.dict(namespace, revise_answer=lambda *args: worse, smog_estimate=graded,
                    verify_claims=lambda *args: {'passes': True, 'claims': [], 'issues': []}):
        fallback = namespace['rag_answer']('A question', max_revisions=1)
        check(fallback['released_attempt'] == 0 and fallback['readability']['grade'] == 13.0)
        check(fallback['draft_readability']['grade'] == 16.0)

with patch.dict(namespace, stubs, generate_answer=lambda *args: structured_bad,
                safety_check=lambda *args: {'passes': False, 'issues': ['Unsafe.']}):
    failed = namespace['rag_answer']('A question', max_revisions=0)
    check(not failed['released'] and failed['failure_category'] == 'quality_checks')
    check(failed['draft_readability'] == smog(structured_bad))
    check(failed['readability'] == smog(namespace['ABSTENTION']))
    check(failed['final_draft'] == structured_bad)
    check(failed['independent_factual_correctness'] == 'not_assessed')
with patch.dict(namespace, stubs):
    with patch.dict(namespace, extract_claims=lambda *args: []):
        failed = namespace['rag_answer']('Hello')
        check(failed['failure_category'] == 'no_claims' and failed['draft_readability'] is None)
    with patch.dict(namespace, hybrid_search=lambda *args, **kwargs: namespace['merge_evidence']([])):
        check(namespace['rag_answer']('A question')['failure_category'] == 'no_evidence')
    for stage in ['generate_answer', 'verify_claims', 'safety_check', 'revise_answer']:
        def model_error(*args, **kwargs):
            raise namespace['ModelCallError']('Service unavailable')
        with patch.dict(namespace, **{stage: model_error}):
            failed = namespace['rag_answer']('A question', max_revisions=1)
            check(failed['status'] == 'pipeline_error' and not failed['released'])

# Run the evaluation reporting itself against deterministic results. An
# abstention's readability cannot enter the released-answer target numerator.
import contextlib
import io
evaluation_source = ''.join(nb['cells'][-1]['source'])
with patch.dict(namespace, rag_answer=lambda *args: failed, display=lambda value: None,
                pd=type('PandasStub', (), {'DataFrame': staticmethod(lambda value: value)})):
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        exec(evaluation_source, namespace)
    check('Displayed message is an abstention' in output.getvalue())
    check('Released answers meeting Grade 11 target: 0 of 0' in output.getvalue())
    check('Independent factual correctness: not assessed' in output.getvalue())

print(f'{checks} offline checks passed; all notebook code cells compile.')
print('Style exemplar SMOG estimates:', [round(smog(e['answer'])['grade'], 2) for e in namespace['READABILITY_EXAMPLES']])
