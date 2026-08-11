/** 오늘 수업 회차의 대화 — 주고받은 문답과, 수업이 끝난 뒤의 요약.
 *
 * 턴 하나를 **말풍선 둘**로 그린다. 서버는 이미 최근 6턴을 프롬프트에 실어
 * ("그럼 왜 O(n)이야?" 같은 후속 질문이 통한다) 이것이 이어지는 대화라는 것을
 * 알고 있는데, 화면이 턴을 하나씩 카드로 그려서 그 사실을 감추고 있었다.
 *
 * 가르면서 조작 하나가 제자리를 찾았다. 예전에는 **턴 전체가 클릭 버튼**이라
 * 질문을 눌러도 근거가 떴는데, 근거는 답변의 속성이지 질문의 속성이 아니다.
 * 이제 답변 말풍선 안의 「근거 N쪽 보기」만 그 일을 한다 — 누르는 것과
 * 일어나는 일이 맞아떨어진다.
 */
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";

import AnswerSources from "./AnswerSources";
import {
  isEvidenceFirst, noteRevealed, noteShown, setEvidenceFirst,
} from "./evidenceFirst";

/** 이 턴의 답을 감출까.
 *
 * **가리킬 근거가 있을 때만 감춘다.** 근거 없는 답("자료에 없습니다")이나 인터넷
 * 검색으로 답한 턴까지 감추면 화면에 아무것도 남지 않는다 — 답을 감추는 것이
 * 목적이 아니라 근거를 먼저 보는 것이 목적이다.
 */
function isWithheld(turn, evidenceFirst, revealed) {
  return Boolean(evidenceFirst && turn.answer && turn.evidence?.page
                 && !revealed.has(turn.id));
}

export default function ConversationPanel({ conversation, onSelect, classId,
                                            sending = false }) {
  const turns = conversation?.questions ?? [];
  const [evidenceFirst, setMode] = useState(isEvidenceFirst);
  const [revealed, setRevealed] = useState(() => new Set());
  const tailRef = useRef(null);

  const withheld = turns.filter((turn) => isWithheld(turn, evidenceFirst, revealed));
  // 근거만 보여준 턴을 남긴다 — 펼침 비율의 분모다. 그리는 도중에 세면 React가
  // 같은 턴을 여러 번 그릴 때 분모가 부풀어 비율이 거짓말을 한다.
  const shownKey = withheld.map((turn) => turn.id).join(",");
  useEffect(() => {
    withheld.forEach((turn) => noteShown(turn.id));
  }, [shownKey]);

  // 새 턴이 오면 스레드 끝으로 따라간다. 안 따라가면 방금 물은 질문이 접힌
  // 아래에 숨어, 보낸 것이 안 보낸 것처럼 보인다.
  useEffect(() => {
    tailRef.current?.scrollIntoView({ block: "end" });
  }, [turns.length, sending]);

  function reveal(turn) {
    noteRevealed(turn.id);
    setRevealed((seen) => new Set(seen).add(turn.id));
  }

  function switchMode(on) {
    setEvidenceFirst(on);
    setMode(on);
  }

  return (
    <div className="conversation">
      <div className="conversation-head">
        <span className="overline">오늘 대화</span>
        {/* 위로 굴리면 과거가 나올 것 같은 화면이라, 과거가 어디 있는지 말해준다.
            지난 회차를 되짚는 것은 복습이고 그건 저쪽 화면이 하는 일이다. */}
        <Link to={`/class/${classId}/canvas`} className="caption conversation-past">
          지난 회차는 복습에서 ›
        </Link>
      </div>

      {turns.length === 0 && !sending ? (
        <p className="muted">자료를 보다 막히는 곳을 아래에 물어보세요.</p>
      ) : (
        <ul className="list conversation-turns">
          {turns.map((turn) => {
            const hideAnswer = isWithheld(turn, evidenceFirst, revealed);
            return (
              <li key={turn.id} className="turn">
                <p className="bubble bubble-me">{turn.content}</p>

                <div className="bubble bubble-ai">
                  {/* 감출 때는 답 대신 인용문을 힌트로 둔다. 지어낸 힌트가 아니라
                      원문에서 되찾아 검증된 문장이라 그대로 쓸 수 있다. */}
                  {hideAnswer
                    ? <p className="hint">“{turn.evidence.quote}”</p>
                    : turn.answer
                      ? <div className="answer">{turn.answer}</div>
                      : <p className="muted">답변을 만들지 못했어요.</p>}

                  {hideAnswer && (
                    <button type="button" className="reveal" onClick={() => reveal(turn)}>
                      답 보기
                    </button>
                  )}

                  {/* 근거를 **글자로** 보여준다. 예전에는 자료 위에 상자를 그렸는데,
                      그 상자가 교수님 슬라이드 위에 얹히는 모양이 지저분했다.
                      인용문은 원문에서 되찾아 검증된 문장이라 그대로 옮겨도
                      안전하고, 읽는 사람은 이것만으로 "자료의 어디서 왔나"를 안다.
                      근거 우선 모드에서는 위 hint가 이미 같은 문장을 쓰므로 두 번
                      쓰지 않는다. */}
                  {!hideAnswer && turn.evidence?.quote && (
                    <p className="evidence-quote">“{turn.evidence.quote}”</p>
                  )}

                  {/* 근거는 답변의 속성이다. 그래서 이 버튼은 답변 말풍선 안에 있다.
                      상자를 걷어낸 뒤에도 이 쪽 이동은 남긴다 — 답이 도착하며
                      왼쪽이 그 쪽으로 넘어가는 것이 "찾았다"를 보여주는 장면이다. */}
                  {turn.evidence?.page && (
                    <button type="button" className="evidence-chip"
                            onClick={() => onSelect?.(turn)}>
                      근거 {turn.evidence.page}쪽 보기
                    </button>
                  )}

                  <AnswerSources source={turn.source} sources={turn.sources} />
                </div>
              </li>
            );
          })}

          {/* 보내는 즉시 답이 올 자리를 세운다. 세우지 않으면 답이 도착할 때까지
              화면에 아무 일도 안 일어나 보내진 줄 모른다. */}
          {sending && (
            <li className="turn" aria-live="polite">
              <div className="bubble bubble-ai bubble-wait">
                <span className="sr-only">답변을 기다리는 중</span>
                <span className="dot" /><span className="dot" /><span className="dot" />
              </div>
            </li>
          )}
          <li ref={tailRef} aria-hidden="true" className="thread-tail" />
        </ul>
      )}

      {/* 답변 아래에 둔다. 위에 있으면 답을 읽으러 온 눈이 매번 이 스위치를 먼저
          밟는데, 이건 답을 한 번 읽어 본 뒤에 "다음부터는 근거부터"라고 정하는
          설정이다. 턴 목록이 안에서 스크롤되므로 아래에 둬도 밀려나지 않는다. */}
      {turns.length > 0 && (
        <label className="evidence-first">
          <input type="checkbox" checked={evidenceFirst}
                 onChange={(event) => switchMode(event.target.checked)} />
          근거 먼저 보기
        </label>
      )}

      {/* 수업이 끝나야 요약이 의미가 있다. 진행 중에 내보내면 반쪽짜리가 된다. */}
      {conversation?.is_over && (
        <div className="summary">
          <span className="overline">오늘의 정리</span>
          {conversation.summary
            ? <p>{conversation.summary}</p>
            : <p className="muted">오늘 물어본 것을 정리하고 있어요.</p>}
        </div>
      )}
    </div>
  );
}
