"""A tiny command-line to-do list, stored in todo.json."""

import json
import pathlib
import sys

FILE = pathlib.Path(__file__).with_name("todo.json")


def load():
    return json.loads(FILE.read_text()) if FILE.exists() else []


def save(items):
    FILE.write_text(json.dumps(items, indent=2))


def main(args):
    items = load()
    if not args or args[0] == "list":
        for i, item in enumerate(items, 1):
            print(f"{i}. [{'x' if item['done'] else ' '}] {item['text']}")
    elif args[0] == "add":
        items.append({"text": " ".join(args[1:]), "done": False})
        save(items)
    elif args[0] == "done":
        items[int(args[1]) - 1]["done"] = True
        save(items)
    elif args[0] == "remove":
        items.pop(int(args[1]) - 1)
        save(items)
    else:
        print("usage: todo.py [list | add <text> | done <number> | remove <number>]")


if __name__ == "__main__":
    main(sys.argv[1:])
