/** 캔버스에 꽂힌 메모 한 장.
 *
 * 상태가 넷이고 넷이 눈에 다르게 보여야 한다. 빈 화면은 상태가 아니다 —
 * 보내는 중인지 실패한 건지 구별이 안 되면 학생이 같은 질문을 두 번 보낸다.
 *
 * 서버와의 대화는 CanvasPage가 한다. 여기는 받은 것을 그릴 뿐이다.
 */
import { useEffect, useRef, useState } from "react";

import AnswerSources from "./AnswerSources";

export default function MemoCard({ memo, onSubmit, onCancel, onShowSource }) {
  const [text, setText] = useState(memo.content || "");
  const boxRef = useRef(null);
  const editing = memo.status === "editing" || memo.status === "failed";

  // 꽂자마자 쓸 수 있어야 한다. 한 번 더 눌러야 하면 조작이 두 단계가 된다.
  useEffect(() => {
    if (memo.status === "editing") boxRef.current?.focus();
  }, [memo.status]);

  function send() {
    const trimmed = text.trim();
    if (trimmed) onSubmit(trimmed);
  }

  function handleKeyDown(event) {
    if (event.key === "Escape") {
      onCancel();
    } else if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
      event.preventDefault();
      send();
    }
  }

  return (
    <div className="memo">
      {editing ? (
        <>
          {memo.status === "failed" && <p className="error memo-error">{memo.error}</p>}
          <textarea
            ref={boxRef}
            className="memo-input"
            value={text}
            maxLength={2000}
            placeholder="가리킨 곳에 대해 물어보세요"
            aria-label="가리킨 곳에 대한 질문"
            onChange={(event) => setText(event.target.value)}
            onKeyDown={handleKeyDown}
          />
          <div className="memo-actions">
            <button type="button" className="link" onClick={onCancel}>지우기</button>
            <button type="button" className="btn btn-primary btn-sm"
                    disabled={!text.trim()} onClick={send}>
              {memo.status === "failed" ? "다시 묻기" : "묻기"}
            </button>
          </div>
        </>
      ) : (
        <>
          <p className="memo-q">{memo.content}</p>
          {/* 답이 올 자리를 미리 잡아둔다. 안 잡으면 도착할 때 메모가 튀어
              옆 메모까지 밀리고, 눈이 방금 읽던 줄을 잃는다. */}
          <div className="memo-answer-slot" aria-live="polite">
            {memo.status === "sending" ? (
              <p className="muted memo-waiting">자료를 찾는 중…</p>
            ) : (
              <div className="answer">{memo.answer}</div>
            )}
          </div>
          {memo.evidence?.page ? (
            <button type="button" className="memo-source"
                    onClick={() => onShowSource?.(memo.evidence)}>
              근거 · {memo.evidence.week}주차 {memo.evidence.page}쪽
            </button>
          ) : memo.source !== "web" && memo.answer ? (
            /* 근거도 없고 인터넷 검색도 아니다. 아무것도 안 그리면 근거 있는 답과
               똑같이 보이는데, 시험은 교수 자료에서 나오므로 학생이 자료에 없는
               내용을 자료에 있는 것으로 알고 외운다. 눌러서 갈 곳이 없으니
               버튼이 아니라 글로 둔다. */
            <p className="memo-ungrounded">자료에서 근거를 찾지 못한 답이에요</p>
          ) : null}
          <AnswerSources source={memo.source} sources={memo.sources} />
        </>
      )}
    </div>
  );
}
