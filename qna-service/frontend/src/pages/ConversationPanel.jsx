/** 오늘 수업 회차의 대화 — 주고받은 문답과, 수업이 끝난 뒤의 요약.
 *
 * 문답을 누르면 그 답변의 근거를 왼쪽 자료 위에 다시 띄운다. 대화가 길어지면
 * 앞의 근거를 되짚고 싶어지는데, 다시 묻지 않고 눌러서 돌아갈 수 있어야 한다.
 */
import { useEffect, useState } from "react";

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

export default function ConversationPanel({ conversation, onSelect }) {
  const turns = conversation?.questions ?? [];
  const [evidenceFirst, setMode] = useState(isEvidenceFirst);
  const [revealed, setRevealed] = useState(() => new Set());

  const withheld = turns.filter((turn) => isWithheld(turn, evidenceFirst, revealed));
  // 근거만 보여준 턴을 남긴다 — 펼침 비율의 분모다. 그리는 도중에 세면 React가
  // 같은 턴을 여러 번 그릴 때 분모가 부풀어 비율이 거짓말을 한다.
  const shownKey = withheld.map((turn) => turn.id).join(",");
  useEffect(() => {
    withheld.forEach((turn) => noteShown(turn.id));
  }, [shownKey]);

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
      <span className="overline">오늘 대화</span>

      {turns.length === 0 ? (
        <p className="muted">자료를 보다 막히는 곳을 아래에 물어보세요.</p>
      ) : (
        <ul className="list conversation-turns">
          {turns.map((turn) => {
            const hideAnswer = isWithheld(turn, evidenceFirst, revealed);
            return (
              <li key={turn.id} className="turn">
                <button type="button" className="qa-pick" onClick={() => onSelect?.(turn)}>
                  <p className="q">{turn.content}</p>
                  {/* 감출 때는 답 대신 인용문을 힌트로 둔다. 지어낸 힌트가 아니라
                      원문에서 되찾아 검증된 문장이라 그대로 쓸 수 있다. */}
                  {hideAnswer
                    ? <p className="hint">“{turn.evidence.quote}”</p>
                    : turn.answer
                      ? <div className="answer">{turn.answer}</div>
                      : <p className="muted">답변을 만들지 못했어요.</p>}
                  {turn.evidence?.page && (
                    <span className="caption">근거: 왼쪽 자료 {turn.evidence.page}쪽</span>
                  )}
                </button>
                {/* 답 보기도 버튼 밖에 둔다 — 버튼 안의 버튼은 클릭이 둘 다 걸린다 */}
                {hideAnswer && (
                  <button type="button" className="reveal" onClick={() => reveal(turn)}>
                    답 보기
                  </button>
                )}
                {/* 출처 링크는 버튼 밖에 둔다 — 안에 넣으면 클릭이 둘 다 걸린다 */}
                <AnswerSources source={turn.source} sources={turn.sources} />
              </li>
            );
          })}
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
