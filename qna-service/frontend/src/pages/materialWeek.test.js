import { describe, expect, it } from "vitest";

import { weekFromFilename } from "./materialWeek";

describe("weekFromFilename", () => {
  it("'강의05-…' 같은 실제 파일명에서 주차를 읽는다", () => {
    // 우리가 실제로 받은 자료 이름이다.
    expect(weekFromFilename("강의05-우선순위 큐.pdf")).toBe(5);
    expect(weekFromFilename("강의06-힙과 힙 정렬.pdf")).toBe(6);
  });

  it("'N주차' 표기를 읽는다", () => {
    expect(weekFromFilename("5주차 우선순위 큐.pdf")).toBe(5);
    expect(weekFromFilename("알고리즘 13주차.pdf")).toBe(13);
    expect(weekFromFilename("주차03 정리.pdf")).toBe(3);
  });

  it("영문 표기도 읽는다", () => {
    expect(weekFromFilename("week07-heaps.pdf")).toBe(7);
    expect(weekFromFilename("Lecture 09 - Sorting.pdf")).toBe(9);
    expect(weekFromFilename("ch04.pdf")).toBe(4);
  });

  it("표식 없는 숫자는 짐작하지 않는다", () => {
    // 업로드는 주차를 키로 덮어쓴다. 스친 숫자 하나로 남의 주차 자료를 날릴 수 없다.
    expect(weekFromFilename("우선순위큐 05.pdf")).toBeNull();
    expect(weekFromFilename("알고리즘 2026-05-12.pdf")).toBeNull();
    expect(weekFromFilename("정리 3 of 8.pdf")).toBeNull();
  });

  it("주차 범위(1~16)를 벗어나면 짐작하지 않는다", () => {
    expect(weekFromFilename("강의99.pdf")).toBeNull();
    expect(weekFromFilename("week0.pdf")).toBeNull();
  });

  it("주차로 읽을 게 없으면 null이다", () => {
    expect(weekFromFilename("알고리즘 정리.pdf")).toBeNull();
    expect(weekFromFilename("")).toBeNull();
    expect(weekFromFilename(undefined)).toBeNull();
  });

  it("확장자의 숫자에 속지 않는다", () => {
    expect(weekFromFilename("정리.pdf2")).toBeNull();
  });

  it("'강의시간표'처럼 표식 뒤에 숫자가 없으면 안 읽는다", () => {
    expect(weekFromFilename("2026-2강의시간표.pdf")).toBeNull();
  });
});
