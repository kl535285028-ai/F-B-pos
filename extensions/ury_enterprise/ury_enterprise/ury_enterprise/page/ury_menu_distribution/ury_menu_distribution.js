frappe.pages["ury-menu-distribution"].on_page_load = function (wrapper) {
    const page = frappe.ui.make_app_page({
        parent: wrapper,
        title: __("URY Menu Distribution"),
        single_column: true,
    });

    page.add_field({
        fieldname: "source_menu",
        label: __("Source Menu"),
        fieldtype: "Link",
        options: "URY Menu",
        reqd: 1,
    });
    page.add_field({
        fieldname: "target_menu",
        label: __("Target Menu"),
        fieldtype: "Link",
        options: "URY Menu",
        reqd: 1,
    });
    $("<p>")
        .text(__("Existing branch prices and availability are preserved. New items are added as unavailable until the branch enables them."))
        .appendTo(page.main);

    page.set_primary_action(__("Synchronize"), () => {
        const values = page.get_form_values();
        if (!values || !values.source_menu || !values.target_menu) {
            frappe.msgprint(__("Choose a source menu and a target menu."));
            return;
        }
        frappe.confirm(
            __("Synchronize shared item details to the target menu? Existing prices and availability will be preserved."),
            () => frappe.call({
                method: "ury_enterprise.api.menu.sync_menu",
                args: values,
                freeze: true,
                callback(response) {
                    const result = response.message;
                    if (result) {
                        frappe.msgprint(
                            __("Added: {0}; updated: {1}; unchanged: {2}. New items are unavailable until enabled.", [
                                result.added, result.updated, result.unchanged,
                            ])
                        );
                    }
                },
            })
        );
    });
};
