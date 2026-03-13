# SEO Jira Automation

Automated system to create Jira tickets for all SEO work tasks. This system helps streamline SEO task management by automatically syncing SEO tasks to Jira.

## Features

- ✅ Automatic Jira ticket creation for SEO tasks
- ✅ Multiple SEO task templates (On-Page, Technical, Content, Link Building, etc.)
- ✅ Custom task creation support
- ✅ Task tracking and management
- ✅ Priority mapping and label management
- ✅ Batch sync of pending tasks
- ✅ CLI interface for easy task creation

## Setup

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure Jira

1. Copy the example environment file:
```bash
cp .env.example .env
```

2. Edit `.env` and add your Jira credentials:
```env
JIRA_SERVER=https://your-domain.atlassian.net
JIRA_EMAIL=your-email@example.com
JIRA_API_TOKEN=your-api-token-here
JIRA_PROJECT_KEY=SEO
JIRA_ISSUE_TYPE=Task
```

### 3. Get Jira API Token

1. Go to https://id.atlassian.com/manage-profile/security/api-tokens
2. Click "Create API token"
3. Copy the token and add it to your `.env` file

## Usage

### Verify Social Media Posts

This repo also includes a local verification tool for social post creatives and copy before they go live.

Install Python packages:

```bash
pip install -r requirements.txt
```

Install Tesseract OCR:

```bash
brew install tesseract
```

List customers from the profile file:

```bash
python social_post_verifier.py --list-customers
```

Verify an image, text file, or Word document:

```bash
python social_post_verifier.py post.png --customer "Ramani Jewelers"
python social_post_verifier.py draft.docx --customer "Ramani Jewelers"
python social_post_verifier.py caption.txt --customer "Ramani Jewelers"
```

Verify multiple files in one run:

```bash
python social_post_verifier.py post1.png post2.png caption.txt --customer "Ramani Jewelers"
```

Use a custom customer data file:

```bash
python social_post_verifier.py post.png --customers-file customers.json --customer "Ramani Jewelers"
```

The verifier checks:

- Business name
- Business type
- Website
- Services mentioned in the post
- Target keywords
- Each configured location name
- Each configured location phone number
- Address match using OCR text

Customer data is stored in `customers.sample.json`. Copy it to your own JSON file and add each client profile there.

### Create Task from Template

```bash
# Interactive mode
python create_seo_task.py

# Command line mode
python create_seo_task.py --template on_page_audit --client "Client Name" --url "https://example.com"
```

### Create Custom Task

```bash
# Interactive mode
python create_seo_task.py --custom

# Or use the interactive menu
python create_seo_task.py
```

### Sync All Pending Tasks

```bash
# Sync all tasks without Jira tickets
python create_seo_task.py --sync

# Or use the automation script directly
python automation.py
```

### Available Templates

- `on_page_audit` - On-Page SEO Audit
- `technical_seo` - Technical SEO Audit
- `content_optimization` - Content SEO Optimization
- `link_building` - Link Building Campaign
- `local_seo` - Local SEO Optimization
- `seo_reporting` - SEO Performance Report

## Examples

### Example 1: Create On-Page Audit Task

```bash
python create_seo_task.py \
  --template on_page_audit \
  --client "ABC Company" \
  --url "https://abccompany.com" \
  --priority high \
  --assignee "john.doe"
```

### Example 2: Create Custom Task with Due Date

```bash
python create_seo_task.py \
  --custom \
  --priority critical \
  --due-date "2024-12-31" \
  --assignee "jane.smith"
```

### Example 3: Batch Sync

```bash
python automation.py
```

## Programmatic Usage

You can also use the automation programmatically:

```python
from automation import SEOJiraAutomation
from seo_tasks import SEOTask

# Initialize automation
automation = SEOJiraAutomation()

# Create task from template
ticket_key = automation.create_task_from_template(
    template_name="on_page_audit",
    client_name="Client Name",
    website_url="https://example.com",
    priority="high",
    assignee="username"
)

# Create custom task
task = SEOTask(
    task_id="task_001",
    title="Custom SEO Task",
    description="Task description here",
    task_type="On-Page",
    priority="high",
    client_name="Client Name",
    website_url="https://example.com"
)

automation.task_manager.add_task(task)
ticket_key = automation.create_jira_ticket_for_task(task)

# Sync all pending tasks
results = automation.sync_all_pending_tasks()
```

## Task Storage

Tasks are stored in `seo_tasks.json` file. This file tracks:
- All SEO tasks
- Their Jira ticket associations
- Task metadata and status

## Configuration

Edit `config.py` or environment variables to customize:
- Priority mappings
- Default labels
- Automation settings

## Troubleshooting

### Authentication Errors

- Verify your Jira server URL is correct
- Check that your email and API token are valid
- Ensure your Jira account has permission to create issues in the project

### Project Key Issues

- Verify the `JIRA_PROJECT_KEY` matches your Jira project key
- Check that the issue type exists in your project

### Task Not Created

- Check logs for error messages
- Verify task data is valid
- Ensure Jira API is accessible

## License

MIT License

