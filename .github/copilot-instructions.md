# todo-cli

A tiny command-line to-do list: `todo.py`, with the tasks stored in `todo.json` next to the script.

- Usage: `python3 todo.py add <text>`, `python3 todo.py list`, `python3 todo.py done <number>`.
- Python 3.10+, standard library only. Don't add dependencies.
- Task numbers on the command line are 1-based.
- Keep changes small, and update the README when usage changes.
- Don't run or test changes unless the user asks for tests. Tests use `unittest` (`python3 -m unittest`) and
  must use a temporary `todo.json`, never the real one.
- CI runs `ruff check .` on every pull request.
