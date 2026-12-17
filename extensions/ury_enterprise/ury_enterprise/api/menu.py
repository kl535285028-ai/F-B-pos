import frappe
from frappe import _

from ury.ury.report_api.utils import require_manager, user_has_branch_access


def _items_by_code(menu):
    items = {}
    for row in menu.get("items") or []:
        code = row.get("item")
        if not code:
            frappe.throw(_("Menu items must have an item code."), frappe.ValidationError)
        if code in items:
            frappe.throw(_("A menu cannot contain the same item more than once for synchronization."), frappe.ValidationError)
        items[code] = row
    return items


def _check_branch_access(branch):
    if not branch:
        frappe.throw(_("Both menus must belong to a branch."), frappe.ValidationError)
    branch_doc = frappe.get_doc("Branch", branch)
    branch_doc.check_permission("read")
    if not user_has_branch_access(frappe.session.user, branch):
        frappe.throw(_("You do not have access to both branches."), frappe.PermissionError)
    company = branch_doc.get("company")
    if not company:
        frappe.throw(_("Both branches must have a company."), frappe.ValidationError)
    return company


@frappe.whitelist(methods=["POST"])
def sync_menu(source_menu, target_menu):
    """Copy shared menu metadata without changing existing branch prices or availability."""
    require_manager()
    if not source_menu or not target_menu or source_menu == target_menu:
        frappe.throw(_("Choose two different menus."), frappe.ValidationError)

    source = frappe.get_doc("URY Menu", source_menu)
    source.check_permission("read")
    target = frappe.get_doc("URY Menu", target_menu)
    target.check_permission("write")

    source_company = _check_branch_access(source.get("branch"))
    target_company = _check_branch_access(target.get("branch"))
    if source_company != target_company:
        frappe.throw(_("The menus must belong to branches in the same company."), frappe.ValidationError)
    frappe.get_doc("Company", source_company).check_permission("read")

    source_items = _items_by_code(source)
    target_items = _items_by_code(target)
    if not source_items:
        frappe.throw(_("The source menu has no items."), frappe.ValidationError)

    added = updated = unchanged = 0
    for code, source_row in source_items.items():
        target_row = target_items.get(code)
        if not target_row:
            target.append(
                "items",
                {
                    "item": code,
                    "item_name": source_row.get("item_name"),
                    "course": source_row.get("course"),
                    "course_icon": source_row.get("course_icon"),
                    "rate": source_row.get("rate"),
                    "special_dish": source_row.get("special_dish"),
                    "disabled": 1,
                },
            )
            added += 1
            continue

        changes = {
            field: source_row.get(field)
            for field in ("item_name", "course", "course_icon")
            if target_row.get(field) != source_row.get(field)
        }
        if changes:
            target_row.update(changes)
            updated += 1
        else:
            unchanged += 1

    if added or updated:
        target.save()

    return {"added": added, "updated": updated, "unchanged": unchanged}
