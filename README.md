# SWAYAM: AI-Powered Emergency Response & Disaster Management System

**SWAYAM** is an end-to-end emergency response and citizen safety platform designed to automate incident reporting, classify incident media using edge AI, dispatch nearest qualified volunteers, and coordinate relief operations in real time.

---

## System Architecture

The project consists of four interconnected subsystems:

1. **Backend Service (`backend/`)**:
   * Framework: FastAPI (Python 3.13) with asynchronous route handling and SQLAlchemy 2.0 ORM.
   * Database: PostgreSQL with Alembic schema migrations and relational models for users, credentials, volunteers, incidents, media, assignments, notifications, and audit logs.
   * AI/ML Engine: Production ONNX Runtime CPU inference classifier (`swayam_mobilenetv3_small.onnx`) and dynamic rule-based severity calculation.
   * Notifications: Dual notification pipeline supporting Firebase Cloud Messaging (FCM) push notifications and SMS alerting.

2. **Operations Dashboard (`dashboard/`)**:
   * Framework: React 19, TypeScript, Vite, Tailwind CSS, Lucide icons.
   * Capabilities: Real-time live incident monitoring, interactive casualty & severity breakdown, volunteer dispatcher console, status transitions, and audit trail logging.

3. **Citizen & Volunteer Mobile App (`mobile/`)**:
   * Framework: Flutter 3.x (Dart 3), supporting Android and Windows.
   * Capabilities: One-tap SOS emergency trigger with reverse geocoding, multi-class incident reporting with camera integration, live GPS tracking, volunteer accept/reject workflow, and turn-by-turn routing.

4. **Machine Learning Pipeline (`ml/`)**:
   * Architecture: MobileNetV3-Small fine-tuned across 4 canonical emergency classes: *Fire*, *Road Accident*, *Flood*, and *Other*.
   * Exports: ONNX float32 inference runtime and PyTorch checkpoint weights.
   * Evaluation: Full classification reports, confusion matrices, and training history logs.

---

## Test Records & Prototype Data Included

This bundle preserves all pre-existing test records, test datasets, and evaluation artifacts:

* **Database Backup (`backend/backups/swayam_db_backup.sql`)**:
  - Full relational PostgreSQL dump containing 22 incident records (Fire, Flood, Road Accidents, SOS alerts).
  - 6 registered test accounts (System Administrator, Volunteers, and Citizens).
  - Complete operational history including volunteer assignments, push notification logs, and SMS dispatches.
* **Incident Media Uploads (`backend/uploads/incidents/`)**:
  - Contains test image records associated with existing database incidents.
* **ML Test Dataset (`ml/data/dataset/test/`)**:
  - Test partition images categorized into `fire`, `road_accident`, `flood`, and `other` for evaluating inference performance.
* **ML Evaluation Reports (`ml/evaluation/`)**:
  - `test_metrics.json`, `classification_report.json`, `confusion_matrix.png`, and `training_history.png`.
* **Automated Test Suites**:
  - `backend/tests/`: 28 unit and integration test suites covering authentication, incident lifecycle, volunteer matching, push, and SMS.
  - `mobile/test/`: 28 widget, service, and live backend integration tests.
  - `ml/tests/`: Dataset preparation, training loop, and ONNX export validation tests.

---

## Default Prototype Credentials

| Role | Name | Phone Number | Email | Password |
| :--- | :--- | :--- | :--- | :--- |
| **Administrator** | System Commander | `+919999900001` | `admin@swayam.org` | `AdminPassword123!` |
| **Volunteer 1** | vol1 | `5656565656` | `vol1@gmail.com` | Registered via Mobile |
| **Volunteer 2** | vol2 | `6767676767` | `vol2@gmail.com` | Registered via Mobile |
| **Citizen 1** | cit1 | `1212121212` | `cit1@gmail.com` | Registered via Mobile |
| **Citizen 2** | cit2 | `2323232323` | `cit2@gmail.com` | Registered via Mobile |
| **Citizen 3** | cit3 | `3434343434` | `cit3@gmail.com` | Registered via Mobile |

---

## SETUP GUIDE

### 1. Database Setup & Restoring Test Records

1. Ensure PostgreSQL is installed and running on port 5432.

2. Create the database and user:
   CREATE USER swayam_user WITH PASSWORD '123456';
   CREATE DATABASE swayam_db OWNER swayam_user;
   GRANT ALL PRIVILEGES ON DATABASE swayam_db TO swayam_user;

3. Restore the bundled database backup with all test records:
   psql -U swayam_user -h localhost -d swayam_db -f backend/backups/swayam_db_backup.sql


---

### 2. Backend Service

1. Navigate to the backend directory:
   cd backend

2. Create and activate a Python virtual environment:
   python -m venv venv
   # On Windows:
   .\venv\Scripts\activate
   # On Linux / macOS:
   source venv/bin/activate

3. Install dependencies:
   pip install -r requirements.txt

4. Verify `.env` configuration (preconfigured for local database):
   APP_NAME=SWAYAM API
   ENVIRONMENT=development
   DEBUG=true
   DATABASE_URL=postgresql+psycopg://swayam_user:123456@localhost:5432/swayam_db
   API_V1_PREFIX=/api/v1
   PUSH_PROVIDER=firebase
   FIREBASE_CREDENTIALS_PATH=secrets/firebase-service-account.json
   PUSH_ENABLED=True

5. Start the backend API server:
   uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
   API interactive docs will be available at: `http://localhost:8000/docs`

---

### 3. Operations Dashboard

1. Navigate to the dashboard directory:
   cd dashboard
2. Install node dependencies:
   npm install
3. Start the Vite development server:
   npm run dev
   Open `http://localhost:5173` in your browser and sign in using the Administrator credentials.

---

### 4. Mobile Application

1. Navigate to the mobile directory:
   cd mobile

2. Fetch Flutter packages:
   flutter pub get

3. Run on connected device or emulator:
   # Windows Desktop:
   flutter run -d windows

   # Android Device / Emulator:
   flutter run -d android

   *(To test on a physical Android device connecting to localhost, use `ngrok http 8000` or configure your local network IP in `mobile/lib/core/constants/api_constants.dart`).*

---

### 5. Machine Learning Pipeline & ONNX Model

- Model weights are located at `ml/models/swayam_mobilenetv3_small.onnx`.
- To test ONNX inference directly on a sample image:
  cd ml
  python scripts/onnx_inference.py --image data/dataset/test/fire/<sample_image>.jpg

- To inspect model evaluation metrics:
  View `ml/evaluation/test_metrics.json` and `ml/evaluation/confusion_matrix.png`.

---

## Running Automated Tests

- **Backend Tests**:
  cd backend
  pytest tests/ -v

- **Mobile Tests**:
  cd mobile
  flutter test

- **ML Tests**:
  cd ml
  pytest tests/ -v
