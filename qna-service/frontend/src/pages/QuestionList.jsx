/** 문답 목록.
 *
 * onSelect를 받으면 각 항목이 눌리는 요소가 된다 — 지난 문답을 골라 그 근거를
 * 자료 위에 다시 띄우기 위한 통로다. 안 받으면 읽기 전용 목록으로 남는다.
 */
import AnswerSources from "./AnswerSources";

export default function QuestionList({ questions, onSelect, compact = false }) {
  return (
    <ul className={compact ? "list list-compact" : "list"}>
      {questions.map((question) => {
        // 좁은 칸(작업 공간의 선배 질문)에서는 질문만 그린다. 칩·작성자·답변까지
        // 다 그리면 질문 입력이 첫 화면 밖으로 밀려난다.
        const body = compact ? <p className="q">{question.content}</p> : (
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
            {/* 출처 링크는 버튼 밖에 둔다 — 안에 넣으면 클릭이 둘 다 걸린다.
                좁은 칸(compact)은 질문만 그리는 곳이라 출처도 넣지 않는다. */}
            {!compact && (
              <AnswerSources source={question.source} sources={question.sources} />
            )}
          </li>
        );
      })}
    </ul>
  );
}
