# 研究所英文｜字源構詞與歷屆考題資料庫（Graduate English Vocabulary）

針對臺灣各大學研究所英文科歷屆字彙題建置的全離線字源構詞（Prefix / Root / Suffix）與英英例句資料庫，直接部署於 **GitHub Pages**：

- **線上互動網站**：https://jackief15.github.io/grad-english-exam/

新增任何學校或年份的試卷至 `exam_questions.sqlite` 後，只需重跑一次建置腳本即可自動納入字庫與前端篩選器。完整步驟見下方「新增考卷」。

## 專案結構

```text
├── index.html                           # GitHub Pages 靜態網站入口（根目錄直接部署）
├── styles.css
├── app.js
├── .nojekyll
├── assets/vocab_data.json               # 由 SQLite 匯出的前端靜態索引
├── src/
│   ├── build_exam_import.py             # 考卷 Markdown → exam_questions.sqlite / .json
│   ├── build_etymology_index.py         # droher/etymology-db CSV → 本地 SQLite 索引
│   ├── build_kaikki_index.py            # Kaikki English JSONL.gz → 本地 SQLite 索引
│   ├── morpheme_glossary.py             # 字首 / 字根 / 字尾規範化與核心字義對照
│   ├── pipeline.py                      # 構詞圖搜尋 + OEWN / Kaikki 整合核心
│   ├── word_part_corrections.json       # 複查後的字首／字根／字尾更正，建置時套用
│   └── build_site_data.py               # 建置 vocab_master.sqlite 並匯出 assets/vocab_data.json
├── data/
│   ├── raw/                             # 開源原始離線資料庫（由 .gitignore 排除，不推送至 GitHub）
│   └── processed/
│       ├── past_exams/                  # 各校歷屆考古題與 exam_questions.sqlite
│       ├── verb_questions.json          # 考動詞的題目：選項在單字庫裡改用原形動詞
│       └── vocab_master.sqlite          # 統一 SQLite（單字 + 構詞 + 頻率義項 + 歷屆考題關聯）
└── .agents/skills/                      # 可重複執行的 Skill 與 Prompt（.claude/skills 是指向這裡的連結）
    ├── exam-pipeline/                   # 總流程：轉錄 → 匯入 → 解題 → 重建 → 驗證 → 發布
    ├── exam-transcriber/                # 掃描 PDF → Markdown，並以 OCR 交叉比對
    └── exam-vocab-analyzer/             # Track B：LLM 解題與資料庫義項選號
```

## 新增考卷

把 PDF 放進 `past exams/`，再對 Claude Code（或其他支援 Skill 的工具）說：

| 想做的事 | 範例 prompt |
|---|---|
| 全部做完 | 用 exam-pipeline 處理 `past exams/NCCU_115.pdf`，做到第 8 步，先不要推送。 |
| 只轉錄 | 用 exam-transcriber 轉錄 `NCCU_114.pdf` 的英文 A，只轉錄和檢查。 |
| 只解題 | 用 exam-vocab-analyzer 解 `NCCU_A_115` 的字彙題。 |
| 補官方解答 | 這是官方解答，填進 `answers.csv`，列出和推導答案不同的題目。 |

解題結果都是推導答案，不是官方解答。轉錄的 OCR 比對需要 macOS 與 Ghostscript。

## 資料來源（100% 開源離線資料庫）

- **字源與構詞關係**：`droher/etymology-db`（源自 Wiktionary）＋ `MorphyNet` ＋ `Open English WordNet 2026` 衍生關聯
- **依頻率排序的英文定義、動詞 `vt`/`vi` 與形容詞位置（`attributive` / `predicate` / `immediately postnominal`）**：`Open English WordNet 2026`（`tagcount DESC, sensenum ASC`）
- **名詞可數性（`n[C]` / `n[U]` / `n[S]` / `n[P]`）與現代例句**：`Kaikki.org` 標準英文版 ＋ 簡易英文版 Wiktionary（CC BY-SA）
- **級別對照**：大考中心 108 課綱《高中英文參考詞彙表》（L1–L6 分級）。L5、L6 的 2,038 個字全部收錄，不論考卷是否考過；級別由 `src/build_site_data.py` 的 `IMPORTED_LEVELS` 決定

## 本地預覽與重新建置

```bash
# 1. 重新從本地資料庫建置 vocab_master.sqlite 與 assets/vocab_data.json
python3 src/build_site_data.py

# 2. 本地啟動靜態預覽伺服器
python3 -m http.server 8000
# 接著打開 http://localhost:8000
```

## 部署至 GitHub Pages

在 GitHub Repo → **Settings → Pages → Build and deployment**：
- Source 選擇 **Deploy from a branch**
- Branch 選擇 **`main`**、資料夾選擇 **`/ (root)`**，按 Save 即可直接上線。
