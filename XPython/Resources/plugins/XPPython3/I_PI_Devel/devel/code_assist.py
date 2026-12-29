"""Code assistance for I_PI_Devel's editors: signature hints and name completion.

Shared by the Console and the canvases (ImGui, Panel, OpenGL). Nothing here
draws or depends on ImGui: callers give text and a namespace, and get back data to display.

    ctx = call_context(text_before_cursor)        # innermost unclosed call, e.g. ('imgui.button', 0, '')
    sig = signature(ctx.name, namespace)          # its parameters, return type, docstring start
    i = current_param(sig.params, ctx)            # which parameter is being typed
    matches = complete(token, namespace)          # names / attributes starting with token

Signatures come from, in order: xp.pyi (xp.* functions are C builtins), inspect.signature(), and the
signature lines at the start of the docstring (how the compiled imgui / imgee bindings document
themselves, one line per overload: "slider_float(label: str, v: float, ...) -> tuple[bool, float]").
Looking names up never runs user code beyond attribute access; properties are not evaluated.
"""
import ast
import builtins
import inspect
import os
import re
import rlcompleter
from typing import Any, Dict, List, NamedTuple, Optional

HINT_DOC_LINES = 6

# Module paths in the compiled bindings' signatures, shortened for display.
_QUALIFIERS = (("imgui_bundle._imgui_bundle.imgui.internal.", "imgui.internal."),
               ("imgui_bundle._imgui_bundle.imgui.", "imgui."),
               ("imgee._imgee.", "imgee."))


class Param(NamedTuple):
    text: str     # as displayed, e.g. "offset: int = 0"
    name: str     # bare name ('' for the '*' marker)
    kind: str     # 'pos', 'var' (*args), 'kw' (keyword-only), 'varkw' (**kwargs) or 'marker'


class Signature(NamedTuple):
    params: Optional[List[Param]]   # None: unknown (doc only)
    ret: str
    doc: str
    overloads: int = 0


class CallContext(NamedTuple):
    name: str      # dotted callable name, e.g. 'xp.getDataf'
    argIndex: int  # index of the argument being typed (top-level commas so far)
    kwName: str    # 'x' when typing 'x=...' for this argument, else ''


# ---- where the cursor is --------------------------------------------------------------------

def call_context(text: str) -> Optional[CallContext]:
    """Innermost unclosed call in text (everything up to the cursor; may span lines), ignoring strings
    and comments. Give it enough lines to include the start of the call, e.g. the last 40."""
    stack: List[list] = []   # [bracket, position, commas, start of current argument]
    quote = ''
    i = 0
    while i < len(text):
        c = text[i]
        if quote:
            if c == '\\':
                i += 2
                continue
            if text.startswith(quote, i):
                i += len(quote)
                quote = ''
                continue
            if c == '\n' and len(quote) == 1:   # an unterminated one-line string ends with its line
                quote = ''
        elif c in '\'"':
            quote = text[i:i + 3] if text[i:i + 3] in ('"""', "\'\'\'") else c
            i += len(quote)
            continue
        elif c == '#':
            nl = text.find('\n', i)
            if nl < 0:
                break
            i = nl
            continue
        elif c in '([{':
            stack.append([c, i, 0, i + 1])
        elif c in ')]}':
            if stack:
                stack.pop()
        elif c == ',' and stack:
            stack[-1][2] += 1
            stack[-1][3] = i + 1
        i += 1
    if quote:
        return None
    for bracket, pos, commas, argStart in reversed(stack):
        if bracket != '(':
            continue
        m = re.search(r'([A-Za-z_]\w*(?:\s*\.\s*[A-Za-z_]\w*)*)\s*$', text[:pos])
        if not m or (m.start() > 0 and text[m.start() - 1] in '.)]'):
            return None    # '(1, 2)' is a tuple; 'f().g(' we can't resolve without calling f
        if re.match(r'(?:def|class)$', m.group(1)) or re.search(r'\b(?:def|class)\s+$', text[:m.start()]):
            return None    # a definition, not a call
        kw = re.match(r'\s*([A-Za-z_]\w*)\s*=(?!=)', text[argStart:])
        return CallContext(re.sub(r'\s+', '', m.group(1)), commas, kw.group(1) if kw else '')
    return None


def current_param(params: List[Param], ctx: CallContext) -> int:
    """Index in params of the parameter being typed, or -1."""
    if ctx.kwName:
        for i, p in enumerate(params):
            if p.name == ctx.kwName and p.kind in ('pos', 'kw'):
                return i
        return next((i for i, p in enumerate(params) if p.kind == 'varkw'), -1)
    positional = [i for i, p in enumerate(params) if p.kind == 'pos']
    if ctx.argIndex < len(positional):
        return positional[ctx.argIndex]
    return next((i for i, p in enumerate(params) if p.kind == 'var'), -1)


# ---- signatures -----------------------------------------------------------------------------

def first_paragraph(doc: str, max_lines: int = HINT_DOC_LINES) -> str:
    lines: list[str] = []
    for line in inspect.cleandoc(doc).splitlines():
        if not line.strip():
            if lines:
                break
            continue
        lines.append(line)
        if len(lines) >= max_lines:
            break
    return '\n'.join(lines)


def params_from_ast(node: ast.FunctionDef) -> List[Param]:
    a = node.args

    def show(arg: ast.arg, default: Optional[ast.expr], prefix: str = '') -> str:
        txt = prefix + arg.arg
        if arg.annotation is not None:
            txt += f': {ast.unparse(arg.annotation)}'
        if default is not None:
            txt += f' = {ast.unparse(default)}'
        return txt

    positional = a.posonlyargs + a.args
    defaults: List[Optional[ast.expr]] = [None] * (len(positional) - len(a.defaults)) + list(a.defaults)
    params = [Param(show(arg, d), arg.arg, 'pos') for arg, d in zip(positional, defaults)]
    if a.vararg:
        params.append(Param(show(a.vararg, None, '*'), a.vararg.arg, 'var'))
    elif a.kwonlyargs:
        params.append(Param('*', '', 'marker'))
    params += [Param(show(arg, d), arg.arg, 'kw') for arg, d in zip(a.kwonlyargs, a.kw_defaults)]
    if a.kwarg:
        params.append(Param(show(a.kwarg, None, '**'), a.kwarg.arg, 'varkw'))
    return params


def params_from_inspect(sig: inspect.Signature) -> List[Param]:
    kinds = {inspect.Parameter.POSITIONAL_ONLY: 'pos', inspect.Parameter.POSITIONAL_OR_KEYWORD: 'pos',
             inspect.Parameter.VAR_POSITIONAL: 'var', inspect.Parameter.KEYWORD_ONLY: 'kw',
             inspect.Parameter.VAR_KEYWORD: 'varkw'}
    params: List[Param] = []
    for p in sig.parameters.values():
        if p.kind == inspect.Parameter.KEYWORD_ONLY and not any(x.kind == 'var' for x in params) \
                and not any(x.kind == 'marker' for x in params):
            params.append(Param('*', '', 'marker'))
        params.append(Param(str(p), p.name, kinds[p.kind]))
    return params


def _shorten(text: str) -> str:
    for long, short in _QUALIFIERS:
        text = text.replace(long, short)
    return text


def _split_top_level(text: str, sep: str = ',') -> List[str]:
    """text split at top-level separators (not inside brackets or quotes)."""
    parts, depth, quote, start = [], 0, '', 0
    for i, c in enumerate(text):
        if quote:
            if c == quote and text[i - 1] != '\\':
                quote = ''
        elif c in '\'"':
            quote = c
        elif c in '([{<':
            depth += 1
        elif c in ')]}>' and not (c == '>' and text[i - 1] == '-'):
            depth -= 1
        elif c == sep and depth == 0:
            parts.append(text[start:i])
            start = i + 1
    parts.append(text[start:])
    return [p.strip() for p in parts if p.strip()]


def _params_from_text(args: str) -> List[Param]:
    params: List[Param] = []
    kw_only = False
    for piece in _split_top_level(args):
        if piece == '/':
            continue
        if piece == '*':
            params.append(Param('*', '', 'marker'))
            kw_only = True
            continue
        name = re.match(r'\**\s*([A-Za-z_]\w*)', piece)
        n = name.group(1) if name else piece
        if piece.startswith('**'):
            params.append(Param(piece, n, 'varkw'))
        elif piece.startswith('*'):
            params.append(Param(piece, n, 'var'))
            kw_only = True
        else:
            params.append(Param(piece, n, 'kw' if kw_only else 'pos'))
    if params and params[0].name in ('self', 'cls') and params[0].kind == 'pos':
        params = params[1:]                     # a method: self is never typed in the call
    return params


def doc_signatures(name: str, doc: str) -> Optional[Signature]:
    """The signature lines at the start of a compiled function's docstring: one per overload, then
    the description (imgee puts it after the signature: "knob(...) -> (changed, v): a rotary knob")."""
    lines = doc.splitlines()
    sigs: List[tuple[List[Param], str, str]] = []
    k = 0
    while k < len(lines) and lines[k].startswith(name + '('):
        line = _shorten(lines[k])
        depth, end = 0, -1
        for j in range(len(name), len(line)):
            if line[j] == '(':
                depth += 1
            elif line[j] == ')':
                depth -= 1
                if depth == 0:
                    end = j
                    break
        if end < 0:
            break
        args, rest = line[len(name) + 1:end], line[end + 1:].strip()
        ret, desc = '', ''
        if rest.startswith('->'):
            rest = rest[2:].strip()
            m = re.match(r'(\([^)]*\)|[^:]+?)\s*(?::\s+(.*))?$', rest)
            ret, desc = (m.group(1), m.group(2) or '') if m else (rest, '')
        elif rest.startswith(':'):
            desc = rest[1:].strip()
        sigs.append((_params_from_text(args), ret.strip(), desc))
        k += 1
    if not sigs:
        return None
    body = [ln for ln in lines[k:] if ln.strip() != 'Overloaded function.' and not re.match(r'\d+\. ``', ln)]
    paragraphs = re.split(r'\n\s*\n', inspect.cleandoc('\n'.join(body)))
    paragraphs = [p for p in paragraphs if p.strip() and not p.startswith('Python bindings defaults')]
    doc_text = sigs[0][2] or (first_paragraph(paragraphs[0]) if paragraphs else '')
    params, ret, _ = sigs[0]
    return Signature(params, ret, doc_text, len(sigs) - 1)


_stub_cache: Dict[str, Dict[str, List[ast.FunctionDef]]] = {}


def stub_functions(path: str) -> Dict[str, List[ast.FunctionDef]]:
    """name -> its module-level def(s) (several when @overload-ed) in a .pyi file; {} if unreadable."""
    if path not in _stub_cache:
        found: Dict[str, List[ast.FunctionDef]] = {}
        try:
            with open(path, 'r', encoding='utf-8') as fp:
                tree = ast.parse(fp.read())
            for node in tree.body:
                if isinstance(node, ast.FunctionDef):
                    found.setdefault(node.name, []).append(node)
        except (OSError, SyntaxError):
            pass
        _stub_cache[path] = found
    return _stub_cache[path]


def xp_stubs() -> Dict[str, List[ast.FunctionDef]]:
    """xp.* functions are C builtins without introspectable signatures: read them from xp.pyi."""
    import XPPython3  # pylint: disable=import-outside-toplevel
    return stub_functions(os.path.join(os.path.dirname(os.path.abspath(XPPython3.__file__)), 'xp.pyi'))


def resolve(dotted: str, namespace: Dict[str, Any]) -> Any:
    """The object named by dotted, looked up in namespace (then builtins) without running user code:
    properties are not evaluated (None for those)."""
    parts = dotted.split('.')
    if parts[0] in namespace:
        obj = namespace[parts[0]]
    elif hasattr(builtins, parts[0]):
        obj = getattr(builtins, parts[0])
    else:
        return None
    for part in parts[1:]:
        try:
            if isinstance(inspect.getattr_static(obj, part), property):
                return None
            obj = getattr(obj, part)
        except Exception:  # pylint: disable=broad-except
            return None
    return obj


def signature_of(obj: Any) -> Optional[Signature]:
    """Signature of a callable, from the best source available."""
    if obj is None or not callable(obj):
        return None
    try:
        from XPPython3 import xp  # pylint: disable=import-outside-toplevel
        xname = getattr(obj, '__name__', None)
        stubs = xp_stubs().get(xname, []) if xname and getattr(xp, xname, None) is obj else []
    except Exception:  # pylint: disable=broad-except
        stubs = []
    if stubs:
        node = stubs[0]
        return Signature(params_from_ast(node), ast.unparse(node.returns) if node.returns is not None else '',
                         first_paragraph(ast.get_docstring(node) or ''), len(stubs) - 1)
    raw_doc = inspect.getdoc(obj) or ''
    try:
        sig = inspect.signature(obj)
        ret = '' if sig.return_annotation is inspect.Signature.empty \
            else inspect.formatannotation(sig.return_annotation)
        return Signature(params_from_inspect(sig), ret, first_paragraph(raw_doc))
    except (TypeError, ValueError):
        pass
    name = getattr(obj, '__name__', '')
    from_doc = doc_signatures(name, raw_doc) if name else None
    if from_doc is not None:
        return from_doc
    doc = first_paragraph(raw_doc)
    return Signature(None, '', doc) if doc else None


def signature(dotted: str, namespace: Dict[str, Any], cache: Optional[Dict[str, Optional[Signature]]] = None) \
        -> Optional[Signature]:
    """signature_of(resolve(dotted, namespace)); cache (optional) remembers results -- clear it when the
    namespace's definitions change."""
    if cache is not None and dotted in cache:
        return cache[dotted]
    try:
        parts = dotted.split('.')
        stubs = xp_stubs().get(parts[1], []) if len(parts) == 2 and parts[0] == 'xp' else []
        if stubs:                               # xp.* by name, from xp.pyi (also when xp is a stand-in)
            node = stubs[0]
            result: Optional[Signature] = Signature(
                params_from_ast(node), ast.unparse(node.returns) if node.returns is not None else '',
                first_paragraph(ast.get_docstring(node) or ''), len(stubs) - 1)
        else:
            result = signature_of(resolve(dotted, namespace))
    except Exception:  # pylint: disable=broad-except
        result = None
    if cache is not None:
        cache[dotted] = result
    return result


# ---- completion -----------------------------------------------------------------------------

def complete(token: str, namespace: Dict[str, Any], limit: int = 2000) -> List[str]:
    """Completions of token ('na', 'obj.at', 'a.b.c') like the Python REPL's (rlcompleter: names,
    attributes, keywords, builtins; callables get a '('). For 'a.b.', a.b is evaluated -- attribute
    access only, but properties do run."""
    matches: List[str] = []
    completer = rlcompleter.Completer(namespace)
    try:
        for state in range(limit):
            m = completer.complete(token, state)
            if m is None:
                break
            if m not in matches:
                matches.append(m)
    except Exception:  # pylint: disable=broad-except
        pass  # e.g., evaluating 'obj' for 'obj.attr' raised: no completions
    return matches


def token_before(text: str) -> str:
    """The dotted name being typed at the end of text ('' if none)."""
    m = re.search(r'[A-Za-z_][\w.]*$|(?<![\w.])$', text)
    token = m.group(0) if m else ''
    return '' if token[:1].isdigit() else token


def in_class(text: str, cursor: int) -> bool:
    """Whether the cursor is inside a class statement's body, by indentation (so it works on code that does
    not parse, mid-edit)."""
    start = text.rfind('\n', 0, cursor) + 1
    line = text[start:cursor]
    indent = len(line) - len(line.lstrip())
    for above in reversed(text[:start].splitlines()):
        if indent == 0:
            break
        code = above.lstrip()
        if not code or code.startswith('#') or len(above) - len(code) >= indent:
            continue
        indent = len(above) - len(code)
        if re.match(r'class\b', code):
            return True
    return False


class Unknown:
    """A placeholder namespace value for names known only from source text (not yet run): it completes
    as a name, but has no attributes and is not callable."""
    __slots__ = ()


def names_in_source(source: str) -> List[str]:
    """Names a piece of source defines -- def / class names, assignment targets, for-loop variables,
    parameters, imports -- found textually, so it works on code that does not parse (mid-edit)."""
    names: set[str] = set()
    for m in re.finditer(r'^\s*(?:async\s+)?(?:def|class)\s+([A-Za-z_]\w*)', source, re.M):
        names.add(m.group(1))
    for m in re.finditer(r'^\s*(?:async\s+)?def\s+\w+\s*\(([^)]*)', source, re.M):
        for piece in _split_top_level(m.group(1)):
            n = re.match(r'\**\s*([A-Za-z_]\w*)', piece)
            if n:
                names.add(n.group(1))
    for m in re.finditer(r'^\s*([A-Za-z_][\w\s,]*?)\s*(?:[-+*/%&|^@]|//|\*\*|<<|>>)?=(?!=)', source, re.M):
        for part in m.group(1).split(','):
            if re.fullmatch(r'\s*[A-Za-z_]\w*\s*', part):
                names.add(part.strip())
    for m in re.finditer(r'\bfor\s+([A-Za-z_][\w\s,]*?)\s+in\b', source):
        names.update(p.strip() for p in m.group(1).split(',') if p.strip().isidentifier())
    for m in re.finditer(r'^\s*(?:from\s+\S+\s+)?import\s+(.+)$', source, re.M):
        for piece in m.group(1).split(','):
            parts = piece.split()
            if parts:
                names.add((parts[-1] if 'as' in parts else parts[0]).split('.')[0].strip('()'))
    return sorted(n for n in names if n.isidentifier())
