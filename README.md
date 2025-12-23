PolygonMigration is a Django-based web application designed to facilitate the migration of programming problems and their test cases from the [Polygon](https://polygon.codeforces.com/) platform to a local database and Google Cloud Storage (GCS). It provides a user-friendly interface for staff users to fetch, review, tag, and migrate problems, as well as manage test cases and metadata.

## Features

- **Problem Fetching:** Fetch problem details (statement, input/output formats, notes, etc.) from Polygon using its API.
- **Data Parsing:** Automatically parse `problem.html` content to extract structured data.
- **Database Migration:** Create or update problem entries in the local PostgreSQL database, including metadata like difficulty, tags, time/memory limits, and custom checkers.
- **Test Case Management:** Fetch test cases from Polygon, cache them in Redis for performance, and migrate them to the local database.
- **Google Cloud Storage:** Upload test cases to Google Cloud Storage for scalable storage and retrieval.
- **Custom Checkers:** Detect, compile, and upload custom checkers (e.g., C++ files) to GCS.
- **Tagging System:** Searchable, multi-select tagging system for organizing problems.
- **User Interface:** Clean, responsive UI built with Bootstrap 5.

## Prerequisites

- Python 3.8+
- PostgreSQL
- Redis
- [Polygon account](https://polygon.codeforces.com/) with API access
- [Google Cloud Platform account](https://console.cloud.google.com/) with a GCS bucket and service account credentials

## Setup

1. **Clone the repository:**
   ```bash
   git clone <repository-url>
   cd PolygonMigration
   ```

2. **Create a virtual environment:**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirement.txt
   ```

4. **Set up environment variables:**
   Create a `.env` file in the `PolygonMigration/` directory (same level as `manage.py`) with the following content:

   ```env
   # Django
   SECRET_KEY=your-secret-key
   DEBUG=True
   ALLOWED_HOSTS=localhost,127.0.0.1

   # Database
   DB_NAME=your_db_name
   DB_USER=your_db_user
   DB_PASSWORD=your_db_password
   DB_HOST=localhost
   DB_PORT=5432

   # Polygon API
   POLYGON_API_KEY=your-polygon-api-key
   POLYGON_API_SECRET=your-polygon-api-secret

   # Google Cloud Storage
   GOOGLE_APPLICATION_CREDENTIALS=/path/to/your/service-account-key.json
   GCS_BUCKET_NAME=your-gcs-bucket-name

   # Redis
   REDIS_HOST=localhost
   REDIS_PORT=6379
   REDIS_PASSWORD=  # Optional
   REDIS_SSL=False

   # Custom Checker (Optional)
   CUSTOM_CHECKER_DIR=/tmp/custom_checkers  # Directory for compiling checkers
   ```

5. **Apply migrations:**
   ```bash
   python manage.py makemigrations
   python manage.py migrate
   ```

6. **Create a superuser:**
   ```bash
   python manage.py createsuperuser
   ```

7. **Run the development server:**
   ```bash
   python manage.py runserver
   ```

## Usage

1. Log in with your superuser credentials at `/users/login/`.
2. Enter a Polygon Problem ID (e.g., from the Polygon URL) in the input field.
3. Click **Fetch Problem** to retrieve data.
4. Review the fetched details, select difficulty, and add tags.
5. **Migrate to Database:** Click "Create/Update problem in Database" to save metadata.
6. **Migrate Test Cases:** Optionally, migrate test cases to the database and/or Google Cloud Storage.

## API Integration

The application uses the `PolygonAPI` class to interact with Polygon. It handles authentication (generating `apiSig`), fetching packages, and retrieving test cases.

## Configuration

| Variable | Description |
|----------|-------------|
| POLYGON_API_KEY | Your Polygon API key |
| POLYGON_API_SECRET | Your Polygon API secret |
| GOOGLE_APPLICATION_CREDENTIALS | Path to GCS service account JSON key |
| GCS_BUCKET_NAME | Name of the GCS bucket |
| REDIS_HOST | Redis server host |
