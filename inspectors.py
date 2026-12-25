"""Playwright checks for installed.py --ui. Serve built assets at the test tenant origin."""

from urllib.parse import urlsplit

import cutover
from playwright.sync_api import expect, sync_playwright


def check(url, flow, dist, calls):
    assert (dist / "index.html").is_file()
    before = len(calls)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 920})
        page.set_default_timeout(10000)

        def asset(route):
            if not route.request.url.startswith(url + "/"):
                return route.abort()
            path = urlsplit(route.request.url).path
            if route.request.method != "GET" or path.startswith("/wormation."):
                return route.continue_()
            file = (dist / path.lstrip("/")).resolve()
            if not file.is_relative_to(dist):
                return route.abort()
            return route.fulfill(path=file if file.is_file() else dist / "index.html")

        page.route("**/*", asset)
        page.goto(url + "/flows/" + flow)
        page.get_by_label("Email", exact=True).fill(cutover.EMAIL)
        page.get_by_label("Password", exact=True).fill(cutover.PASSWORD)

        def button(name):
            return page.get_by_role("button", name=name, exact=True)

        def choose(field, term):
            button(field).press("Enter")
            search = page.get_by_label("Search " + field, exact=True)
            search.fill(term)
            search.press("Enter")

        button("Sign in").click()
        node = page.locator(".rm-node").filter(has_text="n8n").locator(".node-tile")
        node.dblclick()
        operation = button("Operation")
        picker = page.get_by_role("combobox", name="n8n API")
        workflow = page.get_by_role("textbox", name="Workflow ID", exact=True)
        expect(picker).to_contain_text("n8n 2")
        mode = page.get_by_role("group", name="Workflow ID value mode")
        expect(mode.get_by_role("button", name="Expression")).to_have_attribute(
            "aria-pressed", "true"
        )
        mode.get_by_role("button", name="Plain").click()
        button("Resource").press("Tab")
        expect(operation).to_be_focused()
        choose("Resource", "Execution")
        expect(operation).to_have_text("Select…")
        choose("Operation", "Retry")
        expect(
            page.get_by_role("textbox", name="Execution ID", exact=True)
        ).to_be_visible()
        expect(workflow).to_have_count(0)
        button("Expand node details").click()
        choose("Resource", "Workflow")
        choose("Operation", "Publish")
        expect(
            page.get_by_role("textbox", name="Version ID", exact=True)
        ).to_be_visible()
        confirm = page.get_by_role("switch", name="Confirm: Publish", exact=True)
        confirm.click()
        choose("Operation", "List versions")
        choose("Operation", "Publish")
        expect(confirm).not_to_be_checked()
        expect(picker).to_contain_text("n8n 2")
        assert len(calls) == before
        workflow.fill("")
        project = page.get_by_role("textbox", name="Project ID", exact=True)
        # Delay the first real response until its project is no longer selected.
        pending = []
        page.route(
            "**/LookupPluginChoices", lambda route: pending.append(route), times=1
        )
        with page.expect_request("**/LookupPluginChoices"):
            button("Look up Workflow ID").click()
        delayed = pending.pop()
        first = delayed.fetch()
        project.fill("other-project")
        delayed.fulfill(response=first)
        expect(page.get_by_role("button", name="Sync")).to_have_count(0)
        expect(workflow).to_have_value("")
        button("Look up Workflow ID").click()
        button("Next page").click()
        page.get_by_role("button", name="Sync").first.click()
        expect(workflow).to_have_value("w2")
        project.fill("other")
        expect(
            page.get_by_text("Check this value against the new selection.").first
        ).to_be_visible()
        workflow.fill("manual")
        button("Restore sidebar").click()
        button("Save draft*").click()
        expect(button("Save draft")).to_be_visible()
        page.reload()
        node.dblclick()
        expect(workflow).to_have_value("manual")
        expect(operation).to_have_text("Publish")
        assert len(calls) == before + 3
        browser.close()
        print(
            "Both inspectors: keyboard, mappings, dependent actions, confirmation, paging, parent changes and reopen passed"
        )
