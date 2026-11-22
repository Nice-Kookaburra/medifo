"""Command line for the pipeline.

Usage:  python -m pipeline <command> [options]

Commands ([ ] means optional):
    ask "<question>"    answer one question
        [--json]               print the full result record instead of just the answer
    chat                load the pipeline once, then ask many questions in a loop
    marketing "<text>"  scan a text for selling tricks (instant, no LLM, no setup)
    eval                run every question in eval/data/questions.txt and save a summary to eval/runs
        [--questions FILE]     use a different question file
        [--limit N]            only run the first N questions
    index               build the vector index
        [--rebuild]            rebuild it even if a cached one exists

Options shared by ask and eval:
    [--max-revisions N]    rewrite attempts, 0 to 3 (default 1)
    [--no-rerank-llm]      rerank by keywords only, without the LLM (faster)
"""
import argparse
import json
from pathlib import Path

DEFAULT_QUESTIONS = Path(__file__).parent.parent / "eval" / "data" / "questions.txt"


def pipeline_options(args):
    """Turn the shared command line flags into arguments for Pipeline.answer."""
    options = {"rerank_llm": not args.no_rerank_llm}
    if args.max_revisions is not None:
        options["max_revisions"] = args.max_revisions
    return options


def cmd_ask(args):
    from .rag import Pipeline
    result = Pipeline().answer(args.question, **pipeline_options(args))

    if args.json:
        # The raw retrieval results are very long, so leave them out.
        short = {key: value for key, value in result.items()
                 if key not in ("retrieved_results", "results")}
        print(json.dumps(short, indent=2, ensure_ascii=False, default=str))
        return

    show_result(result)


def show_result(result):
    print(result["answer"])
    print()
    print("status:", result["status"])
    print("SMOG:", result["readability"]["grade"])
    if "warning" in result:
        print("warning:", result["warning"])
    if "reason" in result:
        print("reason:", result["reason"])


def cmd_chat(args):
    """Load the pipeline once, then answer questions until you type quit or press Ctrl-D."""
    from .rag import Pipeline
    pipeline = Pipeline()
    options = pipeline_options(args)
    while True:
        try:
            question = input("\nQuestion (blank or 'quit' to stop): ").strip()
        except EOFError:
            break
        if not question or question.lower() in ("quit", "exit"):
            break
        show_result(pipeline.answer(question, **options))


def cmd_marketing(args):
    # Code only: no Pipeline, no index, no LLM, so it runs instantly and costs nothing.
    from .marketing import find_tactics, render_marketing
    print(render_marketing(find_tactics(args.text)) or "No selling tricks found.")


def cmd_eval(args):
    from .evaluate import run_evaluation
    from .rag import Pipeline

    lines = Path(args.questions).read_text(encoding="utf-8").splitlines()
    questions = [line.strip() for line in lines if line.strip()]
    if args.limit is not None:
        if args.limit < 1:
            raise SystemExit("--limit must be 1 or more.")
        questions = questions[:args.limit]

    summary, saved_path = run_evaluation(Pipeline(), questions, questions_file=args.questions,
                                         **pipeline_options(args))
    print(json.dumps(summary, indent=2))
    print("Saved:", saved_path)


def cmd_index(args):
    from .retrieval import Retriever
    retriever = Retriever(rebuild=args.rebuild)
    print(f"Indexed {len(retriever.documents):,} documents -> {len(retriever.chunks):,} chunks.")


def add_shared_options(command):
    command.add_argument("--max-revisions", type=int)
    command.add_argument("--no-rerank-llm", action="store_true")


def main():
    parser = argparse.ArgumentParser(prog="pipeline")
    commands = parser.add_subparsers(dest="command", required=True)

    ask = commands.add_parser("ask", help="answer one question")
    ask.add_argument("question")
    ask.add_argument("--json", action="store_true")
    add_shared_options(ask)
    ask.set_defaults(run=cmd_ask)

    chat = commands.add_parser("chat", help="load once, then ask many questions")
    add_shared_options(chat)
    chat.set_defaults(run=cmd_chat)

    marketing = commands.add_parser("marketing", help="scan a text for selling tricks (no LLM, instant)")
    marketing.add_argument("text")
    marketing.set_defaults(run=cmd_marketing)

    evaluate = commands.add_parser("eval", help="run a question file and summarise")
    evaluate.add_argument("--questions", default=DEFAULT_QUESTIONS)
    evaluate.add_argument("--limit", type=int)
    add_shared_options(evaluate)
    evaluate.set_defaults(run=cmd_eval)

    index = commands.add_parser("index", help="build the vector index")
    index.add_argument("--rebuild", action="store_true")
    index.set_defaults(run=cmd_index)

    args = parser.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()
