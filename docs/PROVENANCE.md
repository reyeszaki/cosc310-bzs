# AI Use and Provenance

## PR #45 review follow-up

- **Artifact:** Menu route descriptions, positive URL-ID validation, regression tests and menu API wording.
- **Label:** AI-GENERATED
- **AI tool:** OpenAI Codex
- **Purpose:** Address Shawn's request to restore route descriptions and keep positive item-ID validation.
- **Influence:** Codex added the route documentation and FastAPI Path checks, with tests for zero/negative IDs and the OpenAPI descriptions.
- **Validation:** All 41 tests passed on the PR #45 branch. The existing TestClient deprecation warning remains.

## M0 foundation

- **Student(s):** Jean Zachary Reyes
- **Artifact:** My contributions to the M0 backend foundation and project setup, identified by the `foundation-gate` tag.
- **Label:** AI-ASSISTED
- **AI tool:** Not recorded for M0.
- **Purpose:** Get guidance while completing my M0 work.
- **Influence:** I wrote the final work myself and used AI for ideas or guidance. This entry records my AI use, not the other team members' work.
- **Validation:** M0 included pytest checks for health, restaurant listing, isolated JSON repository reads, and an invalid endpoint. Historical test-run results are not recorded in this entry.
- **Version:** [`foundation-gate`](https://github.com/reyeszaki/cosc310-bzs/tree/foundation-gate)

## M1 menu implementation

- **Student(s):** Jean Zachary Reyes
- **Artifact:** Menu schemas, routes, service, repository, demo menu data, tests, and API documentation in PR #30.
- **Label:** AI-GENERATED
- **AI tool:** OpenAI Codex
- **Purpose:** Help build menu viewing, category filtering, and menu item management.
- **Influence:** I used generated code, tests, and documentation for menu viewing/filtering, item management, validation, and JSON persistence.
- **Validation:** The menu work passed 37 tests after its follow-up checks, including separate-process persistence and failed-write protection.
- **PR:** [#30](https://github.com/reyeszaki/cosc310-bzs/pull/30)

## M1 documentation

- **Student(s):** Jean Zachary Reyes
- **Artifact:** `README.md` and `docs/PROVENANCE.md` in PR #37.
- **Label:** AI-GENERATED
- **AI tool:** OpenAI Codex
- **Purpose:** Finish the M1 setup, API, testing, and submission documentation.
- **Influence:** I used AI-generated documentation and then asked for shorter wording. The application code, additional tests, and CI changes initially proposed in this PR were reverted because they changed other members' parts. Only the README and this provenance update remain in the PR.
- **Validation:** The documentation was checked against the restored routes, frontend, tests, and workflow. The original suite has 49 tests. Earlier 70-test and browser results were for the removed implementation and do not establish that the restored code passes those checks.
- **PR:** [#37](https://github.com/reyeszaki/cosc310-bzs/pull/37)

## Part B create, update, delete restaurant - 2026-10-15

- **Student(s):** Keyan Sharifpour
- **Artifact:** Restaurant GET/POST/PUT/DELETE handling in `app/api/routers/restaurant_routers.py`, `app/services/restaurant_service.py`, `app/repository/restaurant_repo.py`, `app/schema/restaurant_schema.py`, and tests in `tests/test_restaraunts.py`.
- **Label:** AI-ASSISTED
- **AI tool:** OpenAI Codex and PyCharm code-completion suggestions.
- **Purpose:** Implement returning, creating, updating, and deleting restaurant data, with tests for successful and invalid requests.
- **Influence:** I used Codex guidance and PyCharm code-completion suggestions while developing the functions and tests. The implementation follows user â†’ route â†’ service â†’ repository â†’ JSON storage.
- **Validation:** I reviewed the code, tested the FastAPI endpoints locally, and ran pytest checks for successful requests and invalid input. All tests passed on my local machine.
- **PRs:** [#32](https://github.com/reyeszaki/cosc310-bzs/pull/32), [#40](https://github.com/reyeszaki/cosc310-bzs/pull/40).

## M1 frontend and API documentation

- **Student(s):** Shawn Goh
- **Artifact:** static/index.html, static/app.js, app/main.py, .github/workflows/pytest.yml, and docs/restaurant-api.md
- **Label:** AI-GENERATED
- **AI tool:** Google Gemini
- **Purpose:** Build frontend user portal, configure static file mounting, set up the GitHub Actions CI workflow, and write the restaurant API documentation.
- **Influence:** Used and adapted the generated HTML/JS client code, CI configuration YAML, FastAPI static file mounting, and API documentation.
- **Validation:** Tested the web server locally using Uvicorn, verified frontend-to-backend API communication across all routes, confirmed local pytest suite execution, and verified green CI builds on GitHub Actions. All code is read and reviewed before use.
- **PR:** #34


## Part A restaurant list, search and filter - 2026-10-15

- **Student(s):** Beab Girma
- **Artifact:** `app/services/restaurant_service.py` (`search_restaurants`), `app/api/routers/restaurant_routers.py` (`get_restaurants` query parameters), and the search/filter tests in `tests/test_restaraunts.py`.
- **Label:** AI-GENERATED
- **AI tool:** Claude
- **Purpose:** Add `?search=`, `?cuisine=` and `?is_open=` filtering to `GET /restaurants` (US-17, #29).
- **Influence:** I used Claude as a coach for the layered design, test-driven development and test isolation. I wrote the first search test and the guard clause; Claude generated the final filter method, the router query-parameter change and the search/filter test block, which I reviewed and adapted.
- **Validation:** 14 tests passed locally and in GitHub Actions. I manually tested each filter in `/docs`, including `?is_open=maybe` returning 422. I can explain every line.
- **PR:** [#33](https://github.com/reyeszaki/cosc310-bzs/pull/33)

## Part C simplification â€” 2026-10-23

- **Student(s):** Jean Zachary Reyes
- **Artifact:** Menu router, service, repository, schemas, `tests/test_menus.py`, the menu update request in `static/app.js`, `docs/menu-api.md`, and the README menu/testing sections.
- **Label:** AI-GENERATED
- **AI tool:** OpenAI Codex
- **Purpose:** Make my menu section easier to follow and explain using the same style as the restaurant code.
- **Influence:** I asked Codex to replace PATCH with full-item PUT updates, use plain routes and loops, simplify JSON storage, and rewrite the tests in the restaurant-test style. The frontend menu request and documentation were updated to match. Restaurant code was not changed.
- **Validation:** The local suite passed 39 tests. Tests use temporary menu data and cover CRUD operations, categories, input errors, ownership, and reading saved changes through new repository objects.
- **Tradeoff:** Simple JSON writes replace the previous lock and atomic replacement. This is easier to explain but does not protect against overlapping edits or an interrupted write.

## Team contributions

Each member should record their own AI use. Work written by a student using AI only for ideas or guidance belongs under AI-ASSISTED; generated code or text used in the project belongs under AI-GENERATED.


## M2 customer accounts and authentication 

- **Student(s):** Beab Girma Yifrashewa
- **Artifact:** `app/schema/users_schema.py`, `app/repository/users_repo.py`, `app/services/users_service.py`, `app/api/dependencies.py`, `app/api/routers/users_routers.py`, `app/main.py`, `data/users.json`, and `tests/test_users.py`.
- **Label:** AI-ASSISTED
- **AI tool:** Claude (Anthropic)
- **Purpose:** Implement sign up, login/logout, profile and address update, account deactivation, and backend authentication and role checks.
- **Influence:** I wrote the schemas, repository, and password hashing myself with step-by-step guidance from Claude. Claude generated the `UpdateUser` validator, `verify_password`, the `UserService` class, `dependencies.py`, the account routes, and the test file. I reviewed and adjusted all of it.
- **Validation:** Tested all account endpoints manually in `/docs` (201, 409, 401, 403, 422 cases, logout, deactivation, restart persistence). Added 5 pytest tests (repository persistence, API auth, role check, multi-subsystem flow, regression); full suite passes 58/58 locally and in CI.
- **PR:** [#88](https://github.com/reyeszaki/cosc310-bzs/pull/88)
## Checkout and orders

- **Student(s):** Jean Zachary Reyes and Shawn Goh.
- **Contributions (team-provided):** Shawn (@sgoh01): orders. Jean (@reyeszaki): checkout and integration.
- **Artifact:** Order schema, repository/service, checkout service, authenticated routes, tests, documentation and cart price conversion.
- **Label:** AI-ASSISTED
- **AI tool:** OpenAI Codex.
- **Influence:** We used Codex to help us implement the feature step by step. We reviewed the code, followed along with the implementation, and made minor changes ourselves to keep it simple and consistent with what we have.
- **Validation:** All 54 pytest tests passed, including 8 new checkout/order tests.
- **Limitations:** Backend only. Separate order/cart writes are not transactional. Concurrent checkout and retry protection are not implemented.


## Customer frontend integration

- **Student(s):** Jean Zachary Reyes.
- **Artifact:** Customer account/cart/order interface in static/index.html, static/customer.js, the menu Add to Cart button, and related documentation.
- **Label:** AI-ASSISTED (development workflow)
- **AI tool:** OpenAI Codex.
- **Influence:** I used Codex to help connect the customer pages to our API. It generated the draft JavaScript, HTML changes and documentation. I tested the customer flow in the browser and confirmed it worked.
- **Validation:** All 58 pytest tests passed. Browser checks with temporary data covered signing in, editing the cart, placing an order, viewing orders and signing out. A full server restart was not tested.
- **Limitations:** Owner/admin permissions and protection against repeated or simultaneous checkouts still need work.

## Restaurant and menu permissions

- **Student(s):** Jean Zachary Reyes.
- **Artifact:** Restaurant/menu permission checks, owner assignment, management controls and requests in the frontend, tests and documentation.
- **Label:** AI-ASSISTED (development workflow)
- **AI tool:** OpenAI Codex.
- **Influence:** I asked Codex to connect the existing account roles to restaurant/menu management. It generated the draft changes, tests and documentation.
- **Validation:** All 66 pytest tests passed locally, including 8 new access tests. Chrome checks with temporary data passed customer restrictions, owner edits and admin owner assignment. A full server restart was not tested.
- **Limitations:** There is no public role-promotion endpoint or complete admin user-management dashboard. The demo account setup is now supplied by PR #100.


## Management permissions reconciliation with main

- **Student:** Jean Zachary Reyes.
- **Label:** AI-ASSISTED.
- **AI tool:** OpenAI Codex.
- **Influence:** Codex helped reconcile PR #94 with main after PR #100, keep the existing demo seed setup, assign the demo restaurant, update the setup notes, and check management access.
- **Validation:** All 90 pytest tests passed locally. Chrome checks with temporary data covered the shipped owner editing its restaurant and menu, customer and driver restrictions, admin ownership assignment, customer checkout, and session restoration after a page reload. JavaScript syntax and diff checks passed. Docker and a full server restart were not tested.

## M3 checkout recovery

- **Student:** Jean Zachary Reyes. Related story: [#60](https://github.com/reyeszaki/cosc310-bzs/issues/60).
- **Artifact:** Checkout retry recovery, cart and order write coordination, customer retry handling, regression tests, and checkout documentation.
- **Label:** AI-ASSISTED
- **AI tool:** OpenAI Codex.
- **Influence:** Codex drafted the checkout changes, tests, and documentation. During final review, Codex reproduced a stale retry against a replacement cart. Jean approved sending the displayed cart ID with checkout, and Codex implemented and tested that change.
- **Validation:** Codex ran the focused checkout and cart tests, the complete pytest suite, and a JavaScript syntax check. The pytest tests use temporary checkout data.


## M3 restaurant names in order history

- **Student:** Jean Zachary Reyes. Related story: [#71](https://github.com/reyeszaki/cosc310-bzs/issues/71).
- **Artifact:** Restaurant name snapshot at checkout, order history display, and regression tests for renamed and removed restaurants and older orders.
- **Label:** AI-ASSISTED
- **AI tool:** OpenAI Codex.
- **Influence:** Codex drafted the implementation, tests, and documentation after Jean approved the task.
- **Validation:** Codex ran the focused checkout tests, the full pytest suite, and checked the name and ID fallback in the order card renderer.

## PR #102 review fixes

- **Student:** Jean Zachary Reyes.
- **Label:** AI-ASSISTED.
- **AI tool:** OpenAI Codex.
- **Influence:** Codex reviewed the checkout changes against main, corrected legacy cart IDs and validation timing, added locking around order reads, and drafted the regression tests and updated notes.
- **Validation:** All 107 pytest tests passed, including 15 new regression cases. JavaScript checks covered empty-cart controls and keeping the original checkout ID for a retry. Data files were checked before and after testing and still match main. A full browser walkthrough and Windows testing were not run for these fixes.

## PR #102 main conflict resolution

- **Label:** AI-ASSISTED.
- **AI tool:** OpenAI Codex.
- **Influence:** Codex combined the management-control and checkout-state reset changes and retained both sets of provenance notes after PR #94 merged. Main's password-change work was kept unchanged.
- **Validation:** All 130 tests passed. Chrome checks with temporary data covered owner edits, customer/driver restrictions, admin assignment, customer checkout, logout, and session restoration. Checkout retry JavaScript checks passed. Docker still starts one Uvicorn worker.

## M3 delivery management

- **Student:** Shawn James Goh.
- **Label:** AI-ASSISTED.
- **AI tool:** Gemini.
- **Influence:** Gemini drafted the delivery Pydantic schemas (`app/schema/delivery_schema.py`), thread-safe JSON repository (`app/repository/delivery_repo.py`), service-layer state machine and order status synchronization (`app/services/delivery_service.py`), FastAPI router endpoints (`app/api/routers/delivery_routers.py`), and user-story-aligned pytest suite (`tests/test_delivery.py`). Shawn integrated the router into `app/main.py` and executed local verification against the repository.
- **Validation:** All delivery tests in `tests/test_delivery.py` and the full pytest suite passed locally, covering US-24 through US-28, NFR-2 role/ownership scoping, concurrent delivery creation, atomic JSON persistence, and strict schema validation.

## M3 reporting: order counts

- **Student:** Jean Zachary Reyes.
- **Label:** AI-ASSISTED.
- **AI tool:** OpenAI Codex.
- **Influence:** Codex drafted the order-count service, response model, admin endpoint, frontend controls, tests and reporting notes. The implementation reuses the existing order repository and authentication dependencies.
- **Validation:** All 16 reporting tests and all 109 tests in the complete suite passed. Chrome checks with temporary data covered admin access, displayed counts, empty results, request errors, session restoration, logout and customer rejection. JavaScript syntax and diff checks passed. Committed data was unchanged. Docker images were inspected but not built for this step.


## M3 reporting: restaurant revenue

- **Student:** Jean Zachary Reyes.
- **Label:** AI-ASSISTED.
- **AI tool:** OpenAI Codex.
- **Influence:** After Jean reviewed the order-count report, Codex drafted the revenue calculation, response model, admin endpoint, frontend display and separate regression tests. Revenue uses saved totals from delivered orders and does not query current menu prices.
- **Validation:** The reporting suite has 38 passing cases, including 22 revenue cases. All 131 tests in the complete suite passed. Chrome checks with temporary data covered delivered-only revenue, currency formatting, missing-name fallback, empty results, request errors, logout clearing and customer rejection. Committed data remained unchanged. Docker images were not built in this step.


## M3 reporting: most-ordered items

- **Student:** Jean Zachary Reyes.
- **Label:** AI-ASSISTED.
- **AI tool:** OpenAI Codex.
- **Influence:** After Jean approved continuing, Codex drafted the item-popularity report, response model, admin endpoint, frontend display and separate regression tests. The report uses delivered item quantities and saved names, with ties ordered by restaurant and item IDs.
- **Validation:** All 61 reporting cases passed, including 23 new popularity cases, and all 154 tests passed in the complete suite. Chrome checks with temporary data covered all three reports, quantities, sorting, ties, historical labels, empty/error results, access controls, session restoration and logout clearing. JavaScript syntax and diff checks passed. Data files were unchanged. Docker was unavailable, so no image build was run.


## Reporting integration after checkout recovery merged

- **Label:** AI-ASSISTED.
- **AI tool:** OpenAI Codex.
- **Influence:** Codex retained both provenance histories when updating from main and corrected the revenue integration test to compare against the restaurant name saved by checkout. The missing-name fallback test remains separate.
- **Validation:** All 191 tests passed. JavaScript syntax checks passed, and Chrome checks with temporary data covered all three reports, empty/error results, access restrictions, session restoration and logout. Application data remained unchanged.

## M3 order lifecycle

- **Student:** Keyan Sharifpour.
- **Artifact:** Order status transitions and customer cancellation in PR [#104](https://github.com/reyeszaki/cosc310-bzs/pull/104).
- **Label:** AI-ASSISTED.
- **AI tool:** OpenAI Codex.
- **Purpose:** Move orders from Placed to Preparing and Ready, and allow customers to cancel their own eligible orders.
- **Influence:** Codex helped draft the transition rules and expected-status check used to reject changes based on an outdated order state.

## PR #104 integration fixes

- **Student:** Jean Zachary Reyes.
- **Label:** AI-ASSISTED.
- **AI tool:** OpenAI Codex.
- **Influence:** Codex helped merge main, apply the three supplied replacement files, preserve checkout and management changes, and add lifecycle and delivery integration tests. Keyan's original lifecycle work and Shawn's delivery implementation were retained.
- **Validation:** All 176 tests passed, including 16 new lifecycle cases using temporary accounts and JSON files. They cover transitions, cancellation ownership, stale status checks, and a checkout-to-delivery workflow. JavaScript syntax checks passed, no conflict markers remain, and committed data stayed unchanged.

## Reporting integration after delivery merged

- **Student:** Jean Zachary Reyes.
- **Label:** AI-ASSISTED.
- **AI tool:** OpenAI Codex.
- **Influence:** Codex helped update reporting from main and resolve router registration and provenance conflicts. Both delivery and reporting routes were kept; report calculations were unchanged.
- **Validation:** All 221 tests passed with delivery included. JavaScript syntax and diff checks passed, and committed data stayed unchanged.

## M3 authentication and authorization review

- **Student:** Jean Zachary Reyes.
- **Label:** AI-ASSISTED.
- **AI tool:** OpenAI Codex.
- **Influence:** Codex helped audit the existing roles and open M3 PRs, add the owner/admin incoming-order view, fix management-session cleanup, document access errors, and draft focused permission tests. Existing login, checkout recovery and ownership checks were reused.
- **Validation:** All 160 pytest cases passed, including 30 new authorization cases using temporary data. Browser checks with copies of the demo data covered all four roles, restaurant order access, session restoration and logout. JavaScript syntax and diff checks passed; committed data stayed unchanged. Docker was unavailable. Order lifecycle, reporting and delivery still need a final access check after their open PRs merge.

## Authorization integration after delivery merged

- **Student:** Jean Zachary Reyes.
- **Label:** AI-ASSISTED.
- **AI tool:** OpenAI Codex.
- **Influence:** Codex helped reconcile the restaurant router and provenance notes with main. Incoming orders reuse the shared restaurant service, and the audit now records delivery as merged. Existing lifecycle and delivery behavior was preserved.
- **Validation:** All 190 tests passed with delivery included. JavaScript syntax checks passed, and committed data stayed unchanged.

## Authorization integration after lifecycle and reporting merged

- **Student:** Jean Zachary Reyes.
- **Label:** AI-ASSISTED.
- **AI tool:** OpenAI Codex.
- **Influence:** Codex helped update PR #107 from main after #104 and #105 merged. The restaurant router keeps owner order access and the shared service. Provenance notes for lifecycle, delivery, reporting and authorization were retained together, and the access audit was updated.
- **Validation:** All 267 tests passed on the updated branch. JavaScript syntax and diff checks passed, no conflict markers remain, and committed data stayed unchanged.
