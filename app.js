/* Graduate English Vocabulary — Morphology & Past Exam Explorer */
(function () {
  "use strict";

  const state = {
    data: null,
    examLookup: {},
    morphemeLookup: { prefix: {}, root: {}, suffix: {} },
    activeTab: "words",         // "words" | "root" | "prefix" | "suffix"
    query: "",
    rootMultiOnly: true,        // Default to showing multi-word root families first
    selectedExams: new Set(),   // Empty = all papers; non-empty = selected exam ids (school × year matrix)
    selectedLevels: new Set(),  // Imported reference-list levels (5, 6), picked like a school but without years
    matrixOpen: window.innerWidth > 980, // School × year matrix panel
    levelBuckets: { L14: true, L56: true, NONE: true }, // Independent include/exclude toggles across ALL tabs
    showAllAnswers: false,      // Practice mode (false) vs Study mode (true)
    revealedQids: new Set(),    // Individual questions manually revealed in Practice mode
    selectedWord: null,
    highlightMorphemeKey: null,
  };

  const TRAP_LABELS = {
    same_root_confusable: "同字根易混淆",
    near_synonym: "近義詞辨析",
    collocation_idiom: "搭配詞 / 片語",
    look_alike_spelling: "形近字辨析",
    grammar_pos: "文法 / 詞性",
    context_logic: "語境邏輯",
  };

  const DATA_VERSION = "20270102-7";

  const els = {
    metaScope: document.getElementById("meta-scope"),
    statsStrip: document.getElementById("stats-strip"),
    countRoot: document.getElementById("count-root"),
    countPrefix: document.getElementById("count-prefix"),
    countSuffix: document.getElementById("count-suffix"),
    countWords: document.getElementById("count-words"),
    toolbar: document.querySelector(".toolbar"),
    searchInput: document.getElementById("search-input"),
    subbar: document.getElementById("subbar"),
    examMatrix: document.getElementById("exam-matrix"),
    listContainer: document.getElementById("list-container"),
    detailPane: document.getElementById("detail-pane"),
    detailContent: document.getElementById("detail-content"),
    drawerBackdrop: document.getElementById("drawer-backdrop"),
    closeDrawerBtn: document.getElementById("close-drawer-btn"),
  };

  function syncToolbarHeight() {
    if (!els.toolbar) return;
    const h = Math.ceil(els.toolbar.getBoundingClientRect().height);
    if (h > 0) {
      document.documentElement.style.setProperty("--toolbar-h", `${h}px`);
    }
  }

  function esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function formatSuffixPos(posEffect) {
    if (!posEffect) return "";
    return posEffect
      .split("/")
      .map((p) => {
        const t = p.trim().toLowerCase().replace(/\.$/, "");
        if (t === "n") return "N";
        if (t === "v") return "V";
        if (t === "adj") return "Adj";
        if (t === "adv") return "Adv";
        return p.trim();
      })
      .filter(Boolean)
      .join("/");
  }

  function compactMorphemeGloss(meaning) {
    if (!meaning) return "";
    return meaning
      .replace(/\s*\([^)]*\)/g, "")
      .replace(/^past-participial adjective:\s*/i, "")
      .replace(/^present-participial adjective or\s*/i, "present part. / ")
      .replace(/'not'\s+as negative prefix/i, "not")
      .replace(/;\s*or\s+/g, "; ")
      .trim();
  }

  function highlightBlank(stem) {
    return esc(stem)
      .replace(/_{3,}/g, '<span class="exam-blank">_____</span>')
      .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
      .replace(/&lt;u&gt;(.+?)&lt;\/u&gt;/gi, '<u class="exam-underline">$1</u>');
  }

  const SCHOOL_SHORT_MAP = {
    "國立臺灣大學": "臺大",
    "國立台灣大學": "臺大",
    "國立政治大學": "政大",
    "國立清華大學": "清大",
    "國立陽明交通大學": "陽明交大",
    "國立交通大學": "交大",
    "國立成功大學": "成大",
    "國立中央大學": "中央",
    "國立中山大學": "中山",
    "國立中興大學": "中興",
    "國立中正大學": "中正",
    "國立臺灣師範大學": "臺師大",
  };

  function shortSchoolName(school) {
    if (!school) return "";
    return SCHOOL_SHORT_MAP[school] || school.replace(/^國立/, "").replace(/大學$/, "");
  }

  function formatExamLabel(examId) {
    const ex = state.examLookup[examId];
    if (!ex) return examId;
    const sc = shortSchoolName(ex.school);
    const subj = ex.subject ? ` ${ex.subject}` : "";
    return `${sc} ${ex.year_roc}${subj}`.trim();
  }

  // "英文A" / "英文(B)" -> "A" / "B"; papers of one school are treated as separate rows
  function paperLetter(ex) {
    const m = /([A-Z])[)）]?$/.exec(ex.subject || "");
    return m ? m[1] : "";
  }

  function formatCompactExamTag(examId) {
    const ex = state.examLookup[examId];
    if (!ex) return examId;
    return `${shortSchoolName(ex.school)}${paperLetter(ex)}${ex.year_roc}`;
  }

  function paperRowLabel(ex) {
    const letter = paperLetter(ex);
    return `${shortSchoolName(ex.school)} ${letter ? `英文${letter}` : ex.subject || ""}`.trim();
  }

  async function init() {
    try {
      const resp = await fetch(`./assets/vocab_data.json?v=${DATA_VERSION}`);
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      state.data = await resp.json();
    } catch (err) {
      els.listContainer.innerHTML = `<div class="empty-table">無法載入資料檔 (<code>./assets/vocab_data.json</code>)。若在本地預覽，請啟動靜態伺服器（例如 <code>python3 -m http.server 8000</code>）。<br/><small>${esc(err.message)}</small></div>`;
      return;
    }

    // Build quick exam and morpheme lookups
    for (const ex of state.data.exams) {
      state.examLookup[ex.id] = ex;
    }
    for (const kind of ["prefix", "root", "suffix"]) {
      for (const m of state.data.morphemes[kind]) {
        state.morphemeLookup[kind][m.key] = m;
      }
    }

    renderHeader();
    bindEvents();
    restoreFromHash();

    // Pre-select a rich example word near the top of All Words on desktop
    if (!state.selectedWord && window.innerWidth > 980) {
      const defaultWord = state.data.words["accessible"]
        ? "accessible"
        : state.data.words["noncommittal"]
        ? "noncommittal"
        : Object.keys(state.data.words)[0];
      state.selectedWord = defaultWord;
    }

    renderAll();
  }

  function renderHeader() {
    const meta = state.data.meta;
    els.metaScope.textContent = `${meta.scope} · 註：L1–L6 為《高中英文參考詞彙表》分級`;
    els.countRoot.textContent = meta.root_count;
    els.countPrefix.textContent = meta.prefix_count;
    els.countSuffix.textContent = meta.suffix_count;
    els.countWords.textContent = meta.word_count;

    els.statsStrip.innerHTML = [
      `<span class="stat-pill">試卷 <strong>${meta.exam_count}</strong> 份</span>`,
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

    if (els.toolbar && typeof ResizeObserver !== "undefined") {
      new ResizeObserver(syncToolbarHeight).observe(els.toolbar);
    }
    window.addEventListener("resize", syncToolbarHeight);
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
    // Refresh selected highlight on word pills and All Words rows without losing scroll
    document.querySelectorAll(".word-pill").forEach((p) => {
      p.classList.toggle("selected", p.dataset.word === word);
    });
    document.querySelectorAll("tr[data-row-word]").forEach((tr) => {
      tr.classList.toggle("row-highlight", tr.dataset.rowWord === word);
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

    // School × year matrix toggle
    parts.push(
      `<button class="filter-chip matrix-toggle ${state.matrixOpen || hasSourceFilter() ? "active" : ""}" data-action="toggle-matrix" aria-expanded="${state.matrixOpen}" aria-controls="exam-matrix">學校與年度 <b>${
        [state.selectedExams.size ? `${state.selectedExams.size} 份` : "", ...pickedLevels().map((n) => `L${n}`)].filter(Boolean).join("、") || "全部"
      }</b> ${state.matrixOpen ? "▴" : "▾"}</button>`
    );

    // Independent include/exclude level toggles across ALL tabs (Roots / Prefixes / Suffixes / All Words)
    parts.push(`<span style="margin-left:6px;color:var(--ink-muted)">高中英文參考詞彙表分級（點擊開關）：</span>`);
    const buckets = [
      ["L14", "L1–L4"],
      ["L56", "L5–L6"],
      ["NONE", "未列於表"],
    ];
    for (const [bkey, blbl] of buckets) {
      const on = state.levelBuckets[bkey];
      parts.push(
        `<button class="filter-chip ${on ? "active" : "excluded"}" data-bucket="${bkey}" title="${
          on ? `點擊排除 ${blbl}` : `點擊包含 ${blbl}`
        }">${on ? "✓" : "✕"} ${blbl}</button>`
      );
    }

    // Practice vs Study mode toggle
    if (state.data.meta.analyzed_count > 0) {
      parts.push(
        `<button class="filter-chip ${state.showAllAnswers ? "active" : ""}" data-action="toggle-answers" title="切換考題卡片預設顯示或隱藏 LLM 答案（非官方）">${
          state.showAllAnswers ? "📖 解析模式（預設展開 LLM 答案）" : "✏️ 刷題模式（點擊再看 LLM 答案）"
        }</button>`
      );
    }

    parts.push(`<span class="subbar-hint">點擊單字卡片即可展開歷屆考題</span>`);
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
    els.subbar.querySelectorAll("[data-action='toggle-answers']").forEach((b) =>
      b.addEventListener("click", () => {
        state.showAllAnswers = !state.showAllAnswers;
        renderSubbar();
        renderDetail();
      })
    );
    els.subbar.querySelector("[data-action='toggle-matrix']").addEventListener("click", () => {
      state.matrixOpen = !state.matrixOpen;
      renderSubbar();
      renderExamMatrix();
      const toggleBtn = els.subbar.querySelector("[data-action='toggle-matrix']");
      toggleBtn?.focus({ preventScroll: true });
      // Bring the panel cleanly below the sticky toolbar when opened further down the page
      if (state.matrixOpen) {
        const isSticky = els.toolbar && getComputedStyle(els.toolbar).position === "sticky";
        const topOffset = isSticky ? els.toolbar.getBoundingClientRect().height + 8 : 8;
        const rect = els.examMatrix.getBoundingClientRect();
        if (rect.top < topOffset || rect.top > window.innerHeight - 60) {
          const targetY = Math.max(0, rect.top + window.scrollY - topOffset);
          window.scrollTo({ top: targetY, behavior: "smooth" });
        }
      }
    });
    els.subbar.querySelectorAll("[data-bucket]").forEach((b) =>
      b.addEventListener("click", () => {
        const k = b.dataset.bucket;
        state.levelBuckets[k] = !state.levelBuckets[k];
        renderSubbar();
        renderList();
      })
    );
    syncToolbarHeight();
  }

  function wordMatchesLevel(wObj) {
    const lvl = wObj.ceec_level;
    if (lvl === null || lvl === undefined) return state.levelBuckets.NONE;
    if (lvl >= 1 && lvl <= 4) return state.levelBuckets.L14;
    if (lvl >= 5 && lvl <= 6) return state.levelBuckets.L56;
    return true;
  }

  function pickedLevels() {
    return [...state.selectedLevels].sort();
  }

  function hasSourceFilter() {
    return state.selectedExams.size + state.selectedLevels.size > 0;
  }

  // A word is shown if it comes from any selected paper or any selected reference-list level
  function wordMatchesSource(wObj) {
    return (
      !hasSourceFilter() ||
      state.selectedLevels.has(wObj.ceec_level) ||
      wObj.occurrences.some((o) => state.selectedExams.has(o.exam_id))
    );
  }

  function morphemeMatchesQuery(m, q) {
    if (!m || !q) return false;
    return (
      (m.canonical || "").toLowerCase().includes(q) ||
      (m.origin || "").toLowerCase().includes(q) ||
      (m.meaning || "").toLowerCase().includes(q) ||
      (m.pos_effect || "").toLowerCase().includes(q)
    );
  }

  function wordMatchesMorphemeMeta(wObj, q, kinds = ["prefix", "root", "suffix"]) {
    if (!q) return true;
    return kinds.some((kind) => {
      const field = kind === "prefix" ? "prefixes" : kind === "root" ? "roots" : "suffixes";
      return (wObj[field] || []).some((k) => morphemeMatchesQuery(state.morphemeLookup[kind][k], q));
    });
  }

  // Toggle a cell, a row or a column. Everything selected is the same as no filter.
  function toggleExams(ids) {
    const allOn = ids.every((id) => state.selectedExams.has(id));
    ids.forEach((id) => (allOn ? state.selectedExams.delete(id) : state.selectedExams.add(id)));
    clearIfAllSelected();
  }

  function toggleLevel(level) {
    if (state.selectedLevels.delete(level)) return;
    state.selectedLevels.add(level);
    state.levelBuckets.L56 = true; // Otherwise the list would stay empty
    clearIfAllSelected();
  }

  function clearIfAllSelected() {
    const imported = state.data.meta.imported_levels || [];
    if (state.selectedExams.size < state.data.exams.length) return;
    if (state.selectedLevels.size < imported.length) return;
    state.selectedExams.clear();
    state.selectedLevels.clear();
  }

  function renderExamMatrix() {
    els.examMatrix.hidden = !state.matrixOpen;
    if (!state.matrixOpen) return;

    const years = [...new Set(state.data.exams.map((e) => e.year_roc))].sort((a, b) => b - a);
    const rows = new Map();
    for (const ex of state.data.exams) {
      const label = paperRowLabel(ex);
      if (!rows.has(label)) rows.set(label, []);
      rows.get(label).push(ex);
    }
    // Words per paper under the current level and search conditions
    const searchKinds = state.activeTab === "words" ? ["prefix", "root", "suffix"] : [state.activeTab];
    const wordsByExam = {};
    const wordsByLevel = {};
    const shown = new Set(); // Words of the current selection, or all words when nothing is selected
    for (const wObj of Object.values(state.data.words)) {
      if (!wordMatchesLevel(wObj)) continue;
      if (state.query && !wordMatchesQuery(wObj, state.query) && !wordMatchesMorphemeMeta(wObj, state.query, searchKinds)) continue;
      for (const o of wObj.occurrences) (wordsByExam[o.exam_id] ||= new Set()).add(wObj.word);
      if (wObj.ceec_level) wordsByLevel[wObj.ceec_level] = (wordsByLevel[wObj.ceec_level] || 0) + 1;
      if (wordMatchesSource(wObj)) shown.add(wObj.word);
    }
    const countWords = (exams) => new Set(exams.flatMap((ex) => [...(wordsByExam[ex.id] || [])])).size;
    const isOn = (exams) => exams.length > 0 && exams.every((ex) => state.selectedExams.has(ex.id));
    const ids = (exams) => esc(exams.map((ex) => ex.id).join(" "));

    const head = years
      .map((yr) => {
        const exams = state.data.exams.filter((ex) => ex.year_roc === yr);
        return `<th scope="col"><button class="mx-year ${isOn(exams) ? "on" : ""}" data-exams="${ids(exams)}" aria-pressed="${isOn(exams)}">${yr}</button></th>`;
      })
      .join("");
    const body = [...rows]
      .map(([label, exams]) => {
        const cells = years
          .map((yr) => {
            const cell = exams.filter((ex) => ex.year_roc === yr);
            if (!cell.length) return `<td><span class="mx-none" title="沒有這份考卷">–</span></td>`;
            return `<td><button class="mx-cell ${isOn(cell) ? "on" : ""}" data-exams="${ids(cell)}" aria-pressed="${isOn(cell)}" aria-label="${esc(label)} ${yr} 年，${countWords(cell)} 個單字">${countWords(cell)}</button></td>`;
          })
          .join("");
        return `<tr><th scope="row"><button class="mx-school ${isOn(exams) ? "on" : ""}" data-exams="${ids(exams)}" aria-pressed="${isOn(exams)}" title="${countWords(exams)} 個不重複單字"><span>${esc(label)}</span><span class="mx-total">${countWords(exams)}</span></button></th>${cells}</tr>`;
      })
      .join("");

    const levelRows = (state.data.meta.imported_levels || [])
      .map((level) => {
        const on = state.selectedLevels.has(level);
        const count = wordsByLevel[level] || 0;
        return `<tr class="mx-level-row"><th scope="row"><button class="mx-school ${on ? "on" : ""}" data-level="${level}" aria-pressed="${on}" title="高中英文參考詞彙表第 ${level} 級，${count} 個單字"><span>L${level}</span><span class="mx-total">${count}</span></button></th><td colspan="${years.length}"><span class="mx-level-note">高中英文參考詞彙表第 ${level} 級</span></td></tr>`;
      })
      .join("");

    const picked = [...rows]
      .map(([label, exams]) => {
        const on = exams.filter((ex) => state.selectedExams.has(ex.id));
        if (!on.length) return "";
        return `${label} ${on.length === exams.length ? "全部年度" : on.map((ex) => ex.year_roc).sort((a, b) => b - a).join("、")}`;
      })
      .filter(Boolean)
      .concat(pickedLevels().map((level) => `L${level}`));

    els.examMatrix.innerHTML = `
      <div class="mx-card">
        <div class="mx-head">
          <b>學校 × 年度／詞彙表分級</b>
          <span class="mx-hint">點擊單格、校名、年度或 L5／L6 切換選取；數字為符合目前條件的單字數</span>
          <button class="mx-all" data-action="all-exams" ${hasSourceFilter() ? "" : "disabled"}>顯示全部</button>
        </div>
        <div class="mx-scroll"><table class="mx-table"><thead><tr><th scope="col" aria-label="校系與考科"></th>${head}</tr></thead><tbody>${body}${levelRows}</tbody></table></div>
        <div class="mx-foot">已選：${esc(picked.length ? picked.join("；") : "全部考卷與 L5–L6")}（共 ${shown.size} 個不重複單字）</div>
      </div>`;

    const refresh = (selector) => {
      renderSubbar();
      renderList();
      els.examMatrix.querySelector(selector)?.focus({ preventScroll: true });
    };
    els.examMatrix.querySelectorAll("[data-exams]").forEach((b) =>
      b.addEventListener("click", () => {
        toggleExams(b.dataset.exams.split(" "));
        refresh(`.${b.classList[0]}[data-exams="${CSS.escape(b.dataset.exams)}"]`);
      })
    );
    els.examMatrix.querySelectorAll("[data-level]").forEach((b) =>
      b.addEventListener("click", () => {
        toggleLevel(Number(b.dataset.level));
        refresh(`[data-level="${b.dataset.level}"]`);
      })
    );
    els.examMatrix.querySelector("[data-action='all-exams']").addEventListener("click", () => {
      state.selectedExams.clear();
      state.selectedLevels.clear();
      refresh(".mx-year");
    });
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
    const badges = [];
    if (wObj.is_exam_answer) {
      badges.push(`<span class="pill-badge pill-ans" title="曾為歷屆考題 LLM 答案（非官方）">★</span>`);
    }
    if (examCnt > 1) {
      badges.push(`<span class="pill-badge">×${examCnt}</span>`);
    }
    return `<button class="word-pill ${isSel ? "selected" : ""}" data-word="${esc(w)}">${esc(w)}${badges.join("")}</button>`;
  }

  function renderList() {
    renderExamMatrix();
    if (state.activeTab === "words") {
      renderAllWordsTable();
    } else {
      renderMorphemeTable(state.activeTab);
    }

    // Bind word clicks & morpheme chip jumps
    els.listContainer.querySelectorAll("[data-word]").forEach((btn) => {
      btn.addEventListener("click", () => selectWord(btn.dataset.word, true));
    });
    els.listContainer.querySelectorAll("[data-jump-kind]").forEach((btn) => {
      btn.addEventListener("click", () => jumpToMorpheme(btn.dataset.jumpKind, btn.dataset.jumpKey));
    });
  }

  function renderMorphemeTable(kind) {
    const q = state.query;
    const items = state.data.morphemes[kind];
    const rowsHtml = [];

    for (const m of items) {
      // Filter words inside this morpheme by exam year AND CEEC level toggles
      let matchedWords = m.words.filter((w) => {
        const wObj = state.data.words[w];
        return wordMatchesSource(wObj) && wordMatchesLevel(wObj);
      });
      if (matchedWords.length === 0) continue;

      // Apply multi-word filter for root tab when no search query is active
      if (kind === "root" && state.rootMultiOnly && !q && matchedWords.length < 2) {
        continue;
      }

      // Apply search query: match either the morpheme metadata OR any of its words/questions
      if (q) {
        if (!morphemeMatchesQuery(m, q)) {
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
            <th class="col-words">收錄單字（點擊查看歷屆考題）</th>
          </tr>
        </thead>
        <tbody>${rowsHtml.join("")}</tbody>
      </table>
    `;
  }

  function renderWordMorphChip(kind, key) {
    const m = state.morphemeLookup[kind][key];
    const canonical = m?.canonical || key;
    const posTag = kind === "suffix" ? formatSuffixPos(m?.pos_effect) : "";
    const gloss = compactMorphemeGloss(m?.meaning || "");
    const fullTip = [
      canonical,
      posTag ? `[${posTag}]` : "",
      m?.meaning ? m.meaning : m?.origin || "",
      "（點擊查看同構詞家族）",
    ]
      .filter(Boolean)
      .join(" · ");

    return `
      <button class="morph-chip ${kind}" data-jump-kind="${kind}" data-jump-key="${esc(key)}" title="${esc(fullTip)}">
        <span class="morph-chip-head">
          <span>${esc(canonical)}</span>
          ${posTag ? `<span class="morph-chip-pos">${esc(posTag)}</span>` : ""}
        </span>
        ${gloss ? `<span class="morph-chip-gloss">${esc(gloss)}</span>` : ""}
      </button>`;
  }

  function renderAllWordsTable() {
    const q = state.query;
    const allWords = Object.values(state.data.words)
      .filter((wObj) => {
        if (!wordMatchesSource(wObj)) return false;
        if (!wordMatchesLevel(wObj)) return false;
        if (!wordMatchesQuery(wObj, q) && !wordMatchesMorphemeMeta(wObj, q)) return false;
        return true;
      })
      .sort((a, b) => a.word.localeCompare(b.word));

    if (allWords.length === 0) {
      els.listContainer.innerHTML = `<div class="empty-table">沒有符合篩選條件的單字。</div>`;
      return;
    }

    const rowsHtml = allWords.map((wObj) => {
      const morphTags = [
        ...wObj.prefixes.map((k) => renderWordMorphChip("prefix", k)),
        ...wObj.roots.map((k) => renderWordMorphChip("root", k)),
        ...wObj.suffixes.map((k) => renderWordMorphChip("suffix", k)),
        ...wObj.compounds.map((c) => `<span class="morph-chip neutral"><span class="morph-chip-head">${esc(c)}</span></span>`),
      ];
      const topDef = wObj.senses[0]?.def || "";
      const lvlTag = wObj.ceec_level
        ? `<span class="meta-tag ceec" title="高中英文參考詞彙表第 ${wObj.ceec_level} 級">L${wObj.ceec_level}</span>`
        : "";
      const ansTag = wObj.is_exam_answer
        ? `<span class="pill-badge pill-ans" title="曾為歷屆考題 LLM 答案（非官方）">★</span>`
        : "";
      const examTags = [...new Set(wObj.occurrences.map((o) => formatCompactExamTag(o.exam_id)))].join(" · ");

      return `
        <tr data-row-word="${esc(wObj.word)}" class="${state.selectedWord === wObj.word ? "row-highlight" : ""}">
          <td class="col-word-cell">
            <div class="word-row-head">
              <button class="word-row-btn" data-word="${esc(wObj.word)}">${esc(wObj.word)}</button>
              ${ansTag}
            </div>
            <div class="word-row-meta">${lvlTag}${examTags ? `<span class="morph-origin">${esc(examTags)}</span>` : ""}</div>
          </td>
          <td class="col-morph-cell">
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
            <th class="col-word-cell">單字 / 高中分級</th>
            <th class="col-morph-cell">構詞拆解與詞素字義</th>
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
          <p class="empty-desc">立即檢視其字首／字根／字尾拆解、研究所歷屆考題原句與四個選項、依使用頻率排序的英文定義與現代例句。</p>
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
      ? `<span class="meta-tag ceec">高中英文參考詞彙表 L${wObj.ceec_level}</span>`
      : "";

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
        const posLabel = formatSuffixPos(m.pos_effect);
        formulaParts.push(`<button class="morph-badge suffix clickable" data-jump-kind="suffix" data-jump-key="${esc(k)}" title="點擊查看所有 ${esc(m.canonical)} 字尾單字">${esc(m.canonical)}${posLabel ? `<span class="morph-chip-pos" style="margin-left:5px">${esc(posLabel)}</span>` : ""}</button>`);
        if (m.meaning) formulaNotes.push(`<b>${esc(m.canonical)}</b> (${esc(posLabel || m.pos_effect)}): ${esc(m.meaning)}`);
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

    // 3. Past Exam Questions (Priority Section, with Practice/Reveal toggle + Grounded Analysis!)
    const examCardsHtml = wObj.occurrences
      .map((occ) => {
        const qObj = state.data.questions[occ.qid];
        if (!qObj) return "";
        const qa = qObj.analysis;
        const isRevealed = Boolean(qa && (state.showAllAnswers || state.revealedQids.has(qObj.id)));
        const isLongOpts = isRevealed || qObj.options.some((o) => o.text.length > 22);

        const optHtml = qObj.options
          .map((o) => {
            const isCur = o.label === occ.label;
            const isAns = Boolean(isRevealed && qa && qa.answer === o.label);
            const targetLemma = o.lemmas && o.lemmas.length ? o.lemmas[0] : "";
            const canClick = targetLemma && state.data.words[targetLemma] && !isCur;
            const optNote = isRevealed && qa?.option_notes ? qa.option_notes[o.label] : "";

            return `
              <button
                class="exam-opt ${isCur ? "current" : ""} ${isAns ? "is-answer" : ""}"
                ${canClick ? `data-jump-word="${esc(targetLemma)}" title="點此切換檢視選項單字 ${esc(targetLemma)}"` : ""}
              >
                <div class="exam-opt-wrap">
                  <div class="exam-opt-top">
                    <span class="exam-opt-label">(${esc(o.label)})</span>
                    <span>${esc(o.text)}</span>
                    ${isAns ? '<span class="ans-check">✓ LLM 答案</span>' : ""}
                  </div>
                  ${optNote ? `<span class="exam-opt-note">${esc(optNote)}</span>` : ""}
                </div>
              </button>`;
          })
          .join("");

        const surfaceHint =
          occ.surface.toLowerCase() !== wObj.word
            ? `原題選項：<code>${esc(occ.surface)}</code> (${esc(occ.label)})`
            : `出現於選項 (${esc(occ.label)})`;

        const revealBtnHtml = qa
          ? `<button class="reveal-btn" data-reveal-qid="${esc(qObj.id)}">${isRevealed ? "隱藏解析" : "顯示解析"}</button>`
          : "";

        const reviewReason = !qa?.needs_review
          ? ""
          : qa.confidence !== "high"
          ? "答案把握不足，請以官方解答為準"
          : "字典庫無完全對應的義項";
        const reviewBadgeHtml = reviewReason
          ? `<span class="review-badge" title="${esc(reviewReason)}">⚠ 需複查</span>`
          : "";

        let analysisHtml = "";
        if (isRevealed && qa) {
          const trapLabel = TRAP_LABELS[qa.trap_type] || qa.trap_type || "";
          const relatedHtml =
            qa.related_qids && qa.related_qids.length
              ? `<div><b>同概念類似題：</b>${qa.related_qids
                  .map((rqid) => {
                    const rq = state.data.questions[rqid];
                    const rLem = rq?.analysis?.answer_lemma || "";
                    const lbl = rq ? `${formatCompactExamTag(rq.exam_id)} Q${String(rq.number).padStart(2, "0")}` : rqid;
                    return rLem && state.data.words[rLem]
                      ? `<button class="inline-chip linkable" data-jump-word="${esc(rLem)}">${esc(lbl)} (${esc(rLem)})</button>`
                      : `<span class="inline-chip">${esc(lbl)}</span>`;
                  })
                  .join(" ")}</div>`
              : "";

          analysisHtml = `
            <div class="analysis-box">
              <div class="analysis-badges">
                <span class="ans-badge">LLM 答案 (${esc(qa.answer)}) ${esc(qa.answer_lemma || "")}</span>
                ${qa.pos ? `<span class="gram-pill">${esc(qa.pos)}</span>` : ""}
                ${trapLabel ? `<span class="trap-badge">${esc(trapLabel)}</span>` : ""}
                ${qa.collocation ? `<span class="colloc-badge">${esc(qa.collocation)}</span>` : ""}
              </div>
              ${
                reviewReason
                  ? `<div class="review-box"><b>⚠ 需複查：</b>${esc(reviewReason)}${
                      qa.matched_def && qa.fallback_note ? `。${esc(qa.fallback_note)}` : ""
                    }</div>`
                  : ""
              }
              ${
                qa.matched_def
                  ? `<div class="matched-sense-box"><b>本題命中定義：</b>${esc(qa.matched_def)}</div>`
                  : qa.fallback_note
                  ? `<div class="matched-sense-box"><b>片語／用法說明：</b>${esc(qa.fallback_note)}</div>`
                  : ""
              }
              ${qa.cue ? `<div><b>語境線索：</b>${esc(qa.cue)}</div>` : ""}
              ${relatedHtml}
            </div>`;
        }

        return `
          <div class="exam-card">
            <div class="exam-card-head">
              <span class="exam-id-badge">${esc(formatExamLabel(qObj.exam_id))} · Q${String(qObj.number).padStart(2, "0")}</span>
              <div style="display:flex;align-items:center;gap:8px">
                ${reviewBadgeHtml}
                <span class="exam-surface-note">${surfaceHint}</span>
                ${revealBtnHtml}
              </div>
            </div>
            <p class="exam-stem">${highlightBlank(qObj.stem)}</p>
            <div class="exam-options-grid ${isLongOpts ? "single-col" : ""}">${optHtml}</div>
            ${analysisHtml}
          </div>`;
      })
      .join("");

    // 4. Frequency-ranked Definitions (highlighting tested senses!)
    const sensesHtml = wObj.senses
      .map((s) => {
        const tagHtml = (s.tags || [])
          .map((t) => `<span class="gram-pill">${esc(t)}</span>`)
          .join("");
        const testedHtml = s.tested ? `<span class="tested-badge">★ 歷屆考點</span>` : "";
        const freqHtml =
          s.src === "OEWN"
            ? `<span class="freq-pill">#${s.sensenum ?? "-"} · freq ${s.tagcount ?? 0}</span>`
            : `<span class="freq-pill">${esc(s.src)}</span>`;
        return `
          <li class="sense-item ${s.tested ? "tested-sense" : ""}">
            <div class="sense-meta">
              ${testedHtml}
              <span class="pos-pill">${esc(s.pos)}</span>
              ${tagHtml}
              ${freqHtml}
            </div>
            <div class="sense-def">${esc(s.def)}</div>
          </li>`;
      })
      .join("");

    const sensesSectionHtml = wObj.senses.length
      ? `<ul class="sense-list">${sensesHtml}</ul>`
      : `<div class="formula-note">目前離線字典庫無此拼法之詞條（若為歷屆試卷原文拼字誤差，請參考上方考題解析）。</div>`;
    const examplesHtml = wObj.examples.length
      ? `<ul class="example-list">${wObj.examples
          .map(
            (ex) =>
              `<li class="example-item">“${esc(ex.sentence)}”<span class="example-src">— ${esc(ex.source)}</span></li>`
          )
          .join("")}</ul>`
      : `<div class="formula-note">目前離線例句庫無含此字之現代例句（可優先參考上方歷屆考題原句）。</div>`;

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
        ${
          lvlBadge || gBadges.length
            ? `<div class="word-meta-badges">${lvlBadge}${gBadges.join("")}</div>`
            : ""
        }
        ${formulaHtml}
      </div>

      <div class="detail-section">
        <h3 class="section-heading">
          <span>歷屆考題${wObj.occurrences.length ? "（點擊其他選項可交互比較）" : ""}</span>
          <span class="section-count">${wObj.occurrences.length} 題</span>
        </h3>
        ${examCardsHtml || `<div class="formula-note">收錄的考卷還沒有考過這個字。</div>`}
      </div>

      <div class="detail-section">
        <h3 class="section-heading">
          <span>英文定義 Definitions</span>
          <span class="section-count">依 OEWN tagcount / sensenum 排序</span>
        </h3>
        ${sensesSectionHtml}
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

    // Bind interactive morpheme, reveal, and option jump buttons inside detail pane
    els.detailContent.querySelectorAll("[data-jump-kind]").forEach((btn) => {
      btn.addEventListener("click", () =>
        jumpToMorpheme(btn.dataset.jumpKind, btn.dataset.jumpKey)
      );
    });
    els.detailContent.querySelectorAll("[data-jump-word]").forEach((btn) => {
      btn.addEventListener("click", () => selectWord(btn.dataset.jumpWord, true));
    });
    els.detailContent.querySelectorAll("[data-reveal-qid]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const qid = btn.dataset.revealQid;
        if (state.showAllAnswers) {
          state.showAllAnswers = false;
          state.revealedQids.clear();
          renderSubbar();
        } else if (state.revealedQids.has(qid)) {
          state.revealedQids.delete(qid);
        } else {
          state.revealedQids.add(qid);
        }
        renderDetail();
      });
    });
  }

  init();
})();
