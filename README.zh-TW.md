[English](README.md) | [繁體中文](README.zh-TW.md)

# token-doctor（Token 醫生）

**看清 Claude Code 的對話量花在哪，先砍哪裡。** token-doctor 讀 Claude Code 本來就寫在 `~/.claude/projects/` 的對話紀錄，依浪費量排出處方：常駐工具說明、技能清單、規矩檔、每輪自動補的提醒、留在脈絡幾百次呼叫的大回傳、重複讀同一檔，以及對話超過脈絡門檻（預設 15 萬 token）的比例。

只用 Python 標準庫、只讀不改、不連網、不呼叫模型；40 個對話約一秒。

## 先用範例試一次

```bash
git clone https://github.com/Venturo-Agent/token-doctor
python3 token-doctor/scripts/token_doctor.py --demo --lang zh
```

範例裡的助理讀了同一本手冊六次。報告會指出 `docs/handbook.md` 多讀了五次。只需 Python，沒有 Claude Code 帳號或對話紀錄也能試。

## 檢查自己的專案

在專案資料夾執行 `python3 /路徑/token-doctor/scripts/token_doctor.py --lang zh`。真實報告會列出檔案路徑，也可能包含提醒片段。回饋範例時，只要分享看到的多讀次數即可。

| 參數 | 意思 |
| --- | --- |
| （不加） | 目前資料夾那個專案，最近 40 個對話 |
| `--all` | `~/.claude/projects` 底下全部專案 |
| `--dir 路徑` | 指定一個紀錄資料夾 |
| `--days 7`／`--last 200` | 時間範圍／對話數 |
| `--threshold 150000` | 要標出的脈絡大小 |
| `--lang zh` | 繁體中文報告（或設 `TOKEN_DOCTOR_LANG=zh`） |
| `--json` | 給程式讀的摘要 |

當 Claude Code 技能用：把整個資料夾複製到 `~/.claude/skills/token-doctor`，再問「我的 token 花在哪」或打 `/token-doctor`。

## 報告內容

1. **處方**：依估計重讀量排序。
2. **開窗固定成本**：系統提示、工具說明（附最大五個）、技能清單、CLAUDE.md、MCP 說明、開窗提醒。
3. **每輪自動補的提醒**：每種提醒補了幾次、之後被重讀多少。
4. **最大的工具回傳**，以及之後留在脈絡幾次呼叫。
5. **重複讀檔**：同一對話裡同一檔讀了幾次。
6. **脈絡與門檻**：對話視窗與子代理（`<對話>/subagents/*.jsonl`）各有多少比例超過門檻。

範例見 [examples/sample-report.md](examples/sample-report.md)（由測試用的合成紀錄產生）。

## 我們自己用出來的心得

以下來自我們的實際紀錄與實測，不是猜的；你的數字會不同，每改一次就再跑一次。

- **一次呼叫只算一次。** Claude Code 會把同一次呼叫寫成好幾行（同一個 message id），照行數算會多算約 1.7 倍。
- **每輪提醒是看不見的成本。** 每句話都補的提醒單次很小，但之後每次呼叫都要重讀；我們最兇的一條一週被重讀幾百萬 token。改成「有變才補」就解決了。
- **限縮工具反而可能變大。** 指定 `--tools` 清單會把原本延後載入的工具說明一次載入，實測開場從 3.3 萬漲到 5.7 萬。
- **對小模型，短禁令比「正面講法」有效。** 我們把樹根規矩改寫成 10 條正面講法做 A/B 測試：小模型遵守率從 97% 掉到 74%；紅線保留短禁令的版本回到 88%；大模型不受影響。要砍就砍說明，不砍禁令。
- **子代理開場很小。** 我們的子代理第一次呼叫只有 1.5～3.7 萬；會超過 15 萬多是工單太長、沒講做到哪停。

## 測試

```bash
python3 -m unittest discover tests
```

## 授權

MIT，任何用途免費，包含商業用途。
