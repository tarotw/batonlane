"""The graph of a workflow in a real browser: where steps go, changing it by hand, playing it, and watching a run."""

from playwright.sync_api import expect

from .test_builder import folder  # noqa: F401
from .test_builder_page import answer, page_as  # noqa: F401
from .test_dashboard import boss, claim, open_as, step  # noqa: F401

CROSSINGS = """() => {
  // Many made-up workflows: no two steps may lie on each other, and no line may run through a step it does not belong to.
  let seed = 7;
  const random = (n) => (seed = (seed * 16807) % 2147483647) % n, bad = [];
  for (let round = 0; round < 60; round++) {
    const steps = Array.from({ length: 2 + random(14) }, (_, i) => ({ key: "k" + i, assignee: ["ann", "ben", "@anyone", null][random(4)],
      needs: [...new Set(Array.from({ length: random(3) }, () => random(i || 1)).filter((n) => n < i).map((n) => "k" + n))] }));
    for (const dir of ["down", "across"]) {
      const S = SIZES.big, plan = arrange(steps, dir), boxes = Object.entries(plan.nodes);
      for (const [a, p] of boxes) for (const [b, q] of boxes) if (a < b && Math.abs(p.x - q.x) < S.w && Math.abs(p.y - q.y) < S.h) bad.push([round, dir, a, b]);
      for (const e of plan.edges) {
        const line = svg("path", { d: path(e, dir === "down") }), all = line.getTotalLength();
        for (let i = 0; i <= 60; i++) {
          const at = line.getPointAtLength((all * i) / 60);
          for (const [k, p] of boxes) if (k !== e.from && k !== e.to && at.x > p.x && at.x < p.x + S.w && at.y > p.y && at.y < p.y + S.h) bad.push([round, dir, e.id, k]);
        }
      }
    }
  }
  return bad;
}"""


def lines(page):
    return sorted(page.locator(".g-line").evaluate_all("all => all.map((x) => x.dataset.edge)"))


def middle(place):
    box = place.bounding_box()
    return box["x"] + box["width"] / 2, box["y"] + box["height"] / 2


def drag(page, start, end):
    page.mouse.move(*start)
    page.mouse.down()
    page.mouse.move(*end, steps=6)
    page.mouse.up()


def test_lines_never_run_through_other_steps(page_as):  # noqa: F811
    assert page_as("alice").evaluate(CROSSINGS) == []


def test_changing_the_graph_by_hand(folder, page_as):  # noqa: F811
    page = page_as("alice", "workflows")
    page.emulate_media(reduced_motion="reduce")
    page.get_by_role("button", name="New workflow").click()
    expect(page.locator(".bubble")).to_have_count(1)
    expect(page.locator("#draft-graph")).to_contain_text("No steps yet")
    answer(page, "A new build has to be tested")
    answer(page, "Write a test plan\nRun tests on the bench\nCall the customer")
    node, name = page.locator(".node"), page.locator(".g-name")
    expect(node).to_have_count(3)
    expect(name).to_have_text("?Not decided")
    page.locator(".options .suggested").click()
    page.locator(".options").get_by_role("button", name="Someone does it by hand").click()
    answer(page, "2 bob")
    expect(name).to_have_count(2)
    plan, run, call = "write-a-test-plan", "run-tests-on-the-bench", "call-the-customer"
    assert lines(page) == sorted([f">{plan}", f"{plan}>{run}", f"{run}>{call}", f"{call}>"])

    # Into the lane of a colleague: it is his step from now on, and nothing was opened by accident.
    lane = middle(name.nth(1))
    start = middle(node.nth(2))
    drag(page, start, (lane[0], start[1]))
    expect(node.nth(2)).to_have_attribute("aria-label", "3. Call the customer, bob")
    expect(page.locator("#draft-step")).to_be_empty()

    # From one step to another: a new line. Backwards would be a circle.
    node.nth(0).hover()
    drag(page, middle(page.locator(".g-port").nth(0)), middle(node.nth(2)))
    expect(page.locator(f"[data-edge='{plan}>{call}']")).to_have_count(1)
    node.nth(2).hover()
    drag(page, middle(page.locator(".g-port").nth(2)), middle(node.nth(0)))
    expect(page.locator("#flash")).to_contain_text("round in a circle")

    # On a line: take it away, or put a step in between.
    def point_at(edge):
        page.mouse.move(*page.locator(f"[data-edge='{edge}'] .hit").evaluate(
            "x => { const p = x.getPointAtLength(x.getTotalLength() / 2), m = x.getScreenCTM(); return [p.x * m.a + m.e, p.y * m.d + m.f]; }"
        ))  # fmt: skip

    point_at(f"{plan}>{call}")
    page.get_by_role("button", name="Remove this connection").click()
    expect(page.locator(f"[data-edge='{plan}>{call}']")).to_have_count(0)
    point_at(f"{run}>{call}")
    page.get_by_role("button", name="Add a step here").click()
    expect(page.locator("#s-title")).to_be_focused()
    page.locator("#s-title").fill("Read the logs")
    page.get_by_role("button", name="Close the step").click()
    expect(node).to_have_count(4)
    expect(node.nth(2)).to_contain_text("Read the logs")
    assert f"step-4>{call}" in lines(page) and f"{run}>{call}" not in lines(page)

    # The preview goes through every step and changes nothing.
    page.get_by_role("button", name="Show how it flows").click()
    expect(page.locator(".g-player")).to_contain_text("Nothing is run")
    page.get_by_role("slider", name="Position").press("End")
    expect(page.locator(".g-player")).to_contain_text("That is all: 4 steps")
    expect(page.locator(".node.done")).to_have_count(4)
    page.get_by_role("button", name="Stop playing").click()
    expect(page.locator(".node.done")).to_have_count(0)


def test_watching_a_run_and_playing_it_again(case, boss, open_as):  # noqa: F811
    w, c, ids = case([step("plan", deliver="The plan"), step("run", "plan", gate={"after": True})])
    page = open_as(boss(c), f"cases/{c['id']}")
    plan, run = (page.locator(f".node[data-step={k}]") for k in ("plan", "run"))
    expect(plan).to_contain_text("Ready")
    tid, lease = claim(w)
    w("POST", f"/tickets/{tid}/done", {"lease": lease, "handoff": {"summary": "planned"}})
    expect(page.locator(".baton").first).to_contain_text("The plan", timeout=9000)  # without a reload
    expect(run).to_contain_text("Ready")
    expect(page.locator(".g-name")).to_have_count(2)  # hers, and one for whoever is free
    tid, lease = claim(w)
    back = {"lease": lease, "target": ids["plan"], "text": "one item is missing"}
    w("POST", f"/tickets/{tid}/rework", back)
    expect(page.locator(".g-tag")).to_have_text("back 1 times", timeout=9000)
    expect(plan).to_contain_text("time 2")
    expect(page.locator(".baton")).to_have_count(0)
    now = page.locator(".node").evaluate_all("all => all.map((x) => x.className)")

    page.get_by_role("button", name="Replay this run").click()
    slider = page.get_by_role("slider", name="Position")
    slider.press("Home")
    expect(page.locator(".g-tag")).to_have_count(0)
    expect(page.locator(".node.done")).to_have_count(0)
    slider.press("End")  # the last picture of the history is what is true now
    expect(page.locator(".g-tag")).to_have_count(1)
    assert page.locator(".node").evaluate_all("all => all.map((x) => x.className)") == now

    plan.click()
    expect(page.locator(".stage .step b").first).to_have_text("plan")
