# CEEC Level 5–6 英文單字構詞分類與英英例句試作報告（50 字 POC）

> **全離線執行時間**：`0.49 秒`（零爬蟲、零付費 API）  
> **使用離線資料庫**：`droher/etymology-db`（422 萬筆字源關係 SQLite 索引）＋ `MorphyNet` ＋ `Open English WordNet 2026` ＋ `Kaikki English Wiktionary`（含 `n[C]/n[U]/n[S]/n[P]`、語法標籤與完整例句）＋ `Kaikki Simple English Wiktionary`

## 一、實測覆蓋率與效能總覽

| 測試組別 | 單字數 | 抓出 Prefix | 抓出 Root | 抓出 Suffix | 任一構詞／複合拆解 | 簡明英文解釋 | 例句覆蓋 | 同義詞／衍生詞／句型 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **全部 50 字** | 50 | 33/50 (66%) | 46/50 (92%) | 19/50 (38%) | 48/50 (96%) | 50/50 (100%) | 49/50 (98%) | 50/50 (100%) |
| 家族代表組 (30 字) | 30 | 27/30 (90%) | 30/30 (100%) | 12/30 (40%) | 30/30 (100%) | 30/30 (100%) | 29/30 (96%) | 30/30 (100%) |
| 隨機抽樣組 (20 字) | 20 | 6/20 (30%) | 16/20 (80%) | 7/20 (35%) | 18/20 (90%) | 20/20 (100%) | 20/20 (100%) | 20/20 (100%) |

## 二、依「字根（Root）」自動分群結果

### 1. 多字共享字根家族（2 字以上自動聚類）

| 規範字根 | 古典源頭 | 核心意義 | 自動歸入之 CEEC L5–6 單字 |
| :--- | :--- | :--- | :--- |
| **-cap- / -cep- / -cip- / -ceiv-** | Latin capiō | to take, seize, hold | `conceive` (L5), `perceive` (L5), `anticipate` (L5), `recipient` (L5) |
| **-ced- / -ceed- / -cess-** | Latin cēdō | to go, yield, withdraw | `accessible` (L5), `concede` (L5), `precede` (L6), `recession` (L5) |
| **-mit- / -miss-** | Latin mittō | to send, let go | `submit` (L5), `transmit` (L6), `emission` (L5), `permissible` (L6) |
| **-spect- / -spec- / -spic-** | Latin speciō / specere | to look, see, observe | `perspective` (L5), `prospect` (L5), `respective` (L6), `spectacular` (L5) |
| **-vert- / -vers-** | Latin vertō / vertere | to turn | `adverse` (L5), `controversial` (L5), `divert` (L6), `versatile` (L6) |
| **-rupt-** | Latin rumpō | to break, burst | `abrupt` (L5), `corrupt` (L5), `disrupt` (L5) |
| **-scrib- / -script-** | Latin scrībō | to write | `prescribe` (L5), `subscribe` (L6), `manuscript` (L6) |
| **-duc- / -duct-** | Latin dūcō | to lead, bring | `induce` (L6), `productivity` (L5) |

### 2. 單字獨立字根（1 字）

| 單字 (級別) | 規範字根 / 古典源頭 | 核心意義 | 構詞拆解 |
| :--- | :--- | :--- | :--- |
| `aggression` (L5) | **-grad- / -gress-** (Latin gradior) | to step, walk, go | **ad-** *(prefix)* + **-grad- / -gress-** *(root)* + **-ion / -tion / -sion / -ation** *(suffix)* |
| `alienate` (L6) | **ali- / alien-** (Latin aliēnus (← alius)) | other, foreign, belonging to another | **ali- / alien-** *(root)* + **-ate** *(suffix)* |
| `blond` (L6) | **Medieval Latin: blondus** (Medieval Latin blondus) | — | **Medieval Latin: blondus** *(root)* |
| `browse` (L5) | **Old French: brost** (Old French brost) | — | **Old French: brost** *(root)* |
| `canvas` (L5) | **Ancient Greek: κάνναβις** (Ancient Greek κάνναβις) | — | **Ancient Greek: κάνναβις** *(root)* |
| `clause` (L5) | **-clud- / -clus- / -claus-** (Latin claudō) | to shut, close | **-clud- / -clus- / -claus-** *(root)* |
| `contradict` (L6) | **-dict-** (Latin dīcō) | to say, speak, declare | **contra- / contro-** *(prefix)* + **-dict-** *(root)* |
| `correspondent` (L5) | **-spond- / -spons-** (Latin spondeō) | to pledge, promise, answer | **com- / con-** *(prefix)* + **re-** *(prefix)* + **-spond- / -spons-** *(root)* + **-ent / -ant** *(suffix)* |
| `debris` (L5) | **-bris-** (Old French brisier) | to break, crush | **de-** *(prefix)* + **-bris-** *(root)* |
| `dialect` (L5) | **-lect- / -log-** (Ancient Greek λέγω (légō)) | to speak, choose, gather | **dia-** *(prefix)* + **-lect- / -log-** *(root)* |
| `distract` (L5) | **-tract-** (Latin trahō) | to draw, pull, drag | **dis- / di-** *(prefix)* + **-tract-** *(root)* |
| `homosexual` (L6) | **sex-** (Latin sexus) | sex, division | **homo-** *(prefix)* + **sex-** *(root)* + **-al / -ial / -ual** *(suffix)* |
| `manuscript` (L6) | **manu- / -man-** (Latin manus) | hand | **manu- / -man-** *(root)* + **-scrib- / -script-** *(root)* |
| `marvel` (L6) | **mir- / marv-** (Latin mīror / mīrus) | to wonder at, marvel | **mir- / marv-** *(root)* |
| `ponder` (L6) | **-pend- / -pond-** (Latin pendō / pondus) | to weigh, hang | **-pend- / -pond-** *(root)* |
| `rehearse` (L6) | **Anglo-Norman: reherser** (Anglo-Norman reherser) | — | **Anglo-Norman: reherser** *(root)* |
| `sensation` (L5) | **-sent- / -sens-** (Latin sentiō) | to feel, perceive | **-sent- / -sens-** *(root)* + **-ion / -tion / -sion / -ation** *(suffix)* |
| `sequence` (L5) | **-sequ- / -secut-** (Latin sequor) | to follow | **-sequ- / -secut-** *(root)* + **-ence / -ance** *(suffix)* |
| `subjective` (L6) | **-ject-** (Latin iaciō) | to throw, cast | **sub-** *(prefix)* + **-ject-** *(root)* + **-ive** *(suffix)* |

### 3. 英語複合詞（Compounds）

- **`airway`** (L6): `air` + `way` *(compound)*
- **`nostril`** (L6): `nose` + `thirl` *(compound)*

### 4. 單純詞／非古典詞綴詞（Simplex — 不硬拆，保留真實字源）

- **`bosom`** (L6): Middle English: bosom ← Old English: bōsm ← Proto-West Germanic: *bōsm
- **`swamp`** (L6): Middle English: swam ← Old English: swamm ← Middle English: sompe

---

## 三、依「字首（Prefix）」自動分類索引

| 字首 | 語源 | 核心意義 | 對應單字 |
| :--- | :--- | :--- | :--- |
| **com- / con-** | Latin | with, together, thoroughly (col-, cor-, co-) | `conceive`, `concede`, `corrupt`, `correspondent` |
| **re-** | Latin | back, again | `respective`, `recipient`, `recession`, `correspondent` |
| **ad-** | Latin | to, toward (assimilates to ac-, af-, ag-, al-, ap-, ar-, as-, at-) | `accessible`, `adverse`, `aggression` |
| **dis- / di-** | Latin | apart, away, not (dif-) | `divert`, `disrupt`, `distract` |
| **per-** | Latin | through, thoroughly | `perspective`, `perceive`, `permissible` |
| **sub-** | Latin | under, below, up from under (suc-, suf-, sup-, sus-) | `submit`, `subscribe`, `subjective` |
| **contra- / contro-** | Latin | against, opposite | `controversial`, `contradict` |
| **pre- (prae-)** | Latin | before, earlier | `precede`, `prescribe` |
| **pro-** | Latin | forward, forth, in front of | `prospect`, `productivity` |
| **ab-** | Latin | away, from, off | `abrupt` |
| **ante-** | Latin | before, in front of | `anticipate` |
| **de-** | Latin / French | down, away, off, completely | `debris` |
| **dia-** | Ancient Greek | through, across, between | `dialect` |
| **ex- / e-** | Latin | out, out of, from (ef-) | `emission` |
| **homo-** | Ancient Greek | same, equal | `homosexual` |
| **in- / im-** | Latin | in, into, on (or 'not' as negative prefix) | `induce` |
| **trans-** | Latin | across, through, beyond | `transmit` |

---

## 四、依「字尾（Suffix）」自動分類索引（詞性判斷用）

| 字尾 | 詞性功能 | 核心意義 | 對應單字 |
| :--- | :---: | :--- | :--- |
| **-ion / -tion / -sion / -ation** | `n.` | act, process, result, or state | `recession`, `emission`, `aggression`, `sensation` |
| **-ive** | `adj. / n.` | tending to, having the nature of | `perspective`, `respective`, `subjective`, `productivity` |
| **-able / -ible** | `adj.` | capable of being, worthy of | `accessible`, `permissible` |
| **-al / -ial / -ual** | `adj. / n.` | pertaining to, relating to | `controversial`, `homosexual` |
| **-ate** | `v. / adj.` | to make, cause, or act upon | `anticipate`, `alienate` |
| **-ent / -ant** | `n. / adj.` | one who performs, or having the quality of | `recipient`, `correspondent` |
| **-ar** | `adj.` | of the nature of, pertaining to | `spectacular` |
| **-ence / -ance** | `n.` | state, quality, or action | `sequence` |
| **-ile** | `adj.` | capable of, apt to, relating to | `versatile` |
| **-ity** | `n.` | state, condition, or quality | `productivity` |

---

## 五、50 個單字完整學習卡片（含構詞、簡明英解、用法與例句）

### 1. perspective `/pɚˈspɛktɪv/`  `CEEC L5` · `adj., n.` · *家族組*
- **Morphology**: **per-** *(prefix)* + **-spect- / -spec- / -spic-** *(root)* + **-ive** *(suffix)*
- **Etymology Path**: `Middle English: perspective ← Medieval Latin: perspectiva ← Latin: perspectivus ← Proto-Italic: *spekjō` (PIE `*speḱ-`)
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(noun)* `n[C]/n[U]` `[#1, freq=6]` a way of regarding situations or topics etc.
  - *(noun)* `n[C]/n[U]` `[#2, freq=1]` the appearance of things relative to one another as determined by their distance from the viewer
  - *(Plain English — noun)* A perspective is a way of looking at or thinking about something.
- **Examples**:
  - "The book provides a fresh perspective on the lives of young airmen during the war." *— Simple English Wiktionary*
  - "The British media give a completely different perspective from CNN." *— Simple English Wiktionary*
- **Usage & Links**: **Synonyms**: `linear perspective`, `position`, `view`

### 2. prospect `/ˈpɹɑspɛkt/`  `CEEC L5` · `n., v.` · *家族組*
- **Morphology**: **pro-** *(prefix)* + **-spect- / -spec- / -spic-** *(root)*
- **Etymology Path**: `Latin: prospectus ← Proto-Italic: *spekjō ← Proto-Indo-European: *spéḱyeti` (PIE `*speḱ-`)
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(noun)* `n[C]` `[#1, freq=10]` the possibility of future success
  - *(noun)* `n[C]` `[#2, freq=3]` belief about (or mental picture of) the future
  - *(noun)* `n[C]` `[#3, freq=1]` someone who is considered for something (for an office or prize or honor etc.)
  - *(Plain English — noun)* A prospect is what you think will happen in the future.
- **Examples**:
  - "There's a good prospect of this building being converted into a school." *— Simple English Wiktionary*
  - "Immigrants face the prospect of having to accept unskilled jobs at lower wages." *— Simple English Wiktionary*
- **Usage & Links**: **Patterns**: `Somebody ----s`; `Somebody ----s something` | **Synonyms**: `medical prognosis`, `prognosis`, `aspect`, `panorama`, `scene` | **Word Family**: `prospector`

### 3. respective `/ɹɪˈspɛktɪv/`  `CEEC L6` · `adj.` · *家族組*
- **Morphology**: **re-** *(prefix)* + **-spect- / -spec- / -spic-** *(root)* + **-ive** *(suffix)*
- **Etymology Path**: `Medieval Latin: respectivus ← Latin: respectus` (PIE `*speḱ-`)
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(adjective satellite)* `attributive` `[#1, freq=4]` considered individually
  - *(Plain English — adj)* If something is said to be respective, it is relating to particular persons or things.
- **Examples**:
  - "Adam and Novikovas swapped long-range efforts, neither of which troubled the respective keepers." *— Wiktionary (Kaikki)*
  - "They returned to their respective places of abode." *— Wiktionary (Kaikki)*
- **Usage & Links**: **Synonyms**: `several`, `various`

### 4. spectacular `/spɛkˈtæk.jə.lɚ/`  `CEEC L5` · `adj., n.` · *家族組*
- **Morphology**: **-spect- / -spec- / -spic-** *(root)* + **-ar** *(suffix)*
- **PIE Root**: `*speḱ-`
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(adjective satellite)* `[#1, freq=4]` sensational in appearance or thrilling in effect
  - *(adjective satellite)* `[#2, freq=1]` characteristic of spectacles or drama
  - *(noun)* `n[C]` `[#1, freq=0]` a lavishly produced performance
  - *(Plain English — adj)* When something is spectacular, it is very amazing and fascinating, making people surprised and excited about it.
- **Examples**:
  - "The bridge is spectacular! I have never seen something like it before!" *— Simple English Wiktionary*
  - "a spectacular display of northern lights" *— Open English WordNet*
- **Usage & Links**: **Synonyms**: `outstanding`, `prominent`, `salient`, `striking`, `dramatic` | **Word Family**: `spectacle`

### 5. conceive `/kənˈsiːv/`  `CEEC L5` · `v.` · *家族組*
- **Morphology**: **com- / con-** *(prefix)* + **-cap- / -cep- / -cip- / -ceiv-** *(root)*
- **Etymology Path**: `Middle English: conceyven ← Old French: concevoir ← Latin: concipio ← Proto-Italic: *kapjō` (PIE `*keh₂p-`)
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(verb)* `vt/vi` `[#1, freq=21]` have the idea for
  - *(verb)* `vt` `[#2, freq=10]` judge or regard; look upon; judge
  - *(verb)* `vt/vi` `[#3, freq=2]` become pregnant; undergo conception
  - *(Plain English — verb)* If you can conceive of a certain situation, you can imagine it.
- **Examples**:
  - "Can you conceive what life would have been like in that time?" *— Simple English Wiktionary*
  - "The planners first conceived of the idea of making a large, curved building here in 1998." *— Simple English Wiktionary*
- **Usage & Links**: **Patterns**: `Somebody ----s`; `Somebody ----s something` | **Synonyms**: `believe`, `consider`, `think`, `conceptualise`, `conceptualize` | **Word Family**: `concept`, `conceiver`, `conception`, `conceptive`

### 6. perceive `/pɚˈsiv/`  `CEEC L5` · `v.` · *家族組*
- **Morphology**: **per-** *(prefix)* + **-cap- / -cep- / -cip- / -ceiv-** *(root)*
- **Etymology Path**: `Middle English: perceiven ← Old French: percevoir ← Latin: percipiō ← Proto-Italic: *kapjō` (PIE `*keh₂p-`)
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(verb)* `vt` `[#1, freq=26]` to become aware of through the senses
  - *(verb)* `vt` `[#2, freq=9]` become conscious of
  - *(Plain English — verb)* If you perceive something, you notice it through one of your senses (you see it, touch it, smell it, hear it, or taste it); to be aware of something.
- **Examples**:
  - "He was unable to perceive any difference at all in the room after the changes." *— Simple English Wiktionary*
  - "Education is widely perceived as a powerful way to improve the quality of life." *— Simple English Wiktionary*
- **Usage & Links**: **Patterns**: `Somebody ----s that CLAUSE`; `Somebody ----s something` | **Synonyms**: `comprehend` | **Word Family**: `perceiver`, `percipient`, `perceptive`, `perception`, `perceptible` | **Etymological Cognates**: `capable`, `conceive`, `deceive`, `receive`

### 7. anticipate `/ænˈtɪs.ə.peɪt/`  `CEEC L5` · `v.` · *家族組*
- **Morphology**: **ante-** *(prefix)* + **-cap- / -cep- / -cip- / -ceiv-** *(root)* + **-ate** *(suffix)*
- **Etymology Path**: `Latin: anticipātus ← Proto-Italic: *kapjō ← Proto-Indo-European: *kh₂pyéti` (PIE `*keh₂p-`)
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(verb)* `vt` `[#1, freq=8]` regard something as probable or likely
  - *(verb)* `vt` `[#2, freq=5]` act in advance of; deal with ahead of time
  - *(verb)* `vt` `[#3, freq=4]` realize beforehand
  - *(Plain English — verb)* If you anticipate something, you think or do something about it before it happens.
- **Examples**:
  - "The airport will be expanded to meet anticipated growth in air traffic." *— Simple English Wiktionary*
  - "We do not anticipate any major problems with the new system." *— Simple English Wiktionary*
- **Usage & Links**: **Patterns**: `Somebody ----s something`; `Somebody ----s that CLAUSE` | **Synonyms**: `expect`, `foreknow`, `foresee`, `previse`, `call` | **Word Family**: `anticipator`, `anticipatory`, `anticipative` | **Etymological Cognates**: `capable`

### 8. recipient `/ɹəˈsɪp.i.ənt/`  `CEEC L5` · `adj., n.` · *家族組*
- **Morphology**: **re-** *(prefix)* + **-cap- / -cep- / -cip- / -ceiv-** *(root)* + **-ent / -ant** *(suffix)*
- **Etymology Path**: `Middle French: récipient ← Latin: recipiēns` (PIE `*keh₂p-`)
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(noun)* `n[C]` `[#1, freq=2]` a person who receives something
  - *(noun)* `n[C]` `[#2, freq=0]` the semantic role of the animate entity that is passively involved in the happening denoted by the verb in the clause
  - *(Plain English — noun)* A recipient is someone who receives, such as one who receives money, goods or awards.
- **Examples**:
  - "She was the recipient of a new heart after a long operation." *— Simple English Wiktionary*
  - "The green colored liquid slowly dripped into the recipient." *— Simple English Wiktionary*
- **Usage & Links**: **Synonyms**: `recipient role`, `receiver` | **Word Family**: `receive`

### 9. accessible `/əkˈsɛs.ə.bəl/`  `CEEC L5` · `adj.` · *家族組*
- **Morphology**: **ad-** *(prefix)* + **-ced- / -ceed- / -cess-** *(root)* + **-able / -ible** *(suffix)*
- **Etymology Path**: `Late Latin: accessibilis`
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(adjective)* `[#1, freq=0]` capable of being reached
  - *(adjective satellite)* `[#2, freq=0]` capable of being read with comprehension
  - *(adjective satellite)* `[#3, freq=0]` easily obtained
  - *(Plain English — adj)* If something is accessible, you can use it, look at it, enter it, etc.
- **Examples**:
  - "To make it accessible, we'll need to take off some other pieces that are in the way." *— Simple English Wiktionary*
  - "The building has been changed to make it wheelchair accessible." *— Simple English Wiktionary*
- **Usage & Links**: **Synonyms**: `approachable` | **Antonyms**: `inaccessible` | **Word Family**: `access`, `accessibility`

### 10. concede `/kənˈsiːd/`  `CEEC L5` · `v.` · *家族組*
- **Morphology**: **com- / con-** *(prefix)* + **-ced- / -ceed- / -cess-** *(root)*
- **Etymology Path**: `Old French: conceder ← Latin: concēdō ← Proto-Indo-European: *ked- ← Proto-Italic: *kezdō`
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(verb)* `vt` `[#1, freq=10]` admit (to a wrongdoing)
  - *(verb)* `vt/vi` `[#2, freq=6]` be willing to concede
  - *(verb)* `vt` `[#3, freq=4]` give over; surrender or relinquish to the physical control of another
  - *(Plain English — verb)* If you concede, you admit to something after resisting it.
- **Examples**:
  - "Kendall conceded defeat once she realized she could not win in a battle of wits." *— Simple English Wiktionary*
  - "He conceded the race once it was clear he could not win." *— Simple English Wiktionary*
- **Usage & Links**: **Patterns**: `Somebody ----s that CLAUSE`; `Somebody ----s something` | **Synonyms**: `confess`, `profess`, `grant`, `yield`, `cede` | **Word Family**: `conceding`, `concessive`, `concession`

### 11. precede `/pɹəˈsiːd/`  `CEEC L6` · `v.` · *家族組*
- **Morphology**: **pre- (prae-)** *(prefix)* + **-ced- / -ceed- / -cess-** *(root)*
- **Etymology Path**: `Proto-Italic: *kezdō ← Proto-Indo-European: *ḱyesdʰ- ← Proto-Indo-European: *ḱye ← Proto-Indo-European: *ḱe`
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(verb)* `vt` `[#1, freq=9]` be earlier in time; go back further
  - *(verb)* `vt` `[#2, freq=6]` come before
  - *(verb)* `vt/vi` `[#3, freq=3]` be the predecessor of
  - *(Plain English — verb)* to come before.
- **Examples**:
  - "More change has happened in the last 20 years than in the preceding 100." *— Simple English Wiktionary*
  - "Each of the above exercises should be immediately preceded by taking a deep breath." *— Simple English Wiktionary*
- **Usage & Links**: **Patterns**: `Somebody ----s something`; `Somebody ----s` | **Synonyms**: `introduce`, `preface`, `premise`, `lead`, `come before` | **Antonyms**: `follow`, `succeed` | **Word Family**: `precedent`, `precedency`, `precedence`, `precession`, `predecessor`

### 12. recession `/ɹɪˈsɛʃn̩/`  `CEEC L5` · `n.` · *家族組*
- **Morphology**: **re-** *(prefix)* + **-ced- / -ceed- / -cess-** *(root)* + **-ion / -tion / -sion / -ation** *(suffix)*
- **Etymology Path**: `Latin: recessiō ← Proto-Italic: *kezdō ← Proto-Indo-European: *ḱyesdʰ- ← Proto-Indo-European: *ḱye`
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(noun)* `n[C]/n[U]` `[#1, freq=1]` the state of the economy declines; a widespread decline in the GDP and employment and trade lasting from six months to a year
  - *(noun)* `n[C]/n[U]` `[#2, freq=0]` a small concavity
  - *(noun)* `n[C]/n[U]` `[#3, freq=0]` the withdrawal of the clergy and choir from the chancel to the vestry at the end of a church service
  - *(Plain English — noun)* A recession is a time when there is less economic activity.
- **Examples**:
  - "The government is trying to help those who are hard hit by the recession." *— Simple English Wiktionary*
  - "It's difficult to get any work during this recession." *— Simple English Wiktionary*
- **Usage & Links**: **Synonyms**: `receding`, `ceding back`, `recessional`, `corner`, `niche` | **Word Family**: `recede`, `recessional`

### 13. adverse `/ˈæd.və(ɹ)s/`  `CEEC L5` · `adj.` · *家族組*
- **Morphology**: **ad-** *(prefix)* + **-vert- / -vers-** *(root)*
- **Etymology Path**: `Old French: avers ← Latin: adversus ← Proto-Italic: *adwertō ← Proto-Italic: *wertō` (PIE `*wert-`)
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(adjective satellite)* `[#1, freq=4]` contrary to your interests or welfare
  - *(adjective satellite)* `[#2, freq=0]` in an opposing direction
  - *(Plain English — adj)* If A has an adverse effect on B, A is an unfavorable condition that prevents B from doing something successfully.
- **Examples**:
  - "Northbound expresses have the hardest work to perform, with adverse grades predominating from Willesden to Tring." *— Wiktionary (Kaikki)*
  - "adverse circumstances" *— Open English WordNet*
- **Usage & Links**: **Synonyms**: `contrary`, `inauspicious`, `untoward` | **Word Family**: `adversity` | **Etymological Cognates**: `versus`

### 14. controversial `/ˌkɑn.tɹəˈvɝ.ʃəl/`  `CEEC L5` · `adj.` · *家族組*
- **Morphology**: **contra- / contro-** *(prefix)* + **-vert- / -vers-** *(root)* + **-al / -ial / -ual** *(suffix)*
- **Etymology Path**: `Latin: controversia`
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(adjective)* `[#1, freq=1]` marked by or capable of arousing controversy
- **Examples**:
  - ""La Traviata" was more controversial in its day than "Aida"." *— Simple English Wiktionary*
  - "Brangelina is the most controversial couple in Hollywood." *— Simple English Wiktionary*
- **Usage & Links**: **Antonyms**: `uncontroversial` | **Word Family**: `controversy` | **Etymological Cognates**: `controversy`

### 15. divert `/daɪˈvɝt/`  `CEEC L6` · `v.` · *家族組*
- **Morphology**: **dis- / di-** *(prefix)* + **-vert- / -vers-** *(root)*
- **Etymology Path**: `Middle English: diverten ← Old French: divertir ← Latin: di- ← Proto-Italic: *wertō` (PIE `*wert-`)
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(verb)* `vi` `[#1, freq=2]` turn aside; turn away from
  - *(verb)* `vt` `[#2, freq=2]` send on a course or in a direction different from the planned or intended one
  - *(verb)* `vt` `[#3, freq=1]` occupy in an agreeable, entertaining or pleasant fashion
  - *(Plain English — verb)* If you divert something, you change its path or flow so that it avoids a place it would have gone.
- **Examples**:
  - "Money and resources were diverted from education into the war effort." *— Simple English Wiktionary*
  - "The farmers were diverting water from the river." *— Simple English Wiktionary*
- **Usage & Links**: **Patterns**: `Somebody ----s`; `Something ----s` | **Synonyms**: `deviate`, `hive off`, `amuse`, `disport` | **Word Family**: `diversion`

### 16. versatile `/ˈvɝsətl̩/`  `CEEC L6` · `adj.` · *家族組*
- **Morphology**: **-vert- / -vers-** *(root)* + **-ile** *(suffix)*
- **Etymology Path**: `Proto-Italic: *wertō ← Proto-Indo-European: *wértti` (PIE `*wert-`)
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(adjective satellite)* `[#1, freq=0]` having great diversity or variety
  - *(adjective satellite)* `[#2, freq=0]` changeable or inconstant
  - *(adjective satellite)* `[#3, freq=0]` competent in many areas and able to turn with ease from one thing to another
- **Examples**:
  - "The writer is versatile because he can write romance stories, science fiction stories, and action stories." *— Simple English Wiktionary*
  - "An insect's versatile antennae can move up and down or laterally." *— Open English WordNet*
- **Usage & Links**: **Synonyms**: `various` | **Word Family**: `versatility`

### 17. submit `/səbˈmɪt/`  `CEEC L5` · `v.` · *家族組*
- **Morphology**: **sub-** *(prefix)* + **-mit- / -miss-** *(root)*
- **Etymology Path**: `Middle English: submitten ← Latin: submittere ← Proto-Italic: *meitō ← Proto-Indo-European: *meytH-` (PIE `*mey- (change)`)
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(verb)* `vt` `[#1, freq=12]` refer for judgment or consideration
  - *(verb)* `vt` `[#2, freq=8]` put before
  - *(verb)* `vi` `[#3, freq=6]` yield to the control of another
  - *(Plain English — verb)* If you submit something, usually a piece of writing, you give it to somebody to be checked or accepted.
- **Examples**:
  - "They submitted their final report together with recommendations to the president." *— Simple English Wiktionary*
  - "Students will submit their application with examples of work already done by March 31." *— Simple English Wiktionary*
- **Usage & Links**: **Patterns**: `Somebody ----s somebody PP`; `Somebody ----s PP` | **Synonyms**: `reconcile`, `resign`, `take`, `posit`, `put forward` | **Word Family**: `submitter`, `submission`, `submissive` | **Etymological Cognates**: `upsend`

### 18. transmit `/tɹænsˈmɪt/`  `CEEC L6` · `v.` · *家族組*
- **Morphology**: **trans-** *(prefix)* + **-mit- / -miss-** *(root)*
- **Etymology Path**: `Middle English: transmitten ← Latin: trānsmittō`
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(verb)* `vt` `[#1, freq=4]` transfer to another
  - *(verb)* `vt` `[#2, freq=2]` transmit or serve as the medium for transmission
  - *(verb)* `vt` `[#3, freq=2]` broadcast over the airwaves, as in radio or television
  - *(Plain English — verb)* If you transmit signals or a message, you send it somewhere else electronically.
- **Examples**:
  - "The radio station will transmit radio waves." *— Simple English Wiktionary*
  - "They transmit the information to them" *— Open English WordNet*
- **Usage & Links**: **Patterns**: `Somebody ----s something`; `Somebody ----s something PP` | **Synonyms**: `air`, `beam`, `broadcast`, `send`, `channel` | **Word Family**: `transmitter`, `transmittal`, `transmission`, `transmitting`, `transmissible` | **Etymological Cognates**: `oversend`

### 19. emission `/ɪˈmɪʃən/`  `CEEC L5` · `n.` · *家族組*
- **Morphology**: **ex- / e-** *(prefix)* + **-mit- / -miss-** *(root)* + **-ion / -tion / -sion / -ation** *(suffix)*
- **Etymology Path**: `Middle French: émission ← Latin: ēmissiō ← Proto-Italic: *meitō ← Proto-Indo-European: *meytH-` (PIE `*mey- (change)`)
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(noun)* `n[C]/n[U]` `[#1, freq=6]` the act of emitting; causing to flow forth
  - *(noun)* `n[C]/n[U]` `[#2, freq=0]` a substance that is emitted or released
  - *(noun)* `n[C]/n[U]` `[#3, freq=0]` the release of electrons from parent atoms
  - *(Plain English — noun)* Emissions are the gas, light, sound, etc. that are sent out.
- **Examples**:
  - "The change prevented the emission of 51.8 million tons of carbon dioxide." *— Simple English Wiktionary*
  - "Just over half of the total emissions is due to human activity." *— Simple English Wiktionary*
- **Usage & Links**: **Synonyms**: `emanation`, `discharge`, `expelling` | **Word Family**: `emit`

### 20. permissible `/pɚˈmɪsɪbl̩/`  `CEEC L6` · `adj.` · *家族組*
- **Morphology**: **per-** *(prefix)* + **-mit- / -miss-** *(root)* + **-able / -ible** *(suffix)*
- **Etymology Path**: `Middle English: permyssyble ← Old French: permissible ← Medieval Latin: permissibilis` (PIE `*mey- (change)`)
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(adjective)* `[#1, freq=0]` that may be permitted especially as according to rule
  - *(adjective satellite)* `[#2, freq=0]` that may be accepted or conceded
  - *(Plain English — adj)* If something is permissible, it is permitted to be done.
- **Examples**:
  - "a kind of speculation that was permissible in cosmology but inadmissible in medicine" *— Open English WordNet*
  - "The units will be allowed to run up to 90 m.p.h. between Chelmsford and Colchester, but their maximum speed of 100 m.p.h. is not permissible on the G.E. line." *— Wiktionary (Kaikki)*
- **Usage & Links**: **Synonyms**: `allowable` | **Antonyms**: `impermissible` | **Word Family**: `permit`, `permissibility`

### 21. prescribe `/pɹɪˈskɹaɪb/`  `CEEC L5` · `v.` · *家族組*
- **Morphology**: **pre- (prae-)** *(prefix)* + **-scrib- / -script-** *(root)*
- **Etymology Path**: `Latin: praescribere ← Proto-Italic: *skreiβō ← Proto-Indo-European: *(s)kreybʰ-` (PIE `*(s)kreybʰ-`)
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(verb)* `vt` `[#1, freq=7]` issue commands or orders for
  - *(verb)* `vt` `[#2, freq=0]` recommend as beneficial
  - *(verb)* `vt` `[#3, freq=0]` (medicine) order the use of (a treatment, medicine, etc.), usually by written prescription
  - *(Plain English — verb)* If a doctor prescribes you a medicine or treatment, they tell you what medicine or treatment to use.
- **Examples**:
  - "The doctor will prescribe me some tablets." *— Simple English Wiktionary*
  - "We have to follow what the law prescribes." *— Simple English Wiktionary*
- **Usage & Links**: **Patterns**: `Somebody ----s something` | **Synonyms**: `dictate`, `order` | **Word Family**: `prescriptive`, `prescription`

### 22. subscribe `/səbˈskɹaɪb/`  `CEEC L6` · `v.` · *家族組*
- **Morphology**: **sub-** *(prefix)* + **-scrib- / -script-** *(root)*
- **Etymology Path**: `Middle English: subscriben ← Latin: subscrībō` (PIE `*(s)kreybʰ-`)
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(verb)* `vt` `[#1, freq=2]` offer to buy, as of stocks and shares
  - *(verb)* `vt/vi` `[#2, freq=1]` mark with one's signature; write one's name (on)
  - *(verb)* `vi` `[#3, freq=1]` adopt as a belief
  - *(Plain English — verb)* To sign up to have copies of a publication, such as a newspaper or a magazine, delivered for a period of time.
- **Examples**:
  - "Would you like to subscribe or subscribe a friend to our new magazine, Lexicography Illustrated?" *— Simple English Wiktionary*
  - "I don’t subscribe to that theory." *— Simple English Wiktionary*
- **Usage & Links**: **Patterns**: `Somebody ----s`; `Somebody ----s PP` | **Synonyms**: `sign`, `support`, `subscribe to`, `take`, `pledge` | **Word Family**: `subscriber`, `subscription` | **Etymological Cognates**: `underwrite`

### 23. manuscript `/ˈmænjəˌskɹɪpt/`  `CEEC L6` · `n.` · *家族組*
- **Morphology**: **manu- / -man-** *(root)* + **-scrib- / -script-** *(root)*
- **Etymology Path**: `Medieval Latin: manuscriptum ← Proto-Italic: *manus ← Proto-Indo-European: *méh₂r̥ ← Proto-Indo-European: *meh₂-`
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(noun)* `n[C]` `[#1, freq=2]` the form of a literary work submitted for publication
  - *(noun)* `n[C]` `[#2, freq=0]` handwritten book or document
  - *(Plain English — adj)* A manuscript is something that is written by hand instead of being printed by machines.
- **Examples**: *(No example in OEWN / Simple English — candidate for Standard Wiktionary / Tatoeba supplement)*
- **Usage & Links**: **Synonyms**: `ms`, `holograph`

### 24. abrupt `/əˈbɹʌpt/`  `CEEC L5` · `adj.` · *家族組*
- **Morphology**: **ab-** *(prefix)* + **-rupt-** *(root)*
- **Etymology Path**: `Latin: abruptus ← Proto-Italic: *rumpō ← Proto-Indo-European: *Hrunépti` (PIE `*Hrewp-`)
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(adjective satellite)* `[#1, freq=3]` marked by sudden changes in subject and sharp transitions
  - *(adjective satellite)* `[#2, freq=2]` exceedingly sudden and unexpected
  - *(adjective satellite)* `[#3, freq=0]` dangerously steep
  - *(Plain English — adj)* An abrupt action is one that is sudden, or not expected.
- **Examples**:
  - "We came to a halt because we could not pass the abrupt cliffs." *— Simple English Wiktionary*
  - "There was an abrupt change in the weather, and it started raining before we could get home." *— Simple English Wiktionary*
- **Usage & Links**: **Synonyms**: `disconnected`, `precipitous`, `sharp` | **Word Family**: `abruptness`

### 25. corrupt `/kəˈɹʌpt/`  `CEEC L5` · `adj., v.` · *家族組*
- **Morphology**: **com- / con-** *(prefix)* + **-rupt-** *(root)*
- **Etymology Path**: `Middle English: corrupten ← Latin: corruptus ← Proto-Italic: *rumpō ← Proto-Indo-European: *Hrunépti` (PIE `*Hrewp-`)
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(adjective)* `[#1, freq=3]` lacking in integrity
  - *(verb)* `vt` `[#1, freq=1]` corrupt morally or by intemperance or sensuality
  - *(verb)* `vt` `[#2, freq=0]` make illegal payments to in exchange for favors or influence
  - *(Plain English — adj)* If someone is corrupt, they are weak in morals; it is depraved or perverted.
- **Examples**:
  - "It turned out that the program was corrupt – that's why it wouldn't open." *— Simple English Wiktionary*
  - "The Government here is corrupt, so we'll move to escape them." *— Simple English Wiktionary*
- **Usage & Links**: **Patterns**: `Somebody ----s something`; `Something ----s somebody` | **Synonyms**: `spoil`, `cloud`, `defile`, `sully`, `taint` | **Antonyms**: `incorrupt` | **Word Family**: `corruption`, `corruptive`, `corruptible`, `corruptness`

### 26. disrupt `/dɪsˈɹʌpt/`  `CEEC L5` · `v.` · *家族組*
- **Morphology**: **dis- / di-** *(prefix)* + **-rupt-** *(root)*
- **Etymology Path**: `Latin: disruptus ← Proto-Italic: *rumpō ← Proto-Indo-European: *Hrunépti` (PIE `*Hrewp-`)
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(verb)* `vt/vi` `[#1, freq=5]` make a break in
  - *(verb)* `vt` `[#2, freq=2]` throw into disorder
  - *(verb)* `vt` `[#3, freq=0]` interfere in someone else's activity
  - *(Plain English — verb)* When you disrupt something, you interrupt it, causing it to be paused or even stopped.
- **Examples**:
  - "The strike disrupted the normal livelihood of the people working here." *— Simple English Wiktionary*
  - "The heavy snow disrupted the operations of the airport." *— Simple English Wiktionary*
- **Usage & Links**: **Patterns**: `Somebody ----s somebody`; `Somebody ----s something` | **Synonyms**: `interrupt`, `break up`, `cut off` | **Word Family**: `disruption`, `disruptive`

### 27. induce `/ɪnˈduːs/`  `CEEC L6` · `v.` · *家族組*
- **Morphology**: **in- / im-** *(prefix)* + **-duc- / -duct-** *(root)*
- **Etymology Path**: `Middle English: enducen ← Latin: indūcere ← Proto-Italic: *doukō ← Proto-Indo-European: *déwkti` (PIE `*dewk-`)
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(verb)* `vt` `[#1, freq=11]` cause to arise
  - *(verb)* `vt` `[#2, freq=6]` cause to do; cause to act in a specified manner
  - *(verb)* `vt` `[#3, freq=5]` cause to occur rapidly
  - *(Plain English — verb)* If you induce something, you make it happen.
- **Examples**:
  - "Soft lighting is often used for in restaurants to induce a feeling of relaxation." *— Simple English Wiktionary*
  - "He was given a drug which would normally induce sleep, but it had no effect on him." *— Simple English Wiktionary*
- **Usage & Links**: **Patterns**: `Somebody ----s that CLAUSE`; `Somebody ----s somebody INFINITIVE` | **Synonyms**: `cause`, `get`, `have`, `make`, `stimulate` | **Word Family**: `inducer`, `inducing`, `inducive`, `induction`, `inducement` | **Etymological Cognates**: `abduce`, `adduce`, `conduce`, `deduce`

### 28. contradict `/kɒntɹəˈdɪkt/`  `CEEC L6` · `v.` · *家族組*
- **Morphology**: **contra- / contro-** *(prefix)* + **-dict-** *(root)*
- **Etymology Path**: `Latin: contradictus` (PIE `*deyḱ-`)
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(verb)* `vt` `[#1, freq=5]` be in contradiction with
  - *(verb)* `vt` `[#2, freq=1]` deny the truth of
  - *(verb)* `vt` `[#3, freq=0]` be resistant to
  - *(Plain English — verb)* If you contradict something, you deny the truth of a statement.
- **Examples**:
  - "The prime minister contradicted herself during her speech." *— Wiktionary (Kaikki)*
  - "Everything he says contradicts me." *— Wiktionary (Kaikki)*
- **Usage & Links**: **Patterns**: `Somebody ----s that CLAUSE`; `Somebody ----s something` | **Synonyms**: `negate`, `contravene`, `controvert`, `oppose`, `belie` | **Word Family**: `contradictory`, `contradiction`

### 29. distract `/dɪsˈtɹækt/`  `CEEC L5` · `v.` · *家族組*
- **Morphology**: **dis- / di-** *(prefix)* + **-tract-** *(root)*
- **Etymology Path**: `Latin: distractus ← Proto-Italic: *traɣō ← Proto-Indo-European: *tregʰ-`
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(verb)* `vt` `[#1, freq=3]` draw someone's attention away from something
  - *(verb)* `vt` `[#2, freq=0]` disturb in mind or make uneasy or cause to be worried or alarmed
  - *(Plain English — verb)* If you distract someone, you make them pay attention to something different than what they were paying attention to before.
- **Examples**:
  - "The crowd was distracted by a helicopter hovering over the stadium when the only goal of the game was scored." *— Simple English Wiktionary*
  - "The performance is likely to distract Sue" *— Open English WordNet*
- **Usage & Links**: **Patterns**: `Somebody ----s somebody`; `Something ----s somebody` | **Synonyms**: `deflect`, `cark`, `disorder`, `disquiet`, `perturb` | **Word Family**: `distraction`

### 30. subjective `/səbˈdʒɛktɪv/`  `CEEC L6` · `adj., n.` · *家族組*
- **Morphology**: **sub-** *(prefix)* + **-ject-** *(root)* + **-ive** *(suffix)*
- **PIE Root**: `*(H)yeh₁-`
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(adjective)* `[#1, freq=10]` taking place within the mind and modified by individual bias
  - *(adjective)* `[#2, freq=0]` of a mental act performed entirely within the mind
  - *(Plain English — adj)* Related to subjects, not objects. (A subject is one who perceives or is aware; an object is the thing perceived or the thing that the subject is aware of.)
- **Examples**:
  - "a subjective judgment" *— Open English WordNet*
- **Usage & Links**: **Synonyms**: `immanent` | **Antonyms**: `objective` | **Word Family**: `subjectivity`, `subjectiveness`

### 31. aggression `/əˈɡɹɛʃən/`  `CEEC L5` · `n.` · *隨機組*
- **Morphology**: **ad-** *(prefix)* + **-grad- / -gress-** *(root)* + **-ion / -tion / -sion / -ation** *(suffix)*
- **Etymology Path**: `Middle French: aggression ← Latin: aggressio`
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(noun)* `n[C]/n[U]` `[#1, freq=2]` a disposition to behave aggressively
  - *(noun)* `n[C]/n[U]` `[#2, freq=1]` a feeling of hostility that arouses thoughts of attack
  - *(noun)* `n[C]/n[U]` `[#3, freq=1]` violent action that is hostile and usually unprovoked
  - *(Plain English — noun)* Aggression is a forceful and unprovoked attack, either verbal or physical.
- **Examples**:
  - "When he shouted at her, it was a kind of aggression." *— Simple English Wiktionary*
  - "Control, dispossession, violence, and tyranny are not “defensive”: they are part of an organized, ongoing aggression." *— Wiktionary (Kaikki)*
- **Usage & Links**: **Synonyms**: `hostility`, `aggressiveness` | **Word Family**: `aggress`

### 32. browse `/bɹaʊz/`  `CEEC L5` · `n., v.` · *隨機組*
- **Morphology**: **Old French: brost** *(root)*
- **Etymology Path**: `Middle English: browsen ← Old French: brouster ← Frankish: *brust ← Proto-Germanic: *brustiz`
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(noun)* `n[U]` `[#1, freq=0]` vegetation (such as young shoots, twigs, and leaves) that is suitable for animals to eat
  - *(verb)* `vi` `[#1, freq=0]` shop around; not necessarily buying
  - *(noun)* `n[C]/n[U]` `[#2, freq=0]` reading superficially or at random
  - *(Plain English — verb)* When you browse something, you will quickly look through it in a casual manner without actually knowing what you are looking for.
- **Examples**:
  - "I was browsing the store's catalog when I saw a sofa on sale." *— Simple English Wiktionary*
  - "I went to the library and browsed the physics section." *— Simple English Wiktionary*
- **Usage & Links**: **Patterns**: `Somebody ----s`; `Somebody ----s PP` | **Synonyms**: `browsing`, `graze`, `surf`, `crop`, `pasture` | **Word Family**: `browser` | **Etymological Cognates**: `brut`, `breast`, `brush`

### 33. canvas `/ˈkæn.vəs/`  `CEEC L5` · `n., v.` · *隨機組*
- **Morphology**: **Ancient Greek: κάνναβις** *(root)*
- **Etymology Path**: `Middle English: canevas ← Old Northern French: canevas ← Latin: cannabis ← Ancient Greek: κάνναβις`
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(noun)* `n[C]` `[#1, freq=7]` a heavy, closely woven fabric
  - *(noun)* `n[C]` `[#2, freq=3]` an oil painting on canvas fabric
  - *(noun)* `n[C]` `[#3, freq=1]` the setting for a narrative or fictional or dramatic account
  - *(Plain English — noun)* A canvas is a type of hard, rough cloth used for making sails, tents, and painted on.
- **Examples**:
  - "The life in rural France served as a canvas for Ted F. Adams' Around the Tree." *— Simple English Wiktionary*
  - "A good artist chooses his or her own canvas." *— Simple English Wiktionary*
- **Usage & Links**: **Patterns**: `Somebody ----s something` | **Synonyms**: `canvass`, `canvas tent`, `sail`, `sheet` | **Etymological Cognates**: `cannabis`, `hemp`, `canvass`

### 34. clause `/klɔːz/`  `CEEC L5` · `n.` · *隨機組*
- **Morphology**: **-clud- / -clus- / -claus-** *(root)*
- **Etymology Path**: `Middle English: clause ← Old French: clause ← Medieval Latin: clausa ← Latin: clausus` (PIE `*(s)kleh₂w-`)
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(noun)* `n[C]` `[#1, freq=2]` (grammar) an expression including a subject and predicate functioning as a part of a complex sentence
  - *(noun)* `n[C]` `[#2, freq=1]` a separate section of a legal document (as a statute or contract or will)
  - *(Plain English — noun)* A clause is a section in a contract or other legal document.
- **Examples**:
  - "The author's contract contained a clause giving him creative control over the films." *— Simple English Wiktionary*
  - "The last clause in the sentence is hard to understand without knowing some background." *— Simple English Wiktionary*
- **Usage & Links**: **Synonyms**: `article` | **Word Family**: `clausal` | **Etymological Cognates**: `close`

### 35. correspondent `/ˌkɔɹɪˈspɑndənt/`  `CEEC L5` · `n.` · *隨機組*
- **Morphology**: **com- / con-** *(prefix)* + **re-** *(prefix)* + **-spond- / -spons-** *(root)* + **-ent / -ant** *(suffix)*
- **Etymology Path**: `Medieval Latin: correspondēns` (PIE `*spend-`)
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(noun)* `n[C]` `[#1, freq=3]` someone who communicates by means of letters
  - *(noun)* `n[C]` `[#2, freq=2]` a journalist employed to provide news stories for newspapers or broadcast media
  - *(adjective satellite)* `[#1, freq=0]` similar or equivalent in some respects though otherwise dissimilar
  - *(Plain English — noun)* A correspondent is a journalist who is hired to report for a newspaper or any other broadcasting organization.
- **Examples**:
  - "Both kála and kalánka have widespread correspondents in the western Mediterranean Romance languages." *— Wiktionary (Kaikki)*
- **Usage & Links**: **Synonyms**: `letter writer`, `newswriter`, `analogous` | **Word Family**: `correspond`, `correspondence`

### 36. debris `/dəˈbɹiː/`  `CEEC L5` · `n.` · *隨機組*
- **Morphology**: **de-** *(prefix)* + **-bris-** *(root)*
- **Etymology Path**: `French: débris ← Middle French: debriser ← Old French: debrisier ← Frankish: *bristijan`
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(noun)* `n[U]` `[#1, freq=5]` the remains of something that has been destroyed or broken up
  - *(Plain English — noun)* The bits of something that are left after an object has been destroyed; rubble, wreckage.
- **Examples**:
  - "There was a lot of debris after the building was demolished." *— Simple English Wiktionary*
  - "Look at all the debris in the gutters!." *— Simple English Wiktionary*
- **Usage & Links**: **Synonyms**: `detritus`, `dust`, `junk`, `rubble`

### 37. dialect `/ˈdaɪ.əˌlɛkt/`  `CEEC L5` · `n.` · *隨機組*
- **Morphology**: **dia-** *(prefix)* + **-lect- / -log-** *(root)*
- **Etymology Path**: `Middle French: dialecte ← Latin: dialectos ← Ancient Greek: διάλεκτος ← Latin: dialectus` (PIE `*leǵ-`)
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(noun)* `n[C]` `[#1, freq=6]` the usage or vocabulary that is characteristic of a specific group of people
- **Examples**:
  - "The dialect of the southern United States is quite different from that of the North." *— Simple English Wiktionary*
  - "It has been said that a language is a dialect with an army and navy." *— Open English WordNet*
- **Usage & Links**: **Synonyms**: `accent`, `idiom` | **Word Family**: `dialectal`

### 38. productivity `/ˌpɹoʊdʌkˈtɪvəti/`  `CEEC L5` · `n.` · *隨機組*
- **Morphology**: **pro-** *(prefix)* + **-duc- / -duct-** *(root)* + **-ive** *(suffix)* + **-ity** *(suffix)*
- **PIE Root**: `*dewk-`
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(noun)* `n[U]` `[#1, freq=13]` the quality of being productive or having the power to produce
  - *(noun)* `n[U]` `[#2, freq=0]` (economics) the ratio of the quantity and quality of units produced to the labor per unit of time
  - *(Plain English — noun)* Productivity is the said to be how productive or efficient something or someone is.
- **Examples**:
  - "You can see the computer age everywhere but in the productivity statistics." *— Wiktionary (Kaikki)*
- **Usage & Links**: **Synonyms**: `productiveness` | **Word Family**: `productive`

### 39. sensation `/sɛnˈseɪʃən/`  `CEEC L5` · `n.` · *隨機組*
- **Morphology**: **-sent- / -sens-** *(root)* + **-ion / -tion / -sion / -ation** *(suffix)*
- **Etymology Path**: `Latin: sensus` (PIE `*sent- (feel)`)
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(noun)* `n[C]/n[U]` `[#1, freq=14]` an unelaborated elementary awareness of stimulation
  - *(noun)* `n[C]/n[U]` `[#2, freq=1]` someone who is dazzlingly skilled in any field
  - *(noun)* `n[C]/n[U]` `[#3, freq=1]` a general feeling of excitement and heightened interest
  - *(Plain English — noun)* A sensation is a feeling one experiences.
- **Examples**:
  - "Her debut created a sensation among theatre-goers." *— Simple English Wiktionary*
  - "I have a tingling sensation in my arm." *— Simple English Wiktionary*
- **Usage & Links**: **Synonyms**: `aesthesis`, `esthesis`, `sense datum`, `sense experience`, `sense impression` | **Word Family**: `sense`

### 40. sequence `/ˈsiːkwəns/`  `CEEC L5` · `n., v.` · *隨機組*
- **Morphology**: **-sequ- / -secut-** *(root)* + **-ence / -ance** *(suffix)*
- **Etymology Path**: `Middle English: sequence ← French: sequence ← Late Latin: sequentia ← Latin: sequens` (PIE `*sekʷ-`)
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(noun)* `n[C]/n[U]` `[#1, freq=13]` serial arrangement in which things follow in logical order or a recurrent pattern
  - *(noun)* `n[U]` `[#2, freq=3]` a following of one thing after another in time
  - *(noun)* `n[C]/n[U]` `[#3, freq=3]` film consisting of a succession of related shots that develop a given subject in a movie
  - *(Plain English — noun)* A sequence is a set of things in a specific order.
- **Examples**:
  - "The sequence of feelings is: anger followed by sadness and finally calm." *— Simple English Wiktionary*
  - "Unless the data is sent in the correct sequence, it will not be usable." *— Simple English Wiktionary*
- **Usage & Links**: **Patterns**: `Somebody ----s something` | **Synonyms**: `succession`, `episode`, `chronological sequence`, `chronological succession`, `successiveness` | **Word Family**: `sequencer`, `sequential` | **Etymological Cognates**: `sequent`

### 41. airway `/ˈɛə.weɪ/`  `CEEC L6` · `n.` · *隨機組*
- **Morphology**: `air` + `way` *(compound)*
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(noun)* `n[C]` `[#1, freq=4]` a duct that provides ventilation (as in mines)
  - *(noun)* `n[C]` `[#2, freq=0]` a designated route followed by airplanes in flying from one airport to another
  - *(noun)* `n[C]` `[#3, freq=0]` the passages through which air enters and leaves the body
  - *(Plain English — noun)* The airway in our body refers to the trachea.
- **Examples**:
  - "But British Airways Flight 112 made the trek in under five hours, setting a new record for the fastest subsonic commercial flight across the Atlantic Ocean." *— Wiktionary (Kaikki)*
- **Usage & Links**: **Synonyms**: `airline`, `airline business`, `air duct`, `air passage`, `respiratory tract`

### 42. alienate `/ˈeɪ.li.ə.neɪt/`  `CEEC L6` · `v.` · *隨機組*
- **Morphology**: **ali- / alien-** *(root)* + **-ate** *(suffix)*
- **Etymology Path**: `Middle English: alienat ← Latin: aliēnātus` (PIE `*h₂el- (other)`)
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(verb)* `vt` `[#1, freq=3]` arouse hostility or indifference in where there had formerly been love, affection, or friendliness
  - *(verb)* `vt` `[#2, freq=0]` transfer property or ownership
  - *(verb)* `vt` `[#3, freq=0]` make withdrawn or isolated or emotionally dissociated
  - *(Plain English — verb)* If you alienate somebody, you make them feel unfriendly or unwelcome.
- **Examples**:
  - "These children who just can't be quiet in class, may alienate friends and upset the classroom." *— Simple English Wiktionary*
  - "She alienated her friends when she became fanatically religious." *— Open English WordNet*
- **Usage & Links**: **Patterns**: `Somebody ----s somebody`; `Something ----s somebody` | **Synonyms**: `disaffect`, `estrange`, `alien` | **Word Family**: `alienator`, `alienable` | **Etymological Cognates**: `alien`, `aliene`

### 43. blond `/blɑnd/`  `CEEC L6` · `adj., n.` · *隨機組*
- **Morphology**: **Medieval Latin: blondus** *(root)*
- **Etymology Path**: `Middle French: blond ← Old French: blond ← Frankish: *blund ← Proto-Germanic: *blundaz`
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(adjective)* `[#1, freq=2]` being or having light colored skin and hair and usually blue or grey eyes
  - *(noun)* `n[C]/n[U]` `[#1, freq=0]` a light grayish yellow to near white
  - *(noun)* `n[C]` `[#2, freq=0]` a male person with fair skin and hair
  - *(Plain English — noun)* A blond is a person with blond colored hair.
- **Examples**:
  - "Blonde bombshells have been around since the beginning of time, but lately, stars have really been stepping up their golden-haired game." *— Wiktionary (Kaikki)*
  - "He seemed—somehow—younger than I had ever been, and blonder and more beautiful, and he wore his masculinity as unequivocally as he wore his skin." *— Wiktionary (Kaikki)*
- **Usage & Links**: **Synonyms**: `blonde`, `light-haired` | **Antonyms**: `brunet` | **Word Family**: `blondness` | **Etymological Cognates**: `blend`

### 44. bosom `/ˈbʊz(ə)m/`  `CEEC L6` · `n.` · *隨機組*
- **Morphology**: *(simplex; PIE `*bʰuH-`)*
- **Etymology Path**: `Middle English: bosom ← Old English: bōsm ← Proto-West Germanic: *bōsm ← Proto-Germanic: *bōsmaz` (PIE `*bʰuH-`)
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(noun)* `n[C]` `[#1, freq=1]` the chest considered as the place where secret thoughts are kept
  - *(noun)* `n[C]` `[#2, freq=1]` a person's breast or chest
  - *(noun)* `n[C]` `[#3, freq=1]` cloth that covers the chest or breasts
- **Examples**:
  - "His bosom was bursting with the secret." *— Open English WordNet*
  - "Her story would melt your bosom." *— Open English WordNet*
- **Usage & Links**: **Patterns**: `Somebody ----s`; `Somebody ----s somebody` | **Synonyms**: `embrace`, `boob`, `breast`, `knocker`, `tit` | **Word Family**: `bosomy`

### 45. homosexual `/ˌhɒməʊˈsɛksjuːəl/`  `CEEC L6` · `adj., n.` · *隨機組*
- **Morphology**: **homo-** *(prefix)* + **sex-** *(root)* + **-al / -ial / -ual** *(suffix)*
- **Etymology Path**: `German: Homosexual` (PIE `*sek-`)
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(noun)* `n[C]` `[#1, freq=1]` someone who is sexually attracted to persons of the same sex
  - *(adjective)* `[#1, freq=1]` sexually attracted to members of your own sex
  - *(Plain English — noun)* A homosexual is a male sexually attracted to males or a female attracted to females.
- **Examples**:
  - "One homosexual kid got bullied a lot in our school." *— Simple English Wiktionary*
  - "That homosexual man had sex with the other man." *— Simple English Wiktionary*
- **Usage & Links**: **Synonyms**: `gay`, `homo`, `homophile` | **Antonyms**: `heterosexual`, `bisexual` | **Word Family**: `homosexuality` | **Etymological Cognates**: `bisexual`, `Uranian`

### 46. marvel `/ˈmɑɹvl̩/`  `CEEC L6` · `n., v.` · *隨機組*
- **Morphology**: **mir- / marv-** *(root)*
- **Etymology Path**: `Middle English: merveile ← Old French: merveille ← Vulgar Latin: *miribilia ← Latin: mirabilia` (PIE `*(s)mey-`)
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(verb)* `vt` `[#1, freq=4]` be amazed at
  - *(noun)* `n[C]` `[#1, freq=1]` something that causes feelings of wonder
  - *(verb)* `vt/vi` `[#2, freq=1]` express astonishment or surprise about something
  - *(Plain English — noun)* Something that causes wonder; a miracle.
- **Examples**:
  - "The rain has finally stopped! It's a marvel!" *— Simple English Wiktionary*
  - "The height of the building is a marvel." *— Simple English Wiktionary*
- **Usage & Links**: **Patterns**: `Somebody ----s PP`; `Somebody ----s that CLAUSE` | **Synonyms**: `wonder` | **Word Family**: `marvelous`, `marveller`, `marvellous`

### 47. nostril `/ˈnɒstɹɪl/`  `CEEC L6` · `n.` · *隨機組*
- **Morphology**: `nose` + `thirl` *(compound)*
- **Etymology Path**: `Middle English: nosethirl ← Old English: nosþȳrel` (PIE `*terh₂-`)
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(noun)* `n[C]` `[#1, freq=0]` either one of the two external openings to the nasal cavity in the nose
  - *(Plain English — noun)* A nostril is one of the two holes at the bottom of the nose.
- **Examples**:
  - "When you breathe using your nose, air goes through your nostril." *— Simple English Wiktionary*
- **Usage & Links**: **Synonyms**: `anterior naris` | **Etymological Cognates**: `nosthril`

### 48. ponder `/ˈpɑn.dɚ/`  `CEEC L6` · `v.` · *隨機組*
- **Morphology**: **-pend- / -pond-** *(root)*
- **Etymology Path**: `Middle English: ponderen ← Old French: ponderer ← Latin: ponderare ← Proto-Italic: *pendō` (PIE `*(s)pend-`)
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(verb)* `vi` `[#1, freq=9]` reflect deeply on a subject
  - *(Plain English — verb)* If you ponder, you think about something carefully, especially before making a decision or reaching a conclusion.
- **Examples**:
  - "I lit my pipe and had a ponder about it, but reached no definite conclusion." *— Wiktionary (Kaikki)*
  - "I have spent days pondering the meaning of life." *— Wiktionary (Kaikki)*
- **Usage & Links**: **Patterns**: `Somebody ----s PP` | **Synonyms**: `chew over`, `contemplate`, `excogitate`, `meditate`, `mull` | **Word Family**: `ponderer` | **Etymological Cognates**: `pendent`, `pound`

### 49. rehearse `/ɹɨˈhɝs/`  `CEEC L6` · `v.` · *隨機組*
- **Morphology**: **Anglo-Norman: reherser** *(root)*
- **Etymology Path**: `Middle English: rehersen ← Anglo-Norman: reherser`
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(verb)* `vt/vi` `[#1, freq=5]` engage in a rehearsal (of)
  - *(Plain English — verb)* To repeat something.
- **Examples**:
  - "There's no need to rehearse that, we already know." *— Simple English Wiktionary*
  - "The band rehearsed before the show." *— Simple English Wiktionary*
- **Usage & Links**: **Patterns**: `Somebody ----s`; `Somebody ----s something` | **Synonyms**: `practice`, `practise` | **Word Family**: `rehearsal`

### 50. swamp `/swɑmp/`  `CEEC L6` · `n., v.` · *隨機組*
- **Morphology**: *(simplex / non-affixed)*
- **Etymology Path**: `Middle English: swam ← Old English: swamm ← Middle English: sompe ← Middle Dutch: somp`
- **Definitions** *(ranked by OEWN `tagcount` / `sensenum`)*:
  - *(noun)* `n[C]` `[#1, freq=4]` low land that is seasonally flooded; has more woody plants than a marsh and better drainage than a bog
  - *(verb)* `vt/vi` `[#1, freq=1]` drench or submerge or be drenched or submerged
  - *(verb)* `vt` `[#2, freq=1]` fill quickly beyond capacity; as with a liquid
  - *(Plain English — noun)* A swamp is an area where most of the land is underwater. Land in a swamp is not usually more than a meter (or a few feet) under water.
- **Examples**:
  - "The swamp is home to many animals, including alligators, frogs, and birds." *— Simple English Wiktionary*
  - "U.S. state of Louisiana is famous for its swamps." *— Simple English Wiktionary*
- **Usage & Links**: **Patterns**: `Somebody ----s something`; `Somebody ----s something with something` | **Synonyms**: `swampland`, `deluge`, `flood`, `inundate`, `drench` | **Word Family**: `swampy` | **Etymological Cognates**: `sump`, `swim`
