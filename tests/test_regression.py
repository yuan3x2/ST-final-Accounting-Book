from pathlib import Path
import os
import runpy
import shutil
import sqlite3
from tkinter import messagebox
from unittest.mock import Mock, patch

import pytest
import ttkbootstrap as ttk

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def gui(tmp_path_factory):
    # app.py opens its database and enters mainloop at import time.
    original = Path.cwd()
    os.chdir(tmp_path_factory.mktemp("startup"))
    try:
        with patch.object(ttk.Window, "mainloop", lambda window: window.withdraw()):
            app = runpy.run_path(str(ROOT / "app.py"))
        app["conn"].close()
    finally:
        os.chdir(original)
    yield app["load_expenses"].__globals__
    app["root"].destroy()


@pytest.fixture
def book(gui, tmp_path, monkeypatch):
    error = Mock()
    monkeypatch.setattr(messagebox, "showerror", error)
    path = tmp_path / "expenses.db"

    def open_book(task, month="2025-03"):
        shutil.copyfile(ROOT / "DateBase" / f"Task{task}.db", path)
        conn = sqlite3.connect(path)
        gui.update(conn=conn, cursor=conn.cursor(), exp=True,
                   sort_ascending=True, sort_date_ascending=True)
        gui["month_entry"].set(month)
        gui["load_expenses"]()
        return gui

    try:
        yield open_book
    finally:
        gui["conn"].close()


def rows(app):
    tree = app["tree"]
    return [tree.item(i, "values") for i in tree.get_children()]


def add(app, amount="12.50", kind="支出"):
    app["type_var"].set(kind)
    for widget, value in [(app["entry_name"], "tea"), (app["entry_amount"], amount),
                          (app["entry_category"], "drink"), (app["date_entry"].entry, "2025/3/2")]:
        widget.delete(0, "end")
        widget.insert(0, value)
    app["add_expense"]()


@pytest.mark.parametrize("kind", ["收入", "支出"])
def test_add(book, kind):
    app = book("1_expenses")
    add(app, kind=kind)
    if kind == "收入":
        app["changetoinc"]()
    assert rows(app) == [("tea", "$12.50", "drink", kind, "2025/3/2")]
    assert app["entry_amount"].get() == ""


@pytest.mark.parametrize("amount,reason", [
    ("abc", "數字"), ("-1", "負數"), ("1.234", "兩位小數"), ("", "所有欄位")
])
def test_invalid_amount(book, amount, reason):
    app = book("3_expenses")
    add(app, amount)
    messagebox.showerror.assert_called_once()
    assert reason in messagebox.showerror.call_args.args[1]
    assert app["conn"].execute("SELECT count(*) FROM expenses").fetchone() == (0,)


def test_delete(book):
    app = book("2_expenses")
    tree = app["tree"]
    app["delete_expense"]()
    messagebox.showerror.assert_called_once()
    tree.selection_set(tree.get_children()[0])
    app["delete_expense"]()
    assert rows(app) == []
    assert app["conn"].execute("SELECT count(*) FROM expenses").fetchone() == (0,)


@pytest.mark.parametrize("task,income,expense", [
    (4, ["income"], ["outcome"]), (5, ["income"], ["outcome"]), (11, ["mom"], ["milk", "pen"])
])
def test_switch_type(book, task, income, expense):
    app = book(f"{task}_expenses")
    app["changetoinc"]()
    assert [(r[0], r[3]) for r in rows(app)] == [(n, "收入") for n in income]
    app["changetoexp"]()
    assert [(r[0], r[3]) for r in rows(app)] == [(n, "支出") for n in expense]


@pytest.mark.parametrize("case,month,name", [(1, "2025-05", "water"), (2, "2024-11", "apple")])
def test_month(book, case, month, name):
    app = book(f"6_{case}_expenses", month)
    assert [r[0] for r in rows(app)] == [name]
    app["month_entry"].set("2025-04")
    app["load_expenses"]()
    assert not rows(app)


@pytest.mark.parametrize("task,case,expected", [
    (7, "none", []), (7, "normal", [30, 50, 2000]), (7, "same", [30, 50, 50, 2000]),
    (8, "single", [1]), (8, "normal", [1, 2, 3]), (8, "same", [1, 1, 2, 3])
])
def test_sort(book, task, case, expected):
    app = book(f"{task}_expenses_{case}")
    sort = app["sort_expenses_by_amount" if task == 7 else "sort_expenses_by_date"]
    original = sorted(rows(app))
    for order in [expected, expected[::-1]]:
        sort()
        assert sorted(rows(app)) == original
        assert [float(r[1][1:]) if task == 7 else int(r[4].split("/")[-1])
                for r in rows(app)] == order


def test_balance(book):
    app = book("9_expenses")
    for switch in ["changetoexp", "changetoinc"]:
        app[switch]()
        label = app["balance_label"].cget("text")
        for part in ["總收入: $500.00", "總支出: $250.00", "結餘: $250.00"]:
            assert part in label


def test_reopen(book, tmp_path):
    app = book("10_expenses")
    add(app)
    app["conn"].close()
    conn = sqlite3.connect(tmp_path / "expenses.db")
    app.update(conn=conn, cursor=conn.cursor())
    app["load_expenses"]()
    assert rows(app) == [("tea", "$12.50", "drink", "支出", "2025/3/2")]


class KnownRegression(Exception):
    """Only the exact known failure is allowed to fail in CI."""


@pytest.mark.xfail(strict=True, raises=KnownRegression, reason="January includes November")
def test_january_excludes_november(book):
    app = book("6_2_expenses", "2024-01")
    if [r[0] for r in rows(app)] == ["apple"]:
        raise KnownRegression("月份前綴比對將 11 月列入 1 月")
    assert not rows(app)


@pytest.mark.xfail(strict=True, raises=KnownRegression, reason="Deletion removes both duplicates")
def test_delete_one_duplicate(book):
    app = book("1_expenses")
    add(app)
    add(app)
    tree = app["tree"]
    assert len(rows(app)) == 2
    tree.selection_set(tree.get_children()[0])
    app["delete_expense"]()
    count = app["conn"].execute("SELECT count(*) FROM expenses").fetchone()[0]
    if count == 0 and not rows(app):
        raise KnownRegression("依欄位值刪除會同時刪除重複紀錄")
    assert count == len(rows(app)) == 1
