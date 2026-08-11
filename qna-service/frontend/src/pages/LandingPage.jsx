/*
DIRECTION CONTRACT (brief-pinned — Seasats 무드, 사용자 지정 아테네 브랜드)
THESIS: 검증 관문을 통과한 답만 내보내는 "아테네"를 계기판으로 보여준다.
  카테고리 기본형(밝은 SaaS 히어로 + 아이콘 카드 3장)을 거부한다.
OWN-WORLD: 근흑(#0A0E12) 계기판. 금색 단일 액센트(제품의 근거 하이라이트
  호박색 = 아테나의 금). Gothic A1 900 헤드라인 + JetBrains Mono 실측 수치.
  HUD 프레임·메안더 문양·부엉이 SVG — 사진 없음, 전부 그린다.
STORY: 방문자는 "인용문을 서버가 원문에서 되찾아 검증한다"를 몇 초 안에
  이해하고 데모(로그인)로 간다.
FIRST VIEWPORT: 좌 헤드라인+CTA, 우 문서 스캔 계기(하이라이트 스윕 +
  AEGIS_CHECK 판정 루프). 시그니처 인터랙션 = 이 검증 루프.
FORM: 브리프 고정으로 시드 롤 생략. FINISH: unreviewed and undocumented is
  unfinished; this build ends with the finish review, the verdict, and DESIGN.md
*/
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import "./landing.css";

// jsdom(테스트)과 모션 축소 환경에서는 정적 최종 상태를 그린다 —
// 수치는 최종값, 스캔 계기는 PASS 장면. 애니메이션은 시각 장식일 뿐
// 정보는 정지 화면에 전부 있어야 한다는 원칙이 테스트 가능성도 만든다.
function prefersStatic() {
  return (
    typeof window === "undefined" ||
    typeof window.matchMedia !== "function" ||
    window.matchMedia("(prefers-reduced-motion: reduce)").matches
  );
}

function useReveal() {
  const ref = useRef(null);
  useEffect(() => {
    const el = ref.current;
    if (!el) return undefined;
    if (typeof IntersectionObserver === "undefined" || prefersStatic()) {
      el.classList.add("is-in");
      return undefined;
    }
    const io = new IntersectionObserver(
      (entries) => {
        entries.forEach((e) => {
          if (e.isIntersecting) {
            el.classList.add("is-in");
            io.disconnect();
          }
        });
      },
      { threshold: 0.2 },
    );
    io.observe(el);
    return () => io.disconnect();
  }, []);
  return ref;
}

// 지수 감속 카운트업. 정적 모드에서는 즉시 최종값.
function CountUp({ to, duration = 1200 }) {
  const [n, setN] = useState(() => (prefersStatic() ? to : 0));
  const ref = useRef(null);
  useEffect(() => {
    if (prefersStatic() || typeof IntersectionObserver === "undefined") {
      setN(to);
      return undefined;
    }
    const el = ref.current;
    let raf;
    const io = new IntersectionObserver((entries) => {
      if (!entries.some((e) => e.isIntersecting)) return;
      io.disconnect();
      const t0 = performance.now();
      const tick = (t) => {
        const p = Math.min(1, (t - t0) / duration);
        const eased = 1 - Math.pow(2, -10 * p); // easeOutExpo — 기계적 감속
        setN(Math.round(to * (p === 1 ? 1 : eased)));
        if (p < 1) raf = requestAnimationFrame(tick);
      };
      raf = requestAnimationFrame(tick);
    });
    io.observe(el);
    return () => {
      io.disconnect();
      if (raf) cancelAnimationFrame(raf);
    };
  }, [to, duration]);
  return <span ref={ref}>{n.toLocaleString()}</span>;
}

// 부엉이 — 아테나의 새. 한 획 무게의 기하학 SVG, 사진 대체물이 아니라 마크.
function Owl({ size = 22, opacity = 1 }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 48 48"
      fill="none"
      stroke="var(--l-gold)"
      strokeWidth="2"
      aria-hidden="true"
      style={{ opacity }}
    >
      <path d="M8 16 L14 7 L20 13 M40 16 L34 7 L28 13" />
      <circle cx="16" cy="24" r="8" />
      <circle cx="32" cy="24" r="8" />
      <circle cx="16" cy="24" r="2.4" fill="var(--l-gold)" stroke="none" />
      <circle cx="32" cy="24" r="2.4" fill="var(--l-gold)" stroke="none" />
      <path d="M24 28 L21 34 H27 Z" />
      <path d="M12 36 C16 42 32 42 36 36" />
    </svg>
  );
}

// 아테나 여신상 — 아테네 학술원 동상의 구도(볏 투구·창·아이기스·이오니아
// 기둥머리)를 랜딩의 금색 토큰으로 다시 그린 것. 사진이 아니라 이 월드의
// 선으로 그려야 배경·계기판과 한 몸으로 읽힌다.
function AthenaStatue() {
  return (
    <svg
      className="l-athena-svg"
      viewBox="0 0 260 640"
      fill="none"
      stroke="var(--l-gold)"
      strokeWidth="1.6"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {/* 방패(아이기스) — 몸 뒤에 깔린다 */}
      <circle cx="196" cy="248" r="52" fill="rgba(242,199,78,.05)" />
      <circle cx="196" cy="248" r="38" opacity=".6" />
      <circle cx="196" cy="248" r="5" fill="var(--l-gold)" stroke="none" />
      {/* 창 — 왼손 위로, 촉은 잎 모양 */}
      <line x1="56" y1="70" x2="108" y2="342" />
      <path d="M52 26 L64 50 L52 70 L40 50 Z" fill="rgba(242,199,78,.15)" />
      {/* 투구 볏(crest) */}
      <path d="M120 54 C128 20 162 10 176 20 C158 28 144 42 140 60" fill="rgba(242,199,78,.1)" />
      {/* 투구와 얼굴 — 기하로 단순화 */}
      <path d="M114 58 L142 58 L144 76 L134 92 L120 92 L112 76 Z" />
      <line x1="119" y1="72" x2="137" y2="72" stroke="rgba(234,239,243,.35)" />
      {/* 어깨·가슴 */}
      <path d="M94 108 C108 96 150 96 164 108 L168 148 L90 148 Z" fill="rgba(242,199,78,.06)" />
      {/* 창을 쥔 팔 */}
      <path d="M98 112 C90 136 86 156 88 178 L104 186" />
      {/* 방패에 얹은 팔 */}
      <path d="M162 112 C176 136 184 168 190 198" />
      {/* 드레이프 — A라인으로 흘러내리는 주름 */}
      <path
        d="M90 148 C86 220 78 320 62 520 L198 520 C188 420 182 300 168 148 Z"
        fill="rgba(242,199,78,.05)"
      />
      <path d="M100 192 L160 192 M100 198 L160 198" opacity=".7" />
      <path d="M112 206 C110 300 106 420 100 518" stroke="rgba(242,199,78,.45)" />
      <path d="M130 206 C129 310 127 430 125 518" stroke="rgba(242,199,78,.45)" />
      <path d="M148 206 C149 310 152 430 156 518" stroke="rgba(242,199,78,.45)" />
      <path d="M86 240 C80 340 72 440 66 516" stroke="rgba(242,199,78,.3)" />
      <path d="M172 240 C178 340 186 440 192 516" stroke="rgba(242,199,78,.3)" />
      {/* 대좌와 이오니아 기둥머리 — 사진의 금박 소용돌이(volute) */}
      <rect x="54" y="520" width="152" height="16" />
      <rect x="66" y="536" width="128" height="12" fill="rgba(242,199,78,.08)" />
      <path
        d="M42 560 Q40 598 78 598 Q102 598 102 576 Q102 560 86 560 Q74 560 74 572 Q74 582 84 582"
        strokeWidth="2"
      />
      <path
        d="M218 560 Q220 598 182 598 Q158 598 158 576 Q158 560 174 560 Q186 560 186 572 Q186 582 176 582"
        strokeWidth="2"
      />
      {/* 팔메트(부채꼴 잎) */}
      <path d="M130 596 V566 M118 594 L110 572 M142 594 L150 572 M124 595 L120 568 M136 595 L140 568" />
      {/* 기둥 홈 — 아래로 사라진다 */}
      <path
        d="M96 606 V640 M113 606 V640 M130 606 V640 M147 606 V640 M164 606 V640"
        stroke="var(--l-line)"
      />
    </svg>
  );
}

// 히어로 계기: 문서를 훑고, 인용문을 원문에서 되찾고, 판정을 찍는 루프.
// 한 번은 일부러 실패한다 — 실패가 숨지 않는 것이 이 제품의 정체성이라서.
const DOC_LINES = [88, 64, 92, 76, 58, 84, 70, 90, 52, 80, 66, 44];
const SCAN_SCRIPT = [
  { st: "SCAN // 이번 주차 자료 32p", line: -1 },
  { st: "LOCATE // p.14 §2 인용문 역탐색", line: 3 },
  { st: "AEGIS_CHECK: PASS — 원문 일치", line: 3, ok: true },
  { st: "LOCATE // p.21 §1 인용문 역탐색", line: 7 },
  { st: "AEGIS_CHECK: FAIL — 원문에 없음", line: 7, fail: true },
  { st: "CASCADE // 정확한 모델로 되묻는 중", line: -1 },
  { st: "LOCATE // p.9 §3 인용문 역탐색", line: 5 },
  { st: "AEGIS_CHECK: PASS — 근거 성립", line: 5, ok: true },
];

function DocScan() {
  const staticMode = prefersStatic();
  const [i, setI] = useState(staticMode ? 2 : 0);
  useEffect(() => {
    if (staticMode) return undefined;
    const id = setInterval(() => setI((v) => (v + 1) % SCAN_SCRIPT.length), 1500);
    return () => clearInterval(id);
  }, [staticMode]);
  const step = SCAN_SCRIPT[i];
  return (
    <div className="l-instrument">
      <div className={`l-scan${staticMode ? "" : " animating"}`}>
        <div className="l-meander" aria-hidden="true" />
        <div className="l-scan-head" aria-hidden="true">
          <span>
            ATHENA · <span className="live">AEGIS</span> SCAN
          </span>
          <span>EVIDENCE ENGINE v2</span>
        </div>
        <div className="l-doc" aria-hidden="true">
          <div className="l-sweep" />
          {DOC_LINES.map((w, idx) => (
            <div
              key={idx}
              className={`l-doc-line${
                idx === step.line ? (step.fail ? " bad" : " on") : ""
              }`}
              style={{ width: `${w}%` }}
            />
          ))}
        </div>
        <div className="l-scan-foot">
          <span className="l-caret" aria-hidden="true" />
          <span
            aria-hidden="true"
            className={`st${step.ok ? " ok" : ""}${step.fail ? " fail" : ""}`}
          >
            {step.st}
          </span>
          <span className="l-sr">
            서버가 답변의 인용문을 원문에서 되찾아 검증하는 과정의 시연
          </span>
        </div>
      </div>
    </div>
  );
}

// 여신상 + 스캔 계기를 한 3D 공간에 놓고 포인터를 따라 기울인다.
// 여신상은 뒤(translateZ 음수), 계기판은 앞 — 시차가 입체를 만든다.
// 모션 축소·터치 전용·jsdom에서는 기울임 없이 정지 구도만 남는다.
function HeroVisual() {
  const ref = useRef(null);
  const glRef = useRef(null);

  // 진짜 3D 층 — three.js는 여기서만 동적 로드된다. 모션 축소·jsdom·
  // WebGL 불가 환경은 이 effect가 조용히 건너뛰고 SVG 구도만 남는다.
  useEffect(() => {
    const host = glRef.current;
    if (!host || prefersStatic()) return undefined;
    let cleanup;
    let cancelled = false;
    import("./heroScene")
      .then(({ mountHeroScene }) => {
        if (!cancelled) cleanup = mountHeroScene(host);
      })
      .catch(() => {}); // 로드 실패는 장식의 실패 — 페이지는 멀쩡해야 한다
    return () => {
      cancelled = true;
      if (cleanup) cleanup();
    };
  }, []);

  useEffect(() => {
    const el = ref.current;
    if (!el || prefersStatic()) return undefined;
    if (!window.matchMedia("(pointer: fine)").matches) return undefined;
    const onMove = (e) => {
      const r = el.getBoundingClientRect();
      el.style.setProperty("--px", ((e.clientX - r.left) / r.width - 0.5).toFixed(3));
      el.style.setProperty("--py", ((e.clientY - r.top) / r.height - 0.5).toFixed(3));
    };
    const onLeave = () => {
      el.style.setProperty("--px", "0");
      el.style.setProperty("--py", "0");
    };
    window.addEventListener("pointermove", onMove, { passive: true });
    el.addEventListener("pointerleave", onLeave);
    return () => {
      window.removeEventListener("pointermove", onMove);
      el.removeEventListener("pointerleave", onLeave);
    };
  }, []);
  return (
    <div className="l-hero-vis" ref={ref}>
      <div className="l-webgl" ref={glRef} aria-hidden="true" />
      <div className="l-hero-3d">
        <div className="l-athena" aria-hidden="true">
          <AthenaStatue />
        </div>
        <DocScan />
      </div>
    </div>
  );
}

function Readout({ value, unit, label, text }) {
  return (
    <div className="l-readout" aria-label={`${label} ${text ?? `${value}${unit}`}`}>
      <div className="val" aria-hidden="true">
        {text ?? <CountUp to={value} />}
        {unit && <span className="unit">{unit}</span>}
      </div>
      <div className="lab" aria-hidden="true">
        {label}
      </div>
    </div>
  );
}

// 단계 다이어그램 셋 — 한 획 무게(1.5), 금색+하어라인, 배선은 흐른다(.l-flow)
function DiagramAsk() {
  return (
    <svg viewBox="0 0 300 150" fill="none" strokeWidth="1.5" aria-hidden="true">
      <rect x="12" y="18" width="170" height="114" stroke="var(--l-line)" />
      {[38, 56, 74, 92, 110].map((y, k) => (
        <line
          key={y}
          x1="28"
          y1={y}
          x2={28 + [120, 90, 130, 70, 105][k]}
          y2={y}
          stroke="rgba(234,239,243,.2)"
          strokeWidth="5"
        />
      ))}
      <path className="l-flow" d="M196 44 H236" stroke="var(--l-gold)" />
      <rect x="200" y="58" width="88" height="52" stroke="var(--l-gold)" fill="rgba(242,199,78,.07)" />
      <line x1="212" y1="76" x2="270" y2="76" stroke="var(--l-gold)" strokeWidth="4" opacity=".7" />
      <line x1="212" y1="90" x2="252" y2="90" stroke="var(--l-gold)" strokeWidth="4" opacity=".4" />
      <circle cx="196" cy="44" r="4" fill="var(--l-gold)" stroke="none" />
      <text x="200" y="128" fill="var(--l-ink-2)" fontSize="9" fontFamily="var(--l-mono)" letterSpacing="1">
        MEMO_PINNED
      </text>
    </svg>
  );
}

function DiagramVerify() {
  return (
    <svg viewBox="0 0 300 150" fill="none" strokeWidth="1.5" aria-hidden="true">
      <rect x="10" y="52" width="72" height="40" stroke="var(--l-line)" />
      <text x="20" y="76" fill="var(--l-ink)" fontSize="10" fontFamily="var(--l-mono)">
        dLLM
      </text>
      <path className="l-flow" d="M82 72 H126" stroke="var(--l-gold)" />
      {/* 아이기스 — 검증 관문은 방패다 */}
      <path
        d="M150 44 L174 52 V74 C174 88 163 98 150 104 C137 98 126 88 126 74 V52 Z"
        stroke="var(--l-gold)"
        fill="rgba(242,199,78,.07)"
      />
      <path d="M141 74 L148 81 L161 64" stroke="var(--l-gold)" strokeWidth="2" />
      <path className="l-flow" d="M174 72 H222" stroke="var(--l-gold)" />
      <rect x="222" y="52" width="68" height="40" stroke="var(--l-gold)" />
      <text x="232" y="76" fill="var(--l-gold)" fontSize="10" fontFamily="var(--l-mono)">
        PASS
      </text>
      <path className="l-flow" d="M150 104 V126 H60 V96" stroke="var(--l-fail)" opacity=".8" />
      <text x="158" y="122" fill="var(--l-ink-2)" fontSize="9" fontFamily="var(--l-mono)" letterSpacing="1">
        FAIL → GEMINI RETRY
      </text>
    </svg>
  );
}

function DiagramEvidence() {
  return (
    <svg viewBox="0 0 300 150" fill="none" strokeWidth="1.5" aria-hidden="true">
      <rect x="12" y="14" width="180" height="122" stroke="var(--l-line)" />
      {[34, 52, 70, 88, 106, 122].map((y, k) => (
        <line
          key={y}
          x1="26"
          y1={y}
          x2={26 + [140, 110, 150, 96, 128, 80][k]}
          y2={y}
          stroke="rgba(234,239,243,.2)"
          strokeWidth="5"
        />
      ))}
      <line x1="26" y1="70" x2="176" y2="70" stroke="var(--l-gold)" strokeWidth="9" opacity=".9" />
      <line x1="26" y1="88" x2="122" y2="88" stroke="var(--l-gold)" strokeWidth="9" opacity=".55" />
      <rect x="210" y="40" width="80" height="22" stroke="var(--l-gold)" fill="rgba(242,199,78,.1)" />
      <text x="219" y="55" fill="var(--l-gold)" fontSize="9.5" fontFamily="var(--l-mono)" letterSpacing="1">
        VERIFIED
      </text>
      <rect x="210" y="72" width="80" height="22" stroke="var(--l-line)" strokeDasharray="3 3" />
      <text x="215" y="87" fill="var(--l-ink-2)" fontSize="8.5" fontFamily="var(--l-mono)" letterSpacing="0.5">
        OUT_OF_SCOPE
      </text>
      <path className="l-flow" d="M192 70 H210 M192 84 H210" stroke="var(--l-gold)" />
    </svg>
  );
}

export default function LandingPage() {
  const [navHidden, setNavHidden] = useState(false);
  useEffect(() => {
    if (typeof window === "undefined") return undefined;
    let last = window.scrollY;
    const onScroll = () => {
      const y = window.scrollY;
      setNavHidden(y > last && y > 90);
      last = y;
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  const heroRef = useReveal();
  const teleRef = useReveal();
  const howRef = useReveal();
  const proofRef = useReveal();

  return (
    <div className="landing">
      <a className="l-skip" href="#l-main">
        본문으로 건너뛰기
      </a>
      <div className="l-frame" aria-hidden="true">
        <i />
        <i />
        <i />
        <i />
        <b className="fa">ATHENA // EVIDENCE ENGINE</b>
        <b className="fb">AEGIS: ACTIVE</b>
        <b className="fc">37.5509°N 127.0737°E</b>
        <b className="fd">MEASURED, NOT CLAIMED</b>
      </div>

      <header className={`l-nav${navHidden ? " is-hidden" : ""}`}>
        <Link to="/" className="l-brand">
          <Owl />
          아테네
          <span className="en">ATHENA</span>
        </Link>
        <Link to="/login" className="l-login">
          로그인
        </Link>
      </header>

      <main id="l-main">
        <section className="l-hero l-reveal" ref={heroRef}>
          <div>
            <h1>
              근거 없는 답은,
              <br />
              여기서 <em>통과하지 못한다.</em>
            </h1>
            <p className="sub">
              강의자료에 근거를 대는 수업별 Q&A — 아테네는 답변의 모든 인용문을
              서버가 원문에서 되찾아 검증합니다. 환각은 숨지 못하고, 그 자리에서
              실패로 잡힙니다.
            </p>
            <div className="l-cta">
              <Link to="/login" className="l-btn solid">
                데모 시작하기 <span className="tick">→</span>
              </Link>
              <a href="#how" className="l-btn ghost">
                동작 원리 보기
              </a>
            </div>
          </div>
          <HeroVisual />
        </section>

        <section className="l-telemetry" aria-label="실측 지표">
          <div className="l-tele-grid l-reveal" ref={teleRef}>
            <Readout value={100} unit="%" label="근거 성립률" />
            <Readout value={1303} unit="ms" label="지연 p50" />
            <Readout value={481} unit="개" label="테스트" />
            <Readout text="런타임" label="환각 검출" />
          </div>
          <p className="l-tele-caption">전부 재서 얻은 숫자다.</p>
        </section>

        <section id="how" ref={howRef} className="l-reveal">
          <h2>질문에서 근거까지, 세 단계</h2>
          <p className="lede">
            수업의 흐름을 끊지 않으면서, 자료에 근거한 답만 통과시키는
            파이프라인입니다.
          </p>
          <article className="l-step">
            <div className="l-diagram">
              <DiagramAsk />
            </div>
            <div>
              <h3>
                <span className="seq">SEQ 01</span>질문
              </h3>
              <p>
                슬라이드 위에 <b>메모처럼 질문을 꽂아두고</b> 수업을 계속
                듣습니다. 답은 준비되는 대로 그 자리에 붙습니다 — 기다림이
                화면에서 사라집니다.
              </p>
            </div>
          </article>
          <article className="l-step">
            <div className="l-diagram">
              <DiagramVerify />
            </div>
            <div>
              <h3>
                <span className="seq">SEQ 02</span>검증
              </h3>
              <p>
                빠른 diffusion LM이 먼저 답하고, 인용문이{" "}
                <b>원문에서 실제로 되찾아지는지</b> 서버가 확인합니다. 실패하면
                정확한 모델로 자동으로 되묻습니다 — 2-모델 캐스케이드.
              </p>
            </div>
          </article>
          <article className="l-step">
            <div className="l-diagram">
              <DiagramEvidence />
            </div>
            <div>
              <h3>
                <span className="seq">SEQ 03</span>근거
              </h3>
              <p>
                답과 함께 근거 구간이 <b>자료 위에 하이라이트로</b> 칠해집니다.
                근거가 없으면 「강의자료 밖」 칩으로 정직하게 표시합니다 —
                근거 있는 답처럼 위장할 수 없습니다.
              </p>
            </div>
          </article>
        </section>

        <section ref={proofRef} className="l-reveal">
          <h2>지연과 정확도, 보통은 맞바꾸는 두 값을 둘 다 이겼다</h2>
          <p className="lede">
            첫 응답은 diffusion LM이 맡고, 검증에 실패한 20%만 정확한 모델로
            되묻습니다. 같은 문항 30개 · 6지표로 잰 결과입니다.
          </p>
          <div className="l-proof-panel">
            <div className="l-proof-head" aria-hidden="true">
              <span>METRIC</span>
              <span>GEMINI_ONLY</span>
              <span className="win">ATHENA CASCADE — 채택</span>
            </div>
            <div
              className="l-proof-row"
              role="img"
              aria-label="근거 성립률: Gemini 단독 98.7%, 아테네 캐스케이드 100%"
            >
              <div className="metric" aria-hidden="true">
                근거 성립률
                <small>인용문이 원문에서 되찾아지는 비율</small>
              </div>
              <div className="l-bar" aria-hidden="true">
                <span className="num">98.7%</span>
                <span className="track">
                  <span className="fill" style={{ "--w": "98.7%" }} />
                </span>
              </div>
              <div className="l-bar win" aria-hidden="true">
                <span className="num">100%</span>
                <span className="track">
                  <span className="fill" style={{ "--w": "100%" }} />
                </span>
              </div>
            </div>
            <div
              className="l-proof-row"
              role="img"
              aria-label="지연 p50: Gemini 단독 2,184밀리초, 아테네 캐스케이드 1,303밀리초 — 40% 감소"
            >
              <div className="metric" aria-hidden="true">
                지연 p50
                <small>질문에서 답까지, 되묻기 포함</small>
              </div>
              <div className="l-bar" aria-hidden="true">
                <span className="num">2,184ms</span>
                <span className="track">
                  <span className="fill" style={{ "--w": "100%" }} />
                </span>
              </div>
              <div className="l-bar win" aria-hidden="true">
                <span className="num">1,303ms −40%</span>
                <span className="track">
                  <span className="fill" style={{ "--w": "59.7%" }} />
                </span>
              </div>
            </div>
          </div>
          <p className="l-proof-note">
            검증기의 비용이 0이라 가능한 설계입니다 — 화면에 근거를 칠하려고
            만든 하이라이터가 <b>그대로 답변 검증기</b>가 됩니다. 심판이
            공짜라서, 빠른 모델의 속도와 정확한 모델의 신뢰를 동시에 가져갑니다.
          </p>
        </section>
      </main>

      <footer className="l-footer">
        <div className="l-footer-inner">
          <p className="l-wordmark">
            아테네<span className="dot">.</span>
          </p>
          <p className="creed">말이 아니라 코드로 근거를 댄다.</p>
          <div className="l-footer-row">
            <nav className="l-footer-links" aria-label="푸터">
              <Link to="/login">데모 시작하기</Link>
              <a href="#how">동작 원리</a>
              <a
                href="https://github.com/Paypal-Mafia/arnav-server"
                target="_blank"
                rel="noreferrer"
              >
                GITHUB
              </a>
            </nav>
            <span className="l-colophon">
              ATHENA · SEJONG UNIV · 2026 // 481 TESTS PASSING
            </span>
          </div>
        </div>
      </footer>
    </div>
  );
}
