const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

function setup(values, accept = true) {
    let action;
    const calls = [];
    const messages = [];
    const page = {
        main: {},
        add_field() {},
        get_form_values: () => values,
        set_primary_action: (_, handler) => { action = handler; },
    };
    const frappe = {
        pages: { "ury-menu-distribution": {} },
        ui: { make_app_page: () => page },
        msgprint: (message) => messages.push(message),
        confirm: (_, yes) => { if (accept) yes(); },
        call: (request) => calls.push(request),
    };
    const $ = () => ({ text: () => ({ appendTo() {} }) });
    const source = readFileSync(
        join(__dirname, "../ury_enterprise/ury_enterprise/page/ury_menu_distribution/ury_menu_distribution.js"),
        "utf8",
    );
    vm.runInNewContext(source, { frappe, $, __: (text) => text });
    frappe.pages["ury-menu-distribution"].on_page_load({});
    return { action, calls, messages };
}

test("requires both menus before confirmation", () => {
    const page = setup({ source_menu: "A" });
    page.action();
    assert.equal(page.messages.length, 1);
    assert.equal(page.calls.length, 0);
});

test("does not call the server when confirmation is cancelled", () => {
    const page = setup({ source_menu: "A", target_menu: "B" }, false);
    page.action();
    assert.equal(page.calls.length, 0);
});

test("submits selected menus to the synchronization endpoint", () => {
    const values = { source_menu: "A", target_menu: "B" };
    const page = setup(values);
    page.action();
    assert.equal(page.calls.length, 1);
    assert.equal(page.calls[0].method, "ury_enterprise.api.menu.sync_menu");
    assert.equal(page.calls[0].args, values);
});
