Grammars and reference trees for `src/language/grammar_tests.blood`.

`*.wasm` are the MIT-licensed tree-sitter grammars c 0.24.2, python 0.25.0, json 0.24.8 and
javascript 0.25.0, built with `clang --target=wasm32`. Each `X.tree` is what the official
tree-sitter 0.27.0 library makes of the file `X`. `a.c` and `a.py` are files from the TOML and
Python grammar packages.
