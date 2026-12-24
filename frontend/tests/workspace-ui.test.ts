import { describe, expect, it } from "vitest";

describe("document workspace presentation", () => {
  it("reflects the displayed stage and filters detected segments", async () => {
    document.body.innerHTML = `
      <ol class="workflow-steps">
        <li data-step="1"></li><li data-step="2"></li><li data-step="3"></li><li data-step="4"></li>
      </ol>
      <div id="operation-status" hidden></div>
      <div id="workspace">
        <section data-workflow="review">
          <select data-category-filter></select><input data-segment-search />
          <span data-segment-count></span>
          <form data-segment-category="CITY"><code>Paris → [CITY_1]</code></form>
          <form data-segment-category="SURNAME"><code>Martin → [SURNAME_1]</code></form>
        </section>
      </div>`;
    await import("../src/workspace-ui");
    expect(document.querySelector('[data-step="2"]')?.getAttribute("aria-current")).toBe("step");
    expect(document.querySelector('[data-step="1"]')?.classList.contains("completed")).toBe(true);
    const filter = document.querySelector<HTMLSelectElement>("[data-category-filter]")!;
    filter.value = "CITY";
    filter.dispatchEvent(new Event("change"));
    expect(document.querySelector<HTMLElement>('[data-segment-category="SURNAME"]')?.hidden).toBe(true);
    expect(document.querySelector("[data-segment-count]")?.textContent).toBe("1 sur 2 segments");
    filter.value = "";
    filter.dispatchEvent(new Event("change"));
    const search = document.querySelector<HTMLInputElement>("[data-segment-search]")!;
    search.value = "Martin";
    search.dispatchEvent(new Event("input"));
    expect(document.querySelector<HTMLElement>('[data-segment-category="CITY"]')?.hidden).toBe(true);
    expect(document.querySelector<HTMLElement>('[data-segment-category="SURNAME"]')?.hidden).toBe(false);
  });
});
