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


def test_january_excludes_november(book):
    app = book("6_2_expenses", "2024-01")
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


"""Reviewed AC-01..13 checks; independent temporary ledger, real GUI events.

UI contract: category_dropdown (readonly Combobox), subtotal_label (count/total),
clear_category_filter() callback. Existing monthly totals and tree remain public.
AC-14 keyboard and visual acceptance remains manual.
"""
import re
from tkinter import messagebox
import pytest

DATA = [
    ("午餐", 120, "飲食", "支出", "2025/3/2"),
    ("早餐", 80, "飲食", "支出", "2025/3/1"),
    ("捷運", 50, "交通", "支出", "2025/3/3"),
    ("薪水", 1000, "薪資", "收入", "2025/3/4"),
    ("餐費退款", 30, "飲食", "收入", "2025/3/5"),
    ("晚餐", 150, "飲食", "支出", "2025/4/1"),
    ("火車", 600, "旅行", "支出", "2024/3/1"),
]


@pytest.fixture
def category_book(book):
    app = book("1_expenses")
    app["conn"].execute("DELETE FROM expenses")
    app["conn"].executemany("INSERT INTO expenses(name, amount, category, type, date) VALUES(?,?,?,?,?)", DATA)
    app["conn"].commit()
    app["exp"] = True
    app["sort_ascending"] = app["sort_date_ascending"] = True
    app["month_entry"].set("2025-03")
    if "category_dropdown" in app:
        app["category_dropdown"].set("全部類別")
    for key in ["entry_name", "entry_amount", "entry_category"]:
        app[key].delete(0, "end")
    app["load_expenses"]()
    return app


def controls(app):
    assert "category_dropdown" in app, "CF-02: category selector is missing"
    assert "subtotal_label" in app, "CF-03: visible count/subtotal is missing"
    assert callable(app.get("clear_category_filter")), "CF-04: clear callback is missing"
    return app["category_dropdown"]


def choose(app, category):
    combo = controls(app)
    combo.set(category)
    combo.event_generate("<<ComboboxSelected>>")
    app["root"].update()


def month(app, value):
    app["month_entry"].set(value)
    app["load_expenses"]()
    app["root"].update()


def names(app):
    return [row[0] for row in rows(app)]


def summary(app, count, total):
    controls(app)
    text = str(app["subtotal_label"].cget("text"))
    assert re.search(rf"(?<!\d){count}\s*筆", text), text
    assert f"${total:.2f}" in text, text


def balance(app, income, expense):
    text = str(app["balance_label"].cget("text"))
    for expected in [f"總收入: ${income:.2f}", f"總支出: ${expense:.2f}", f"結餘: ${income-expense:.2f}"]:
        assert expected in text, text


def enter(app, key, value):
    widget = app["date_entry"].entry if key == "date" else app[key]
    widget.delete(0, "end")
    widget.insert(0, value)


def add_transaction(app, title, amount, category):
    for key, value in [("entry_name", title), ("entry_amount", amount), ("entry_category", category), ("date", "2025/3/6")]:
        enter(app, key, value)
    app["type_var"].set("支出")
    app["add_expense"]()
    app["root"].update()


def delete_title(app, title):
    tree = app["tree"]
    selected = [i for i in tree.get_children() if tree.item(i, "values")[0] == title]
    assert len(selected) == 1
    tree.selection_set(selected[0])
    app["delete_expense"]()
    app["root"].update()


def test_ac_01_initial_options_and_totals(category_book):
    app = category_book
    combo = controls(app)
    assert tuple(combo.cget("values")) == ("全部類別", "交通", "薪資", "飲食")
    assert combo.get() == "全部類別"
    assert str(combo.cget("state")) == "readonly"
    assert names(app) == ["午餐", "早餐", "捷運"]
    summary(app, 3, 250)
    balance(app, 1030, 250)


def test_ac_02_filter_and_type_keep_month_totals(category_book):
    app = category_book
    choose(app, "飲食")
    assert names(app) == ["午餐", "早餐"]
    summary(app, 2, 200)
    balance(app, 1030, 250)
    app["changetoinc"]()
    assert controls(app).get() == "飲食"
    assert names(app) == ["餐費退款"]
    summary(app, 1, 30)
    balance(app, 1030, 250)


def test_ac_03_empty_type_and_clear(category_book):
    app = category_book
    choose(app, "薪資")
    assert names(app) == []
    summary(app, 0, 0)
    app["clear_category_filter"]()
    assert names(app) == ["午餐", "早餐", "捷運"]
    assert app["month_entry"].get() == "2025-03"
    assert app["exp"] is True
    summary(app, 3, 250)


def test_ac_04_preserve_valid_category_on_month_change(category_book):
    app = category_book
    choose(app, "飲食")
    month(app, "2025-04")
    assert controls(app).get() == "飲食"
    assert names(app) == ["晚餐"]
    summary(app, 1, 150)
    balance(app, 0, 150)


def test_ac_05_missing_category_and_empty_month(category_book):
    app = category_book
    choose(app, "交通")
    month(app, "2025-04")
    assert controls(app).get() == "全部類別"
    assert names(app) == ["晚餐"]
    month(app, "2025-05")
    assert tuple(controls(app).cget("values")) == ("全部類別",)
    assert controls(app).instate(["disabled"])
    assert names(app) == []
    summary(app, 0, 0)
    balance(app, 0, 0)
    month(app, "2025-03")
    assert not controls(app).instate(["disabled"])


def test_ac_06_sort_filtered_records_only(category_book):
    app = category_book
    choose(app, "飲食")
    for sorter in ["sort_expenses_by_amount", "sort_expenses_by_date"]:
        app[sorter]()
        assert names(app) == ["早餐", "午餐"]
        summary(app, 2, 200)
        app[sorter]()
        assert names(app) == ["午餐", "早餐"]
        summary(app, 2, 200)
    balance(app, 1030, 250)


def test_ac_07_additions_update_totals_without_losing_filter(category_book):
    app = category_book
    choose(app, "飲食")
    add_transaction(app, "飲食新增", "20", "飲食")
    add_transaction(app, "娛樂新增", "40", "娛樂")
    assert names(app) == ["午餐", "早餐", "飲食新增"]
    assert controls(app).get() == "飲食"
    assert "娛樂" in tuple(controls(app).cget("values"))
    summary(app, 3, 220)
    balance(app, 1030, 310)
    assert app["conn"].execute("SELECT count(*) FROM expenses").fetchone()[0] == 9


def test_ac_08_delete_last_category_resets_filter(category_book):
    app = category_book
    choose(app, "交通")
    delete_title(app, "捷運")
    assert "交通" not in tuple(controls(app).cget("values"))
    assert controls(app).get() == "全部類別"
    assert names(app) == ["午餐", "早餐"]
    summary(app, 2, 200)
    balance(app, 1030, 200)


def test_ac_09_category_survives_in_other_transaction_type(category_book):
    app = category_book
    choose(app, "飲食")
    delete_title(app, "午餐")
    delete_title(app, "早餐")
    assert controls(app).get() == "飲食"
    assert names(app) == []
    summary(app, 0, 0)
    app["changetoinc"]()
    assert names(app) == ["餐費退款"]
    summary(app, 1, 30)


def test_ac_10_hidden_selection_cannot_delete_old_record(category_book):
    app = category_book
    tree = app["tree"]
    tree.selection_set(tree.get_children()[2])
    choose(app, "飲食")
    assert tree.selection() == ()
    messagebox.showerror.reset_mock()
    app["delete_expense"]()
    messagebox.showerror.assert_called_once()
    assert app["conn"].execute("SELECT count(*) FROM expenses").fetchone()[0] == 7


def test_ac_11_form_and_failed_addition_preserve_state(category_book):
    app = category_book
    enter(app, "entry_category", "旅行")
    choose(app, "飲食")
    app["clear_category_filter"]()
    assert app["entry_category"].get() == "旅行"
    before = app["conn"].execute("SELECT * FROM expenses ORDER BY id").fetchall()
    visible = rows(app)
    messagebox.showerror.reset_mock()
    add_transaction(app, "不合法", "-1", "旅行")
    messagebox.showerror.assert_called_once()
    assert app["conn"].execute("SELECT * FROM expenses ORDER BY id").fetchall() == before
    assert rows(app) == visible
    assert controls(app).get() == "全部類別"
    summary(app, 3, 250)
    balance(app, 1030, 250)


def test_ac_12_normalization_and_reserved_names(category_book):
    app = category_book
    extra = [("修剪", 10, " 飲食 "), ("外送", 11, "飲食外送"),
             ("大寫", 12, "Food"), ("小寫", 13, "food"),
             ("空字串", 7, ""), ("空白", 8, "  "), ("空值", 9, None),
             ("保留全部", 14, "全部類別"), ("保留未分類", 15, "未分類")]
    app["conn"].executemany("INSERT INTO expenses(name,amount,category,type,date) VALUES(?,?,?,'支出','2025/3/6')", extra)
    app["conn"].commit()
    raw = app["conn"].execute("SELECT category FROM expenses ORDER BY id").fetchall()
    app["load_expenses"]()
    expected = ["全部類別"] + [f"類別『{c}』" if c in {"全部類別", "未分類"} else c
                                 for c in sorted(["Food", "food", "交通", "全部類別", "薪資", "未分類", "飲食", "飲食外送"])] + ["未分類"]
    assert list(controls(app).cget("values")) == expected
    for category, wanted, total in [("飲食", ["午餐", "早餐", "修剪"], 210), ("飲食外送", ["外送"], 11),
                                    ("Food", ["大寫"], 12), ("food", ["小寫"], 13),
                                    ("未分類", ["空字串", "空白", "空值"], 24),
                                    ("類別『全部類別』", ["保留全部"], 14), ("類別『未分類』", ["保留未分類"], 15)]:
        choose(app, category)
        assert names(app) == wanted
        summary(app, len(wanted), total)
    assert app["conn"].execute("SELECT category FROM expenses ORDER BY id").fetchall() == raw


def test_ac_13_exact_month_zero_padding_and_invalid_dates(category_book):
    app = category_book
    controls(app)
    extra = [("一月", 10, "2025/1/2"), ("十一月", 99, "2025/11/2"),
             ("一月補零", 20, "2025/01/03"), ("三月補零", 17, "2025/03/06"),
             ("無效日期", 900, "2025/3/99"), ("無效文字", 900, "invalid")]
    app["conn"].executemany("INSERT INTO expenses(name,amount,date,category,type) VALUES(?,?,?,'飲食','支出')", extra)
    app["conn"].commit()
    month(app, "2025-01")
    assert names(app) == ["一月", "一月補零"]
    summary(app, 2, 30)
    balance(app, 0, 30)
    month(app, "2025-03")
    assert names(app) == ["午餐", "早餐", "捷運", "三月補零"]
    summary(app, 4, 267)
    balance(app, 1030, 267)
