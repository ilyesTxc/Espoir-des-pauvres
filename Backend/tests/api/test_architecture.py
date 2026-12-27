"""Step 19 (refactoring): the API goes through the services, never to the models."""

import ast
from pathlib import Path

import app.api


def test_the_api_does_not_import_the_models():
    wrong = []
    for path in Path(app.api.__file__).parent.glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            names = [node.module or ""] if isinstance(node, ast.ImportFrom) else []
            names += [a.name for a in node.names] if isinstance(node, ast.Import) else []
            wrong += [f"{path.name}: {n}" for n in names if n.startswith("app.models")]
    assert wrong == []
