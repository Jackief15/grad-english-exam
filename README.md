# NTU Graduate English Vocabulary — Morphology & Past Exam Database

針對臺灣大學研究所英文科歷屆字彙題（目前收錄 **NTU 111–115 碩士班英文(B) 第 I 大題 67 題、264 個單字**）建置的全離線字源構詞（Prefix / Root / Suffix）與英英例句資料庫，並提供可直接部署至 **GitHub Pages** 的靜態互動網站。

## 專案結構

```text
├── docs/                                # GitHub Pages 靜態網站（免建置工具）
│   ├── index.html
│   ├── styles.css
│   ├── app.js
│   ├── .nojekyll
│   └── data/vocab_data.json             # 由 SQLite 匯出的前端靜態索引
├── src/
│   ├── build_etymology_index.py         # droher/etymology-db CSV → 本地 SQLite 索引
│   ├── build_kaikki_index.py            # Kaikki English JSONL.gz → 本地 SQLite 索引
│   ├── morpheme_glossary.py             # 字首 / 字根 / 字尾規範化與核心字義對照
│   ├── pipeline.py                      # 構詞圖搜尋 + OEWN / Kaikki 整合核心
│   └── build_ntu_site_data.py           # 建置 vocab_ntu.sqlite 並匯出 docs/data/vocab_data.json
├── data/
│   ├── raw/                             # 開源原始離線資料庫（建議加入 .gitignore，不推送至 GitHub）
│   └── processed/
│       ├── past_exams/                  # 臺大 111–115 考古題與 exam_questions.sqlite
│       └── vocab_ntu.sqlite             # 統一 SQLite（單字 + 構詞 + 頻率義項 + 歷屆考題關聯）
└── .agents/skills/exam-vocab-analyzer/  # Track B：LLM 解題與資料庫義項選號 Skill & Prompt 規格
```

## 資料來源（100% 開源離線資料庫）

- **字源與構詞關係**：`droher/etymology-db`（源自 Wiktionary）＋ `MorphyNet` ＋ `Open English WordNet 2026` 衍生關聯
- **依頻率排序的英文定義與形容詞位置（`attributive` / `predicate` / `immediately postnominal`）與 `vt` / `vi`**：`Open English WordNet 2026`（`tagcount DESC, sensenum ASC`）
- **名詞可數性（`n[C]` / `n[U]` / `n[S]` / `n[P]`）與現代例句**：`Kaikki.org` 標準英文版 ＋ 簡易英文版 Wiktionary（CC BY-SA）
- **級別對照**：大考中心 108 課綱高中英文參考詞彙表（Level 1–6 / Beyond 6K）

## 本地預覽與重新建置

```bash
# 1. 重新從本地資料庫建置 vocab_ntu.sqlite 與 docs/data/vocab_data.json
python3 src/build_ntu_site_data.py

# 2. 本地啟動靜態預覽伺服器
python3 -m http.server -d docs 8000
# 接著打開 http://localhost:8000
```

## 部署至 GitHub Pages

1. 建立 `.gitignore` 排除大型原始檔（`data/raw/`、`data/processed/etymology_index.sqlite`、`data/processed/kaikki_english_index.sqlite`），僅推送程式碼、`docs/` 與輕量的 `vocab_ntu.sqlite`。
2. 推送至 GitHub repository。
3. 在 GitHub Repo → **Settings → Pages → Build and deployment**：
   - Source 選擇 **Deploy from a branch**
   - Branch 選擇 **`main`**、資料夾選擇 **`/docs`**，按 Save 即可上線！
