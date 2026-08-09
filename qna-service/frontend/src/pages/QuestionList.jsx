/** 문답 목록.
 *
 * onSelect를 받으면 각 항목이 눌리는 요소가 된다 — 지난 문답을 골라 그 근거를
 * 자료 위에 다시 띄우기 위한 통로다. 안 받으면 읽기 전용 목록으로 남는다.
 */
export default function QuestionList({ questions, onSelect }) {
  return (
    <ul className="list">
      {questions.map((question) => {
        const body = (
          <>
            <div className="qa-meta">
              <span className="chip">{question.week}주차</span>
              {question.answer
                ? <span className="chip chip-success">답변 완료</span>
                : <span className="chip chip-warning">답변 준비 중</span>}
              <span className="caption">
                {question.author_name} ·{" "}
                {new Date(question.created_at).toLocaleDateString("ko-KR")}
              </span>
            </div>
            <p className="q">{question.content}</p>
            {question.answer && (
              <div className="answer">
                <span className="caption">AI 답변</span>
                {question.answer}
              </div>
            )}
            {question.evidence?.page && (
              <span className="caption">근거: 자료 {question.evidence.page}쪽</span>
            )}
          </>
        );

        return (
          <li key={question.id} className="qa-item">
            {onSelect
              ? <button type="button" className="qa-pick" onClick={() => onSelect(question)}>
                  {body}
                </button>
              : body}
          </li>
        );
      })}
    </ul>
  );
}
