import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import AnswerSources from "./AnswerSources";

/** 인터넷 검색으로 답한 것을 자료 근거와 구분해 보여주는가.
 *
 * 시험은 교수 자료를 기준으로 나온다. 검색으로 답한 것을 자료 근거와 같은
 * 모양으로 보여주면 학생이 자료에 없는 정의를 자료에 있는 것으로 알고 외운다.
 */
const SOURCES = [
  { title: "wikipedia.org", uri: "https://example.test/rbtree" },
  { title: "geeksforgeeks.org", uri: "https://example.test/balanced" },
];

describe("AnswerSources", () => {
  it("자료 기반 답변에는 아무것도 붙이지 않는다", () => {
    const { container } = render(<AnswerSources source="material" sources={[]} />);

    expect(container).toBeEmptyDOMElement();
  });

  it("답변이 없으면 아무것도 붙이지 않는다", () => {
    const { container } = render(<AnswerSources source={null} sources={[]} />);

    expect(container).toBeEmptyDOMElement();
  });

  it("인터넷 검색으로 답했으면 그렇다고 밝힌다", () => {
    render(<AnswerSources source="web" sources={SOURCES} />);

    expect(screen.getByText("인터넷 검색")).toBeInTheDocument();
  });

  it("출처를 새 탭에서 열리는 링크로 보여준다", () => {
    render(<AnswerSources source="web" sources={SOURCES} />);

    const link = screen.getByRole("link", { name: "wikipedia.org" });
    expect(link).toHaveAttribute("href", "https://example.test/rbtree");
    expect(link).toHaveAttribute("target", "_blank");
    // 새 탭이 우리 창을 조작할 수 있으면 안 된다
    expect(link.getAttribute("rel")).toContain("noreferrer");
  });

  it("제목이 없으면 주소를 대신 보여준다", () => {
    render(<AnswerSources source="web" sources={[{ title: "", uri: "https://example.test/x" }]} />);

    expect(screen.getByRole("link", { name: "https://example.test/x" })).toBeInTheDocument();
  });

  it("출처가 없으면 '인터넷 검색'이라고 쓰지 않는다", () => {
    // 무료 티어에서 검색 도구가 막히면(실측 429) 서버는 검색 없이 답한다. 그때
    // "인터넷 검색"이라고 적으면 검색하지 않은 답이 검색한 답으로 위장된다.
    render(<AnswerSources source="web" sources={[]} />);

    expect(screen.queryByText("인터넷 검색")).not.toBeInTheDocument();
    expect(screen.getByText("강의자료 밖")).toBeInTheDocument();
    expect(screen.queryByRole("link")).not.toBeInTheDocument();
  });
});
