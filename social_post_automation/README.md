# Social Post Automation

This folder contains the social media post verification automation.

## Files

- `social_post_verifier.py` - CLI verifier for images, text files, and Word documents
- `customers.sample.json` - sample customer profile data
- `social_post_automation.env.example` - Heroku/Postgres environment template
- `db_config.py` - loads database credentials from environment variables
- `schema.sql` - Postgres schema and required tables
- `init_db.py` - database initializer for Heroku/Postgres
- `database_client.py` - reads customers and saves QC results in Postgres
- `onedrive_client.py` - Microsoft Graph OneDrive client
- `run_onedrive_qc.py` - end-to-end workflow runner for OneDrive JPG posts
- `verifier_core.py` - shared OCR and verification logic
- `check_onedrive_access.py` - verifies Graph auth and drive access
- `discover_onedrive_ids.py` - lists folders/files and their IDs
- `customer_folder_workflow.py` - customer folder creation/resolution logic
- `setup_customer_folders.py` - creates the customer folder structure in OneDrive

## Setup

```bash
cd social_post_automation
cp social_post_automation.env.example social_post_automation.env
pip install -r ../requirements.txt
brew install tesseract
```

## Verify database env is loaded

```bash
python3 social_post_verifier.py --show-db-config
```

## Initialize database schema

```bash
python3 init_db.py
```

This creates:

- `customers`
- `customer_locations`
- `posts`
- `verification_results`

Run `python3 init_db.py` again after schema updates so new columns are added with `ALTER TABLE`.

## Run verifier

```bash
python3 social_post_verifier.py post.png --customer "Ramani Jewelers"
```

## Run OneDrive QC workflow

Fill these values in `social_post_automation.env` first:

- `MS_TENANT_ID`
- `MS_CLIENT_ID`
- `MS_CLIENT_SECRET`
- `MS_DRIVE_ID`
- `MS_USER_ID_OR_UPN`
- `MS_CUSTOMER_ROOT_FOLDER_ID`
- `MS_PENDING_SUBFOLDER_NAME`
- `MS_APPROVED_SUBFOLDER_NAME`
- `MS_FAILED_SUBFOLDER_NAME`

Then run:

```bash
python3 check_onedrive_access.py
python3 discover_onedrive_ids.py
python3 setup_customer_folders.py
python3 run_onedrive_qc.py
```

Recommended setup order:

1. Add `MS_TENANT_ID`, `MS_CLIENT_ID`, `MS_CLIENT_SECRET`
2. Add either `MS_DRIVE_ID` or `MS_USER_ID_OR_UPN`
3. Run `python3 check_onedrive_access.py`
4. Run `python3 discover_onedrive_ids.py` to find the main root folder ID you want to use
5. Fill `MS_CUSTOMER_ROOT_FOLDER_ID`
6. Run `python3 setup_customer_folders.py`
7. Run `python3 run_onedrive_qc.py`

Workflow:

- Under one configured OneDrive root folder, create one folder per customer from the database
- Inside each customer folder, create `Posts To Be Approved`, `QC Approved`, and `QC Failed`
- Pull JPG files from each customer's `Posts To Be Approved` folder
- OCR the image and compare content with customer data from Heroku Postgres
- Save the post and QC result in Postgres
- Calculate `PASS` or `FAIL` plus confidence score
- Move the file to the customer's `QC Approved` or `QC Failed` folder
