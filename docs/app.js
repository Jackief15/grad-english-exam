/* NTU Graduate English Vocabulary — Morphology & Past Exam Explorer */
(function () {
  "use strict";

  const state = {
    data: null,
    morphemeLookup: { prefix: {}, root: {}, suffix: {} },
    activeTab: "root",          // "root" | "prefix" | "suffix" | "words"
    query: "",
    rootMultiOnly: true,        // Default to showing multi-word root families first
    examFilter: "ALL",          // "ALL" or "NTU_111" .. "NTU_115"
    levelFilter: "ALL",         // "ALL" | "GRAD" | "L56" | "L14"
    selectedWord: null,
    highlightMorphemeKey: null,
  };

  const els = {
    metaScope: document.getElementById("meta-scope"),
    statsStrip: document.getElementById("stats-strip"),
    countRoot: document.getElementById("count-root"),
    countPrefix: document.getElementById("count-prefix"),
    countSuffix: document.getElementById("count-suffix"),
    countWords: document.getElementById("count-words"),
    searchInput: document.getElementById("search-input"),
    subbar: document.getElementById("subbar"),
    listContainer: document.getElementById("list-container"),
    detailPane: document.getElementById("detail-pane"),
    detailContent: document.getElementById("detail-content"),
    drawerBackdrop: document.getElementById("drawer-backdrop"),
    closeDrawerBtn: document.getElementById("close-drawer-btn"),
  };

  function esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function highlightBlank(stem) {
    return esc(stem).replace(/_{3,}/g, '<span class="exam-blank">_____</span>');
  }

  function formatExamLabel(examId) {
    const m = examId.match(/^NTU_(\d+)$/);
    return m ? `臺大 ${m[1]} 英文(B)` : examId;
  }

  async function init() {
    try {
      const resp = await fetch("./data/vocab_data.json");
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      state.data = await resp.json();
    } catch (err) {
      els.listContainer.innerHTML = `<div class="empty-table">無法載入資料檔 (<code>./data/vocab_data.json</code>)。若在本地預覽，請啟動靜態伺服器（例如 <code>python3 -m http.server -d docs 8000</code>）。<br/><small>${esc(err.message)}</small></div>`;
      return;
    }

    // Build quick morpheme lookup
    for (const kind of ["prefix", "root", "suffix"]) {
      for (const m of state.data.morphemes[kind]) {
        state.morphemeLookup[kind][m.key] = m;
      }
    }

    renderHeader();
    bindEvents();
    restoreFromHash();

    // Pre-select a rich example word on desktop so the detail pane is immediately informative
    if (!state.selectedWord && window.innerWidth > 980) {
      const defaultWord = state.data.words["noncommittal"]
        ? "noncommittal"
        : Object.keys(state.data.words)[0];
      state.selectedWord = defaultWord;
    }

    renderAll();
  }

  function renderHeader() {
    const meta = state.data.meta;
    els.metaScope.textContent = `${meta.scope} · 點選任一單字查看臺大歷屆考題與語境`;
    els.countRoot.textContent = meta.root_count;
    els.countPrefix.textContent = meta.prefix_count;
    els.countSuffix.textContent = meta.suffix_count;
    els.countWords.textContent = meta.word_count;

    els.statsStrip.innerHTML = [
      `<span class="stat-pill">試卷 <strong>${meta.exam_count}</strong> 年</span>`,
      `<span class="stat-pill">字彙題 <strong>${meta.question_count}</strong> 題</span>`,
      `<span class="stat-pill">收錄單字 <strong>${meta.word_count}</strong></span>`,
      `<span class="stat-pill">多字字根家族 <strong>${meta.multi_word_root_count}</strong></span>`,
    ].join("");
  }

  function bindEvents() {
    document.querySelectorAll(".tab").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.activeTab = btn.dataset.tab;
        state.highlightMorphemeKey = null;
        updateTabUI();
        renderSubbar();
        renderList();
        syncHash();
      });
    });

    els.searchInput.addEventListener("input", (e) => {
      state.query = e.target.value.trim().toLowerCase();
      renderList();
    });

    els.closeDrawerBtn.addEventListener("click", closeMobileDrawer);
    els.drawerBackdrop.addEventListener("click", closeMobileDrawer);

    window.addEventListener("hashchange", () => {
      restoreFromHash();
      renderAll();
    });
  }

  function updateTabUI() {
    document.querySelectorAll(".tab").forEach((btn) => {
      const isAct = btn.dataset.tab === state.activeTab;
      btn.classList.toggle("active", isAct);
      btn.setAttribute("aria-selected", isAct ? "true" : "false");
    });
  }

  function openMobileDrawer() {
    if (window.innerWidth <= 980) {
      els.detailPane.classList.add("open");
      els.drawerBackdrop.classList.add("open");
    }
  }

  function closeMobileDrawer() {
    els.detailPane.classList.remove("open");
    els.drawerBackdrop.classList.remove("open");
  }

  function selectWord(word, scrollIntoView = false) {
    if (!state.data.words[word]) return;
    state.selectedWord = word;
    renderDetail();
    // Refresh selected highlight on word pills without losing scroll
    document.querySelectorAll(".word-pill").forEach((p) => {
      p.classList.toggle("selected", p.dataset.word === word);
    });
    openMobileDrawer();
    syncHash();
    if (scrollIntoView) {
      els.detailPane.scrollTop = 0;
    }
  }

  function jumpToMorpheme(kind, mkey) {
    state.activeTab = kind;
    state.highlightMorphemeKey = mkey;
    state.query = "";
    els.searchInput.value = "";
    if (kind === "root") {
      const m = state.morphemeLookup.root[mkey];
      if (m && m.count < 2) {
        state.rootMultiOnly = false;
      }
    }
    updateTabUI();
    renderSubbar();
    renderList();
    closeMobileDrawer();
    syncHash();

    const row = document.querySelector(`tr[data-mkey="${CSS.escape(mkey)}"]`);
    if (row) {
      row.scrollIntoView({ behavior: "smooth", block: "center" });
    }
  }

  function syncHash() {
    const params = new URLSearchParams();
    params.set("tab", state.activeTab);
    if (state.selectedWord) params.set("word", state.selectedWord);
    if (state.highlightMorphemeKey) params.set("m", state.highlightMorphemeKey);
    const next = "#" + params.toString();
    if (window.location.hash !== next) {
      history.replaceState(null, "", next);
    }
  }

  function restoreFromHash() {
    const raw = window.location.hash.replace(/^#/, "");
    if (!raw) return;
    const params = new URLSearchParams(raw);
    const tab = params.get("tab");
    if (tab && ["root", "prefix", "suffix", "words"].includes(tab)) {
      state.activeTab = tab;
    }
    const word = params.get("word");
    if (word && state.data.words[word]) {
      state.selectedWord = word;
    }
    const m = params.get("m");
    if (m) {
      state.highlightMorphemeKey = m;
      if (state.activeTab === "root" && state.morphemeLookup.root[m]?.count < 2) {
        state.rootMultiOnly = false;
      }
    }
  }

  function renderAll() {
    updateTabUI();
    renderSubbar();
    renderList();
    renderDetail();
  }

  function renderSubbar() {
    const parts = [];

    if (state.activeTab === "root") {
      parts.push(
        `<button class="filter-chip ${state.rootMultiOnly ? "active" : ""}" data-action="root-multi">多字家族 ≥ 2 (${state.data.meta.multi_word_root_count})</button>`,
        `<button class="filter-chip ${!state.rootMultiOnly ? "active" : ""}" data-action="root-all">全部字根 (${state.data.meta.root_count})</button>`
      );
    }

    // Exam year filter applies to all tabs
    parts.push(`<span style="margin-left:6px;color:var(--ink-muted)">年份：</span>`);
    parts.push(`<button class="filter-chip ${state.examFilter === "ALL" ? "active" : ""}" data-exam="ALL">全部 (111–115)</button>`);
    for (const ex of state.data.exams) {
      parts.push(
        `<button class="filter-chip ${state.examFilter === ex.id ? "active" : ""}" data-exam="${esc(ex.id)}">${ex.year_roc} 年</button>`
      );
    }

    if (state.activeTab === "words") {
      parts.push(`<span style="margin-left:6px;color:var(--ink-muted)">難度：</span>`);
      const lvls = [
        ["ALL", "全部"],
        ["GRAD", "超綱 (Beyond 6K)"],
        ["L56", "大考 L5–6"],
        ["L14", "大考 L1–4"],
      ];
      for (const [val, lbl] of lvls) {
        parts.push(
          `<button class="filter-chip ${state.levelFilter === val ? "active" : ""}" data-level="${val}">${lbl}</button>`
        );
      }
    }

    parts.push(`<span class="subbar-hint">點擊單字卡片即可展開臺大歷屆考題</span>`);
    els.subbar.innerHTML = parts.join("");

    els.subbar.querySelectorAll("[data-action='root-multi']").forEach((b) =>
      b.addEventListener("click", () => {
        state.rootMultiOnly = true;
        renderSubbar();
        renderList();
      })
    );
    els.subbar.querySelectorAll("[data-action='root-all']").forEach((b) =>
      b.addEventListener("click", () => {
        state.rootMultiOnly = false;
        renderSubbar();
        renderList();
      })
    );
    els.subbar.querySelectorAll("[data-exam]").forEach((b) =>
      b.addEventListener("click", () => {
        state.examFilter = b.dataset.exam;
        renderSubbar();
        renderList();
      })
    );
    els.subbar.querySelectorAll("[data-level]").forEach((b) =>
      b.addEventListener("click", () => {
        state.levelFilter = b.dataset.level;
        renderSubbar();
        renderList();
      })
    );
  }

  function wordMatchesExam(wObj) {
    if (state.examFilter === "ALL") return true;
    return wObj.occurrences.some((o) => o.exam_id === state.examFilter);
  }

  function wordMatchesQuery(wObj, q) {
    if (!q) return true;
    if (wObj.word.includes(q)) return true;
    if (wObj.senses.some((s) => s.def.toLowerCase().includes(q))) return true;
    if (
      wObj.occurrences.some((o) => {
        const qObj = state.data.questions[o.qid];
        return (
          o.surface.toLowerCase().includes(q) ||
          (qObj && qObj.stem.toLowerCase().includes(q))
        );
      })
    ) {
      return true;
    }
    return false;
  }

  function renderWordPill(w) {
    const wObj = state.data.words[w];
    const isSel = state.selectedWord === w;
    const examCnt = wObj.occurrences.length;
    const badge =
      examCnt > 1
        ? `<span class="pill-badge">×${examCnt}</span>`
        : wObj.ceec_level === null
        ? `<span class="pill-badge pill-grad">6K+</span>`
        : "";
    return `<button class="word-pill ${isSel ? "selected" : ""}" data-word="${esc(w)}">${esc(w)}${badge}</button>`;
  }

  function renderList() {
    if (state.activeTab === "words") {
      renderAllWordsTable();
    } else {
      renderMorphemeTable(state.activeTab);
    }

    // Bind word clicks
    els.listContainer.querySelectorAll("[data-word]").forEach((btn) => {
      btn.addEventListener("click", () => selectWord(btn.dataset.word, true));
    });
  }

  function renderMorphemeTable(kind) {
    const q = state.query;
    const items = state.data.morphemes[kind];
    const rowsHtml = [];

    for (const m of items) {
      // Filter words inside this morpheme by exam year
      let matchedWords = m.words.filter((w) => wordMatchesExam(state.data.words[w]));
      if (matchedWords.length === 0) continue;

      // Apply multi-word filter for root tab when no search query is active
      if (kind === "root" && state.rootMultiOnly && !q && matchedWords.length < 2) {
        continue;
      }

      // Apply search query: match either the morpheme metadata OR any of its words/questions
      if (q) {
        const morphMatch =
          m.canonical.toLowerCase().includes(q) ||
          (m.origin || "").toLowerCase().includes(q) ||
          (m.meaning || "").toLowerCase().includes(q) ||
          (m.pos_effect || "").toLowerCase().includes(q);
        if (!morphMatch) {
          matchedWords = matchedWords.filter((w) => wordMatchesQuery(state.data.words[w], q));
          if (matchedWords.length === 0) continue;
        }
      }

      const subMeta = kind === "suffix" ? `詞性：${m.pos_effect || "—"}` : m.origin || "";
      const isHi = state.highlightMorphemeKey === m.key;

      rowsHtml.push(`
        <tr data-mkey="${esc(m.key)}" class="${isHi ? "row-highlight" : ""}">
          <td class="col-morpheme">
            <span class="morph-badge ${kind}">${esc(m.canonical)}</span>
            ${subMeta ? `<span class="morph-origin">${esc(subMeta)}</span>` : ""}
          </td>
          <td class="col-meaning">
            <span class="morph-meaning">${esc(m.meaning || "—")}</span>
          </td>
          <td class="col-words">
            <div class="word-pills">${matchedWords.map(renderWordPill).join("")}</div>
          </td>
        </tr>
      `);
    }

    if (rowsHtml.length === 0) {
      els.listContainer.innerHTML = `<div class="empty-table">找不到符合條件的構詞項目。試著切換「全部字根」或清除搜尋關鍵字。</div>`;
      return;
    }

    const headLabel =
      kind === "root" ? "字根 Root" : kind === "prefix" ? "字首 Prefix" : "字尾 Suffix";

    els.listContainer.innerHTML = `
      <table class="morpheme-table">
        <thead>
          <tr>
            <th class="col-morpheme">${headLabel}</th>
            <th class="col-meaning">核心字義</th>
            <th class="col-words">收錄單字（點擊查看臺大歷屆考題）</th>
          </tr>
        </thead>
        <tbody>${rowsHtml.join("")}</tbody>
      </table>
    `;
  }

  function renderAllWordsTable() {
    const q = state.query;
    const allWords = Object.values(state.data.words)
      .filter((wObj) => {
        if (!wordMatchesExam(wObj)) return false;
        if (state.levelFilter === "GRAD" && wObj.ceec_level !== null) return false;
        if (state.levelFilter === "L56" && ![5, 6].includes(wObj.ceec_level)) return false;
        if (state.levelFilter === "L14" && ![1, 2, 3, 4].includes(wObj.ceec_level)) return false;
        if (!wordMatchesQuery(wObj, q)) {
          // Also match morpheme names
          const mHit = [
            ...wObj.prefixes.map((k) => state.morphemeLookup.prefix[k]?.canonical || ""),
            ...wObj.roots.map((k) => state.morphemeLookup.root[k]?.canonical || ""),
            ...wObj.suffixes.map((k) => state.morphemeLookup.suffix[k]?.canonical || ""),
          ].some((c) => c.toLowerCase().includes(q));
          if (!mHit) return false;
        }
        return true;
      })
      .sort((a, b) => a.word.localeCompare(b.word));

    if (allWords.length === 0) {
      els.listContainer.innerHTML = `<div class="empty-table">沒有符合篩選條件的單字。</div>`;
      return;
    }

    const rowsHtml = allWords.map((wObj) => {
      const morphTags = [
        ...wObj.prefixes.map((k) => `<span class="mini-tag prefix">${esc(state.morphemeLookup.prefix[k]?.canonical || k)}</span>`),
        ...wObj.roots.map((k) => `<span class="mini-tag root">${esc(state.morphemeLookup.root[k]?.canonical || k)}</span>`),
        ...wObj.suffixes.map((k) => `<span class="mini-tag suffix">${esc(state.morphemeLookup.suffix[k]?.canonical || k)}</span>`),
        ...wObj.compounds.map((c) => `<span class="mini-tag neutral">${esc(c)}</span>`),
      ];
      const topDef = wObj.senses[0]?.def || "";
      const lvlTag = wObj.ceec_level
        ? `<span class="meta-tag ceec">L${wObj.ceec_level}</span>`
        : `<span class="meta-tag grad">Beyond 6K</span>`;
      const examTags = [...new Set(wObj.occurrences.map((o) => o.exam_id.replace("NTU_", "")))].join(", ");

      return `
        <tr class="${state.selectedWord === wObj.word ? "row-highlight" : ""}">
          <td style="white-space:nowrap">
            <button class="word-row-btn" data-word="${esc(wObj.word)}">${esc(wObj.word)}</button>
            <div style="margin-top:3px">${lvlTag} <span class="morph-origin" style="display:inline;margin-left:4px">${esc(examTags)}年</span></div>
          </td>
          <td>
            <div class="mini-morphs">${morphTags.length ? morphTags.join("") : '<span class="mini-tag neutral">simplex</span>'}</div>
          </td>
          <td class="col-meaning">${esc(topDef.slice(0, 90))}${topDef.length > 90 ? "…" : ""}</td>
        </tr>
      `;
    });

    els.listContainer.innerHTML = `
      <table class="morpheme-table words-table">
        <thead>
          <tr>
            <th>單字 / 難度</th>
            <th>構詞拆解</th>
            <th class="col-meaning">高頻核心定義</th>
          </tr>
        </thead>
        <tbody>${rowsHtml.join("")}</tbody>
      </table>
    `;
  }

  function renderDetail() {
    const w = state.selectedWord;
    if (!w || !state.data.words[w]) {
      els.detailContent.innerHTML = `
        <div class="empty-detail">
          <p class="empty-title">點選左側任一單字</p>
          <p class="empty-desc">立即檢視其字首／字根／字尾拆解、臺大歷屆考題原句與四個選項、依使用頻率排序的英文定義與現代例句。</p>
        </div>`;
      return;
    }

    const wObj = state.data.words[w];

    // 1. Grammar profile tags (only show POS entries matching the word's displayed senses)
    const sensePosSet = new Set(
      (wObj.senses || []).map((s) =>
        s.pos.includes("adj") ? "adj" : s.pos.toLowerCase()
      )
    );
    const gBadges = [];
    for (const [pos, tags] of Object.entries(wObj.grammar_profile || {})) {
      const normPos = pos.includes("adj") ? "adj" : pos.toLowerCase();
      if (tags && tags.length && (sensePosSet.size === 0 || sensePosSet.has(normPos))) {
        gBadges.push(`<span class="meta-tag">${esc(pos)}: ${esc(tags.join(", "))}</span>`);
      }
    }
    const lvlBadge = wObj.ceec_level
      ? `<span class="meta-tag ceec">CEEC Level ${wObj.ceec_level}</span>`
      : `<span class="meta-tag grad">Beyond CEEC 6K (研究所進階)</span>`;

    // 2. Interactive Morphology Formula
    const formulaParts = [];
    const formulaNotes = [];
    for (const k of wObj.prefixes) {
      const m = state.morphemeLookup.prefix[k];
      if (m) {
        formulaParts.push(`<button class="morph-badge prefix clickable" data-jump-kind="prefix" data-jump-key="${esc(k)}" title="點擊查看所有 ${esc(m.canonical)} 字首單字">${esc(m.canonical)}</button>`);
        if (m.meaning) formulaNotes.push(`<b>${esc(m.canonical)}</b>: ${esc(m.meaning)}`);
      }
    }
    for (const k of wObj.roots) {
      const m = state.morphemeLookup.root[k];
      if (m) {
        formulaParts.push(`<button class="morph-badge root clickable" data-jump-kind="root" data-jump-key="${esc(k)}" title="點擊查看所有 ${esc(m.canonical)} 同字根家族">${esc(m.canonical)}</button>`);
        if (m.meaning) formulaNotes.push(`<b>${esc(m.canonical)}</b>: ${esc(m.meaning)}`);
      }
    }
    for (const k of wObj.suffixes) {
      const m = state.morphemeLookup.suffix[k];
      if (m) {
        formulaParts.push(`<button class="morph-badge suffix clickable" data-jump-kind="suffix" data-jump-key="${esc(k)}" title="點擊查看所有 ${esc(m.canonical)} 字尾單字">${esc(m.canonical)}</button>`);
        if (m.meaning) formulaNotes.push(`<b>${esc(m.canonical)}</b> (${esc(m.pos_effect)}): ${esc(m.meaning)}`);
      }
    }
    if (wObj.compounds.length) {
      for (const c of wObj.compounds) {
        formulaParts.push(`<span class="meta-tag">${esc(c)}</span>`);
      }
    }

    const formulaHtml = formulaParts.length
      ? `
        <div class="formula-box">
          <div class="formula-label">構詞拆解（點擊詞素可跳轉同家族）</div>
          <div class="formula-row">${formulaParts.join('<span class="formula-plus">+</span>')}</div>
          ${formulaNotes.length ? `<div class="formula-note">${formulaNotes.join(" · ")}</div>` : ""}
        </div>`
      : `
        <div class="formula-box">
          <div class="formula-label">構詞類型</div>
          <div class="formula-note">單純詞（Simplex / 非詞綴構詞）${wObj.pie_roots.length ? ` · PIE <code>${esc(wObj.pie_roots[0])}</code>` : ""}</div>
        </div>`;

    // 3. Past Exam Questions (Priority Section!)
    const examCardsHtml = wObj.occurrences
      .map((occ) => {
        const qObj = state.data.questions[occ.qid];
        if (!qObj) return "";
        const isLongOpts = qObj.options.some((o) => o.text.length > 22);
        const optHtml = qObj.options
          .map((o) => {
            const isCur = o.label === occ.label;
            const targetLemma = o.lemmas && o.lemmas.length ? o.lemmas[0] : "";
            const canClick = targetLemma && state.data.words[targetLemma] && !isCur;
            return `
              <button
                class="exam-opt ${isCur ? "current" : ""}"
                ${canClick ? `data-jump-word="${esc(targetLemma)}" title="點此切換檢視選項單字 ${esc(targetLemma)}"` : ""}
              >
                <span class="exam-opt-label">(${esc(o.label)})</span>
                <span>${esc(o.text)}</span>
              </button>`;
          })
          .join("");

        const surfaceHint =
          occ.surface.toLowerCase() !== wObj.word
            ? `原題選項：<code>${esc(occ.surface)}</code> (${esc(occ.label)})`
            : `出現於選項 (${esc(occ.label)})`;

        return `
          <div class="exam-card">
            <div class="exam-card-head">
              <span class="exam-id-badge">${esc(formatExamLabel(qObj.exam_id))} · Q${String(qObj.number).padStart(2, "0")}</span>
              <span class="exam-surface-note">${surfaceHint}</span>
            </div>
            <p class="exam-stem">${highlightBlank(qObj.stem)}</p>
            <div class="exam-options-grid ${isLongOpts ? "single-col" : ""}">${optHtml}</div>
          </div>`;
      })
      .join("");

    // 4. Frequency-ranked Definitions
    const sensesHtml = wObj.senses
      .map((s) => {
        const tagHtml = (s.tags || [])
          .map((t) => `<span class="gram-pill">${esc(t)}</span>`)
          .join("");
        const freqHtml =
          s.src === "OEWN"
            ? `<span class="freq-pill">#${s.sensenum ?? "-"} · freq ${s.tagcount ?? 0}</span>`
            : `<span class="freq-pill">${esc(s.src)}</span>`;
        return `
          <li class="sense-item">
            <div class="sense-meta">
              <span class="pos-pill">${esc(s.pos)}</span>
              ${tagHtml}
              ${freqHtml}
            </div>
            <div class="sense-def">${esc(s.def)}</div>
          </li>`;
      })
      .join("");

    // 5. Examples
    const examplesHtml = wObj.examples.length
      ? `<ul class="example-list">${wObj.examples
          .map(
            (ex) =>
              `<li class="example-item">“${esc(ex.sentence)}”<span class="example-src">— ${esc(ex.source)}</span></li>`
          )
          .join("")}</ul>`
      : `<div class="formula-note">目前離線例句庫無含此字之現代例句（可優先參考上方臺大歷屆考題原句）。</div>`;

    // 6. Usage, Synonyms, Derivatives, Etymology Lineage
    const usageRows = [];
    if (wObj.vframes.length) {
      usageRows.push(
        `<div><b>Verb Patterns:</b> <span class="inline-chips">${wObj.vframes
          .map((v) => `<span class="inline-chip">${esc(v)}</span>`)
          .join("")}</span></div>`
      );
    }
    if (wObj.synonyms.length) {
      usageRows.push(
        `<div><b>Synonyms:</b> <span class="inline-chips">${wObj.synonyms
          .map((s) =>
            state.data.words[s]
              ? `<button class="inline-chip linkable" data-jump-word="${esc(s)}">${esc(s)}</button>`
              : `<span class="inline-chip">${esc(s)}</span>`
          )
          .join("")}</span></div>`
      );
    }
    if (wObj.antonyms.length) {
      usageRows.push(
        `<div><b>Antonyms:</b> <span class="inline-chips">${wObj.antonyms
          .map((a) =>
            state.data.words[a]
              ? `<button class="inline-chip linkable" data-jump-word="${esc(a)}">${esc(a)}</button>`
              : `<span class="inline-chip">${esc(a)}</span>`
          )
          .join("")}</span></div>`
      );
    }
    if (wObj.derivatives.length) {
      usageRows.push(
        `<div><b>Word Family:</b> <span class="inline-chips">${wObj.derivatives
          .map((d) =>
            state.data.words[d]
              ? `<button class="inline-chip linkable" data-jump-word="${esc(d)}">${esc(d)}</button>`
              : `<span class="inline-chip">${esc(d)}</span>`
          )
          .join("")}</span></div>`
      );
    }

    const lineageHtml =
      wObj.lineage.length || wObj.pie_roots.length
        ? `<div class="lineage-text">${esc(wObj.lineage.join(" ← "))}${
            wObj.pie_roots.length ? (wObj.lineage.length ? " · " : "") + `PIE ${esc(wObj.pie_roots[0])}` : ""
          }</div>`
        : "";

    els.detailContent.innerHTML = `
      <div class="word-header">
        <div class="word-title-row">
          <h2 class="word-head">${esc(wObj.word)}</h2>
          ${wObj.ipa ? `<span class="word-ipa">/${esc(wObj.ipa)}/</span>` : ""}
        </div>
        <div class="word-meta-badges">
          ${lvlBadge}
          ${gBadges.join("")}
        </div>
        ${formulaHtml}
      </div>

      <div class="detail-section">
        <h3 class="section-heading">
          <span>臺大歷屆考題（點擊其他選項可交互比較）</span>
          <span class="section-count">${wObj.occurrences.length} 題</span>
        </h3>
        ${examCardsHtml}
      </div>

      <div class="detail-section">
        <h3 class="section-heading">
          <span>英文定義 Definitions</span>
          <span class="section-count">依 OEWN tagcount / sensenum 排序</span>
        </h3>
        <ul class="sense-list">${sensesHtml}</ul>
      </div>

      <div class="detail-section">
        <h3 class="section-heading"><span>現代例句 Examples</span></h3>
        ${examplesHtml}
      </div>

      ${
        usageRows.length
          ? `<div class="detail-section"><h3 class="section-heading"><span>用法與詞彙網絡 Usage & Links</span></h3><div class="usage-block">${usageRows.join("")}</div></div>`
          : ""
      }

      ${
        lineageHtml
          ? `<div class="detail-section"><h3 class="section-heading"><span>字源路徑 Etymology Lineage</span></h3>${lineageHtml}</div>`
          : ""
      }
    `;

    // Bind interactive morpheme & option jump buttons inside detail pane
    els.detailContent.querySelectorAll("[data-jump-kind]").forEach((btn) => {
      btn.addEventListener("click", () =>
        jumpToMorpheme(btn.dataset.jumpKind, btn.dataset.jumpKey)
      );
    });
    els.detailContent.querySelectorAll("[data-jump-word]").forEach((btn) => {
      btn.addEventListener("click", () => selectWord(btn.dataset.jumpWord, true));
    });
  }

  init();
})();
