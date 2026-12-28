import pytest
from shell import commands


def names(text):
    return [" ".join(command.words) for command in commands(text) if command.words != [""]]


@pytest.mark.parametrize(
    "text, expected",
    [
        ("a b; c && d || e | f & g", ["a b", "c", "d", "e", "f", "g"]),
        ("a 'b; c' \"d && e\"", ["a b; c d && e"]),
        ("a \\\n b", ["a b"]),
        ("# it's a comment\na", ["a"]),
        ("a b#c # d", ["a b#c"]),
        ("X=1 Y='2 3' a", ["a"]),
        ("(a; b) ; { c; }", ["a", "b", "c", "}"]),
        ("if a; then b; elif c; else d; fi", ["a", "b", "c", "d", "fi"]),
        ("while ! a; do b; done", ["a", "b", "done"]),
        ("/usr/bin/a b", ["a b"]),
        ("a 2>&1 >out 2>/dev/null <in b", ["a b"]),
        ("a &>out; b", ["a", "b"]),
        ("a <<'X'\nit's `b` $(c)\nX\nd", ["a", "d"]),
        ("a <<X\n`b` $(c)\nX\nd", ["a", "d", "b", "c"]),
        ("a <<-X && e\n\tb\n\tX\nd", ["a", "e", "d"]),
        ("bash <<'X'\nb\nX\nd", ["bash", "d", "b"]),
        ("a <<<b", ["a"]),
        ("a <(b c)", ["a /dev/fd/0", "b c"]),
        ("bash -lc 'a; b'", ["bash -lc a; b", "a", "b"]),
        ("eval 'a b'", ["eval a b", "a b"]),
        ("sudo -u me -n a", ["a"]),
        ("env -u X -i Y=1 a", ["a"]),
        ("timeout -k 5 10s a b", ["a b"]),
        ("nice -n 5 nohup a", ["a"]),
        ("npx --yes vercel@latest --prod", ["vercel --prod"]),
        ("uvx --from a b c", ["b c"]),
        ("uv run --with x a b", ["a b"]),
        ("python3 -m a b", ["a b"]),
        ("a $'it\\'s; b'", ["a it's; b"]),
        ("a 'unclosed; b", ["a unclosed; b"]),
        ("a\nb 'unclosed; c", ["a", "b unclosed; c"]),
        ("", []),
    ],
)
def test_commands_are_found(text, expected):
    assert names(text) == expected


def test_substitutions_run_and_quoted_ones_do_not():
    assert "b" in names('a "$(b)"')
    assert "b" in names("a `b`")
    assert "c" in names('a "$(b "$(c)")"')
    assert "c" in names('a "$(b ")" ; c)"')
    assert names("a '$(b) `c`'") == ["a $(b) `c`"]
    assert names('a "\\$(b) \\`c\\`"') == ["a $(b) `c`"]


def test_output_files_are_found():
    assert commands("a > one 2>> two 2>&1")[0].files == ["one", "two"]
    assert commands("> one")[0].files == ["one"]


def test_deep_nesting_ends():
    assert names("$(" * 50 + "a" + ")" * 50)
