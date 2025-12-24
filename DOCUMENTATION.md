# Polygon Migration Tool Documentation

This document provides a comprehensive overview of the Polygon Migration Tool, detailing user flows, data models, and external integrations.

## 2.1 User Flows

### 1. User Login
**Trigger:** User accesses the `/users/login/` page or is redirected there when trying to access protected views. The user enters their email and password and clicks the "Login" button.

**Data Sent:**
- `email`: User's email address.
- `password`: User's password.
- `csrfmiddlewaretoken`: CSRF protection token.

**Processing:**
1.  **Authentication:** The backend `login_view` uses Django's `authenticate` function to verify credentials.
2.  **Staff Check:** If authentication succeeds, the system checks if `user.is_staff` is `True`.
3.  **Session Creation:** If authorized, `django.contrib.auth.login` creates a user session.
4.  **Redirection:** The user is redirected to the main dashboard (`problems:index`). If authentication fails or the user is not staff, an error message is displayed.

**External APIs:** None.

**Database Operations:**
-   Query `User` table to find the user by email.
-   Update user's last login timestamp.

**User Result:**
-   **Success:** Redirected to the Problem Migration Dashboard.
-   **Failure:** Stays on login page with an error message (e.g., "Invalid email or password" or "You do not have staff access").

---

### 2. Fetch Problem from Polygon
**Trigger:** On the dashboard, the user enters a Polygon Problem ID (e.g., `12345`) and clicks "Fetch / Refresh".

**Data Sent:**
-   `problem_id`: The ID of the problem on Polygon.
-   `csrfmiddlewaretoken`

**Processing:**
1.  **API Initialization:** `PolygonAPI` class is initialized with API credentials.
2.  **Fetch Info:** Calls `problem.info` to get basic metadata (name, limits).
3.  **Download Package:** Calls `problem.packages` to find the latest 'standard' package, then downloads it via `problem.package`.
4.  **Extraction & Parsing:** The ZIP package is extracted to a temp directory. `problem.html` is parsed using `lxml` to extract the Legend, Input/Output formats, and Notes.
5.  **Fetch Test Cases:** Calls `problem.tests` to get the list of tests. It then iterates through them, calling `problem.testInput` and `problem.testAnswer` for each to get the full data.
6.  **Caching:** Fetched test cases are stored in Redis (expiry 30 mins) to speed up subsequent operations.
7.  **Custom Checker:** Checks for a custom checker via `problem.checker` and fetches details if present.

**External APIs:**
-   `https://polygon.codeforces.com/api/problem.info`
-   `https://polygon.codeforces.com/api/problem.packages`
-   `https://polygon.codeforces.com/api/problem.package` (binary download)
-   `https://polygon.codeforces.com/api/problem.tests`
-   `https://polygon.codeforces.com/api/problem.testInput`
-   `https://polygon.codeforces.com/api/problem.testAnswer`
-   `https://polygon.codeforces.com/api/problem.checker`

**Database/Storage Operations:**
-   **Redis:** `SET` operations to cache test cases. Key pattern: `polygon_migration_test_cases_{id}_*`.

**User Result:**
-   The page reloads displaying the fetched problem details (Title, Legend, Constraints, Limits) and a preview of the test cases.
-   Input fields for Difficulty and Tags become available for the next steps.

---

### 3. Migrate Problem to Database
**Trigger:** User selects a "Difficulty", adds "Tags", ensures "Migrate to DB" checkbox is checked, and clicks "Migrate".

**Data Sent:**
-   `problem_id`: Polygon ID.
-   `difficulty`: Selected difficulty (easy/medium/hard).
-   `tags`: List of selected tag names.
-   `new_tag`: Optional new tag to create.
-   `migrate_to_db`: "on"

**Processing:**
1.  **Validation:** Checks if `difficulty` is selected.
2.  **DB Lookup:** Checks if a `Problem` with this `polygon_id` already exists.
3.  **Create/Update:**
    -   If exists: Updates fields (title, slug, statement, limits, etc.).
    -   If new: Creates a new `Problem` record.
4.  **Tag Association:** Clears existing tags and adds the selected/new `ProblemTags` to the `Problem.extra_tags` Many-to-Many field.
5.  **Sample Tests:** filters cached test cases for `is_sample=True`. Creates or updates `SampleTestCase` records associated with the problem.

**External APIs:**
-   May fetch solutions via `problem.solutions` and `problem.viewSolution` to associate a main solution if available.

**Database Operations:**
-   `SELECT`, `INSERT`, or `UPDATE` on `Problem` table.
-   `SELECT`, `INSERT` on `ProblemTag` table.
-   `INSERT` into `problems_problem_extratags` (junction table).
-   `INSERT` or `UPDATE` on `SampleTestCase` table.

**User Result:**
-   Success message: "Problem '{title}' updated/created in database successfully."
-   The "Database Status" section on the UI updates to show the problem is now linked.

---

### 4. Migrate Test Cases to Database
**Trigger:** User checks "Migrate Test Cases to DB" (often combined with problem migration) and clicks "Migrate".

**Data Sent:**
-   `problem_id`
-   `migrate_test_cases_to_db`: "on"

**Processing:**
1.  **Prerequisite Check:** Verifies the `Problem` exists in the local DB.
2.  **Retrieve Data:** Fetches full test cases from Redis cache (or falls back to Polygon API if cache expired).
3.  **Storage:** Iterates through test cases. For each case:
    -   Truncates Input and Output to 260 characters (to avoid bloating the DB with massive tests).
    -   Creates or Updates `ProblemTestCase` records linked to the `Problem`.

**External APIs:**
-   Polygon API (only if Redis cache miss).

**Database Operations:**
-   `INSERT` or `UPDATE` on `ProblemTestCase` table.

**User Result:**
-   Success message: "Test cases description migrated to database Successfully."
-   These records are primarily for display/preview in the main application, not for judging (which uses Cloud Storage).

---

### 5. Migrate Test Cases to Cloud Storage
**Trigger:** User checks "Migrate Test Cases to GCS" and clicks "Migrate".

**Data Sent:**
-   `problem_id`
-   `migrate_to_gcs`: "on"

**Processing:**
1.  **Prerequisite Check:** Verifies `Problem` exists in DB to get the database PK (used for folder naming).
2.  **Retrieve Data:** Fetches full test cases from Redis/Polygon.
3.  **Cleanup:** calls `blob_manager.empty_blob` to delete existing files for this problem in the bucket.
4.  **Upload:**
    -   Iterates through all valid test cases.
    -   Uploads Input to `test_cases/{db_id}/{index}`.
    -   Uploads Output to `test_cases/{db_id}/{index}.a`.
5.  **Custom Checker:**
    -   If a custom checker exists, fetches the source code (`.cpp`).
    -   Compiles it using `g++` (if configured/available) or uses source.
    -   Uploads the binary/source to `test_cases/{db_id}/custom_checker`.

**External APIs:**
-   **Google Cloud Storage JSON API**: Authenticates via Service Account and performs `upload_from_string` and `delete` operations.

**Database Operations:**
-   None directly (uses DB ID for naming).

**User Result:**
-   Success message: "Test cases migrated to Google Cloud Storage successfully."

---

## 2.3 Data Models

### Problem (`problems.Problem`)
The core model storing problem metadata.

| Field | Type | Description |
| :--- | :--- | :--- |
| `id` | AutoField | Primary Key (used for GCS folder naming). |
| `polygon_id` | CharField | Unique ID from Polygon (e.g., "12345"). |
| `title` | CharField | Problem title. |
| `slug` | SlugField | URL-friendly identifier. |
| `difficulty` | CharField | Choices: 'easy', 'medium', 'hard'. |
| `problem_statement` | TextField | HTML content of the problem legend. |
| `input_format` | TextField | HTML content of input spec. |
| `output_format` | TextField | HTML content of output spec. |
| `constraints` | TextField | HTML/Text constraints. |
| `time_limit` | FloatField | Execution time limit in ms. |
| `memory_limit` | IntegerField | Memory limit in MB. |
| `checker_type` | CharField | Type of checker (e.g., 'ncmp', 'custom'). |
| `test_case_count` | IntegerField | Total number of test cases. |
| `extra_tags` | ManyToMany | Relationship to `ProblemTag`. |

### ProblemTag (`problems.ProblemTag`)
Tags for categorizing problems (e.g., "dp", "graphs").

| Field | Type | Description |
| :--- | :--- | :--- |
| `tag_name` | CharField | Unique name of the tag. |

### SampleTestCase (`problems.SampleTestCase`)
Small examples shown to the user in the problem statement.

| Field | Type | Description |
| :--- | :--- | :--- |
| `problem` | ForeignKey | Links to `Problem`. |
| `input` | TextField | Input text. |
| `output` | TextField | Expected output text. |
| `order` | IntegerField | Display order. |

### ProblemTestCase (`problems.ProblemTestCase`)
Truncated/Preview versions of the full test suite, stored in DB for reference.

| Field | Type | Description |
| :--- | :--- | :--- |
| `problem` | ForeignKey | Links to `Problem`. |
| `input` | TextField | Truncated input (max ~260 chars). |
| `output` | TextField | Truncated output (max ~260 chars). |
| `is_sample` | BooleanField | Flag if it's a sample case. |
| `order` | IntegerField | Execution order. |

### User (`users.User`)
Custom user model extending `AbstractBaseUser`.

| Field | Type | Description |
| :--- | :--- | :--- |
| `email` | EmailField | Unique identifier (Username field). |
| `is_staff` | BooleanField | Must be true to access migration tool. |
| `college` | CharField | User's institution. |
| `codeforces_profile` | URLField | Link to CF profile. |
| `leetcode_profile` | URLField | Link to LeetCode profile. |

---

## 2.4 External Integrations

### Polygon API
Used to fetch all source material for problems.
-   **Base URL:** `https://polygon.codeforces.com/api/`
-   **Authentication:** Custom HMAC-SHA512 signature.
    -   Parameters are sorted and concatenated.
    -   Signature = `hash(random_prefix + '/' + method + '?' + params + '#' + secret)`
-   **Key Endpoints:**
    -   `problem.info`: Metadata.
    -   `problem.packages`: finding download IDs.
    -   `problem.package`: Downloading the ZIP archive (HTML/resources).
    -   `problem.tests`: Listing test indices.
    -   `problem.testInput` / `problem.testAnswer`: Fetching raw test data.

### Google Cloud Storage (GCS)
Used as the "Source of Truth" for the judge system's massive test case files.
-   **Library:** `google-cloud-storage` (Python client).
-   **Authentication:** Service Account JSON credentials (referenced via `GOOGLE_APPLICATION_CREDENTIALS` env var).
-   **Bucket Name:** Defined in `GCS_BUCKET_NAME` env var.
-   **File Structure:**
    -   Input File: `test_cases/{db_problem_id}/{test_index_02d}` (e.g., `test_cases/42/01`)
    -   Output File: `test_cases/{db_problem_id}/{test_index_02d}.a` (e.g., `test_cases/42/01.a`)
    -   Custom Checker: `test_cases/{db_problem_id}/custom_checker` (Binary or CPP source)
