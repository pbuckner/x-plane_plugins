"""Build a Sphinx inventory (xpsdk.inv) for the X-Plane SDK API docs, from the site's MkDocs search index.

The SDK site publishes no objects.inv (feature request filed), but its search index lists every API symbol
with its page anchor, and each entry's text holds the C declaration, from which the kind is read:

    #define NAME ...                  -> c:macro       (XPLM_MSG_... messages too)
    typedef ... (* NAME)( ... );      -> c:type        (callbacks)
    typedef struct { ... } NAME;      -> c:struct
    ... NAME( ... );                  -> c:function
    "Name Value Description" table,
    or "a, b, c, ..." constants       -> c:enum, and each constant -> c:enumerator (linking to the enum)
    typedef ... NAME;                 -> c:type

conf.py hands the file to intersphinx, so the pages can write :c:func:`XPLMGetDatai`,
:c:type:`XPLMDrawCallback_f`, :c:enumerator:`xplm_Phase_Window` ... (or :c:func:`Official SDK <XPLMGetDatai>`).

The SDK changes rarely: rerun this when it does, and commit xpsdk.inv:

    python3 xpsdk_inventory.py            # from docs/source; --base URL for another site
"""
import json
import os
import re
import sys
import urllib.request
import zlib

BASE = "https://xpsdk-api.docs.staging.x-plane.com/"     # the published site, once it is public
INVENTORY = os.path.join(os.path.dirname(os.path.abspath(__file__)), "xpsdk.inv")

IDENT = r"[A-Za-z_][A-Za-z0-9_]*"
C_NAME = re.compile(IDENT)
CONSTANT = re.compile(r"(?:xp|XP|kXP|FMOD_)\w*|\w*_\w*")    # not words caught from descriptions
TABLE = "Name Value Description"


def kind(name, text):
    """The Sphinx C-domain object type of symbol name, from its declaration in text (None: not a symbol)."""
    n = re.escape(name)
    if re.search(rf"#define\s+{n}\b", text):
        return "c:macro"
    if re.search(rf"\(\s*\*\s*{n}\s*\)\s*\(", text):
        return "c:type"
    if re.search(rf"typedef\s+struct\b.*?\}}\s*{n}\s*;", text, re.S):
        return "c:struct"
    if re.search(rf"\b{n}\s*\(", text) and not re.search(rf"typedef[^;]*\b{n}\s*;", text):
        return "c:function"
    if TABLE in text or listed_constants(text):
        return "c:enum"
    if re.search(rf"typedef\b[^;]*\b{n}\s*;", text):
        return "c:type"
    return None


def listed_constants(text):
    """Constants given as a list: "xplm_key_pause, xplm_key_revthrust, ..."."""
    m = re.search(rf"((?:{IDENT}\s*,\s*){{3,}}{IDENT})", text)
    return re.findall(IDENT, m.group(1)) if m else []


def constants(text):
    """An enum's constants: the first column of its table, or its list."""
    i = text.find(TABLE)
    if i < 0:
        names = listed_constants(text)
    else:
        rows = text[i + len(TABLE):].split(" Used by: ")[0]
        names = re.findall(rf"(?<!\S)({IDENT})\s+\(?(?:-?\d+|0x[0-9A-Fa-f]+)\)?(?!\S)", rows)
    return [c for c in names if CONSTANT.fullmatch(c)]


def entries(docs):
    """{(name, role): uri} from the search index's docs list."""
    out = {}
    for d in docs:
        uri, title, text = d["location"], d["title"], d["text"]
        if "#" not in uri:                      # a whole page, not a symbol
            continue
        named = C_NAME.fullmatch(title) is not None
        # an enum headed by prose ("Button Types") has no name to link, but its constants do
        role = kind(title, text) if named else ("c:enum" if TABLE in text else None)
        if role is None:
            continue
        if named:
            out.setdefault((title, role), uri)
        if role == "c:enum":
            for c in constants(text):
                out.setdefault((c, "c:enumerator"), uri)
    return out


def write(items, path, project="X-Plane SDK", version=""):
    lines = "".join(f"{name} {role} 1 {uri} -\n" for (name, role), uri in sorted(items.items()))
    header = (f"# Sphinx inventory version 2\n# Project: {project}\n# Version: {version}\n"
              "# The remainder of this file is compressed using zlib.\n")
    with open(path, "wb") as f:
        f.write(header.encode() + zlib.compress(lines.encode()))


def build(base=BASE, path=INVENTORY):
    url = base.rstrip("/") + "/search/search_index.json"
    with urllib.request.urlopen(url, timeout=60) as r:
        docs = json.load(r)["docs"]
    items = entries(docs)
    write(items, path)
    return items


if __name__ == "__main__":
    import argparse
    import collections
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--base", default=BASE, help=f"the SDK docs site (default {BASE})")
    p.add_argument("--out", default=INVENTORY, help="the inventory to write (default: xpsdk.inv here)")
    a = p.parse_args()
    items = build(a.base, a.out)
    counts = collections.Counter(role for _, role in items)
    print(f"{a.out}: {len(items)} entries ({', '.join(f'{n} {r[2:]}' for r, n in sorted(counts.items()))})")
    sys.exit(0 if items else 1)
