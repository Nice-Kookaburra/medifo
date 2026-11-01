"""Run the notebook pipeline and persist real evaluation outputs.

From the repository root:
    .venv/Scripts/python.exe model/full-rag-prototype-2/run_rag_evaluation.py --cached-embeddings

Requires the notebook's environment, dependencies and model credentials. The
cache flag avoids a remote embedding-model freshness check when already cached.
"""
import argparse
import ast
import contextlib
import io
import json
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cached-embeddings', action='store_true')
    parser.add_argument('--refresh-question', action='append', default=[],
                        help='Rerun a selected question and retain other saved answers in the current format.')
    args = parser.parse_args()
    folder = Path(__file__).resolve().parent
    notebook_path = folder / 'full_rag_implementation.ipynb'
    notebook = json.loads(notebook_path.read_text(encoding='utf-8'))
    namespace = {'__name__': '__notebook_evaluation__'}
    # Setup includes document chunking and index population. Definitions elsewhere
    # are loaded without rerunning the notebook's standalone live examples.
    setup_cells = {3, 4, 6, 10, 16, 18}
    extra_assignments = {'bm25_index', 'chunk_lookup', 'ANSWER_SECTIONS', 'ABSTENTION'}
    for index, cell in enumerate(notebook['cells']):
        if cell['cell_type'] != 'code':
            continue
        source = ''.join(cell['source'])
        if index == 4 and args.cached_embeddings:
            source = source.replace('SentenceTransformer(EMBEDDING_MODEL)',
                                    'SentenceTransformer(EMBEDDING_MODEL, local_files_only=True)')
        tree = ast.parse(source)
        if index not in setup_cells:
            tree.body = [node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.ClassDef)) or (
                isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id in extra_assignments
                                                    for t in node.targets))]
        exec(compile(tree, f'{notebook_path.name}:cell_{index}', 'exec'), namespace)

    evaluation_cell = next(cell for cell in notebook['cells']
                           if cell['cell_type'] == 'code' and 'evaluation_results = []' in ''.join(cell['source']))
    evaluation_source = ''.join(evaluation_cell['source'])
    original_evaluation_source = evaluation_source
    evaluation_source = evaluation_source.replace('RUN_EVALUATION = False', 'RUN_EVALUATION = True')
    original_answer = namespace['rag_answer']
    results = []
    result_path = folder / 'full_rag_test_results.json'
    previous = {}
    if args.refresh_question:
        if not result_path.exists():
            raise ValueError('No saved results to refresh. Run the full evaluation first.')
        previous = {row['question']: row for row in json.loads(result_path.read_text(encoding='utf-8'))}
        if set(args.refresh_question) - previous.keys():
            raise ValueError('Refresh question was not found in the saved evaluation.')
        if any(row.get('pipeline_version') != 'simplified_verified_v1' or
               row.get('corpus_fingerprint') != namespace['corpus_fingerprint']
               for row in previous.values()):
            raise ValueError('Saved results use a different pipeline or corpus. Run a full evaluation.')
    else:
        result_path.write_text('[]\n', encoding='utf-8')

    def save_answer(question, *call_args, **kwargs):
        cached = previous.get(question)
        reusable = (cached and question not in args.refresh_question
                    and namespace['pipeline'].format_check(cached['answer'])['passes']
                    and not namespace['pipeline'].personal_dose_warning(cached['answer']))
        result = ({key: value for key, value in cached.items() if key != 'question'} if reusable
                  else original_answer(question, *call_args, **kwargs))
        result['corpus_fingerprint'] = namespace['corpus_fingerprint']
        results.append({'question': question, **result})
        # During a refresh keep not-yet-replayed results if an API call fails.
        saved = {**previous, **{row['question']: row for row in results}} if previous else None
        persisted = list(saved.values()) if saved is not None else results
        result_path.write_text(json.dumps(persisted, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
        return result

    namespace['rag_answer'] = save_answer
    namespace['display'] = lambda value: print(value.to_string(index=False), flush=True)
    captured, console = io.StringIO(), sys.stdout

    class LiveOutput:
        def write(self, value):
            captured.write(value)
            console.write(value.encode('ascii', 'backslashreplace').decode())
            return len(value)

        def flush(self):
            console.flush()
            text = captured.getvalue()
            (folder / 'full_rag_test_results.txt').write_text(text, encoding='utf-8')
            current = json.loads(notebook_path.read_text(encoding='utf-8'))
            target = next(c for c in current['cells'] if c.get('id') == evaluation_cell['id'])
            # Never overwrite an edit made in the IDE while evaluation is running.
            if ''.join(target['source']) == original_evaluation_source:
                target['execution_count'] = 1
                target['outputs'] = [{'output_type': 'stream', 'name': 'stdout',
                                      'text': text.splitlines(keepends=True)}]
                notebook_path.write_text(json.dumps(current, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')

    output = LiveOutput()
    try:
        with contextlib.redirect_stdout(output):
            exec(compile(evaluation_source, 'notebook_evaluation', 'exec'), namespace)
    finally:
        output.flush()
    print(f'Saved {len(results)} live results to the notebook, TXT and JSON files.', flush=True)


if __name__ == '__main__':
    main()
