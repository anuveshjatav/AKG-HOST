AKG CLOUD ENGINE – PYTHON STORAGE WEBSITE PRD

1. Project Overview

Build AKG CLOUD ENGINE, a separate Python-based cloud storage API and upload service.

This website will be hosted on Render.

It must work as an independent API service and support authenticated uploads from:

1. AKG CLOUD PHP Main Website.
2. Authorized API clients.
3. Other permitted applications.

Technology:

- Python 3
- Flask
- Gunicorn
- PostgreSQL
- SQLAlchemy
- Boto3
- Redis
- Celery
- Requests
- Python-dotenv

Hosting: Render Web Service.

2. Core Responsibilities

- File Upload API
- High-Speed Upload
- Multipart Upload
- Chunk Upload
- Resumable Upload
- URL Import
- File Verification
- Secure Downloads
- Storage Management
- Upload Queue
- File Metadata
- Quota Enforcement

3. API Authentication

Implement:

- Secure API Authentication
- Bearer Token Authentication
- Short-Lived Access Tokens
- API Key Support for authorized clients
- Token Expiration
- Token Revocation
- Rate Limiting
- Request Validation

The API must independently verify:

- User Identity
- User Status
- Subscription Status
- Storage Quota
- Upload Permissions
- File Permissions

Never trust user IDs, subscription IDs or quotas sent directly by clients.

4. High-Speed File Upload Engine

Implement:

- Direct API Upload
- Multipart Upload
- Parallel Upload
- Chunk-Based Upload
- Resumable Upload
- Multiple File Upload
- Upload Queue
- Pause and Resume Support
- Cancel Upload
- Automatic Retry
- Upload Progress
- Upload Speed
- Remaining Time
- File Integrity Verification

Support large files subject to configurable limits.

Use S3-compatible multipart upload.

Prefer direct browser/client-to-object-storage transfers using presigned URLs.

Also support authenticated streaming uploads through the Python API for compatible clients.

The Python API must not buffer entire large files in memory.

5. Upload API Endpoints

POST /api/v1/upload/initiate

Purpose:
Create a new upload session.

POST /api/v1/upload/part-url

Purpose:
Generate a presigned URL for an upload part.

POST /api/v1/upload/complete

Purpose:
Verify and finalize multipart upload.

POST /api/v1/upload/cancel

Purpose:
Cancel upload and clean up incomplete multipart data.

GET /api/v1/upload/status/{upload_id}

Purpose:
Return upload status.

POST /api/v1/upload/stream

Purpose:
Accept authenticated streaming uploads for API clients.

The streaming endpoint must enforce file-size and request limits.

6. URL Import Engine

Implement remote URL import.

Features:

- HTTP and HTTPS URLs
- Direct Download URLs
- Remote File Import
- File Name Detection
- Content-Length Detection
- Streaming Download
- Import Progress
- Cancel Import
- Retry Import
- Import History
- Destination Folder
- File Integrity Verification

Import Workflow

1. Receive import request.
2. Authenticate the user.
3. Verify subscription.
4. Validate the URL.
5. Check storage quota.
6. Create background import job.
7. Stream remote content to object storage.
8. Verify final object.
9. Save metadata.
10. Update storage usage.
11. Notify PHP website of completion.

SSRF Protection

- Only HTTP/HTTPS.
- Block localhost.
- Block private IP ranges.
- Block reserved IP ranges.
- Block metadata services.
- Validate DNS resolution.
- Revalidate redirects.
- Limit redirect count.
- Set connection and read timeouts.
- Enforce maximum response size.
- Do not allow access to internal networks.

Never expose arbitrary internal network access through URL imports.

7. Central Storage Integration

Use S3-compatible object storage.

Required features:

- Upload Object
- Multipart Upload
- Download Object
- Delete Object
- Head Object
- Generate Presigned URL
- Verify Object Size
- Verify Checksum
- Private File Storage

All actual file contents must be stored in object storage.

Do not use Render temporary filesystem as permanent file storage.

8. Storage Quota Engine

Enforce:

- Total Storage Quota
- Used Storage
- Available Storage
- Maximum File Size
- Daily Upload Quota
- Monthly Upload Quota
- URL Import Quota
- Download Bandwidth
- Concurrent Uploads

Implement atomic quota reservation.

Prevent concurrent uploads from exceeding available quota.

Subscription changes from PHP must be reflected in Python authorization and quota checks.

Do not automatically delete user files when a subscription expires.

9. Secure Download Engine

Implement:

- Authorized File Download
- Short-Lived Presigned Download URLs
- Download Permission Validation
- File Ownership Validation
- Shared Link Validation
- Expiry Validation
- Download Count
- Bandwidth Accounting

Never expose private object storage credentials.

10. File Verification

Implement:

- File Size Verification
- SHA-256 Checksum
- Multipart Completion Verification
- File Metadata Verification
- Content-Type Validation
- Optional Malware Scanning Integration

Do not trust client-provided filenames or MIME types without validation.

11. Upload Job Manager

Implement:

- Job Creation
- Job Queue
- Job Status
- Job Retry
- Job Cancellation
- Failed Job Logging
- Progress Tracking
- Background Processing

Use Redis and Celery for long-running background tasks.

Use a separate persistent Render worker for URL import jobs.

12. API Endpoints

Authentication:
/api/v1/auth/verify

Uploads:
/api/v1/upload/initiate
/api/v1/upload/part-url
/api/v1/upload/complete
/api/v1/upload/cancel
/api/v1/upload/status/{upload_id}
/api/v1/upload/stream

URL Import:
/api/v1/import/create
/api/v1/import/status/{job_id}
/api/v1/import/cancel/{job_id}

Files:
/api/v1/files/metadata
/api/v1/files/download
/api/v1/files/delete

Storage:
/api/v1/storage/usage
/api/v1/storage/quota

Health:
/api/v1/health

13. PHP Website Integration

The Python service must integrate with the PHP main website.

PHP sends authenticated requests.

Python returns:

- Upload Session ID
- Upload Authorization
- Presigned Part URLs
- Upload Status
- Import Job ID
- File Metadata
- Storage Usage
- Download Authorization

Use signed internal requests or short-lived scoped tokens.

Never trust frontend requests directly for admin privileges.

14. API Client Support

Allow authorized API clients to upload files.

Provide:

- API Documentation
- API Authentication
- Upload Endpoint
- Multipart Endpoint
- URL Import Endpoint
- Upload Status Endpoint
- Download Endpoint

API clients must be assigned a valid user identity and must use that user's storage and subscription quotas.

15. Python Project Structure

akg-cloud-python/
├── app.py
├── config.py
├── requirements.txt
├── .env.example
│
├── models/
│   ├── upload.py
│   ├── file.py
│   ├── storage.py
│   └── import_job.py
│
├── routes/
│   ├── auth.py
│   ├── upload.py
│   ├── import_url.py
│   ├── files.py
│   ├── storage.py
│   └── health.py
│
├── services/
│   ├── storage_service.py
│   ├── multipart_service.py
│   ├── upload_service.py
│   ├── import_service.py
│   ├── quota_service.py
│   ├── download_service.py
│   └── verification_service.py
│
├── workers/
│   ├── celery_app.py
│   └── import_tasks.py
│
├── security/
│   ├── authentication.py
│   ├── authorization.py
│   ├── ssrf_protection.py
│   └── rate_limit.py
│
└── tests/

16. Render Deployment

Build Command:

pip install -r requirements.txt

Start Command:

gunicorn app:app

Create a separate background worker for Celery jobs.

Configure:

- PostgreSQL
- Redis
- S3 Endpoint
- S3 Bucket
- S3 Access Key
- S3 Secret Key
- Internal API Secret
- PHP Main Website URL

Use environment variables for all credentials.

Add health checks and production logging.

17. Security

- API Authentication
- Authorization
- Rate Limiting
- SSRF Protection
- File Validation
- Upload Limits
- Secure Downloads
- Private Storage
- Request Timeouts
- Checksum Verification
- Secure Error Handling
- Audit Logging

18. Deliverables

- Complete Python source code
- Flask API
- Upload Engine
- URL Import Engine
- Object Storage Integration
- Quota Engine
- Download Engine
- Celery Worker
- Database Migrations
- API Documentation
- Requirements File
- Render Configuration
- Deployment Guide
- Tests

Every endpoint must be implemented and tested.

FINAL OBJECTIVE

Build a real production-oriented cloud storage API that supports direct API uploads, PHP website uploads, high-speed multipart uploads, resumable uploads, URL imports and secure file management.

The Python website must function independently as an authenticated API service while remaining integrated with the AKG CLOUD PHP website.
