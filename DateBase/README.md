# 記帳本測試資料庫

每個 SQLite 檔案提供一組測試用的初始資料。檔名中的 `Task` 數字對應功能編號，同一功能的不同情境以編號或英文後綴區分。

## 如何執行測試

`app.py` 會讀寫啟動時工作目錄中的 `expenses.db`。請在專案根目錄開啟 PowerShell，用以下指令將 Task9 複製到新的暫存目錄，避免覆寫個人帳本或修改原始測試資料。執行環境需有 Python、Tkinter 和 ttkbootstrap。

```powershell
$app = (Resolve-Path .\app.py).Path
$fixture = '.\DateBase\Task9_expenses.db'
$work = New-Item -ItemType Directory -Path (Join-Path $env:TEMP ([guid]::NewGuid().ToString()))
Copy-Item -LiteralPath $fixture -Destination (Join-Path $work.FullName 'expenses.db') -ErrorAction Stop
Push-Location $work.FullName
try {
    python $app
} finally {
    Pop-Location
}
```

開啟後選擇 `2025-03`，按「查看月份」。Task9 的收入應為 500、支出 250、結餘 250。切換「收入」和「支出」只會改變明細，月合計應維持不變。

測試其他情境時，替換 `$fixture` 的檔名並重新執行。每次都會建立新副本。測試 Task10 時，關閉視窗後在同一個 PowerShell 工作階段只重跑從 `Push-Location` 到最後一行的指令，沿用剛才的帳本。

## 測試情境

下表列出初始筆數與預期結果。除 Task6 外，有初始紀錄的檔案都使用 2025 年 3 月。測試新增資料時，請選擇與交易日期相符的月份和收支類型。

| 編號 | 資料庫 | 筆數 | 操作與預期結果 |
| --- | --- | ---: | --- |
| 1 | `Task1_expenses.db` | 0 | 填妥欄位並新增一筆支出，確認明細與合計同步更新。 |
| 2 | `Task2_expenses.db` | 1 | 選取 book 並刪除，確認清單清空、支出歸零。 |
| 3 | `Task3_expenses.db` | 0 | 其他欄位填妥，金額輸入 `abc`，應提示輸入數字且不新增。 |
| 4 | `Task4_expenses.db` | 2 | 按「收入」，只顯示 income，金額 2。 |
| 5 | `Task5_expenses.db` | 2 | 按「支出」，只顯示 outcome，金額 1。 |
| 6-1 | `Task6_1_expenses.db` | 1 | 查看 `2025-05`，應顯示 water，金額 15。切換至 4 月應清空。 |
| 6-2 | `Task6_2_expenses.db` | 1 | 查看 `2024-11`，應顯示 apple，金額 35。切換至同年 1 月應清空。 |
| 7 | `Task7_expenses_none.db` | 0 | 點擊金額欄標題，清單應保持空白且無錯誤。 |
| 7 | `Task7_expenses_normal.db` | 3 | 點擊金額欄標題，依序顯示 30、50、2000，再點一次反向排列。 |
| 7 | `Task7_expenses_same.db` | 4 | 排序後保留全部四筆，兩筆金額 50 的紀錄應相鄰。 |
| 8 | `Task8_expenses_normal.db` | 3 | 點擊日期欄標題，依序顯示 3 月 1、2、3 日，再點一次反向排列。 |
| 8 | `Task8_expenses_same.db` | 4 | 排序後保留全部四筆，兩筆 3 月 1 日的紀錄應相鄰。 |
| 8 | `Task8_expenses_single.db` | 1 | 重複點擊日期欄標題，唯一一筆紀錄應保持不變。 |
| 9 | `Task9_expenses.db` | 3 | 核對收入 500、支出 250、結餘 250。 |
| 10 | `Task10_expenses.db` | 0 | 新增一筆後關閉程式，重新開啟同一帳本，確認紀錄仍在。 |
| 11 | `Task11_expenses.db` | 3 | 核對類型欄，milk、pen 為支出，mom 為收入。 |
| 12 | 可沿用 `Task1_expenses.db` 的新副本 | 0 | 其他欄位填妥，金額輸入 `-1`，應提示不可為負數且不新增。 |

## 已知問題

Task6-2 可用來檢查月份誤判。`load_expenses()` 用日期字串前綴比對月份，因此查詢 1 月時也可能列出 10 至 12 月的交易，影響明細與合計。
