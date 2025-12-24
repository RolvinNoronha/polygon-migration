# Issue Analysis & Edge Cases

## Issue Identification

### Product Issues (User-Facing)

1.  **High Priority: Stale Test Cases in Database (Data Integrity)**
    *   **Issue:** When re-migrating a problem after deleting test cases on Polygon, the deleted test cases remain in the local database. The system only updates existing records (by index) and creates new ones. It never deletes the "extra" old records.
    *   **Impact:** The database becomes inconsistent with Polygon/GCS. A problem might show 20 test cases in the UI when only 12 exist in the judging system.
    *   **Location:** `problems/views.py` (Database migration logic for `SampleTestCase` and `ProblemTestCase`).

2.  **Medium Priority: Duplicate Problem Titles Cause Crash (UX/Robustness)**
    *   **Issue:** The system generates a URL slug directly from the title (`slugify(title)`). The `Problem` model requires `slug` to be unique. If a user tries to migrate a second problem with the same title, the database raises an `IntegrityError`, causing the migration to fail.
    *   **Impact:** Users cannot migrate two problems with the same name (e.g., "Two Sum" and "Two Sum"). They receive a generic error message.
    *   **Location:** `problems/models.py` (Constraint) and `problems/views.py` (Slug generation).

3.  **Medium Priority: Synchronous Operation & Timeouts (UX/Performance)**
    *   **Issue:** Fetching data from Polygon (especially downloading ZIPs and fetching large test suites) and uploading to GCS happens synchronously within the HTTP request.
    *   **Impact:** The browser hangs while waiting. For large problems, this will likely hit the web server's timeout (e.g., Nginx/Gunicorn default 30-60s), resulting in a 504 Gateway Timeout error, even if the process is still running in the background.

4.  **Low Priority: No Difficulty Validation on GCS Migration (UX)**
    *   **Issue:** While "Migrate to DB" requires a difficulty selection, "Migrate Test Cases to GCS" relies on the problem already being in the DB. If the user flow is non-linear, they might encounter confusing states.

### Code Issues (Technical)

1.  **High Priority: Incomplete Rollback Logic (Data Consistency)**
    *   **Issue:** The `try...except` block in `problems/views.py` attempts to handle errors. While `transaction.atomic()` handles DB rollbacks, the manual compensation logic for GCS (commented out pseudo-code) and Redis is incomplete or theoretical.
    *   **Impact:** A failed migration could leave files in GCS that don't match the database state.

2.  **Medium Priority: Security - Hardcoded/Weak Secret Management**
    *   **Issue:** The `PolygonAPI` class uses `random` (not cryptographically secure) for generating API signature prefixes.
    *   **Location:** `problems/polygon_api.py`.

3.  **Medium Priority: Code Duplication**
    *   **Issue:** The logic for fetching test cases (checking Redis, falling back to API, storing in Redis) is repeated multiple times in `views.py` and `polygon_api.py`.
    *   **Impact:** Makes maintenance harder; fixing a bug in one place might miss the other.

4.  **Low Priority: Excessive Logging**
    *   **Issue:** The application logs large amounts of data (e.g., `parsed html_data`, full fetched lists) at `DEBUG` and `INFO` levels.
    *   **Impact:** This can bloat log files rapidly in production environments and potentially leak sensitive problem data into logs.

---

## Edge Case Analysis

### Question 1: Empty Sample Test Cases
**Scenario:** A Polygon problem has 0 sample test cases but 15 regular test cases. What happens when you migrate this problem?

**Answer:**
The system will **successfully migrate** the problem, but **potentially leave stale sample data**.
*   **Reasoning:** In `problems/views.py`, the code filters test cases where `is_sample` is True. If none exist, the `sample_tests` list is empty. The loop `for idx, test in enumerate(sample_tests):` simply does not execute.
*   **The Catch:** If the problem *previously* had sample test cases in the local database, they are **not deleted**. The code only *updates* existing records (by matching index `0, 1, 2...`) or *creates* new ones. It does not look for "extra" records to remove.
*   **Result:** If it's a fresh migration, 0 samples are created (Correct). If it's a re-migration of a problem that used to have samples, the old samples remain (Incorrect).

### Question 2: Test Case Count Reduction
**Scenario:** A problem is migrated with 20 test cases. Later, the problem setter removes 8 test cases on Polygon (now 12 remain). The problem is re-migrated. What happens?

**Answer:**
The database ends up with **corrupted/stale data**, while GCS is **correct**.
*   **Database (`ProblemTestCase`):** The view fetches the new 12 test cases. It iterates from index 0 to 11. It checks `existing_test_cases` (which has 20 items). It updates items 0-11 with the new data. The loop finishes. Items 12-19 are **left untouched** in the database.
    *   *Result:* The DB thinks the problem has 20 test cases (12 valid, 8 garbage/stale).
*   **Cloud Storage (GCS):** The `migrate_to_gcs` function in `polygon_api.py` calls `blob_manager.empty_blob(bucket_name, problem_id)`. This explicitly deletes *all* existing blobs for that problem before uploading the new ones.
    *   *Result:* GCS correctly contains only the 12 new test cases.
*   **System State:** Inconsistent. The UI will show 20 test cases, but the judge (using GCS) will likely only run 12.

### Question 3: Duplicate Problem Titles
**Scenario:** Two different Polygon problems have the exact same title: "Two Sum". You migrate the first one successfully. Then you try to migrate the second one. What happens?

**Answer:**
The migration **fails with an error**.
*   **Reasoning:**
    1.  The `Problem` model (`problems/models.py`) defines `slug = models.SlugField(unique=True, ...)`.
    2.  The view (`problems/views.py`) generates the slug using `slug = slugify(title)`.
    3.  For both problems, `slugify("Two Sum")` produces `"two-sum"`.
    4.  When `Problem.objects.create(...)` (or `save()`) is called for the second problem, the database enforces the `UNIQUE` constraint on the `slug` column.
    5.  This raises an `IntegrityError`.
    6.  The `try...except` block in the view catches this (as a generic `Exception`) and displays a failure message: "Migration failed and all changes have been rolled back."

### Question 4: Data Truncation
**Scenario:** When test cases are saved to the database via "Migrate Test Cases to DB", some data is intentionally discarded. What data is lost? Why might this cause problems?

**Answer:**
**Data Lost:** Any characters in the Input or Output beyond the **first 260 bytes**.
*   **Reasoning:** The code in `problems/views.py` explicitly executes:
    ```python
    truncated_input = input_data[:260]
    truncated_output = output_data[:260]
    ```
*   **Potential Problems:**
    1.  **Debugging Confusion:** If a developer or problem setter tries to debug a wrong answer by looking at the test case in the local database (or the app's UI), they will see an incomplete input/output. If the edge case trigger lies beyond byte 260, they won't see it.
    2.  **Incorrect Usage:** If any part of the system tries to use `ProblemTestCase` for *actual judging* (instead of GCS), the judge will receive partial inputs and fail correctly solved submissions (or crash).
    3.  **Sample Tests Exception:** Interestingly, this truncation applies to `ProblemTestCase` (the massive list), but **does not** appear to apply to `SampleTestCase` in the current code, meaning sample tests (which are shown to users) are preserved in full (which is good design).
