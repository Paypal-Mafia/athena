export default function QuestionList({ questions }) {
  return (
    <ul className="list">
      {questions.map((question) => (
        <li key={question.id} className="qa-item">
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
        </li>
      ))}
    </ul>
  );
}
