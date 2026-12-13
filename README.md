# Accounting-Book

Accounting-Book 是一款繁體中文桌面記帳本。使用者可以記錄收入與支出、按月份查看明細，並依金額或日期排序。程式以 Python、Tkinter 和 ttkbootstrap 建立介面，帳本儲存在本機 SQLite 資料庫。

## 快速開始

以下以 Windows PowerShell 為例，使用 Python 3.10 和支援 Tkinter 的桌面環境。請在包含 `app.py` 的專案根目錄執行以下指令。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install ttkbootstrap==1.10.1
.\.venv\Scripts\python.exe app.py
```

之後只需在同一目錄執行最後一行。SQLite 由 Python 的 `sqlite3` 模組提供，無需另外啟動資料庫服務。

## 記錄與查詢收支

1. 輸入項目名稱、金額和類別。金額不可為負數，最多兩位小數。
2. 在「類型」選擇「收入」或「支出」，選好交易日期後按「新增記帳」。
3. 選擇交易所在的月份，按「查看月份」，再按「收入」或「支出」查看對應明細。程式啟動時預設顯示當月支出。
4. 點擊「金額」或「日期」欄標題切換升冪與降冪。下方會顯示該月總收入、總支出及結餘。
5. 若要刪除紀錄，選取該列後按「刪除選擇」。有重複紀錄時，請先閱讀下方的刪除風險。

例如，同月新增薪資收入 30,000 元和午餐支出 120 元，結餘應為 29,880 元。切換到「支出」時，明細只會列出午餐，月合計仍包含薪資。

## 帳本位置與備份

程式會在**啟動時的工作目錄**開啟 `expenses.db`。第一次啟動時會自動建立檔案及 `expenses` 資料表。若從不同目錄啟動，可能會看到另一份空白帳本。

備份時請先關閉程式，再將 `expenses.db` 複製到其他位置。帳本包含個人收支明細，請避免將它提交到公開儲存庫。

## 專案結構與測試

| 路徑 | 用途 |
| --- | --- |
| [app.py](app.py) | 程式入口，包含桌面介面、資料庫操作、篩選與排序邏輯 |
| [DateBase/](DateBase/) | 手動測試用的 SQLite 初始資料，程式不會自動載入 |
| [DateBase/README.md](DateBase/README.md) | 各項測試的操作步驟、初始筆數與預期結果 |

若依上方步驟建立了虛擬環境，請先在專案根目錄執行 `$python = (Resolve-Path .\.venv\Scripts\python.exe).Path`，再依照[測試說明](DateBase/README.md)建立暫存帳本，將範例中的 `python $app` 改為 `& $python $app`。這樣切換到暫存目錄後仍會使用同一套 Python 環境。

## 自動化回歸測試

[pytest 測試](tests/test_regression.py)涵蓋 Task1～Task12 的新增、刪除、輸入驗證、收支切換、月份篩選、雙向排序、月合計及資料庫重新開啟。測試直接呼叫介面函式，使用隱藏的 Tk 視窗和暫存 SQLite 副本，需有圖形環境。重新開啟測試只重建資料庫連線，未模擬整個程式重啟。

完成快速開始後，在專案根目錄執行以下指令。

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-test.txt
.\.venv\Scripts\python.exe -m pytest tests -q -rxX --junitxml=results.xml
```

[GitHub Actions](.github/workflows/regression.yml) 在 push、pull request 或手動觸發時於 Windows 執行測試，並上傳名為 `regression-results` 的 JUnit XML 報告。

目前有兩項嚴格的預期失敗（`xfail`），分別是 1 月誤列 11 月資料，以及刪除一筆時兩筆相同紀錄都消失。這兩種結果不會阻擋 CI，其他錯誤仍會使 CI 失敗。修正後若出現 `XPASS(strict)`，請移除對應的標記與 `KnownRegression` 分支，保留正確結果的斷言。要直接檢查已知失敗，可在 pytest 指令加上 `--runxfail`。

## 已知問題

- **重複紀錄可能一起刪除。** 程式使用名稱、金額、類別、類型和日期比對紀錄。若多筆資料的五個欄位都相同，選取其中一筆刪除會一併移除其他相符紀錄。
- **月份篩選可能影響合計。** 程式以日期字串開頭比對月份，查詢 1 月時可能納入同年 10 至 12 月的交易。月份有補零的日期也可能漏列。
- **日期格式受系統地區設定影響。** 日期選擇器使用系統預設格式，排序程式則依 `年/月/日` 解析。兩者格式不一致時，可能無法正確篩選或排序。
