/** 오늘 수업 회차의 대화 — 주고받은 문답과, 수업이 끝난 뒤의 요약.
 *
 * 문답을 누르면 그 답변의 근거를 왼쪽 자료 위에 다시 띄운다. 대화가 길어지면
 * 앞의 근거를 되짚고 싶어지는데, 다시 묻지 않고 눌러서 돌아갈 수 있어야 한다.
 */
export default function ConversationPanel({ conversation, onSelect }) {
  const turns = conversation?.questions ?? [];

  return (
    <div className="conversation">
      <span className="overline">오늘 대화</span>

      {turns.length === 0 ? (
        <p className="muted">자료를 보다 막히는 곳을 아래에 물어보세요.</p>
      ) : (
        <ul className="list conversation-turns">
          {turns.map((turn) => (
            <li key={turn.id} className="turn">
              <button type="button" className="qa-pick" onClick={() => onSelect?.(turn)}>
                <p className="q">{turn.content}</p>
                {turn.answer
                  ? <div className="answer">{turn.answer}</div>
                  : <p className="muted">답변을 만들지 못했어요.</p>}
                {turn.evidence?.page && (
                  <span className="caption">근거: 왼쪽 자료 {turn.evidence.page}쪽</span>
                )}
              </button>
            </li>
          ))}
        </ul>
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
