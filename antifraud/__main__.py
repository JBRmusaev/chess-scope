import argparse
import json
from pathlib import Path
from .data import prepare
from .training import train
from .predict import AntiFraud


def main():
    parser = argparse.ArgumentParser(description="Chess-Scope anti-fraud")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--source", required=True)
    p.add_argument("--output", default="antifraud/data/reference.jsonl")
    p.add_argument("--max-games", type=int, default=500)
    p.add_argument("--depth", type=int, default=12)
    p.add_argument("--engine")
    t = sub.add_parser("train")
    t.add_argument("--input", default="antifraud/data/reference.jsonl")
    t.add_argument("--model", default="antifraud/models/model.joblib")
    t.add_argument("--report", default="antifraud/reports/evaluation.json")
    a = sub.add_parser("analyze")
    a.add_argument("--pgn", required=True)
    a.add_argument("--player", required=True)
    a.add_argument("--depth", type=int, default=12)
    a.add_argument("--engine")
    choice = a.add_mutually_exclusive_group(required=True)
    choice.add_argument("--model")
    choice.add_argument("--heuristic", action="store_true")
    args = parser.parse_args()
    if args.command == "prepare":
        print(prepare(args.source, args.output, args.max_games, args.depth, args.engine))
    elif args.command == "train":
        print(json.dumps(train(args.input, args.model, args.report), indent=2))
    else:
        with AntiFraud(args.model, engine_path=args.engine, depth=args.depth) as detector:
            result = detector.analyze(Path(args.pgn).read_text(encoding="utf-8"), args.player)
        print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    main()
