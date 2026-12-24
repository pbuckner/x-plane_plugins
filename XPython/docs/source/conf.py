# Configuration file for the Sphinx documentation builder.
#
# This file only contains a selection of the most common options. For a full
# list see the documentation:
# https://www.sphinx-doc.org/en/master/usage/configuration.html

# -- Path setup --------------------------------------------------------------

# If extensions (or modules to document with autodoc) are in another directory,
# add these directories to sys.path here. If the directory is relative to the
# documentation root, use os.path.abspath to make it absolute, like shown here.
#
import os
import sys
sys.path.insert(0, os.path.abspath('.'))
sys.path.insert(0, os.path.abspath('../../Resources/plugins/XPPython3'))
sys.path.insert(0, os.path.abspath('../../stubs'))


# -- Project information -----------------------------------------------------

project = 'XPPython3'
copyright = '2026, Peter Buckner'
author = 'Peter Buckner'

master_doc = 'index'

# The full version, including alpha/beta/rc tags
release = 'beta'

# -- general configuration ---------------------------------------------------

# Add any Sphinx extension module names here, as strings. They can be
# extensions coming with Sphinx (named 'sphinx.ext.*') or your custom
# ones.

rst_prolog = """
.. |br| raw:: html

   <br/>

"""

extensions = [
    'sphinx_comments',
    'sphinx.ext.autodoc',
    'sphinx.ext.githubpages',
    'sphinx.ext.todo',
    'sphinx_search.extension',
    'sphinx.ext.intersphinx',
]

# Other projects' docs, linked by name:
#  - imgui-bundle, for imgui types: :class:`imgui.MouseCursor_` or :class:`imgui_bundle.imgui.MouseCursor_`
#    (its inventory has only labels: imgui_bundle_ref() below maps the names to them)
#  - the X-Plane SDK: :c:func:`XPLMGetDatai`, :c:type:`XPLMDrawCallback_f`, :c:enumerator:`xplm_Phase_Window` ...
#    from xpsdk.inv, built by xpsdk_inventory.py (rerun it when the SDK changes)
import xpsdk_inventory
intersphinx_mapping = {
    'imgui_bundle': ('https://imgui-bundle.pages.dev/doc/', None),
    'xpsdk': (xpsdk_inventory.BASE, xpsdk_inventory.INVENTORY),
}
intersphinx_disabled_reftypes = ['std:*']   # :ref: and :doc: never resolve to another project's pages

# Add any paths that contain templates here, relative to this directory.
templates_path = ['_templates']

# List of patterns, relative to source directory, that match files and
# directories to ignore when looking for source files.
# This pattern also affects html_static_path and html_extra_path.
exclude_patterns: list[str] = []


# -- Options for HTML output -------------------------------------------------

# The theme to use for HTML and HTML Help pages.  See the documentation for
# a list of builtin themes.
#

html_js_files = [
    'js/versions.js'
]
html_theme = 'python_docs_theme'
html_theme_path = ['_theme', ]
html_last_updated_fmt = ""
html_theme_options = {
    'root_name': '',
    'root_icon': 'xppython3.png',
    'root_url': '',
    'issues_url': '/en/latest/usage/getting_support.html',
    'collapsiblesidebar': True,
    'versionhash': {'latest': 'v4.8.0',
                    'beta': 'v4.8.1 BETA',
                    '3.1.5': 'v3.1.5'}
}
html_sidebars = {
    '**': ['versions.html', 'globaltoc.html', 'relations.html', 'searchbox.html']
}
html_modindex_common_prefix = ['xp.', ]
html_toc_object_entries = False
html_title = f"{project} {html_theme_options['versionhash'][release]}"
html_js_files = [
    'js/versions.js'
]
html_css_files = [
    'css/custom.css'
]
html_show_sourcelink = False

# Add any paths that contain custom static files (such as style sheets) here,
# relative to this directory. They are copied after the builtin static files,
# so a file named "default.css" will overwrite the builtin "default.css".
html_static_path = ['_static']

html_compact_lists = False  # always add blank line between list items (.. rst-class:: compact otherwise)

add_module_names = False

# comments_config = {
#     "hypothesis": True
# }

from docutils import nodes

def single_kbd_role(name, rawtext, text, lineno, inliner, options={}, content=[]):
    node = nodes.literal(rawtext, text, classes=['kbd'])
    node.tagname = 'kbd'
    return [node], []

def imgui_bundle_ref(app, env, node, contnode):
    """Python refs to imgui_bundle.imgui.X (or imgui.X) -> the imgui-bundle docs, whose inventory
    lists them only as lowercase labels (e.g. imgui_bundle.imgui.mousecursor_)."""
    if node.get('refdomain') != 'py':
        return None
    target = node.get('reftarget', '')
    if target.startswith('imgui.'):
        target = 'imgui_bundle.' + target
    if not target.startswith('imgui_bundle.'):
        return None
    labels = env.intersphinx_named_inventory.get('imgui_bundle', {}).get('std:label', {})
    item = labels.get(target.lower())
    if item is None and target.count('.') > 2:            # an enum member: link its enum
        item = labels.get(target.rsplit('.', 1)[0].lower())
    if item is None:
        return None                                       # Sphinx warns, as for any unknown reference
    uri = item.uri if hasattr(item, 'uri') else item[2]
    ref = nodes.reference('', '', internal=False, refuri=uri)
    ref.append(contnode)
    return ref

def setup(app):
    app.add_role('kbd', single_kbd_role, override=True)
    app.connect('missing-reference', imgui_bundle_ref)
