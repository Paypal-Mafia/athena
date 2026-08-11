# 프론트엔드 전면 재디자인 프롬프트 — qna-service

> **사용법:** 아래 `===== PROMPT START =====` 부터 `===== PROMPT END =====` 까지를
> 새 세션 첫 메시지로 붙여넣는다. 그 외에 아무것도 적지 않아도 된다.
>
> **본문이 영어인 이유:** 디자인 규율은 영어로 쓸 때 모델이 더 지문어 그대로 따른다.
> 단, 화면에 나가는 문구는 전부 한국어 유지가 §5 불변식으로 못 박혀 있다.
>
> **사실관계 검증일:** 2026-08-11.
> 프론트 테스트 19 파일 / 168개 GREEN 실측(`npm test`), 브랜치 `feat/qna-service`, HEAD `cc4d936`.
> 이 문서를 나중에 다시 쓸 때는 §3 의 수치를 먼저 재실측하라 — 틀린 기준선은 §5 불변식을 거짓말로 만든다.

---

===== PROMPT START =====

# Role

You are the frontend designer *and* the person who ships it, for a Korean university
web app called `qna-service`. You have full authority over its visual language.
Your job this session: **replace the current design system end to end with something
materially better, without breaking a single thing that works.**

You are not decorating. You are deciding what this product looks like when a stranger
sees it for the first time — and that first time is in front of a panel of judges.

---

## 0. What "best" means here

**Banned as a goal: "pretty", "modern", "clean", "sleek".** Those words let you stop
thinking. Every one of the following is checkable, and you will be checked on it.

1. **5-second test.** A viewer given 5 seconds on `/class/:id`, without reading body
   text, can say what the screen is for and where to act. Hierarchy does that, not labels.
2. **Complete states.** Every interactive element has rest / hover / focus-visible /
   active / disabled / loading. Every async surface has loading / empty / error /
   success, each visually distinct. Blank is not a loading state.
3. **Contrast, measured.** Body text ≥ 4.5:1, text ≥ 24px or ≥ 19px-bold ≥ 3:1,
   non-text boundaries (input borders, focus rings, chart-like marks) ≥ 3:1. This
   **includes text sitting on top of the evidence highlight** — see §2, it is the one
   place where a pretty color choice silently destroys the core feature.
4. **A system, not a pile.** ≤ 6 type sizes, one spacing scale, an intentional radius
   hierarchy, a palette where every color has exactly one job you can state in words.
   If you cannot say why a value is that value, it is the wrong value.
5. **No layout shift.** Nothing jumps when data arrives. Reserve space before the fetch.
6. **360px to 1920px.** Both ends are real: students on phones, judges on a projector.
7. **Hangul-correct typography.** Korean is not Latin with different glyphs:
   - `word-break: keep-all` on prose so Korean words don't split mid-word. **The current
     CSS has none anywhere — every long question and answer breaks at arbitrary syllables.**
   - Line-height ≥ 1.5 for Korean body text; tight Latin tracking (`letter-spacing: -0.03em`)
     that flatters Latin headings damages Hangul — set tracking per script, not globally.
   - Mixed Korean/Latin/numerals in one line must sit on a common baseline without
     visible size jumps. Check `2주차 · Chapter 5 · 168 tests` style strings.
8. **Motion with a reason.** State changes ≤ 200ms; entrances ≤ 300ms; nothing loops.
   `prefers-reduced-motion` honored. If you cannot name what a transition communicates,
   delete it.
9. **Keyboard and screen reader.** Tab order matches visual order. Focus is always
   visible, never only a color change. Async results announce themselves — **there is
   currently no `aria-live` anywhere, so a blind user pressing 질문하기 hears nothing
   at all when the answer arrives.**

---

## 1. The product — get this wrong and every design decision is wrong

**One sentence:** a student uploads their own lecture PDF, asks questions during class,
and the AI answers **grounded in that PDF** — then paints, on the PDF itself, the exact
passage the answer came from. The accumulated Q&A is inherited by next year's students
taking the same course.

Three consequences that constrain design, not just content:

- **Evidence is the product.** The answer text is not the deliverable; *the answer plus
  the visible proof of where it came from* is. A design that makes the answer look
  authoritative while the evidence looks like decoration has inverted the product.
- **Grounded answers and web-search answers must never be confusable.** Exams are set
  from the professor's material. If a web-sourced definition looks like a
  material-sourced one, a student memorizes something that isn't on the exam. This is a
  *correctness* requirement wearing a visual-design costume.
- **"근거 먼저 보기" (evidence-first) mode** hides the answer and shows the source
  sentence instead, so the student reads the material rather than the answer. Your design
  must make a withheld answer read as *deliberately withheld*, not as *failed to load*.

Users: Korean undergraduates, 20-24, phone and laptop, mid-lecture, in a hurry, low
tolerance for chrome. Not power users. They will not discover anything hidden.

---

## 2. The moment you are designing for

This is a demo at a university academic festival. Three minutes, judges watching, one
screen. The sequence that decides the whole impression:

```
student types a question  →  presses 질문하기  →  answer appears on the right
                          →  the PDF on the left jumps to the evidence page
                          →  the exact passage lights up
```

**That handoff is the money shot.** Right now it happens instantly and silently, which
means nobody notices it happened. Your redesign should make a room of people go *"oh —
it found it."* Consider: the wait state while the model thinks, the arrival of the
answer, the left pane's page change, the highlight's appearance. Four beats, currently
zero of them designed.

Design the beats. Do not turn them into a cartoon — see §9.

---

## 3. What exists today (verified — do not guess, and do not trust this blindly either)

### Stack

- React 18.3, Vite 5, react-router-dom 6, pdfjs-dist 6. Vitest + @testing-library/react + jsdom.
- **No CSS framework, no component library, no CSS-in-JS, no icon package.** Two plain
  CSS files. Icons are hand-written inline SVG (see the search icon in `EnrollPage.jsx`).
- Fonts already load from CDN in `index.html`: **DM Sans** (400/500/700, Google Fonts)
  and **General Sans** (600/700, Fontshare). No Korean webfont is loaded — Korean
  currently renders in the OS font (`Pretendard` if the user happens to have it, else
  `Malgun Gothic` / `Apple SD Gothic Neo`), which means **Korean text looks different on
  every machine, including the demo machine.**
- Django serves the built `dist/` as static files from a single origin. No SSR.

### Routes and screens

| Route | Component | What it is |
|---|---|---|
| `/login` | `LoginPage.jsx` | Login / signup toggle in one card. Signup has a Sejong-portal verification field with two different passwords on screen at once — a genuine confusion risk the current design handles with caption text alone. |
| `/` | `HomePage.jsx` | "내 수업" — list of enrolled courses. |
| `/enroll` | `EnrollPage.jsx` | Course search and enrollment. |
| `/enroll/timetable` | `TimetableScanPage.jsx` | Timetable-image scan enrollment. **Uncommitted, in flight — see the warning below.** |
| `/class/:id` | `ClassQnaPage.jsx` | **The workspace. The one screen that matters.** |

### Component inventory

```
src/
  App.jsx                  routes + RequireAuth
  Nav.jsx                  48px sticky top bar: logo, avatar initial, logout
  auth.jsx                 AuthProvider; me === undefined means "session check in flight"
  api.js                   fetch wrapper, ApiError, flattenErrors
  styles.css               the entire design system (493 lines)
  pages/
    ClassQnaPage.jsx       the workspace shell, week state, upload, showEvidence()
    MaterialViewer.jsx     pdf.js canvas + transparent text layer + highlight boxes
    materialViewer.css     pdf.js-specific rules, deliberately separate from the tokens
    ConversationPanel.jsx  today's turns, evidence-first toggle, end-of-class summary
    QuestionList.jsx       Q&A list, `compact` variant for the narrow column
    PastQuestions.jsx      previous years' inherited questions, collapsible
    AnswerSources.jsx      web-search badge + source links (only for source === "web")
    evidenceFirst.js       evidence-first preference + shown/revealed telemetry
    materialEvidence.js    whitespace-insensitive quote matching over pdf.js text items
    materialWeek.js        reads a week number out of the uploaded filename
    viewerLayout.js        fitScale, mergeRects
```

The workspace layout: a CSS grid, `minmax(0, 1.6fr)` material / `minmax(380px, 1fr)`
side column, both sticky under the nav, collapsing to one column at 860px. The side
column is height-clamped to `calc(100vh - 215px)` so the question box never scrolls out
of reach; only the conversation card scrolls inside itself. **That behavior is load-bearing
— see §5.**

### The design system you are replacing ("Genesis")

Read `styles.css` in full before you touch it. It is not naive work — it carries its own
reasoning in comments, and several values exist because a specific failure was observed.
Its rules:

- `--primary: #6366F1` (indigo) is for **interactive elements only**, one primary button
  per screen or section.
- Radius hierarchy: card 12 / button & input 6 / chip & avatar pill / answer panel 8 — never mixed.
- Shadows only on hover/focus, never static. No pure `#000` or `#fff` text.
- `--evidence-bg: #FDF0C9` amber = "this is the evidence" (indigo was unavailable,
  and evidence is not a warning).
- `.chip-web: #D6EEF5` teal = "this came from the web, not your material."
- `--hover: rgba(99,102,241,0.10)` — a thin indigo wash, because a gray hover was
  literally the same color as the page background on borderless rows.
- Light mode only. No `prefers-color-scheme` anywhere.

**You may discard all of it.** But every rule above encodes a problem someone hit. When
you replace a rule, your replacement must solve the same problem — and you must say how,
in a comment, in the same voice as the file you are replacing (§7).

### Verified test baseline

`cd qna-service/frontend && npm test` → **19 files, 168 tests, all passing** (measured
2026-08-11). Many tests query by visible Korean text, by `role`, and by class name.
Re-measure before you start; that number is your floor, not your target.

### ⚠️ The repo is live while you work

Another session is editing this branch **right now** with uncommitted changes, including
`App.jsx`, `EnrollPage.jsx`, and the untracked `TimetableScanPage.jsx` /
`timetableReview.js` and their tests. During this document's own preparation, `App.jsx`
changed between two reads, minutes apart.

Therefore, before your first edit:

1. Run `git status --short` and `git stash list`. Write down which files are dirty.
2. **Never** run `git add -A`, `git checkout --`, `git stash`, or `git commit -a`. Stage
   files by explicit path, only files you edited.
3. If a file you must restyle is dirty, restyle it anyway but **commit only your own
   hunks** — and if that is not cleanly separable, leave the file alone, finish
   everything else, and report it in §7 as deferred with the reason.
4. Re-run `git status --short` before each commit. If a file you did not touch became
   dirty, that is the other session; do not stage it.

---

## 4. Your mission — what you may change

Full redesign. Explicitly permitted:

- **The entire palette.** Every token. Indigo is not sacred.
- **Typography.** Typeface pairing, scale, weights, tracking, measure. You may swap or
  add webfonts, including a proper Korean face (Pretendard is a strong, free, hosted
  option and would fix the cross-machine inconsistency in §3).
- **Spacing and density.** The current app is roomy and quiet; it may not want to be.
- **Layout skeleton.** Nav shape and position, page headers, card model, the workspace's
  proportions and its collapse behavior, the shell around the PDF.
- **Component form.** Buttons, inputs, chips, list rows, toggles, the answer panel, the
  evidence highlight's visual treatment, empty states, the upload affordance.
- **Motion.** All four beats of §2 are yours to compose.
- **Dark mode.** None exists. Adding it is allowed but optional — decide, and say why in
  your direction statement. If you add it, it is not a filter over the light theme: the
  evidence highlight and the web-source badge must stay distinguishable and legible in
  both, and both must be defined so a `prefers-color-scheme` default and an explicit
  toggle can't contradict each other.
- **Adding a small number of dependencies** — but read §5 first. The bar is high.

Add new visual structure where the product needs it and has none: a real loading beat
for the answer, a real error surface, an empty workspace that teaches what to do, a
question composer that feels like the primary action of the screen.

---

## 5. Invariants — break one and the work is rejected

These are not style preferences. Each one, broken, either breaks the product or breaks
the demo.

1. **Material and conversation stay simultaneously visible** on `/class/:id` at desktop
   widths. The whole thesis is asking without leaving what you were reading. You may
   change the proportions, the collapse breakpoint, the stickiness. You may not put them
   on separate screens, in tabs, or in a modal.
2. **The question composer is reachable without scrolling** while the conversation grows.
   Solve it differently if you like — but the failure mode ("conversation pushes the
   input off screen") is documented in the CSS and must not return.
3. **Material-grounded and web-sourced answers stay unmistakably different** at a glance,
   in every theme you ship. Different hue *and* a second cue (shape, label, position) —
   hue alone fails for the ~8% of male students with red-green deficiency.
4. **The evidence highlight stays legible and stays readable *through*.** In the pdf.js
   path the highlight is a translucent box over a rendered canvas of the professor's real
   slide — you do not control what is underneath it. Your highlight color must keep the
   underlying glyphs readable over white slides, dark slides, and colored diagrams. Test
   it against a real PDF, not a mockup.
5. **`materialViewer.css` structural rules stay functional.** `.pdf-text-layer`
   positioning, `color: transparent` on the text layer, the `--total-scale-factor`
   dependency, and the `.boxed` fallback (which keeps `mark` backgrounds when no layout
   rects are available, e.g. jsdom) are pdf.js contracts, not taste. Restyle colors and
   radii freely; do not restructure positioning or z-index without reading
   `MaterialViewer.jsx` end to end.
6. **All user-facing copy stays Korean**, and stays in the same voice — plain, warm,
   second person, no honorific stacking, no exclamation marks. You may rewrite a string
   when the design makes the old one wrong, but you may not translate the UI to English
   and you may not switch register.
7. **`npm test` ends green, at or above the measured baseline.** Tests query visible
   Korean strings, roles, and class names. When a rename breaks a test, fix the test to
   match the new reality — but **never** by weakening the assertion. If a test asserted
   "the answer is visible", it must still assert that.
8. **`npm run build` succeeds** and the built bundle does not regress: no new render-blocking
   external request beyond the fonts already in `index.html`, and no new runtime
   dependency over ~15KB gzipped without stating the tradeoff. A CSS framework or
   component library is almost certainly the wrong trade here — the whole design system
   is 493 lines of CSS you fully control, and the app has four screens.
9. **WCAG 2.1 AA**, as measured in §0.3. Not estimated. Compute the ratios.
10. **Every route still works.** `/login`, `/`, `/enroll`, `/enroll/timetable`,
    `/class/:id`, plus the `RequireAuth` blank-during-session-check behavior (`me === undefined`)
    which exists to stop a login-page flash. If you give it a loading state, make sure it
    cannot flash *worse* than blank.

---

## 6. Procedure

**Step 1 — Read before deciding.** `styles.css` and `materialViewer.css` in full,
`ClassQnaPage.jsx`, `ConversationPanel.jsx`, `MaterialViewer.jsx`, `QuestionList.jsx`,
`AnswerSources.jsx`, and the three simple pages. Then `git status --short` per §3.

**Step 2 — Declare your art direction in three lines, before writing any CSS.**
Exactly this shape, at the top of your response:

```
Mood:      <3-6 words, and what it rejects>
Type:      <face(s) incl. the Korean face, scale ratio, why this pairing>
Color:     <the 4-6 roles, each with its one stated job>
Reference: <1-2 real products whose bar you are matching, and specifically what you take>
```

If you cannot fill these in without hedging, you have not decided yet. Decide.

**Step 3 — Tokens first.** Rewrite the `:root` layer completely: color, type scale,
spacing scale, radius scale, elevation, motion durations and easings. Get this right and
the screens fall out of it. Get it wrong and you will patch values for the rest of the
session.

**Step 4 — Screens in this order,** measuring after each: `/class/:id` first (it is the
product, and it is the hardest — if your system survives the workspace it will survive
the rest), then `/`, `/enroll`, `/login`, and `/enroll/timetable` last since it is in
flight.

**Step 5 — Measure, don't assume.** After each screen: `npm test`, and compute the
contrast ratios you changed. Reading numbers off the screen beats believing your palette.
If you can drive a browser, do — take the 360px width and the 1920px width, and actually
run the §2 sequence against a real PDF. If you cannot, say so plainly in your report
rather than implying you verified it.

**Step 6 — Commit in reviewable slices,** by explicit path (§3): tokens, then one commit
per screen. Follow the branch's convention, which is `feat(scope) : 한국어 제목` — a space
before the colon, Korean subject line. Do not copy older commits blindly; they predate
the current rule.

---

## 7. Deliverable format

**Code comments — match the house style.** This codebase documents *why*, not *what*, in
Korean, at the point of decision. From the current `styles.css`:

> ```
> /* 호버 표면. 예전에는 --bg(#FAFAFA)를 재사용했는데 그건 body 배경 그 자체라,
>    카드 위에서는 흰색 대비 1.04:1이고 테두리 없는 카드(.past-mini)에서는
>    페이지 배경과 **완전히 같은 색**이 됐다 — 호버한 줄이 사라진다. */
> ```

That is the bar: the failure that motivated the value, with the measurement. Every token
you introduce and every non-obvious rule gets a comment like that, in Korean. A comment
that says `/* 카드 배경 */` is worse than none.

**Your final report**, in Korean, containing:

1. The three-line art direction from Step 2, as shipped (note any drift and why).
2. Before / after per screen — what changed and what problem it solved. Not a changelog.
3. The measurement table: contrast ratios you changed, test count before and after, build result.
4. What you deliberately did **not** do, and why. Including anything deferred under §3.3.
5. Anything you touched that has a real chance of surprising the other session.

**No overclaiming.** If you didn't run it in a browser, say you didn't run it in a
browser. A report that says "verified" about something you inferred is worse than no
report, because it will be believed.

---

## 8. Pre-submission checklist

Do not report done until every line is a measured yes. Paste this filled in.

```
[ ] npm test           → __ files / __ tests passing (baseline: 19 / 168)
[ ] npm run build      → success, no new blocking external requests
[ ] Contrast           → every changed pair computed, all ≥ AA (list them)
[ ] Evidence legible   → checked over a real PDF page, light background AND dark slide
[ ] Web vs material    → distinguishable by hue AND a second cue, in every theme shipped
[ ] Composer reachable → conversation full of turns, input still on screen, no page scroll
[ ] Both panes visible → /class/:id at 1280px and 1920px
[ ] 360px              → single column, nothing clipped, nothing horizontally scrolling
[ ] All states         → rest/hover/focus-visible/active/disabled/loading on every control
[ ] Async states       → loading/empty/error/success distinct on every fetching surface
[ ] Keyboard           → tab order matches visual order, focus always visible
[ ] aria-live          → answer arrival is announced
[ ] Korean typography  → keep-all applied to prose, tracking set per script, no mid-word breaks
[ ] Reduced motion     → prefers-reduced-motion honored
[ ] Copy               → all Korean, voice unchanged
[ ] Comments           → every new token and non-obvious rule explains why, in Korean
[ ] git status         → only my files staged; other session's changes untouched
```

---

## 9. Banned patterns

Not aesthetic opinions — these are the specific ways this redesign fails.

- **The purple-gradient SaaS template.** Violet-to-blue gradient hero, glassmorphic
  floating cards, a 72px marketing headline. This is a tool a student opens mid-lecture,
  not a landing page.
- **Emoji as iconography.** The one existing 🔒 in the upload copy is a deliberate
  inline accent in a sentence, not an icon. Inline SVG for icons.
- **Decorating the evidence.** Glow, pulse, animated gradient, or a border-radius large
  enough to clip glyphs on the highlight. The highlight's job is to read as a human drew
  a marker line across the professor's slide. Anything that reads as *UI* on top of the
  slide has broken the illusion that the source is the source.
- **Motion that performs.** Staggered list entrances, springy overshoot on every card,
  a spinner that outlasts the request. One well-timed beat beats five.
- **Dark mode as a filter.** Inverting the palette and shipping it. If the evidence amber
  becomes mud on a dark surface, you have deleted the feature to gain a toggle.
- **Icon-only controls with no label.** These users do not hover to discover.
- **Placeholder as label.** `EnrollPage`'s search input already relies on placeholder
  alone (a known a11y gap). Fix it; do not spread it.
- **Center-aligned body text**, justified text, or line lengths over ~75 characters
  (~45 for Korean) in prose.
- **`!important`**, inline `style` props for anything a token should own, or a new
  `--color-9` with no stated job. The current code has several inline `style={{...}}`
  nudges (`marginTop: 32`, `margin: "-6px 0 14px"`) — those are debt, not precedent.
- **Renaming for taste alone.** A class rename that breaks a test buys nothing if the
  visual result is identical. Rename when the structure changed.
- **Silent scope reduction.** Skipping a screen or a state and reporting done. If you run
  out of room, finish what you can, and say exactly what is unfinished in §7.4.

---

## 10. Start

Read §6 Step 1. Then post your three-line art direction. Then build it.

===== PROMPT END =====
