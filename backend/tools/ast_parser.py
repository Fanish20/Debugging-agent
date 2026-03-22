import ast


def get_ast_summary(code: str, language: str) -> str:
    """
    Runs Python AST parsing to extract structural info.
    Returns a plain-English summary for the LLM to use as context.
    """
    if language.lower() != "python":
        return f"AST parsing not yet supported for {language}. Skipping static analysis."

    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return f"SyntaxError detected at line {e.lineno}: {e.msg}"

    functions = []
    classes = []
    imports = []
    undefined_hints = []

    # Walk the AST and collect structural info
    defined_names = set()
    used_names = set()

    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            functions.append(node.name)
            defined_names.add(node.name)
        elif isinstance(node, ast.ClassDef):
            classes.append(node.name)
            defined_names.add(node.name)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in getattr(node, "names", []):
                imports.append(alias.name)
                defined_names.add(alias.asname or alias.name.split(".")[0])
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            used_names.add(node.id)
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    defined_names.add(target.id)

    # Detect potentially undefined names (rough heuristic)
    builtins = set(dir(__builtins__)) if isinstance(__builtins__, dict) else set(dir(__builtins__))
    possibly_undefined = used_names - defined_names - builtins
    if possibly_undefined:
        undefined_hints = list(possibly_undefined)[:5]  # Cap at 5

    parts = []
    if functions:
        parts.append(f"Functions: {', '.join(functions)}")
    if classes:
        parts.append(f"Classes: {', '.join(classes)}")
    if imports:
        parts.append(f"Imports: {', '.join(imports)}")
    if undefined_hints:
        parts.append(f"Possibly undefined names: {', '.join(undefined_hints)}")

    return "; ".join(parts) if parts else "No structural issues detected via AST."