# URY Enterprise

An independent Frappe application for URY v16. This initial increment adds a
Desk page for distributing shared menu details between two menus in branches
of the same company. It does not replace URY POS, menus, or price lists.

Existing target menu prices, availability and target-only items are preserved.
New items copy the source price, subject to URY's own validation, but remain
unavailable until enabled by the branch. Saving the target URY Menu invokes
URY's existing price-list synchronization, which deletes and recreates Item
Price records for that menu. Sites with additional data on those Item Price
records must test this behavior before use.

The caller must have URY manager access, read the source menu and both branches,
write the target menu, and be assigned to both branches. Administrator and
System Manager follow URY's existing branch-access convention. Both branches
must belong to the same company.

## Installation

Install on a test Frappe/ERPNext v16 site with URY v16 already installed.
After making this application available to the bench, run:

```
bench --site SITE install-app ury_enterprise
bench --site SITE migrate
```

In Desk, open `/app/ury-menu-distribution`, select source and target menus,
and confirm the synchronization. Review target prices and enable the new
items before selling them. This increment has not been validated in a running
Frappe bench and must not be used in production until integration testing.

The source code of this extension is offered under AGPL-3.0-only:
https://www.gnu.org/licenses/agpl-3.0.html. This does not change URY's license.
