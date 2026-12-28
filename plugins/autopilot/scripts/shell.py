"""Reads a shell command well enough to see which programs it starts. A tripwire for mistakes, not a sandbox."""

import re
import shlex
from pathlib import Path

SEPARATORS = set("();<>|&")
WRAPPERS = {"sudo", "env", "command", "nohup", "time", "xargs", "exec", "nice", "timeout", "then", "do", "else", "!"}
SHELLS = {"bash", "sh", "zsh", "dash"}
INNER = re.compile(r"\$\((.*)\)|`([^`]*)`", re.DOTALL)
DEEP = 5


def tokens(command):
    lexer = shlex.shlex(command.replace("\\\n", " ").replace("\n", " ; "), posix=True, punctuation_chars=True)
    lexer.whitespace_split, lexer.commenters = True, ""
    try:
        return list(lexer)
    except ValueError:
        return command.split()


def unwrap(words):
    """Drop what stands before the program: variables, and wrappers with their options."""
    while words:
        if re.match(r"[A-Za-z_]\w*=", words[0]) or words[0] == "$":
            words = words[1:]
        elif Path(words[0]).name in WRAPPERS:
            words = words[1:]
            while words and (words[0].startswith("-") or re.fullmatch(r"[\d.]+[smhd]?", words[0])):
                words = words[1:]
        else:
            break
    return words


def simple(command):
    found, words = [], []
    for token in [*tokens(command), ";"]:
        if not token or not set(token) <= SEPARATORS:
            words.append(token)
            continue
        if words := unwrap(words):
            found.append([Path(words[0]).name, *words[1:]])
        words = []
    return found


def programs(command, depth=0):
    """Every program the command starts, as its words, with nested shells and substitutions opened up."""
    if depth == DEEP:
        return []
    found = simple(command)
    nested = []
    for words in found:
        if words[0] in SHELLS and "-c" in words[:-1]:
            nested.append(words[words.index("-c") + 1])
        elif words[0] == "eval":
            nested.append(" ".join(words[1:]))
        nested += [match[1] or match[2] or "" for word in words for match in INNER.finditer(word)]
    return found + [words for each in nested for words in programs(each, depth + 1)]
