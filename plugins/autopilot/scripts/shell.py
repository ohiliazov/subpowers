"""Reads a shell command well enough to see which programs it starts. A tripwire for mistakes, not a sandbox."""

import re
from pathlib import Path
from typing import NamedTuple

KEYWORDS = {"if", "then", "elif", "else", "while", "until", "do", "{", "!", "time"}
SHELLS = {"bash", "sh", "zsh", "dash"}
# Programs that start another one, with their options that take a value.
WRAPPERS = {
    "sudo": {"-u", "-g", "-h", "-p", "-C", "-T", "-r", "-t"},
    "env": {"-u", "-C", "-S", "--unset", "--chdir"},
    "timeout": {"-s", "-k", "--signal", "--kill-after"},
    "nice": {"-n", "--adjustment"},
    "xargs": {"-I", "-n", "-P", "-L", "-d", "-E", "-s"},
    "exec": {"-a"},
    "caffeinate": {"-t", "-w"},
    "command": set(),
    "nohup": set(),
    "stdbuf": set(),
    "npx": {"-p", "--package"},
    "bunx": {"-p", "--package"},
    "uvx": {"--from", "--with", "--python", "-p"},
}
# The same for programs that do it through a subcommand.
RUNS = (
    ("uv", "tool", "run"),
    ("uv", "run"),
    ("pnpm", "exec"),
    ("pnpm", "dlx"),
    ("yarn", "exec"),
    ("yarn", "dlx"),
    ("npm", "exec"),
    ("poetry", "run"),
    ("pipx", "run"),
    ("bundle", "exec"),
)
RUN_VALUES = {"--from", "--with", "--python", "--package", "-p", "--extra", "--group", "--project", "--directory"}
DEEP = 6


class Command(NamedTuple):
    words: list  # the program's name, then its arguments
    files: list  # what its output is redirected to


class Reader:
    """Splits shell text into commands, following quotes, comments, here-documents and substitutions."""

    def __init__(self, text, depth=0):
        self.text, self.at, self.depth = text, 0, depth
        self.found, self.nested = [], []
        self.words, self.files, self.word = [], [], None
        self.redirect = None  # the operator whose target comes next
        self.quoted = False  # whether the current word has quotes, which matters for a here-document's end
        self.waiting = []  # here-documents that start on the next line
        self.scripts = []

    def add(self, text):
        self.word = (self.word or "") + text

    def end_word(self):
        if self.word is None:
            return
        word, self.word = self.word, None
        if self.redirect is None:
            self.words.append(word)
        elif self.redirect in ("<<", "<<-"):
            self.waiting.append((word, self.redirect == "<<-", self.quoted, len(self.found)))
        elif ">" in self.redirect and not (self.redirect == ">&" and re.fullmatch(r"\d+|-", word)):
            self.files.append(word)
        self.redirect, self.quoted = None, False

    def end_command(self):
        self.end_word()
        self.redirect = None
        self.found.append(Command(self.words, self.files))
        self.words, self.files = [], []

    def inner(self, text):
        if self.depth < DEEP:
            self.nested += Reader(text, self.depth + 1).read()

    def until(self, opened, closed):
        """The text up to the closing bracket, stepping over quotes. `at` stands just after the opening one."""
        start, level = self.at, 1
        while self.at < len(self.text):
            char = self.text[self.at]
            if char == "\\":
                self.at += 1
            elif char == "'" or char == '"':
                end = self.text.find(char, self.at + 1)
                self.at = end if end != -1 else len(self.text)
            elif char == opened:
                level += 1
            elif char == closed:
                level -= 1
                if not level:
                    self.at += 1
                    return self.text[start : self.at - 1]
            self.at += 1
        return self.text[start:]

    def dollar(self):
        """An expansion. Returns whether there was one at this place."""
        after = self.text[self.at + 1 : self.at + 2]
        if after not in ("(", "{"):
            return False
        self.at += 2
        body = self.until(after, {"(": ")", "{": "}"}[after])
        if after == "(":
            self.inner(body)
            self.add(f"$({body})")
        else:
            self.add(f"${{{body}}}")
        return True

    def backticks(self):
        end = self.at + 1
        while end < len(self.text) and self.text[end] != "`":
            end += 2 if self.text[end] == "\\" else 1
        body = self.text[self.at + 1 : end].replace("\\`", "`")
        self.at = end + 1
        self.inner(body)
        self.add(f"`{body}`")

    def double_quoted(self):
        self.at += 1
        self.add("")
        self.quoted = True
        while self.at < len(self.text) and self.text[self.at] != '"':
            char = self.text[self.at]
            if char == "\\" and self.text[self.at + 1 : self.at + 2] in ("$", "`", '"', "\\", "\n"):
                self.add(self.text[self.at + 1].replace("\n", ""))
                self.at += 2
            elif char == "`":
                self.backticks()
            elif char != "$" or not self.dollar():
                self.add(char)
                self.at += 1
        self.at += 1

    def single_quoted(self, escapes=False):
        self.at += 1
        self.add("")
        self.quoted = True
        while self.at < len(self.text) and self.text[self.at] != "'":
            if escapes and self.text[self.at] == "\\":
                self.at += 1
            self.add(self.text[self.at : self.at + 1])
            self.at += 1
        self.at += 1

    def here_documents(self):
        """Step over the documents that start on this line. A shell runs its own; others may still substitute."""
        for end, tabs, quoted, place in self.waiting:
            lines = []
            while self.at < len(self.text):
                stop = self.text.find("\n", self.at)
                stop = len(self.text) if stop == -1 else stop
                line, self.at = self.text[self.at : stop], stop + 1
                if (line.lstrip("\t") if tabs else line) == end:
                    break
                lines.append(line)
            body = "\n".join(lines)
            self.scripts.append((place, body))
            if not quoted:
                part = Reader(body, self.depth)
                part.substitutions()
                self.nested += part.nested
        self.waiting = []

    def substitutions(self):
        while self.at < len(self.text):
            char = self.text[self.at]
            if char == "\\":
                self.at += 2
            elif char == "`":
                self.backticks()
            elif char != "$" or not self.dollar():
                self.at += 1

    def operator(self, char):
        two, three = self.text[self.at : self.at + 2], self.text[self.at : self.at + 3]
        if two in ("<(", ">("):
            self.at += 2
            self.inner(self.until("(", ")"))
            self.add("/dev/fd/0")
        elif char in "<>" or two == "&>":
            if self.word is not None and self.word.isdigit():
                self.word = None
            self.end_word()
            found = next(
                each
                for each in (three, two, char)
                if each in ("<<<", "<<-", "&>>", "&>", "<<", ">>", ">&", "<&", ">|", "<>", "<", ">")
            )
            self.redirect = found
            self.at += len(found)
        else:
            self.end_command()
            self.at += 1

    def read(self):
        while self.at < len(self.text):
            char = self.text[self.at]
            if char == "\\":
                if self.text[self.at + 1 : self.at + 2] != "\n":
                    self.add(self.text[self.at + 1 : self.at + 2])
                self.at += 2
            elif char == "'":
                self.single_quoted()
            elif char == '"':
                self.double_quoted()
            elif char == "`":
                self.backticks()
            elif char == "$":
                if self.text[self.at + 1 : self.at + 2] == "'":
                    self.at += 1
                    self.single_quoted(escapes=True)
                elif not self.dollar():
                    self.add(char)
                    self.at += 1
            elif char == "#" and self.word is None:
                end = self.text.find("\n", self.at)
                self.at = end if end != -1 else len(self.text)
            elif char == "\n":
                self.end_command()
                self.at += 1
                self.here_documents()
            elif char.isspace():
                self.end_word()
                self.at += 1
            elif char in ";&|()<>":
                self.operator(char)
            else:
                self.add(char)
                self.at += 1
        self.end_command()
        return self.commands()

    def commands(self):
        done = []
        for place, (raw, files) in enumerate(self.found):
            words = unwrap(raw)
            if not words and not files:
                continue
            words = [program(words[0]), *words[1:]] if words else [""]
            done.append(Command(words, files))
            if words[0] in SHELLS:
                for index, word in enumerate(words[1:-1], 1):
                    if re.fullmatch(r"-[a-z]*c[a-z]*", word):
                        self.inner(words[index + 1])
                        break
                for owner, body in self.scripts:
                    if owner == place:
                        self.inner(body)
            elif words[0] == "eval":
                self.inner(" ".join(words[1:]))
        return done + self.nested


def program(word):
    """The name a program is known by, without its folder or the version npx was asked for."""
    name = Path(word).name
    return name.split("@")[0] or name


def skip_options(words, values):
    while words and words[0].startswith("-"):
        words = words[2 if words[0] in values else 1 :]
    return words


def unwrap(words):
    """Drop what stands before the program: keywords, variables, and programs that only start another."""
    while words:
        name = program(words[0])
        if words[0] in KEYWORDS or re.match(r"[A-Za-z_]\w*\+?=", words[0]):
            words = words[1:]
        elif name in WRAPPERS and len(words) > 1:
            words = skip_options(words[1:], WRAPPERS[name])
            if name == "timeout":
                words = words[1:]
        elif re.fullmatch(r"python[\d.]*", name) and words[1:2] == ["-m"]:
            words = words[2:]
        elif run := next((run for run in RUNS if (name, *words[1 : len(run)]) == run), None):
            words = skip_options(words[len(run) :], RUN_VALUES)
        else:
            break
    return words


def commands(text):
    """Every command the text runs, with nested shells and substitutions opened up."""
    return Reader(text).read()
