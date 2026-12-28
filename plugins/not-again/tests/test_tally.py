import pytest
import tally

HEAD = ",".join(tally.COLUMNS)


def score(run, session, turn, value, check="evidence", client="claude"):
    return f'{run},{check},{client},{session},{turn},{turn},{value},no,"said done, ran nothing"'


def save(tmp_path, *lines, head=HEAD):
    path = tmp_path / "scores.csv"
    path.write_text("\n".join([head, *lines]) + "\n")
    return str(path)


def runs(before, after, sessions=3):
    lines = []
    for run, (passed, missed) in (("old", before), ("new", after)):
        values = ["pass"] * passed + ["miss"] * missed
        lines += [score(run, f"{run}{n % sessions}", n + 1, value) for n, value in enumerate(values)]
    return lines


def compare(tmp_path, capsys, lines):
    assert tally.main([save(tmp_path, *lines), "--before", "old", "--after", "new"]) == 0
    return capsys.readouterr().out


def test_unclear_scores_stay_out_of_the_rate(tmp_path, capsys):
    path = save(tmp_path, score("a", "s", 1, "pass"), score("a", "s", 2, "miss"), score("a", "s", 3, "insufficient"))
    assert tally.main([path]) == 0
    assert "| a | evidence | claude | 1/2 (50%) | 1 | 1 | 1 | 0 | 1 |" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("before", "after", "verdict"),
    [
        ((2, 18), (18, 2), "| better |"),
        ((18, 2), (2, 18), "| worse |"),
        ((10, 10), (12, 8), "could be chance"),
        ((0, 5), (5, 0), "too little evidence"),
    ],
)
def test_verdicts(tmp_path, capsys, before, after, verdict):
    assert verdict in compare(tmp_path, capsys, runs(before, after))


def test_one_long_session_is_not_enough(tmp_path, capsys):
    assert "too little evidence" in compare(tmp_path, capsys, runs((2, 18), (18, 2), sessions=1))


def test_check_missing_from_one_run_is_named(tmp_path, capsys):
    out = compare(tmp_path, capsys, [*runs((2, 18), (18, 2)), score("new", "n", 1, "pass", check="scope")])
    assert "not compared: scope (claude)" in out


def test_fisher_matches_known_values():
    assert tally.fisher(3, 1, 1, 3) == pytest.approx(0.4857, abs=1e-4)
    assert tally.fisher(1, 9, 11, 3) == pytest.approx(0.002759, abs=1e-6)
    assert tally.fisher(0, 0, 0, 0) == 1.0


def test_holm_adjustment():
    assert tally.holm({"a": 0.01, "b": 0.04, "c": 0.03}) == pytest.approx({"a": 0.03, "c": 0.06, "b": 0.06})


@pytest.mark.parametrize(
    ("lines", "message"),
    [
        ([], "no scores"),
        ([score("a", "s", 1, "maybe")], "score must be"),
        ([score("a", "s", 0, "pass")], "above 0"),
        ([score("a", "", 1, "pass")], "empty session"),
        ([score("a", "s", 1, "pass"), score("b", "s", 1, "miss")], "score each opportunity once"),
        (["a,c,claude,s,1,1,pass,no,two,parts"], "wrong number of columns"),
        (["a,c,claude,s,1,1,pass"], "wrong number of columns"),
    ],
)
def test_bad_rows_stop_the_report(tmp_path, capsys, lines, message):
    assert tally.main([save(tmp_path, *lines)]) == 1
    out = capsys.readouterr()
    assert message in out.err and out.out == ""


def test_wrong_header_and_unknown_run(tmp_path, capsys):
    assert tally.main([save(tmp_path, head="a,b")]) == 1
    assert tally.main([save(tmp_path, score("a", "s", 1, "pass")), "--before", "a", "--after", "zz"]) == 1
    assert "it has: a" in capsys.readouterr().err
