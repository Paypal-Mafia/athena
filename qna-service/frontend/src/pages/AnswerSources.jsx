/** 인터넷 검색으로 답했을 때만 나오는 표시와 출처 목록.
 *
 * **왜 구분해서 보여야 하는가.** 시험은 교수 자료를 기준으로 나온다. 검색으로
 * 답한 것을 자료 근거와 같은 모양으로 보여주면, 학생은 자료에 없는 정의를
 * 자료에 있는 것으로 알고 외운다. 저작권 문제가 아니라 학습 정확성 문제다.
 *
 * **문답 버튼 밖에 그린다.** 문답을 누르면 근거가 자료 위로 옮겨 가는데, 그
 * 버튼 안에 링크를 넣으면 출처를 누를 때 두 동작이 함께 걸린다 — 새 탭이 열리고
 * 왼쪽 자료가 엉뚱하게 바뀐다. 중첩된 인터랙티브 요소는 HTML로도 틀렸다.
 *
 * **출처가 없으면 "인터넷 검색"이라고 쓰지 않는다.** 무료 티어에서 검색 도구가
 * 막히면(실측 429) 서버는 검색 없이 답한다. 그때도 "인터넷 검색"이라고 적으면
 * 검색하지 않은 답이 검색한 답으로 위장된다 — 이 기능에서 할 수 있는 가장 나쁜
 * 거짓말이다. 자료 밖이라는 사실만 밝힌다.
 */
export default function AnswerSources({ source, sources }) {
  if (source !== "web") return null;
  const links = sources ?? [];

  return (
    <div className="web-sources">
      <span className="chip chip-web">
        {links.length > 0 ? "인터넷 검색" : "강의자료 밖"}
      </span>
      {links.length > 0 && (
        <ul className="list source-list">
          {links.map((item) => (
            <li key={item.uri}>
              <a href={item.uri} target="_blank" rel="noreferrer noopener">
                {item.title || item.uri}
              </a>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
