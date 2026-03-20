#!/usr/bin/env python3
"""Generate BioPipe User Manual PDF using fpdf2."""

import argparse
import os
import sys
from pathlib import Path

from fpdf import FPDF

# Paths
SCRIPT_DIR = Path(__file__).parent
PROJECT_ROOT = SCRIPT_DIR.parent.parent
EVIDENCE_DIR = PROJECT_ROOT / ".sisyphus" / "evidence"


class BioPipeManual(FPDF):
    """Custom PDF class for BioPipe User Manual."""

    def __init__(self):
        super().__init__()
        self.set_auto_page_break(auto=True, margin=25)
        # Colors
        self.primary_color = (41, 98, 255)  # Blue
        self.secondary_color = (55, 71, 79)  # Dark gray
        self.accent_color = (0, 150, 136)  # Teal
        self.light_bg = (245, 247, 250)  # Light gray background

    def header(self):
        if self.page_no() == 1:
            return  # Skip header on cover page
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(*self.secondary_color)
        self.cell(0, 10, "BioPipe User Manual", align="L")
        self.cell(0, 10, f"Page {self.page_no()}", align="R", new_x="LMARGIN", new_y="NEXT")
        self.set_draw_color(*self.primary_color)
        self.set_line_width(0.5)
        self.line(10, 15, 200, 15)
        self.ln(5)

    def footer(self):
        if self.page_no() == 1:
            return  # Skip footer on cover page
        self.set_y(-15)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(128, 128, 128)
        self.cell(0, 10, "Confidential - For Authorized Users Only", align="C")

    def cover_page(self):
        """Create professional cover page."""
        self.add_page()
        self.ln(40)
        # Title
        self.set_font("Helvetica", "B", 36)
        self.set_text_color(*self.primary_color)
        self.cell(0, 20, "BioPipe", align="C", new_x="LMARGIN", new_y="NEXT")
        self.set_font("Helvetica", "B", 24)
        self.set_text_color(*self.secondary_color)
        self.cell(0, 15, "User Manual", align="C", new_x="LMARGIN", new_y="NEXT")
        self.ln(10)
        # Decorative line
        self.set_draw_color(*self.primary_color)
        self.set_line_width(1)
        self.line(60, self.get_y(), 150, self.get_y())
        self.ln(15)
        # Subtitle
        self.set_font("Helvetica", "", 14)
        self.set_text_color(*self.secondary_color)
        self.cell(0, 10, "Laboratory Information Management System", align="C", new_x="LMARGIN", new_y="NEXT")
        self.cell(0, 10, "for Bioinformatics Pipelines", align="C", new_x="LMARGIN", new_y="NEXT")
        self.ln(30)
        # Version info
        self.set_font("Helvetica", "", 11)
        self.set_text_color(100, 100, 100)
        self.cell(0, 8, "Version 1.0", align="C", new_x="LMARGIN", new_y="NEXT")
        self.cell(0, 8, "March 2026", align="C", new_x="LMARGIN", new_y="NEXT")
        self.ln(20)
        # Confidentiality notice
        self.set_font("Helvetica", "I", 9)
        self.set_text_color(128, 128, 128)
        self.multi_cell(0, 5, "This document is confidential and intended solely for authorized users of the BioPipe system. Unauthorized distribution is prohibited.", align="C")

    def chapter_title(self, num, title):
        """Add a chapter title."""
        self.ln(5)
        self.set_font("Helvetica", "B", 20)
        self.set_text_color(*self.primary_color)
        self.cell(0, 12, f"{num}. {title}", new_x="LMARGIN", new_y="NEXT")
        self.set_draw_color(*self.primary_color)
        self.set_line_width(0.8)
        self.line(10, self.get_y(), 80, self.get_y())
        self.ln(8)

    def section_title(self, title):
        """Add a section title."""
        self.ln(3)
        self.set_font("Helvetica", "B", 14)
        self.set_text_color(*self.secondary_color)
        self.cell(0, 10, title, new_x="LMARGIN", new_y="NEXT")
        self.ln(2)

    def subsection_title(self, title):
        """Add a subsection title."""
        self.ln(2)
        self.set_font("Helvetica", "B", 12)
        self.set_text_color(*self.accent_color)
        self.cell(0, 8, title, new_x="LMARGIN", new_y="NEXT")
        self.ln(2)

    def body_text(self, text):
        """Add body text."""
        self.set_font("Helvetica", "", 10)
        self.set_text_color(*self.secondary_color)
        self.multi_cell(0, 6, text)
        self.ln(2)

    def bullet_point(self, text):
        """Add a bullet point."""
        self.set_font("Helvetica", "", 10)
        self.set_text_color(*self.secondary_color)
        x = self.get_x()
        self.cell(8, 6, "-")  # Simple dash as bullet
        self.multi_cell(0, 6, text)
        self.ln(1)

    def numbered_step(self, num, text):
        """Add a numbered step."""
        self.set_font("Helvetica", "B", 10)
        self.set_text_color(*self.primary_color)
        self.cell(10, 6, f"{num}.")
        self.set_font("Helvetica", "", 10)
        self.set_text_color(*self.secondary_color)
        self.multi_cell(0, 6, text)
        self.ln(1)

    def info_box(self, title, text):
        """Add an information box."""
        self.ln(3)
        self.set_fill_color(*self.light_bg)
        self.set_draw_color(*self.primary_color)
        y_start = self.get_y()
        # Calculate height needed
        self.set_font("Helvetica", "B", 10)
        self.cell(0, 7, f"  {title}", fill=True, new_x="LMARGIN", new_y="NEXT")
        self.set_font("Helvetica", "", 9)
        self.multi_cell(0, 5, f"  {text}", fill=True)
        y_end = self.get_y()
        # Draw border
        self.rect(10, y_start, 190, y_end - y_start)
        self.ln(5)

    def add_screenshot(self, image_path, caption, max_width=160):
        """Add a screenshot with caption."""
        if not os.path.exists(image_path):
            self.info_box("Screenshot", f"[Image: {caption}]")
            return

        self.ln(3)
        # Check if we need a new page
        if self.get_y() > 220:
            self.add_page()

        # Center the image
        x_offset = (210 - max_width) / 2
        self.image(image_path, x=x_offset, w=max_width)
        self.ln(2)
        self.set_font("Helvetica", "I", 9)
        self.set_text_color(100, 100, 100)
        self.cell(0, 5, f"Figure: {caption}", align="C", new_x="LMARGIN", new_y="NEXT")
        self.ln(5)

    def table_of_contents(self, items):
        """Add table of contents."""
        self.add_page()
        self.set_font("Helvetica", "B", 22)
        self.set_text_color(*self.primary_color)
        self.cell(0, 15, "Table of Contents", new_x="LMARGIN", new_y="NEXT")
        self.ln(10)

        for num, title, page in items:
            self.set_font("Helvetica", "", 11)
            self.set_text_color(*self.secondary_color)
            # Chapter number and title
            self.cell(10, 8, str(num))
            self.cell(140, 8, title)
            # Page number
            self.set_font("Helvetica", "", 11)
            self.set_text_color(100, 100, 100)
            self.cell(0, 8, str(page), align="R", new_x="LMARGIN", new_y="NEXT")
            # Dotted line
            self.set_draw_color(200, 200, 200)
            self.line(20, self.get_y() - 1, 190, self.get_y() - 1)
            self.ln(2)


def generate_manual(output_path: str):
    """Generate the complete BioPipe User Manual."""
    pdf = BioPipeManual()

    # Cover page
    pdf.cover_page()

    # Table of contents placeholder - we'll fill pages later
    toc_page = pdf.page_no() + 1
    toc_items = [
        (1, "Introduction", toc_page + 1),
        (2, "Getting Started", toc_page + 2),
        (3, "Pipeline Management", toc_page + 4),
        (4, "License Management", toc_page + 7),
        (5, "Analysis Workspace", toc_page + 9),
        (6, "Task Monitor", toc_page + 12),
        (7, "Batch Detail", toc_page + 15),
        (8, "Project Management", toc_page + 18),
        (9, "Utility Tools", toc_page + 22),
        (10, "System Administration", toc_page + 26),
        (11, "Troubleshooting", toc_page + 28),
    ]
    pdf.table_of_contents(toc_items)

    # Chapter 1: Introduction
    pdf.chapter_title(1, "Introduction")
    pdf.section_title("What is BioPipe?")
    pdf.body_text(
        "BioPipe is a comprehensive Laboratory Information Management System (LIMS) designed specifically "
        "for bioinformatics laboratories. It provides a centralized platform for managing analysis pipelines, "
        "tracking sample processing, and coordinating project delivery."
    )
    pdf.body_text(
        "The system integrates pipeline execution, license management, task monitoring, and project tracking "
        "into a single, user-friendly interface. BioPipe is built for Western bioinformatics customers who "
        "require professional-grade tools for genomic analysis workflows."
    )

    pdf.section_title("Key Features")
    pdf.bullet_point("Pipeline Management: Import, organize, and manage bioinformatics pipelines")
    pdf.bullet_point("License Management: Track and manage pipeline execution licenses")
    pdf.bullet_point("Analysis Trigger: Launch single or multi-pipeline analyses with guided workflows")
    pdf.bullet_point("Task Monitor: Real-time monitoring of batch execution with live status updates")
    pdf.bullet_point("Batch Detail: Deep inspection of individual batch execution and sample results")
    pdf.bullet_point("Project Management: Organize samples into projects with delivery tracking")
    pdf.bullet_point("Utility Tools: Administrative tools for user management, audit logs, and configuration")

    pdf.section_title("System Architecture")
    pdf.body_text(
        "BioPipe is built on a modern technology stack:"
    )
    pdf.bullet_point("Frontend: React-based single-page application with Ant Design components")
    pdf.bullet_point("Backend: Django REST Framework providing robust API services")
    pdf.bullet_point("Task Queue: Celery with Redis for asynchronous pipeline execution")
    pdf.bullet_point("Database: PostgreSQL for reliable data persistence")
    pdf.bullet_point("Containerization: Docker Compose for consistent deployment")

    pdf.info_box("Architecture Note",
                 "The Celery Worker runs directly on the host machine (not in Docker) to support "
                 "Singularity container execution required by bioinformatics pipelines.")

    # Chapter 2: Getting Started
    pdf.chapter_title(2, "Getting Started")
    pdf.section_title("System Requirements")
    pdf.bullet_point("Modern web browser (Chrome, Firefox, Safari, or Edge)")
    pdf.bullet_point("Network access to the BioPipe server")
    pdf.bullet_point("Valid user credentials")

    pdf.section_title("Logging In")
    pdf.body_text(
        "To access BioPipe, open your web browser and navigate to the application URL provided by "
        "your system administrator."
    )
    pdf.numbered_step(1, "Enter your email address in the Username field")
    pdf.numbered_step(2, "Enter your password in the Password field")
    pdf.numbered_step(3, "Click the 'Login' button to access the system")

    pdf.info_box("Default Credentials",
                 "For initial setup, use the default administrator credentials: "
                 "Email: admin@hge.com.au | Password: admin123. "
                 "Change these credentials immediately after first login.")

    pdf.section_title("Navigation Overview")
    pdf.body_text(
        "The BioPipe interface features a clean, intuitive navigation structure:"
    )
    pdf.bullet_point("Pipeline Management: Access and manage your analysis pipelines")
    pdf.bullet_point("Analysis: Launch new analysis runs")
    pdf.bullet_point("Task Monitor: View running and completed batch jobs")
    pdf.bullet_point("Projects: Manage project portfolios and deliveries")
    pdf.bullet_point("Tools: Access utility functions and administrative features")

    nav_screenshot = EVIDENCE_DIR / "task-19-navigation.png"
    pdf.add_screenshot(str(nav_screenshot), "Main navigation menu showing all available sections")

    # Chapter 3: Pipeline Management
    pdf.chapter_title(3, "Pipeline Management")
    pdf.section_title("Overview")
    pdf.body_text(
        "The Pipeline Management page is your central hub for managing bioinformatics analysis pipelines. "
        "Each pipeline represents a specific analysis workflow with associated licenses and execution parameters."
    )

    pdf.section_title("Viewing Pipelines")
    pdf.body_text(
        "Pipelines are displayed as cards in a grid layout. Each card shows:"
    )
    pdf.bullet_point("Pipeline name and unique identifier")
    pdf.bullet_point("Abbreviation and version information")
    pdf.bullet_point("License balance with visual progress indicator")
    pdf.bullet_point("Category and active/inactive status")
    pdf.bullet_point("Quick action buttons for Analysis, Top Up, and Delete")

    pdf.section_title("Importing a Pipeline")
    pdf.body_text("To import a new pipeline into the system:")
    pdf.numbered_step(1, "Click the 'Import Pipeline' button in the top-right corner")
    pdf.numbered_step(2, "Select the pipeline definition file from your local system")
    pdf.numbered_step(3, "Review the pipeline details in the preview dialog")
    pdf.numbered_step(4, "Click 'Import' to add the pipeline to BioPipe")

    pdf.info_box("Pipeline Format",
                 "Pipeline files must be in the correct format as specified by your pipeline provider. "
                 "Contact your system administrator for template files.")

    pdf.section_title("Pipeline Actions")
    pdf.subsection_title("Analysis")
    pdf.body_text(
        "Click the 'Analysis' button on any pipeline card to open the Analysis Trigger dialog. "
        "This allows you to launch a new analysis run using that specific pipeline."
    )

    pdf.subsection_title("Top Up")
    pdf.body_text(
        "When a pipeline's license balance is running low, click 'Top Up' to request additional "
        "license credits. The system will send a notification to administrators for approval."
    )

    pdf.subsection_title("Delete")
    pdf.body_text(
        "To remove a pipeline from the system, click 'Delete' and confirm the action. "
        "Warning: This action cannot be undone and will remove all associated pipeline data."
    )

    pdf.section_title("License Balance Monitoring")
    pdf.body_text(
        "Each pipeline card displays a license balance indicator showing:"
    )
    pdf.bullet_point("Current balance: Number of remaining executions")
    pdf.bullet_point("Total granted: Total license credits allocated")
    pdf.bullet_point("Visual progress bar: Color-coded indicator of remaining capacity")
    pdf.info_box("License Warning",
                 "When the license balance falls below 20%, the progress bar changes color "
                 "to alert you to request a top-up before running analyses.")

    # Chapter 4: License Management
    pdf.chapter_title(4, "License Management")
    pdf.section_title("Overview")
    pdf.body_text(
        "License Management controls the execution rights for bioinformatics pipelines. "
        "Each pipeline requires valid licenses to process samples, and the system tracks "
        "usage to ensure compliance with licensing agreements."
    )

    pdf.section_title("Importing a License")
    pdf.body_text("To import a new license file:")
    pdf.numbered_step(1, "Navigate to the Pipeline Management page")
    pdf.numbered_step(2, "Click the 'Import License' button")
    pdf.numbered_step(3, "Select the license file provided by your vendor")
    pdf.numbered_step(4, "The system will validate and apply the license automatically")

    pdf.info_box("License Security",
                 "License files are cryptographically signed and validated. Only authorized "
                 "license files from approved vendors will be accepted by the system.")

    pdf.section_title("License Types")
    pdf.body_text("BioPipe supports several license models:")
    pdf.bullet_point("Per-execution: Each analysis run consumes one license credit")
    pdf.bullet_point("Time-based: Licenses valid for a specific time period")
    pdf.bullet_point("Volume-based: Bulk allocations for high-throughput environments")

    pdf.section_title("Requesting Additional Licenses")
    pdf.body_text(
        "When you need more license credits for a pipeline:"
    )
    pdf.numbered_step(1, "Locate the pipeline card on the Pipeline Management page")
    pdf.numbered_step(2, "Click the 'Top Up' button on the pipeline card")
    pdf.numbered_step(3, "Add an optional message explaining the request")
    pdf.numbered_step(4, "Submit the request for administrator approval")
    pdf.numbered_step(5, "You will receive a notification when the request is processed")

    # Chapter 5: Analysis Workspace
    pdf.chapter_title(5, "Analysis Workspace")
    pdf.section_title("Overview")
    pdf.body_text(
        "The Analysis Workspace provides a guided interface for launching bioinformatics analyses. "
        "It supports both single-pipeline and multi-pipeline workflows through an intuitive dialog-based interface."
    )

    analysis_screenshot = EVIDENCE_DIR / "task-14-analysis-trigger.png"
    pdf.add_screenshot(str(analysis_screenshot), "Analysis Trigger dialog showing sample upload and pipeline selection")

    pdf.section_title("Single Pipeline Analysis")
    pdf.body_text("To run an analysis with a single pipeline:")
    pdf.numbered_step(1, "Navigate to Pipeline Management and click 'Analysis' on a pipeline card")
    pdf.numbered_step(2, "Or go to the Analysis page and click 'Open analysis dialog'")
    pdf.numbered_step(3, "Upload your sample file (TSV format with sample identifiers)")
    pdf.numbered_step(4, "Review the sample preview table to verify data")
    pdf.numbered_step(5, "Configure any pipeline-specific parameters")
    pdf.numbered_step(6, "Click 'Submit' to launch the analysis")

    pdf.section_title("Multi-Pipeline Analysis")
    pdf.body_text(
        "For complex workflows requiring multiple pipelines:"
    )
    pdf.numbered_step(1, "Navigate to the Analysis page")
    pdf.numbered_step(2, "Click 'Open analysis dialog'")
    pdf.numbered_step(3, "Upload a sample file that includes a 'pipeline_id' column")
    pdf.numbered_step(4, "The system automatically groups samples by pipeline")
    pdf.numbered_step(5, "Review each pipeline group in the dialog")
    pdf.numbered_step(6, "Submit to create multiple independent batches")

    pdf.info_box("Sample File Format",
                 "Sample files must be in TSV (Tab-Separated Values) format. "
                 "Required columns: sample_id. Optional columns: pipeline_id, sample_name, "
                 "and pipeline-specific parameters.")

    pdf.section_title("Sample Preview")
    pdf.body_text(
        "Before submitting an analysis, the Sample Preview Table allows you to:"
    )
    pdf.bullet_point("Verify sample identifiers and data integrity")
    pdf.bullet_point("Check pipeline assignments for multi-pipeline runs")
    pdf.bullet_point("Review parameter overrides for each sample")
    pdf.bullet_point("Remove incorrect samples before submission")

    # Chapter 6: Task Monitor
    pdf.chapter_title(6, "Task Monitor")
    pdf.section_title("Overview")
    pdf.body_text(
        "The Task Monitor provides real-time visibility into batch execution across the system. "
        "It displays all batches with their current status, progress, and key metrics."
    )

    monitor_screenshot = EVIDENCE_DIR / "task-15-monitor-table.png"
    pdf.add_screenshot(str(monitor_screenshot), "Task Monitor showing batch list with status indicators and progress bars")

    pdf.section_title("Monitor Dashboard")
    pdf.body_text("The Task Monitor header displays key metrics:")
    pdf.bullet_point("Visible Rows: Number of batches currently displayed")
    pdf.bullet_point("Running Now: Count of actively executing batches")
    pdf.bullet_point("Selected: Number of batches selected for bulk actions")

    pdf.section_title("Batch Table Columns")
    pdf.body_text("The batch table includes the following information:")
    pdf.bullet_point("Batch ID: Unique identifier linking to batch details")
    pdf.bullet_point("Pipeline: Abbreviation of the pipeline being executed")
    pdf.bullet_point("Created By: User who initiated the batch")
    pdf.bullet_point("Project: Associated project identifier")
    pdf.bullet_point("Status: Current execution state (Pending, Running, Completed, Failed)")
    pdf.bullet_point("Progress: Visual progress bar with percentage")
    pdf.bullet_point("Timestamps: Created, Started, and Completed times")
    pdf.bullet_point("Run Time: Total execution duration")

    pdf.section_title("Searching and Filtering")
    pdf.body_text("To find specific batches:")
    pdf.numbered_step(1, "Enter search terms in the search box (batch ID, pipeline, or status)")
    pdf.numbered_step(2, "Click 'Search' or press Enter to filter results")
    pdf.numbered_step(3, "Use pagination controls to navigate large result sets")
    pdf.numbered_step(4, "Adjust page size (20, 50, or 100 rows per page)")

    pdf.section_title("Batch Actions")
    pdf.body_text("Select one or more batches to enable bulk actions:")
    pdf.subsection_title("Pause")
    pdf.body_text(
        "Pause pending or running batches to temporarily halt execution. "
        "Paused batches can be resumed later from the batch detail page."
    )
    pdf.subsection_title("Rerun")
    pdf.body_text(
        "Create a new batch with the same samples as the selected batch. "
        "Useful for reprocessing failed analyses or running updated pipelines."
    )
    pdf.subsection_title("Delete")
    pdf.body_text(
        "Permanently remove batch records from the system. "
        "Warning: This action cannot be undone."
    )

    pdf.info_box("Auto-Refresh",
                 "The Task Monitor automatically refreshes every 5 seconds when running batches "
                 "are detected. You can also manually refresh using the browser refresh button.")

    # Chapter 7: Batch Detail
    pdf.chapter_title(7, "Batch Detail")
    pdf.section_title("Overview")
    pdf.body_text(
        "The Batch Detail page provides comprehensive information about a specific batch execution. "
        "Access it by clicking any Batch ID link in the Task Monitor."
    )

    batch_screenshot = EVIDENCE_DIR / "task-16-batch-detail.png"
    pdf.add_screenshot(str(batch_screenshot), "Batch Detail page showing execution summary, paths, and sample table")

    pdf.section_title("Batch Summary")
    pdf.body_text("The batch summary section displays:")
    pdf.bullet_point("Batch ID and status tag")
    pdf.bullet_point("Pipeline name and identifier")
    pdf.bullet_point("Associated project (if any)")
    pdf.bullet_point("Creation and completion timestamps")
    pdf.bullet_point("Creator information")

    pdf.section_title("Execution Statistics")
    pdf.body_text("Key metrics are displayed in stat cards:")
    pdf.bullet_point("Samples in batch: Total, completed, and failed counts")
    pdf.bullet_point("Batch progress: Percentage complete with visual indicator")
    pdf.bullet_point("Run time: Total execution duration with start time")

    pdf.section_title("Batch Paths")
    pdf.body_text("The paths section provides direct access to batch artifacts:")
    pdf.bullet_point("Output directory: Location of analysis results")
    pdf.bullet_point("Work script: The execution script used for processing")
    pdf.bullet_point("Batch log: Detailed execution log for troubleshooting")
    pdf.body_text("Each path includes a copy button and direct link for easy access.")

    pdf.section_title("Sample Detail Table")
    pdf.body_text("The sample table shows all samples in the batch:")
    pdf.bullet_point("Sample ID and status for each sample")
    pdf.bullet_point("Execution time and output paths")
    pdf.bullet_point("Error messages for failed samples")

    pdf.section_title("Sample Actions")
    pdf.subsection_title("Delete Samples")
    pdf.body_text(
        "Select samples and click 'Delete' to remove them from the batch. "
        "This is useful for cleaning up failed or incorrect samples."
    )
    pdf.subsection_title("Rerun Samples")
    pdf.body_text(
        "Select samples and click 'Rerun' to create a new batch with only those samples. "
        "The system will navigate to the new batch detail page upon success."
    )

    # Chapter 8: Project Management
    pdf.chapter_title(8, "Project Management")
    pdf.section_title("Overview")
    pdf.body_text(
        "Project Management organizes samples and batches into logical projects for tracking "
        "and delivery. Projects provide a higher-level view of work across multiple analyses."
    )

    projects_screenshot = EVIDENCE_DIR / "task-17-projects-page.png"
    pdf.add_screenshot(str(projects_screenshot), "Project Management page showing project list with status indicators")

    pdf.section_title("Project List")
    pdf.body_text("The project list displays summary information:")
    pdf.bullet_point("Project name and status (Active, Closed, Delivered)")
    pdf.bullet_point("Sample count and creator information")
    pdf.bullet_point("Creation and closure timestamps")
    pdf.bullet_point("Quick action buttons for common operations")

    pdf.section_title("Creating a Project")
    pdf.body_text("To create a new project:")
    pdf.numbered_step(1, "Click the 'New project' button")
    pdf.numbered_step(2, "Enter a descriptive project name")
    pdf.numbered_step(3, "Add an optional project description")
    pdf.numbered_step(4, "Click 'Create' to save the project")

    pdf.section_title("Project Detail")
    pdf.body_text("Click any project name to open the detail view, which includes:")
    pdf.subsection_title("Project Information")
    pdf.bullet_point("Project name, description, and status")
    pdf.bullet_point("Sample and batch counts")
    pdf.bullet_point("Creator and creation date")

    pdf.subsection_title("Sample Associations")
    pdf.body_text("Manage samples linked to the project:")
    pdf.numbered_step(1, "Enter a Sample ID in the attachment form")
    pdf.numbered_step(2, "Optionally specify a Batch ID for disambiguation")
    pdf.numbered_step(3, "Click 'Add sample' to link it to the project")
    pdf.numbered_step(4, "Use the search box to filter linked samples")
    pdf.numbered_step(5, "Click 'Remove' to unlink a sample")

    pdf.subsection_title("Delivery Activity")
    pdf.body_text("Track project deliveries:")
    pdf.bullet_point("Delivery type and destination")
    pdf.bullet_point("Status and progress percentage")
    pdf.bullet_point("Initiation and completion timestamps")

    pdf.section_title("Project Actions")
    pdf.subsection_title("Close Project")
    pdf.body_text(
        "Closing a project marks it as complete and prevents further modifications. "
        "Closed projects cannot have samples added or removed."
    )
    pdf.subsection_title("Deliver Project")
    pdf.body_text(
        "Initiate a delivery to transfer project results to the specified destination. "
        "The system tracks delivery progress and status."
    )
    pdf.subsection_title("Delete Project")
    pdf.body_text(
        "Permanently remove a project and its associations. "
        "Only active projects can be deleted."
    )

    # Chapter 9: Utility Tools
    pdf.chapter_title(9, "Utility Tools")
    pdf.section_title("Overview")
    pdf.body_text(
        "The Utility Tools page provides access to administrative and operational functions. "
        "Available tools vary based on user permissions."
    )

    pdf.section_title("User Management")
    pdf.body_text("Superusers can manage system users:")
    pdf.bullet_point("View all registered users")
    pdf.bullet_point("Create new user accounts")
    pdf.bullet_point("Modify user permissions")
    pdf.bullet_point("Deactivate user accounts")

    pdf.section_title("Audit Log")
    pdf.body_text(
        "The Audit Log records all significant system activities:"
    )
    pdf.bullet_point("User login and logout events")
    pdf.bullet_point("Pipeline imports and deletions")
    pdf.bullet_point("Analysis submissions and completions")
    pdf.bullet_point("Project modifications and deliveries")
    pdf.bullet_point("Administrative actions")

    pdf.section_title("Monitor Settings")
    pdf.body_text("Customize the Task Monitor display:")
    pdf.bullet_point("Default page size (20, 50, or 100 rows)")
    pdf.bullet_point("Visible columns in the batch table")
    pdf.bullet_point("Column order and labels")
    pdf.bullet_point("Auto-refresh interval")

    pdf.section_title("TSV Barcode Helper")
    pdf.body_text(
        "Generate barcode-ready TSV files for sample tracking:"
    )
    pdf.numbered_step(1, "Enter sample information in the form")
    pdf.numbered_step(2, "Configure barcode format options")
    pdf.numbered_step(3, "Generate and download the TSV file")

    pdf.section_title("Expression Merge")
    pdf.body_text(
        "Combine multiple gene expression files into a single merged dataset:"
    )
    pdf.numbered_step(1, "Upload individual expression files")
    pdf.numbered_step(2, "Select merge parameters")
    pdf.numbered_step(3, "Download the merged result")

    pdf.section_title("VCF Merge")
    pdf.body_text(
        "Merge Variant Call Format (VCF) files from multiple samples:"
    )
    pdf.numbered_step(1, "Upload VCF files to merge")
    pdf.numbered_step(2, "Configure merge options")
    pdf.numbered_step(3, "Download the combined VCF")

    pdf.section_title("LIMS Configuration")
    pdf.body_text(
        "Configure connections to external Laboratory Information Management Systems:"
    )
    pdf.bullet_point("LIMS server URL and credentials")
    pdf.bullet_point("Data synchronization settings")
    pdf.bullet_point("Field mapping configuration")

    # Chapter 10: System Administration
    pdf.chapter_title(10, "System Administration")
    pdf.section_title("User Roles and Permissions")
    pdf.body_text("BioPipe implements role-based access control:")
    pdf.subsection_title("Standard User")
    pdf.bullet_point("View and run analyses")
    pdf.bullet_point("Monitor batch execution")
    pdf.bullet_point("Manage personal projects")
    pdf.bullet_point("Access utility tools (non-administrative)")

    pdf.subsection_title("Superuser")
    pdf.bullet_point("All standard user permissions")
    pdf.bullet_point("User account management")
    pdf.bullet_point("System configuration access")
    pdf.bullet_point("Audit log review")
    pdf.bullet_point("LIMS configuration")

    pdf.section_title("Notification System")
    pdf.body_text(
        "BioPipe includes a notification system for important events:"
    )
    pdf.bullet_point("Batch completion alerts")
    pdf.bullet_point("License balance warnings")
    pdf.bullet_point("Project delivery status updates")
    pdf.bullet_point("Administrative announcements")

    notification_screenshot = EVIDENCE_DIR / "task-19-notification-badge.png"
    pdf.add_screenshot(str(notification_screenshot), "Notification badge showing unread notification count")

    pdf.section_title("Responsive Design")
    pdf.body_text(
        "BioPipe features a responsive design that adapts to different screen sizes:"
    )
    pdf.bullet_point("Desktop: Full-featured layout with side-by-side panels")
    pdf.bullet_point("Tablet: Optimized layout for medium screens")
    pdf.bullet_point("Mobile: Stacked layout for small screens")

    responsive_screenshot = EVIDENCE_DIR / "task-19-responsive.png"
    pdf.add_screenshot(str(responsive_screenshot), "Responsive layout adapting to different screen sizes")

    # Chapter 11: Troubleshooting
    pdf.chapter_title(11, "Troubleshooting")
    pdf.section_title("Common Issues")
    pdf.subsection_title("Login Problems")
    pdf.body_text("If you cannot log in:")
    pdf.numbered_step(1, "Verify your email address is correct")
    pdf.numbered_step(2, "Check that Caps Lock is not enabled")
    pdf.numbered_step(3, "Clear browser cache and cookies")
    pdf.numbered_step(4, "Contact your administrator for password reset")

    pdf.subsection_title("Analysis Submission Fails")
    pdf.body_text("If analysis submission fails:")
    pdf.numbered_step(1, "Verify the sample file format is correct (TSV)")
    pdf.numbered_step(2, "Check that all required columns are present")
    pdf.numbered_step(3, "Ensure sufficient license balance for the pipeline")
    pdf.numbered_step(4, "Review error messages in the dialog")

    pdf.subsection_title("Batch Stuck in Pending")
    pdf.body_text("If a batch remains in pending status:")
    pdf.numbered_step(1, "Check the Task Monitor for queue position")
    pdf.numbered_step(2, "Verify the Celery worker is running")
    pdf.numbered_step(3, "Contact system administrator if issue persists")

    pdf.section_title("Getting Help")
    pdf.body_text("For additional support:")
    pdf.bullet_point("Check the system documentation")
    pdf.bullet_point("Contact your system administrator")
    pdf.bullet_point("Review the Audit Log for error details")
    pdf.bullet_point("Submit a support ticket with error screenshots")

    pdf.info_box("Support Contact",
                 "For technical support, contact your system administrator or "
                 "the BioPipe support team with your user ID and a description of the issue.")

    # Save the PDF
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    pdf.output(output_path)
    print(f"Generated: {output_path}")
    print(f"Total pages: {pdf.page_no()}")


def main():
    parser = argparse.ArgumentParser(description="Generate BioPipe User Manual PDF")
    parser.add_argument("--output", required=True, help="Output PDF file path")
    args = parser.parse_args()
    generate_manual(args.output)


if __name__ == "__main__":
    main()
