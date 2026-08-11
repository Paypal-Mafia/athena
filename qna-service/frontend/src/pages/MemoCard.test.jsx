/** 메모 한 장의 네 가지 상태.
 *
 * 빈 화면은 상태가 아니다. 보내는 중인지, 답이 온 건지, 실패한 건지가 각각
 * 눈에 다르게 보여야 한다 — 안 그러면 학생이 같은 질문을 두 번 보낸다.
 */
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import MemoCard from "./MemoCard";

const MEMO = { id: "m1", at: { u: 1.1, v: 0.3 }, content: "", status: "editing" };
const ANSWERED = {
  ...MEMO, status: "answered", content: "이거 왜 이래?",
  answer: "우선순위 큐는 키와 원소 쌍을 저장하는 ADT입니다.",
  evidence: { week: 5, page: 3, quote: "우선순위 큐는 (키, 원소) 쌍" },
  source: "material", sources: [],
};

describe("MemoCard — 쓰는 중", () => {
  it("바로 쓸 수 있게 열린다", () => {
    render(<MemoCard memo={MEMO} onSubmit={vi.fn()} onCancel={vi.fn()} />);

    expect(screen.getByRole("textbox")).toBeInTheDocument();
  });

  it("비어 있으면 보낼 수 없다", () => {
    render(<MemoCard memo={MEMO} onSubmit={vi.fn()} onCancel={vi.fn()} />);

    expect(screen.getByRole("button", { name: "묻기" })).toBeDisabled();
  });

  it("쓰고 누르면 보낸다", () => {
    const onSubmit = vi.fn();
    render(<MemoCard memo={MEMO} onSubmit={onSubmit} onCancel={vi.fn()} />);

    fireEvent.change(screen.getByRole("textbox"), { target: { value: "이거 왜 이래?" } });
    fireEvent.click(screen.getByRole("button", { name: "묻기" }));

    expect(onSubmit).toHaveBeenCalledWith("이거 왜 이래?");
  });

  it("Esc를 누르면 없던 일이 된다", () => {
    // 클릭이 곧 생성이라 실수로 꽂히는 일이 잦다. 빠져나갈 길이 있어야 한다
    const onCancel = vi.fn();
    render(<MemoCard memo={MEMO} onSubmit={vi.fn()} onCancel={onCancel} />);

    fireEvent.keyDown(screen.getByRole("textbox"), { key: "Escape" });

    expect(onCancel).toHaveBeenCalled();
  });

  it("Ctrl+Enter로도 보낸다", () => {
    const onSubmit = vi.fn();
    render(<MemoCard memo={MEMO} onSubmit={onSubmit} onCancel={vi.fn()} />);

    const box = screen.getByRole("textbox");
    fireEvent.change(box, { target: { value: "왜?" } });
    fireEvent.keyDown(box, { key: "Enter", ctrlKey: true });

    expect(onSubmit).toHaveBeenCalledWith("왜?");
  });
});

describe("MemoCard — 보내는 중", () => {
  const SENDING = { ...MEMO, status: "sending", content: "이거 왜 이래?" };

  it("무슨 일이 일어나는지 말한다", () => {
    render(<MemoCard memo={SENDING} onSubmit={vi.fn()} onCancel={vi.fn()} />);

    expect(screen.getByText(/자료를 찾는 중/)).toBeInTheDocument();
  });

  it("답이 올 자리를 미리 잡아둔다", () => {
    // 자리를 안 잡으면 답이 도착할 때 메모가 튀어 옆 메모까지 밀린다
    const { container } = render(<MemoCard memo={SENDING} onSubmit={vi.fn()} onCancel={vi.fn()} />);

    expect(container.querySelector(".memo-answer-slot")).toBeInTheDocument();
  });

  it("도착을 스크린리더에 알린다", () => {
    const { container } = render(<MemoCard memo={SENDING} onSubmit={vi.fn()} onCancel={vi.fn()} />);

    expect(container.querySelector("[aria-live='polite']")).toBeInTheDocument();
  });
});

describe("MemoCard — 답이 왔을 때", () => {
  it("질문과 답을 함께 보여준다", () => {
    render(<MemoCard memo={ANSWERED} onSubmit={vi.fn()} onCancel={vi.fn()} />);

    expect(screen.getByText("이거 왜 이래?")).toBeInTheDocument();
    expect(screen.getByText(/키와 원소 쌍을 저장하는 ADT/)).toBeInTheDocument();
  });

  it("어느 주차 몇 쪽에서 왔는지 밝힌다", () => {
    render(<MemoCard memo={ANSWERED} onSubmit={vi.fn()} onCancel={vi.fn()} />);

    expect(screen.getByRole("button", { name: /5주차 3쪽/ })).toBeInTheDocument();
  });

  it("출처를 누르면 그 슬라이드로 데려간다", () => {
    const onShowSource = vi.fn();
    render(<MemoCard memo={ANSWERED} onSubmit={vi.fn()} onCancel={vi.fn()}
                     onShowSource={onShowSource} />);

    fireEvent.click(screen.getByRole("button", { name: /5주차 3쪽/ }));

    expect(onShowSource).toHaveBeenCalledWith(ANSWERED.evidence);
  });

  it("인터넷 검색으로 답한 것은 그렇다고 밝힌다", () => {
    // 시험은 교수 자료에서 나온다. 둘이 같아 보이면 학생이 자료에 없는 정의를
    // 자료에 있는 것으로 알고 외운다
    render(<MemoCard onSubmit={vi.fn()} onCancel={vi.fn()}
                     memo={{ ...ANSWERED, source: "web", evidence: null,
                             sources: [{ title: "wikipedia.org", uri: "https://e.test" }] }} />);

    expect(screen.getByText("인터넷 검색")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "wikipedia.org" })).toBeInTheDocument();
  });

  it("근거도 인터넷 검색도 아닌 답은 근거가 없다고 밝힌다", () => {
    // 아무것도 안 그리면 근거 있는 답과 똑같이 보인다. 시험은 교수 자료에서
    // 나오므로, 학생이 자료에 없는 내용을 자료에 있는 것으로 알고 외운다.
    render(<MemoCard onSubmit={vi.fn()} onCancel={vi.fn()}
                     memo={{ ...ANSWERED, evidence: null, source: "material" }} />);

    expect(screen.getByText(/근거를 찾지 못한/)).toBeInTheDocument();
  });

  it("근거가 있으면 그 표식을 대신 쓰지 않는다", () => {
    // 위 문구가 근거 있는 답에까지 뜨면 반대 방향으로 거짓말을 한다
    render(<MemoCard memo={ANSWERED} onSubmit={vi.fn()} onCancel={vi.fn()} />);

    expect(screen.queryByText(/근거를 찾지 못한/)).not.toBeInTheDocument();
  });
});

describe("MemoCard — 실패했을 때", () => {
  it("무엇이 잘못됐는지 말하고 다시 할 길을 준다", () => {
    // 빈 메모로 남으면 학생은 자기가 안 보낸 줄 안다
    render(<MemoCard onSubmit={vi.fn()} onCancel={vi.fn()}
                     memo={{ ...MEMO, status: "failed", content: "왜?",
                             error: "서버에 연결할 수 없어요." }} />);

    expect(screen.getByText("서버에 연결할 수 없어요.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "다시 묻기" })).toBeInTheDocument();
  });
});
